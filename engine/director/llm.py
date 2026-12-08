"""LLM backends for the local director.

Three backends behind one interface (`Backend.ask_json`):
  * OllamaBackend   — local models through http://127.0.0.1:11434 (JSON-schema constrained output via `format`)
  * ClaudeCLIBackend — headless `claude -p` (structured output via --json-schema), prompt on stdin
  * OpenAIBackend   — any OpenAI-compatible server (LM Studio, llama.cpp server, vLLM…)
  * AnthropicAPIBackend — Claude over the Anthropic API with the user's own key (--llm api); key lookup, spend ledger and
                      token cap come from director/claude_writer.py. Used only when chosen explicitly (never by `auto`).

Each backend has two model roles: "strong" (planning, scripting, checking) and "fast" (visual filling,
small extraction jobs). Settings come from ~/VideoStudio/prefs.json → "llm", then env vars, then autodetection.

  prefs.json  {"llm": {"backend": "auto|local|claude|openai", "strong": "qwen3:32b", "fast": "qwen3:14b",
                       "ollama_host": "http://127.0.0.1:11434", "openai_base": "http://localhost:1234/v1",
                       "claude_strong": "sonnet", "claude_fast": "haiku", "num_ctx": 32768, "think": false,
                       "parallel": 2}}
  env         STUDIO_LLM, STUDIO_LLM_STRONG, STUDIO_LLM_FAST, OLLAMA_HOST, STUDIO_OPENAI_BASE,
              STUDIO_OPENAI_KEY (sent as a header, never in argv or logs)
"""
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()

# Ranked preferences for autodetection (first installed wins). Tuned for a 48 GB Apple-silicon Mac.
STRONG_PREF = ["qwen3.8:27b", "qwen3.5:27b", "qwen3:32b", "qwen3:30b-a3b", "qwen3:30b", "gemma3:27b", "qwen2.5:32b", "mistral-small3.2:24b",
               "mistral-small:24b", "qwen3:14b", "gemma3:12b", "qwen2.5:14b", "llama3.1:8b", "qwen3:8b"]
FAST_PREF = ["qwen3.5:9b", "qwen3.8:9b", "qwen3:30b-a3b", "qwen3:14b", "gemma3:12b", "qwen2.5:14b", "qwen3:8b", "llama3.1:8b", "gemma3:4b",
             "qwen3:4b", "qwen3:32b", "gemma3:27b"]

RECOMMENDED = [  # (name, approx download size GB, role, why)
    ("qwen3.8:27b", 18.0, "strong", "default strong role: planner, scriptwriter, fact checker (~30 tok/s on M5 Pro, MLX)"),
    ("qwen3.5:9b", 6.6, "fast", "default fast role: visual filling, extraction, layout fixes"),
    ("qwen3:32b", 20.2, "strong", "best local planner/scriptwriter that fits 48 GB; good at JSON"),
    ("qwen3:30b-a3b", 18.6, "fast", "mixture-of-experts: near-32B quality at ~3x the speed"),
    ("qwen3:14b", 9.3, "fast", "solid fallback for visual filling and extraction"),
    ("gemma3:27b", 17.4, "strong", "alternative writer with a warmer narration style"),
    ("qwen3:8b", 5.2, "fast", "small machines / quick drafts"),
]


class LLMError(RuntimeError):
    pass


class LLMUnavailable(LLMError):
    pass


class LLMTimeout(LLMError):
    pass


def load_prefs():
    f = HOME / "prefs.json"
    try:
        return json.loads(f.read_text()) if f.exists() else {}
    except Exception:
        return {}


def llm_settings():
    p = (load_prefs().get("llm") or {})
    env = os.environ
    return {
        "backend": env.get("STUDIO_LLM") or p.get("backend") or "auto",
        "strong": env.get("STUDIO_LLM_STRONG") or p.get("strong"),
        "fast": env.get("STUDIO_LLM_FAST") or p.get("fast"),
        "ollama_host": (env.get("OLLAMA_HOST") or p.get("ollama_host") or "http://127.0.0.1:11434"),
        "openai_base": env.get("STUDIO_OPENAI_BASE") or p.get("openai_base"),
        "openai_strong": env.get("STUDIO_OPENAI_MODEL") or p.get("openai_strong") or p.get("openai_model"),
        "openai_fast": p.get("openai_fast"),
        "claude_strong": p.get("claude_strong") or "sonnet",
        "claude_fast": p.get("claude_fast") or "haiku",
        "api_strong": p.get("api_strong") or "claude-opus-5-5",   # --llm api (Anthropic API key)
        "api_run_token_cap": int(p.get("api_run_token_cap") or 3_000_000),  # whole-video director runs need far more than one short's story (the monthly $ budget still applies)
        "api_fast": p.get("api_fast") or "claude-haiku-5-5",
        "num_ctx": int(env.get("STUDIO_NUM_CTX") or p.get("num_ctx") or 32768),  # upper bound; requests use the smallest that fits
        "fast_auto": bool(p.get("fast_auto", False)),  # pick a separate installed fast model automatically
        "think": bool(p.get("think", False)),
        "parallel": int(env.get("STUDIO_LLM_PARALLEL") or p.get("parallel") or 0),  # 0 = backend default
        "timeout": int(env.get("STUDIO_LLM_TIMEOUT") or p.get("timeout") or 600),
    }


# ----------------------------------------------------------------------------- JSON helpers
def extract_json(text):
    """Parse the first JSON object/array in text (handles code fences, <think> blocks, trailing junk)."""
    if isinstance(text, (dict, list)):
        return text
    t = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t.strip())
    try:
        return json.loads(t)
    except Exception:
        pass
    starts = [i for i in (t.find("{"), t.find("[")) if i >= 0]
    if not starts:
        raise ValueError("no JSON found")
    s = min(starts)
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(t[s:])
    return obj


def schema_errors(obj, schema, path="$"):
    """Small JSON-schema checker (type, required, properties, items, enum, min/maxItems, minLength)."""
    errs = []
    if schema is None:
        return errs
    if "anyOf" in schema:
        alts = [schema_errors(obj, s, path) for s in schema["anyOf"]]
        return [] if any(not a for a in alts) else min(alts, key=len)
    ty = schema.get("type")
    tys = ty if isinstance(ty, list) else [ty] if ty else []
    pyt = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool, "null": type(None)}
    if tys and not any(isinstance(obj, pyt[t]) and not (t in ("integer", "number") and isinstance(obj, bool)) for t in tys):
        return [f"{path}: expected {'/'.join(tys)}, got {type(obj).__name__}"]
    if "enum" in schema and obj not in schema["enum"]:
        errs.append(f"{path}: {obj!r} not one of {schema['enum']}")
    if isinstance(obj, dict):
        for k in schema.get("required", []):
            if k not in obj or obj[k] in (None, ""):
                errs.append(f"{path}.{k}: required")
        for k, sub in (schema.get("properties") or {}).items():
            if k in obj and obj[k] is not None:
                errs += schema_errors(obj[k], sub, f"{path}.{k}")
    if isinstance(obj, list):
        if "minItems" in schema and len(obj) < schema["minItems"]:
            errs.append(f"{path}: needs at least {schema['minItems']} items (has {len(obj)})")
        if "maxItems" in schema and len(obj) > schema["maxItems"]:
            errs.append(f"{path}: at most {schema['maxItems']} items (has {len(obj)})")
        if "items" in schema:
            for i, x in enumerate(obj):
                errs += schema_errors(x, schema["items"], f"{path}[{i}]")
    if isinstance(obj, str) and len(obj.strip()) < schema.get("minLength", 0):
        errs.append(f"{path}: too short")
    return errs


def schema_text(schema, limit=6000):
    """Compact schema for the prompt: the constrained decoder alone is not enough for some models (ENV finding)."""
    def strip(o):
        if isinstance(o, dict):
            return {k: (v[:160] if k == "description" and isinstance(v, str) else strip(v)) for k, v in o.items() if k not in ("title", "$schema")}
        if isinstance(o, list):
            return [strip(x) for x in o]
        return o
    t = json.dumps(strip(schema), separators=(",", ":"), ensure_ascii=False)
    return t if len(t) <= limit else t[:limit] + "…"


def with_schema(user, schema):
    if schema is None:
        return user
    return user + "\n\nAnswer with one JSON object only (no prose, no code fences), matching this JSON schema:\n" + schema_text(schema)


def est_tokens(s):
    return int(len(s) / 3.6) + 1


# ----------------------------------------------------------------------------- base
class Backend:
    name = "base"

    def __init__(self, settings, cache_dir=None, log=None):
        self.s = settings
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.log = log or (lambda *a: None)
        self.stats = {"calls": 0, "cached": 0, "seconds": 0.0, "retries": 0}
        self._lock = threading.Lock()

    def model(self, role):
        raise NotImplementedError

    def _wait_back(self, secs):
        """Poll /api/version until the server answers again (True) or `secs` pass (False)."""
        end = time.time() + secs
        self.log(f"llm: ollama not answering; waiting up to {secs}s for it to come back")
        while time.time() < end:
            try:
                with urllib.request.urlopen(self.host + "/api/version", timeout=3):
                    return True
            except Exception:
                time.sleep(3)
        return False

    def _chat(self, system, user, schema, role, temperature, max_tokens):
        raise NotImplementedError

    def describe(self):
        return f"{self.name} (strong={self.model('strong')}, fast={self.model('fast')})"

    def ask_json(self, system, user, schema, role="strong", check=None, temperature=0.4, retries=3, max_tokens=4096, tag=""):
        """Ask for JSON matching `schema`; `check(obj)` may return a list of extra problems to repair.
        Responses are cached on disk by (model, prompt, schema) so re-runs and resumes are free."""
        key = hashlib.sha1(json.dumps([self.name, self.model(role), system, user, schema, temperature], sort_keys=True).encode()).hexdigest()[:20]
        cf = self.cache_dir / f"{key}.json" if self.cache_dir else None
        if cf and cf.exists():
            try:
                obj = json.loads(cf.read_text())["out"]
                if not schema_errors(obj, schema) and not (check and check(obj)):
                    with self._lock:
                        self.stats["cached"] += 1
                    return obj
            except Exception:
                pass
        msg_user, last_err, best, n_timeouts = user, None, None, 0
        for attempt in range(retries + 1):
            t0 = time.time()
            try:
                raw = self._chat(system, msg_user, schema, role, temperature if attempt == 0 else min(0.9, temperature + 0.15 * attempt), max_tokens)
            except LLMUnavailable:
                raise
            except LLMTimeout as e:
                n_timeouts += 1
                if n_timeouts > 1:
                    raise
                last_err = f"timeout: {e}"
                self.log(f"llm {tag}: {last_err}; retrying once")
                continue
            except Exception as e:
                last_err = f"backend error: {e}"
                self.log(f"llm {tag}: {last_err}; retrying")
                with self._lock:
                    self.stats["retries"] += 1
                time.sleep(min(10, 2 * (attempt + 1)))
                continue
            finally:
                with self._lock:
                    self.stats["calls"] += 1
                    self.stats["seconds"] += time.time() - t0
            try:
                obj = extract_json(raw)
            except Exception as e:
                problems = [f"output was not valid JSON ({e})"]
                obj = None
            else:
                problems = schema_errors(obj, schema)
                if not problems and check:
                    problems = list(check(obj) or [])
            if not problems:
                if cf:
                    cf.parent.mkdir(parents=True, exist_ok=True)
                    cf.write_text(json.dumps({"tag": tag, "model": self.model(role), "out": obj}, indent=1))
                return obj
            if obj is not None and (best is None or len(problems) < best[1]):
                best = (obj, len(problems))
            last_err = "; ".join(problems[:8])
            with self._lock:
                self.stats["retries"] += 1
            self.log(f"llm {tag}: repair round {attempt + 1}: {last_err[:200]}")
            prev = json.dumps(obj, ensure_ascii=False)[:6000] if obj is not None else str(raw)[:3000]
            msg_user = (user + "\n\n---\nYour previous answer:\n" + prev +
                        "\n\nIt has these problems:\n- " + "\n- ".join(problems[:12]) +
                        "\nReturn the full corrected JSON only.")
        if best is not None:
            self.log(f"llm {tag}: returning best-effort answer after {retries} repairs ({last_err[:160]})")
            return best[0]
        raise LLMError(f"{tag}: no usable answer from {self.name}: {last_err}")


# ----------------------------------------------------------------------------- Ollama
class OllamaBackend(Backend):
    name = "ollama"

    def __init__(self, settings, **kw):
        super().__init__(settings, **kw)
        self.host = settings["ollama_host"].rstrip("/")
        if not self.host.startswith("http"):
            self.host = "http://" + self.host
        self._models = None
        self._show = {}
        self._checked = set()

    def _req(self, path, body=None, timeout=10):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.host + path, data=data, headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=timeout)

    def available(self):
        try:
            return json.loads(self._req("/api/tags", timeout=3).read()).get("models", []) is not None
        except Exception:
            return False

    def installed(self):
        if self._models is None:
            try:
                self._models = [m["name"] for m in json.loads(self._req("/api/tags", timeout=5).read()).get("models", [])]
            except Exception:
                self._models = []
        return self._models

    def show(self, model):
        if model not in self._show:
            try:
                self._show[model] = json.loads(self._req("/api/show", {"model": model}, timeout=20).read())
            except Exception:
                self._show[model] = {}
        return self._show[model]

    def ctx_limit(self, model):
        info = self.show(model).get("model_info") or {}
        for k, v in info.items():
            if k.endswith(".context_length"):
                return int(v)
        return 8192

    def can_think(self, model):
        return "thinking" in (self.show(model).get("capabilities") or [])

    def pick(self, pref):
        inst = self.installed()
        names = set(inst) | {n.removesuffix(":latest") for n in inst}
        for p in pref:
            if p in names:
                return p if p in inst else p + ":latest" if p + ":latest" in inst else p
        return self._by_size(pref is STRONG_PREF)

    def _by_size(self, biggest):
        """No preferred model installed: strong = largest chat model, fast = smallest one ≥ 3 GB."""
        try:
            ms = json.loads(self._req("/api/tags", timeout=5).read()).get("models", [])
        except Exception:
            return None
        ms = [m for m in ms if "embed" not in m["name"]]
        if not ms:
            return None
        ms.sort(key=lambda m: m.get("size", 0))
        if biggest:
            return ms[-1]["name"]
        ok = [m for m in ms if m.get("size", 0) >= 3e9]
        return (ok or ms)[0]["name"]

    def model(self, role):
        m = self.s.get(role)
        if m:
            return m
        strong = self.pick(STRONG_PREF) or "qwen3:14b"
        if role == "strong" or not self.s.get("fast_auto"):
            # Default: ONE model for both roles. Two models on one GPU make Ollama swap or starve the second
            # model while the first is busy (seen with the MLX runner); a separate fast model is opt-in.
            return strong
        return self.pick(FAST_PREF) or strong

    def healthy(self, model, seconds=90):
        """Can `model` answer a tiny request within `seconds` (load included)?"""
        try:
            self._stream({"model": model, "stream": True, "keep_alive": "30m", "messages": [{"role": "user", "content": "ok"}],
                          "options": {"num_predict": 4, "num_ctx": self.ctx_for(64)}}, first_byte=seconds, deadline=seconds + 30)
            return True
        except Exception:
            return False

    def ctx_for(self, need):
        """ONE num_ctx for the whole run (16k unless prefs say otherwise): Ollama restarts the runner whenever
        num_ctx changes, which cost minutes per switch. Only a prompt that cannot fit moves it up, and then it stays."""
        with self._lock:
            cur = getattr(self, "_run_ctx", None) or int(self.s.get("run_ctx") or 16384)
            while need > cur and cur < 131072:
                cur *= 2
            self._run_ctx = cur
            return cur

    def _stream(self, body, first_byte, deadline):
        """POST /api/chat with streaming; hard wall-clock deadline enforced by closing the socket from a timer."""
        r = self._req("/api/chat", body, timeout=first_byte)
        killed = {"v": False}

        def kill():
            killed["v"] = True
            try:  # shutdown() unblocks a recv() in progress on every platform; close() alone may not
                import socket as _s
                r.fp.raw._sock.shutdown(_s.SHUT_RDWR)
            except Exception:
                pass
            try:
                r.close()
            except Exception:
                pass

        t = threading.Timer(deadline, kill)
        t.daemon = True
        t.start()
        last = {"t": None}
        idle = float(self.s.get("idle_timeout") or 45)

        def watchdog():
            while not killed["v"] and t.is_alive():
                if last["t"] is not None and time.time() - last["t"] > idle:
                    killed["idle"] = True
                    kill()
                    return
                time.sleep(2)
        threading.Thread(target=watchdog, daemon=True).start()
        out, reason, blank = [], None, 0
        try:
            for line in r:
                if not line.strip():
                    continue
                ev = json.loads(line)
                if ev.get("error"):
                    raise LLMError(ev["error"])
                piece = (ev.get("message") or {}).get("content", "")
                last["t"] = time.time()
                out.append(piece)
                if piece and not piece.strip():
                    blank += 1
                    if blank >= 48 and any(x.strip() for x in out):
                        raise LLMError("model emitted only whitespace for 48 tokens (runaway); aborted")
                elif piece:
                    blank = 0
                if ev.get("done"):
                    reason = ev.get("done_reason")
                    break
        except LLMError:
            raise
        except Exception as e:
            if killed["v"]:
                raise TimeoutError(f"stream stalled: no tokens for {idle:.0f}s" if killed.get("idle") else f"no complete answer within {deadline:.0f}s")
            raise
        finally:
            t.cancel()
            killed["v"] = killed["v"] or False
        if killed["v"] and reason is None:
            raise TimeoutError(f"no complete answer within {deadline:.0f}s")
        return "".join(out), reason

    def _chat(self, system, user, schema, role, temperature, max_tokens):
        model = self.model(role)
        if role == "fast" and model != self.model("strong") and model not in self._checked:
            self._checked.add(model)
            if not self.healthy(model):
                self.log(f"llm: fast model {model} did not load/answer in time; using {self.model('strong')} for both roles")
                self.s["fast"] = model = self.model("strong")
        user = with_schema(user, schema)
        need = est_tokens(system) + est_tokens(user) + max_tokens + 256
        limit = min(self.ctx_limit(model), max(self.s["num_ctx"], 8192))
        if need > limit:
            # keep the head and tail of the user prompt; callers chunk big inputs, this is a last resort
            keep = int((limit - est_tokens(system) - max_tokens - 512) * 3.6)
            if keep < 2000:
                raise LLMError(f"prompt too large for {model} context ({need} > {limit} tokens)")
            user = user[: keep // 2] + "\n…[truncated]…\n" + user[-keep // 2:]
            need = limit
        body = {"model": model, "stream": True, "keep_alive": "30m",
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "options": {"temperature": temperature, "num_ctx": self.ctx_for(need), "num_predict": max_tokens + (2048 if self.s["think"] else 0)}}
        if schema is not None:
            body["format"] = schema
        if self.can_think(model):
            body["think"] = bool(self.s["think"])
        # first byte: model load + prefill (~150 tok/s worst case seen) ; total: + generation at >= 8 tok/s
        first = min(self.s["timeout"], 120 + need / 60)
        deadline = min(self.s["timeout"] * 2, first + (max_tokens + 200) / 8)
        try:
            text, reason = self._stream(body, first, deadline)
        except TimeoutError as e:
            raise LLMTimeout(f"{model}: {e}")
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code == 404:
                raise LLMUnavailable(f"model {model} is not installed (ollama pull {model})")
            raise LLMError(f"ollama HTTP {e.code}: {detail}")
        except urllib.error.URLError as e:
            if isinstance(e.reason, TimeoutError) or "timed out" in str(e.reason):
                raise LLMTimeout(f"{model}: no answer within {first:.0f}s")
            if self._wait_back(90):  # the server restarted (brew services / another tool): retry once it answers
                raise LLMError(f"ollama restarted during the request ({e.reason})")
            raise LLMUnavailable(f"ollama not reachable at {self.host}: {e.reason}")
        except (ConnectionError, http.client.HTTPException) as e:  # dropped mid-answer
            if self._wait_back(90):
                raise LLMError(f"ollama connection dropped ({e})")
            raise LLMUnavailable(f"ollama not reachable at {self.host}: {e}")
        if reason == "length":
            self.log(f"llm: output hit num_predict={max_tokens} ({model})")
            try:
                extract_json(text)
            except Exception:
                raise LLMError(f"answer cut off at num_predict={max_tokens} (done_reason=length)")
        return text

    def unload(self):
        """Free the models' memory (keep_alive 0) — before rendering, so Chrome/ffmpeg get the RAM."""
        for m in {self.model("strong"), self.model("fast")}:
            try:
                self._req("/api/generate", {"model": m, "keep_alive": 0}, timeout=20).read()
            except Exception:
                pass


# ----------------------------------------------------------------------------- Claude CLI
class ClaudeCLIBackend(Backend):
    name = "claude"

    def available(self):
        return shutil.which("claude") is not None

    def model(self, role):
        return self.s["claude_strong"] if role == "strong" else self.s["claude_fast"]

    def _chat(self, system, user, schema, role, temperature, max_tokens):
        exe = shutil.which("claude")
        if not exe:
            raise LLMUnavailable("claude CLI not on PATH")
        # Everything goes through stdin; argv holds only flags + the (non-secret) schema.
        cmd = [exe, "-p", "--output-format", "json", "--tools", "", "--no-session-persistence",
               "--model", self.model(role)]
        if schema is not None:
            cmd += ["--json-schema", json.dumps(schema)]
        prompt = f"{system}\n\n---\n\n{user}\n\nReply with the JSON object only."
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=self.s["timeout"])
        try:
            res = json.loads(r.stdout)
        except Exception:
            raise LLMError(f"claude CLI returned no JSON (exit {r.returncode}): {r.stderr[-300:]}")
        if isinstance(res, list):  # stream-ish array form
            res = next((x for x in reversed(res) if isinstance(x, dict) and x.get("type") == "result"), {})
        if res.get("is_error"):
            msg = str(res.get("result") or res.get("subtype"))
            if re.search(r"log ?in|auth|credit|subscription|quota|rate", msg, re.I):
                raise LLMUnavailable(f"claude CLI unavailable: {msg[:160]}")
            raise LLMError(f"claude CLI error: {msg[:300]}")
        if res.get("structured_output") is not None:
            return res["structured_output"]
        return res.get("result", "")


# ----------------------------------------------------------------------------- OpenAI-compatible
class OpenAIBackend(Backend):
    name = "openai"

    def __init__(self, settings, **kw):
        super().__init__(settings, **kw)
        self.base = (settings.get("openai_base") or "http://localhost:1234/v1").rstrip("/")

    def _headers(self):
        h = {"Content-Type": "application/json"}
        key = os.environ.get("STUDIO_OPENAI_KEY")
        if key:
            h["Authorization"] = "Bearer " + key
        return h

    def available(self):
        try:
            urllib.request.urlopen(urllib.request.Request(self.base + "/models", headers=self._headers()), timeout=3).read()
            return True
        except Exception:
            return False

    def model(self, role):
        m = self.s.get("openai_strong") if role == "strong" else (self.s.get("openai_fast") or self.s.get("openai_strong"))
        if m:
            return m
        try:
            data = json.loads(urllib.request.urlopen(urllib.request.Request(self.base + "/models", headers=self._headers()), timeout=5).read())
            return data["data"][0]["id"]
        except Exception:
            return "local-model"

    def _chat(self, system, user, schema, role, temperature, max_tokens):
        body = {"model": self.model(role), "temperature": temperature, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": with_schema(user, schema)}]}
        if schema is not None:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}
        req = urllib.request.Request(self.base + "/chat/completions", data=json.dumps(body).encode(), headers=self._headers())
        try:
            data = json.loads(urllib.request.urlopen(req, timeout=self.s["timeout"]).read())
        except urllib.error.HTTPError as e:
            if e.code == 400 and schema is not None and "response_format" in e.read().decode(errors="replace"):
                body.pop("response_format")  # server without structured output: rely on prompt + repair loop
                body["messages"][0]["content"] += "\nReply with JSON matching this schema:\n" + json.dumps(schema)
                req = urllib.request.Request(self.base + "/chat/completions", data=json.dumps(body).encode(), headers=self._headers())
                data = json.loads(urllib.request.urlopen(req, timeout=self.s["timeout"]).read())
            else:
                raise LLMError(f"openai-compatible HTTP {e.code}")
        except urllib.error.URLError as e:
            raise LLMUnavailable(f"openai-compatible server not reachable at {self.base}: {e.reason}")
        return data["choices"][0]["message"]["content"]


# ----------------------------------------------------------------------------- Anthropic API (user's own key)
def _claude_writer():
    try:
        from . import claude_writer
    except ImportError:
        import claude_writer
    return claude_writer


class AnthropicAPIBackend(Backend):
    """Claude through the Anthropic Messages API with the user's API key. Everything key- and money-related is
    director/claude_writer.py: key lookup (env ANTHROPIC_API_KEY or secrets/anthropic_api_key), client, redaction, the
    monthly ledger (state/writer_usage.json, writer.monthly_budget_usd) and the per-run token cap. A key that is rejected,
    the budget or the cap raises LLMUnavailable with a one-line reason; with a `fallback` (a callable returning the local
    backend) the run then prints one line and continues on the local model."""
    name = "api"

    def __init__(self, settings, writer=None, fallback=None, notice=None, **kw):
        super().__init__(settings, **kw)
        self.writer = writer if writer is not None else _claude_writer().ClaudeWriter(log=self.log, run_token_cap=self.s.get("api_run_token_cap"))
        self.fallback = fallback
        self.notice = notice or (lambda m: print(m, flush=True))
        self._local = None

    def available(self):
        return self.writer.available()[0]

    def reason(self):
        return self.writer.available()[1]

    def model(self, role):
        if self._local is not None:
            return self._local.model(role)
        return self.s.get("api_strong") or "claude-opus-5-5" if role == "strong" else self.s.get("api_fast") or "claude-haiku-5-5"

    def describe(self):
        return f"{self.name} (Anthropic API key; strong={self.model('strong')}, fast={self.model('fast')})"

    def _chat(self, system, user, schema, role, temperature, max_tokens):
        CW = _claude_writer()
        # structured outputs need an object root: wrap anything else and unwrap the answer
        wrap = None
        if schema is None:
            wrap, sch = "json", {"type": "object", "properties": {"json": {"type": "string"}}, "required": ["json"]}
        elif schema.get("type") != "object":
            wrap, sch = "value", {"type": "object", "properties": {"value": schema}, "required": ["value"]}
        else:
            sch = schema
        effort = (self.s.get("api_effort") or "medium") if role == "strong" else "low"
        err = None
        try:  # thinking counts toward max_tokens: leave room for it (billing is by tokens used, not by the cap)
            out = self.writer.ask("llm", [(system, True)], user, sch,
                                  max_tokens=max(16000, int(max_tokens) + 8000), effort=effort, model=self.model(role))
        except CW.Unavailable as e:
            err = (e.reason, e.fatal)
        if err:  # raised outside the except block: nothing from the SDK is chained
            if err[1]:
                raise LLMUnavailable(err[0])
            raise LLMError(err[0])
        if wrap == "json":
            return out.get("json", "")
        if wrap == "value":
            return out.get("value")
        return out

    def _use_local(self, reason):
        with self._lock:
            if self._local is None:
                self.notice(f"Claude API unavailable ({reason}), using local model")
                b = self.fallback()
                b.cache_dir = self.cache_dir
                self._local = b
        return self._local

    def ask_json(self, system, user, schema, role="strong", **kw):
        if self._local is None:
            try:
                return super().ask_json(system, user, schema, role=role, **kw)
            except LLMUnavailable as e:
                if self.fallback is None:
                    raise
                why = str(e)
            self._use_local(why)
        return self._local.ask_json(system, user, schema, role=role, **kw)

    def unload(self):
        if self._local is not None and hasattr(self._local, "unload"):
            self._local.unload()


# ----------------------------------------------------------------------------- selection
def claude_works(settings):
    """Cheap probe: is the claude CLI present and logged in?"""
    if not shutil.which("claude"):
        return False
    try:
        b = ClaudeCLIBackend(dict(settings, timeout=45))
        b.ask_json("You answer with JSON.", 'Return {"ok": true}.', {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]},
                   role="fast", retries=0, tag="probe")
        return True
    except Exception:
        return False


def get_backend(which=None, cache_dir=None, log=None, notice=None):
    """which: local|ollama|claude|api|openai|auto (None → prefs/env). `api` (alias claude-api) is the Anthropic API with the
    user's key; when it is unavailable (no key, budget reached) one line is printed and the local model is used instead.
    `auto` never picks `api`: API credits are spent only when it is chosen explicitly."""
    s = llm_settings()
    which = (which or s["backend"] or "auto").lower()
    kw = {"cache_dir": cache_dir, "log": log}
    if which in ("api", "claude-api"):
        b = AnthropicAPIBackend(s, fallback=lambda: get_backend("local", cache_dir=cache_dir, log=log), notice=notice, **kw)
        ok, why = b.writer.available()
        if not ok:
            b.notice(f"Claude API unavailable ({why}), using local model")
            return get_backend("local", cache_dir=cache_dir, log=log)
        return b
    if which in ("local", "ollama"):
        b = OllamaBackend(s, **kw)
        if not b.available():
            raise LLMUnavailable(f"Ollama is not running at {b.host}. Start it (`ollama serve` or the Ollama app) and pull a model: `studio models pull`.")
        if not b.installed():
            raise LLMUnavailable("Ollama has no models. Run `studio models` to see recommended ones, then `studio models pull qwen3:14b`.")
        return b
    if which == "claude":
        b = ClaudeCLIBackend(s, **kw)
        if not b.available():
            raise LLMUnavailable("claude CLI not found on PATH")
        return b
    if which == "openai":
        b = OpenAIBackend(s, **kw)
        if not b.available():
            raise LLMUnavailable(f"no OpenAI-compatible server at {b.base}")
        return b
    # auto: Claude when it works, else local Ollama, else an OpenAI-compatible server
    if claude_works(s):
        return ClaudeCLIBackend(s, **kw)
    o = OllamaBackend(s, **kw)
    if o.available() and o.installed():
        return o
    oa = OpenAIBackend(s, **kw)
    if s.get("openai_base") and oa.available():
        return oa
    raise LLMUnavailable("no LLM available: claude CLI not logged in, Ollama not running, no OpenAI-compatible server configured")

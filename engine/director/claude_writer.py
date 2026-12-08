"""Claude writer backend for the cartoon/comedy story pipeline (director/story.py), over the Anthropic Messages API.

Comedy scripts are written through Claude when an API key works; otherwise (no key, a rejected key, timeout, overload,
the monthly budget or the per-run token cap) the story pipeline continues on the local models and says so in ONE line:

    Claude writer unavailable (<reason>), using local model

Key lookup (first match wins; the key is never printed, logged or written anywhere by this module):
    1. env ANTHROPIC_API_KEY
    2. ~/VideoStudio/secrets/anthropic_api_key   (must be chmod 600: refused when group/world can read it)

Settings (~/VideoStudio/prefs.json, all optional):
    {"writer": {"mode": "auto|claude|local",            # story writer for comedy/cartoon shorts (default auto)
                "model": "claude-opus-5-5",              # premise, beats, shot script, rewrites
                "critic_model": "claude-opus-5-5",       # premise check + critic
                "effort": "high",                        # low|medium|high|xhigh|max (shot script and critic)
                "monthly_budget_usd": 40,                # spend guard (estimated from usage tokens)
                "run_token_cap": 400000}}                # tokens per short (input + cache + output)

Spend ledger: ~/VideoStudio/state/writer_usage.json (per month: estimated USD, tokens, calls). Prices are list prices
per million tokens (cache writes 1.25x input, cache reads at the model's cache-read price).

    python -m director.claude_writer --check     key found / not found, model, month spend (never the key)
    python -m director.claude_writer --ping      also asks the API whether the key and model work (free: models.retrieve)
"""
import json
import os
import re
import stat
import sys
import threading
import time
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
SECRET_FILE = HOME / "secrets" / "anthropic_api_key"
USAGE_FILE = HOME / "state" / "writer_usage.json"

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_CRITIC_MODEL = "claude-opus-5-5"
DEFAULT_EFFORT = "high"
DEFAULT_BUDGET_USD = 40.0
DEFAULT_RUN_TOKEN_CAP = 400_000
# $ per million tokens: (input, output, cache read). Cache writes (5-minute TTL) are billed at 1.25x input.
PRICES = {"claude-opus-5-5": (4.0, 20.0, 0.20), "claude-sonnet-5-5": (2.0, 10.0, 0.10), "claude-haiku-5-5": (0.10, 0.50, 0.01),
          "claude-opus-5": (5.0, 25.0, 0.50), "claude-sonnet-5": (2.0, 10.0, 0.20), "claude-fable-5-2": (8.0, 40.0, 0.20),
          "claude-opus-4-8": (5.0, 25.0, 0.50), "claude-sonnet-4-6": (3.0, 15.0, 0.30), "claude-haiku-4-5": (1.0, 5.0, 0.10)}
UNKNOWN_PRICE = (8.0, 40.0, 0.80)          # an unlisted model is costed high, never as free
EFFORTS = ("low", "medium", "high", "xhigh", "max")
COMEDY_FAMILIES = ("duo", "inkstory")      # + every low-poly preset; mathshort (educational) always stays local
KEY_RE = re.compile(r"sk-ant-[A-Za-z0-9_\-]{6,}")
NO_KEY_HINT = "no API key: set ANTHROPIC_API_KEY or save it with `python -m director.claude_writer --set-key`"


class Unavailable(Exception):
    """The Claude writer cannot be used (reason is safe to print: never contains the key)."""

    def __init__(self, reason, fatal=True):
        super().__init__(reason)
        self.reason = reason
        self.fatal = fatal


def _llm_unavailable():
    try:
        from .llm import LLMUnavailable
        return LLMUnavailable
    except Exception:
        return RuntimeError


# ---------------------------------------------------------------------------------------------- settings + key
def load_prefs():
    try:
        f = HOME / "prefs.json"
        return json.loads(f.read_text()) if f.exists() else {}
    except Exception:
        return {}


def settings(prefs=None):
    w = (prefs if prefs is not None else load_prefs()).get("writer") or {}
    if not isinstance(w, dict):
        w = {}
    eff = str(w.get("effort") or DEFAULT_EFFORT).lower()

    def num(k, d):
        try:
            return float(w.get(k)) if w.get(k) is not None else d
        except (TypeError, ValueError):
            return d
    return {"mode": str(w.get("mode") or "auto").lower(), "model": str(w.get("model") or DEFAULT_MODEL),
            "critic_model": str(w.get("critic_model") or w.get("model") or DEFAULT_CRITIC_MODEL),
            "effort": eff if eff in EFFORTS else DEFAULT_EFFORT,
            "monthly_budget_usd": num("monthly_budget_usd", DEFAULT_BUDGET_USD), "run_token_cap": int(num("run_token_cap", DEFAULT_RUN_TOKEN_CAP))}


def redact(text, key=None):
    """Remove the key (and anything key-shaped) from a message."""
    s = str(text or "")
    if key:
        s = s.replace(key, "[redacted]")
    return KEY_RE.sub("sk-ant-[redacted]", s)


def find_key(env=None, secret_file=None):
    """-> (key or None, source, problem). source: 'env' | 'file' | None. problem: a printable reason when no usable key."""
    env = os.environ if env is None else env
    k = (env.get("ANTHROPIC_API_KEY") or "").strip()
    if k:
        return k, "env", None
    f = Path(secret_file or SECRET_FILE)
    if not f.exists():
        return None, None, NO_KEY_HINT
    try:
        mode = f.stat().st_mode
    except OSError as e:
        return None, None, f"cannot read {f} ({e.__class__.__name__})"
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        return None, None, f"{f} is readable by other users: run `chmod 600 {f}` (refusing to use it)"
    try:
        k = f.read_text().strip()
    except OSError as e:
        return None, None, f"cannot read {f} ({e.__class__.__name__})"
    if not k:
        return None, None, f"{f} is empty"
    return k, "file", None


def save_key(key, secret_file=None):
    """Write the key to the secrets file with mode 600 (the directory 700). Never echoes it."""
    f = Path(secret_file or SECRET_FILE)
    f.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(f.parent, 0o700)
    fd = os.open(str(f), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as h:
        h.write(key.strip() + "\n")
    os.chmod(f, 0o600)
    return f


def wants_claude(style, requested=None, prefs=None):
    """Writer choice for a story style -> 'claude' | 'local'. requested: claude|local|auto|None (None: prefs writer.mode, default auto).
    auto = Claude for the comedy/cartoon styles (low-poly presets, duo, inkstory) when a key works; mathshort stays local."""
    req = str(requested or os.environ.get("STUDIO_WRITER") or settings(prefs)["mode"] or "auto").lower()
    if req not in ("claude", "local", "auto"):
        req = "auto"
    if req == "local" or str(style or "") == "mathshort":
        return "local"
    return "claude"


# ---------------------------------------------------------------------------------------------- spend ledger
def price(model):
    m = str(model or "")
    if m in PRICES:
        return PRICES[m]
    for k, v in PRICES.items():
        if m.startswith(k):
            return v
    return UNKNOWN_PRICE


def cost_usd(model, usage):
    """usage: an SDK Usage or a dict with input_tokens, output_tokens, cache_creation_input_tokens, cache_read_input_tokens."""
    g = (lambda k: int((usage.get(k) if isinstance(usage, dict) else getattr(usage, k, 0)) or 0))
    pin, pout, pread = price(model)
    return (g("input_tokens") * pin + g("cache_creation_input_tokens") * pin * 1.25 + g("cache_read_input_tokens") * pread
            + g("output_tokens") * pout) / 1e6


def tokens_of(usage):
    g = (lambda k: int((usage.get(k) if isinstance(usage, dict) else getattr(usage, k, 0)) or 0))
    return sum(g(k) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))


_LEDGER_LOCK = threading.Lock()


class Ledger:
    """Monthly spend counter in state/writer_usage.json (estimated USD from usage tokens)."""

    def __init__(self, path=None, clock=time.time):
        self.path = Path(path or USAGE_FILE)
        self.clock = clock

    def month(self):
        return time.strftime("%Y-%m", time.localtime(self.clock()))

    def load(self):
        try:
            d = json.loads(self.path.read_text())
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def spent(self):
        return float(((self.load().get("months") or {}).get(self.month()) or {}).get("usd") or 0.0)

    def add(self, model, usage, job=""):
        with _LEDGER_LOCK:   # the director runs LLM calls in parallel threads: no lost updates
            return self._add(model, usage, job)

    def _add(self, model, usage, job=""):
        d = self.load()
        m = d.setdefault("months", {}).setdefault(self.month(), {"usd": 0.0, "calls": 0, "tokens": 0, "by_model": {}})
        usd = cost_usd(model, usage)
        m["usd"] = round(float(m.get("usd") or 0) + usd, 6)
        m["calls"] = int(m.get("calls") or 0) + 1
        m["tokens"] = int(m.get("tokens") or 0) + tokens_of(usage)
        bm = m.setdefault("by_model", {}).setdefault(str(model), {"usd": 0.0, "calls": 0})
        bm["usd"] = round(float(bm["usd"]) + usd, 6)
        bm["calls"] += 1
        d["updated"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(self.clock()))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1))
        os.replace(tmp, self.path)
        return usd


# ---------------------------------------------------------------------------------------------- schema for structured outputs
_DROP = {"minItems", "maxItems", "minimum", "maximum", "minLength", "maxLength", "exclusiveMinimum", "exclusiveMaximum", "pattern", "format",
         "description", "default", "uniqueItems", "multipleOf"}


def strict_schema(schema):
    """Pipeline JSON schema -> one structured outputs accepts: additionalProperties false on every object, numeric/length bounds
    removed (the pipeline's deterministic checks enforce counts and lengths afterwards)."""
    if isinstance(schema, list):
        return [strict_schema(x) for x in schema]
    if not isinstance(schema, dict):
        return schema
    out = {}
    for k, v in schema.items():
        if k in _DROP:
            continue
        if k == "properties":
            out[k] = {pk: strict_schema(pv) for pk, pv in v.items()}
        elif k in ("items", "anyOf", "allOf", "oneOf"):
            out[k] = strict_schema(v)
        else:
            out[k] = v
    if out.get("type") == "object" or "properties" in out:
        out["additionalProperties"] = False
        out.setdefault("properties", {})
    return out


# ---------------------------------------------------------------------------------------------- the writer
class ClaudeWriter:
    """ask(job, system_blocks, user, schema) -> dict. system_blocks: [(text, cache: bool)]: the static house style + kit
    are cached (prompt caching), so the ~8 calls of one short pay for them once."""

    CRITIC_JOBS = ("critique", "check")

    def __init__(self, model=None, critic_model=None, effort=None, client=None, log=print, budget_usd=None, run_token_cap=None,
                 ledger=None, env=None, secret_file=None, prefs=None):
        s = settings(prefs)
        self.model = model or s["model"]
        self.critic_model = critic_model or s["critic_model"]
        self.effort = effort or s["effort"]
        self.budget = float(budget_usd if budget_usd is not None else s["monthly_budget_usd"])
        self.cap = int(run_token_cap if run_token_cap is not None else s["run_token_cap"])
        self.ledger = ledger or Ledger()
        self.log = log
        self.run_tokens = 0
        self.run_usd = 0.0
        self.calls = []                  # [{job, model, tokens, usd, cache_read, secs}] (no prompt text, no key)
        self.disabled = None             # reason once the writer fell over (for the rest of the run)
        self._client = client
        self._key_problem = None
        self._key_source = "injected" if client is not None else None
        if client is None:
            key, src, prob = find_key(env, secret_file)
            self._key_source, self._key_problem = src, prob
            if key:
                self._client = self._make_client(key)
            del key

    def __repr__(self):
        return f"ClaudeWriter(model={self.model!r}, critic={self.critic_model!r}, key={'yes' if self._client else 'no'})"

    def _make_client(self, key):
        try:
            import anthropic
        except ImportError:
            self._key_problem = "the anthropic SDK is not installed in the studio venv"
            return None
        return anthropic.Anthropic(api_key=key, max_retries=2, timeout=240.0)

    def available(self):
        """-> (ok, reason)."""
        if self.disabled:
            return False, self.disabled
        if self._client is None:
            return False, self._key_problem or NO_KEY_HINT
        spent = self.ledger.spent()
        if spent >= self.budget:
            return False, f"monthly writer budget reached: ${spent:.2f} of ${self.budget:.2f} (writer.monthly_budget_usd in prefs.json)"
        return True, None

    def model_for(self, job):
        return self.critic_model if job in self.CRITIC_JOBS else self.model

    def _fail(self, reason, fatal=True):
        reason = redact(reason)
        if fatal:
            self.disabled = reason
        raise Unavailable(reason, fatal)

    def ask(self, job, system_blocks, user, schema, max_tokens=16000, effort=None, model=None):
        ok, why = self.available()
        if not ok:
            raise Unavailable(why)
        if self.run_tokens >= self.cap:
            self._fail(f"per-run token cap reached ({self.run_tokens} of {self.cap} tokens)")
        model = model or self.model_for(job)
        system = []
        for text, cache in system_blocks:
            b = {"type": "text", "text": text}
            if cache:
                b["cache_control"] = {"type": "ephemeral"}
            system.append(b)
        eff = effort or (self.effort if job in ("draft", "critique", "premise") else ("medium" if self.effort in ("high", "xhigh", "max") else self.effort))
        kw = dict(model=model, max_tokens=int(max_tokens), system=system, messages=[{"role": "user", "content": user}],
                  output_config={"effort": eff, "format": {"type": "json_schema", "schema": strict_schema(schema)}})
        t0 = time.time()
        try:
            import anthropic as A
        except ImportError:
            A = None
        err, r = None, None
        try:
            r = self._client.messages.create(**kw)
        except Exception as e:  # map every SDK error to one printable reason; the key never reaches the message
            err = self._reason(e, A, model)
        if err:   # raised outside the except block: no SDK exception is chained into a traceback
            self._fail(err)
        usage = getattr(r, "usage", None)
        usd = 0.0
        if usage is not None:
            usd = self.ledger.add(getattr(r, "model", None) or model, usage, job)
            self.run_tokens += tokens_of(usage)
            self.run_usd += usd
        self.calls.append({"job": job, "model": model, "tokens": tokens_of(usage) if usage is not None else 0, "usd": round(usd, 4),
                           "cache_read": int(getattr(usage, "cache_read_input_tokens", 0) or 0) if usage is not None else 0,
                           "secs": round(time.time() - t0, 1), "stop": getattr(r, "stop_reason", None)})
        stop = getattr(r, "stop_reason", None)
        if stop == "refusal":
            self._fail("the model declined this request", fatal=False)
        text = "".join(getattr(b, "text", "") for b in (getattr(r, "content", None) or []) if getattr(b, "type", "") == "text")
        if stop == "max_tokens":
            self._fail(f"the answer was cut off at max_tokens={max_tokens}", fatal=False)
        try:
            out = json.loads(text)
        except (TypeError, ValueError):
            m = re.search(r"\{.*\}", text or "", re.S)
            try:
                out = json.loads(m.group(0)) if m else None
            except ValueError:
                out = None
        if not isinstance(out, dict):
            self._fail("the answer was not valid JSON", fatal=False)
        return out

    @staticmethod
    def _reason(e, A, model):
        name = e.__class__.__name__
        if A is not None:
            if isinstance(e, A.AuthenticationError):
                return "API key rejected (401)"
            if isinstance(e, A.PermissionDeniedError):
                return "API key not allowed to use this model (403)"
            if isinstance(e, A.NotFoundError):
                return f"model {model} not found (404): set writer.model in prefs.json"
            if getattr(A, "PaymentRequiredError", None) and isinstance(e, A.PaymentRequiredError):
                return "the API account is out of credits (402)"
            if isinstance(e, A.RateLimitError):
                return "rate limited (429) after retries"
            if isinstance(e, A.APITimeoutError):
                return "the API timed out"
            if isinstance(e, A.APIConnectionError):
                return "cannot reach the API (network)"
            if isinstance(e, A.BadRequestError):
                return "request rejected (400): " + redact(getattr(e, "message", "") or str(e))[:160]
            if isinstance(e, A.APIStatusError):
                code = getattr(e, "status_code", 0) or 0
                if code in (529,) or "overload" in str(e).lower():
                    return "the API is overloaded (529)"
                return f"API error ({code})"
        low = str(e).lower()
        if "timeout" in name.lower() or "timed out" in low:
            return "the API timed out"
        if "overload" in low or "529" in low:
            return "the API is overloaded (529)"
        if "401" in low or "authentication" in name.lower():
            return "API key rejected (401)"
        return f"{name}: {redact(str(e))[:120]}"

    def report(self):
        return {"model": self.model, "critic_model": self.critic_model, "effort": self.effort, "calls": self.calls,
                "run_tokens": self.run_tokens, "run_usd_est": round(self.run_usd, 4), "disabled": self.disabled}


def for_story(style, requested=None, log=print, client=None, prefs=None, **kw):
    """-> (ClaudeWriter or None, note). None means the local writer; note is the one line to show (or None when local was asked)."""
    if wants_claude(style, requested, prefs) != "claude":
        return None, None
    w = ClaudeWriter(client=client, log=log, prefs=prefs, **kw)
    ok, why = w.available()
    if not ok:
        return None, f"Claude writer unavailable ({why}), using local model"
    return w, None


# ---------------------------------------------------------------------------------------------- CLI
def _check(ping=False):
    s = settings()
    key, src, prob = find_key()
    led = Ledger()
    print(f"key:          {'found (' + ('env ANTHROPIC_API_KEY' if src == 'env' else str(SECRET_FILE)) + ')' if key else 'not found'}")
    if prob:
        print(f"              {prob}")
    print(f"mode:         {s['mode']} (comedy/cartoon shorts; mathshort always local)")
    print(f"model:        {s['model']}  critic: {s['critic_model']}  effort: {s['effort']}")
    print(f"month spend:  ${led.spent():.2f} of ${s['monthly_budget_usd']:.2f} ({led.month()}, estimated from usage tokens; {USAGE_FILE})")
    print(f"run cap:      {s['run_token_cap']} tokens per short")
    try:
        import anthropic
        print(f"sdk:          anthropic {anthropic.__version__}")
    except ImportError:
        print("sdk:          NOT INSTALLED (uv pip install --python ~/VideoStudio/.venv/bin/python anthropic)")
        return 1
    if ping and key:
        try:
            c = anthropic.Anthropic(api_key=key, max_retries=1, timeout=20.0)
            for m in dict.fromkeys([s["model"], s["critic_model"]]):
                info = c.models.retrieve(m)
                print(f"ping:         {m} ok ({getattr(info, 'display_name', '') or 'available'})")
        except Exception as e:
            print("ping:         failed: " + ClaudeWriter._reason(e, anthropic, s["model"]))
            return 1
    del key
    return 0


def _set_key():
    """Read the key from the clipboard (macOS pbpaste) or a hidden prompt; never echoed, never in shell history."""
    import getpass
    import subprocess
    key = ""
    if "--from-clipboard" in sys.argv:
        try:
            key = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=5).stdout.strip()
        except Exception:
            key = ""
        if not KEY_RE.fullmatch(key or ""):
            print("the clipboard does not hold an Anthropic API key (sk-ant-...)")
            return 1
    else:
        key = getpass.getpass("Anthropic API key (input hidden): ").strip()
    if not key:
        print("nothing saved")
        return 1
    f = save_key(key)
    del key
    if "--from-clipboard" in sys.argv:
        try:
            subprocess.run(["pbcopy"], input="", text=True, timeout=5)
        except Exception:
            pass
    print(f"saved to {f} (mode 600). Check with: python -m director.claude_writer --check --ping")
    return 0


if __name__ == "__main__":
    if "--set-key" in sys.argv:
        sys.exit(_set_key())
    sys.exit(_check(ping="--ping" in sys.argv))

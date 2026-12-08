"""Optional natural engine: Qwen3-TTS (Alibaba Qwen, Apache-2.0 code and weights), free and local.

Installed apart from the studio: its own venv at ~/VideoStudio/tools/tts-qwen3/.venv (PyPI `qwen-tts`, PyTorch on
the Apple GPU via MPS) and the official weights under ~/VideoStudio/models/qwen3-tts/ (Qwen/Qwen3-TTS-12Hz-1.7B-
VoiceDesign, Qwen/Qwen3-TTS-12Hz-0.6B-Base). This module runs voice/qwen_worker.py in that venv as a subprocess
(one per studio process, models loaded once) and nothing here makes a network call.

Voices are described in words, like casting a person ("persona" in a preset): the VoiceDesign model speaks a fixed
reference sentence in that voice once (cached under ~/VideoStudio/cache/qwen-voices/), then every line is spoken by
the Base model prompted with that synthetic reference, so a character keeps the same voice across lines ("design
then clone", Qwen's documented workflow; the reference is always model-generated, never a recording of a person).
qmode "design" instead speaks each line with VoiceDesign directly (persona + the line's momentary style; more
expressive, but the timbre can drift a little between lines).

No durations come back, so word/phoneme times come from voice/align.py (whisper word timestamps, proportional
fallback). If the words whisper hears match less than 85 % of the line (a skipped or garbled phrase), the line is
re-spoken once with another seed and the better take is kept. Not installed / worker failure -> QwenUnavailable,
and glue falls back to the preset's Kokoro "fallback" voice."""
import hashlib, json, os, re, subprocess, sys, tempfile, threading, time
from pathlib import Path

import numpy as np

from . import align

SR = 24000
MODEL_ID = "qwen3-tts-12hz:vd-1.7b+base-0.6b"
REF_TEXT = ("Okay, so this is just me, talking normally. Nothing scripted, nothing special. "
            "I'm telling you about my week, and honestly, it was a pretty ordinary one.")
_lock = threading.Lock()
_W = {}
LOG = []  # one-line notices (fallbacks) for the caller to show


class QwenUnavailable(RuntimeError):
    pass


def home():
    return Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()


def tool_python():
    return Path(os.environ.get("STUDIO_QWEN_PY") or home() / "tools" / "tts-qwen3" / ".venv" / "bin" / "python")


def models_dir():
    return Path(os.environ.get("STUDIO_QWEN_MODELS") or home() / "models" / "qwen3-tts")


def status():
    """(ok, reason) without starting anything."""
    if os.environ.get("STUDIO_QWEN") == "0":
        return False, "disabled (STUDIO_QWEN=0)"
    if not tool_python().exists():
        return False, "not installed (no ~/VideoStudio/tools/tts-qwen3 venv)"
    for d in ("Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Qwen3-TTS-12Hz-0.6B-Base"):
        if not (models_dir() / d / "model.safetensors").exists():
            return False, f"model {d} not downloaded"
    return True, "installed"


def available():
    return status()[0]


def model_id():
    return MODEL_ID


class Worker:
    def __init__(self):
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "TMPDIR", "LANG", "STUDIO_QWEN_DEVICE")}
        env.update(STUDIO_QWEN_MODELS=str(models_dir()), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   HF_HUB_DISABLE_TELEMETRY="1", PYTORCH_ENABLE_MPS_FALLBACK="1", TOKENIZERS_PARALLELISM="false")
        script = Path(__file__).with_name("qwen_worker.py")
        self.p = subprocess.Popen([str(tool_python()), "-I", str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL if not os.environ.get("STUDIO_QWEN_DEBUG") else None,
                                  text=True, bufsize=1, env=env)
        self.lock = threading.Lock()

    def call(self, req, timeout=600):
        with self.lock:
            if self.p.poll() is not None:
                raise QwenUnavailable("worker exited")
            self.p.stdin.write(json.dumps(req) + "\n")
            self.p.stdin.flush()
            out = []
            t = threading.Thread(target=lambda: out.append(self.p.stdout.readline()), daemon=True)
            t.start()
            t.join(timeout)
            if not out or not out[0]:
                self.p.kill()
                raise QwenUnavailable("worker timed out" if not out else "worker exited")
            rep = json.loads(out[0])
            _idle_close(self)
            if not rep.get("ok"):
                raise QwenUnavailable(rep.get("error") or "worker error")
            return rep


IDLE_S = float(os.environ.get("STUDIO_QWEN_IDLE", "180"))


def _idle_close(w):
    """Stop the worker (and free its ~5 GB of model memory) after IDLE_S seconds without a request; the next
    request starts a new one. Matters for the long-running app server."""
    t = getattr(w, "_timer", None)
    if t:
        t.cancel()

    def close():
        with _lock:
            if _W.get("w") is w and not w.lock.locked():
                _W.pop("w", None)
                try:
                    w.p.stdin.close()
                except OSError:
                    pass
    w._timer = threading.Timer(IDLE_S, close)
    w._timer.daemon = True
    w._timer.start()


def worker():
    with _lock:
        w = _W.get("w")
        if w is None or w.p.poll() is not None:
            ok, why = status()
            if not ok:
                raise QwenUnavailable(why)
            w = _W["w"] = Worker()
        return w


def _read(path):
    import wave
    with wave.open(str(path)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
    if sr != SR:
        from . import dsp
        x = dsp.resample(x, sr, SR).astype(np.float32)
    return x


def _h(*a):
    return hashlib.sha1(json.dumps(a, sort_keys=True).encode()).hexdigest()[:16]


def reference(persona, seed=7, w=None):
    """Cached reference clip (wav path) of the designed voice for `persona`."""
    d = home() / "cache" / "qwen-voices"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{_h(MODEL_ID, persona, seed, REF_TEXT)}.wav"
    if not p.exists():
        (w or worker()).call({"op": "design", "text": REF_TEXT, "instruct": persona, "seed": int(seed), "out": str(p)})
    return p


def chunks(say, max_words=60):
    """Split long lines at sentence ends (each chunk <= ~max_words) so no request nears the model's token limit."""
    sents = re.findall(r"\S.*?(?:[.!?…](?=\s|$)|$)", say)
    out, cur = [], []
    for s in sents:
        if cur and len(" ".join(cur + [s]).split()) > max_words:
            out.append(" ".join(cur)); cur = []
        cur.append(s)
    if cur:
        out.append(" ".join(cur))
    return [c for c in out if c.strip()] or [say]


def _speak(w, text, cfg, seed, td):
    persona = cfg.get("persona") or ""
    parts = []
    for i, c in enumerate(chunks(text)):
        out = os.path.join(td, f"c{i}-{seed}.wav")
        if cfg.get("qmode") == "design":
            ins = persona + (f" In this line: {cfg['line_style']}." if cfg.get("line_style") else "")
            w.call({"op": "design", "text": c, "instruct": ins.strip(), "seed": seed, "out": out})
        else:
            ref = reference(persona, int(cfg.get("seed", 7)), w)
            w.call({"op": "clone", "text": c, "ref_wav": str(ref), "ref_text": REF_TEXT, "seed": seed, "out": out})
        x = _read(out)
        parts += [x, np.zeros(int(0.12 * SR), np.float32)] if i else [x]
    return np.concatenate(parts)


def synth(say, words, cfg):
    """-> (audio float32 @24k, spans [(s, e)] per spoken word, phones [[sym, s, e, wi]]). Raises QwenUnavailable."""
    w = worker()
    seed = int(cfg.get("seed", 7))
    best = None
    with tempfile.TemporaryDirectory(prefix="qwen-") as td:
        for attempt in range(2):
            audio = _speak(w, say, cfg, seed + attempt * 101, td)
            spans, phones, got = align.spans_for(audio, words)
            if best is None or (got or 0) > (best[3] or 0):
                best = (audio, spans, phones, got)
            if got is None or got >= 0.85:
                break
            LOG.append(f"Qwen3-TTS take matched {got:.0%} of the words; re-speaking once with another seed")
    audio, spans, phones, _ = best
    return audio, [tuple(s) for s in spans], phones


def check():
    """Human-readable install status (python -m voice.qwen_engine --check)."""
    ok, why = status()
    lines = [f"Qwen3-TTS: {why}", f"  venv:   {tool_python()}", f"  models: {models_dir()}"]
    if ok:
        t = time.time()
        rep = worker().call({"op": "ping"}, timeout=120)
        lines.append(f"  worker: ok ({time.time() - t:.1f}s) design={rep.get('design')} base={rep.get('base')}")
    return ok, "\n".join(lines)


def _samples(outdir, only=None):
    """Render the A/B lines with every Qwen preset (python -m voice.qwen_engine --samples DIR [--only a,b])."""
    from . import glue, presets, render
    from .normalize import markup
    import wave
    lines = {"explain": "Okay, so here's the thing nobody tells you about compound interest. It starts slow, and then it doesn't.",
             "story": "I put my entire savings into a vending machine. Honestly? Best decision of my life.",
             "town": "In this town, every house has to keep exactly one rubber duck in the window. Nobody remembers why.",
             "metme": "I had just sold my car. I was sleeping on a friend's couch. You met me at a very strange time in my life."}
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    for name, p in presets.PRESETS.items():
        if p.get("engine") != "qwen" or (only and name not in only):
            continue
        for lid, text in lines.items():
            job = glue.plan({}, text, {"preset": name}, [markup(text)[0]])
            t = time.time()
            clip = np.concatenate([c for c, _, _ in render.render_line(job)])
            f = outdir / f"{name}__{lid}.wav"
            with wave.open(str(f), "wb") as wv:
                wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(SR)
                wv.writeframes((np.clip(clip, -1, 1) * 32767).astype("<i2").tobytes())
            print(f"{f}  {len(clip) / SR:.1f}s audio in {time.time() - t:.1f}s", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--status" in a:  # read-only, starts nothing (the app's Voices page)
        ok, why = status()
        print(json.dumps({"installed": ok, "reason": why, "engine": "Qwen3-TTS", "model": MODEL_ID}))
        sys.exit(0)
    if "--samples" in a:
        _samples(a[a.index("--samples") + 1], a[a.index("--only") + 1].split(",") if "--only" in a else None)
    else:
        ok, msg = check()
        print(msg)
        sys.exit(0 if ok else 1)

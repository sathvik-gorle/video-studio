"""Qwen3-TTS worker. Runs inside its own venv (~/VideoStudio/tools/tts-qwen3/.venv, official `qwen-tts` package),
never in the studio venv; engine/voice/qwen_engine.py starts it with `python -I` and talks JSON lines over stdin/stdout.

Requests (one JSON object per line):
  {"op": "ping"}
  {"op": "design", "text": ..., "instruct": ..., "seed": 7, "out": "/abs/file.wav"}     VoiceDesign 1.7B
  {"op": "clone", "text": ..., "ref_wav": ..., "ref_text": ..., "seed": 7, "out": ...}  Base 0.6B, prompted with a
       reference clip that the VoiceDesign model generated (a synthetic, text-described voice: never a real person)
Reply: {"ok": true, "sr": 24000, "dur": s, "secs": s} or {"ok": false, "error": "..."}.
Models load lazily from STUDIO_QWEN_MODELS (local folders only; HF_HUB_OFFLINE is set, nothing is downloaded)."""
import json, os, sys, time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
_proto = os.fdopen(os.dup(1), "w", buffering=1)  # protocol channel; everything the libraries print goes to stderr
os.dup2(2, 1)
sys.stdout = sys.stderr

MODELS = os.environ.get("STUDIO_QWEN_MODELS") or os.path.expanduser("~/VideoStudio/models/qwen3-tts")
DESIGN = os.path.join(MODELS, "Qwen3-TTS-12Hz-1.7B-VoiceDesign")
BASE = os.path.join(MODELS, "Qwen3-TTS-12Hz-0.6B-Base")
_M = {}
_PROMPTS = {}


def _load(path):
    if path not in _M:
        import torch
        from qwen_tts import Qwen3TTSModel
        dev = os.environ.get("STUDIO_QWEN_DEVICE") or ("mps" if torch.backends.mps.is_available() else "cpu")
        dt = torch.bfloat16 if dev != "cpu" else torch.float32
        _M[path] = Qwen3TTSModel.from_pretrained(path, device_map=dev, dtype=dt, attn_implementation="sdpa")
    return _M[path]


def _write(path, wav, sr):
    import numpy as np, wave
    x = np.clip(np.asarray(wav, dtype=np.float32), -1, 1)
    tmp = path + ".part"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(sr))
        w.writeframes((x * 32767).astype("<i2").tobytes())
    os.replace(tmp, path)
    return len(x) / sr


def handle(req):
    import torch
    op = req.get("op")
    if op == "ping":
        return {"ok": True, "design": os.path.isdir(DESIGN), "base": os.path.isdir(BASE)}
    torch.manual_seed(int(req.get("seed", 7)))
    t = time.time()
    kw = {"max_new_tokens": int(req.get("max_new_tokens", 2048))}
    if op == "design":
        wavs, sr = _load(DESIGN).generate_voice_design(text=req["text"], language="English",
                                                       instruct=req.get("instruct") or "", **kw)
    elif op == "clone":
        m = _load(BASE)
        k = (req["ref_wav"], req["ref_text"])
        if k not in _PROMPTS:
            _PROMPTS[k] = m.create_voice_clone_prompt(ref_audio=req["ref_wav"], ref_text=req["ref_text"])
        wavs, sr = m.generate_voice_clone(text=req["text"], language="English", voice_clone_prompt=_PROMPTS[k], **kw)
    else:
        return {"ok": False, "error": f"unknown op {op!r}"}
    dur = _write(req["out"], wavs[0], sr)
    return {"ok": True, "sr": int(sr), "dur": round(dur, 3), "secs": round(time.time() - t, 3)}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            rep = handle(json.loads(line))
        except Exception as e:  # report, keep serving
            rep = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}"}
        _proto.write(json.dumps(rep) + "\n")
        _proto.flush()


if __name__ == "__main__":
    main()

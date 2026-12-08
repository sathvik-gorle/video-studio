"""Optional second engine: Phonon 31M (Gradium, Apache-2.0 weights and voices, `pip install ptts`, no torch).

Select with  "voice": {"engine": "phonon", "voice": "Easton"}  (or a preset whose engine is phonon). About 100
stock catalog voices (names like Easton, Harper, Miles; `voices()` lists the English ones). 24 kHz output, fixed seed
(deterministic). Phonon reports no durations, so word times come from a whisper alignment of the line (mlx-whisper,
already used by `studio transcribe`), mapped onto the normaliser's spoken words; words whisper misses are spread
over the speech between their neighbours, and phonemes are an even split of each word's espeak phonemes across the
word (good enough for mouth shapes, not for phonetics). Weights download once from the official Hugging Face repo
(gradium/phonon-31m-en, pinned revision) into ~/VideoStudio/models/hf."""
import difflib, os, re, threading
from pathlib import Path

import numpy as np

from . import normalize

SR = 24000
MODEL = "hf://gradium/phonon-31m-en@92741c5b07d085ff840e26fea8ce43110b87852f"
CATALOG = "hf://gradium/phonon-voices@da6c9ec0d47be8df5c87c730a3aa97187f3229c3"
_lock = threading.Lock()
_slock = threading.Lock()
_ENG = {}


def _hf_dir():
    return Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser() / "models" / "hf"


_FILES = {"gradium/phonon-31m-en": ["config.json", "tokenizer.json", "model.safetensors", "model.q8.gguf",
                                    "default-voice.safetensors"]}  # only what the q8_0 CPU path reads (~167 MB)


def _local(uri):
    """hf://owner/name@rev -> local snapshot dir under ~/VideoStudio/models/hf (downloaded once from the official
    repo at the pinned revision). Uses an explicit cache_dir instead of HF_HUB_CACHE, so other Hugging Face users in
    the process (mlx-whisper) keep their own cache."""
    from huggingface_hub import snapshot_download
    repo, rev = uri[len("hf://"):].split("@")
    return snapshot_download(repo, revision=rev, cache_dir=str(_hf_dir()), allow_patterns=_FILES.get(repo))


def available():
    try:
        import importlib.util
        return importlib.util.find_spec("ptts") is not None
    except Exception:
        return False


def model_id():
    return "phonon-31m-en@92741c5:q8_0"


def get(threads=None, slot=0):
    """One shared model per process (it runs ~50x real time on 8 CPU threads, so more copies only cost load time)."""
    with _lock:
        k = 0
        threads = threads and max(int(threads), 8)
        if k not in _ENG:
            import ptts
            if threads:
                ptts.set_num_threads(int(threads))
            _ENG[k] = ptts.TTS(_local(MODEL), lang="en", quant="q8_0", device="cpu", voice_catalog=_local(CATALOG))
        return _ENG[k]


def voices():
    import ptts
    return [v for v in ptts.catalog_voices(_local(CATALOG)) if str(v.get("language", "en")).startswith("en")]


_TOK = []


def _phonemes(word, lang="en-us"):
    try:
        if not _TOK:
            from kokoro_onnx.tokenizer import Tokenizer
            _TOK.append(Tokenizer())
        ph = _TOK[0].phonemize(word, lang)
        return [c for c in ph if c not in " ˈˌː,.;:!?\"()“”…—"]
    except Exception:
        pass
    return list(re.sub(r"[^a-z]", "", word.lower())) or ["ə"]


def _align(audio, words):
    """Spoken-word spans (samples) from a whisper pass; None where whisper gives nothing usable."""
    try:
        import mlx_whisper
    except ImportError:
        return [None] * len(words)
    with _wlock:
        return _align_locked(audio, words, mlx_whisper)


_wlock = threading.Lock()


def _align_locked(audio, words, mlx_whisper):
    import tempfile, wave
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "a.wav"
        with wave.open(str(p), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        r = mlx_whisper.transcribe(str(p), path_or_hf_repo=os.environ.get("STUDIO_WHISPER", "mlx-community/whisper-large-v3-turbo"),
                                   word_timestamps=True, language="en", condition_on_previous_text=False,
                                   initial_prompt=" ".join(words))
    hyp = []  # whisper words -> spoken tokens with an even share of the word's span
    for sg in r.get("segments", []):
        for w in sg.get("words", []):
            toks = [re.sub(r"[^a-z0-9']", "", t.lower()) for t in normalize.spoken(w["word"].strip())[0].split()]
            toks = [t for t in toks if t] or [""]
            s, e = float(w["start"]), float(w["end"])
            for i, t in enumerate(toks):
                hyp.append((t, s + (e - s) * i / len(toks), s + (e - s) * (i + 1) / len(toks)))
    ref = [re.sub(r"[^a-z0-9']", "", w.lower()) for w in words]
    out = [None] * len(words)
    sm = difflib.SequenceMatcher(a=ref, b=[h[0] for h in hyp], autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            out[a + k] = [int(hyp[b + k][1] * SR), int(hyp[b + k][2] * SR)]
    return out


def synth(say, words, voice, speed=1.0, threads=None, engine=None):
    """-> (audio float32 @24k, spans [(s, e)] per spoken word, phones [[sym, s, e, wi]])."""
    tts = engine or get(threads)
    with _slock:
        audio = np.asarray(tts.synth(say, voice=voice or "Easton"), dtype=np.float32)  # no rate control: speed only
    spans = _align(audio, words)
    # fill gaps: words without a whisper span share the speech between their neighbours by letter count
    n = len(words)
    k = 0
    while k < n:
        if spans[k] is not None:
            k += 1
            continue
        j = k
        while j < n and spans[j] is None:
            j += 1
        lo = spans[k - 1][1] if k > 0 else 0
        hi = spans[j][0] if j < n else len(audio)
        wt = [max(1, len(words[i])) for i in range(k, j)]
        tot, acc = sum(wt), 0
        for i, w in zip(range(k, j), wt):
            spans[i] = [int(lo + (hi - lo) * acc / tot), int(lo + (hi - lo) * (acc + w) / tot)]
            acc += w
        k = j
    for i in range(1, n):  # monotonic, non-overlapping
        spans[i][0] = max(spans[i][0], spans[i - 1][1] if spans[i - 1][1] <= spans[i][1] else spans[i][0])
        spans[i][1] = max(spans[i][1], spans[i][0])
    phones = []
    for wi, (s, e) in enumerate(spans):
        ph = _phonemes(words[wi])
        for q, p in enumerate(ph):
            phones.append([p, int(s + (e - s) * q / len(ph)), int(s + (e - s) * (q + 1) / len(ph)), wi])
    return audio, [tuple(s) for s in spans], phones

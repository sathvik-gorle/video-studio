"""Optional second engine: Phonon 31M (Gradium, Apache-2.0 weights and voices, `pip install ptts`, no torch).

Select with  "voice": {"engine": "phonon", "voice": "Easton"}  (or a preset whose engine is phonon). About 100
stock catalog voices (names like Easton, Harper, Miles; `voices()` lists the English ones). 24 kHz output, fixed seed
(deterministic). Phonon reports no durations, so word times come from a whisper alignment of the line (mlx-whisper,
already used by `studio transcribe`), mapped onto the normaliser's spoken words; words whisper misses are spread
over the speech between their neighbours, and phonemes are an even split of each word's espeak phonemes across the
word (good enough for mouth shapes, not for phonetics). Weights download once from the official Hugging Face repo
(gradium/phonon-31m-en, pinned revision) into ~/VideoStudio/models/hf."""
import os, threading
from pathlib import Path

import numpy as np

from . import align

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


def _phonemes(word, lang="en-us"):
    return align.phonemes(word, lang)


def _align(audio, words):
    """Spoken-word spans (samples) from a whisper pass; None where whisper gives nothing usable."""
    hyp = align.whisper_words(audio, words, SR)
    return align.match(hyp, words, SR) if hyp is not None else [None] * len(words)


def synth(say, words, voice, speed=1.0, threads=None, engine=None):
    """-> (audio float32 @24k, spans [(s, e)] per spoken word, phones [[sym, s, e, wi]])."""
    tts = engine or get(threads)
    with _slock:
        audio = np.asarray(tts.synth(say, voice=voice or "Easton"), dtype=np.float32)  # no rate control: speed only
    spans = align.fill(_align(audio, words), words, len(audio))
    return audio, [tuple(s) for s in spans], align.even_phones(spans, words)

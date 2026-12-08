"""Word and phoneme times for engines that report no durations (Phonon, Qwen3-TTS): a whisper pass on the line
(mlx-whisper, already used by `studio transcribe`) mapped onto the normaliser's spoken words; words whisper misses
share the speech between their neighbours by letter count (the proportional fallback, also used when mlx-whisper is
not installed); phonemes are an even split of each word's espeak phonemes across the word (good enough for mouth
shapes, not for phonetics)."""
import difflib, os, re, tempfile, threading, wave
from pathlib import Path

import numpy as np

from . import normalize

SR = 24000
_wlock = threading.Lock()
_TOK = []


def phonemes(word, lang="en-us"):
    try:
        if not _TOK:
            from kokoro_onnx.tokenizer import Tokenizer
            _TOK.append(Tokenizer())
        ph = _TOK[0].phonemize(word, lang)
        return [c for c in ph if c not in " ˈˌː,.;:!?\"()“”…—"]
    except Exception:
        pass
    return list(re.sub(r"[^a-z]", "", word.lower())) or ["ə"]


def _norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


def whisper_words(audio, words, sr=SR):
    """[(token, start_s, end_s)] from whisper word timestamps (spoken-form tokens), or None without mlx-whisper."""
    try:
        import mlx_whisper
    except ImportError:
        return None
    with _wlock, tempfile.TemporaryDirectory() as td:
        p = Path(td) / "a.wav"
        with wave.open(str(p), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        r = mlx_whisper.transcribe(str(p), path_or_hf_repo=os.environ.get("STUDIO_WHISPER", "mlx-community/whisper-large-v3-turbo"),
                                   word_timestamps=True, language="en", condition_on_previous_text=False,
                                   initial_prompt=" ".join(words))
    hyp = []  # whisper words -> spoken tokens with an even share of the word's span
    for sg in r.get("segments", []):
        for w in sg.get("words", []):
            toks = [_norm(t) for t in normalize.spoken(w["word"].strip())[0].split()]
            toks = [t for t in toks if t] or [""]
            s, e = float(w["start"]), float(w["end"])
            for i, t in enumerate(toks):
                hyp.append((t, s + (e - s) * i / len(toks), s + (e - s) * (i + 1) / len(toks)))
    return hyp


# whisper-large-v3-turbo word times run early: measured against Kokoro's own predicted word times on the same audio
# (2 voices x 3 lines, 60 words) starts were a median 85 ms early, ends 40 ms early.
EARLY_START, EARLY_END = 0.075, 0.035


def match(hyp, words, sr=SR):
    """Spans [s, e] (samples) per spoken word from whisper tokens; None where whisper gives nothing usable."""
    hyp = [(t, s + EARLY_START, max(s + EARLY_START + 0.02, e + EARLY_END)) for t, s, e in (hyp or [])]
    ref = [_norm(w) for w in words]
    out = [None] * len(words)
    if not hyp:
        return out
    sm = difflib.SequenceMatcher(a=ref, b=[h[0] for h in hyp], autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            out[a + k] = [int(hyp[b + k][1] * sr), int(hyp[b + k][2] * sr)]
    return out


def fill(spans, words, n_samples):
    """Words without a span share the time between their neighbours by letter count; spans made monotonic."""
    n = len(words)
    spans = [list(s) if s is not None else None for s in spans]
    k = 0
    while k < n:
        if spans[k] is not None:
            k += 1
            continue
        j = k
        while j < n and spans[j] is None:
            j += 1
        lo = spans[k - 1][1] if k > 0 else 0
        hi = spans[j][0] if j < n else n_samples
        hi = max(hi, lo)
        wt = [max(1, len(words[i])) for i in range(k, j)]
        tot, acc = sum(wt), 0
        for i, w in zip(range(k, j), wt):
            spans[i] = [int(lo + (hi - lo) * acc / tot), int(lo + (hi - lo) * (acc + w) / tot)]
            acc += w
        k = j
    for i in range(1, n):  # monotonic, non-overlapping
        spans[i][0] = max(spans[i][0], spans[i - 1][1] if spans[i - 1][1] <= spans[i][1] else spans[i][0])
        spans[i][1] = max(spans[i][1], spans[i][0])
    return spans


def even_phones(spans, words):
    phones = []
    for wi, (s, e) in enumerate(spans):
        ph = phonemes(words[wi])
        for q, p in enumerate(ph):
            phones.append([p, int(s + (e - s) * q / len(ph)), int(s + (e - s) * (q + 1) / len(ph)), wi])
    return phones


def spans_for(audio, words, sr=SR):
    """(spans, phones, matched_fraction) for a line's audio and its spoken words."""
    hyp = whisper_words(audio, words, sr)
    raw = match(hyp, words, sr) if hyp is not None else [None] * len(words)
    got = sum(s is not None for s in raw) / max(1, len(words)) if hyp is not None else None
    spans = fill(raw, words, len(audio))
    return spans, even_phones(spans, words), got

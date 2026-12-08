"""Kokoro-82M (ONNX) with predicted durations: whole-line synthesis that reports when every word and phoneme is
spoken. Needs the duration-output export (kokoro-onnx release model-files-v1.1, saved as
~/VideoStudio/models/kokoro-v1.0.timed.onnx); `available()` says whether it is installed."""
import os, re, threading
from pathlib import Path

import numpy as np

SR = 24000
LAG = 0.05  # s, model-time lag behind the audio at speed 1.0 (see synth)
MODEL_NAMES = ("kokoro-v1.0.timed.onnx",)
_PUNCT = set(",.;:!?…—\"()“”")
_lock = threading.Lock()
_ENGINES = {}


def models_dir():
    return Path(os.environ.get("KOKORO_DIR") or Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser() / "models")


def model_path():
    for n in MODEL_NAMES:
        p = models_dir() / n
        if p.exists():
            return p
    return None


def available():
    return model_path() is not None and (models_dir() / "voices-v1.0.bin").exists()


def model_id():
    """Identifies the model file for cache keys (name + size: changing the weights re-voices)."""
    p = model_path()
    return f"{p.name}:{p.stat().st_size}" if p else None


def get(threads=None, provider=None, slot=0):
    """One loaded engine per (threads, provider, slot) per process; slots let several sessions run concurrently
    (onnxruntime scales poorly past ~6 threads per session for Kokoro, so 3-6 sessions beat one big one)."""
    key = (threads, provider, slot)
    with _lock:
        if key not in _ENGINES:
            _ENGINES[key] = KokoroEngine(threads=threads, provider=provider)
        return _ENGINES[key]


class KokoroEngine:
    def __init__(self, threads=None, provider=None):
        import onnxruntime as rt
        from kokoro_onnx import Kokoro
        so = rt.SessionOptions()
        if threads:
            so.intra_op_num_threads = int(threads)
            so.inter_op_num_threads = 1
        so.graph_optimization_level = rt.GraphOptimizationLevel.ORT_ENABLE_ALL
        prov = [provider] if provider else ["CPUExecutionProvider"]
        sess = rt.InferenceSession(str(model_path()), so, providers=prov)
        self.k = Kokoro.from_session(sess, str(models_dir() / "voices-v1.0.bin"))
        if not self.k.has_timings:
            raise RuntimeError("Kokoro model has no duration output (need model-files-v1.1)")
        self.vocab = self.k.tokenizer.vocab
        self._packs = {}

    # ------------------------------------------------------------------ voices
    def voices(self):
        return sorted(self.k.voices.keys())

    def pack(self, spec):
        """Style pack for a voice id or a blend 'a:0.6+b:0.4' / 'a+b' (weights normalised). 'T/P' takes the timbre
        half of the style (dims 0-127, read by the decoder) from blend T and the prosody half (dims 128-255, read by
        the duration/pitch predictor: pitch level, intonation, rhythm) from blend P, e.g. 'am_liam/am_onyx' is
        Liam's voice colour with Onyx's low, flat delivery. Stock voices only; nothing is cloned."""
        spec = str(spec or "am_michael").replace(",", "+")  # "af_heart:75,af_bella:25" = "af_heart:75+af_bella:25"
        if "/" in spec and spec not in self._packs:
            t, p = spec.split("/", 1)
            a, b = self.pack(t), self.pack(p)
            out = a.copy()
            out[..., 128:] = b[..., 128:]
            self._packs[spec] = out
        if spec not in self._packs:
            parts = []
            for p in spec.split("+"):
                name, _, w = p.partition(":")
                name = name.strip()
                if name not in self.k.voices:
                    raise ValueError(f"unknown Kokoro voice {name!r}")
                parts.append((name, float(w) if w else 1.0))
            tot = sum(w for _, w in parts) or 1.0
            self._packs[spec] = sum(self.k.voices[n].astype(np.float32) * (w / tot) for n, w in parts)
        return self._packs[spec]

    # ------------------------------------------------------------------ text -> phoneme words
    def _ph(self, text, lang):
        return self.k.tokenizer.phonemize(text, lang)

    @staticmethod
    def _items(ph):
        """Phoneme string -> [(letters, trailing_punct)] for each word that has phonemes."""
        out = []
        for it in ph.split(" "):
            m = re.match(r'^(["“(]*)(.*?)([,.;:!?…—"”)]*)$', it)
            core, tail = (m.group(2), m.group(3)) if m else (it, "")
            if any(c.isalpha() for c in core):
                out.append([core, tail])
            elif out and it:
                out[-1][1] += it  # standalone punctuation ("—", "...") belongs to the previous word
        return out

    def phoneme_words(self, say, nwords, lang="en-us", ipa=None):
        """[(phonemes, punct)] aligned one-to-one with the say text's words. Whole-text phonemization keeps espeak's
        function-word reductions; clauses (then single words) are redone only where espeak merges or splits words."""
        words = [w for w in say.split() if re.search(r"[^\W_]", w)]
        items = self._items(self._ph(say, lang))
        if len(items) != len(words):
            items = []
            clause = []
            for w in say.split():
                clause.append(w)
                if re.search(r"[,.;:!?]$", w):
                    items += self._clause(" ".join(clause), lang)
                    clause = []
            if clause:
                items += self._clause(" ".join(clause), lang)
        if len(items) != nwords:  # never abort a render: proportional timing inside this line, with a warning
            import sys
            print(f"[voice] warning: phoneme/word count {len(items)} vs {nwords}, proportional timing: {say[:60]}",
                  file=sys.stderr)
            from .render import fit_items
            items = fit_items(items, nwords)
        for i, p in (ipa or {}).items():
            if 0 <= i < len(items):
                items[i][0] = p
        return items

    def _clause(self, text, lang):
        words = [w for w in text.split() if re.search(r"[^\W_]", w)]
        items = self._items(self._ph(text, lang))
        if len(items) == len(words):
            return items
        out = []
        for w in text.split():
            if not re.search(r"[^\W_]", w):
                if out:
                    out[-1][1] += w
                continue
            it = self._items(self._ph(w, lang))
            if not it:
                it = [[self._ph(re.sub(r"[^A-Za-z0-9']", "", w) or "uh", lang), ""]]
            core = "".join(x[0] for x in it)
            out.append([core, "".join(x[1] for x in it)])
        return out

    # ------------------------------------------------------------------ synthesis
    def synth(self, items, voice, speed=1.0):
        """items = [(phonemes, punct)] -> (audio float32 @24k, word_spans [(s, e)] in samples, phones [[sym, s, e, wi]])."""
        from kokoro_onnx.sliding import synthesize, token_edges
        toks, owner, syms = [], [], []
        for wi, (core, tail) in enumerate(items):
            if wi:
                for c in " ":
                    if c in self.vocab:
                        toks.append(self.vocab[c]); owner.append(-1); syms.append(c)
            for c in core:
                if c in self.vocab:
                    toks.append(self.vocab[c]); owner.append(wi); syms.append(c)
            for c in tail:
                if c in self.vocab:
                    toks.append(self.vocab[c]); owner.append(-2); syms.append(c)
        if not toks:
            raise ValueError("nothing to synthesize")
        pack = self.pack(voice)
        style = pack[min(len(toks), len(pack)) - 1]
        speed = float(min(2.0, max(0.5, speed)))
        if len(toks) <= 500:
            audio, dur = self.k._infer(toks, style, speed)
            edges = token_edges(dur, len(audio))[1:len(toks) + 2]
        else:  # long line: overlapping windows, middles kept (prosody carries across), exact edges returned
            audio, edges = synthesize(lambda w: self.k._infer(w, style, speed), toks, sample_rate=SR,
                                      stops=self.k._stops, spaces=self.k._spaces)
        # The predicted durations run ~50-75 ms behind the waveform (measured: speech onsets after pauses come
        # 49 ms (speed 1.15) to 77 ms (speed 0.9) before the predicted word start, 4 voices x 40 onsets), so
        # every boundary is moved earlier by LAG / speed.
        edges = np.maximum(0, np.asarray(edges, dtype=np.int64) - int(round(LAG * SR / speed)))
        audio = np.asarray(audio, dtype=np.float32)
        spans = [[None, None] for _ in items]
        phones = []
        for i, w in enumerate(owner):
            if w >= 0:
                s, e = int(edges[i]), int(edges[i + 1])
                if spans[w][0] is None:
                    spans[w][0] = s
                spans[w][1] = e
                phones.append([syms[i], s, e, w])
        return audio, [tuple(s) for s in spans], phones

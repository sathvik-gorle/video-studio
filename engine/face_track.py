"""Speech tracks for scene3d faces (F-FACE). Called from prebuild for every top-level scene3d visual.

For each scene3d scene this writes a compact numeric track and embeds it in the visual as "faceTrack":
  {"v": 1, "hz": 60,
   "env": [0..100 ints, 60 Hz, scene-local from 0]   RMS of the narration (audio/voice.wav), normalised per video,
                                                       noise-gated (silence is exactly 0) and zero outside phrases,
   "spk": [[a, b, who], ...]                           phrase spans (scene-local seconds) and their speaker ("" = narrator),
   "vt": [ms...], "vd": [ms...], "vc": "MAE..."       viseme keys (start ms, duration ms, one code each, scene-local)}
Viseme codes: X rest, M closed m/b/p, F f/v, L l/th (tongue), S small open (t d s z n k g h y), C ch/sh/j/r,
A open, E wide e/i, O round o, U narrow u/w/oo.
Visemes come from phoneme timings when the timeline carries them (a word's "ph": [[phone, s, e], ...] on the same
clock as the word, a phrase's "phonemes": [{"p", "s", "e"}] in scene-local seconds, or the voice engine's
[{"p", "t0", "t1"}] relative to the phrase start), else from a small built-in
grapheme-to-viseme table spread across each word's time span.
Deterministic (no randomness, no clock); cached as render/assets/face/<key>.json; never writes outside render/.
The runtime (46g-scene3d-face.js) validates the track again on load (numbers and codes only; text is never evaluated).
"""
import hashlib, json, math, re, wave
from pathlib import Path

VERSION = 4
HZ = 60
CODES = "XMFLSCAEOU"

# ---------------------------------------------------------------- grapheme -> viseme
_DIG = [("tch", "C"), ("igh", "A"), ("ough", "O"), ("sch", "S"), ("ph", "F"), ("th", "L"), ("sh", "C"), ("ch", "C"), ("wh", "U"),
        ("ck", "S"), ("ng", "S"), ("qu", "SU"), ("oo", "U"), ("ee", "E"), ("ea", "E"), ("ie", "E"), ("ey", "E"), ("ou", "O"),
        ("ow", "O"), ("oa", "O"), ("oi", "OE"), ("oy", "OE"), ("ai", "E"), ("ay", "E"), ("au", "O"), ("aw", "O"), ("ew", "U"),
        ("gh", ""), ("kn", "S"), ("wr", "C"), ("mb", "M"), ("dg", "C"), ("er", "C"), ("ir", "C"), ("ur", "C")]
_ONE = {"a": "A", "e": "E", "i": "E", "o": "O", "u": "A", "y": "E", "b": "M", "m": "M", "p": "M", "f": "F", "v": "F", "l": "L",
        "w": "U", "r": "C", "j": "C", "s": "S", "z": "S", "t": "S", "d": "S", "n": "S", "k": "S", "g": "S", "c": "S", "x": "S",
        "h": "S", "q": "S"}
_WORDS = {"the": "LA", "a": "A", "an": "AS", "i": "AE", "you": "EU", "to": "SU", "too": "SU", "two": "SU", "of": "AF", "and": "AS",
          "is": "ES", "it": "ES", "its": "ES", "that": "LAS", "was": "UAS", "for": "FO", "on": "OS", "are": "A", "with": "UEL",
          "be": "ME", "one": "UAS", "do": "SU", "no": "SO", "know": "SO", "what": "UAS", "my": "MA", "me": "ME", "we": "UE",
          "your": "EO", "have": "AF", "they": "LE", "said": "SES", "people": "MEML", "money": "MASE", "who": "U", "why": "UA",
          "so": "SO", "but": "MAS", "not": "SOS", "yes": "EES", "okay": "OSE", "ok": "OSE", "oh": "O", "wow": "UAU", "one's": "UASS",
          "views": "FEUS", "million": "MELEAS", "dollars": "SALCS", "everyone": "EFCEUAS", "easy": "ESE", "because": "MESAS",
          "there": "LE", "their": "LE", "here": "SEC", "where": "UE", "were": "UC", "would": "US", "could": "SUS", "should": "CUS",
          "about": "AMAS", "out": "AS", "our": "AC", "all": "OL", "this": "LES", "from": "FCAM", "just": "CAS", "like": "LAS",
          "get": "SES", "got": "SOS", "go": "SO", "see": "SE", "say": "SE", "make": "MES", "pay": "ME", "paid": "MES"}
_NUM = {"0": "SEO", "1": "UAS", "2": "SU", "3": "LE", "4": "FO", "5": "FAF", "6": "SES", "7": "SEFAS", "8": "ES", "9": "SAS"}


def g2v(word):
    """A word -> a short viseme string (deterministic, no dictionary download)."""
    w = str(word).lower()
    w = re.sub(r"[^a-z0-9']+", "", w).replace("'", "")
    if not w:
        return ""
    if w in _WORDS:
        return _WORDS[w]
    if w.isdigit():
        return "".join(_NUM.get(ch, "S") for ch in w[:6])
    if len(w) > 3 and w.endswith("e") and w[-2] not in "aeiouy" and w[-3] in "aeiouy":   # silent e (make, home)
        w = w[:-1]
    out, i = [], 0
    while i < len(w):
        for g, v in _DIG:
            if w.startswith(g, i):
                out.extend(v); i += len(g); break
        else:
            ch = w[i]
            if ch.isdigit():
                out.extend(_NUM.get(ch, "S"))
            else:
                out.append(_ONE.get(ch, "S"))
            i += 1
            while i < len(w) and w[i] == ch:   # doubled letters
                i += 1
    s = []
    for v in out:   # merge repeats
        if not s or s[-1] != v:
            s.append(v)
    return "".join(s)[:24]


_ARPA = {"AA": "A", "AE": "A", "AH": "A", "AY": "A", "AW": "A", "EH": "E", "EY": "E", "IH": "E", "IY": "E", "ER": "C", "AO": "O",
         "OW": "O", "OY": "O", "UH": "U", "UW": "U", "W": "U", "B": "M", "M": "M", "P": "M", "F": "F", "V": "F", "L": "L",
         "TH": "L", "DH": "L", "CH": "C", "JH": "C", "SH": "C", "ZH": "C", "R": "C"}
_IPA = [("tʃ", "C"), ("dʒ", "C"), ("aɪ", "A"), ("aʊ", "A"), ("eɪ", "E"), ("oʊ", "O"), ("ɔɪ", "O"), ("ɑ", "A"), ("a", "A"), ("æ", "A"),
        ("ʌ", "A"), ("ɐ", "A"), ("ɛ", "E"), ("e", "E"), ("ɪ", "E"), ("i", "E"), ("ɜ", "C"), ("ɚ", "C"), ("ə", "A"), ("ɔ", "O"),
        ("o", "O"), ("ʊ", "U"), ("u", "U"), ("w", "U"), ("b", "M"), ("m", "M"), ("p", "M"), ("f", "F"), ("v", "F"), ("l", "L"),
        ("θ", "L"), ("ð", "L"), ("ʃ", "C"), ("ʒ", "C"), ("ɹ", "C"), ("r", "C")]


def phone2v(p):
    p = str(p).strip()
    if not p:
        return "X"
    if p.lower() in ("sil", "sp", "spn", "pau", ""):
        return "X"
    if p == p.upper() or re.search(r"[0-9]", p):   # ARPAbet is upper case ("AH0"); IPA from espeak/kokoro is lower case
        a = re.sub(r"[0-9]", "", p.upper())
        if a in _ARPA:
            return _ARPA[a]
        if re.fullmatch(r"[A-Z]{1,3}", a):
            return "S"
    for g, v in _IPA:
        if p.startswith(g):
            return v
    return "S"


def _num(x, d=None):
    try:
        v = float(x)
        return v if math.isfinite(v) else d
    except (TypeError, ValueError):
        return d


def word_keys(text, s, e):
    """Spread a word's visemes over [s, e]: vowels get twice the time of consonants, closures a little more."""
    vs = g2v(text)
    if not vs or e - s < .02:
        return []
    wt = [2.0 if v in "AEOU" else 1.25 if v == "M" else 1.0 for v in vs]
    tot = sum(wt); out = []; t = s
    for v, k in zip(vs, wt):
        d = (e - s) * k / tot
        out.append((t, d, v)); t += d
    return out


def _phone_keys(phs, off, base=0.0):
    out = []
    for p in phs or []:
        if isinstance(p, dict) and "t0" in p:   # voice engine export: {"p", "t0", "t1"} relative to the phrase start
            q, a, b = p.get("p"), _num(p.get("t0")), _num(p.get("t1"))
            a, b = (None, None) if a is None or b is None else (a + base, b + base)
        elif isinstance(p, dict):
            q, a, b = p.get("p", p.get("phone")), _num(p.get("s")), _num(p.get("e"))
        elif isinstance(p, (list, tuple)) and len(p) >= 3:
            q, a, b = p[0], _num(p[1]), _num(p[2])
        else:
            continue
        if a is None or b is None or b <= a or not isinstance(q, str):
            continue
        out.append((a - off, b - a, phone2v(q)))
    return out


# ---------------------------------------------------------------- audio envelope
def _voice(pd):
    f = Path(pd) / "audio" / "voice.wav"
    if not f.exists():
        return None, 0
    try:
        import numpy as np
        with wave.open(str(f), "rb") as w:
            if w.getsampwidth() != 2:
                return None, 0
            sr, nch, n = w.getframerate(), w.getnchannels(), w.getnframes()
            a = np.frombuffer(w.readframes(n), dtype="<i2").astype("float32") / 32768.0
        if nch > 1:
            a = a.reshape(-1, nch).mean(axis=1)
        return a, sr
    except Exception:
        return None, 0


def _rms(a, sr, t0, dur):
    import numpy as np
    hop = sr / HZ
    n = max(1, int(math.ceil(dur * HZ)))
    win = int(sr / 30)
    out = np.zeros(n, dtype="float32")
    base = int(round(t0 * sr))
    for k in range(n):
        c = base + int(round(k * hop))
        x = a[max(0, c - win // 2): max(0, c + win // 2)]
        if len(x):
            out[k] = float(np.sqrt(np.mean(x * x)))
    return out


# ---------------------------------------------------------------- tracks
def _scene_words(st, caps):
    """[(who, s, e, word, phonemes)] scene-local, plus phrase spans [(a, b, who)]."""
    t0, dur = _num(st.get("start"), 0.0), _num(st.get("dur"), 0.0)
    words = []
    if st.get("lines"):
        for L in st["lines"]:
            who = str(L.get("who") or "")[:40]
            for w in L.get("words") or []:
                s, e = _num(w.get("s")), _num(w.get("e"))
                if s is not None and e is not None:
                    words.append((who, s, e, str(w.get("w", ""))[:40], w.get("ph")))
    else:
        for c in caps:
            for w in c.get("words") or []:
                s, e = _num(w.get("s")), _num(w.get("e"))
                if s is None or e is None or s < t0 - 1e-3 or s >= t0 + dur:
                    continue
                ph = w.get("ph")
                if isinstance(ph, list):   # word phonemes share the word's (global) clock
                    ph = [[p[0], _num(p[1], 0) - t0, _num(p[2], 0) - t0] if isinstance(p, (list, tuple)) and len(p) >= 3 else p for p in ph]
                words.append((str(c.get("who") or "")[:40], s - t0, e - t0, str(w.get("w", ""))[:40], ph))
    spans = []
    for p in st.get("phrases") or []:
        a, b = _num(p.get("start")), _num(p.get("end"))
        if a is not None and b is not None and b > a:
            spans.append((a, b, str(p.get("who") or "")[:40]))
    return words, spans


def build_track(st, caps, audio, sr, ref):
    import numpy as np
    dur = max(0.0, _num(st.get("dur"), 0.0))
    words, spans = _scene_words(st, caps)
    if not spans and words:
        spans = [(words[0][1], words[-1][2], words[0][0])]
    # visemes: phoneme timings first (phrase "phonemes" or word "ph"), else the grapheme table
    keys = []
    for p in st.get("phrases") or []:
        if isinstance(p.get("phonemes"), list):
            keys += _phone_keys(p["phonemes"], 0.0, _num(p.get("start"), 0.0))
    if not keys:
        for who, s, e, w, ph in words:
            keys += _phone_keys(ph, 0.0) if isinstance(ph, list) and ph else word_keys(w, s, e)
    keys = [(a, d, v) for a, d, v in sorted(keys) if v in CODES and d > .005 and 0 <= a < dur + .5][:4000]
    env = None
    if audio is not None and ref > 0:
        r = _rms(audio, sr, _num(st.get("start"), 0.0), dur)
        e = np.clip(r / ref, 0, 1.2)
        e[r < ref * .09] = 0.0                      # noise gate: silence is exactly closed
        e = np.where(e > 0, np.power(np.minimum(e, 1.0), .75), 0.0)
        mask = np.zeros_like(e, dtype=bool)
        for a, b, _ in spans:
            mask[max(0, int(a * HZ) - 2): int(math.ceil(b * HZ)) + 2] = True
        e[~mask] = 0.0
        env = [int(round(float(x) * 100)) for x in e]
    tr = {"v": 1, "hz": HZ, "spk": [[round(a, 3), round(b, 3), w] for a, b, w in spans],
          "vt": [int(round(a * 1000)) for a, d, v in keys], "vd": [max(1, int(round(d * 1000))) for a, d, v in keys], "vc": "".join(v for a, d, v in keys)}
    if env is not None:
        tr["env"] = env
    return tr


def face_tracks(scenes, pd, rd, log=print):
    """Attach "faceTrack" to every top-level scene3d visual. Safe: only reads timeline/voice, only writes render/assets/face."""
    pd, rd = Path(pd), Path(rd)
    idx = [i for i, sc in enumerate(scenes) if isinstance(sc.get("visual"), dict) and sc["visual"].get("type") == "scene3d"]
    if not idx:
        return 0
    try:
        tl = json.loads((pd / "timeline.json").read_text())
    except Exception:
        return 0
    tls, caps = tl.get("scenes") or [], tl.get("captions") or []
    audio, sr = _voice(pd)
    ref = 0.0
    if audio is not None and len(audio):
        import numpy as np
        hop = max(1, sr // HZ)
        fr = audio[: len(audio) // hop * hop].reshape(-1, hop)
        r = np.sqrt((fr * fr).mean(axis=1))
        v = r[r > 1e-3]
        ref = float(np.percentile(v, 99)) if len(v) else 0.0
    out_dir = (rd / "assets" / "face").resolve()
    if not out_dir.is_relative_to(rd.resolve()):
        return 0
    n = 0
    for i in idx:
        if i >= len(tls):
            continue
        st = tls[i]
        h = hashlib.sha1()
        h.update(json.dumps([VERSION, st.get("start"), st.get("dur"), st.get("phrases"), st.get("lines"), round(ref, 6), tl.get("key")], sort_keys=True, default=str).encode())
        if audio is not None:
            a0 = int(round((_num(st.get("start"), 0) or 0) * sr)); a1 = a0 + int(round((_num(st.get("dur"), 0) or 0) * sr))
            h.update(audio[max(0, a0): max(0, a1)].tobytes())
        key = h.hexdigest()[:16]
        f = out_dir / f"{key}.json"
        tr = None
        if f.exists():
            try:
                tr = json.loads(f.read_text())
            except Exception:
                tr = None
        if tr is None:
            tr = build_track(st, caps, audio, sr, ref)
            out_dir.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".part")
            tmp.write_text(json.dumps(tr, separators=(",", ":")))
            tmp.replace(f)
        scenes[i]["visual"]["faceTrack"] = tr
        n += 1
    if n:
        log(f"  face: {n} speech track(s){'' if audio is not None else ' (no voice.wav: viseme timing only)'}")
    return n

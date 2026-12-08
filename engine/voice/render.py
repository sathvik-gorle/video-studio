"""Line-level voice rendering ("voice v2").

A *line* is everything one speaker says in one go (a scene's `say`, or one dialogue line). It is synthesized in one
pass (long lines as overlapping windows), so prosody runs across commas and sentences instead of resetting at every
caption phrase. The model's predicted durations give exact word and phoneme times; pauses are set per punctuation
mark, the line is mastered once, pauses are gated to digital silence, and the line is cut into the caption phrases
at the middle of the pauses between them. Each phrase clip is cached under its own key (derived from the whole
line's key), with `<h>.words.json` (per written word) and `<h>.meta.json` (lead/tail/phonemes).

Public:
  plan_line(text, cfg, lexicon, pauses_override) -> job (dict, JSON-able) with job["key"], job["phrases"]
  render_line(job, threads) -> [(clip_audio_24k, meta, words)] per phrase
"""
import hashlib, json, math, re

import numpy as np

from . import dsp, normalize, presets

VERSION = "voice2-2"
SR = 24000

# Oculus/ARKit-style 15-viseme classes for lip sync (F-FACE). Symbols are Kokoro's IPA tokens.
VISEME = {}
for _v, _syms in {"PP": "pbm", "FF": "fv", "TH": "θð", "DD": "tdɾʔ", "kk": "kɡŋ", "CH": "ʃʒʧʤ", "SS": "sz", "nn": "nl",
                  "RR": "ɹɚɝr", "aa": "aɑɐæʌ", "E": "eɛə", "ih": "iɪᵻjy", "oh": "oɔɒ", "ou": "uʊw", "sil": "h"}.items():
    for _c in _syms:
        VISEME[_c] = _v


def _tok(w):
    return re.sub(r"[^a-z0-9%$]+", "", w.lower())


def _h(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def pause_table(cfg, override=None):
    t = dict(presets.DEFAULT_PAUSES)
    for k, v in (override or {}).items():
        if v is not None:
            t[k] = float(v)
    m = float(cfg.get("pause", 1.0))
    out = {k: round(v * m, 4) for k, v in t.items()}
    if cfg.get("sentence") is not None and not (override or {}).get("sentence"):  # a voice's own sentence pause (s)
        out["sentence"] = out["question"] = round(float(cfg["sentence"]), 4)
    return out


def _speakable(t):
    return bool(re.search(r"[^\W_]", t))


def model_text(say, spoken):
    """The text the model reads, with exactly one whitespace token per spoken word. The normaliser's `say` keeps
    some multi-word spans as one token ("non-negative", "state-of-the-art", "e^{i pi }"); when its token count
    differs from the spoken-word count, rebuild it from the spoken words, keeping the punctuation that follows
    each word. Lines whose counts already agree are returned unchanged (stable cache keys)."""
    if len([t for t in say.split() if _speakable(t)]) == len(spoken):
        return say
    out, pos, low = [], 0, say.lower()
    for i, w in enumerate(spoken):
        at = low.find(w.lower(), pos)
        end = at + len(w) if at >= 0 else pos
        nxt = low.find(spoken[i + 1].lower(), end) if i + 1 < len(spoken) else len(say)
        gap = say[end:nxt if nxt >= 0 else end]
        tail = "".join(c for c in gap if c in ",.;:!?…—")
        tail = re.sub(r"\.{2,}", "…", tail)[:2]
        out.append(w + tail)
        pos = end if at >= 0 else pos
    return " ".join(out)


def fit_items(items, n, words=None):
    """Force a phoneme item list to n entries (never fails): split the longest items or merge the shortest
    neighbours. Timing inside the affected words becomes proportional to their phonemes."""
    items = [list(x) for x in items] or [["ə", ""]]
    while len(items) > n:
        k = min(range(len(items) - 1), key=lambda i: len(items[i][0]) + len(items[i + 1][0]))
        items[k] = [items[k][0] + items[k + 1][0], items[k + 1][1]]
        del items[k + 1]
    while len(items) < n:
        k = max(range(len(items)), key=lambda i: len(items[i][0]))
        core, tail = items[k]
        cut = max(1, len(core) // 2)
        a, b = core[:cut], core[cut:] or "ə"
        items[k:k + 1] = [[a, ""], [b, tail]]
    return items


def plan_line(text, cfg, lexicon=None, pauses_override=None, model_id=None, phrase_texts=None):
    """Everything that determines the audio of one line, plus its cache key and the phrase split.
    `text` may contain markup (*emphasis*, [beat], [pause 0.4]); phrase_texts are the caption phrases of the
    markup-free text (default: the whole line as one phrase)."""
    clean, forced, emph = normalize.markup(text)
    say, words = normalize.spoken(clean, lexicon)
    phrase_texts = phrase_texts or [clean]
    counts = [len(p.split()) for p in phrase_texts]
    if sum(counts) != len(clean.split()):
        raise ValueError("phrases do not cover the line")
    words = [w for w in words if _speakable(w[0])]  # stray quotes/marks are not words the model can time
    say = model_text(say, [w[0] for w in words])
    if cfg.get("flat"):  # monotone read: no question/exclamation intonation from the model (pauses stay per mark)
        say = re.sub(r"[!?]+", ".", say)
    ipa = {i: w[2] for i, w in enumerate(words) if w[2]}
    used_lex = sorted({k for k in (lexicon or {}) if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", clean)})
    keycfg = {k: cfg[k] for k in ("engine", "voice", "speed", "pitch", "pause", "energy", "fx", "gain_db", "lead", "lang", "flat",
                                  "gate_db", "pause_var", "persona", "qmode", "seed", "line_style") if cfg.get(k) is not None}
    job = {"v": VERSION, "model": model_id, "cfg": keycfg, "say": say, "dmap": [w[1] for w in words], "ipa": ipa,
           "forced": {str(k): v for k, v in forced.items()}, "emph": sorted(emph), "counts": counts,
           "pauses": pause_table(cfg, pauses_override), "norm": normalize.VERSION, "master": dsp.MASTER_VERSION,
           "lex": [[k, (lexicon or {})[k]] for k in used_lex], "display": clean.split()}
    job["key"] = _h({k: v for k, v in job.items() if k != "display"})
    job["phrases"] = [_h(job["key"], i) for i in range(len(counts))]
    return job


def _target(punct, table):
    if not punct:
        return None
    if "…" in punct or "..." in punct:
        return table["ellipsis"]
    if "?" in punct or "!" in punct:
        return table["question"]
    if "." in punct:
        return table["sentence"]
    if ";" in punct or ":" in punct:
        return table["clause"]
    if "—" in punct:
        return table["dash"]
    if "," in punct:
        return table["comma"]
    return None


def _snap_to_audio(audio, spans, phones, rel_db=-38.0, min_quiet=0.035):
    """Kokoro's duration predictor often gives the last phoneme before a pause the pause itself (a 'held' final
    phone that is actually silence), and sometimes starts a word's first phone inside the silence before it.
    Where a word edge sits next to >= min_quiet s of near-silence, move it to where the sound actually stops/starts
    (5 ms envelope, rel_db below the line's peak), so word/phoneme times and the pause lengths are what is heard."""
    env = dsp._env(audio, SR, 5)
    thr = (env.max() or 1.0) * 10 ** (rel_db / 20)
    loud = env > thr
    q = int(min_quiet * SR)
    pad = int(0.012 * SR)
    by_word = {}
    for ph in phones:
        by_word.setdefault(ph[3], []).append(ph)
    for wi, (s, e) in enumerate(spans):
        if s is None or e is None or e <= s:
            continue
        seg = loud[s:e]
        idx = np.flatnonzero(seg)
        if not len(idx):
            continue
        last, first = s + int(idx[-1]), s + int(idx[0])
        if e - last > q:  # silent tail inside the word's last phone(s)
            ne = min(e, last + pad)
            spans[wi][1] = ne
            for ph in by_word.get(wi, []):
                ph[2] = min(ph[2], ne)
                ph[1] = min(ph[1], max(s, ne - int(0.03 * SR)))
        if first - s > q:  # silent head
            ns = max(s, first - pad)
            spans[wi][0] = ns
            for ph in by_word.get(wi, []):
                ph[1] = max(ph[1], ns)
                ph[2] = max(ph[2], ph[1] + 1)


def raw_key(job):
    """Hash of everything the *model* sees (text, phonemes, voice, rate, pitch, engine/model). Pauses, emphasis,
    energy, fx, gain and mastering are not in it: changing those re-runs only the DSP on the cached model output."""
    c = job["cfg"]
    return _h({"v": "raw-1", "model": job.get("model"), "say": job["say"], "ipa": job["ipa"], "n": len(job["dmap"]),
               **{k: c.get(k) for k in ("engine", "voice", "speed", "pitch", "lang")},
               **{k: c[k] for k in ("persona", "qmode", "seed", "line_style") if c.get(k) is not None}})


def _raw_load(raw_dir, k):
    try:
        m = json.loads((raw_dir / f"{k}.json").read_text())
        return np.load(raw_dir / f"{k}.npy"), m["spans"], m["phones"], m["items"]
    except (OSError, ValueError, KeyError):
        return None


def _raw_save(raw_dir, k, audio, spans, phones, items):
    import os
    raw_dir.mkdir(parents=True, exist_ok=True)
    np.save(raw_dir / f"{k}.part.npy", audio.astype(np.float16))  # half size; ~-66 dB relative rounding
    os.replace(raw_dir / f"{k}.part.npy", raw_dir / f"{k}.npy")
    (raw_dir / f"{k}.json").write_text(json.dumps({"spans": spans, "phones": phones, "items": items}, separators=(",", ":")))


def _model_words(say, n):
    """The say text's n speakable whitespace tokens (always n: never abort a render over a split mismatch)."""
    swords = [w for w in say.split() if re.search(r"[^\W_]", w)]
    if len(swords) != n:  # cannot happen after model_text()
        import sys
        print(f"[voice] warning: word split {len(swords)} vs {n}, proportional timing: {say[:60]}", file=sys.stderr)
        swords = (swords + swords[-1:] * n)[:n] if len(swords) < n else swords[:n - 1] + [" ".join(swords[n - 1:])]
    return swords


def render_line(job, threads=None, engine=None, raw_dir=None):
    from . import kokoro_engine, phonon_engine
    cfg = job["cfg"]
    qwen = cfg.get("engine") == "qwen"
    phonon = cfg.get("engine") == "phonon"
    lang = cfg.get("lang") or ("en-gb" if str(cfg.get("voice") or "").startswith("b") else "en-us")
    n = len(job["dmap"])
    if n == 0:  # nothing speakable (emoji only): short silence per phrase
        return [(np.zeros(int(0.1 * SR), np.float32), {"lead": 0.0, "tail": 0.1, "joined": i < len(job["counts"]) - 1, "phonemes": []}, [])
                for i in range(len(job["counts"]))]
    ratio = dsp.pitch_ratio(cfg.get("pitch") or 0)
    speed = float(cfg.get("speed") or 1.0)
    rk = raw_key(job) if raw_dir else None
    hit = _raw_load(raw_dir, rk) if rk else None
    if hit:
        audio, spans, phones, items = hit
        audio = audio.astype(np.float64)
    elif not qwen:  # engine may be a callable so the model loads only on a cache miss
        eng = engine() if callable(engine) else engine
        eng = eng or (phonon_engine.get(threads) if phonon else kokoro_engine.get(threads))
    if hit:
        pass
    elif qwen:  # natural local engine in its own venv (voice/qwen_engine.py); no rate/pitch control, whisper timing
        from . import qwen_engine
        swords = _model_words(job["say"], n)
        items = [["", re.sub(r"^.*?([,.;:!?…—]*)$", r"\1", w)] for w in swords]
        audio, spans, phones = qwen_engine.synth(job["say"], [re.sub(r"[^\w']", "", w) for w in swords], cfg)
        ratio = 1.0
    elif phonon:  # stock catalog voice; speed only shapes the pause model, pitch shifts also change tempo
        swords = _model_words(job["say"], n)
        items = [["", re.sub(r"^.*?([,.;:!?…—]*)$", r"\1", w)] for w in swords]
        audio, spans, phones = phonon_engine.synth(job["say"], [re.sub(r"[^\w']", "", w) for w in swords], cfg.get("voice"), engine=eng)
        ratio = 1.0 if abs(ratio - 1) < 1e-4 else ratio
    else:
        items = eng.phoneme_words(job["say"], n, lang, {int(k): v for k, v in job["ipa"].items()})
        audio, spans, phones = eng.synth(items, cfg.get("voice") or "am_michael", speed / ratio)
    spans = [list(s) for s in spans]
    if not hit and ratio != 1.0:
        audio, ts = dsp.pitch_shift_resample(audio, ratio)
        spans = [[int(round(a * ts)), int(round(b * ts))] for a, b in spans]
        phones = [[p, int(round(a * ts)), int(round(b * ts)), w] for p, a, b, w in phones]
    if not hit:
        audio = audio.astype(np.float64)
        _snap_to_audio(audio, spans, phones)
        if rk:
            _raw_save(raw_dir, rk, audio, spans, [list(p) for p in phones], [list(i) for i in items])

    def shift(after, d):  # move every time at/after sample `after` by d samples
        for s in spans:
            s[0] += d if s[0] >= after else 0
            s[1] += d if s[1] > after else 0
        for p in phones:
            p[1] += d if p[1] >= after else 0
            p[2] += d if p[2] > after else 0

    # ---- pauses: per punctuation mark (scaled by speed), forced beats, a breath before emphasised words
    table = job["pauses"]
    dmap = job["dmap"]
    first_of = {}
    for i, d in enumerate(dmap):
        first_of.setdefault(d, i)
    want = {}
    var = float(cfg.get("pause_var") or 0)
    for k in range(n - 1):
        t = _target(items[k][1], table)
        if t is not None:
            if var and t >= table["sentence"]:  # uneven sentence pauses (people don't pause on a metronome)
                u = int(_h(job["say"], k)[:8], 16) / 0xFFFFFFFF * 2 - 1  # deterministic, -1..1
                t *= 1 + var * u
            want[k] = t / max(0.6, speed) ** 0.5
    lead_extra = 0.0
    for d, sec in job["forced"].items():
        i = first_of.get(int(d))
        if i is None:
            continue
        if i == 0:
            lead_extra = max(lead_extra, float(sec))
        else:
            want[i - 1] = max(want.get(i - 1, 0), float(sec))
    for d in job["emph"]:
        i = first_of.get(int(d))
        if i:
            want[i - 1] = max(want.get(i - 1, 0), 0.07)
    for k in sorted(want, reverse=True):
        a, b = spans[k][1], spans[k + 1][0]
        cur, goal = max(0, b - a), int(want[k] * SR)
        if goal > cur:
            if cur >= int(0.012 * SR):  # splice inside the model's own pause, at its quietest point
                w = int(0.005 * SR)
                seg = audio[a:b] ** 2
                c = np.convolve(seg, np.ones(w) / w, mode="same") if len(seg) > w else seg
                at = a + int(np.argmin(c)) if len(c) else (a + b) // 2
                audio = dsp.splice_silence(audio, at, goal - cur, 3.0, SR)
            else:  # the model ran through the mark: open a pause at the word boundary with short fades
                at = (a + b) // 2
                audio = dsp.splice_silence(audio, at, goal - cur, 6.0, SR)
            shift(at, goal - cur)
        elif cur > goal * 1.3 + int(0.04 * SR):
            excess = cur - int(goal * 1.15)
            mid = (a + b) // 2
            ca, cb = mid - excess // 2, mid - excess // 2 + excess
            audio = dsp.cut_span(audio, ca, cb, 4.0, SR)
            shift(cb, -excess)
    # ---- emphasis: +2.5 dB on the marked words (smooth 15 ms ramps)
    if job["emph"]:
        g = np.ones(len(audio))
        r = int(0.015 * SR)
        for d in job["emph"]:
            ws = [spans[i] for i in range(n) if dmap[i] == d]
            if not ws:
                continue
            a, b = ws[0][0], ws[-1][1]
            env = np.ones(b - a + 2 * r) * (10 ** (2.5 / 20) - 1)
            env[:r] *= dsp.fade(r); env[-r:] *= dsp.fade(r, out=True)
            lo = max(0, a - r)
            g[lo:lo + len(env)] += env[: len(g) - lo]
        audio = audio * g
    # ---- trim the head/tail: keep 25 ms before the first word, up to 250 ms of natural decay after the last
    head = max(0, spans[0][0] - int(0.025 * SR))
    env = dsp._env(audio, SR, 5)
    peak = env.max() or 1.0
    end = spans[-1][1]
    lim = min(len(audio), end + int(0.25 * SR))
    quiet = np.flatnonzero(env[end:lim] < peak * 10 ** (-45 / 20))
    tail_end = end + (int(quiet[0]) if len(quiet) else lim - end) + int(0.03 * SR)
    audio = audio[head:min(len(audio), tail_end)]
    shift(0, -head)
    lead = float(cfg.get("lead") or 0) + lead_extra
    # ---- character fx, mastering, then gate pauses to digital silence
    if cfg.get("fx"):
        audio = dsp.apply_fx(audio, SR, cfg["fx"])
    audio = dsp.master(audio, SR, energy=float(cfg.get("energy", 0.5)), gain_db=float(cfg.get("gain_db") or 0))
    gaps = [(0, spans[0][0])] + [(spans[k][1], spans[k + 1][0]) for k in range(n - 1)] + [(spans[-1][1], len(audio))]
    audio = dsp.gate_spans(audio, gaps, SR, thresh_db=float(cfg.get("gate_db") or -48.0))
    f = int(0.004 * SR)
    audio[:f] *= dsp.fade(f); audio[-f:] *= dsp.fade(f, out=True)
    if lead > 0:
        z = int(lead * SR)
        audio = np.concatenate([np.zeros(z, np.float32), audio])
        shift(0, z)
    # ---- cut into caption phrases at the middle of the pause between them
    bounds, acc = [], 0
    for c in job["counts"][:-1]:
        acc += c
        last = max([i for i in range(n) if dmap[i] < acc], default=None)
        if last is None or last + 1 >= n:
            bounds.append(None)
            continue
        a, b = spans[last][1], spans[last + 1][0]
        seg = np.abs(audio[a:b])
        z = np.flatnonzero(seg == 0)
        bounds.append(a + int(z[len(z) // 2]) if len(z) else (a + b) // 2)
    cuts = [0] + [b for b in bounds] + [len(audio)]
    for i in range(1, len(cuts) - 1):  # phrases with no spoken words: zero-length cut, kept monotonic
        if cuts[i] is None:
            cuts[i] = cuts[i - 1]
    out = []
    d0 = 0
    for pi, c in enumerate(job["counts"]):
        a, b = cuts[pi], cuts[pi + 1]
        clip = audio[a:b].astype(np.float32)
        dws = range(d0, d0 + c)
        d0 += c
        idx = [i for i in range(n) if dmap[i] in dws]
        if idx:
            s0 = spans[idx[0]][0] - a
            s1 = spans[idx[-1]][1] - a
        else:
            s0, s1 = 0, len(clip)
        words = []  # one entry per display word; unspoken ones (emoji, dashes) get a zero-length slot in place
        for d in dws:
            ws = [spans[i] for i in idx if dmap[i] == d]
            if ws:
                t0, t1 = round((ws[0][0] - a - s0) / SR, 4), round((ws[-1][1] - a - s0) / SR, 4)
            else:
                t0 = t1 = words[-1][2] if words else 0.0
            if words and t0 < words[-1][2]:
                t0 = words[-1][2]; t1 = max(t1, t0)
            words.append([_tok(job["display"][d]), t0, t1])
        ph = []
        pend = None
        for p, s, e, w in phones:
            if w not in idx:
                continue
            if p in "ˈˌ":
                pend = s if pend is None else pend
                continue
            if p == "ː" and ph:
                ph[-1]["t1"] = round((e - a - s0) / SR, 4)
                continue
            t0 = (pend if pend is not None else s)
            pend = None
            ph.append({"p": p, "t0": round((t0 - a - s0) / SR, 4), "t1": round((e - a - s0) / SR, 4), "v": VISEME.get(p, "sil")})
        meta = {"lead": round(s0 / SR, 4), "tail": round((len(clip) - s1) / SR, 4), "joined": pi < len(job["counts"]) - 1,
                "phonemes": ph}
        out.append((clip, meta, words))
    return out

"""Voice v2 tests: normaliser, lexicon, presets/cache keys, joins (no clicks), word/phoneme timing vs the audio,
noise floor, cache reuse, studio integration. Synthesis tests run only when the Kokoro duration model is installed
(~/VideoStudio/models/kokoro-v1.0.timed.onnx); ASR round-trip only when mlx_whisper is importable.
Run: ~/VideoStudio/.venv/bin/python engine/tests/test_voice.py"""
import json, os, shutil, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
tmp = Path(tempfile.mkdtemp(prefix="studio-voice-"))
real_models = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser() / "models"
os.environ.setdefault("KOKORO_DIR", str(real_models))
os.environ["STUDIO_HOME"] = str(tmp / "home")
(tmp / "home").mkdir()

import numpy as np
from voice import dsp, glue, kokoro_engine, lexicon, normalize, presets, render

ok = True


def check(c, msg):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + msg, flush=True)


def say(t, lex=None):
    return normalize.spoken(normalize.markup(t)[0], lex)[0]


# ----------------------------------------------------------------------------- normaliser
cases = {
    "$4.5 million": "four point five million dollars", "$0.02": "two cents", "$12.50": "twelve dollars and fifty cents",
    "£3": "three pounds", "$1.2B": "one point two billion dollars", "37%": "thirty seven percent",
    "0.5%": "zero point five percent", "1,250": "one thousand two hundred fifty", "1999": "nineteen ninety nine",
    "2024": "twenty twenty four", "2005": "two thousand five", "1900": "nineteen hundred", "21st": "twenty first",
    "3rd": "third", "12th": "twelfth", "March 3rd, 2024": "March third, twenty twenty four",
    "12/05/2026": "December fifth, twenty twenty six", "9:30 am": "nine thirty AM", "10:05": "ten oh five",
    "5km": "five kilometers", "1 kg": "one kilogram", "60fps": "sixty frames per second", "3x": "three times",
    "10-20": "ten to twenty", "3/4": "three quarters", "1/2": "one half", "O(log n)": "O of log n",
    "O(n^2)": "O of n squared", "O(n log n)": "O of n log n", "x^2": "x squared", "C++": "C plus plus",
    "Node.js": "Node dot J S", "my_var": "my var", "-5": "minus five", "4K": "four K", "10K": "ten thousand",
    "e.g.": "for example", "#1": "number one", "Wi-Fi": None, "🔥 Wow": "Wow", "STOP": "stop", "NASA": "nasa",
}
bad = []
for k, v in cases.items():
    if v is None:
        continue
    got = say(k).rstrip(".")
    if got != v:
        bad.append(f"{k!r}: {got!r} != {v!r}")
check(not bad, "normaliser: money, percents, numbers, years, ordinals, dates, times, units, ranges, fractions, math, code"
      + ("" if not bad else "\n  " + "\n  ".join(bad)))
check(normalize.initialism_ipa("API") == "ˌeɪpˌiːˈaɪ" and normalize.initialism_ipa("APIs").endswith("z")
      and normalize.initialism_ipa("WOW") is None and normalize.initialism_ipa("NASA") is None,
      "initialisms get letter IPA with the stress before each vowel; shouted words and acronyms do not")
s, w = normalize.spoken("On March 3rd, 2024, at 9:30 am we hit O(log n).")
check([d for _, d, _ in w] == [0, 1, 2, 3, 3, 3, 4, 5, 5, 6, 7, 8, 9, 9, 10, 10],
      "spoken words map back to the written word they came from (captions keep the original text)")
clean, pauses, emph = normalize.markup("Wait [beat] what? That is *never* okay [pause 0.4] ok.")
check(clean == "Wait what? That is never okay ok." and pauses == {1: 0.6, 6: 0.4} and emph == {4},
      "markup: [beat]/[pause s] become pauses before the next word, *word* emphasis; captions get clean text")
check(say("visit https://example.com/docs, or mail me@site.io.") == "visit example dot com slash docs, or mail me at site dot I O.",
      "URLs and emails are read out, trailing punctuation kept")

# ----------------------------------------------------------------------------- lexicon
uf = tmp / "lex.json"
uf.write_text(json.dumps({"entries": {"Kubernetes": "koo ber net eez", "Nguyen": {"ipa": "wˈɪn"}}}))
lx = lexicon.load({"New York": "noo york", "Kubernetes": "k eights"}, user_file=uf)
check(lx["Kubernetes"] == "k eights" and lx["Nguyen"] == {"ipa": "wˈɪn"} and "Kokoro" in lx,
      "lexicon: spec pronounce > user file > defaults")
s, w = normalize.spoken("Kubernetes in New York with Nguyen", lx)
check(s.startswith("k eights in noo york with Nguyen") and w[-1][2] == "wˈɪn" and w[0][1] == 0 and w[3][1] == 2,
      "lexicon respellings and IPA apply per written word; multi-word entries match")
lexicon.add("Zyzzyva", say="ziz iva", user_file=uf)
check(lexicon.load(user_file=uf)["Zyzzyva"] == "ziz iva", "lexicon.add writes the user file")

# ----------------------------------------------------------------------------- presets / cache keys
check(set(["narrator-warm", "narrator-energetic", "explainer", "deadpan", "hype", "villain", "kid-safe-cartoon",
           "robot-sidekick", "duo-host", "duo-sidekick", "duo-male", "duo-female"]) <= set(presets.PRESETS),
      "named presets exist for every role")
c = glue.over({"voice": "am_michael", "speed": 1.08, "emote": "x"}, "duo-host")
check(c["voice"] == presets.PRESETS["duo-host"]["voice"] and c["speed"] == presets.PRESETS["duo-host"]["speed"] and c["emote"] == "x",
      "a preset replaces the whole voice (speed included) but keeps line direction")
check(glue.over({"voice": "am_michael", "speed": 1.08}, {"voice": "am_puck"}) == {"voice": "am_puck", "speed": 1.08},
      "legacy overrides behave as before")
e = presets.apply_emote({"speed": 1.0, "pitch": 0.0}, "shocked")
check(e["speed"] > 1.0 and e["pitch"] > 0 and e["lead"] > 0, "emotes map to speed/pitch/lead")
spec = {"pronounce": {}}
base = {"voice": "am_michael", "speed": 1.08}
j0 = glue.plan(spec, "Stop scrolling. This is huge.", base, ["Stop scrolling.", "This is huge."])
j1 = glue.plan(spec, "Stop scrolling. This is huge.", base, ["Stop scrolling.", "This is huge."])
variants = [glue.plan(spec, "Stop scrolling. This is huge.", dict(base, **kv), ["Stop scrolling.", "This is huge."])["key"]
            for kv in ({"speed": 1.1}, {"voice": "af_heart"}, {"pitch": 1}, {"pause": 1.2}, {"energy": 0.9}, {"fx": "robot"}, {"emote": "sad"})]
check(j0["key"] == j1["key"] and j0["phrases"] == j1["phrases"], "plan keys are deterministic")
check(len(set(variants + [j0["key"]])) == len(variants) + 1, "every audio-changing setting changes the cache key")
check(glue.plan(spec, "Stop scrolling. This is *huge*.", base, ["Stop scrolling.", "This is huge."])["key"] != j0["key"]
      and glue.plan(spec, "Stop scrolling. [beat] This is huge.", base, ["Stop scrolling.", "This is huge."])["key"] != j0["key"],
      "emphasis and beats change the key")
check(glue.plan({"pronounce": {"huge": "hyooj"}}, "Stop scrolling. This is huge.", base, ["Stop scrolling.", "This is huge."])["key"] != j0["key"]
      and glue.plan({"pronounce": {"unrelated": "x"}}, "Stop scrolling. This is huge.", base, ["Stop scrolling.", "This is huge."])["key"] == j0["key"],
      "a lexicon entry changes only the lines that use it")
check(glue.plan(dict(spec, gapComma=0.3), "Stop scrolling, this is huge.", base, ["Stop scrolling, this is huge."])["key"]
      != glue.plan(spec, "Stop scrolling, this is huge.", base, ["Stop scrolling, this is huge."])["key"], "pause settings are in the key")

# ----------------------------------------------------------------------------- DSP
sr = 24000
z = np.zeros(sr)
check(not np.any(dsp.master(z, sr)) and not np.any(dsp.gate_spans(z, [(0, sr)], sr)), "mastering/gating silence gives digital silence")
t = np.arange(sr) / sr
tone = np.concatenate([np.zeros(sr // 2), 0.3 * np.sin(2 * np.pi * 220 * t), np.zeros(sr // 2)])
m = dsp.master(tone, sr)
q = (np.round(m * 32767) / 32767)[: sr // 2 - 600]
check(np.abs(m).max() <= 0.8901 and not np.any(q), "master: peak <= -1 dBFS, no noise added before the sound (16-bit)")
y = dsp.resample(0.3 * np.sin(2 * np.pi * 440 * t), 24000, 48000)
check(np.abs(y[2000:-2000] - 0.3 * np.sin(2 * np.pi * 440 * np.arange(len(y))[2000:-2000] / 48000)).max() < 1e-4,
      "resampler is band-limited (sinc) to 1e-4")

# ----------------------------------------------------------------------------- synthesis (needs the duration model)
if not kokoro_engine.available():
    print("SKIP synthesis tests: Kokoro duration model not installed (models/kokoro-v1.0.timed.onnx)")
else:
    eng = kokoro_engine.get(8)
    text = "Here's why. The percentage is just an estimate from voltage, and voltage sags when the battery is cold."
    phr = ["Here's why.", "The percentage is just an estimate from voltage,", "and voltage sags when the battery is cold."]
    job = glue.plan({}, text, {"preset": "explainer"}, phr)
    t0 = time.time()
    res = render.render_line(job, engine=eng)
    dt = time.time() - t0
    clips = [r[0] for r in res]
    full = np.concatenate(clips)
    dur = len(full) / sr
    check(len(res) == 3 and dt < dur, f"line rendered in {dt:.2f}s for {dur:.1f}s of speech (faster than real time)")
    # joins: phrase clips are cut at silence, so concatenation has no step; clip edges are zero
    edges = [abs(float(c[0])) for c in clips] + [abs(float(c[-1])) for c in clips]
    check(max(edges) < 1e-4, f"every clip starts and ends on digital silence (max edge {max(edges):.2e})")
    d = np.abs(np.diff(full))
    cuts = np.cumsum([len(c) for c in clips])[:-1]
    around = max(float(d[max(0, k - 48):k + 48].max()) for k in cuts)
    check(around < 0.01, f"no click at the phrase joins (max sample step {around:.4f} within 2 ms of a cut)")
    # timing: word times vs the audio's own energy onsets after each pause
    env = dsp._env(full.astype(np.float64), sr, 3)
    loud = env > env.max() * 10 ** (-40 / 20)
    errs = []
    off = 0
    for clip, meta, words in res:
        st = off + int(meta["lead"] * sr)
        w0 = int(words[0][1] * sr) + st
        ups = np.flatnonzero(np.diff(loud.astype(np.int8)) == 1)
        if len(ups):
            errs.append(float(np.min(np.abs(ups - w0))) / sr * 1000)
        ph = meta["phonemes"]
        check(all(p["t1"] >= p["t0"] for p in ph) and all(b["t0"] >= a["t0"] - 1e-6 for a, b in zip(ph, ph[1:]))
              and ph[0]["t0"] >= -0.001 and ph[-1]["t1"] <= words[-1][2] + 0.001 and all(p["p"] in eng.vocab for p in ph)
              and all(p["v"] in set(render.VISEME.values()) | {"sil"} for p in ph),
              f"phonemes ordered, inside the phrase's words, Kokoro symbols, visemes valid ({len(ph)} phonemes)")
        off += len(clip)
    check(max(errs) < 60, f"phrase onsets match the audio within 60 ms (max {max(errs):.0f} ms)")
    # noise floor: the middle of every pause is exact zero; quiet non-zero audio stays below -70 dBFS
    pz = [c[len(c) - int(m["tail"] * sr) + int(0.04 * sr): len(c) - int(0.01 * sr)] for c, m, _ in res[:-1] if m["tail"] > 0.08]
    check(pz and all(not np.any(np.round(p * 32767)) for p in pz if len(p)), "pauses between phrases are digital silence")
    # pitch / fx presets render and differ
    for pre in ("villain", "kid-safe-cartoon", "robot-sidekick"):
        r2 = render.render_line(glue.plan({}, "Hello there, friend.", {"preset": pre}, ["Hello there, friend."]), engine=eng)
        check(len(r2[0][0]) > sr * 0.5 and np.abs(r2[0][0]).max() <= 0.8901, f"preset {pre} renders (pitch/fx path)")
    # ASR round trip on the normaliser's hard cases
    try:
        import mlx_whisper
        hard = "Their API costs $0.02 per call, and binary search runs in O(log n) time. NASA and the FBI use SQL."
        r3 = render.render_line(glue.plan({}, hard, {"preset": "explainer"}, [hard]), engine=eng)
        p = tmp / "asr.wav"
        import wave
        with wave.open(str(p), "wb") as wv:
            wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(sr); wv.writeframes((r3[0][0] * 32767).astype("<i2").tobytes())
        txt = mlx_whisper.transcribe(str(p), path_or_hf_repo="mlx-community/whisper-large-v3-turbo", language="en")["text"].lower()
        check(all(k in txt for k in ("api", "cents", "log", "nasa", "fbi")), f"ASR hears the normalised hard cases: {txt.strip()!r}")
    except ImportError:
        print("SKIP ASR round trip (mlx_whisper not installed)")

    # ------------------------------------------------------------------------- studio integration + cache reuse
    import studio
    pd = tmp / "proj"; pd.mkdir()
    (pd / "video.json").write_text(json.dumps({"title": "t", "format": "vertical", "voice": "duo-host", "cast": {"a": "duo-host", "b": "duo-sidekick"},
        "scenes": [{"say": "Stop scrolling. Your phone is lying to you.", "visual": {"type": "title", "title": "x", "cue": "lying"}},
                   {"lines": [{"who": "a", "say": "How much does it pay?"}, {"who": "b", "say": "A million dollars!", "emote": "shocked"}],
                    "visual": {"type": "title", "title": "y"}}]}))
    tl = studio.cmd_tts(pd)
    check(tl["wordTiming"] == "model" and tl["scenes"][0]["cues"].get("lying") is not None, "studio: model word timing, cues resolved")
    ln = tl["scenes"][1]["lines"]
    check(len(ln) == 2 and ln[0]["voice"] != ln[1]["voice"] and ln[1]["phonemes"] and ln[1]["phonemes"][0]["t0"] >= ln[1]["start"] - 0.06,
          "studio: dialogue lines carry distinct voices and scene-local phonemes")
    cw = [w for c in tl["captions"] for w in c["words"]]
    check(all(b["s"] >= a["s"] for a, b in zip(cw, cw[1:])), "studio: caption word times are monotonic")
    m1 = (pd / "audio" / "voice.wav").stat().st_mtime_ns
    before = {p.name for p in (pd / "audio" / "cache").glob("*.wav")}
    t0 = time.time(); tl2 = studio.cmd_tts(pd); dt2 = time.time() - t0
    check(tl2 == tl and (pd / "audio" / "voice.wav").stat().st_mtime_ns == m1 and dt2 < 2.0,
          f"studio: second run reuses every cached phrase, same timeline ({dt2:.2f}s)")
    spec = json.loads((pd / "video.json").read_text()); spec["sceneTail"] = 0.8
    (pd / "video.json").write_text(json.dumps(spec))
    studio.cmd_tts(pd)
    check({p.name for p in (pd / "audio" / "cache").glob("*.wav")} == before, "studio: a timing-only change re-synthesizes nothing")
    # pause / energy changes alter the clip (new phrase hash) but reuse the cached model output: no model call
    rd = tmp / "raw"
    j1 = glue.plan({}, "Wait, what? That is huge.", {"preset": "explainer"}, ["Wait, what?", "That is huge."])
    a1 = render.render_line(j1, engine=eng, raw_dir=rd)
    j2 = glue.plan({"gapComma": 0.4}, "Wait, what? That is huge.", {"preset": "explainer", "energy": 0.9}, ["Wait, what?", "That is huge."])
    def boom():
        raise AssertionError("model called on a DSP-only change")
    a2 = render.render_line(j2, engine=boom, raw_dir=rd)
    check(j1["key"] != j2["key"] and render.raw_key(j1) == render.raw_key(j2) and len(a2[0][0]) > len(a1[0][0]),
          "pause/energy change re-renders from the cached model output (no synthesis), longer comma pause applied")
    check(glue.line_cfg({"engine": "phonon", "voice": "af_bella"})["engine"] == "kokoro"
          and glue.line_cfg({"engine": "phonon", "voice": "Easton"})["engine"] == "phonon",
          "a Kokoro voice id under a phonon default uses Kokoro")

    # ------------------------------------------------------------------------- awkward text never aborts a render
    AWKWARD = [
        "That argument needs every road to have a non-negative length.",
        "Pick 3-4 options, then test them.",
        "This is a state-of-the-art, end-to-end model.",
        "They raised $4.5M in 2024, about 37% more than planned.",
        "Merge sort runs in O(n log n) time, not O(n^2).",
        "Euler's identity says e^{iπ} + 1 = 0.",
        "Read the docs at https://example.com/docs/v2?x=1 before you start.",
        "Wait — that's not how any of this works.",
        "She said \"no way\" and walked off.",
        "So... what now?",
        "This is fine 🔥🔥 totally fine 🙂",
        "Use and/or with care, and/or not at all.",
        "The well-known self-driving car didn't stop.",
        "It's the user's job, isn't it? Rock 'n' roll!",
        "Call 1-800-555-0199 between 9:30am and 5pm.",
        "Version 3.11.2 fixed bug #4512 on 12/05/2026.",
        "x = (a + b) / 2, where a, b ∈ ℝ.",
        "The C++ and C# APIs return JSON over HTTP/2.",
        "Temperatures hit -40°C, which is also -40°F.",
        "A 1080p, 60fps video at 8 Mbps is about 3.6 GB/hour.",
        "He scored 3/10... then 10/10!",
        "The ratio is 16:9 — or 4:3 — depending on the screen.",
        "Is it GIF or GIF? Nobody knows ¯\\_(ツ)_/¯",
        "Email me@site.io or ping @handle on X.",
        "The year-over-year growth was 2.5x, not 25x.",
        "Mid-2020s AI-generated, LLM-based tools — wow — are every-where.",
        "Step 1: open the app. Step 2: tap 'Settings'. Done!",
        "#1 tip: don't panic — just breathe…",
    ]
    bad = []
    for s_ in AWKWARD:
        disp = s_.split()
        cut = max(1, len(disp) // 2)
        phr = [" ".join(disp[:cut]), " ".join(disp[cut:])] if len(disp) > 1 else [s_]
        try:
            res_ = render.render_line(glue.plan({}, s_, {"preset": "explainer"}, phr), engine=eng)
            for (clip_, meta_, words_), pt in zip(res_, phr):
                ts = [t for w in words_ for t in w[1:]]
                if len(words_) != len(pt.split()) or any(b < a - 1e-6 for a, b in zip(ts, ts[1:])) or not len(clip_):
                    bad.append((s_, pt, len(words_), len(pt.split())))
        except Exception as ex:
            bad.append((s_, repr(ex)))
    check(not bad, f"{len(AWKWARD)} awkward sentences render with one monotonic word time per display word {bad[:3]}")
    ph = render.model_text(*(lambda s_, w_: (s_, [x[0] for x in w_]))(*normalize.spoken("a non-negative, state-of-the-art test.")))
    check(ph.split() == ["a", "non", "negative,", "state", "of", "the", "art", "test."], f"model text splits hyphenated words: {ph!r}")
    check(len(render.fit_items([["ab", ""], ["cdef", "."]], 4)) == 4 and len(render.fit_items([["a", ""], ["b", ""], ["c", "."]], 1)) == 1,
          "fit_items forces any phoneme list to the word count")

# ----------------------------------------------------------------------------- silent mode ("voice": "none")
check(all(glue.is_silent({"voice": v}) for v in ("none", "off", "silent", "", None, "NONE")) and glue.is_silent({"engine": "none"})
      and not glue.is_silent({}) and not glue.is_silent({"voice": "af_heart"}), "voice none/off/silent/'' is silent mode")
import studio
sp = tmp / "silent"; sp.mkdir()
spec_s = {"title": "t", "format": "vertical", "voice": "none", "music": "none", "scenes": [
    {"say": "Mom: did you take the last slice of pizza", "visual": {"type": "title", "title": "x"}},
    {"dur": 2.5, "visual": {"type": "title", "title": "y"}},
    {"say": "Plot twist.", "min": 4.0, "visual": {"type": "title", "title": "z"}}]}
(sp / "video.json").write_text(json.dumps(spec_s))
tls = studio.cmd_tts(sp)
ds = [s_["dur"] for s_ in tls["scenes"]]
check(tls["tts"] == "none" and not tls["captions"] and all(not s_["phrases"] for s_ in tls["scenes"])
      and abs(ds[0] - glue.reading_secs(spec_s["scenes"][0]["say"])) < 0.05 and abs(ds[1] - 2.5) < 0.05 and abs(ds[2] - 4.0) < 0.05
      and (sp / "audio" / "voice.wav").exists() and not list((sp / "audio" / "cache").glob("*.wav")),
      f"silent voice: no synthesis, no caption words, scene durations from spec / reading time {ds}")
spec_s["scenes"][0]["say"] += " and the garlic bread and the cake"
(sp / "video.json").write_text(json.dumps(spec_s))
tls2 = studio.load_timeline(sp, studio.resolve_spec(sp))
check(tls2["scenes"][0]["dur"] > ds[0] + 1, "silent voice: editing the text re-times the scene (reading time is in the timeline key)")
spec_m = {"title": "t", "format": "vertical", "music": "none", "cast": {"a": "duo-host", "b": "none"},
          "scenes": [{"lines": [{"who": "a", "say": "Hello there."}, {"who": "b", "say": "silent reply text"}], "visual": {"type": "title", "title": "x"}}]}
_, plan_m = studio.tts_plan(spec_m)
check(len(plan_m[0]) == 1 and plan_m[0][0]["text"] == "Hello there.", "a silent cast member is skipped; the voiced one still speaks")

shutil.rmtree(tmp, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

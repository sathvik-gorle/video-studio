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

# ----------------------------------------------------------------------------- viral-shorts presets (V-VOICE2)
NEW2 = ["ps2-narrator", "ps2-npc", "finance-bro", "mockumentary", "town-narrator", "town-narrator-f", "cutscene-monologue",
        "cutscene-friend", "ps2-hero", "ps2-boss", "ps2-sidekick", "ps2-intern", "ps2-heroine", "ps2-bright", "ps2-npc-f", "ps2-elder"]
check(set(NEW2) <= set(presets.PRESETS) and presets.PRESETS["explainer"] == {"voice": "af_heart", "speed": 1.05, "pause": 1.0,
      "energy": 0.5, "about": "clear explainer pace, female"}, "viral-shorts presets exist; explainer unchanged")
d2 = presets.describe()
check(all(d2[p]["grade"] for p in NEW2) and all(k not in presets.resolve({"preset": p}) for p in NEW2 for k in presets.META),
      "describe() grades T/P blends by their timbre voice; descriptive keys (f0/sex/accent) never reach synthesis")
lp = json.loads((Path(__file__).resolve().parents[2] / "docs" / "research" / "lowpoly-presets.json").read_text())
lp_ids = [p["id"] for p in lp["presets"]] + list((lp.get("aliases") or {}).keys())
check(all(i in presets.STYLE_VOICES for i in lp_ids)
      and all(v["narrator"] is None or v["narrator"] in presets.PRESETS for v in presets.STYLE_VOICES.values())
      and all(c in presets.PRESETS for v in presets.STYLE_VOICES.values() for c in v["cast"]),
      f"every low-poly style id has default voices that are real presets ({len(lp_ids)} ids)")
bad = []
for sid in presets.STYLE_VOICES:
    fs = presets.for_style(sid, 4)
    voices = [fs["narrator"]] + fs["cast"] if fs["narrator"] else fs["cast"]
    if any(presets.too_close(a, b) for i, a in enumerate(voices) for b in voices[i + 1:]):
        bad.append((sid, voices))
check(not bad and presets.for_style("nope") is None, f"for_style: narrator + 4 cast voices never too close to each other {bad[:2]}")
co = glue.over({"voice": "am_michael", "emote": "x"}, "ps2-npc")
c = glue.line_cfg(co)
check(c["flat"] is True and c["fx"] == "npc" and c["gate_db"] == -40 and c["voice"] == "am_puck/bm_daniel" and co["emote"] == "x",
      "a viral-shorts preset carries flat/fx/gate_db through glue")
jf = glue.plan({}, "Are you sure? Yes!", {"preset": "ps2-npc"}, ["Are you sure? Yes!"])
jn = glue.plan({}, "Are you sure? Yes!", dict(presets.resolve({"preset": "ps2-npc"}), flat=None), ["Are you sure? Yes!"])
check("?" not in jf["say"] and "!" not in jf["say"] and "?" in jn["say"] and jf["key"] != jn["key"]
      and render.raw_key(jf) != render.raw_key(jn), "flat: ?/! read as statements, and that is in both cache keys")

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
check(all(np.abs(dsp.apply_fx(z, sr, f)).max() < 1e-9 for f in ("ps2", "cutscene", "npc", "doc", "bro", "dry", "room", "ps2+room")),
      "every new fx turns digital silence into digital silence (no noise source)")
burst = np.concatenate([np.zeros(sr // 2), 0.3 * np.sin(2 * np.pi * 220 * t[: sr // 4]), np.zeros(sr)])
rv = dsp.room(burst, sr)
late = rv[sr // 2 + sr // 4 + int(0.15 * sr):]
check(len(rv) >= len(burst) and np.abs(rv[: sr // 2]).max() < 1e-9 and np.abs(late).max() < 1e-3,
      "room: nothing before the sound, gated tail gone 150 ms after it (no wash between words)")
noise = np.random.default_rng(1).standard_normal(sr) * 0.1
bl = dsp.band_limit(noise, sr, 22050)
spec_bl = np.abs(np.fft.rfft(bl)) ** 2
fq = np.fft.rfftfreq(len(bl), 1 / sr)
check(spec_bl[fq > 11200].sum() < 1e-5 * spec_bl.sum(), "band_limit(22050) leaves nothing above 11.025 kHz")
cr = dsp.crush(np.concatenate([np.zeros(100), 0.5 * np.sin(2 * np.pi * 300 * t[:sr // 4]), 1e-4 * np.sin(2 * np.pi * 300 * t[:sr // 4])]), sr, 8)
check(not np.any(cr[:100]) and len(np.unique(np.round(cr[200:sr // 4] / (0.5 / 128), 6))) < 260
      and np.allclose(cr[-sr // 8:], 1e-4 * np.sin(2 * np.pi * 300 * t[:sr // 4])[-sr // 8:], atol=1e-7),
      "crush: zero stays zero, loud parts quantised, quiet tails left clean (no quantisation hiss)")

# ----------------------------------------------------------------------------- voice3: tags, plain/clean presets, Qwen3-TTS wiring
from voice import qwen_engine
clean, pauses, emph = normalize.markup("Okay. <short pause> So I sold the car <breath> and, <laugh> honestly? <pause 2> Fine. <long pause>")
check(clean == "Okay. So I sold the car and, honestly? Fine." and "<" not in clean
      and pauses == {1: 0.5, 6: 0.3, 7: 0.4, 8: 2.0, 9: 1.2},
      f"vocal tags never reach captions; with Kokoro they become real silence {pauses}")
check(normalize.vocal_tags("Wait <sigh> *really* <chuckle> ok") == [(1, "sigh"), (2, "chuckle")]
      and normalize.markup("a <unknown tag> b")[0] == "a <unknown tag> b", "vocal_tags positions; unknown tags are left alone")
check(render.pause_table({"sentence": 0.5})["sentence"] == 0.5 and render.pause_table({"sentence": 0.5})["comma"] == 0.16
      and render.pause_table({"sentence": 0.5}, {"sentence": 0.3})["sentence"] == 0.3, "a voice's own sentence pause (s); spec gaps win")
check(glue.plan({}, "One. Two.", {"preset": "explainer-plain"}, ["One. Two."])["pauses"]["sentence"] == 0.5
      and presets.PRESETS["explainer-plain"]["voice"] == "af_heart" and presets.PRESETS["explainer-plain"]["speed"] == 1.0,
      "explainer-plain: stock af_heart, speed 1.0, 0.5 s between sentences")
CLEAN = ["cutscene-monologue-clean", "finance-bro-clean", "ps2-intern-clean"]
check(all(p in presets.PRESETS and not presets.PRESETS[p].get("pitch") and "/" not in presets.PRESETS[p]["voice"]
          and presets.PRESETS[p]["fx"] == "clean" for p in CLEAN), "clean variants: no pitch shift, no T/P split, only the clean EQ")
cl = dsp.apply_fx(noise, sr, "clean")
S0, S1 = np.abs(np.fft.rfft(noise)) ** 2, np.abs(np.fft.rfft(cl)) ** 2
db = lambda lo, hi: 10 * np.log10(S1[(fq >= lo) & (fq < hi)].sum() / S0[(fq >= lo) & (fq < hi)].sum())
check(abs(db(500, 2500)) < 0.5 and abs(db(6000, 9000)) < 1.5 and np.abs(dsp.apply_fx(z, sr, "clean")).max() < 1e-9,
      f"clean fx is gentle: 0.5-2.5 kHz {db(500, 2500):+.2f} dB, 6-9 kHz {db(6000, 9000):+.2f} dB, silence stays silent")
NAT = [k for k, v in presets.PRESETS.items() if v.get("engine") == "qwen"]
THEATRE = ("hushed", "dramatic", "whisper", "theatrical", "epic", "intense", "booming", "sinister", "breathless")
check(set(NAT) >= {"natural-explainer", "natural-host", "natural-guide", "natural-cutscene", "natural-finance-bro",
                   "natural-intern", "natural-town-narrator", "natural-mockumentary"}
      and all(presets.PRESETS[k]["persona"] and not any(w in presets.PRESETS[k]["persona"].lower() for w in THEATRE)
              and presets.PRESETS.get(presets.PRESETS[k]["fallback"], {}).get("engine", "kokoro") == "kokoro" for k in NAT)
      and all("persona" not in presets.PRESETS[k] for k in presets.PRESETS if k not in NAT),
      "natural presets: Qwen3-TTS, a cast-like persona without theatrical words, a Kokoro fallback preset")
d3 = presets.describe()
check(d3["natural-cutscene"]["engine"] == "qwen" and d3["explainer"]["engine"] == "kokoro" and d3["natural-cutscene"]["grade"] is None,
      "describe() reports the engine per preset")
src = (Path(qwen_engine.__file__).read_text() + Path(qwen_engine.__file__).with_name("qwen_worker.py").read_text())
check(not any(m in src for m in ("urllib", "requests", "socket", "http.client", "snapshot_download", "from_pretrained(\"Qwen/"))
      and 'HF_HUB_OFFLINE' in src, "Qwen3-TTS engine makes no network calls (offline flags set, local model folders only)")
# not installed -> Kokoro fallback at plan time, one notice
os.environ["STUDIO_QWEN_PY"] = str(tmp / "nope" / "python")
glue.NOTICES.clear()
fc = glue.line_cfg(glue.over({}, "natural-cutscene"))
glue.line_cfg(glue.over({}, "natural-intern"))
check(fc["engine"] == "kokoro" and fc["_preset"] == "cutscene-monologue" and "persona" not in fc
      and len(glue.NOTICES) == 1 and glue.NOTICES[0].startswith("Qwen3-TTS voice unavailable (not installed"),
      f"Qwen3-TTS not installed: the preset's Kokoro fallback, one clear notice {glue.NOTICES}")
check(glue.line_cfg(dict(glue.over({}, "natural-host"), emote="shocked"))["lead"] > 0, "the fallback keeps the line's emote")
# a fake install (paths only) so plan() keeps the Qwen config; synthesis is mocked below
fake = tmp / "qwen"
(fake / "bin").mkdir(parents=True)
(fake / "bin" / "python").write_text("")
for dname in ("Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Qwen3-TTS-12Hz-0.6B-Base"):
    (fake / "models" / dname).mkdir(parents=True)
    (fake / "models" / dname / "model.safetensors").write_text("")
os.environ["STUDIO_QWEN_PY"] = str(fake / "bin" / "python")
os.environ["STUDIO_QWEN_MODELS"] = str(fake / "models")
qc = glue.line_cfg(glue.over({}, "natural-cutscene"))
check(qc["engine"] == "qwen" and "speed" not in qc and "pitch" not in qc and qc["persona"] and qc["seed"] == 7,
      "installed: the Qwen config carries the persona; no speed/pitch (not controls of this engine)")
T = "You met me at a very strange time in my life."
kq = lambda c: glue.plan({}, T, {"preset": c} if isinstance(c, str) else c, [T])
k0 = kq("natural-cutscene")
kv = [kq(dict(glue.over({}, "natural-cutscene"), **kv))["key"] for kv in
      ({"persona": "Someone else entirely."}, {"seed": 8}, {"qmode": "design", "style": "a little amused"})]
kv.append(kq("natural-intern")["key"])
kv.append(glue.plan({}, T, {"preset": "cutscene-monologue"}, [T])["key"])
check(len(set(kv + [k0["key"]])) == len(kv) + 1 and k0["fb"]["cfg"]["engine"] == "kokoro" and k0["fb"]["phrases"] != k0["phrases"]
      and render.raw_key(k0) != render.raw_key(kq(dict(glue.over({}, "natural-cutscene"), persona="x"))),
      "cache keys include engine, persona, seed, design-mode line style; the Kokoro fallback job is planned alongside")
check(glue.line_cfg(dict(glue.over({}, "natural-cutscene"), style="a little amused")).get("line_style") is None
      and glue.line_cfg(dict(glue.over({}, "natural-cutscene"), qmode="design", style="a little amused"))["line_style"] == "a little amused",
      "per-line momentary style goes to the model only in VoiceDesign mode")
check(qwen_engine.chunks("One two. " * 50, 30) and all(len(c.split()) <= 30 for c in qwen_engine.chunks("One two three. " * 40, 30)),
      "long lines are split at sentence ends for the model")
check(glue.use_v2({"engine": "qwen"}), "a Qwen voice takes the v2 path")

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
    # ---- viral-shorts presets: timbre/prosody split, pitch matches the metadata, flatness, clean gaps
    pk = eng.pack("am_liam/am_onyx")
    check(np.array_equal(pk[..., :128], eng.pack("am_liam")[..., :128]) and np.array_equal(pk[..., 128:], eng.pack("am_onyx")[..., 128:]),
          "'T/P' voice: timbre half from T, prosody half from P")

    def f0s(x):
        """YIN-style F0 (cumulative-mean-normalised difference with exact window energies), voiced frames only."""
        n, h = int(0.04 * sr), int(0.01 * sr)
        lo, hi = sr // 400, sr // 60
        fr = np.stack([x[i:i + n] for i in range(0, len(x) - n, h)]).astype(np.float64)
        rms = np.sqrt((fr ** 2).mean(1))
        out = []
        for f_, r_ in zip(fr, rms):
            if r_ < rms.max() * 0.03:
                continue
            c2 = np.concatenate([[0.0], np.cumsum(f_ ** 2)])
            tau = np.arange(hi + 1)
            ac = np.correlate(f_, f_, "full")[n - 1:n + hi]
            d = c2[n - tau] + (c2[n] - c2[tau]) - 2 * ac
            cm = d[1:] * np.arange(1, len(d)) / np.maximum(np.cumsum(d[1:]), 1e-12)
            seg = cm[lo - 1:hi - 1]
            below = np.flatnonzero(seg < 0.15)
            if len(below):
                j = int(below[0])
                while j + 1 < len(seg) and seg[j + 1] < seg[j]:
                    j += 1
            else:
                j = int(np.argmin(seg))
                if seg[j] > 0.35:
                    continue
            out.append(sr / (lo + j))
        return np.array(out)

    LN = ["He opened the spreadsheet. Nobody believed in him. Not even the spreadsheet.",
          "Welcome to the town of Brickhollow, where every citizen must own exactly one chair.",
          "Day forty. The lemonade stand is now valued at two hundred dollars. Have I slept? No.",
          "Bro, that's not a business plan. That's a folding table."]

    def floor_and_f0(pre):
        audio, ws = [], []
        off = 0
        for ln in LN:
            (clip, meta, words), = render.render_line(glue.plan({}, ln, {"preset": pre}, [ln]), engine=eng)
            ws += [(int((meta["lead"] + a) * sr) + off, int((meta["lead"] + b) * sr) + off) for _, a, b in words]
            audio.append(clip); off += len(clip)
        a = np.concatenate(audio).astype(np.float64)
        e = dsp._env(a, sr, 10)
        mask = np.zeros(len(a), bool)
        for (_, e0), (s1, _) in zip(ws, ws[1:]):
            if int(0.13 * sr) <= s1 - e0 < int(0.5 * sr):  # the pauses between words
                mask[e0 + int(0.015 * sr):s1 - int(0.015 * sr)] = True
        q = mask & (e < 10 ** (-40 / 20))
        fl = 10 * np.log10(np.mean(a[q] ** 2) + 1e-24) if q.any() else -240.0
        f = f0s(a)
        med = float(np.median(f))
        return fl, med, float(np.std(12 * np.log2(f / med))), a, ws
    t0 = time.time()
    meas = {p: floor_and_f0(p) for p in NEW2 + ["deadpan", "narrator-warm-male", "hype", "duo-male", "duo-sidekick"]}
    old_med = float(np.median([meas[p][0] for p in ("deadpan", "narrator-warm-male", "hype", "duo-male", "duo-sidekick")]))
    loud = [p for p in NEW2 if meas[p][0] > old_med + 1.0]
    check(not loud, f"new presets leave less between words than the old ones (old median {old_med:.1f} dBFS; worst new "
          f"{max(meas[p][0] for p in NEW2):.1f}) {loud}")
    offp = [(p, round(meas[p][1]), presets.PRESETS[p]["f0"]) for p in NEW2 if abs(12 * np.log2(meas[p][1] / presets.PRESETS[p]["f0"])) > 2.0]
    check(not offp, f"measured pitch matches each preset's f0 metadata within 2 st {offp}")
    check(all(np.abs(meas[p][3]).max() <= 0.8901 and all(b >= a for (a, _), (b, _) in zip(meas[p][4], meas[p][4][1:])) for p in NEW2),
          f"all {len(NEW2)} viral-shorts presets render: peak <= -1 dBFS, monotonic word times ({time.time() - t0:.1f}s)")
    check(meas["ps2-narrator"][1] < meas["deadpan"][1] * 0.85 and meas["ps2-narrator"][2] < meas["deadpan"][2]
          and meas["town-narrator"][2] < meas["narrator-warm-male"][2],
          f"ps2-narrator is lower and flatter than deadpan ({meas['ps2-narrator'][1]:.0f} Hz / {meas['ps2-narrator'][2]:.1f} st "
          f"vs {meas['deadpan'][1]:.0f} Hz / {meas['deadpan'][2]:.1f} st); town-narrator flatter than narrator-warm-male")
    mono = ("I rented a lighthouse to focus on my startup. The startup is a lighthouse now. Nobody has visited. "
            "The seagulls are my investors. They want a bigger share of the fries. You met me at a very strange time in my life.")
    (clip, meta, words), = render.render_line(glue.plan({}, mono, {"preset": "cutscene-monologue"}, [mono]), engine=eng)
    ends = [i for i, w_ in enumerate(mono.split()) if w_.endswith(".")][:-1]
    sp = [words[i + 1][1] - words[i][2] for i in ends]
    rate = len(words) / (words[-1][2] - words[0][1])
    check(max(sp) - min(sp) > 0.15 and min(sp) > 0.25 and 2.1 <= rate <= 2.9,
          f"cutscene-monologue: uneven sentence pauses {[round(x, 2) for x in sp]} s, {rate:.2f} words/s (references ~2.4)")
    S = np.abs(np.fft.rfft(clip.astype(np.float64))) ** 2
    fq = np.fft.rfftfreq(len(clip), 1 / sr)
    hi_db = 10 * np.log10(S[(fq >= 4000) & (fq < 8000)].sum() / S.sum())
    check(-31 < hi_db < -21, f"'dry' fx: 4-8 kHz sits {hi_db:.1f} dB under the total (references -24 to -27)")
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
    # ------------------------------------------------------------------------- Qwen3-TTS with a mocked worker
    # The "model" here is Kokoro speaking the requested text, so the alignment can be checked against Kokoro's own
    # predicted word times for the same audio.
    import wave as _wave
    calls = []

    class FakeWorker:
        fail = None

        def call(self, req, timeout=600):
            calls.append(req)
            if self.fail:
                raise qwen_engine.QwenUnavailable(self.fail)
            _s, _w = normalize.spoken(req["text"])
            its = eng.phoneme_words(_s, len([x for x in _s.split() if any(ch.isalnum() for ch in x)]))
            a_, _, _ = eng.synth(its, "am_michael", 1.0)
            with _wave.open(req["out"], "wb") as wv:
                wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(24000)
                wv.writeframes((np.clip(a_, -1, 1) * 32767).astype("<i2").tobytes())
            return {"ok": True, "sr": 24000}
    fw = FakeWorker()
    real_worker = qwen_engine.worker
    qwen_engine.worker = lambda: fw
    try:
        mono = "I had just sold my car. You met me at a very strange time in my life."
        sw = [w_ for w_ in mono.replace(".", "").split()]
        a_q, sp_q, ph_q = qwen_engine.synth(mono, sw, qwen_engine_cfg := glue.line_cfg(glue.over({}, "natural-cutscene")))
        its = eng.phoneme_words(mono, len(sw))
        a_k, sp_k, _ = eng.synth(its, "am_michael", 1.0)
        err = [abs(a[0] - b[0]) / sr for a, b in zip(sp_q, sp_k)]
        ops = [c["op"] for c in calls]
        check(len(sp_q) == len(sw) and all(b[0] >= a[1] - 1 for a, b in zip(sp_q, sp_q[1:])) and ph_q
              and ops[0] == "design" and ops[1] == "clone" and calls[0]["instruct"] == qwen_engine_cfg["persona"]
              and calls[1]["text"] == mono and set(calls[1]) == {"op", "text", "ref_wav", "ref_text", "seed", "out"},
              f"qwen: designed reference once, then the line cloned from it; only text/persona/seed leave the process")
        try:
            import mlx_whisper  # noqa
            check(np.median(err) < 0.08, f"qwen: whisper word starts match the audio (median error {np.median(err) * 1000:.0f} ms)")
        except ImportError:
            print("SKIP whisper alignment accuracy (mlx_whisper not installed)")
        jq = glue.plan({}, "Stop scrolling. You met me at a very strange time.", {"preset": "natural-cutscene"},
                       ["Stop scrolling.", "You met me at a very strange time."])
        rq = render.render_line(jq)
        wq = [w_ for _, _, ws in rq for w_ in ws]
        check(len(rq) == 2 and [len(ws) for _, _, ws in rq] == [2, 8] and all(m_["phonemes"] for _, m_, _ in rq)
              and all(p_["v"] in set(render.VISEME.values()) | {"sil"} for _, m_, _ in rq for p_ in m_["phonemes"])
              and all(b[1] >= a[2] - 1e-6 for a, b in zip(rq[1][2], rq[1][2][1:])),
              "qwen line -> caption phrases with word times and viseme tracks (captions + lip sync)")
        # runtime failure: the line is rendered by the Kokoro fallback, flagged; the next run retries Qwen3-TTS
        cache = tmp / "qcache"; cache.mkdir()
        fw.fail = "worker timed out"
        glue.NOTICES.clear()
        jf_ = glue.plan({}, "Totally normal day at the office.", {"preset": "natural-intern"}, ["Totally normal day at the office."])
        def studio_write(p_, a_):
            with _wave.open(str(p_), "wb") as wv:
                wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(24000)
                wv.writeframes((np.clip(a_, -1, 1) * 32767).astype("<i2").tobytes())
        glue.synth_jobs(cache, [jf_], studio_write)
        m1 = glue.meta(cache, jf_["phrases"][0])
        check(m1 and m1.get("fallback") == "kokoro" and glue.NOTICES == ["Qwen3-TTS voice unavailable (worker timed out), using Kokoro"],
              f"qwen failure mid-run: Kokoro fallback saved under the line's keys, one notice {glue.NOTICES}")
        fw.fail = None
        n = glue.synth_jobs(cache, [jf_], studio_write)
        check(n == 1 and not glue.meta(cache, jf_["phrases"][0]).get("fallback"), "next run re-renders a fallback line with Qwen3-TTS")
        check(glue.synth_jobs(cache, [jf_], studio_write) == 0, "then it is cached")
    finally:
        qwen_engine.worker = real_worker
    for k_ in ("STUDIO_QWEN_PY", "STUDIO_QWEN_MODELS"):
        os.environ.pop(k_, None)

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

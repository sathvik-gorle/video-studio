#!/usr/bin/env python3
"""Video Studio engine.

  studio doctor                         check dependencies
  studio new <slug> [--format vertical] create a project folder with a starter video.json
  studio transcribe <audio>             voice prompt -> text
  studio images <project> "<query>"     find + download openly licensed photos (with credits)
  studio tts <project>                  narration -> voice.wav + timeline.json (phrase timing, cues, captions)
  studio build <project>                write render/index.html
  studio preview <project> [--scenes 1,4] stills + layout checks + contact sheet (fast, no encode)
  studio render <project> [--workers N] frames -> video.mp4
  studio music <project>                synthesize an original music bed for the mood
  studio mix <project>                  voice + music (+ducking, loudness) + video -> out/final.mp4
  studio qa <project>                   verify the final file, contact sheet, report
  studio make <project>                 tts -> build -> preview -> render -> music -> mix -> qa
  studio learn show|add "note" [--niche x]
A <project> is a folder name under ~/VideoStudio/projects or a path.
"""
import argparse, hashlib, json, math, os, re, shutil, subprocess, sys, time, wave
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
PROJECTS = HOME / "projects"
MODELS = HOME / "models"
ENGINE = Path(__file__).resolve().parent
RUNTIME = ENGINE / "runtime"
FORMATS = {"landscape": (1920, 1080), "vertical": (1080, 1920), "square": (1080, 1080)}
THEMES = {  # theme -> background painter + default voice
    "midnight": {"bg": "mesh"}, "finance": {"bg": "grid"}, "paper": {"bg": "paper"},
    "chalk": {"bg": "paper"}, "neon": {"bg": "mesh"}, "clean": {"bg": "grid"},
    "sport": {"bg": "stripes"}, "space": {"bg": "stars"},
}
SR = 24000


def log(*a):
    print("[studio]", *a, flush=True)


def die(msg):
    print("[studio] ERROR:", msg, file=sys.stderr)
    sys.exit(1)


def proj_dir(p):
    q = Path(p).expanduser()
    if q.exists():
        return q.resolve()
    q2 = PROJECTS / p
    if q2.exists():
        return q2
    die(f"project not found: {p}")


def load_spec(pd):
    f = pd / "video.json"
    if not f.exists():
        die(f"{f} missing")
    try:
        return json.loads(f.read_text())
    except json.JSONDecodeError as e:
        die(f"video.json is not valid JSON: {e}")


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        line = re.sub(r"Bearer \S+", "Bearer ***", " ".join(map(str, cmd)))
        die(f"command failed: {line[:300]}\n{r.stderr[-2000:]}")
    return r


def have(x):
    return shutil.which(x) is not None


# ----------------------------------------------------------------------------- text utils
def split_phrases(text):
    """Sentences, then long sentences split at , ; : — so captions/reveals have fine beats."""
    text = re.sub(r"\s+", " ", (text or "").strip())
    if not text:
        return []
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“(])", text)
    out = []
    for s in sents:
        words = s.split()
        if len(words) <= 16:
            out.append((s, True))
            continue
        parts = re.split(r"(?<=[,;:—–])\s+", s)
        buf = ""
        for i, p in enumerate(parts):
            cand = (buf + " " + p).strip()
            if buf and len(buf.split()) >= 5 and len(cand.split()) > 14:
                out.append((buf, False))
                buf = p
            else:
                buf = cand
        if buf:
            out.append((buf, True))
    return out  # (text, ends_sentence)


def norm(s):
    return re.sub(r"[^a-z0-9%$ ]+", "", s.lower().replace("-", " "))


def find_cues(obj, acc):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "cue" and isinstance(v, str):
                acc.add(v)
            else:
                find_cues(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            find_cues(v, acc)
    return acc


# ----------------------------------------------------------------------------- TTS backends
class TTS:
    def __init__(self, cfg):
        self.cfg = cfg or {}
        self.engine = os.environ.get("STUDIO_TTS") or self.cfg.get("engine") or "auto"
        if self.engine == "auto":
            if os.environ.get("ELEVENLABS_API_KEY") and self.cfg.get("premium", True):
                self.engine = "elevenlabs"
            elif (MODELS / "kokoro-v1.0.onnx").exists() or (Path(os.environ.get("KOKORO_DIR", "")) / "kokoro-v1.0.onnx").exists():
                self.engine = "kokoro"
            elif os.environ.get("OPENAI_API_KEY"):
                self.engine = "openai"
            elif have("say"):
                self.engine = "say"
            elif have("espeak-ng") or have("espeak"):
                self.engine = "espeak"
            else:
                die("no TTS available: run the installer (Kokoro), or set ELEVENLABS_API_KEY / OPENAI_API_KEY")
        self._k = None
        log("voice engine:", self.engine)

    def key(self):
        return json.dumps([self.engine, self.cfg.get("voice"), self.cfg.get("speed", 1.0), self.cfg.get("style")], sort_keys=True)

    def synth(self, text, prev="", nxt=""):
        import numpy as np
        e = self.engine
        if e == "kokoro":
            if self._k is None:
                from kokoro_onnx import Kokoro
                d = Path(os.environ.get("KOKORO_DIR", MODELS))
                self._k = Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin"))
            voice = self.cfg.get("voice") or "am_michael"
            if "+" in voice:  # blend e.g. "am_michael+am_fenrir"
                a, b = voice.split("+", 1)
                voice = self._k.get_voice_style(a) * 0.5 + self._k.get_voice_style(b) * 0.5
            lang = "en-gb" if str(self.cfg.get("voice", "")).startswith("b") else "en-us"
            s, sr = self._k.create(text, voice=voice, speed=float(self.cfg.get("speed", 1.0)), lang=lang)
            return resample(np.asarray(s, dtype=np.float32), sr)
        if e == "elevenlabs":
            import urllib.request
            vid = self.cfg.get("voice_id") or os.environ.get("ELEVENLABS_VOICE_ID") or "JBFqnCBsd6RMkjVDRZzb"
            body = {"text": text, "model_id": self.cfg.get("model", "eleven_multilingual_v2"), "previous_text": prev, "next_text": nxt,
                    "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True}}
            req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=pcm_24000",
                                         data=json.dumps(body).encode(), headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
            raw = urllib.request.urlopen(req, timeout=120).read()
            return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if e == "openai":
            import urllib.request
            body = {"model": self.cfg.get("model", "gpt-4o-mini-tts"), "voice": self.cfg.get("voice", "ash"), "input": text, "response_format": "pcm",
                    "instructions": self.cfg.get("style", "Clear, warm, confident explainer narrator. Natural pace, light energy.")}
            req = urllib.request.Request("https://api.openai.com/v1/audio/speech", data=json.dumps(body).encode(),
                                         headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "Content-Type": "application/json"})
            raw = urllib.request.urlopen(req, timeout=120).read()
            return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if e in ("say", "espeak"):
            import tempfile
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "o.wav"
                if e == "say":
                    v = self.cfg.get("voice") if self.cfg.get("voice") and "_" not in self.cfg.get("voice") else "Samantha"
                    run(["say", "-v", v, "-r", str(int(185 * float(self.cfg.get("speed", 1.0)))), "-o", str(Path(td) / "o.aiff"), text])
                    run(["ffmpeg", "-y", "-i", str(Path(td) / "o.aiff"), "-ar", str(SR), "-ac", "1", str(out)])
                else:
                    exe = "espeak-ng" if have("espeak-ng") else "espeak"
                    run([exe, "-s", "165", "-w", str(Path(td) / "e.wav"), text])
                    run(["ffmpeg", "-y", "-i", str(Path(td) / "e.wav"), "-ar", str(SR), "-ac", "1", str(out)])
                return read_wav(out)
        die(f"unknown TTS engine {e}")


def resample(x, sr):
    import numpy as np
    if sr == SR:
        return x
    n = int(len(x) * SR / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def read_wav(p):
    import numpy as np
    with wave.open(str(p)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype="<i2").astype(np.float32) / 32768
    if ch > 1:
        a = a.reshape(-1, ch).mean(1)
    return resample(a, sr)


def write_wav(p, x, sr=SR):
    import numpy as np
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def trim(x, thr=0.012, keep=0.03):
    import numpy as np
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x[:int(0.1 * SR)]
    k = int(keep * SR)
    return x[max(0, idx[0] - k): min(len(x), idx[-1] + k)]


# ----------------------------------------------------------------------------- tts command
def cmd_tts(pd, spec=None):
    import numpy as np
    spec = spec or load_spec(pd)
    vcfg = spec.get("voice", {}) if isinstance(spec.get("voice"), dict) else {"voice": spec.get("voice")}
    tts = TTS(vcfg)
    pron = spec.get("pronounce", {})
    cache = pd / "audio" / "cache"; cache.mkdir(parents=True, exist_ok=True)
    fmt = spec.get("format", "landscape")
    gap_comma, gap_sent = float(spec.get("gapComma", 0.10)), float(spec.get("gapSentence", 0.24))
    head, tail = 0.18, float(spec.get("sceneTail", 0.45))
    chunks, t, scenes_tl, caps = [], 0.0, [], []
    all_phr = [(i, p) for i, s in enumerate(spec["scenes"]) for p in split_phrases(s.get("say", ""))]
    flat_i = 0
    for si, sc in enumerate(spec["scenes"]):
        phr = split_phrases(sc.get("say", ""))
        start = t
        cur = head if si else 0.35
        ptl = []
        for pi, (ptext, endsent) in enumerate(phr):
            say = ptext
            for k, v in pron.items():
                say = re.sub(r"\b" + re.escape(k) + r"\b", v, say)
            prev = all_phr[flat_i - 1][1][0] if flat_i > 0 else ""
            nxt = all_phr[flat_i + 1][1][0] if flat_i + 1 < len(all_phr) else ""
            flat_i += 1
            hkey = hashlib.sha1((tts.key() + "|" + say).encode()).hexdigest()[:16]
            cf = cache / f"{hkey}.wav"
            if cf.exists():
                a = read_wav(cf)
            else:
                a = trim(tts.synth(say, prev, nxt))
                write_wav(cf, a)
            d = len(a) / SR
            ptl.append({"text": ptext, "start": round(cur, 3), "end": round(cur + d, 3)})
            chunks.append((start + cur, a))
            cur += d + (gap_sent if endsent else gap_comma)
        if phr:
            cur = cur - (gap_sent if phr[-1][1] else gap_comma) + tail
        dur = max(cur, float(sc.get("min", 0)), float(sc.get("dur", 0)) if not phr else 0) + float(sc.get("pause", 0))
        if not phr and not sc.get("dur"):
            dur = 3.0
        # cues: word/phrase -> local time
        cues = {}
        for cue in find_cues(sc.get("visual", {}), set()):
            nc = norm(cue)
            for p in ptl:
                npt = norm(p["text"])
                j = npt.find(nc)
                if j >= 0:
                    cues[cue] = round(p["start"] + (p["end"] - p["start"]) * j / max(1, len(npt)), 3)
                    break
            else:
                log(f"  warning: scene {si+1} cue '{cue}' not found in narration")
        if cues:  # give the last cued reveal room to land
            dur = max(dur, max(cues.values()) + 1.3)
        scenes_tl.append({"id": sc.get("id", f"s{si+1}"), "start": round(start, 3), "dur": round(dur, 3), "phrases": ptl, "cues": cues})
        # captions
        maxw = int(spec.get("captionWords", 4 if fmt == "vertical" else 7))
        for p in ptl:
            words = p["text"].split()
            weights = [len(w) + 2 for w in words]
            tot = sum(weights)
            pt, acc = p["end"] - p["start"], 0
            wt = []
            for w, wg in zip(words, weights):
                s0 = start + p["start"] + pt * acc / tot
                acc += wg
                wt.append({"w": w, "s": round(s0, 3), "e": round(start + p["start"] + pt * acc / tot, 3)})
            n = max(1, math.ceil(len(wt) / maxw))
            size = math.ceil(len(wt) / n)
            for k in range(0, len(wt), size):
                g = wt[k:k + size]
                caps.append({"start": g[0]["s"], "end": g[-1]["e"], "words": g})
        t = start + dur
    total = round(t + 0.6, 3)
    voice = np.zeros(int(total * SR) + SR, dtype=np.float32)
    for st, a in chunks:
        i = int(st * SR)
        voice[i:i + len(a)] += a[: len(voice) - i]
    peak = float(np.abs(voice).max() or 1)
    voice = voice * (0.89 / peak)
    write_wav(pd / "audio" / "voice.wav", voice[: int(total * SR)])
    tl = {"total": total, "scenes": scenes_tl, "captions": caps, "tts": tts.engine}
    (pd / "timeline.json").write_text(json.dumps(tl, indent=1))
    log(f"narration: {len(chunks)} phrases, {total:.1f}s total ({tts.engine})")
    return tl


# ----------------------------------------------------------------------------- build
def latex_to_mathml(s):
    try:
        from latex2mathml.converter import convert
        return convert(s, display="block")
    except Exception:
        return None


def cmd_build(pd, spec=None):
    spec = spec or load_spec(pd)
    tlf = pd / "timeline.json"
    if not tlf.exists():
        die("run `studio tts` first")
    tl = json.loads(tlf.read_text())
    if len(tl["scenes"]) != len(spec["scenes"]):
        die("timeline is stale (scene count changed) — run `studio tts` again")
    rd = pd / "render"; (rd / "assets").mkdir(parents=True, exist_ok=True)
    fmt = spec.get("format", "landscape")
    w, h = FORMATS.get(fmt, FORMATS["landscape"])
    th = spec.get("theme", "midnight")
    th = th if isinstance(th, dict) else {"name": th}
    name = th.get("name", "midnight")
    if name not in THEMES:
        log(f"unknown theme {name}; using midnight"); name = "midnight"
    s = json.loads(json.dumps(spec))
    s["_w"], s["_h"], s["_fps"] = w, h, int(spec.get("fps", 30))
    s["_theme"] = {"name": name, "bg": th.get("bg") or THEMES[name]["bg"]}
    for sc in s["scenes"]:
        v = sc.get("visual") or {}
        if v.get("type") == "equation" and v.get("latex") and not v.get("mathml"):
            v["mathml"] = latex_to_mathml(v["latex"])
        if v.get("type") == "image" and v.get("src") and not str(v["src"]).startswith(("http", "data:")):
            src = Path(v["src"]).expanduser()
            src = src if src.is_absolute() else pd / src
            if src.exists():
                shutil.copy(src, rd / "assets" / src.name)
                v["src"] = "assets/" + src.name
            else:
                log(f"  warning: image not found {src}")
    overrides = ""
    for k, var in (("accent", "--acc"), ("accent2", "--acc2"), ("bgColor", "--bg"), ("fg", "--fg")):
        if th.get(k):
            overrides += f"{var}:{th[k]};"
    if th.get("font"):
        overrides += f"--font-display:{th['font']};"
    css = (RUNTIME / "themes.css").read_text()
    js = (RUNTIME / "runtime.js").read_text()
    def safe(o):
        return json.dumps(o).replace("</", "<\\/")
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css}
#stage{{{overrides}}}</style></head><body><div id="stage" class="theme-{name}"></div>
<script>window.__SPEC={safe(s)};window.__TL={safe(tl)};window.__errors=[];window.addEventListener('error',e=>window.__errors.push(String(e.message)));</script>
<script>{js}</script></body></html>"""
    (rd / "index.html").write_text(html)
    log("built", rd / "index.html", f"{w}x{h}", f"theme={name}")
    return rd / "index.html"


# ----------------------------------------------------------------------------- browser
def launch_browser(pw):
    args = ["--disable-gpu", "--font-render-hinting=none", "--hide-scrollbars", "--disable-lcd-text"]
    err = None
    for kw in ({}, {"channel": "chrome"}, {"executable_path": os.environ.get("STUDIO_CHROME", "")}):
        if "executable_path" in kw and not kw["executable_path"]:
            continue
        try:
            return pw.chromium.launch(args=args, **kw)
        except Exception as ex:
            err = ex
    die(f"could not start a browser renderer: {str(err)[:200]}\nfix: python -m playwright install chromium")


def open_page(index, w, h, pw):
    b = launch_browser(pw)
    pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
    pg.goto(index.resolve().as_uri())
    pg.wait_for_function("window.__ready === true", timeout=60000)
    pg.evaluate("document.fonts.ready")
    return b, pg


def cmd_preview(pd, scenes=None, quiet=False):
    from playwright.sync_api import sync_playwright
    spec = load_spec(pd)
    tl = json.loads((pd / "timeline.json").read_text())
    w, h = FORMATS.get(spec.get("format", "landscape"))
    qd = pd / "qa"; shutil.rmtree(qd, ignore_errors=True); qd.mkdir(parents=True)
    picks = [int(x) - 1 for x in scenes.split(",")] if scenes else range(len(tl["scenes"]))
    shots, issues = [], []
    check_js = """() => {
      const st = document.getElementById('stage').getBoundingClientRect(); const out = [];
      const cap = document.querySelector('.captions'); const capTop = st.bottom - (st.height > st.width ? st.height*0.28 : st.height*0.13);
      document.querySelectorAll('.scene').forEach((sc, i) => {
        if (sc.style.display === 'none' || +sc.style.opacity < 0.5) return;
        sc.querySelectorAll('.scene-inner *').forEach(el => {
          if (!el.children.length && el.textContent.trim()) {
            const r = el.getBoundingClientRect(); if (!r.width) return;
            if (r.right > st.right + 2 || r.left < st.left - 2 || r.top < st.top - 2) out.push('overflow: "' + el.textContent.trim().slice(0,40) + '"');
            else if (!sc.querySelector('.scene-inner.full') && r.bottom > capTop && r.bottom < st.bottom) out.push('near captions: "' + el.textContent.trim().slice(0,40) + '"');
          }
        });
      });
      return [...new Set(out)].slice(0, 6);
    }"""
    with sync_playwright() as pw:
        b, pg = open_page(pd / "render" / "index.html", w, h, pw)
        for i in picks:
            sc = tl["scenes"][i]
            t = sc["start"] + max(0.3, sc["dur"] * 0.82 - 0.2)
            pg.evaluate(f"seek({t})")
            f = qd / f"scene{i+1:02d}.png"
            pg.screenshot(path=str(f))
            shots.append((f, f"{i+1}. {spec['scenes'][i].get('visual', {}).get('type', '?')}  {sc['dur']:.1f}s"))
            for msg in pg.evaluate(check_js):
                issues.append(f"scene {i+1}: {msg}")
        errs = pg.evaluate("window.__errors")
        b.close()
    issues += [f"js error: {e}" for e in errs]
    sheet = contact_sheet(shots, qd / "contact_sheet.jpg", w, h)
    rep = qd / "layout_issues.txt"
    rep.write_text("\n".join(issues) or "no layout issues found")
    if not quiet:
        log(f"preview: {len(shots)} stills -> {sheet}")
        for x in issues:
            log("  ⚠", x)
    return sheet, issues


def contact_sheet(shots, out, w, h):
    from PIL import Image, ImageDraw, ImageFont
    cols = 4 if w >= h else 6
    tw = 480 if w >= h else 270
    th = int(tw * h / w)
    rows = math.ceil(len(shots) / cols)
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 10, rows * (th + 34) + 10), (20, 20, 24))
    try:
        font = ImageFont.truetype("Arial.ttf", 18)
    except Exception:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 18)
        except Exception:
            font = ImageFont.load_default()
    d = ImageDraw.Draw(sheet)
    for k, (f, label) in enumerate(shots):
        im = Image.open(f).convert("RGB").resize((tw, th))
        x, y = 10 + (k % cols) * (tw + 10), 10 + (k // cols) * (th + 34)
        sheet.paste(im, (x, y))
        d.text((x + 2, y + th + 6), label, fill=(220, 220, 230), font=font)
    sheet.save(out, quality=88)
    return out


def _render_range(args):
    index, w, h, fps, f0, f1, out, total = args
    from playwright.sync_api import sync_playwright
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps), out], stdin=subprocess.PIPE)
    with sync_playwright() as pw:
        b, pg = open_page(Path(index), w, h, pw)
        for f in range(f0, f1):
            pg.evaluate(f"seek({f / fps})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=93))
        b.close()
    ff.stdin.close()
    ff.wait()
    return out


def cmd_render(pd, workers=None):
    from multiprocessing import Pool
    spec = load_spec(pd)
    tl = json.loads((pd / "timeline.json").read_text())
    w, h = FORMATS.get(spec.get("format", "landscape"))
    fps = int(spec.get("fps", 30))
    nframes = int(math.ceil(tl["total"] * fps))
    workers = workers or max(1, min(8, (os.cpu_count() or 4) // 2))
    workers = min(workers, max(1, nframes // 60))
    seg = math.ceil(nframes / workers)
    rd = pd / "render"; segd = rd / "segments"; shutil.rmtree(segd, ignore_errors=True); segd.mkdir(parents=True)
    jobs = [(str(rd / "index.html"), w, h, fps, i * seg, min(nframes, (i + 1) * seg), str(segd / f"seg{i:02d}.mp4"), nframes) for i in range(workers) if i * seg < nframes]
    t0 = time.time()
    log(f"rendering {nframes} frames @ {w}x{h} {fps}fps with {len(jobs)} workers…")
    with Pool(len(jobs)) as p:
        outs = p.map(_render_range, jobs)
    lst = segd / "list.txt"
    lst.write_text("".join(f"file '{Path(o).name}'\n" for o in outs))
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(rd / "video.mp4")])
    log(f"video rendered in {time.time() - t0:.0f}s -> {rd / 'video.mp4'}")
    return rd / "video.mp4"


# ----------------------------------------------------------------------------- music
MOODS = {
    # (bpm, chords as semitone stacks from A3=0, pulse, brightness)
    "calm": (72, [[3, 7, 10, 14], [0, 3, 7, 10], [-4, 0, 3, 7], [-2, 2, 5, 9]], "none", 0.5),
    "focus": (90, [[0, 3, 7, 12], [-4, 0, 3, 8], [3, 7, 10, 15], [-2, 2, 5, 10]], "arp", 0.55),
    "upbeat": (112, [[3, 7, 10, 15], [-2, 2, 5, 10], [0, 3, 7, 12], [-4, 0, 3, 8]], "drive", 0.75),
    "tense": (84, [[0, 3, 7, 12], [1, 4, 8, 13], [0, 3, 7, 12], [-2, 1, 5, 10]], "pulse", 0.4),
    "epic": (80, [[0, 3, 7, 12], [-4, 0, 3, 8], [-7, -3, 0, 5], [-2, 2, 5, 10]], "swell", 0.6),
    "wonder": (76, [[5, 9, 12, 16], [3, 7, 10, 14], [0, 4, 7, 11], [-2, 2, 5, 9]], "arp", 0.65),
}


def synth_music(total, mood="focus", seed=1):
    import numpy as np
    MSR = 44100
    bpm, chords, pulse, bright = MOODS.get(mood, MOODS["focus"])
    beat = 60 / bpm
    bar = beat * 4
    n = int((total + 2) * MSR)
    t = np.arange(n) / MSR
    out = np.zeros((n, 2), dtype=np.float32)
    f = lambda semi: 220.0 * 2 ** (semi / 12)
    rng = np.random.default_rng(seed)
    nbars = int(math.ceil((total + 2) / bar))
    for b in range(nbars):
        ch = chords[b % len(chords)]
        a0, a1 = int(b * bar * MSR), min(n, int((b + 1) * bar * MSR + 0.6 * MSR))
        tt = t[a0:a1] - b * bar
        env = np.minimum(1, tt / 0.6) * np.minimum(1, np.maximum(0, (bar + 0.6 - tt) / 0.9))
        pad = np.zeros_like(tt)
        for semi in ch:
            fr = f(semi - 12)
            for det in (-0.12, 0.0, 0.11):
                ph = rng.random() * 6.28
                pad += np.sin(2 * np.pi * fr * (1 + det / 100) * tt + ph) * 0.6 + 0.18 * np.sin(4 * np.pi * fr * (1 + det / 100) * tt + ph) * bright
        pad *= env * 0.035
        bass = np.sin(2 * np.pi * f(ch[0] - 24) * tt) * env * 0.09
        seg = pad + bass
        if pulse in ("arp", "drive"):
            step = beat / (2 if pulse == "arp" else 2)
            for k in range(int(bar / step)):
                s0 = int(k * step * MSR)
                L = min(len(tt) - s0, int(0.5 * MSR))
                if L <= 0:
                    continue
                note = ch[k % len(ch)] + (12 if k % 4 == 3 else 0)
                tl_ = np.arange(L) / MSR
                pl = (np.sin(2 * np.pi * f(note) * tl_) + 0.3 * np.sin(4 * np.pi * f(note) * tl_)) * np.exp(-tl_ * 9) * (0.05 if pulse == "arp" else 0.04)
                seg[s0:s0 + L] += pl
        if pulse == "drive":
            for k in range(4):
                s0 = int(k * beat * MSR)
                L = min(len(tt) - s0, int(0.25 * MSR))
                if L <= 0:
                    continue
                tl_ = np.arange(L) / MSR
                seg[s0:s0 + L] += np.sin(2 * np.pi * (55 + 90 * np.exp(-tl_ * 30)) * tl_) * np.exp(-tl_ * 14) * 0.22
                if k % 2:
                    hs = int(0.5 * beat * MSR)
                    L2 = min(len(tt) - s0 - hs, int(0.06 * MSR))
                    if L2 > 0:
                        seg[s0 + hs:s0 + hs + L2] += rng.standard_normal(L2) * np.exp(-np.arange(L2) / MSR * 60) * 0.02
        if pulse == "pulse":
            for k in range(8):
                s0 = int(k * beat / 2 * MSR)
                L = min(len(tt) - s0, int(0.18 * MSR))
                if L > 0:
                    tl_ = np.arange(L) / MSR
                    seg[s0:s0 + L] += np.sin(2 * np.pi * f(ch[0] - 12) * tl_) * np.exp(-tl_ * 18) * 0.06
        if pulse == "swell":
            seg *= 0.7 + 0.5 * np.sin(np.pi * np.clip(tt / bar, 0, 1))
        out[a0:a1, 0] += seg
        out[a0:a1, 1] += seg
    # simple stereo widening + soft lowpass
    d = int(0.011 * MSR)
    out[d:, 1] = 0.85 * out[d:, 1] + 0.15 * out[:-d, 0]
    k = 0.18
    for c in range(2):
        x = out[:, c]
        y = np.empty_like(x); acc = 0.0
        # vectorized one-pole lowpass via lfilter-like cumulative approach
        try:
            from scipy.signal import lfilter
            y = lfilter([k], [1, k - 1], x).astype(np.float32)
        except Exception:
            for i in range(0, len(x)):
                acc += k * (x[i] - acc); y[i] = acc
        out[:, c] = y
    fade = int(2.5 * MSR)
    out[:fade] *= np.linspace(0, 1, fade)[:, None]
    end = int(total * MSR)
    out[end - fade:end] *= np.linspace(1, 0, fade)[:, None]
    out[end:] = 0
    out /= max(1e-6, float(np.abs(out).max())) / 0.7
    return out[: end + MSR], MSR


def cmd_music(pd, spec=None):
    spec = spec or load_spec(pd)
    m = spec.get("music", {"mood": "focus"})
    if m in (False, None) or (isinstance(m, dict) and m.get("mood") == "none"):
        log("music: none"); return None
    m = m if isinstance(m, dict) else {"mood": m}
    tl = json.loads((pd / "timeline.json").read_text())
    if m.get("file"):
        src = Path(m["file"]).expanduser()
        src = src if src.is_absolute() else pd / src
        dst = pd / "audio" / "music.wav"
        run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(src), "-t", str(tl["total"]), "-ar", "44100", "-ac", "2",
             "-af", f"afade=t=in:d=2,afade=t=out:st={max(0, tl['total'] - 3)}:d=3", str(dst)])
        log("music: using", src); return dst
    x, sr = synth_music(tl["total"], m.get("mood", "focus"), seed=int(hashlib.sha1(spec.get("title", "x").encode()).hexdigest()[:6], 16))
    dst = pd / "audio" / "music.wav"
    write_wav(dst, x, sr)
    log(f"music: synthesized '{m.get('mood', 'focus')}' bed")
    return dst


def cmd_mix(pd, spec=None):
    spec = spec or load_spec(pd)
    tl = json.loads((pd / "timeline.json").read_text())
    out = pd / "out"; out.mkdir(exist_ok=True)
    video = pd / "render" / "video.mp4"
    if not video.exists():
        die("run `studio render` first")
    voice = pd / "audio" / "voice.wav"
    music = pd / "audio" / "music.wav"
    m = spec.get("music", {"mood": "focus"})
    mvol = float(m.get("volume", 0.16)) if isinstance(m, dict) else 0.16
    total = tl["total"]
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", spec.get("title", pd.name)).strip("-")[:60] or "video"
    final = out / f"{slug}.mp4"
    inputs = ["-i", str(video), "-i", str(voice)]
    if music.exists() and m not in (False, None):
        inputs += ["-i", str(music)]
        fc = (f"[1:a]aresample=48000,aformat=channel_layouts=stereo,highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,asplit=2[v][sc];"
              f"[2:a]aresample=48000,volume={mvol}[m];"
              f"[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[md];"
              f"[v][md]amix=inputs=2:duration=first:normalize=0,apad,atrim=0:{total},loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    else:
        fc = f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{total},loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-t", str(total), str(final)])
    # captions file + thumbnail
    srt = []
    for i, c in enumerate(tl["captions"], 1):
        ts = lambda x: f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(round((x % 1) * 1000)):03d}"
        srt.append(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{' '.join(w['w'] for w in c['words'])}\n")
    (out / f"{slug}.srt").write_text("\n".join(srt))
    tt = spec.get("thumbnailAt")
    if tt is None:
        s0 = tl["scenes"][0]; tt = s0["start"] + s0["dur"] * 0.85
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(tt), "-i", str(video), "-frames:v", "1", str(out / f"{slug}-thumbnail.png")])
    log("final:", final)
    return final


# ----------------------------------------------------------------------------- qa
def cmd_qa(pd):
    spec = load_spec(pd)
    tl = json.loads((pd / "timeline.json").read_text())
    outs = sorted((pd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime)
    if not outs:
        die("no final video yet")
    final = outs[-1]
    pr = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(final)]).stdout)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    dur = float(pr["format"]["duration"])
    w, h = FORMATS.get(spec.get("format", "landscape"))
    checks = [
        ("resolution", f"{v['width']}x{v['height']}", (v["width"], v["height"]) == (w, h)),
        ("duration", f"{dur:.1f}s (timeline {tl['total']:.1f}s)", abs(dur - tl["total"]) < 0.5),
        ("audio track", "yes" if a else "missing", bool(a)),
        ("size", f"{final.stat().st_size / 1e6:.1f} MB", True),
    ]
    tgt = spec.get("targetSeconds")
    if tgt:
        checks.append(("target length", f"{dur:.0f}s vs target {tgt}s", abs(dur - tgt) <= max(15, 0.25 * tgt)))
    # loudness
    r = subprocess.run(["ffmpeg", "-i", str(final), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    if m:
        checks.append(("loudness", f"{m[-1]} LUFS (target -14)", abs(float(m[-1]) + 14) < 2.5))
    # frames from the FINAL file at each scene
    qd = pd / "qa"; qd.mkdir(exist_ok=True)
    shots = []
    for i, sc in enumerate(tl["scenes"]):
        t = sc["start"] + sc["dur"] * 0.8
        f = qd / f"final_{i+1:02d}.jpg"
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(final), "-frames:v", "1", "-q:v", "3", str(f)])
        shots.append((f, f"{i+1}. {spec['scenes'][i].get('visual', {}).get('type', '?')} @{t:.1f}s"))
    sheet = contact_sheet(shots, qd / "final_contact_sheet.jpg", w, h)
    issues = (qd / "layout_issues.txt").read_text() if (qd / "layout_issues.txt").exists() else "(preview not run)"
    rep = ["# QA report", f"file: {final}", ""] + [f"- [{'x' if ok else ' '}] {k}: {val}" for k, val, ok in checks] + ["", "## layout check", issues, "", f"contact sheet: {sheet}"]
    (qd / "report.md").write_text("\n".join(rep))
    print("\n".join(rep))
    return all(ok for _, _, ok in checks)


# ----------------------------------------------------------------------------- misc commands
def cmd_new(slug, fmt="landscape", theme="midnight"):
    d = PROJECTS / (time.strftime("%Y-%m-%d-") + re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-"))
    (d / "assets").mkdir(parents=True, exist_ok=True)
    if not (d / "video.json").exists():
        (d / "video.json").write_text(json.dumps({
            "title": slug, "format": fmt, "theme": theme, "fps": 30,
            "voice": {"voice": "am_michael", "speed": 1.0}, "music": {"mood": "focus", "volume": 0.16},
            "scenes": [
                {"say": "Hook sentence goes here.", "visual": {"type": "title", "kicker": "Topic", "title": "Big **promise** title"}},
                {"say": "Three things matter. First one. Second one. Third one.", "visual": {"type": "bullets", "heading": "Three things", "items": ["First", "Second", "Third"]}},
                {"say": "Here is the takeaway.", "visual": {"type": "outro", "title": "The takeaway", "cta": "Follow for more"}}]}, indent=2))
    (d / "brief.md").touch()
    print(d)
    return d


def cmd_transcribe(audio):
    audio = str(Path(audio).expanduser())
    txt = None
    try:
        import mlx_whisper  # Apple Silicon
        txt = mlx_whisper.transcribe(audio, path_or_hf_repo=os.environ.get("STUDIO_WHISPER", "mlx-community/whisper-large-v3-turbo"))["text"]
    except Exception:
        try:
            from faster_whisper import WhisperModel
            m = WhisperModel(os.environ.get("STUDIO_WHISPER_FW", "small.en"), compute_type="int8")
            segs, _ = m.transcribe(audio, vad_filter=True)
            txt = " ".join(s.text.strip() for s in segs)
        except Exception as e:
            if os.environ.get("OPENAI_API_KEY"):
                # key goes to curl on stdin (-H @-), never in argv or error output
                r = run(["curl", "-s", "https://api.openai.com/v1/audio/transcriptions", "-H", "@-",
                         "-F", "model=gpt-4o-mini-transcribe", "-F", f"file=@{audio}"],
                        input="Authorization: Bearer " + os.environ["OPENAI_API_KEY"])
                txt = json.loads(r.stdout).get("text")
            else:
                die(f"no transcription backend (install mlx-whisper or faster-whisper): {e}")
    txt = (txt or "").strip()
    print(txt)
    return txt


def cmd_images(pd, query, n=4):
    import urllib.parse, urllib.request
    ad = pd / "assets"; ad.mkdir(exist_ok=True)
    got, credits = [], []
    ua = {"User-Agent": "VideoStudio/1.0 (personal educational video tool)"}
    try:
        q = urllib.parse.urlencode({"q": query, "page_size": n * 2, "license_type": "commercial,modification", "mature": "false"})
        data = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.openverse.org/v1/images/?{q}", headers=ua), timeout=30).read())
        for r in data.get("results", []):
            if len(got) >= n:
                break
            if (r.get("width") or 0) < 1200:
                continue
            ext = (r.get("filetype") or "jpg").split("/")[-1]
            fn = ad / f"{re.sub(r'[^a-z0-9]+', '-', query.lower())[:30]}-{len(got)+1}.{ext}"
            try:
                fn.write_bytes(urllib.request.urlopen(urllib.request.Request(r["url"], headers=ua), timeout=60).read())
                got.append(fn)
                credits.append({"file": fn.name, "title": r.get("title"), "creator": r.get("creator"), "license": f"{r.get('license')} {r.get('license_version', '')}".strip(), "source": r.get("foreign_landing_url")})
            except Exception:
                continue
    except Exception as e:
        log("openverse unavailable:", e)
    if len(got) < n:
        try:
            q = urllib.parse.urlencode({"action": "query", "generator": "search", "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": 6, "gsrlimit": n * 3,
                                        "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 2400, "format": "json"})
            data = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://commons.wikimedia.org/w/api.php?{q}", headers=ua), timeout=30).read())
            for p in (data.get("query", {}).get("pages", {}) or {}).values():
                if len(got) >= n:
                    break
                ii = (p.get("imageinfo") or [{}])[0]
                if (ii.get("width") or 0) < 1200:
                    continue
                url = ii.get("thumburl") or ii.get("url")
                fn = ad / f"{re.sub(r'[^a-z0-9]+', '-', query.lower())[:30]}-{len(got)+1}.jpg"
                fn.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=ua), timeout=60).read())
                md = ii.get("extmetadata", {})
                strip = lambda s: re.sub("<[^>]+>", "", s or "")
                got.append(fn)
                credits.append({"file": fn.name, "title": p.get("title"), "creator": strip(md.get("Artist", {}).get("value")), "license": strip(md.get("LicenseShortName", {}).get("value")), "source": ii.get("descriptionurl")})
        except Exception as e:
            log("wikimedia unavailable:", e)
    cf = ad / "credits.json"
    old = json.loads(cf.read_text()) if cf.exists() else []
    cf.write_text(json.dumps(old + credits, indent=1))
    for c in credits:
        print(f"assets/{c['file']}  —  {c['title']} · {c['creator']} · {c['license']}")
    if not got:
        log("no images found; use code-drawn visuals instead")
    return got


def cmd_learn(action, note=None, niche=None):
    f = HOME / "learnings.md"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("# Video Studio learnings\n\nRead before planning every video. Newest notes at the bottom of each section.\n\n## Global taste\n\n## Niche: engine\n\n")
    if action == "show":
        print(f.read_text()); return
    sec = f"## Niche: {niche}" if niche else "## Global taste"
    txt = f.read_text()
    line = f"- {time.strftime('%Y-%m-%d')}: {note}\n"
    if sec not in txt:
        txt += f"\n{sec}\n"
    i = txt.index(sec) + len(sec) + 1
    j = txt.find("\n## ", i)
    j = len(txt) if j < 0 else j + 1
    txt = txt[:j].rstrip("\n") + "\n" + line + ("\n" + txt[j:] if j < len(txt) else "")
    f.write_text(txt)
    log("noted in", f)


def cmd_doctor():
    ok = True
    def chk(name, cond, fix=""):
        nonlocal ok
        print(f"  {'✓' if cond else '✗'} {name}" + ("" if cond else f"   → {fix}"))
        ok &= bool(cond)
    print("Video Studio doctor")
    chk("ffmpeg", have("ffmpeg"), "brew install ffmpeg")
    try:
        import playwright  # noqa
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = launch_browser(pw); b.close()
        chk("browser renderer", True)
    except Exception as e:
        chk("browser renderer", False, f"python -m playwright install chromium ({str(e)[:80]})")
    k = (MODELS / "kokoro-v1.0.onnx").exists()
    chk("kokoro voice model", k or os.environ.get("ELEVENLABS_API_KEY") or os.environ.get("OPENAI_API_KEY"), "re-run installer (downloads ~350MB to ~/VideoStudio/models)")
    for mod, fix in (("numpy", "pip install numpy"), ("PIL", "pip install pillow"), ("kokoro_onnx", "pip install kokoro-onnx"), ("latex2mathml", "pip install latex2mathml")):
        try:
            __import__(mod); chk(mod, True)
        except Exception:
            chk(mod, False, fix)
    tx = False
    for mod in ("mlx_whisper", "faster_whisper"):
        try:
            __import__(mod); tx = True
        except Exception:
            pass
    chk("voice-prompt transcription", tx or os.environ.get("OPENAI_API_KEY"), "pip install mlx-whisper (Apple Silicon)")
    print("  · premium voice:", "ElevenLabs" if os.environ.get("ELEVENLABS_API_KEY") else ("OpenAI" if os.environ.get("OPENAI_API_KEY") else "not set (free Kokoro voice in use)"))
    print("  · projects:", PROJECTS)
    return ok


def main():
    ap = argparse.ArgumentParser(prog="studio", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("doctor")
    a = sp.add_parser("new"); a.add_argument("slug"); a.add_argument("--format", default="landscape", choices=list(FORMATS)); a.add_argument("--theme", default="midnight")
    a = sp.add_parser("transcribe"); a.add_argument("audio")
    a = sp.add_parser("images"); a.add_argument("project"); a.add_argument("query"); a.add_argument("-n", type=int, default=4)
    for c in ("tts", "build", "music", "mix", "qa"):
        a = sp.add_parser(c); a.add_argument("project")
    a = sp.add_parser("preview"); a.add_argument("project"); a.add_argument("--scenes")
    a = sp.add_parser("render"); a.add_argument("project"); a.add_argument("--workers", type=int)
    a = sp.add_parser("make"); a.add_argument("project"); a.add_argument("--workers", type=int); a.add_argument("--open", action="store_true")
    a = sp.add_parser("learn"); a.add_argument("action", choices=["show", "add"]); a.add_argument("note", nargs="?"); a.add_argument("--niche")
    x = ap.parse_args()
    if x.cmd == "doctor":
        sys.exit(0 if cmd_doctor() else 1)
    if x.cmd == "new":
        return cmd_new(x.slug, x.format, x.theme)
    if x.cmd == "transcribe":
        return cmd_transcribe(x.audio)
    if x.cmd == "learn":
        return cmd_learn(x.action, x.note, x.niche)
    pd = proj_dir(x.project)
    if x.cmd == "images":
        return cmd_images(pd, x.query, x.n)
    if x.cmd == "tts":
        return cmd_tts(pd)
    if x.cmd == "build":
        return cmd_build(pd)
    if x.cmd == "preview":
        cmd_build(pd); return cmd_preview(pd, x.scenes)
    if x.cmd == "render":
        cmd_build(pd); return cmd_render(pd, x.workers)
    if x.cmd == "music":
        return cmd_music(pd)
    if x.cmd == "mix":
        return cmd_mix(pd)
    if x.cmd == "qa":
        sys.exit(0 if cmd_qa(pd) else 1)
    if x.cmd == "make":
        t0 = time.time()
        spec = load_spec(pd)
        cmd_tts(pd, spec); cmd_build(pd, spec)
        _, issues = cmd_preview(pd)
        cmd_render(pd, x.workers); cmd_music(pd, spec); final = cmd_mix(pd, spec)
        ok = cmd_qa(pd)
        log(f"done in {time.time() - t0:.0f}s -> {final}")
        if issues:
            log(f"{len(issues)} layout warnings — see qa/layout_issues.txt and qa/contact_sheet.jpg")
        if x.open and have("open"):
            subprocess.run(["open", str(final)])
        sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()

"""Optional AI-look render stage ("maxim-ai"): our clean 3D render, restyled one keyframe per shot by a small local image
model, carried through each shot by the render's own optical flow, with our audio, visemes and captions. OFF by default.

Why and how well it works: docs/research/ai-look.md. In short, per short (crypto demo, 22 s, 4 shots, about 4-6 min):
  1. clean render     the same project with "captions": false (studio make on a sub-project; the tts cache is reused)
  2. plan             stage.py plan (OpenCV): shots from cuts, one mouth-closed keyframe per shot, who is in it
  3. restyle          FLUX.2 [klein] 4B edit through mflux (MLX, 8-bit, --low-ram; Apache-2.0), one image per shot: the
                      identity shot first, then every other shot with that repaint as the identity reference; cached by hash
  4. finish           stage.py finish: propagate.py carries each key through its shot; the captions come back from the
                      captioned render (the difference to the clean one); the original audio is muxed; gates
Every model-loading step runs through ~/VideoStudio/bin/memguard; any refusal, kill or missing piece prints ONE line and the
normal render stays the result.

Spec:  "neural": {"on": true, "seed": 7, "steps": 4}   (or "neural": true). Shots should be "lock": true (enable() does it).
CLI:   studio auto "crypto" --mode short --style maxim --look maxim-ai
Install: engine/neural/install.sh (prints the sizes first).
"""
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio"))
MODELS = HOME / "models" / "ai-look"
KLEIN = MODELS / "flux2-klein-4b"
YUNET = MODELS / "yunet" / "face_detection_yunet_2023mar.onnx"
SFACE = MODELS / "sface" / "face_recognition_sface_2021dec.onnx"
VENV = HOME / "tools" / "mflux" / ".venv" / "bin"
MFLUX = VENV / "mflux-generate-flux2-edit"
PY = VENV / "python"
MEMGUARD = HOME / "bin" / "memguard"
STUDIO = HOME / "bin" / "studio"
HERE = Path(__file__).resolve().parent
DEFAULT = {"on": False, "seed": 7, "steps": 4, "width": 1024, "height": 768, "quant": 8}

# gates (measured on the crypto / marathon demos, docs/research/ai-look.md): the neural clip's temporal jerk may be this many
# times the render's; the hero's SFace cosine to the identity repaint, mid-shot, at least this
FLICKER_MAX = 2.5
IDENTITY_MIN = 0.30
MIN_SHOT_FRAMES = 24      # shorter shots (the end tail, a flash) stay as rendered

# what the cast looks like, for the restyle prompt (an image model keeps a face only when it is told who it is). Checked by eye
# for the avatars the demos use; any other avatar falls back to its manifest note.
APPEARANCE = {
    "ma04": "a young man with medium-brown skin, short curly black afro hair and light stubble, in a black leather jacket over a "
            "grey hoodie and a cyan t-shirt",
    "ma05": "a man in his fifties with fair skin, short grey-brown hair and a grey stubble beard, in a cream quilted vest over a "
            "green sweater",
}
SET_WORDS = {
    "car": ("daylight from the car windows", "cream quilted leather seats with stitching, a dark navy starlit headliner, "
            "polished wood and chrome trim"),
}
SET_DEFAULT = ("soft daylight from the windows", "rich wood, fabric and leather textures")

LEAD = ("Re-render image 1 as a high-end PlayStation 2 era pre-rendered cinematic cutscene, 2000s CGI. Keep image 1's "
        "composition exactly: same people and nobody else, same poses, same head directions and gaze, same mouth shape, same "
        "framing, camera and clothes.")


class Skip(Exception):
    """the stage cannot run or was refused / killed: the normal render stays (one printed line)"""


def config(spec):
    """the spec's neural block merged over the defaults, or None when the stage is off (the default)"""
    n = (spec or {}).get("neural")
    if n is True:
        n = {"on": True}
    if not isinstance(n, dict) or not n.get("on", False):
        return None
    return {**DEFAULT, **{k: v for k, v in n.items() if k in DEFAULT}}


def enable(spec, seed=7):
    """turn the stage on in a scene3d short spec (in place): the neural block and a locked-off lens on every shot (optical flow
    carries a keyframe through a steady shot far better than through a creeping one) -> spec"""
    spec["neural"] = {"on": True, "seed": int(seed)}
    for sc in spec.get("scenes", []):
        for sh in (sc.get("visual") or {}).get("shots") or []:
            sh["lock"] = True
    return spec


def status():
    """'' when everything the stage needs is installed, else the reason (one line)"""
    need = [(MEMGUARD, "memguard"), (MFLUX, "mflux"), (PY, "the mflux venv"), (KLEIN / "transformer", "FLUX.2 klein 4B"),
            (YUNET, "YuNet"), (STUDIO, "the studio CLI")]
    miss = [n for p, n in need if not Path(p).exists()]
    return ("missing " + ", ".join(miss) + " (run engine/neural/install.sh)") if miss else ""


def cast_of(spec):
    """[(name, avatar id, sex)] of the first scene that has a cast, narrator first"""
    for sc in spec.get("scenes", []):
        cast = (sc.get("visual") or {}).get("cast")
        if cast:
            nar = spec.get("narrator") or (sc.get("visual") or {}).get("narrator")
            cs = sorted(cast, key=lambda c: c.get("name") != nar)
            return [(c.get("name"), c.get("model"), c.get("sex", "m")) for c in cs]
    return []


def describe(model, sex="m", notes=None):
    if model in APPEARANCE:
        return APPEARANCE[model]
    who = "a woman" if str(sex).lower().startswith("f") else "a man"
    note = (notes or {}).get(model)
    return f"{who} ({note})" if note else who


def _avatar_notes():
    try:
        m = json.loads((HERE.parent / "runtime" / "ps2_assets.json").read_text())
        return {k[7:]: a.get("note") for k, a in m["assets"].items() if a.get("kind") == "avatar"}
    except Exception:
        return {}


def set_kind(spec):
    for sc in spec.get("scenes", []):
        st = (sc.get("visual") or {}).get("set")
        if isinstance(st, dict) and st.get("kind"):
            return st["kind"]
    return None


def prompt_for(shot, spec, identity=False, notes=None):
    """the restyle prompt of one shot: who is in it (only the people the keyframe shows), the set's materials and light"""
    cast = cast_of(spec)
    k = str(set_kind(spec) or "")
    light, mats = next((v for n, v in SET_WORDS.items() if n in k.split("_") or k == n), SET_DEFAULT)
    tail = (f"Soft global illumination, {light}, baked ambient occlusion and soft contact shadows, {mats}, detailed faces with "
            "soft painted skin shading and subtle specular, soft depth of field. No text, no captions, no logos.")
    people = shot.get("people") or []
    if not people or not cast:
        return f"{LEAD} {tail}"
    hero = describe(cast[0][1], cast[0][2], notes)
    others = [describe(m, s, notes) for _, m, s in cast[1:]]
    if identity or len(people) == 1:
        if people[0].get("hero", True) or not others:
            who = f"The only person is {hero}." + ("" if identity else " The same person as in image 2 (same face, same hair, same skin tone).")
        else:
            who = f"The only person is {others[0]}."
        return f"{LEAD} {who} {tail}"
    parts, oi = [], 0
    for p in people:
        if p.get("hero"):
            parts.append(f"The person {p['pos']} is {hero}, the same person as in image 2 (same face, same hair, same skin tone).")
        elif oi < len(others):
            parts.append(f"The person {p['pos']} is {others[oi]}.")
            oi += 1
    return f"{LEAD} {' '.join(parts)} {tail}"


def cache_key(*parts):
    h = hashlib.sha256()
    for p in parts:
        h.update(p if isinstance(p, bytes) else str(p).encode())
        h.update(b"\0")
    return h.hexdigest()[:20]


def _free_pct():
    try:
        out = subprocess.run(["memory_pressure"], capture_output=True, text=True, timeout=20).stdout.strip().splitlines()[-1]
        return int(out.rsplit(" ", 1)[-1].rstrip("%"))
    except Exception:
        return None


def _unload_ollama(log):
    """the memory rules: no local LLM stays loaded while an image model runs"""
    if not shutil.which("ollama"):
        return
    try:
        ps = subprocess.run(["ollama", "ps"], capture_output=True, text=True, timeout=20).stdout.splitlines()[1:]
        for ln in ps:
            name = ln.split()[0] if ln.split() else ""
            if name:
                subprocess.run(["ollama", "stop", name], capture_output=True, timeout=60)
                log(f"[neural] stopped the loaded Ollama model {name} (memory)")
    except Exception:
        pass


def _guarded(cmd, log_file, what):
    """one heavy step through memguard -> stdout tail; Skip when memguard refuses or kills it, or it fails"""
    with open(log_file, "a") as lf:
        lf.write(f"\n$ {' '.join(map(str, cmd))}\n")
        lf.flush()
        p = subprocess.run([str(MEMGUARD), "--", *map(str, cmd)], stdout=lf, stderr=subprocess.STDOUT)
    if p.returncode != 0:
        tail = Path(log_file).read_text().strip().splitlines()[-3:]
        g = next((t for t in reversed(tail) if "memguard" in t), None)
        raise Skip(f"{what} {'stopped by memguard: ' + g.split(':', 1)[-1].strip() if g else f'failed (exit {p.returncode})'}")


def clean_render(pd, log):
    """the project rendered again with "captions": false (a sub-project; the voice cache is copied, so no new tts) -> mp4"""
    cd = pd / "neural" / "clean"
    cd.mkdir(parents=True, exist_ok=True)
    spec = json.loads((pd / "video.json").read_text())
    spec["captions"] = False
    (cd / "video.json").write_text(json.dumps(spec, indent=2))
    for sub in ("audio", "assets"):
        if (pd / sub).is_dir():
            shutil.copytree(pd / sub, cd / sub, dirs_exist_ok=True)
    # through memguard too: make may load the caption aligner (Whisper) when a phrase's word timing is not cached
    env = dict(os.environ, STUDIO_AGENT="1")
    lf = pd / "neural" / "neural.log"
    with open(lf, "a") as f:
        p = subprocess.run([str(MEMGUARD), "--", str(STUDIO), "make", str(cd)], stdout=f, stderr=subprocess.STDOUT, env=env)
    outs = sorted((cd / "out").glob("*.mp4"), key=lambda f: f.stat().st_mtime)
    if p.returncode not in (0, 2) or not outs:
        tail = lf.read_text().strip().splitlines()[-3:]
        g = next((t for t in reversed(tail) if "memguard" in t), None)
        raise Skip("the clean render " + ("was stopped by memguard: " + g.split(":", 1)[-1].strip() if g else f"failed (exit {p.returncode})"))
    return outs[-1]


def gate_lines(gates):
    """the failed neural gates as QA lines"""
    bad = []
    for g in gates.get("shots", []):
        if g["flicker_ratio"] > FLICKER_MAX:
            bad.append(f"neural flicker: shot {g['i'] + 1} jerk x{g['flicker_ratio']:.2f} of the render's (max {FLICKER_MAX})")
        if g.get("identity_cos") is not None and g["identity_cos"] < IDENTITY_MIN:
            bad.append(f"neural identity drift: shot {g['i'] + 1} hero cosine {g['identity_cos']:.2f} to the identity repaint (min {IDENTITY_MIN})")
    return bad


def run(pd, video, log=print, spec=None):
    """the AI-look pass over a made project -> {"video": new mp4, "failed": [gate lines], "stats": {...}}, or None (one printed
    line) when it is off, not installed, refused by memguard or fails: the normal render then stays the result"""
    pd = Path(pd)
    spec = spec or json.loads((pd / "video.json").read_text())
    cfg = config(spec)
    if cfg is None:
        return None
    try:
        return _run(pd, Path(video), spec, cfg, log)
    except Skip as e:
        log(f"[neural] {e}: keeping the normal render")
    except Exception as e:   # the stage must never take the short down
        log(f"[neural] failed ({e.__class__.__name__}: {str(e)[:160]}): keeping the normal render")
    return None


def _run(pd, video, spec, cfg, log):
    why = status()
    if why:
        raise Skip(why)
    t0 = time.time()
    work = pd / "neural"
    work.mkdir(parents=True, exist_ok=True)
    lf = work / "neural.log"
    stats = {"free_start": _free_pct(), "restyle_s": [], "free_min": None}
    clean = clean_render(pd, log)
    stats["clean_render_s"] = round(time.time() - t0, 1)
    job = {"clean": str(clean), "captioned": str(video), "work": str(work), "yunet": str(YUNET),
           "sface": str(SFACE) if SFACE.exists() else None, "out": str(video.with_name(video.stem + "-ai.mp4"))}
    (work / "job.json").write_text(json.dumps(job, indent=1))
    _unload_ollama(log)
    _guarded([PY, HERE / "stage.py", "plan", work / "job.json"], lf, "plan")
    plan = json.loads((work / "plan.json").read_text())
    notes = _avatar_notes()
    cache = work / "cache"
    cache.mkdir(exist_ok=True)
    order = sorted(plan["shots"], key=lambda s: s["i"] != plan.get("identity_shot"))
    restyled, ident_png = {}, None

    def restyle(refs, pr, label):
        key = cache_key(*[Path(r).read_bytes() for r in refs], pr, cfg["seed"], cfg["steps"], cfg["width"], cfg["height"], cfg["quant"], "klein4b")
        out = cache / f"{key}.png"
        if out.exists():
            log(f"[neural] {label}: restyle cached")
            return str(out)
        _unload_ollama(log)
        t1 = time.time()
        _guarded([MFLUX, "--model", KLEIN, "--base-model", "flux2-klein-4b", "--image-paths", *refs, "--prompt", pr,
                  "--width", cfg["width"], "--height", cfg["height"], "--steps", cfg["steps"], "--seed", cfg["seed"],
                  "--low-ram", "-q", cfg["quant"], "--output", out], lf, f"restyle of {label}")
        stats["restyle_s"].append(round(time.time() - t1, 1))
        fp = _free_pct()
        if fp is not None:
            stats["free_min"] = fp if stats["free_min"] is None else min(stats["free_min"], fp)
        log(f"[neural] {label}: restyled in {time.time() - t1:.0f}s" + (f" (free memory {fp}%)" if fp is not None else ""))
        return str(out)

    for sh in order:
        if sh["e"] - sh["s"] < MIN_SHOT_FRAMES:
            log(f"[neural] shot {sh['i'] + 1}: {sh['e'] - sh['s']} frames, kept as rendered (a tail / flash, not worth a restyle)")
            continue
        is_id = sh["i"] == plan.get("identity_shot")
        prim = sh.get("primary", 0)
        pr = prompt_for(sh, spec, identity=is_id or not ident_png, notes=notes)
        refs = [sh["key"]] + ([ident_png] if ident_png and sh["people"] and not is_id else [])
        main = restyle(refs, pr, f"shot {sh['i'] + 1}")
        restyled[f"{sh['i']}_{prim}"] = main
        if is_id:
            ident_png = main
        # a long shot's other keys: the same prompt and identity reference, but NOT this shot's first repaint as a
        # reference (tried: Klein then copies that repaint's poses, and the gesture / head turn of the second key is lost)
        for j, kf in enumerate(sh.get("key_files") or []):
            if j == prim:
                continue
            r2 = [kf] + ([ident_png] if ident_png and sh["people"] else [])
            p2 = prompt_for(sh, spec, identity=not (ident_png and sh["people"]), notes=notes)
            restyled[f"{sh['i']}_{j}"] = restyle(r2, p2, f"shot {sh['i'] + 1} key {j + 1}")
    job["restyled"] = restyled
    (work / "job.json").write_text(json.dumps(job, indent=1))
    t2 = time.time()
    _guarded([PY, HERE / "stage.py", "finish", work / "job.json"], lf, "propagation")
    stats["finish_s"] = round(time.time() - t2, 1)
    gates = json.loads((work / "gates.json").read_text())
    stats["total_s"] = round(time.time() - t0, 1)
    stats["free_end"] = _free_pct()
    gates["stats"] = stats
    failed = gate_lines(gates)
    gates["failed"] = failed
    (pd / "qa").mkdir(exist_ok=True)
    (pd / "qa" / "neural.json").write_text(json.dumps(gates, indent=1))
    log(f"[neural] AI look done in {stats['total_s']:.0f}s -> {job['out']}" + (f" ({len(failed)} gate(s) failed)" if failed else ""))
    return {"video": job["out"], "failed": failed, "stats": stats}

"""ps2real assets for scene3d (46j-ps2-models.js, 46k-ps2-look.js, 46l-ps2-sets.js): prebuild side.

A video uses the ps2real pipeline when a scene3d visual (or the video) says "look": "ps2real", "castStyle": "ps2real", a cast
member "style": "ps2real" / "model": "<avatar id>", or a set kind starting with "ps2". Then every asset in
engine/runtime/ps2_assets.json that exists under ~/VideoStudio/assets/ps2 is copied into render/assets/ps2/<sha16>.glb.js —
a script that registers the GLB as base64 (file:// pages cannot fetch()) — and spec["ps2assets"] tells the runtime which file is which
(name -> path, plus the avatar/clip metadata). The runtime only ever loads paths of exactly that form. Missing packs are listed
in spec["ps2assets"]["missing"]; the runtime turns that into a clear error on the page (and the render's error list).
"""
import base64
import hashlib
import json
import os
import re
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
MANIFEST = ENGINE / "runtime" / "ps2_assets.json"
SRC_RE = re.compile(r"^assets/ps2/[0-9a-f]{16}\.glb\.js$")


def home():
    return Path(os.environ.get("STUDIO_HOME") or Path.home() / "VideoStudio").expanduser() / "assets" / "ps2"


def _n(x):
    return re.sub(r"[^a-z0-9]+", "", str(x or "").lower())


def wants(spec, visuals):
    """True when any scene3d visual (or the video) asks for the ps2real look, cast or sets."""
    def is_ps2(x):
        return _n(x) in ("ps2real", "ps2realistic", "realps2", "ps2models", "ps2hd", "ps2out", "maxim", "ps2maxim", "ps2capture", "ps2cutscene2", "ps2tv")
    if is_ps2(spec.get("look")) or is_ps2(spec.get("castStyle")):
        return True
    for v in visuals:
        if is_ps2(v.get("look") if not isinstance(v.get("look"), dict) else v["look"].get("base")) or is_ps2(v.get("castStyle")):
            return True
        st = v.get("set")
        if isinstance(st, dict) and _n(st.get("kind")).startswith("ps2"):
            return True
        for c in v.get("cast") or []:
            if isinstance(c, dict) and (is_ps2(c.get("style")) or str(c.get("model") or "").startswith("rb:")):
                return True
    return False


def manifest():
    return json.loads(MANIFEST.read_text())


def prepare(spec, visuals, rd, log=print):
    """Copy the asset GLBs into the render folder and point spec["_ps2"] at them. Returns the number of files."""
    spec.pop("ps2assets", None); spec.pop("_ps2", None)
    for v in visuals:
        v.pop("ps2assets", None)
    if not wants(spec, visuals):
        return 0
    man = manifest()
    base = home()
    out = rd / "assets" / "ps2"
    out.mkdir(parents=True, exist_ok=True)
    assets, meta, missing, keep = {}, {}, set(), set()
    for name, a in man["assets"].items():
        p = base / a["file"]
        if not p.exists():
            missing.add(a["pack"])
            continue
        data = p.read_bytes()
        key = hashlib.sha256(data).hexdigest()[:16]
        dst = out / f"{key}.glb.js"
        keep.add(dst.name)
        if not dst.exists():
            dst.write_text(f'(window.__PS2GLB=window.__PS2GLB||{{}})["{key}"]="' + base64.b64encode(data).decode() + '";\n')
        assets[name] = f"assets/ps2/{key}.glb.js"
        meta[name] = {k: a[k] for k in ("kind", "sex", "tags", "loco", "names", "note") if k in a}
    for f in out.glob("*.glb.js"):
        if f.name not in keep:
            f.unlink()
    attribution = " ".join(p["attribution"] for p in man["packs"].values())
    spec["ps2assets"] = {"assets": assets, "meta": meta, "missing": sorted(missing), "attribution": attribution}
    if missing:
        log(f"  ps2real: asset pack(s) missing under ~/VideoStudio/assets/ps2: {', '.join(sorted(missing))} — run engine/ps2assets/build.py (see docs/research/ps2-graphics.md)")
    log(f"  ps2real: {len(assets)} asset(s) staged ({sum((out / Path(s).name).stat().st_size for s in assets.values()) / 1e6:.1f} MB)")
    return len(assets)


def attribution_line():
    """The line to put in a video description when ps2real assets were used."""
    man = manifest()
    return " ".join(p["attribution"] for p in man["packs"].values())

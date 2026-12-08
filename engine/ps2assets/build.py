#!/usr/bin/env python3
"""Build the ps2real asset packs (run once, by hand; the video pipeline never runs this).

Input: the raw downloads under ~/VideoStudio/assets/ps2/<pack>/src/ (see docs/research/ps2-graphics.md, "assets used"):
  rocketbox/src/avatars/<Name>/{Export/<Name>_facial.fbx, Textures/*_color.tga}   Microsoft Rocketbox (MIT)
  rocketbox/src/animations/<clip>.fbx                                               Microsoft Rocketbox (MIT)
  polyhaven/src/models/<id>/<id>_1k.gltf (+ .bin, textures/*_diff_1k.jpg)            Poly Haven (CC0)
  polyhaven/src/textures/<id>_diff_1k.jpg, polyhaven/src/hdri/<id>_tonemapped.jpg    Poly Haven (CC0)
Output: ~/VideoStudio/assets/ps2/<pack>/glb/*.glb (self-contained GLBs, textures embedded and shrunk to PS2-era sizes),
        <pack>/LICENSE.txt + SOURCE.txt, and engine/runtime/ps2_assets.json (the manifest prebuild and the runtime read).
Tools: Blender (FBX -> GLB, background mode, our own script blender_rocketbox.py) and Pillow; nothing is downloaded here.

Usage: python3 engine/ps2assets/build.py [--only avatars|anims|props|surfaces] [--force]
"""
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
MANIFEST = ENGINE / "runtime" / "ps2_assets.json"
HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser() / "assets" / "ps2"
BLENDER = shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"

PACKS = {
    "rocketbox": {
        "title": "Microsoft Rocketbox Avatar Library (avatars + animations)",
        "url": "https://github.com/microsoft/Microsoft-Rocketbox",
        "author": "Microsoft Corporation (originally Rocketbox Studios GmbH)",
        "license": "MIT",
        "license_url": "https://github.com/microsoft/Microsoft-Rocketbox/blob/master/LICENSE.md",
        "attribution": "3D characters and animations: Microsoft Rocketbox Avatar Library (MIT License).",
        "required_for": "ps2real characters",
    },
    "polyhaven": {
        "title": "Poly Haven models, textures and HDRIs",
        "url": "https://polyhaven.com",
        "author": "Poly Haven contributors (see per-asset pages)",
        "license": "CC0-1.0",
        "license_url": "https://polyhaven.com/license",
        "attribution": "Props, textures and skies: Poly Haven (CC0).",
        "required_for": "ps2real sets (props, surfaces, skies)",
    },
}

# avatar id -> (source folder, sex, outfit tags, notes). Ids are short and stable; spec "model" names these.
AVATARS = {
    "bm02": ("Professions/Business_Male_02", "m", ["suit", "business", "blazer", "navy"], "navy suit, tie"),
    "bm01": ("Professions/Business_Male_01", "m", ["suit", "business", "black"], "black suit, red tie"),
    "bm04": ("Professions/Business_Male_04", "m", ["vest", "business", "bald"], "bald, grey vest over shirt"),
    "ma03": ("Adults/Male_Adult_03", "m", ["blazer", "jacket", "older", "grey"], "older man, grey tweed jacket"),
    "ma05": ("Adults/Male_Adult_05", "m", ["jacket", "vest", "casual", "outdoor"], "field vest over green jacket"),
    "ma08": ("Adults/Male_Adult_08", "m", ["shirt", "oxford", "casual"], "blue shirt, jeans"),
    "ma02": ("Adults/Male_Adult_02", "m", ["sweater", "casual"], "beige sweater"),
    "ma04": ("Adults/Male_Adult_04", "m", ["hoodie", "casual", "young"], "dark hoodie"),
    "bf01": ("Professions/Business_Female_01", "f", ["suit", "business", "blazer"], "dark trouser suit"),
    "bf02": ("Professions/Business_Female_02", "f", ["blazer", "business", "older"], "burgundy blazer"),
    "fa01": ("Adults/Female_Adult_01", "f", ["casual"], "casual"),
    "fa04": ("Adults/Female_Adult_04", "f", ["casual"], "casual"),
}
# clip key -> source clip; loco = root motion along the ground (removed at runtime, used for the stride length)
ANIMS = ["m_idle_neutral_01", "m_idle_neutral_02", "m_idle_breathe_01", "m_gestic_talk_neutral_01", "m_gestic_talk_neutral_02",
         "m_gestic_talk_neutral_03", "m_gestic_talk_relaxed_01", "m_gestic_talk_relaxed_02",
         "m_gestic_presentation_left_01", "m_gestic_presentation_right_01", "m_gestic_shrug_01", "m_gestic_laugh_low",
         "m_gestic_listen_neutral_01", "m_gestic_listen_accept_01", "m_sit_chair_idle_neutral_01", "m_sit_table_idle_neutral_01",
         "m_work_table", "m_sit_table_idle_look_around", "m_cell_phone_talk_01", "m_drink_drinking", "m_wave_01", "m_claphands_01",
         "m_cheer_01", "m_idle_look_around_01", "m_idle_waiting_01", "m_walk_neutral_01", "m_gestic_thoughtful_01",
         "f_idle_neutral_01", "f_gestic_talk_neutral_01", "f_gestic_talk_relaxed_01", "f_sit_chair_idle_neutral_01",
         "f_sit_table_idle_neutral_01", "f_work_table", "f_walk_neutral_01", "f_gestic_listen_neutral_01", "f_wave_01",
         "f_gestic_shrug_01", "f_gestic_laugh_low", "f_cell_phone_textmessage"]
LOCO = {"m_walk_neutral_01", "f_walk_neutral_01"}
PROPS = ["metal_office_desk", "wooden_table_02", "WoodenTable_01", "modern_arm_chair_01", "Sofa_01", "ArmChair_01", "wooden_bookshelf_worn",
         "potted_plant_01", "potted_plant_02", "lantern_chandelier_01", "classic_laptop",
         "boulder_01", "rock_moss_set_01", "coffee_table_round_01", "fancy_picture_frame_01", "side_table_01", "cardboard_box_01",
         "vintage_suitcase", "scandinavian_masonry_heater", "shrub_01", "modern_ceiling_lamp_01", "dining_chair_02", "Rockingchair_01"]
PROP_TEX = 512      # longest side of a prop's base-colour texture
SURF_TEX = 512      # tiling surfaces
SKY = ("alps_field", 3072)


def log(*a):
    print(*a, flush=True)


def pil():
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 400_000_000   # the tonemapped skies are large
    return Image


def jpg_bytes(path, size, q=86):
    Image = pil()
    im = Image.open(path).convert("RGB")
    if max(im.size) > size:
        k = size / max(im.size)
        im = im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=q, optimize=True); return b.getvalue(), im.size


def blender(*args):
    cmd = [BLENDER, "-b", "--factory-startup", "--python", str(HERE / "blender_rocketbox.py"), "--", *map(str, args)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    if r.returncode != 0 or "Traceback" in r.stdout + r.stderr:
        raise RuntimeError("blender failed:\n" + (r.stdout + r.stderr)[-3000:])


# ------------------------------------------------------------------------------------------------ GLB writer
def glb_write(path, js, bin_):
    while len(bin_) % 4:
        bin_ += b"\0"
    jb = json.dumps(js, separators=(",", ":")).encode()
    while len(jb) % 4:
        jb += b" "
    total = 12 + 8 + len(jb) + 8 + len(bin_)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(jb), 0x4E4F534A)); f.write(jb)
        f.write(struct.pack("<II", len(bin_), 0x004E4942)); f.write(bin_)


def gltf_to_glb(src_gltf, out, tex_size):
    """Poly Haven glTF (+ .bin + textures) -> one GLB: base colour only (shrunk), no normal/ARM maps, everything embedded."""
    src = Path(src_gltf); g = json.loads(src.read_text())
    blob = bytearray()
    for b in g["buffers"]:
        data = (src.parent / b["uri"]).read_bytes()
        assert len(data) >= b["byteLength"]
        b["_off"] = len(blob); blob += data[:b["byteLength"]]
        while len(blob) % 4:
            blob += b"\0"
    for bv in g["bufferViews"]:
        bv["byteOffset"] = bv.get("byteOffset", 0) + g["buffers"][bv["buffer"]]["_off"]; bv["buffer"] = 0
    keep_tex = []
    for m in g.get("materials", []):
        for k in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            m.pop(k, None)
        pb = m.setdefault("pbrMetallicRoughness", {})
        pb.pop("metallicRoughnessTexture", None); pb["metallicFactor"] = 0; pb["roughnessFactor"] = .85
        if "baseColorTexture" in pb:
            keep_tex.append(pb["baseColorTexture"]["index"])
        m.pop("extensions", None)
    tex_map, images, textures = {}, [], []
    for ti in sorted(set(keep_tex)):
        t = g["textures"][ti]; im = g["images"][t["source"]]
        p = src.parent / im["uri"]
        if not p.exists():
            log(f"    (missing texture {im['uri']}; material keeps its colour)"); continue
        data, _ = jpg_bytes(p, tex_size)
        off = len(blob); blob += data
        while len(blob) % 4:
            blob += b"\0"
        g["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(data)})
        images.append({"mimeType": "image/jpeg", "bufferView": len(g["bufferViews"]) - 1, "name": im.get("name", "")})
        textures.append({"sampler": 0, "source": len(images) - 1}); tex_map[ti] = len(textures) - 1
    for m in g.get("materials", []):
        pb = m["pbrMetallicRoughness"]
        if "baseColorTexture" in pb:
            if pb["baseColorTexture"]["index"] in tex_map:
                pb["baseColorTexture"] = {"index": tex_map[pb["baseColorTexture"]["index"]]}
            else:
                pb.pop("baseColorTexture")
    g["images"], g["textures"] = images, textures
    g["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
    g["buffers"] = [{"byteLength": len(blob)}]
    for k in ("extensionsUsed", "extensionsRequired"):
        g.pop(k, None)
    glb_write(out, g, bytes(blob))


def surfaces_glb(entries, out):
    """A material library: no meshes, one material per tiling texture / sky (the runtime reads them by name)."""
    blob = bytearray(); js = {"asset": {"version": "2.0", "generator": "vidvoice ps2assets"}, "scenes": [{"nodes": []}], "scene": 0,
                              "images": [], "textures": [], "materials": [], "bufferViews": [],
                              "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]}
    for name, path, size in entries:
        data, wh = jpg_bytes(path, size, 84 if size > 1024 else 88)
        off = len(blob); blob += data
        while len(blob) % 4:
            blob += b"\0"
        js["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(data)})
        js["images"].append({"mimeType": "image/jpeg", "bufferView": len(js["bufferViews"]) - 1, "name": name})
        js["textures"].append({"sampler": 0, "source": len(js["images"]) - 1})
        js["materials"].append({"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": len(js["textures"]) - 1}, "metallicFactor": 0, "roughnessFactor": .9},
                                "extras": {"w": wh[0], "h": wh[1]}})
    js["buffers"] = [{"byteLength": len(blob)}]
    glb_write(out, js, bytes(blob))


# ------------------------------------------------------------------------------------------------ packs
def build_avatars(force):
    out = {}
    src = HOME / "rocketbox" / "src" / "avatars"; dst = HOME / "rocketbox" / "glb"; dst.mkdir(parents=True, exist_ok=True)
    tmp = HOME / "rocketbox" / "tmp"; tmp.mkdir(exist_ok=True)
    Image = pil()
    for aid, (folder, sex, tags, note) in AVATARS.items():
        name = folder.split("/")[-1]; d = src / name
        fbx = d / "Export" / f"{name}_facial.fbx"
        glb = dst / f"avatar_{aid}.glb"
        if not fbx.exists():
            log(f"  avatar {aid}: source missing ({fbx}) — skipped"); continue
        if force or not glb.exists():
            td = tmp / aid; td.mkdir(exist_ok=True)
            texs = {p.name.split("_")[1]: p for p in (d / "Textures").glob("*_color.tga")}   # body | head | opacity
            Image.open(texs["body"]).convert("RGB").resize((1024, 1024), Image.LANCZOS).save(td / "body.jpg", quality=88)
            Image.open(texs["head"]).convert("RGB").resize((512, 512), Image.LANCZOS).save(td / "head.jpg", quality=90)
            for part in ("opacity", "glasses"):   # alpha-cut parts (hair / lashes; glasses on some avatars)
                if part in texs:
                    Image.open(texs[part]).convert("RGBA").resize((512, 512), Image.LANCZOS).save(td / f"{part}.png", optimize=True)
            blender("avatar", fbx, td, glb)
            log(f"  avatar {aid} ({name}): {glb.stat().st_size // 1024} KB")
        out[f"avatar:{aid}"] = {"pack": "rocketbox", "file": f"rocketbox/glb/{glb.name}", "kind": "avatar", "sex": sex, "tags": tags, "note": note,
                                "source": f"Assets/Avatars/{folder}"}
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def build_anims(force):
    out = {}
    src = HOME / "rocketbox" / "src" / "animations"; dst = HOME / "rocketbox" / "glb"; dst.mkdir(parents=True, exist_ok=True)
    for a in ANIMS:
        fbx = src / f"{a}.fbx"; glb = dst / f"anim_{a}.glb"
        if not fbx.exists():
            log(f"  clip {a}: source missing — skipped"); continue
        if force or not glb.exists():
            blender("anims", glb, f"{a}={fbx}", *(["--loco"] if a in LOCO else []))
            log(f"  clip {a}: {glb.stat().st_size // 1024} KB")
        out[f"anim:{a}"] = {"pack": "rocketbox", "file": f"rocketbox/glb/{glb.name}", "kind": "anim", "loco": a in LOCO, "sex": a[0]}
    return out


def build_props(force):
    out = {}
    src = HOME / "polyhaven" / "src" / "models"; dst = HOME / "polyhaven" / "glb"; dst.mkdir(parents=True, exist_ok=True)
    for p in PROPS:
        gl = src / p / f"{p}_1k.gltf"; glb = dst / f"prop_{p.lower()}.glb"
        if not gl.exists():
            log(f"  prop {p}: source missing — skipped"); continue
        if force or not glb.exists():
            gltf_to_glb(gl, glb, PROP_TEX)
            log(f"  prop {p}: {glb.stat().st_size // 1024} KB")
        out[f"prop:{p.lower()}"] = {"pack": "polyhaven", "file": f"polyhaven/glb/{glb.name}", "kind": "prop", "source": f"https://polyhaven.com/a/{p}"}
    return out


def build_surfaces(force):
    src = HOME / "polyhaven" / "src"; dst = HOME / "polyhaven" / "glb"; dst.mkdir(parents=True, exist_ok=True)
    ents = [(p.name.replace("_diff_1k.jpg", ""), p, SURF_TEX) for p in sorted((src / "textures").glob("*_diff_1k.jpg"))]
    sky = src / "hdri" / f"{SKY[0]}_tonemapped.jpg"
    extra = sorted((src / "hdri").glob("*_tonemapped.jpg"))
    for p in extra:
        ents.append(("sky_" + p.name.replace("_tonemapped.jpg", ""), p, SKY[1] if p == sky else 2048))
    glb = dst / "surfaces.glb"
    if force or not glb.exists():
        surfaces_glb(ents, glb)
        log(f"  surfaces: {len(ents)} materials, {glb.stat().st_size // 1024} KB")
    return {"surfaces": {"pack": "polyhaven", "file": "polyhaven/glb/surfaces.glb", "kind": "surfaces", "names": [e[0] for e in ents],
                         "source": "https://polyhaven.com/textures + https://polyhaven.com/hdris"}}


def write_pack_files():
    for k, p in PACKS.items():
        d = HOME / k; d.mkdir(parents=True, exist_ok=True)
        (d / "SOURCE.txt").write_text(f"{p['title']}\nSource: {p['url']}\nAuthor: {p['author']}\nLicense: {p['license']} ({p['license_url']})\n"
                                      f"Downloaded: {date.today().isoformat()} (official source only: GitHub raw files / dl.polyhaven.org API URLs)\n"
                                      f"Converted by engine/ps2assets/build.py (FBX/glTF -> GLB, textures shrunk).\nAttribution line: {p['attribution']}\n")
    (HOME / "rocketbox" / "LICENSE.txt").write_text(
        "MIT License\n\nCopyright (c) Microsoft Corporation.\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n"
        "of this software and associated documentation files (the \"Software\"), to deal\nin the Software without restriction, including without limitation the rights\n"
        "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell\ncopies of the Software, and to permit persons to whom the Software is\n"
        "furnished to do so, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be included in all\n"
        "copies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\n"
        "IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\nFITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\n"
        "AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\nLIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\n"
        "OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE\nSOFTWARE.\n")
    (HOME / "polyhaven" / "LICENSE.txt").write_text(
        "CC0 1.0 Universal (public domain dedication) — https://creativecommons.org/publicdomain/zero/1.0/\n"
        "All Poly Haven assets are CC0 (https://polyhaven.com/license). No attribution is required; we credit Poly Haven anyway.\n")


def main():
    force = "--force" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    old = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    assets = dict(old.get("assets", {}))
    steps = {"avatars": build_avatars, "anims": build_anims, "props": build_props, "surfaces": build_surfaces}
    for k, f in steps.items():
        if only and k != only:
            continue
        log(f"{k}:")
        prefix = {"avatars": "avatar:", "anims": "anim:", "props": "prop:", "surfaces": "surfaces"}[k]
        assets = {a: v for a, v in assets.items() if not a.startswith(prefix)}
        assets.update(f(force))
    for a, v in assets.items():
        p = HOME / v["file"]
        if p.exists():
            v["bytes"] = p.stat().st_size
            v["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    write_pack_files()
    man = {"version": 1, "home": "~/VideoStudio/assets/ps2 (STUDIO_HOME/assets/ps2)",
           "note": "Built by engine/ps2assets/build.py. Assets are not in git; prebuild copies the ones a video uses into render/assets/ps2/.",
           "packs": PACKS, "assets": dict(sorted(assets.items())),
           "attribution": " ".join(p["attribution"] for p in PACKS.values())}
    MANIFEST.write_text(json.dumps(man, indent=1) + "\n")
    tot = sum(v.get("bytes", 0) for v in assets.values())
    log(f"manifest: {len(assets)} assets, {tot / 1e6:.1f} MB -> {MANIFEST}")


if __name__ == "__main__":
    main()

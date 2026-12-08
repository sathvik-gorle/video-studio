# The "PS2 cutscene" short: research, assets and the ps2real pipeline

Goal: monologue shorts that look like a PlayStation 2 era game cutscene: a realistic adult in a suit talking to the
lens in a detailed interior, cutaways to other people, an outdoor wide; picture band inside a vertical frame with word
captions underneath. This file records what the format is, how the PS2 look works, which free assets exist, what was
downloaded and what the engine now does (`look: "ps2real"`).

## 1. What the reference videos actually are

The three reference shorts (vertical, about 1080x910 picture band centred in 1080x1920, white bold word captions
under the picture, one with a serif italic) are not PS2 renders:
- the frames are high resolution and smooth, with soft global illumination, photographic skies behind windows and
  no polygon edges, aliasing or texture swim;
- faces are stylised-realistic with cartoon-like expressiveness; hands and props morph between frames;
- one of them ends on real photographs.

They are text-to-video generations prompted toward "PS2 graphics / PS2 cutscene" (the format has public prompt guides,
for example Atlas Cloud's "PS2 filter" guide and CapCut's "gemini-ai-ps2-prompt" template). What reads as "PS2" is the
*staging*: a man in a suit or jacket, deadpan, at chest height to the lens; rooms with wood, big windows onto mountains;
desks with stacked monitors; muted, slightly cool grade; mild fog; slow drifting camera; hard cuts; captions in the lower
picture. That is what the engine reproduces. It does it with real-time 3D, so it is deterministic and frame-exact,
lip-synced to the voice track, and free of AI-video artifacts.

## 2. How the PS2 look works (and how it differs from PS1)

| | PS1 (1994) | PS2 (2000) |
|---|---|---|
| resolution | 256-320 x 240 | 512-640 x 448 interlaced (CRT, composite / component) |
| vertices | integer screen coordinates: polygons *snap / wobble* | sub-pixel precision: stable |
| textures | affine (no perspective correction): *swim*; nearest; tiny | perspective-correct, bilinear + mipmaps; 256-512 px typical |
| lighting | per-vertex or baked | per-vertex (Gouraud) on the VU; no per-pixel shaders on the GS |
| colour | 15-bit, heavy ordered dither | 16 / 32-bit framebuffers, dither in 16-bit modes |
| other | no z-buffer (sorting) | z-buffer, distance fog, alpha-tested hair / foliage cards, 3-10k poly characters |

So the PS1 "jitter + affine" shaders that most retro tutorials teach are the wrong tool. A PS2 look is: low internal
resolution upscaled softly, Gouraud lighting, bilinear mipmapped textures, a 16-bit-like dither, fog, alpha-tested cards,
and character models in the 5-10k triangle range with diffuse-only textures.

Open-source references (techniques, not code copied):
- three.js `RetroPassNode` (PS1 style: vertex snapping, affine mapping, colour reduction): https://threejs.org/docs/pages/RetroPassNode.html
- playshader-one (PS1 material for three.js): https://github.com/BucketOSoftware/playshader-one
- bandinopla's PS1 material gist (three.js): https://gist.github.com/bandinopla/497bcd86ba2bb662e0ab4cb47190748e
- Codrops, PS1 jitter shader with React Three Fiber: https://tympanus.net/codrops/2024/09/03/how-to-create-a-ps1-inspired-jitter-shader-with-react-three-fiber/
- Godot PSX Style Demo (MIT): https://github.com/MenacingMecha/godot-psx-style-demo
- Unity: keijiro/Retro3D (https://github.com/keijiro/Retro3D), dsoft20/psx_retroshader (https://github.com/dsoft20/psx_retroshader)

The engine already had a retro family (46e: low internal res, per-vertex Lambert injection, ordered dither, grade,
grain, fog, blob shadows); `ps2real` is a preset of it with PS2 values (section 5).

## 3. Assets: what exists that is free, realistic and rigged

Criteria: CC0 or CC-BY or MIT; no account or login; no non-commercial / editorial-only; no ripped game assets; no real
people's likenesses; realistic adult proportions; a skeleton plus face controls for talking.

**Chosen: Microsoft Rocketbox Avatar Library** (MIT): https://github.com/microsoft/Microsoft-Rocketbox
- 115 rigged avatars (business, adults, professions), plain files in the repo (not LFS), about 7.4k polygons each, an
  80-bone Biped skeleton with facial bones (jaw, eyes, lips, brows), and in `Export/*_facial.fbx` blend shapes:
  15 Oculus visemes, ARKit-style expressions and FACS units. 2048 px diffuse textures. This is exactly PS2-era density.
- About 470 motion-capture clips in `Assets/Animations` (idle, talk gestures, listen, sit in chair and at table, work at
  table, walk, phone, drink, wave, clap, cheer...). In-place versions (`..._static`) and root-motion versions (`_xy`, `_xyz`).
- Companion tools HeadBox and MoveBox (Microsoft Research) are not needed here.

**Chosen: Poly Haven** (CC0): https://polyhaven.com (API https://api.polyhaven.com)
- glTF furniture and props with 1k textures, tiling PBR textures (only the diffuse maps are used), tonemapped HDRI
  panoramas used as a photographic sky dome. There are no monitors, office chairs or cars, so monitors stay procedural.

Considered and not used:
- Mixamo: needs an Adobe account (excluded).
- MakeHuman: CC0 exports, but needs an app install (excluded).
- Quaternius packs (CC0): stylised low-poly, not realistic.
- Ready Player Me: needs an account and has terms of service (excluded).
- Ripped PS2 game models: excluded.

## 4. Assets used (all under ~/VideoStudio/assets/ps2, not in git)

Downloaded on 2026-12-08 from the official sources only (GitHub raw files of the Microsoft repo; the Poly Haven API /
dl.polyhaven.org). Only media and model files were fetched (FBX, TGA, glTF/bin, JPG); nothing was executed. Every pack
folder holds a `LICENSE.txt` and a `SOURCE.txt` (URL, author, licence, date).

| pack | what | source size | licence |
|---|---|---|---|
| rocketbox | 12 avatars: bm01 black suit/red tie, bm02 navy suit, bm04 bald grey vest, ma02 beige sweater, ma03 older man tweed jacket, ma04 hoodie, ma05 field vest, ma08 blue shirt/jeans, bf01 dark trouser suit, bf02 burgundy blazer, fa01, fa04 casual | 486 MB (FBX + TGA) | MIT |
| rocketbox | 39 clips: idle x3, talk x5 (m) / x2 (f), listen, accept/nod, presentation L/R, shrug, laugh, thoughtful, sit chair, sit table, sit table look-around, work at table, phone talk / text, drink, wave, clap, cheer, look around, waiting, walk (m, f) | 155 MB (FBX) | MIT |
| polyhaven | 23 props: metal_office_desk, wooden_table_02, WoodenTable_01, modern/arm/rocking/dining chairs, Sofa_01, wooden_bookshelf_worn, potted plants x2, lantern_chandelier_01, classic_laptop, boulder_01, rock_moss_set_01, coffee_table_round_01, fancy_picture_frame_01, side_table_01, cardboard_box_01, vintage_suitcase, scandinavian_masonry_heater, shrub_01, modern_ceiling_lamp_01 | 31 MB | CC0 |
| polyhaven | 16 tiling textures (planks, floors, plaster, stone, roof tiles, grass, gravel, snow) + HDRI `alps_field` (tonemapped) | 11 MB + 56 MB | CC0 |

Converted copies (what videos use), built by `engine/ps2assets/build.py` with the installed Blender (5.x, background mode,
`engine/ps2assets/blender_rocketbox.py`) and Pillow: 75 GLB files, 62.7 MB (avatars 1.1-2.2 MB each with 1024 px body /
512 px head / 512 px alpha-cut hair textures and 32 shape keys; clips 0.1-1.1 MB each, body tracks sampled every second
frame; props with one 512 px diffuse texture; a material-only `surfaces.glb` with the textures and the sky).
Disk use of the whole folder: about 0.8 GB (limit 2 GB). Three tree models were downloaded and then deleted (pine_tree_01,
fir_tree_01 and fir_sapling_medium are 0.07-0.9 GB of dense geometry: wrong density for this look).

Manifest: `engine/runtime/ps2_assets.json` (pack, file, kind, sex, tags, bytes, sha256, licence, attribution).

**Attribution line** (put it in the video description; MIT asks for the notice, CC0 asks for nothing):

> 3D characters and animations: Microsoft Rocketbox Avatar Library (MIT License). Props, textures and skies: Poly Haven (CC0).

`ps2_assets.attribution_line()` returns it; every render that uses the packs also carries it in `spec.ps2assets.attribution`.

Rebuild or extend the packs: download the source files into `rocketbox/src/{avatars,animations}` and
`polyhaven/src/{models,textures,hdri}`, edit the lists at the top of `engine/ps2assets/build.py`, run
`~/VideoStudio/.venv/bin/python -I engine/ps2assets/build.py [--only avatars|anims|props|surfaces] [--force]`.

## 5. The ps2real pipeline (engine/runtime/src/46j, 46k, 46l)

- **Prebuild** (`engine/ps2_assets.py`, called from `prebuild.py`): for a video that asks for ps2real (look / castStyle
  `ps2real`, a `ps2_*` set, a cast `style: ps2real` or `model`), every manifest asset is copied to
  `render/assets/ps2/<sha16>.glb.js`, a script that registers the GLB as base64 (`file://` pages cannot fetch). The
  spec gets `ps2assets: {assets, meta, missing, attribution}`; an author-supplied map is dropped. Missing packs are
  logged and listed.
- **46j-ps2-models.js: the cast.** It loads only `assets/ps2/<16 hex>.glb.js`, parses them with the vendored
  GLTFLoader, and wraps `s3Person`.
  - Setup: a ps2real person keeps the 46b/46d skeleton as an invisible driver: position, facing, seats, looks, the
    face rule and verb timing. That skeleton takes the model's proportions, so seats and framing line up. A clone of the
    Rocketbox model is added to it.
  - Per frame (pure in t):
    - Motion-capture clips are sampled from their keyframes (binary search + slerp, no AnimationMixer, no carried
      state) and blended with 46d's envelopes. The blend layers are idle, talking (per sentence while speaking),
      listening, seated chair / table, one-shot gestures, and walking with the stride locked to distance.
    - Seated bodies are aligned to the seat.
    - Neck and head get the 46b look turns; the eyes aim at the lens while speaking.
    - Visemes come from the 46g speech track, with coarticulation, plus jaw from the envelope, blinks, brows and smile
      from the 46g face state.
    - Held props follow the real hands.
  - Clips drive body bones only; face bones keep the avatar's own rest.
- **46k-ps2-look.js: the look** `ps2real`: a retro-family preset (pixel 2 → about 540x450 internal in the 4:5 band, upscaled
  bilinear + 0.45 px softening; jitter 0, affine 0; 80 levels with 0.5 ordered dither; sat .78, lift .03, grade
  [.99, 1, 1.02], grain .01; linear mipmapped textures; fog x0.9; 2048 shadow map, contact blobs). It carries `cine: 1`
  so 46h's cutscene staging applies (slow lens arc, waist-crop framing, key / hemisphere / rim lights), but materials go
  through 46e's per-vertex (Gouraud) path, characters included. It adds a camera-side face fill for ps2real people and
  replaces 46d's idle phone business with small looks.
- **46l-ps2-sets.js: sets**.
  - `ps2_trading_lodge`: plank floor and walls, beamed ceiling, three windows onto the photographic meadow and
    mountains, masonry heater, bookshelf, sofa, armchairs, chandelier, plants, two trading workstations against the
    right wall with three chart monitors each and chairs (place `desks`).
    Places: speaker spot, desks, window, heater, couch, bookshelf, door.
  - `ps2_lodge_exterior`: plank-sided lodge with tiled roof, lit windows and porch, meadow with boulders, mossy rocks,
    shrubs, distant pines and the sky dome. Places: meadow, lodge, path.
  - Floors, walls and ground are subdivided so Gouraud lighting has vertices to work with.

Spec (scene3d visual):
```json
{"type": "scene3d", "look": "ps2real", "castStyle": "ps2real", "letterbox": "4:5",
 "set": {"kind": "ps2_trading_lodge", "time": "day"},
 "cast": [{"name": "Grant", "role": "hero", "model": "bm02", "at": "speaker spot", "expression": "deadpan"},
          {"name": "Derek", "outfit": "shirt", "at": "desks"}, {"name": "Priya", "sex": "f", "outfit": "suit", "at": "desks"}],
 "actions": [{"who": "Derek", "do": "sit", "to": "desks", "time": 0}, {"who": "Derek", "do": "type", "time": 0.2, "dur": 6}],
 "shots": [{"shot": "medium", "subject": "Grant", "camera": "drift", "angle": 20, "side": "right", "zoom": 1.2, "height": 1.7}]}
```
`model` picks an avatar by id (see the manifest); without it `outfit` (suit, blazer, jacket, vest, shirt, sweater, hoodie,
casual, outdoor...), `sex` and an elder `role` / `body` choose one, seeded per name. Staging (places, walks, sits, looks,
shots, speech) works as for any cast. These verbs have clips: talk, point, present, pitch, shrug, laugh, nod, wave, clap,
cheer, sip, take_call, phone, think, look_around, wait, type. Other verbs (dances, fights) leave the body in idle, and
lying or falling poses are not supported: the model stays upright.

Known limits:
- No clip for typing while seated: a procedural hand tap on the table pose is used instead.
- Twelve avatars: crowds repeat faces.
- Female avatars have fewer clips; male clips are used as a fallback.
- Medium shots of someone sitting with their back close to a wall fall back to 46d's high angle; use `over_shoulder`
  or `wide` for desk cutaways.
- The asset load adds about 84 MB of base64 to a render folder and 2-4 s of page load per render worker.

## 6. met-me on ps2real

`studio auto --style met-me` (engine/director/metme.py) uses ps2real by default when every manifest asset is built under
~/VideoStudio/assets/ps2 (`metme.ps2_status()`); otherwise it prints one line and keeps the cutscene look. Scripts keep the
cutscene vocabulary; `make_spec` maps it: a mountain_house home (or any home for a finance / office X) becomes
`ps2_trading_lodge` (table / screen -> desks, fireplace -> heater, kitchen -> bookshelf), anyone placed at the desks sits
there, desk cutaways are a static over-the-shoulder from behind (angle 140) with typing, nobody sits in the golf cart (the
model's legs go through the dash), and `ps2_models()` gives every person a distinct avatar by outfit / sex. Other cutscene
sets stay, with the ps2real cast. Samples: samples/met-me-ps2-wharton.mp4, samples/met-me-ps2-finals.mp4.

## 7. The "maxim" capture look and the ps2-cutscene short

`"look": "maxim"` (preset `ps2out`, engine/runtime/src/46m-ps2-cutscene.js) is ps2real plus the PS2's output path as a
post chain: ~640-wide internal render, bloom and DOF from a quarter-res copy, a grade measured against the reference, the
GS 4x4 dither with 5-bit truncation, a [1/4 1/2 1/4] vertical de-flicker and composite YIQ chroma bleed. The same file adds
the `ps2_car_backseat` set and the `"captionLook": "ps2"` phrase captions; engine/director/ps2cutscene.py (style
`ps2-cutscene`, alias `maxim`) builds the seated four-shot monologue. Measurements, target format and the honest gap list:
docs/research/maxim-style.md. Samples: samples/maxim-demo-1.mp4, samples/maxim-demo-2.mp4.

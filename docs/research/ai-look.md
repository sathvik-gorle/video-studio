# The "AI look": why the reference cutscene shorts look better than ours, and what a free local stack can do about it

Status: researched and prototyped on a 48 GB M5 Pro Mac (December 2026). An optional stage was built: `engine/neural`, OFF by
default. The references were studied privately. None of their frames, characters or text are in this repo or in any output.

## 1. Why the references look the way they do

The reference shorts are not real-time renders. Each shot is a **generated still image**: a text-to-image or image-edit model
prompted for "PS2 cutscene / 2000s pre-rendered CGI". That still is then **animated with an image-to-video model** that also
makes the mouth talk. Everything that makes them read as "expensive" comes from the image model.

| What you see | Where it comes from | Why ours lacks it |
|---|---|---|
| Soft, wrapped light; faces modelled by bounce light; nothing looks flat | The image model paints global illumination: the average of millions of lit photos and CGI frames | We render key + hemisphere light with no GI, so faces read as flat cards |
| Dark contact shadows where seat meets body and in folds | Baked ambient occlusion is implicit in the training images | Our 46k look has no SSAO or baked AO; seats float |
| Dense material detail: quilted leather with stitching, wood grain, chrome, fabric weave | Painted per pixel by the model | Our seats are boxy meshes with a procedural lattice texture |
| Faces with pores, painted skin shading, eye highlights | The model's face prior | Rocketbox heads at 640x448-class resolution, plain diffuse shading |
| Shallow depth of field with a clean silhouette | Painted, so the background bokeh never bleeds into the person | Our 46m DOF used a quarter-res blur that smeared the figure into a bright halo (fixed, see section 5) |
| Organic micro-motion: breathing, cloth, small head drift | The i2v model invents it | Our clips are mocap loops on a locked rig |
| One coherent "art direction" per shot | One prompt per shot | Many hand-tuned parameters |

The references' weaknesses are the reverse of ours. Identity drifts between shots (a different face per shot is common).
Hands and teeth melt. Mouths only roughly follow the words. Every frame costs GPU-minutes on a paid cloud service. Our
weakness is the picture; theirs is control.

## 2. Free local routes (Apple Silicon, commercial-use licences only)

Rules applied: free; no account, token or "free credits"; official repos; safetensors or ONNX; the licence must allow
commercial use of outputs. Licences and gating were read from the live Hugging Face API and the LICENSE files on 2026-12-08.
Speeds marked "measured" are mine on this Mac; the rest are from the sources named in the research notes (none on an M5 Pro).

### a. Text-to-image / image edit (the "look")

| Model | Licence → verdict | Size | Mac route | Speed / memory | Verdict |
|---|---|---|---|---|---|
| **FLUX.2 [klein] 4B** (black-forest-labs) | Apache-2.0 → OK, ungated | 15 GB | mflux 0.24 (MLX), multi-image edit | **measured**: 1024x768, 4 steps, `-q 8 --low-ram`: 31 s with one image, 48–54 s with 2–3 reference images; peak MLX 9.9 GB; free memory stays 70–84 % | **Chosen**: fast, follows edit instructions, keeps the composition |
| Z-Image-Turbo 6B + Fun-ControlNet-Union-2.1 (Tongyi / alibaba-pai) | Apache-2.0 → OK | ~20 + 6.7 GB | mflux, depth/canny control | about 96 s/image on M1 Max at q4 (mflux README) | Good second choice with depth control; not downloaded (budget) |
| Qwen-Image-Edit-2511 (20B) | Apache-2.0 → OK | 58 GB | mflux, quantized | no Mac figure; bf16 does not fit 48 GB | Too big for the 45 GB budget and the memory rules |
| FLUX.2 klein 9B, FLUX.2-dev, FLUX.1-dev/Kontext | FLUX Non-Commercial → **rejected** | – | – | – | Non-commercial |
| FLUX.1-schnell | Apache-2.0, but **gated** since 2026-11 → rejected | – | – | – | Needs a login |
| Qwen-Image-2.1 | Qwen Research licence, non-commercial → **rejected** | – | – | – | Same family name, different licence |
| SD 3.5, Krea 2, FLUX 3 Klein | registration / revenue caps / gated → rejected | – | – | – | – |
| HiDream-I1, Lumina 2, Sana | depend on gated Llama / Gemma text encoders → rejected | – | – | – | – |
| SDXL + ControlNet | OpenRAIL++ → OK | ~7 GB | diffusers MPS | – | Weakest look |

PS1/PS2 LoRAs: **every PS2-specific LoRA on Hugging Face sits on FLUX.1-dev**, a non-commercial base, so none is usable. Clean
PS1 LoRAs exist for Z-Image-Turbo and Qwen-Image (artificialguybr, Apache-2.0). Klein needed no LoRA: the prompt "PlayStation
2 era pre-rendered cinematic cutscene, 2000s CGI" gets the look.

### b. Image-to-video / video-to-video (the motion)

| Model | Licence | Size | Mac route | Result here |
|---|---|---|---|---|
| **Wan2.2-TI2V-5B, FastMetal-5B-QAD** (MLX, INT8, DMD 3-step) | Apache-2.0 → OK | 18 GB downloaded | FastVideo MLX runtime + diffusers Wan VAE (`engine/neural/wan_pass.py`, an SDEdit v2v over our render conditioned on a keyframe) | **Does not fit** under the memory rules. Killed twice by memguard during the VAE stage. Run 1: 512x384, 49-frame chunk, free memory fell to **32 %**, swap 3.9 GB. Run 2, reduced (33-frame chunk, prompt encoded in a subprocess, VAE tiling): **32 %** again after 117 s. Dropped, no further retries |
| Wan2.1-VACE-1.3B (control v2v) | Apache-2.0 → OK | 3.6 + 11.4 GB text encoder | diffusers MPS | Not tried: same umT5 text encoder and Wan VAE that broke the budget above |
| LTX-2 / 2.3 | LTX Community (free under US$10M revenue) | ~38 GB + Gemma | mlx-video | Not tried: over the download budget; borderline licence |
| Wan2.2 14B (I2V / S2V / Animate) | Apache-2.0 | 35–70 GB | ComfyUI | About 82 min per 2 s clip on an M1 Max (reported); not viable |
| CogVideoX-5B, HunyuanVideo, FramePack | registration / territory exclusions → **rejected** | – | – | – |

### c. Lip-sync

| Model | Licence | Notes |
|---|---|---|
| MuseTalk 1.5 (MLX port) | MIT code, weights "any purpose, even commercially" | The best licence-clean candidate (about 34 faces/s on M-series, 7 GB). Not needed: our renderer already has correct visemes, so the stage keeps OUR mouth (see 4). Note: its face-parsing net was trained on CelebAMask-HQ (research-only terms not verified) |
| LatentSync 1.6 | Apache-2.0 code, OpenRAIL++ weights | MPS support unverified |
| Wav2Lip, Sonic, FLOAT, Hallo 1–3 | non-commercial (directly or via InsightFace / CodeFormer) → **rejected** | – |
| LivePortrait, Ditto, MEMO, JoyVASA | ship InsightFace models (non-commercial) → rejected unless the detector is swapped | – |

### d. Hybrids (what we can do that the references cannot)

1. **Restyle our frames with temporal handling** (built). One keyframe per shot (more for long shots) is repainted by
   Klein. Our render's dense optical flow (OpenCV DIS) carries it through the shot. Our mouth and blinks are transplanted
   from the render onto the repaint's face. Our audio, timing, camera, captions and identity control stay.
2. **Generated still plates and textures inside 3D**: Klein can paint seat, headliner and window plates for the 3D sets.
   Cheap and stable, but it only fixes the set, not faces or light. Not built; see gaps.
3. **Locked first frame from our render + i2v**, keeping our audio and mouth. This is the Wan route above, and it does not
   fit in memory on this machine under the rules.

## 3. What was prototyped (crypto demo, 1080x810 picture band, 30 fps)

All heavy steps ran through `~/VideoStudio/bin/memguard`. No Ollama model was loaded during any of them.

| Prototype | Wall-clock | Peak memory | Judgement (frame by frame against the references) |
|---|---|---|---|
| Klein bf16 edit, no `--low-ram` | killed | free memory to 34 % → memguard kill | Not shippable at bf16 |
| Klein 8-bit `--low-ram` keyframe restyle, plain prompt | 31 s / frame | 9.9 GB MLX, ≥ 70 % free | Look: a huge step toward the reference (GI, leather quilting, wood, painted skin). **But identity drifted** shot to shot: different hero face and hair, and the buddy aged differently |
| + explicit per-person descriptions + identity reference image (the restyled close-up as image 2) | 48–54 s / frame | same | Identity now holds across shots (SFace cosine to the identity repaint 0.48–0.84). Prompts must name only the people visible, or Klein invents a third person |
| Keyframe propagation (DIS flow + occlusion fallback), mouth from render-residual ratio shading | 8–15 s / shot (CPU) | < 2 GB | Mid-shot frames: rich, stable, no flicker. Mouth: a dark smear (looks like a muzzle). Rejected |
| + render-lip **transplant** (similarity fit of YuNet landmarks render → repaint, colour-matched) | same | same | The mouth visibly says the words in sync (it is our viseme track). It reads as a slightly soft patch at 1080p: honest weak point |
| Multi-key crossfade across the whole gap | – | – | Ghosting: two repaints are never pixel-aligned, so both faces show. Rejected |
| One key per shot, early in the shot | 5–7 min / short | ≤ 10 GB, ≥ 80 % free | Frames more than about 2 s from the key melt on head turns and leans (two-shot hero and buddy). Rejected |
| A long shot's 2nd key restyled with the 1st repaint as a style reference | – | – | Klein copies the reference's poses: the 2nd key loses its gesture and head turn. Rejected |
| Registering the repaint onto its source (SIFT/ORB across styles; YuNet-landmark similarity) | – | – | Klein redraws people about 10 % bigger and shifts each one independently (up to 28 px landmark residual in a two-shot), so a global fit cannot align it. Not used |
| One key per ≤ 150 frames | 8.2 min / short | ≥ 80 % free | Better, but still melts 2–2.5 s from a key in the two-shot |
| **One key per ≤ 75 frames (2.5 s) in multi-person shots, one key for a single-face close-up**, keys mouth-closed and mid-segment, 12-frame **flow-morph** hand-over, lips transplanted only on a moving mouth | **10.6 min / 22 s short** (9 restyles × 48–54 s, propagation + composite 2.7 min, clean render 10–26 s) | Klein ≤ 10 GB; free memory 79–84 % throughout | The shipped setting (section 4). Splitting a close-up into two keys was tried: two repaints of a big face disagree in shape, and both the crossfade and the morph show a melting face for 0.4 s |
| Wan2.2 5B v2v (FastMetal-QAD) | killed twice | free memory to 32 % | Does not fit (section 2b) |

## 4. What was built: `engine/neural` (optional, OFF by default)

```
studio auto "crypto" --mode short --style maxim --look maxim-ai        # ps2-cutscene (maxim); also --style met-me
python -m director.ps2cutscene --demo crypto --out <dir> --make --neural
spec:  "neural": {"on": true, "seed": 7, "steps": 4}                   # or "neural": true
```

Pipeline, all per project under `<project>/neural/`:
1. **Clean render**: the same project with `"captions": false` (`studio make` on a sub-project; the voice cache is copied).
2. **Plan** (`stage.py plan`, OpenCV, under memguard):
   - shots are found from cuts in the picture band;
   - one key per ≤ 75 frames (one per shot for a single-face close-up), mouth closed (YuNet landmarks), mid-segment;
   - the people in each key, with the hero picked by SFace against the identity close-up.
3. **Restyle** (`mflux-generate-flux2-edit`, FLUX.2 klein 4B, 8-bit, `--low-ram`, seed 7, 4 steps, under memguard):
   - the identity shot (the biggest single-face shot) is restyled first;
   - every other key is then restyled with it as image 2;
   - the prompt is built from the spec: who is visible and where, avatar descriptions, the set's materials and light;
   - results are cached by a hash of inputs, prompt and settings.
4. **Finish** (`stage.py finish`, under memguard):
   - `propagate.py` carries each key through its stretch of the shot; neighbouring keys hand over in a 12-frame flow
     morph; the render's lips are transplanted only onto a mouth that moves (the silent listener keeps the repaint's mouth);
   - captions are composited back from the captioned render (the soft alpha comes from its difference to the clean render), so captions are burned AFTER the neural pass and stay crisp;
   - the original audio is muxed in.
5. **Gates**, in `qa/neural.json` (failures are added to the short's QA lines):
   - **temporal flicker**: the neural clip's mean second temporal difference over the render's, per shot; fails above 2.5×;
   - **hero identity drift**: SFace cosine of the best-matching face at 25/50/75 % of each shot to the identity repaint; fails below 0.30.
6. **Output**: `out/<title>-ai.mp4` beside the normal render, which is kept. Any missing install, memguard refusal or kill, or
   error prints ONE line (`[neural] …: keeping the normal render`) and the normal video stays the result.

`neural.enable()` also sets `"lock": true` on every shot: the car rig then holds a locked-off lens, which optical flow tracks
far better than a creeping one.

Install: `bash engine/neural/install.sh` prints the sizes (about 16 GB) and asks first. Models go under
`~/VideoStudio/models/ai-look/`.

## 5. Pure 3D fixes made along the way

- **Halo around figures (46m)**: the depth of field mixed a quarter-res blur into background pixels next to in-focus people,
  smearing their colours into a bright rim. The circle of confusion is now the minimum over the blur's own taps.
- **Wrong front seat hidden for half a second after every cut**: a pre-existing bug, visible in the shipped maxim samples. The
  outgoing scene renders its transition tail first, and 46j/46k/46m read a stale global camera. They now read `S3.curCam`,
  the lens being rendered (46d).
- **`lock` shot option (46d/46m)**: a locked-off cabin lens for a whole shot.

## 6. Downloads (total ≈ 33.3 GB, under the 45 GB cap)

| What | Source | Licence | Size |
|---|---|---|---|
| FLUX.2 [klein] 4B | huggingface.co/black-forest-labs/FLUX.2-klein-4B | Apache-2.0 | 15 GB |
| FastMetal-5B-QAD (Wan2.2 TI2V 5B, INT8) | huggingface.co/FastVideo/FastMetal-5B-QAD | Apache-2.0 | 18 GB (unused: route does not fit; can be deleted) |
| YuNet face detector | huggingface.co/opencv/face_detection_yunet | MIT | 0.2 MB |
| SFace face embedder | huggingface.co/opencv/face_recognition_sface | Apache-2.0 | 37 MB |
| mflux 0.24 venv (mflux, MLX, OpenCV) | PyPI | MIT / MIT / Apache-2.0 | 1.1 GB |
| FastVideo venv | github.com/hao-ai-lab/FastVideo + PyPI | Apache-2.0 | 2.1 GB (unused; can be deleted) |

## 7. Honest limits

- **Mouth**: our render's lips, transplanted onto the repaint. In sync, but a soft patch in close-ups. The references' mouths
  are sharper but only loosely in sync.
- **Large motion**: a head turn or an arm crossing the body far from a key falls back to the colour-matched render in that
  region. Visible as a short "3D patch" on the buddy's head turns.
- **Seen in the final demo** (`samples/ai-look-demo-1.mp4`, checked frame by frame):
  - the narrator's mouth is a visibly pasted, slightly smudged patch in the close-up (strip 3);
  - the close-up's laugh (a head tilt) half-melts one eye for about 0.3 s;
  - the silent buddy shows a pale smear in his beard during his nods;
  - his head turn in the two-shot blurs his face for about 0.5 s;
  - the two-shot hero is softer than in the stills.
  
  No flicker: the gate reads 0.78–1.24× the render's own jerk. Overall, as stills it is much closer to the references;
  in motion it is not at their level.
- **Hands and teeth**: whatever the keyframe painted. Klein sometimes changes finger counts on hands resting in frame.
- **The look is per key**: two keys of one shot are not identical paintings (folds, hair strands), so every 2.5 s there is a
  0.4 s morph in two-shots. Mostly unnoticeable at phone size; a faint "breathing" of texture when looked for.
- **Identity gate on small faces**: SFace on wide-shot CG faces in 3/4 view is noisy. The demo's shot 2 reads 0.16–0.25
  against the identity repaint, under the 0.30 gate, although by eye it is the same character. The gate reports it rather
  than hiding it.
- **Cost**: 10.6 min extra per 22 s short (9 Klein images at about 50 s, propagation about 2.7 min on CPU, the clean
  render). Under the 30 min target. Re-runs reuse the cached repaints (about 3 min).
- **Avatar descriptions**: only the two demo avatars are described by eye (`APPEARANCE`). Others use the manifest note,
  which holds identity less well.

# The "maxim style" PS2-cutscene short — measured format and look

Research notes for the `ps2-cutscene` short style (alias `maxim`; engine/director/ps2cutscene.py, runtime
engine/runtime/src/46m-ps2-cutscene.js). Four viral PS2-cutscene shorts were looked at frame by frame (4 fps contact sheets,
per-frame colour statistics, caption and band geometry), plus a public tutorial's subtitles and a public look guide.
The references are private analysis only: no frame, audio, character, line of text or premise of theirs is in this
repository or in any output. Two of them build the joke on a nationality; the studio copies the format only and forbids
that kind of premise (the content rules in director/metme.py apply to this style unchanged).

The originals were made with paid image / video generators. Nothing here uses them: the studio renders its own 3D scene
(three.js, MIT-licensed Rocketbox characters, CC0 Poly Haven skies and props) and imitates the PS2 output path in a shader.

## 1. The clips

| clip | canvas | picture | length | shots (s) | location | cast | captions | ending |
|---|---|---|---|---|---|---|---|---|
| "maxim style" (the named reference) | 1450x1080 | full frame, ~4:3 (PS2 native shape) | 27.2 s (3D part 24.5 s) | 4: 0-5.9, 5.9-14.2, 14.2-19.4, 19.4-24.5 | back seat of a luxury car, sky / road through the glass | seated hero talking to camera; silent seated sidekick | phrase cards, 4-7 words on 2 centred lines, white regular-to-semibold grotesque, thin dark outline + soft shadow, sentence case, no end punctuation, centred ~84% down the picture | closer line, then a real-world merch card (not reproduced) |
| trading-lodge monologue | 1080x1920 | 6:5 band, rows 494-1404 | ~25 s | 8-10, 1.5-3.5 s each | mountain-house trading room | hero + several desk extras | single words, bold white, small, centred low in the band | real-photo ad card |
| golf monologue | 720x1280 | 6:5 band | ~30 s | many short cuts | golf course | hero + friends | single words, italic serif | — |
| ski monologue | 1280x720 | 16:9 | 19 s | 5, ~3.8 s each | ski slope | hero + friends | small white sentence captions with ellipses | — |

Colour statistics (mean over sampled frames, caption zone excluded; lum = Rec.601 luma 0-1, sat = HSV saturation,
p2 / p98 = luma percentiles, sd = luma std, R-B = mean red minus blue, hf = mean |Laplacian| at 360 px wide):

| clip | lum | sat | p2 | p98 | sd | R-B | hf |
|---|---|---|---|---|---|---|---|
| maxim | .365 | .363 | .035 | .940 | .262 | -.015 | 10.7 |
| trading lodge | .253 | .192 | .097 | .624 | .147 | -.017 | 5.9 |
| ski | .493 | .192 | .134 | .830 | .221 | .001 | 14.8 |
| golf | .360 | .183 | .084 | .606 | .171 | +.019 | 6.7 |
| studio met-me ps2real (before this work) | .302 | .286 | .072 | .689 | .178 | +.043 | 5.9 |
| studio ps2-cutscene car probe (after) | .307 | .295 | .035 | .936 | .295 | +.038 | 8.1 |

What the maxim clip does that the other three do not: deep blacks and clipped-bright windows (p2 .035, p98 .94, the widest
range of the four), saturated colour (.36), a neutral-to-cool balance, long held shots, and the whole piece in one seat.

## 2. Target format (what ps2cutscene.py builds)

- **Canvas**: 1080x1920 vertical (the studio's short canvas) with a **4:3 picture band** (1080x810 at y 555-1365), black
  above and below. The PS2 rendered 640x448 (≈ 4:3); the band keeps that shape.
- **Length**: 20-28 s; the demos run ~24-26 s with the slow cutscene voice. 45-70 spoken words.
- **Structure** (four long shots, one per beat, cut on the line):
  1. *hook* — medium, flat-on address, slow drift (≈ 0-6 s): "<X> guys will tell you ...", then the follow-up question and
     the evasive answer; the hero shrugs on the turn.
  2. *specifics* — wide two-shot from the front side, slow drift (≈ 6-14 s): three second-person details, the last starting
     "And ...". The hero presents with one hand; the sidekick nods once.
  3. *twist* — close-up, slow push (≈ 14-19 s): one wistful, sincere line (he envies them a little), then "Haha.".
  4. *closer* — medium address, flat-on, slow push (≈ 19-24 s): "You met me at a very <X> time in my life."
  (The reference laughs at the start of its last shot; here the laugh ends the close-up so the closer is a scene of its
  own: the audio profile puts its beat before the closing line, and a laugh's breathy tail running into the closer read as
  a 250 ms a/v offset in QA.)
- **Cast**: one seated hero, one silent seated sidekick beside him (listening idle, never talking). Invented first names;
  realistic PS2-era models (46j Rocketbox avatars).
- **Location**: one set for the whole short — `car` (the new `ps2_car_backseat`: rear cabin of an invented chauffeured
  saloon, 1.7 x 3.0 m: two quilted cream captain seats close together with separate headrests and a narrow wood-topped
  console between them, a low curved starlit headliner, door panels with armrest / wood-and-chrome strip / speaker grille,
  framed side glass between A/B/C pillars, a rear windscreen over a parcel shelf, the front seat backs ahead; outside, the
  sunk sky dome by day or passing street lamps by night) or `lodge` (`ps2_trading_lodge` couch).
- **Lens in the car** (46m's cabin rig, a pure function of t, replaces 46d's framing there): hook and closer are waist-up
  singles from the front-seat position at chest height, hero centred with the head top ~7% under the band edge and the
  waist ~60% down, the friend cut by the frame edge; the two-shot is the diagonal from just ahead of the front passenger
  seat (that seat hidden while the lens is in it, the driver's seat back at the frame edge, the hero's door panel in view);
  the close-up is head and shoulders. The narrator holds the lens with head and eyes for the whole line (46j, ps2out only),
  with a neutral (eyes-open) expression and a smile on the close-up; the sidekick stays deadpan.
- **Light in the car**: a low soft key from the window side, a cool blue sky fill, and a face key from the window side and
  ahead of the narrator so his face is the brightest thing in frame; the shell and headliner never cast shadows.
- **Captions**: `captionStyle: "subtle"` phrase cards of up to 7 words (`captionWords: 7`), `captionLook: "ps2"` (white
  600-weight grotesque at ~74/1080 units, dark stroke, soft shadow, balanced two-line wrap, max 84% width, trailing
  punctuation stripped), `captionY: .643` (≈ 84% down the band).
- **Look**: `"look": "maxim"` (preset `ps2out`, section 3). **Audio**: `"audio": "ps2cutscene"` selects the audio profile in
  engine/audio_profiles.py (built separately: voice preset, pacing, an original lo-fi bed under the read, ducking,
  loudness; docs/research/maxim-audio.md); the director sets no voice or music of its own, so the profile fills them.
  `director.style` is `"ps2-cutscene"`.
- **Writer**: Claude when a key works, else the local model (the met-me selection), prompts
  `engine/director/prompts/story/ps2cutscene_{system,script}.txt`; built-in scripts `crypto` and `marathon` need no model.
- **Content rules**: met-me's — invented people only, no brands, the X is a job / hobby / school / phase and never an
  ethnicity, religion, nationality, gender, sexuality or disability, and no line may joke about those.

## 3. The look: what the PS2 did and what 46m does

Sources: PCSX2 source (GS dither matrix and 5:5:5 truncation in tfx_fs.glsl), ps2tek (per-vertex fog), GPU Gems ch. 23
(DOF by blending blurred copies), the de-flicker filter as described in Nintendo's patent US6999100B1 (the PS2's own
flicker filter is undocumented: an assumption), NTSC YIQ bandwidths (Cathode-Retro's write-up), a public look guide.

| PS2 / CRT behaviour | 46m `ps2out` post chain |
|---|---|
| ~640x448 frame buffer, bilinear output scaling | internal render at 1/1.6875 of the frame (640x1138 for a vertical frame; 640x480 inside the 4:3 band), bilinear upscale |
| Gouraud (per-vertex) lighting, 256-px textures | 46k's retro material path (unchanged) |
| interlace de-flicker (vertical [1/4 1/2 1/4]) | the same 3-tap vertical filter |
| 16-bit colour, 4x4 ordered dither, `&0xF8` | the GS matrix (offset +4) then 5-bit truncation per channel |
| composite video: luma ~4.2 MHz, I ~1.3, Q ~0.4 MHz | YIQ split, horizontal Gaussians Y σ.6, I σ1.8, Q σ3.4 px, +0.42 luma peaking |
| "cutscene" bloom on windows and highlights | quarter-res threshold (.78) bloom, strength .2 |
| depth of field in cutscenes | 3x3 tent of the quarter-res copy mixed in by distance behind the focus subject |
| colour grade of the reference | exposure 1.22, saturation 1.3, gamma .9, lift .02, a slight cool balance |

Everything is a pure function of the frame (no feedback, random or clock), so renders are deterministic. Other looks are
untouched: the chain only runs for a world whose look carries `ps2out`.

## 4. What a non-AI renderer still can't match (honest list)

- **Faces and hair**: the references' characters are generated images with painterly, high-detail faces and soft hair; the
  Rocketbox avatars (2020-era game assets) are plainer, their hair is card-based, and their lip sync is visemes on a
  mesh, not a generated face.
- **Wardrobe**: the hero's outfit comes from a fixed set of 12 avatars; no custom printed shirts or accessories.
- **Set dressing**: the car cabin is built from bevelled boxes, cylinders and one curved headliner with procedural
  leather / wood / starlight textures (no maker's marks by design); it now reads as a saloon's back seat, but it is still
  cleaner and simpler than the references' dense, photo-sourced detail (no stitching relief, no reflections in the glass
  or chrome, no seat belts).
- **Gestures**: there is no hand-to-chest clip in the free animation library, so the closer has no hand-on-heart beat;
  the "present" gesture in the two-shot swings the arm wide rather than the reference's small hand turn.
- **Motion**: seated gestures come from a small mocap library (talk, shrug, present, nod, laugh) blended on the upper body;
  the references' generated video has continuous, organic micro-motion and expressive hands.
- **Light**: the studio's lighting is a key + hemisphere + fill rig with shadow maps; there is no global illumination, so
  interiors are flatter than the references' baked-looking light.
- **Caption font**: Helvetica Neue / Arial from the system; the reference's exact face may differ.
- **The real-world endings** (merch cards, photo ads) are not part of the format and are not reproduced.

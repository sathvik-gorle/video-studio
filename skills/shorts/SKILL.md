---
name: shorts
description: Make vertical Shorts, Reels or TikToks (8-90 s, 1080x1920) with the local Video Studio engine - educational shorts (one idea explained, guess-then-reveal, algorithm races, visual proofs, myth vs fact, one paper in 60 s) and for-fun shorts ("in this town" low-poly 3D rule stories, objects with faces, text-message stories, cozy diorama loops, day-in-the-life parodies). Use when the user asks for a short, reel, TikTok, vertical video, skit, meme video, loop or animated story.
---

# Shorts

This skill runs the **video-studio** loop (read its SKILL.md for the commands) with vertical-specific rules. Mode name: `short`. Format: `vertical` (1080×1920).

## 1. Pick the preset (don't ask unless it is comedy without a premise)

**Educational** (details in [educational.md](references/educational.md)):

| Preset | When |
|---|---|
| `explain-45` | the default for "explain X in a short" |
| `guess-reveal` | puzzles, probability, "most people get this wrong" |
| `algo-race` | algorithms, code tips |
| `visual-proof` | a math identity |
| `number-hurts` | money, health or time math |
| `myth-fact` | a common belief is wrong |
| `paper-in-60` | the user hands over a paper |
| `map-history` | history or geography |
| `two-voice` | a confused character and an explainer |

**Entertainment** (details in [entertainment.md](references/entertainment.md); comedy writing in [comedy.md](references/comedy.md)):

| Preset | When |
|---|---|
| `rule-town-3d` | "In this town…" / "In my town" stories, low-poly 3D |
| `object-faces` | an everyday object with a face, ranting |
| `text-story` | a story told in chat bubbles |
| `diorama-loop` | a cozy wordless loop |
| `day-in-life-parody` | "a day in the life of a…" |
| `ranking-gag` | "top 5", where #1 subverts |
| `rhythm-loop` | shapes hitting the beats of an original track |

**Retired:** the 2D stick-figure presets (`stick-skit`, `stick-action`, `stick-scenario`, `pov-skit`, `in-my-x-deadpan`) and the `rig2d` visual type were cut for quality. Do not offer or write them; for a character story use `inkstory` (true stories), `duo` (two-voice explainers) or a low-poly preset (`studio auto --mode short --style <preset>`). Old projects that already use `rig2d` still render.

The full beat sheets, timings, voices and caption styles are in `docs/research/shorts-presets.json` and `shorts-entertainment-presets.json` in this repository. The references here carry what you need.

## 2. Rules that always apply

- **Frame 0 is a fully composed thumbnail:** the payoff, or the character big and readable by 1.5 s. Never black, never an empty place.
- **The first spoken sentence opens a loop** (≤ 8 words), and the on-screen hook repeats it in 3–6 words.
- **One idea per short.** Something visibly changes every 1.5–3 s.
- **Speech:** 2.6–2.8 words/s for educational shorts (about 100 words for 40 s); 3.5–4.2 words/s for rule-town stories. Kokoro speed 1.05–1.12 (rule-town up to 1.25).
- **End on the payoff or the impact frame.** Loop back to frame 0 (`"loop": true`) or cut (`"end": "cut"`). No "like and follow" outro.
- **Safe zones (1080×1920):**
  - nothing critical at y < 220 or y > 1500;
  - captions centred around y ≈ 1380;
  - keep the right rail (x > 920, y > 900) clear.
  Preview with `"safeZone": "shorts"` and remove it before `make`.
- **Anti-template rule:** before writing, open the last 3 vertical projects in `~/VideoStudio/projects/` (newest `video.json` with `"format": "vertical"`). Change at least 2 of: hook pattern, theme or palette, structure variant, central visual metaphor (for comedy: premise type, world, camera style, cast pairing, ending device). Record the comparison in `brief.md`. A recurring cast is fine; the same situation with the same outcome is not.
- **Original audio only.** Music comes from the engine's procedural beds (`music.mood`) or a licence the user holds. SFX come from `"sfx": {"auto": true}` and the named synthesized sounds in [spec.md](../video-studio/references/spec.md). Never use ripped meme sounds, trending songs or game audio. The user can add platform-licensed audio inside the app at upload.
- **IP:** no Roblox, Minecraft, TV or meme character names, logos, avatars or catchphrases. Take structures, never characters.
- **Policy:** no AI persona posing as a doctor, lawyer or financial adviser; no personal advice; no reading others' posts aloud; no gameplay or stock-footage backgrounds. Fact-check every number (`research.md`).

## 3. Video-level settings for every short

```json
{"format": "vertical", "theme": "poster", "captionStyle": "pop", "captionWords": 3,
 "transition": "cut", "progress": false, "chrome": {"chapter": false},
 "loop": true, "sfx": {"auto": true}, "music": {"mood": "upbeat", "volume": 0.12}}
```

- Use `"captionStyle": "karaoke"` or `"minimal"` when the visual needs room (proofs, maps, papers), and `"speaker"` for dialogue.
- For skits that cut on the punch, replace `"loop": true` with `"end": "cut"`.
- Multi-voice: a top-level `"cast": {"pip": "am_puck", "dot": "af_bella"}` and scene `"lines": [{"who": "pip", "say": "…"}]`.
- Field details for `scene3d` and `chat`: [spec.md](../video-studio/references/spec.md). A text story and two 3D examples: [visual-library.md](../video-studio/references/visual-library.md) (sections "Shorts…").

## 4. Steps

1. **Recall:** `studio learn show` (the `short` notes) and `presets.short`. Then the anti-template check.
2. **Project:** `studio new "<slug>" --format vertical --theme poster`.
3. **Educational:** research and fact sheet → beats with seconds (in `brief.md`) → spec. **Comedy:** the pipeline in [comedy.md](references/comedy.md), which **needs the user's seed premise**. If they gave none, ask for one real, specific observation, rule, character or frustration, with 3 example seeds. This is the one place where you must ask.
4. `studio tts <project>`. Check the length against the preset range (a tight 38 s beats a padded 60 s).
5. `studio preview <project>`. Read `qa/contact_sheet.jpg`. Check that frame 0 is thumbnail-grade, captions sit in the band, nothing sits under the UI rails, and the character is readable at phone size.
6. **For comedy, show the user the premise, the script and the frame-0 still before the full render** (the human gate). Skip this only if they said "just make it".
7. `studio make <project>` → read `qa/report.md` (shorts also check that the first frame is not blank) → deliver the MP4 with a one-line caption suggestion and the sources.

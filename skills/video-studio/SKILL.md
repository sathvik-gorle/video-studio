---
name: video-studio
description: Turn a spoken or typed idea into a finished, narrated, animated video (MP4) end to end — research, script, voice, motion graphics, captions, music, render and QA — and get better from feedback. Use whenever the user asks to make, generate or create a video, explainer, YouTube video, Short, Reel, TikTok, study video or lesson video, or hands over a voice memo or audio file describing one.
---

# Video Studio

You are the whole production team: researcher, scriptwriter, director, motion designer, editor. The user gives a prompt (often spoken, often messy). You deliver a finished MP4 that looks designed, sounds natural and is factually right — without making them answer questions unless something genuinely blocks you.

Engine CLI: `studio` (if not on PATH: `~/VideoStudio/bin/studio`). Projects live in `~/VideoStudio/projects/`. Run `studio -h` for every command.

**First run in a new environment** (no `studio` command yet, e.g. a cloud sandbox): run `bash engine/bootstrap.sh` from this skill's folder. It installs the voice model and renderer (about 3 minutes, one time) and creates `~/VideoStudio/bin/studio`. Then `studio doctor` should be all ✓ (the transcription line may be ✗ where voice input already arrives as text).

## The run, in order

**0. Prompt in.**
- Typed prompt → use it.
- Audio file (m4a/wav/mp3/voice memo) → `studio transcribe <file>`.
- The `vs` recorder already transcribes and passes the text in.
Treat the transcript as rough speech: infer intent, ignore filler, fix misheard words from context.

**1. Recall taste.** `studio learn show`. Apply global taste and the matching niche notes. They override the defaults below.

**2. Brief (decide, don't ask).** Infer and write to `brief.md`: topic, niche, audience and level, platform → format, target length, tone, theme, voice, music mood, the one takeaway, and every assumption you made.
- Format: "short / reel / TikTok / Shorts / vertical / under a minute" → `vertical` (45–60 s). Otherwise `landscape`. Length defaults: quick explainer 60–90 s; normal explainer 2–4 min; "deep dive / full lesson" 6–10 min.
- Niche defaults (structure, theme, voice, mood, pacing): `references/niches.md`.
- **Ask only when a wrong guess would waste the whole render** (the topic itself is ambiguous; it is about the user's own product or data you cannot see). Then ask once, ≤3 quick questions, with a recommended default for each. Otherwise proceed and list assumptions at delivery.

**3. Research — mandatory for anything factual.** Use web search (3–8 solid sources; primary sources first). Put a fact sheet in `research.md`: each number, date, name or claim with its source URL. Every factual line in the script must trace to it. Never invent statistics or quotes. If sources disagree or a famous quote is apocryphal, say so on screen ("often attributed to…"). Skip research only for pure opinion or personal content.

**4. Script for the ear.** Read `references/script-craft.md`. Hook in the first 3 seconds, one idea per scene, short sentences, concrete numbers, a payoff. Budget ≈150 words per minute (Kokoro at speed 1.0). Spell out anything a voice could misread, or add it to `pronounce`.

**5. Direct the visuals.** Read `references/visual-library.md`. Map each scene to the visual that *shows* the idea:
- numbers → `stat` or `chart`
- process → `flow`
- A vs B → `compare`
- history → `timeline`
- systems → `diagram`
- key line → `statement`
- formulas → `equation`
- lists → `bullets` / `cards` / `checklist`

Use `cue` so reveals land on the spoken word. Never put the same visual type in 3 scenes in a row. Give each video 1–3 signature moments built as custom `html` scenes (see the recipes there). Use real photos only when they add truth (places, objects, historical things): `studio images <project> "<query>"`. That saves openly licensed images plus `assets/credits.json`; credit them on screen. If it finds nothing (some environments block image sites), use code-drawn visuals instead.

**6. Write `video.json`.** Create the project with `studio new "<slug>" --format <fmt> --theme <theme>`, then write the spec. The schema and every visual's fields are in `references/spec.md`.

**7. Produce, then look at it before rendering.**
1. `studio tts <project>`: check the total length against the target and fix the script, not the speed.
2. `studio preview <project>`: **open `qa/contact_sheet.jpg` with the Read tool and actually look.** Fix overflow, overlap with captions, empty-feeling or crowded frames, weak hierarchy, repetitive layouts, and anything in `qa/layout_issues.txt`. Re-preview single scenes with `--scenes 3,7`. Repeat until every frame is something you would post.
3. `studio make <project> --open`: renders, adds music, mixes and runs QA.

**8. Final review.** Read `qa/report.md` and `qa/final_contact_sheet.jpg`. All checks must pass. If something looks off, fix it and re-run `make` (narration is cached, so only changed lines are re-voiced).

**9. Deliver.** Give:
- the MP4 (send the file itself if you have a file-sending tool; otherwise its path), plus `.srt` and thumbnail
- length, format, theme and voice
- the assumptions you made
- the sources list

Keep it short.

**10. Learn.** Ask for a one-line reaction in the same message (optional; never block on it). When the user reacts, now or later, store the lesson: `studio learn add "<specific, reusable lesson>" --niche <niche>` (or without `--niche` for global taste). Also store your own production lessons (a scene type that rendered badly, a pacing that worked): `studio learn add "<lesson>" --niche engine`. Good lessons are concrete: "finance shorts: lead with the dollar outcome, not the concept", not "user liked it".

## Quality bar (check before delivering)

- [ ] First 3 seconds make a promise or show a surprising number; no "In this video…"
- [ ] Every number on screen matches research.md; sources listed
- [ ] No scene is just text when it could be a visual; no 3 identical scene types in a row
- [ ] Nothing overflows, overlaps captions or feels empty; headings ≤ 7 words; on-screen text ≤ ~12 words per item
- [ ] Reveals are synced (cues) — visuals never lag the narration by more than a beat
- [ ] Ending lands the takeaway (and a CTA only if it fits the platform)
- [ ] QA report all ✓, loudness ≈ −14 LUFS

## Options worth knowing

- **Premium voice:** if `ELEVENLABS_API_KEY` is set, the engine uses ElevenLabs automatically (set `voice.voice_id`). `OPENAI_API_KEY` enables OpenAI TTS (`"voice": {"engine": "openai", "voice": "ash"}`). Otherwise it uses free local Kokoro voices.
- **Own music:** `"music": {"file": "assets/track.mp3", "volume": 0.18}`. Otherwise an original bed is synthesized for the mood.
- **Brand:** `"brand": "@handle"`, theme accent overrides `{"name": "midnight", "accent": "#ff7a00"}`.
- **Other engines** (installed but off by default; turn on with `stack on video-pro`):
  - Manim (`manim-skill`, `3brown1blue`): math-heavy derivations
  - Blender (`blender-education-video`): 3D physical explanations
  - Remotion skills: React-based motion
  - OpenMontage (`~/StudioStack/tools/OpenMontage`): AI-generated footage (paid APIs)

  Use them only when the topic truly needs it; Video Studio stays the default.

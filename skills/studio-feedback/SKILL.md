---
name: studio-feedback
description: Turn the user's reaction to a Video Studio video ("too fast", "loved the quiz pauses", "scene 4 is ugly", "make the hook punchier", a star rating) into stored, reusable lessons with `studio learn` or `studio feedback`, and revise the current video when they ask for changes. Lessons are read by Claude and by the local director before every future video. Use whenever the user comments on, rates, critiques or asks to change a video made with the studio, or says "remember that", "from now on" or "always" about videos.
---

# Feedback and learning

The two directors share one memory: `studio learn` notes, stored in `~/VideoStudio/learnings.md`, plus `~/VideoStudio/prefs.json` presets, which the Studio app writes. Claude reads them in step 1 of every video, and the local director (`studio auto`) reads them before every run. A lesson stored here therefore changes both.

## 1. Split the reaction

Every reaction can contain two things. Handle both.

- **A lesson for the future:** a reusable preference. Store it.
- **A change to this video:** a specific edit. Revise it.

## 2. Store lessons

Run `studio learn add "<note>" [--niche <scope>]`.

| The lesson applies to… | `--niche` |
|---|---|
| every video ("never use music", "I like the slate theme") | (none: global taste) |
| class reviews | `lecture` |
| paper explainers | `paper` |
| slide walkthroughs | `slides` |
| topic explainers | `explainer` |
| Shorts, Reels and skits | `short` |
| engine behaviour you learned (a visual that renders badly, a working workaround) | `engine` |

**Good lessons are concrete, reusable and testable:**
- "class reviews: hold code scenes ≥ 12 s and pause 1 s after each traced line"
- "paper explainers: show the original figure only after the rebuilt one"

These are *not* lessons: "user liked it", "make it better", a fact about one video only.

Rules:
- At most 1–3 lessons per reaction.
- Run `studio learn show` first. Don't duplicate a note; refine the old one instead, with `studio learn edit <id> "<new text>"` (ids come from `studio learn show --json`).
- If a new lesson contradicts an old one, the newer wins: edit or `studio learn rm <id>` the old note.
- **Persistent defaults** (theme, voice, speed, music, captions, minutes per mode) belong in `~/VideoStudio/prefs.json` (`defaults` and `presets.<mode>`). The Studio app edits them (`studio app`). If the user says "always use voice X", either tell them to set it in the app, or edit `prefs.json` yourself:
  - keep the existing keys;
  - change only the one they named;
  - validate it with `python3 -m json.tool ~/VideoStudio/prefs.json`.

**Alternative (local model distils):** `studio feedback <project> "<their words>" [--rating 1-5] --no-revise` stores lessons, after a duplicate check, and logs the reaction in `<project>/director/feedback.jsonl`. It uses the configured LLM (`--llm local|claude|openai|auto`). When you are in the conversation, distilling the lessons yourself is usually better; use `studio feedback` when the user asks for it or wants a log entry.

## 3. Revise this video

When you (Claude) are directing:
1. Open `video.json` and the affected `chapters/NN.json`. Find the scenes by number, by quoted words or by `id`. `qa/contact_sheet.jpg` and the per-chapter sheets show the scene numbers.
2. Edit only those scenes, or the video-level field (`voice.speed`, `theme`, `music`).
3. `studio preview <project> --scenes <n,…>` (or `--chapters N`). Read the new stills.
4. `studio make <project>`. Unchanged narration and render units come from cache.
5. Deliver the new file and say what changed.

**Local alternative:** `studio revise <project> "<change request>" [--llm local] [--no-render]` lets the local director rewrite only the affected scenes and re-render. `studio feedback <project> "<text>"` without `--no-revise` stores lessons *and* revises when the text asks for a change.

## 4. Close the loop

- Confirm in one line what you stored ("Saved for class reviews: …") and what you changed.
- At the start of the next video, the recall step (`studio learn show`) applies the lesson. Mention it when it shaped a decision.

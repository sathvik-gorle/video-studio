# Entertainment short presets

Distilled from `docs/research/shorts-entertainment.md` and `shorts-entertainment-presets.json`. Times are seconds.

**The story decides.** Production protects a good premise but never rescues a weak one. Always run the comedy pipeline ([comedy.md](comedy.md)) first.

| Preset | Length | Beats | Engine | Voice | Captions |
|---|---|---|---|---|---|
| `rule-town-3d` | 45–90 | rule 0–3 · how it works (with a number) 3–9 · stakes 9–15 · except me + a planted person or detail 15–21 · 3 failed tries 21–45 · big moment 45–58 · twist that flips line 1 58–66 · tag 66–70 | `scene3d` town | am_puck 1.25 (3.5–4.2 words/s) | pop |
| `in-my-x-deadpan` | 25–40 | rule 0–3 · example 1 3–9 · example 2, bigger, 9–16 · example 3, absurd, 16–24 · turn 24–30 · tag 30–33 | `rig2d` flat or bean | am_michael 1.0, flat (the flatness is the joke) | karaoke |
| `stick-skit` | 12–25 | setup 0–3 · escalate 3–7 · escalate 7–12 · turn 12–15 · reaction + tag 15–18 | `rig2d` stick, 2 characters | am_puck 1.1 + af_bella 1.08 | speaker |
| `stick-action` | 15–25 | calm 0–2 · hit 2–3 · exchanges 3–15 · reversal 15–18 · finisher 18–20 · aftermath gag 20–23 | `rig2d` stick, no dialogue | none | none |
| `pov-skit` | 8–20 | POV text 0–2 · escalate 2–8 · turn 8–11 · hold 11–13 | `rig2d`, `text` card at the top | af_bella 1.1 or none | speaker |
| `object-faces` | 10–20 | reveal 0–1 · setup 1–4 · complaint 4–10 · escalation 10–13 · tag 13–15 | `rig2d` object styles (`toaster` `mug` `phone` `plant` `egg` …) | am_fenrir 1.05 (personality, not neutral) | pop |
| `text-story` | 20–45 | hook message 0–2 · exchanges 2–20 · typing pause 20–22 · twist 22–24 · tag 24–27 | `chat` | none, or two voices reading bubbles | none (bubbles are the text) |
| `diorama-loop` | 8–20 | establish 0–3 · micro-events 3–15 · return to frame 0 15–18 | `scene3d` room with `"diorama": true`, loop | none | none |
| `day-in-life-parody` | 30–50 | wake 0–4 · 4–6 timestamp vignettes 4–32 · night turn 32–38 · callback 38–42 | `rig2d` or `scene3d`, timestamp `sticker`s | bm_george 1.08, deadpan | karaoke |
| `ranking-gag` | 25–40 | title 0–2 · #5…#2 2–22 · pause 22–23 · #1 subverts 23–28 · tag 28–30 | `rank` plus `rig2d` cameos | am_fenrir 1.12 | pop |
| `rhythm-loop` | 10–20 | intro bar 0–2.5 · build 2.5–12 · drop + return 12–15 | `rig2d` or shapes, original music | none | none |

## 3D rule-town (`scene3d`)

- **Hook:** the hero big and readable by 1.5 s, with the rule visible on them (`"crowd": {"rule": "everyone carries a fish", "except": "Milo"}`).
- **Places:** few, revisited from new angles (`shots`). One colour world per place (`world`: seaside, meadow, terracotta, lilac, snow). Dusk or night with warm windows is welcome.
- **Shots:** about every 2 s; the camera moving most of the time. Let the planner pick framing (omit `shots`), or set them per beat:
  - a new place → `wide`;
  - body comedy → `full`;
  - the default → a `medium` two-shot;
  - the punchline → `close` with a snap (never twice in a row);
  - a named object → `insert`.
- **Hero:** one signature item. Personality lives in the default face; big expressions only at turning points.
- **Stickers** on key words (`"TUESDAY"`, `"1 HOUR LATER"`).
- **Plant 2 details early and pay them off in the twist.**
- **Setup:** `"transition": "cut"`, `"end": "cut"`, `"progress": false`, `"chrome": {"chapter": false}`, `"captionStyle": "pop"`, `"captionWords": 3`.
- **Loops (diorama):** `"loop": true` in the visual and at the top level, plus `"endTail": 0`, `"music": "none"`, `"captionStyle": "none"` and a fixed `"dur"`.

## 2D skits (`rig2d`)

- Use the robust verbs: `say` `enter` `exit` `walk_to` `turn` `react` `emote` `point` `wave` `shrug` `facepalm` `cheer` `nod` `jump` `fall` `get_up` `sit` `pick_up` `throw` `hit` `sticker`, plus the camera verbs `cut` `push_in` `pull_out`.
- **Comedy timing:**
  - a beat (0.3–0.6 s of reduced sound) before the punchline;
  - hold the reaction ≥ 1 s after it, then cut;
  - at most 3 snap zooms per short;
  - one sound per visible event.
  `"sfx": {"auto": true}` places the sounds and the punchline dip. Set `"punchline": "<word>"` if the last line isn't the punch.
- Split a skit into beats with `"continue": true`, so the set, cast and poses carry over and each beat can have its own `pause`.

## Text story (`chat`)

- An invented, neutral chat UI (never a cloned brand app).
- `from: "me"` lines are typed in the input bar.
- Add realistic typos and read-receipt timing jokes. Leave silence before the twist message.

## Low-effort signals to avoid

- flicker;
- sliding feet;
- the camera inside a wall;
- default idle loops;
- dancing extras;
- empty grey towns;
- 59% shock faces;
- busy effects.

## Checklist

- [ ] The premise came from the user (or their approved seed list).
- [ ] The character is readable by 1.5 s; the rule or premise is visible.
- [ ] Escalation really escalates; the twist is surprising but fair and pays off a planted detail.
- [ ] One visible change per sentence.
- [ ] Audio is all original or synthesized.
- [ ] No brands or meme characters.
- [ ] The anti-template comparison is written.
- [ ] The user saw the premise, script and frame 0 before the full render (unless they waived it).

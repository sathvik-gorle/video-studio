# Entertainment short presets

Distilled from `docs/research/shorts-entertainment.md` and `shorts-entertainment-presets.json`. Times are seconds.

**The story decides.** Production protects a good premise but never rescues a weak one. Always run the comedy pipeline ([comedy.md](comedy.md)) first.

| Preset | Length | Beats | Engine | Voice | Captions |
|---|---|---|---|---|---|
| `rule-town-3d` | 45–90 | rule 0–3 · how it works (with a number) 3–9 · stakes 9–15 · except me + a planted person or detail 15–21 · 3 failed tries 21–45 · big moment 45–58 · twist that flips line 1 58–66 · tag 66–70 | `scene3d` town | am_puck 1.25 (3.5–4.2 words/s) | pop |
| `object-faces` | 10–20 | reveal 0–1 · setup 1–4 · complaint 4–10 · escalation 10–13 · tag 13–15 | `scene3d`: a low-poly object with a big readable face | am_fenrir 1.05 (personality, not neutral) | pop |
| `text-story` | 20–45 | hook message 0–2 · exchanges 2–20 · typing pause 20–22 · twist 22–24 · tag 24–27 | `chat` | none, or two voices reading bubbles | none (bubbles are the text) |
| `diorama-loop` | 8–20 | establish 0–3 · micro-events 3–15 · return to frame 0 15–18 | `scene3d` room with `"diorama": true`, loop | none | none |
| `day-in-life-parody` | 30–50 | wake 0–4 · 4–6 timestamp vignettes 4–32 · night turn 32–38 · callback 38–42 | `scene3d`, timestamp `sticker`s | bm_george 1.08, deadpan | karaoke |
| `ranking-gag` | 25–40 | title 0–2 · #5…#2 2–22 · pause 22–23 · #1 subverts 23–28 · tag 28–30 | `rank` plus short `scene3d` cameos | am_fenrir 1.12 | pop |
| `rhythm-loop` | 10–20 | intro bar 0–2.5 · build 2.5–12 · drop + return 12–15 | shapes or `scene3d`, original music | none | none |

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

## Retired: 2D stick-figure skits (`rig2d`)

`in-my-x-deadpan`, `stick-skit`, `stick-action` and `pov-skit` (and the `rig2d` type they used) were cut for quality on 2026-12-07. Do not offer or write them. For a character comedy use a low-poly preset (`scene3d`); for a true story use `inkstory`. The comedy timing rules still hold for `scene3d`: a 0.3–0.6 s beat before the punchline, hold the reaction ≥ 1 s, then cut; at most 3 snap zooms per short; one sound per visible event.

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

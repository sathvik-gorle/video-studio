# Entertainment short presets

Distilled from `docs/research/shorts-entertainment.md` and `shorts-entertainment-presets.json`. Times are seconds.

**The story decides.** Production protects a good premise but never rescues a weak one. Always run the comedy pipeline ([comedy.md](comedy.md)) first.

The kept for-fun styles are the 16 low-poly presets (in `docs/research/lowpoly-presets.json`; pick them by id, e.g. `town-rule-story`, `cozy-diorama-loop`, `ps2-day-in-the-life`, `lowpoly-ranking`, `toy-storytime`) and the cutscene monologues `met-me` and `ps2-cutscene`. `text-story` was retired on 2026-12-08 (use `met-me`); the row below is kept for old projects:

| Preset | Length | Beats | Engine | Voice | Captions |
|---|---|---|---|---|---|
| `text-story` | 20–45 | hook message 0–2 · exchanges 2–20 · typing pause 20–22 · twist 22–24 · tag 24–27 | `chat` only: one full-screen conversation (`"frame": false`), every scene a `chat` scene, earlier messages carried over | af_heart 1.08 reads the story | none (bubbles are the text) |
| `ps2-cutscene` (alias `maxim`) | 20–28 | hook to camera 0–6 · wide two-shot, three second-person specifics 6–14 · close-up wistful twist + "Haha." 14–19 · closer "You met me at a very X time in my life" 19–25 | `scene3d`, look `maxim` (PS2 capture), one seated location (`car` or `lodge`), four held shots; `studio auto "<X>" --mode short --style maxim --premise "<X>"` | audio profile `ps2cutscene` | whole-phrase cards, `captionLook: "ps2"`, 4:3 band |

## Low-poly 3D stories (`scene3d`)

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

## Retired for quality (2026-12-07)

These presets are no longer offered by the app, `studio auto --style` or the director; `--style <id>` stops and names the replacement. Old projects still render.

- `rule-town-3d` → `town-rule-story`; `object-faces` → `toy-storytime`; `diorama-loop` and `rhythm-loop` → `cozy-diorama-loop`; `day-in-life-parody` → `ps2-day-in-the-life`; `ranking-gag` → `lowpoly-ranking`.

### 2D stick-figure skits (`rig2d`)

`in-my-x-deadpan`, `stick-skit`, `stick-action` and `pov-skit` (and the `rig2d` type they used) were cut for quality on 2026-12-07. Do not offer or write them. For a character comedy use a low-poly preset (`scene3d`); for a true story use `inkstory`. The comedy timing rules still hold for `scene3d`: a 0.3–0.6 s beat before the punchline, hold the reaction ≥ 1 s, then cut; at most 3 snap zooms per short; one sound per visible event.

## Text story (`chat`)

- **Chat only.** Every scene is the same full-screen conversation (`"frame": false`, same contact); no title, statement or outro cards. Each later scene repeats the earlier messages with `"at": -1` so the screen is never an empty chat, and the first message is on screen at frame 0. `studio auto --style text-story` enforces this after the director writes the spec.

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

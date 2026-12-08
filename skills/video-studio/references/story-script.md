# Story script schema (cartoon shorts: duo, inkstory, every low-poly preset)

One schema for every writer of a cartoon short: the local pipeline (`engine/director/story.py`) and Claude
(`agents/story-writer.md`). A short is written in five stages; each stage is a JSON file in `<project>/director/`.

| stage | file | what it holds |
|---|---|---|
| a. premise card | `premise.json` | `card` + every attempt and why it was rejected |
| b. beat sheet | `beats.json` | 5-8 beats, each with what CHANGES |
| c. shot script | `shots.json` | the shots + every catalog mapping that was applied |
| d. critic | `critic.json` | each draft's rule problems, critic problems, scores; which draft was picked |
| e. compile | `video.json` | the spec the renderer plays (built by the engine from `shots.json`) |

`readthrough.txt` is the plain-text read-through: shot number, what we see, who says what.

## a. Premise card

```json
{"title": "2-6 words that promise exactly what happens",
 "want": "one sentence: a named character wants a concrete thing",
 "obstacle": "one sentence: what stands in the way",
 "rule": "one sentence: the world's one absurd rule (comedy) or the one surprising true fact (factual styles)",
 "ending": "one sentence: follows from want + obstacle + rule; nothing new appears",
 "setting": "a set id from the catalog",
 "props": ["2-5 catalog props the rule needs on screen"],
 "cast": [{"name": "invented first name or role name", "kind": "catalog character kind", "role": "hero|support|host|sidekick", "voice": "optional Kokoro id"}]}
```

Rejected and regenerated (max 3 attempts) when a field is missing or vague, a field is more than one sentence, the
ending shares nothing with want/obstacle/rule, there is no named character, or a strict check says the ending does not follow.

## b. Beat sheet

```json
{"beats": [{"kind": "hook|setup|escalation|turn|payoff|button", "happens": "who does what to what", "changes": "what is different afterwards", "setup_for": "kind it pays off in"}]}
```

Order: hook, setup, escalation x2-3, turn, payoff, button. A beat whose `changes` is empty, "nothing", or the same as the
previous beat's is cut. 5-8 beats must remain.

## c. Shot script

```json
{"shots": [{
  "n": 1, "beat": 1, "set": "catalog set id", "transition": "cut|continue",
  "on_screen": [{"name": "cast name", "at": "a place in the set", "do": "catalog action", "to": "a character or a shown prop", "emote": "catalog emotion"}],
  "props": ["catalog prop names visible in this shot"],
  "camera": {"framing": "catalog framing", "move": "catalog move", "subject": "who or what the camera is on"},
  "line": {"who": "a name in on_screen, or narrator where the style has one", "say": "spoken words",
           "facts": ["F3"], "stance": "assert|myth|guess|question|reaction"},
  "text": "1-4 words on screen, or empty",
  "sees": "what the viewer sees, one plain sentence"}]}
```

`facts`/`stance` are required for the factual styles (duo, inkstory): every factual line cites the fact-sheet ids it uses.

Catalog values per style (the engine validates every value; unknown ones are mapped to the nearest real value or dropped,
and each mapping is listed in `shots.json` -> `catalog_mappings`):

* **duo**: one `studio` set; both characters on screen; actions = gestures `palms point count facepalm shrug think nod shake laugh wave cheer spin bounce talk react`;
  emotions `neutral skeptical shocked smug thinking laugh happy sad confused proud deadpan panic`; framing `close medium two`, move `static`;
  props = sidekick-screen icons `question exclaim check cross loading heart money idea`, anything else becomes a 1-2 word sticker. No narrator.
* **inkstory / low-poly**: sets, places, actions (`verbs`), emotions (`expr`), framings (`shot`), moves (`camera`) and props come from
  `engine/runtime/catalog.json` scene3d (see `visual-library.md`); `python -c "from director import story; print(story.Catalog('inkstory').menu())"` prints them.
  A narrator may speak.

## d. Deterministic checks (code: `story.check_premise`, `check_beats`, `check_shots`)

| code | rule |
|---|---|
| `set` | the shot's set exists in the catalog |
| `action` | at least one character on screen does a catalog action |
| `speaker` | the speaker is on screen (or is the narrator where the style has one) |
| `prop_intro` | an action aimed at a prop only after that prop was shown |
| `visible` | a drawable thing the line names is in the shot's props, cast or set |
| `too_long` | a line longer than ~7.5 s is split into two shots |
| `static` | a shot over ~4 s changes action, camera or text inside it (two actions, a camera move or text) |
| `teleport` | the set changes only on a `cut` |
| `repeat` | no line restates the previous one (or repeats any earlier line) |
| `pronoun` | no line opens with he/she/they/it before anyone was named |
| `payoff` | the payoff/button refers to something the hook/setup established |
| `hook_match` | the title's words happen on screen |
| `beat_cover` | every beat has a shot |
| `sees` | every shot says what the viewer sees |
| `hook` | the first line passes the hook rule (<= 12 words; question, bet, wrong guess or surprising claim; no "watch…") |
| `length` | total words within 85-118 % of the target (measured speaking rates, `director/length.py`) |

The critic (a separate model call) adds per-shot problems and scores `sense continuity payoff hook_match visual` + a style axis.
Only failing shots are rewritten; at most 2 rounds; the best-scoring draft is kept (score = 10 x mean critic score - 6 per rule
problem - 3 per critic problem). Factual styles then pass the fact gate (`director/facts.py`): lines verified against the
fact sheet, rewritten or cut, else the short is refused.

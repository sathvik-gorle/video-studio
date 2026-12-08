# Story script schema (cartoon shorts: duo, inkstory, every low-poly preset)

One schema for every writer of a cartoon short. A short is written in five stages; each stage is a JSON file in
`<project>/director/`. There are three writers:

* **Claude writer (API)**: `engine/director/claude_writer.py`, used by `story.py` when a key works. It gets the house
  guide `engine/director/prompts/story/claude_guide.txt` (comedy, logic, per-shot directing, content rules), the style's
  KIT (`Catalog.kit_text()`) and the stage prompt `claude_<stage>.txt`, and answers with the rich fields below
  (structured outputs; the guide + kit are prompt-cached).
* **Local writer**: the local models via `writers.Roles` with the shorter `<stage>.txt` prompts (the same schema; the
  rich fields are optional).
* **Claude in this session**: the `story-writer` agent (`agents/story-writer.md`) writes the same files by hand, then
  `python -m director.story check|compile` validates and compiles them exactly like the API path.

Writer choice: `--writer claude|local|auto` (story.py; `STUDIO_WRITER`; prefs `writer.mode`). `auto` (default) = Claude for
the comedy styles (every low-poly preset, duo, inkstory) when a key works, else local; `mathshort` always stays local.
When Claude is unavailable (no key, 401, timeout, overload, the monthly budget or the per-run token cap) the run prints
`Claude writer unavailable (<reason>), using local model` once and continues locally. Key: env `ANTHROPIC_API_KEY`, else
`~/VideoStudio/secrets/anthropic_api_key` (mode 600; refused if others can read it). Save one without it entering
shell history: `cd engine && ~/VideoStudio/.venv/bin/python -m director.claude_writer --set-key` (hidden prompt; or
`--set-key --from-clipboard`); `--check [--ping]` reports key found / model / month spend, never the key. prefs.json
`"writer": {"mode", "model", "critic_model", "effort", "monthly_budget_usd" (default 40), "run_token_cap"}`; spend is
kept in `~/VideoStudio/state/writer_usage.json`.

| stage | file | what it holds |
|---|---|---|
| a. premise card | `premise.json` | `card` + every attempt and why it was rejected |
| b. beat sheet | `beats.json` | 5-8 beats, each with what CHANGES |
| c. shot script | `shots.json` | the shots + every catalog mapping that was applied |
| d. critic | `critic.json` | each draft's rule problems, critic problems, scores; which draft was picked |
| e. compile | `video.json` | the spec the renderer plays (built by the engine from `shots.json`) |

`readthrough.txt` is the plain-text read-through: shot number, start time, what we see, who says what (and how), the
text card, the sound and the music duck.

## a. Premise card

```json
{"game": "the one comic game in one sentence (Claude / agent writers; found first)",
 "title": "2-6 words that promise exactly what happens",
 "want": "one sentence: a named character wants a concrete thing",
 "obstacle": "one sentence: what stands in the way",
 "rule": "one sentence: the world's one absurd rule (comedy) or the one surprising true fact (factual styles)",
 "ending": "one sentence: follows from want + obstacle + rule; nothing new appears",
 "setting": "a set id from the catalog",
 "props": ["2-5 catalog props/items the rule needs on screen; each keeps this one name for the whole short"],
 "crowd_rule": "low-poly presets with a crowd: what every extra does to SHOW the rule (stop mid-word, carry a fish)",
 "cast": [{"name": "invented first name or role name", "kind": "catalog character kind", "role": "hero|support|host|sidekick", "voice": "optional Kokoro id"}]}
```

Rejected and regenerated (max 3 attempts) when a field is missing or vague, a field is more than one sentence, the
ending shares nothing with want/obstacle/rule, there is no named character, or a strict check says the ending does not follow.

## b. Beat sheet

```json
{"beats": [{"kind": "hook|setup|escalation|turn|payoff|button", "happens": "who does what to what", "changes": "what is different afterwards",
            "joke": "how this beat plays the game (rich)", "setup_for": "kind it pays off in", "seconds": 4.5}]}
```

Order: hook, setup, escalation x2-3, turn, payoff, button. A beat whose `changes` is empty, "nothing", or the same as the
previous beat's is cut. 5-8 beats must remain.

## c. Shot script

```json
{"shots": [{
  "n": 1, "beat": 1, "set": "catalog set id", "transition": "cut|continue",
  "on_screen": [{"name": "cast name", "at": "a place in the set", "do": "catalog action", "to": "a character or a shown prop",
                 "item": "kit item held or used", "emote": "catalog emotion"}],
  "props": ["catalog prop names visible in this shot"],
  "camera": {"framing": "catalog framing", "move": "catalog move", "subject": "who or what the camera is on",
             "intent": "establishing|two_shot|close_up|reaction|over_shoulder|insert|tracking"},
  "line": {"who": "a name in on_screen, or narrator where the style has one", "say": "spoken words", "emote": "delivery (kit emotion)",
           "facts": ["F3"], "stance": "assert|myth|guess|question|reaction"},
  "text": "1-4 words on screen, or empty",
  "text_kind": "sticker | a HUD kind the kit lists (location, objective, dialogue, mission…)",
  "sfx": "a kit sound name or empty", "duck": false, "secs": 2.4,
  "sees": "what the viewer sees, one plain sentence"}]}
```

The fields after `text` (`item`, `intent`, line `emote`, `text_kind`, `sfx`, `duck`, `secs`) are the rich fields: Claude and
the agent always write them; the local writer may leave them out. Compile uses them: a character whose `at` changes inside
a set gets a visible walk (only to places stage3d can stage); an `item` is acted on and nobody re-shows a held item; a
`text_kind` HUD kind becomes a HUD card, else a sticker; `sfx` lands on the shot; `duck` dips the music under that line
(`apply_story_extras` -> scene `musicVolume`); a silent shot's action rides on the previous line.

`facts`/`stance` are required for the factual styles (duo, inkstory): every factual line cites the fact-sheet ids it uses.

Catalog values per style (the engine validates every value; unknown ones are mapped to the nearest real value or dropped,
and each mapping is listed in `shots.json` -> `catalog_mappings`):

* **duo**: one `studio` set; both characters on screen; actions = gestures `palms point count facepalm shrug think nod shake laugh wave cheer spin bounce talk react`;
  emotions `neutral skeptical shocked smug thinking laugh happy sad confused proud deadpan panic`; framing `close medium two`, move `static`;
  props = sidekick-screen icons `question exclaim check cross loading heart money idea`, anything else becomes a 1-2 word sticker. No narrator.
* **inkstory / low-poly**: sets, places, actions (`verbs`), emotions (`expr`), framings (`shot`), moves (`camera`) and props come from
  `engine/runtime/catalog.json` scene3d (see `visual-library.md`); `python -m director.story kit <style>` prints the full kit
  (with items, HUD kinds, sounds, the crowd rule and the narrator rule) after the house guide. A narrator may speak, in the
  third person only.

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
| `repeat` | no line restates the previous one (or repeats any earlier line); a payoff/button callback of line 1 is allowed |
| `verbatim` | a callback changes at least one word (stage3d drops a line that repeats an earlier one verbatim) |
| `narrator_person` | the narrator never says I/me/my/we/us: a first-person line belongs to the hero, on screen |
| `object_swap` | the card's object keeps one name (a pizza never turns into a sandwich in a line) |
| `pronoun` | no line opens with he/she/they/it before anyone was named |
| `payoff` | the payoff/button refers to something the hook/setup established |
| `hook_match` | the title's words happen on screen |
| `beat_cover` | every beat has a shot |
| `sees` | every shot says what the viewer sees |
| `hook` | the first line passes the hook rule (<= 12 words; question, bet, wrong guess or surprising claim; no "watch…") |
| `length` | total words within 85-118 % of the target (measured speaking rates, `director/length.py`) |

Kit validation (`normalize_shots`): every set, place, character, verb, emotion, framing, move, intent, item, prop, HUD kind
and sound is mapped to the nearest kit value or dropped (an unknown set is repaired to the previous shot's set); each
change is listed in `shots.json` -> `catalog_mappings` and in the `kit:` section of `director.story check`.

The critic (a separate model call; Claude runs a logic pass, a comedy pass and a content pass) adds per-shot problems and scores `sense continuity payoff hook_match visual` + a style axis.
Only failing shots are rewritten; at most 2 rounds; the best-scoring draft is kept (score = 10 x mean critic score - 6 per rule
problem - 3 per critic problem). Factual styles then pass the fact gate (`director/facts.py`): lines verified against the
fact sheet, rewritten or cut, else the short is refused.

## e. Files -> video (CLI, used by the agent and for hand fixes)

```bash
cd engine
~/VideoStudio/.venv/bin/python -m director.story kit STYLE                                   # guide + kit + format notes
~/VideoStudio/.venv/bin/python -m director.story check PROJECT --style STYLE --seconds 40    # every check, kit mappings, words vs target
~/VideoStudio/.venv/bin/python -m director.story compile PROJECT --style STYLE --seconds 40  # video.json, script.json, motion.json, readthrough.txt
```

`compile` does not run the fact gate (duo and inkstory print a note): check every factual line against `facts.json` yourself.

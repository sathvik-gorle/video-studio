"""met-me director: "You met me at a very <X> time in my life." as a realistic game-cutscene short.

A deadpan protagonist talks to camera in a cutscene-look world (engine/runtime/src/46h-cutscene.js rig + look, 46i sets);
each line of the monologue cuts away to the thing he describes; speaker medium shots alternate with those cutaways; the
final line returns to him with a slow push-in while an original wistful sting starts (engine/music_sting.py).

Script (a dict; DEMOS below are complete examples):
  x          the <X> in the closing line ("Wharton", "pre-med"): a school, job, phase or hobby. Never an ethnicity,
             religion, nationality, gender or disability, never a brand.
  title      optional
  me         the protagonist: {"name", "outfit", "hair", "skin" 0-5, "glasses", "hat", "sex", "beard", "holds"}
  people     {"Name": {...same keys...}}: invented first names only
  home       {"set": set kind, "at": place, "time": "day"|"dusk"|"night", "cast": [names placed in the home set]}
  lines      [{"say": "...", optional: "set", "time", "cast" [names], "places" {name: place}, "subject", "shot"
               ("wide"|"full"|"medium"|"close"|"insert"|"over_shoulder"), "camera", "cue" (word where the cutaway starts
               after a speaker beat), "actions" [{"who","do","to","cue"|"time","dur"}], "speaker": true (a speaker line,
               no cutaway), "beat": true|false (force / forbid the speaker beat before the cutaway)}]
  closer     optional; defaults to "You met me at a very <X> time in my life."

Compiles to the studio spec (scene3d, look "cinematic", 6:5 letterbox band in the vertical frame, cutscene captions,
voice preset "cutscene-monologue", music = assets/sting.wav written after `studio tts` from the real timing).

    python -m director.metme --demo wharton --out ~/VideoStudio/projects/met-me-wharton [--make]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent

LOOK = "cinematic"
LETTERBOX = "4:5"
CAPTION_Y = 0.76  # inside the lower part of the 4:5 picture band (picture 1350 px tall at y 285 of 1920)
SPEAKER_ANGLE = 30  # speaker shots at a three-quarter angle (alternating sides), never flat-on
SPEAKER_ZOOM = 1.75  # chest-up inside the taller 4:5 band (head about a sixth of the picture)
SPEAKER_HEIGHT = 2  # camera elevation in degrees: eye level, never looking down on him
CUT_HEIGHT = 4  # cutaways sit at eye level or a touch below the high angle, never a top-down view of a head
WIDE_HEIGHT = 24  # wides look across the room from a little above head height, not straight down onto the tops of heads
CUT_ZOOM = {"medium": 1.2, "close": 1.1}  # cutaway subjects fill the picture
VOICE_PRESET = "cutscene-monologue"
STING_FILE = "assets/sting.wav"

SETS = {  # the cutscene sets (46i) plus the 46c sets that read well under the cinematic look
    "mountain_house": ["table", "window", "fireplace", "couch", "kitchen", "door", "screen", "speaker spot"],
    "ski_slope": ["chairlift", "slope", "lodge", "ski rack", "trees"],
    "golf_course": ["cart", "tee", "green", "pond", "bunker", "clubhouse", "bench"],
    "frat_living": ["couch", "pong table", "kitchen", "desk", "speaker", "door"],
    "coffee_house": ["counter", "table", "window", "menu", "door"],
    "stone_quad": ["quad", "steps", "bench", "path"],
    "lecture": [], "trading_floor": [], "office": [],
}
OUTFITS = ["suit", "blazer", "quarterzip", "vest", "track", "ski", "polo", "oxford", "sweater", "hoodie", "tee", "dress"]
HAIRS = ["short", "side", "slick", "messy", "buzz", "curly", "long", "bob", "ponytail", "bun", "bald"]
SHOTS = ["wide", "full", "medium", "close", "insert", "over_shoulder", "address"]
CAMERAS = ["static", "push", "pull", "glide", "drift", "orbit", "handheld", "pan", "crane"]
DOS = {"sit", "walk", "stand", "pockets", "point", "shrug", "nod", "shake_head", "talk", "think", "laugh", "facepalm", "drink",
       "sip", "phone", "take_call", "read", "type", "laptop", "present", "pitch", "handshake", "high_five", "fist_bump",
       "check_watch", "palms", "count_fingers", "give", "look", "idle", "wave", "cheer", "clap", "stretch", "eat", "selfie",
       "chat", "still", "react", "shiver"}
PERSON_KEYS = {"at", "outfit", "hair", "skin", "glasses", "hat", "sex", "beard", "holds", "expression", "color", "pants", "hairColor"}

# content rules (prompts/story/metme_*.txt say the same to a writer model)
_PROTECTED = re.compile(
    r"\b(asian|black|white|brown|latin[oax]?|hispanic|arab|jewish|muslim|christian|catholic|hindu|sikh|buddhist|mormon|"
    r"atheist|religio\w*|ethnic\w*|race|racial|immigrant|foreign\w*|nationalit\w*|american|mexican|chinese|indian|"
    r"african|european|russian|korean|japanese|french|german|irish|italian|canadian|british|gay|lesbian|trans\w*|"
    r"queer|bisexual|straight|gender\w*|woman|women|female|male|girl|boy|feminine|masculine|disab\w*|autis\w*|"
    r"blind|deaf|wheelchair|retard\w*|crippl\w*|adhd|bipolar|schizo\w*|depress\w*|disorder)\b", re.I)
_BRANDS = re.compile(
    r"\b(google|apple|meta|facebook|instagram|tiktok|amazon|microsoft|netflix|tesla|nike|adidas|starbucks|mcdonald'?s|"
    r"goldman|morgan|mckinsey|bain|bcg|deloitte|jpmorgan|blackrock|citadel|uber|airbnb|spotify|openai|disney|coca[- ]?cola|"
    r"pepsi|patagonia|vineyard vines|lululemon|canada goose|red bull|chipotle|sweetgreen)\b", re.I)
_NAME = re.compile(r"^[A-Z][a-z]{1,13}$")


def _txt(x, n=240):
    return re.sub(r"\s+", " ", str(x or "")).strip()[:n]


def check_x(x):
    """'' if the X is allowed, else the reason."""
    x = _txt(x, 60)
    if not x:
        return "the X is empty"
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9 '&.-]{0,40}$", x):
        return "the X must be a short plain phrase"
    if _PROTECTED.search(x):
        return "the X can't be an ethnicity, religion, nationality, gender, sexuality or disability"
    if _BRANDS.search(x):
        return "the X can't be a brand or company"
    return ""


def check_text(s):
    """content check for one spoken line or on-screen text: '' or the reason."""
    if _BRANDS.search(s or ""):
        return f"brand name in {s!r}"
    if _PROTECTED.search(s or ""):
        return f"protected-category word in {s!r} (no jokes about ethnicity, religion, nationality, gender or disability)"
    return ""


def _person(name, d, role):
    o = {"name": name, "role": role}
    for k, v in (d or {}).items():
        if k in PERSON_KEYS and v is not None and v != "":
            o[k] = v if not isinstance(v, str) else _txt(v, 24)
    if o.get("outfit") and o["outfit"] not in OUTFITS:
        o["outfit"] = "quarterzip"
    if o.get("hair") and o["hair"] not in HAIRS:
        o["hair"] = "short"
    if isinstance(o.get("skin"), (int, float)):
        o["skin"] = max(0, min(5, int(o["skin"])))
    o.setdefault("expression", "deadpan")
    return o


def validate(script):
    """Normalised copy of the script, or ValueError with every problem found."""
    errs = []
    S = json.loads(json.dumps(script))
    S["x"] = _txt(S.get("x"), 40)
    why = check_x(S["x"])
    if why:
        errs.append(why)
    me = S.get("me") or {}
    if not _NAME.match(str(me.get("name", ""))):
        errs.append("me.name must be one invented capitalised first name")
    people = S.get("people") or {}
    for nm in people:
        if not _NAME.match(nm):
            errs.append(f"person name {nm!r} must be one invented capitalised first name")
    if me.get("name") in people:
        errs.append("me.name is also in people")
    home = S.get("home") or {}
    if home.get("set") not in SETS:
        errs.append(f"home.set must be one of {', '.join(SETS)}")
    lines = [ln for ln in (S.get("lines") or []) if isinstance(ln, dict) and _txt(ln.get("say"))]
    if not 3 <= len(lines) <= 9:
        errs.append("give 3-9 lines before the closer")
    for i, ln in enumerate(lines):
        ln["say"] = _txt(ln["say"], 160)
        w = check_text(ln["say"])
        if w:
            errs.append(f"line {i + 1}: {w}")
        if ln.get("set") and ln["set"] not in SETS:
            errs.append(f"line {i + 1}: unknown set {ln['set']!r}")
        for nm in ln.get("cast") or []:
            if nm not in people and nm != me.get("name"):
                errs.append(f"line {i + 1}: {nm!r} is not in people")
        if ln.get("shot") and ln["shot"] not in SHOTS:
            errs.append(f"line {i + 1}: shot must be one of {', '.join(SHOTS)}")
        for a in ln.get("actions") or []:
            if not isinstance(a, dict) or str(a.get("do", "")).lower() not in DOS:
                errs.append(f"line {i + 1}: action {a!r} not in the gesture list")
    closer = _txt(S.get("closer"), 120) or f"You met me at a very {S['x']} time in my life."
    if S["x"] and S["x"].lower() not in closer.lower():
        errs.append("the closer must name the X")
    if errs:
        raise ValueError("; ".join(errs))
    S["lines"], S["closer"] = lines, closer
    S["me"] = _person(me["name"], me, "hero")
    S["people"] = {nm: _person(nm, d, "support") for nm, d in people.items()}
    S["home"] = {"set": home["set"], "at": home.get("at") or (SETS[home["set"]] or ["center"])[0],
                 "time": home.get("time") or "day", "cast": [n for n in (home.get("cast") or []) if n in people]}
    return S


def _act(a, who_default):
    o = {"who": a.get("who") or who_default, "do": str(a["do"]).lower()}
    for k in ("to", "cue", "time", "dur", "item"):
        if a.get(k) is not None:
            o[k] = a[k]
    return o


def make_spec(script, seed=0):
    """script → studio video.json (dict). Deterministic."""
    S = validate(script)
    me, people, home = S["me"], S["people"], S["home"]
    lines = S["lines"] + [{"say": S["closer"], "speaker": True, "_closer": True}]
    scenes, prev_world, prev_speaker = [], None, False
    for i, ln in enumerate(lines):
        closer = bool(ln.get("_closer"))
        set_k = ln.get("set") or home["set"]
        at_home = set_k == home["set"]
        world = (set_k, ln.get("time") or (home["time"] if at_home else "day"))
        speaker_line = bool(ln.get("speaker")) or closer or i == 0
        # who is in this world: the home world always holds me + the home cast; away worlds hold the line's cast
        if at_home:
            names = [me["name"]] + home["cast"] + [n for n in (ln.get("cast") or []) if n not in home["cast"] and n != me["name"]]
        else:
            names = list(dict.fromkeys(ln.get("cast") or []))
        me_here = me["name"] in names
        if speaker_line and not me_here:  # a speaker line in an away world brings him along
            names = [me["name"]] + names
            me_here = True
        # a new world when the set / time changes, when the line re-places people, or for each away cutaway
        new_world = world != prev_world or bool(ln.get("places")) or (bool(ln.get("cast")) and not at_home)
        vis = {"type": "scene3d", "narrator": me["name"], "pace": "calm"}
        if new_world:
            places = dict(ln.get("places") or {})
            cast = []
            for nm in names:
                d = dict(me if nm == me["name"] else people[nm])
                d["at"] = places.get(nm) or (home["at"] if nm == me["name"] and at_home else d.pop("at", None) or None)
                if not d["at"]:
                    d.pop("at")
                cast.append(d)
            vis.update({"set": {"kind": set_k, "time": world[1]}, "look": LOOK, "castStyle": LOOK, "letterbox": LETTERBOX, "cast": cast})
        acts = [_act(a, ln.get("subject") or (names[0] if names else me["name"])) for a in (ln.get("actions") or [])]
        if speaker_line:
            # every speaker line is a to-camera address that keeps moving (a slow drift); the closer pushes in
            shot = {"shot": "address", "subject": me["name"], "camera": "push" if closer else "drift", "crossers": 0,
                    "angle": SPEAKER_ANGLE, "side": "left" if i % 2 else "right", "zoom": SPEAKER_ZOOM, "height": SPEAKER_HEIGHT}
            shots = [shot]
        else:
            subj = ln.get("subject") or next((n for n in names if n != me["name"]), me["name"])
            cut = {"shot": ln.get("shot") or "medium", "subject": subj, "camera": ln.get("camera") or "glide", "crossers": 0}
            if cut["shot"] == "wide":
                cut["height"] = WIDE_HEIGHT
            elif cut["shot"] in ("medium", "close"):   # (a full figure keeps the solver's height: in a corner it needs the room)
                cut["height"] = CUT_HEIGHT
                if cut["shot"] in CUT_ZOOM:
                    cut["zoom"] = CUT_ZOOM[cut["shot"]]
            beat = ln.get("beat")
            if beat is None:  # alternate: a speaker beat leads the cutaway when he is in this world and the last shot wasn't him
                beat = me_here and not prev_speaker and len(ln["say"].split()) >= 7
            if beat and me_here:
                cut["cue"] = ln.get("cue") or ln["say"].split()[min(3, len(ln["say"].split()) - 1)]
                shots = [{"shot": "medium", "subject": me["name"], "camera": "static", "crossers": 0, "angle": SPEAKER_ANGLE, "side": "left" if i % 2 else "right", "zoom": SPEAKER_ZOOM, "height": SPEAKER_HEIGHT}, cut]
            else:
                shots = [cut]
        vis["shots"] = shots
        if acts:
            vis["actions"] = acts
        scenes.append({"id": f"s{i + 1}", "say": ln["say"], "visual": vis})
        prev_world = world
        prev_speaker = shots[-1]["subject"] == me["name"]
    title = _txt(S.get("title"), 80) or f"You met me at a very {S['x']} time in my life"
    return {
        "title": title, "mode": "short", "format": "vertical", "theme": "poster", "fps": 30,
        "voice": {"preset": VOICE_PRESET},
        "music": {"file": STING_FILE, "volume": 0.5},
        "captionStyle": "word", "captionWords": 3, "captionLook": "cutscene", "captionY": CAPTION_Y,
        "letterbox": LETTERBOX, "narrator": me["name"],
        "transition": "cut", "progress": False, "chrome": {"chapter": False}, "end": "cut", "endTail": 4.0, "endHold": 4.0,
        "director": {"mode": "short", "style": "met-me", "x": S["x"], "seed": seed},
        "scenes": scenes,
    }


# ---------- built-in demos (original scripts, invented people) ----------
DEMOS = {
    "wharton": {
        "x": "Wharton", "title": "A very Wharton time",
        "me": {"name": "Grant", "outfit": "quarterzip", "hair": "side", "skin": 1, "color": "#2f3e56"},
        "people": {
            "Derek": {"outfit": "vest", "hair": "slick", "skin": 0, "glasses": True, "at": "table"},
            "Priya": {"outfit": "ski", "hair": "ponytail", "sex": "f", "skin": 3, "hat": "none"},
            "Cole": {"outfit": "polo", "hair": "messy", "skin": 2, "glasses": "sun"},
            "Mara": {"outfit": "sweater", "hair": "long", "sex": "f", "skin": 1, "at": "kitchen"},
        },
        "home": {"set": "mountain_house", "at": "speaker spot", "time": "day", "cast": ["Derek", "Mara"]},
        "lines": [
            {"say": "Junior year, eleven of us rented a lake house.", "speaker": True},
            {"say": "Everyone brought a laptop.", "shot": "wide", "subject": "Derek",
             "places": {"Derek": "table", "Mara": "table"}, "camera": "glide",
             "actions": [{"who": "Derek", "do": "sit", "to": "table", "time": 0}, {"who": "Mara", "do": "sit", "to": "table", "time": 0},
                         {"who": "Derek", "do": "type", "time": 0.3, "dur": 6}, {"who": "Mara", "do": "type", "time": 0.4, "dur": 6}]},
            {"say": "Derek built a model for the grocery split. It had a sensitivity table.", "shot": "medium", "subject": "Derek",
             "beat": True, "cue": "model", "places": {"Derek": "screen", "Mara": "table"},
             "actions": [{"who": "Mara", "do": "sit", "to": "table", "time": 0}, {"who": "Mara", "do": "type", "time": 0.3, "dur": 6},
                         {"who": "Derek", "do": "present", "cue": "sensitivity"}]},
            {"say": "Priya took a networking call on the chairlift.", "set": "ski_slope", "cast": ["Priya"],
             "places": {"Priya": "chairlift"}, "shot": "full", "subject": "Priya", "camera": "push",
             "actions": [{"who": "Priya", "do": "sit", "to": "chairlift", "time": 0}, {"who": "Priya", "do": "take_call", "time": 0.4, "dur": 4}]},
            {"say": "Cole expensed the golf cart.", "set": "golf_course", "cast": ["Cole"], "places": {"Cole": "cart"},
             "shot": "full", "subject": "Cole", "camera": "glide",
             "actions": [{"who": "Cole", "do": "sit", "to": "cart", "time": 0}, {"who": "Cole", "do": "nod", "cue": "golf"}]},
            {"say": "Nobody looked at the lake.", "shot": "wide", "subject": "Mara", "places": {"Mara": "window", "Derek": "table"},
             "beat": True, "cue": "lake", "actions": [{"who": "Mara", "do": "phone", "time": 0, "dur": 4}]},
        ],
        "closer": "You met me at a very Wharton time in my life.",
    },
    "premed": {
        "x": "pre-med", "title": "A very pre-med time",
        "me": {"name": "Nolan", "outfit": "hoodie", "hair": "short", "skin": 2, "glasses": True},
        "people": {
            "Jules": {"outfit": "track", "hair": "curly", "skin": 4, "at": "pong table"},
            "Tess": {"outfit": "oxford", "hair": "bun", "sex": "f", "skin": 0, "glasses": True},
            "Omar": {"outfit": "tee", "hair": "buzz", "skin": 3, "at": "kitchen"},
            "Wren": {"outfit": "sweater", "hair": "bob", "sex": "f", "skin": 1},
        },
        "home": {"set": "frat_living", "at": "couch", "time": "night", "cast": ["Jules", "Omar"]},
        "lines": [
            {"say": "Sophomore year I went to exactly one party.", "speaker": True},
            {"say": "I spent it in the corner, doing flashcards.", "shot": "full", "subject": "Nolan",
             "places": {"Nolan": "desk"}, "beat": False, "cast": [],
             "actions": [{"who": "Nolan", "do": "sit", "to": "desk", "time": 0}, {"who": "Nolan", "do": "type", "time": 0.4, "dur": 5}]},
            {"say": "Jules made every pong cup a step of the Krebs cycle.", "shot": "wide", "subject": "Jules",
             "places": {"Jules": "pong table", "Omar": "pong table"}, "beat": True, "cue": "pong",
             "actions": [{"who": "Jules", "do": "point", "to": "pong table", "cue": "cup"}, {"who": "Omar", "do": "facepalm", "cue": "cycle"}]},
            {"say": "Tess color-coded the whole library by exam date.", "set": "stone_quad", "cast": ["Tess"], "places": {"Tess": "steps"},
             "shot": "full", "subject": "Tess", "camera": "push", "actions": [{"who": "Tess", "do": "read", "time": 0.2, "dur": 4}]},
            {"say": "Wren's coffee order had a citation.", "set": "coffee_house", "cast": ["Wren"], "places": {"Wren": "counter"},
             "shot": "medium", "subject": "Wren", "camera": "glide", "actions": [{"who": "Wren", "do": "think", "cue": "order"}]},
            {"say": "We called it a study break.", "speaker": True},
        ],
        "closer": "You met me at a very pre-med time in my life.",
    },
}


# ---------- prompts for a writer model (prompts/story/metme_*.txt) ----------
def prompt(x, notes=""):
    p = (ENGINE / "director" / "prompts" / "story" / "metme_script.txt").read_text()
    return p.replace("{x}", _txt(x, 40)).replace("{notes}", _txt(notes, 400)).replace("{sets}", json.dumps(SETS)) \
            .replace("{outfits}", ", ".join(OUTFITS)).replace("{hairs}", ", ".join(HAIRS)).replace("{dos}", ", ".join(sorted(DOS)))


SCRIPT_SCHEMA = {"type": "object", "required": ["x", "me", "home", "lines"], "properties": {
    "x": {"type": "string"}, "title": {"type": "string"}, "me": {"type": "object"}, "people": {"type": "object"},
    "home": {"type": "object"}, "lines": {"type": "array"}, "closer": {"type": "string"}}}


def demo_for(x):
    """the built-in demo for an X ('Wharton', 'pre-med', 'premed'), or None"""
    k = re.sub(r"[^a-z]", "", str(x or "").lower())
    return {"wharton": "wharton", "premed": "premed"}.get(k)


def write_script(x, llm, notes="", role="strong"):
    """A writer model fills the script; validate() is the repair check (content rules included)."""
    why = check_x(x)
    if why:
        raise ValueError(why)
    system = (ENGINE / "director" / "prompts" / "story" / "metme_system.txt").read_text()

    def check(obj):
        try:
            validate(obj)
            return []
        except ValueError as e:
            return str(e).split("; ")
    obj = llm.ask_json(system, prompt(x, notes), SCRIPT_SCHEMA, role=role, check=check, temperature=0.6, tag="metme")
    obj["x"] = _txt(x, 40)
    return obj


def cmd_auto(args, say=print, fail=None, projects=None, llm_backend=None):
    """`studio auto --style met-me "<X>"` (ext/auto.py hook): the X from --premise / --topic / the prompt; a built-in demo
    script when the X has one, else the writer model; then project dir, tts, sting, make (or stop at video.json on --dry-run)."""
    import time
    fail = fail or (lambda m: (_ for _ in ()).throw(SystemExit(m)))
    x = _txt(getattr(args, "premise", None) or ((getattr(args, "topic", None) or [None])[0]) or getattr(args, "prompt", ""), 40)
    x = re.sub(r"(?i)^you met me at a very\s+|\s+time in my life\.?$", "", x).strip()
    why = check_x(x)
    if why:
        fail(f"met-me: {why}")
    dk = demo_for(x)
    if dk:
        script = DEMOS[dk]
        say(f"[met-me] using the built-in '{dk}' script")
    else:
        if llm_backend is None:
            fail("met-me: no writer model available for a new X (built-in scripts: wharton, pre-med)")
        try:
            script = write_script(x, llm_backend(getattr(args, "llm", None) or "local"), getattr(args, "instructions", "") or "")
        except Exception as e:
            fail(f"met-me: the writer could not produce a valid script: {e}")
    try:
        spec = make_spec(script, 7)
    except ValueError as e:
        fail(f"met-me: script rejected: {e}")
    projects = Path(projects or (Path.home() / "VideoStudio" / "projects"))
    slug = re.sub(r"[^a-z0-9]+", "-", x.lower()).strip("-") or "x"
    pd = Path(args.project).expanduser() if getattr(args, "project", None) else projects / (time.strftime("%Y-%m-%d-") + "met-me-" + slug)
    write_project(spec, pd)
    say(f"[met-me] wrote {pd / 'video.json'} ({len(spec['scenes'])} scenes)")
    if getattr(args, "dry_run", False):
        return pd
    make(pd, log=say)
    return pd


def write_project(spec, out):
    d = Path(out).expanduser()
    (d / "assets").mkdir(parents=True, exist_ok=True)
    (d / "video.json").write_text(json.dumps(spec, indent=2))
    return d


def studio_cmd():
    return [str(Path.home() / "VideoStudio" / "bin" / "studio")]


def make(d, log=print):
    """tts → sting from the real closing-line time → full make (the rest of make reuses the tts cache)."""
    import os
    env = dict(os.environ, STUDIO_AGENT="1")
    subprocess.run(studio_cmd() + ["tts", str(d)], check=True, env=env)
    sys.path.insert(0, str(ENGINE))
    import music_sting
    st, total = music_sting.closing_start(d)
    music_sting.write_wav(d / STING_FILE, music_sting.synth_sting(total, st))
    log(f"[met-me] sting at {st:.2f}s of {total:.2f}s")
    subprocess.run(studio_cmd() + ["make", str(d)], check=True, env=env)


def main(argv=None):
    ap = argparse.ArgumentParser(description="met-me cutscene shorts: script → scene3d video.json (+ sting)")
    ap.add_argument("--demo", choices=sorted(DEMOS))
    ap.add_argument("--script", help="path to a script JSON")
    ap.add_argument("--out", help="project dir (video.json is written there)")
    ap.add_argument("--make", action="store_true", help="also run studio tts, write the sting, then studio make")
    ap.add_argument("--prompt", metavar="X", help="print the writer prompt for an X")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(argv)
    if a.prompt:
        why = check_x(a.prompt)
        if why:
            ap.error(why)
        print(prompt(a.prompt))
        return 0
    if not (a.demo or a.script):
        ap.error("give --demo or --script")
    script = DEMOS[a.demo] if a.demo else json.loads(Path(a.script).read_text())
    try:
        spec = make_spec(script, a.seed)
    except ValueError as e:
        print(f"script rejected: {e}", file=sys.stderr)
        return 2
    if not a.out:
        print(json.dumps(spec, indent=2))
        return 0
    d = write_project(spec, a.out)
    print(f"wrote {d / 'video.json'} ({len(spec['scenes'])} scenes)")
    if a.make:
        make(d)
    return 0


if __name__ == "__main__":
    sys.exit(main())

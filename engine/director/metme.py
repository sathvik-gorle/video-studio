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

Look: "ps2real" (Rocketbox models, PS2 cutscene look, runtime 46j-46l) when the asset packs are built under
~/VideoStudio/assets/ps2, else "cinematic" (one printed line says so). Under ps2real a lodge-type home (mountain_house, or any
home for a finance / office X) becomes the ps2_trading_lodge, desk cutaways go over the shoulder of a seated typist, and
every person gets a distinct avatar; the other cutscene sets keep their sets with the ps2real cast.

Compiles to the studio spec (scene3d, look "ps2real" or "cinematic", 4:5 letterbox band in the vertical frame, cutscene captions,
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
    "coffee_house": ["counter", "table", "window", "menu", "door", "speaker spot"],
    "stone_quad": ["quad", "steps", "bench", "path"],
    "office": ["desks", "whiteboard", "meeting room", "standing desk", "ping pong", "snack wall", "elevator", "window"],
    "lecture": ["podium", "screen", "aisle"],
    "trading_floor": ["trading desks", "window", "ticker", "aisle", "water cooler"],
}
# sets the protagonist may address the lens from (the framing sweep in runtime/tests/test_cutscene.py vets his address shot
# in each); office / lecture / trading_floor are away sets for cutaways only (desks crowd the lens in front of him there)
HOME_SETS = ["mountain_house", "coffee_house", "frat_living", "ski_slope", "golf_course", "stone_quad"]
OUTFITS = ["suit", "blazer", "quarterzip", "vest", "track", "ski", "polo", "oxford", "sweater", "hoodie", "tee", "dress"]
HAIRS = ["short", "side", "slick", "messy", "buzz", "curly", "long", "bob", "ponytail", "bun", "bald"]
SHOTS = ["wide", "full", "medium", "close", "insert", "over_shoulder", "address"]
CAMERAS = ["static", "push", "pull", "glide", "drift", "orbit", "handheld", "pan", "crane"]
DOS = {"sit", "walk", "stand", "pockets", "point", "shrug", "nod", "shake_head", "talk", "think", "laugh", "facepalm", "drink",
       "sip", "phone", "take_call", "read", "type", "laptop", "present", "pitch", "handshake", "high_five", "fist_bump",
       "check_watch", "palms", "count_fingers", "give", "look", "idle", "wave", "cheer", "clap", "stretch", "eat", "selfie",
       "chat", "still", "react", "shiver"}
PERSON_KEYS = {"at", "outfit", "hair", "skin", "glasses", "hat", "sex", "beard", "holds", "expression", "color", "pants", "hairColor"}

# ---------- ps2real (runtime 46j cast, 46k look, 46l sets; docs/research/ps2-graphics.md) ----------
# The default when the asset packs are built under ~/VideoStudio/assets/ps2 (engine/ps2assets/build.py); otherwise the
# cutscene look above. The script vocabulary (SETS / places / outfits) stays the cutscene one: make_spec maps it.
PS2_LOOK = "ps2real"
PS2_SETS = {
    "ps2_trading_lodge": ["speaker spot", "desks", "window", "heater", "couch", "bookshelf", "door"],
    "ps2_lodge_exterior": ["meadow", "lodge", "path"],
}
PS2_LODGE = "ps2_trading_lodge"
# premises whose home reads as the trading lodge (finance / office work); a mountain_house home always does
PS2_LODGE_X = re.compile(r"(wharton|financ|bank|trad(e|er|ing)|quant|consult|\bmba\b|hedge|fund|invest|analyst|office|startup|"
                         r"business|account|equity|venture|\bvc\b|stock|market|intern|corporate)", re.I)
# cutscene place -> lodge place (anything not listed: the couch)
PS2_LODGE_PLACE = {"speaker spot": "speaker spot", "table": "desks", "desk": "desks", "desks": "desks", "screen": "desks",
                   "trading desks": "desks", "standing desk": "desks", "counter": "desks", "whiteboard": "desks", "pong table": "desks",
                   "window": "window", "fireplace": "heater", "heater": "heater", "kitchen": "bookshelf", "bookshelf": "bookshelf",
                   "couch": "couch", "door": "door", "elevator": "door", "meeting room": "couch"}
# the other way, for a script that names a ps2 set when the packs are missing
PS2_BACK = {"ps2_trading_lodge": ("mountain_house", {"desks": "table", "heater": "fireplace", "bookshelf": "kitchen"}),
            "ps2_lodge_exterior": ("ski_slope", {"meadow": "slope", "path": "slope"})}
# outfit -> avatar tags (engine/runtime/ps2_assets.json), best first (46j's PS2R_OUTFIT, plus the met-me outfits)
PS2_OUTFIT = {"suit": ["suit", "business"], "blazer": ["blazer", "suit"], "quarterzip": ["sweater", "jacket"], "vest": ["vest"],
              "track": ["hoodie", "casual"], "ski": ["outdoor", "jacket"], "polo": ["shirt", "casual"], "oxford": ["oxford", "shirt"],
              "sweater": ["sweater"], "hoodie": ["hoodie"], "tee": ["casual", "shirt"], "dress": ["blazer", "casual"]}
PS2_DESK_SHOT = {"angle": 140}   # desk cutaways: over the shoulder of the seated typist from behind, a static lens (a front-side
# angle or a gliding lens ends up in the wall the wall-side desks face, test_ps2real's lodge sweep)
SEATED_ONLY = {"type", "laptop", "sip", "phone", "take_call", "think", "laugh", "read"}   # gestures a seated ps2real body still shows


def ps2_status():
    """'' when every ps2real asset in the manifest is built under ~/VideoStudio/assets/ps2, else the reason (one line)."""
    try:
        if str(ENGINE) not in sys.path:
            sys.path.insert(0, str(ENGINE))
        import ps2_assets
        man, base = ps2_assets.manifest(), ps2_assets.home()
        missing = sorted({a.get("pack", "?") for a in man["assets"].values() if not (base / a["file"]).exists()})
    except Exception as e:   # no manifest / unreadable: the cutscene look
        return f"ps2real manifest unreadable ({e.__class__.__name__})"
    return f"asset pack(s) {', '.join(missing)} not built under {base}" if missing else ""


def _ps2_avatars():
    if str(ENGINE) not in sys.path:
        sys.path.insert(0, str(ENGINE))
    import ps2_assets
    return {k[7:]: a for k, a in ps2_assets.manifest()["assets"].items() if a.get("kind") == "avatar"}


def ps2_models(people, seed=0):
    """{name: avatar id} for [(name, person dict)] in order (hero first): the best outfit / sex match, never an avatar already
    given to someone else while unused ones of any kind remain (two people never share a face)."""
    import zlib
    avs, used, out = _ps2_avatars(), set(), {}
    for name, d in people:
        sex = "f" if str(d.get("sex", "")).lower().startswith("f") else "m"
        tags = PS2_OUTFIT.get(d.get("outfit"), [])

        def score(a):
            m = avs[a]
            s = 10 if m.get("sex", "m") == sex else 0
            for i, t in enumerate(tags):
                if t in (m.get("tags") or []):
                    s += 4 - i
            s -= 1 if "older" in (m.get("tags") or []) else 0
            if tags and "business" not in tags and "suit" not in tags and "blazer" not in tags and "business" in (m.get("tags") or []):
                s -= 2   # casual clothes never come out as a business suit while a casual model is free
            return s
        pool = sorted(avs, key=lambda a: (-score(a), zlib.crc32(f"{seed}:{name}:{a}".encode())))
        free = [a for a in pool if a not in used] or pool
        out[name] = free[0]
        used.add(free[0])
    return out


def _to_ps2(S):
    """the validated script, in place, for the ps2real look: a lodge-type home (mountain_house, or any home for a finance /
    office X) becomes the trading lodge with its places; other cutscene sets stay (the ps2real cast works in all of them)."""
    home0 = S["home"]["set"]
    lodge_home = home0 == "mountain_house" or (home0 in HOME_SETS and bool(PS2_LODGE_X.search(S["x"])))

    def kind(k):
        k = k or home0
        return PS2_LODGE if (k == "mountain_house" or (lodge_home and k == home0)) else k

    def place(k, p):
        return PS2_LODGE_PLACE.get(p, "couch") if kind(k) == PS2_LODGE and p not in PS2_SETS[PS2_LODGE] else p
    for d in [S["me"]] + list(S["people"].values()):
        if d.get("at"):
            d["at"] = place(home0, d["at"])
    for ln in S["lines"]:
        k = ln.get("set") or home0
        if ln.get("places"):
            ln["places"] = {n: place(k, p) for n, p in ln["places"].items()}
        for a in ln.get("actions") or []:
            if isinstance(a, dict) and isinstance(a.get("to"), str):
                a["to"] = place(k, a["to"])
        if ln.get("set"):
            ln["set"] = kind(ln["set"])
    S["home"]["set"] = kind(home0)
    S["home"]["at"] = "speaker spot" if S["home"]["set"] == PS2_LODGE else S["home"]["at"]
    return S


def _from_ps2(S):
    """the validated script, in place, without the ps2 sets (packs missing): their cutscene stand-ins and places."""
    def fix(k, p):
        return PS2_BACK[k][1].get(p, p) if k in PS2_BACK else p
    home0 = S["home"]["set"]
    for d in [S["me"]] + list(S["people"].values()):
        if d.get("at"):
            d["at"] = fix(home0, d["at"])
    for ln in S["lines"]:
        k = ln.get("set") or home0
        if ln.get("places"):
            ln["places"] = {n: fix(k, p) for n, p in ln["places"].items()}
        for a in ln.get("actions") or []:
            if isinstance(a, dict) and isinstance(a.get("to"), str):
                a["to"] = fix(k, a["to"])
        if ln.get("set") in PS2_BACK:
            ln["set"] = PS2_BACK[ln["set"]][0]
    if home0 in PS2_BACK:
        S["home"]["set"] = PS2_BACK[home0][0]
        S["home"]["at"] = fix(home0, S["home"]["at"])
    return S


PS2_NO_SIT = {"cart"}   # seats a Rocketbox body can't fit (the golf cart's legs go through the dash): stand there instead


def _ps2_acts(acts, desk_ppl, seated, kind):
    """ps2real staging of one scene's actions: everyone placed at the lodge desks sits there from the start; a seated desk
    worker's standing gesture (present, point...) becomes typing (a seated body only shows seated / upper-body clips); no
    sitting in seats the models don't fit."""
    out = [a for a in acts if not (a["do"] == "sit" and a.get("to") in PS2_NO_SIT)]
    for nm in desk_ppl:
        if not any(a["who"] == nm and a["do"] in ("sit", "laptop") for a in out):
            out.insert(0, {"who": nm, "do": "sit", "to": "desks", "time": 0})
    at_desk = seated | {a["who"] for a in out if a["do"] in ("sit", "laptop") and a.get("to") == "desks"}
    res = []
    for a in out:
        if a["who"] in at_desk and a["do"] not in SEATED_ONLY and a["do"] not in POSITIONAL:
            if any(b["who"] == a["who"] and b["do"] in ("type", "laptop") for b in out):
                continue
            a = {"who": a["who"], "do": "type", "time": 0.3, "dur": 8}   # from the start of the scene (or the cut, after a beat)
        res.append(a)
    return res


def _places(kind):
    return SETS.get(kind) or PS2_SETS.get(kind) or []

# content rules (prompts/story/metme_*.txt say the same to a writer model)
_PROTECTED = re.compile(
    r"\b(asian|black|white|brown|latin[oax]?|hispanic|arab|jewish|muslim|christian|catholic|hindu|sikh|buddhist|mormon|"
    r"atheist|religio\w*|gods?|goddess\w*|jesus|christ|allah|bible|quran|koran|torah|church\w*|mosque\w*|synagogue\w*|pray\w*|"
    r"ethnic\w*|race|racial|immigrant|foreign\w*|nationalit\w*|american|mexican|chinese|indian|"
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
    if home.get("set") not in HOME_SETS and home.get("set") != PS2_LODGE:
        errs.append(f"home.set must be one of {', '.join(HOME_SETS)} (the others are for cutaways only)")
    lines = [ln for ln in (S.get("lines") or []) if isinstance(ln, dict) and _txt(ln.get("say"))]
    if not 3 <= len(lines) <= 9:
        errs.append("give 3-9 lines before the closer")
    for i, ln in enumerate(lines):
        ln["say"] = _txt(ln["say"], 160)
        w = check_text(ln["say"])
        if w:
            errs.append(f"line {i + 1}: {w}")
        if ln.get("set") and ln["set"] not in SETS and ln["set"] not in PS2_SETS:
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
    # the hero addresses the lens from the set's "speaker spot" when it has one (a spot facing into the room with depth
    # behind it): a writer's home place can face a wall or counter, which leaves no room for the lens
    pl = _places(home["set"]) or ["center"]
    hat = "speaker spot" if "speaker spot" in pl else (home["at"] if home.get("at") in pl else pl[0])   # (never a place the set lacks)
    S["home"] = {"set": home["set"], "at": hat,
                 "time": home.get("time") or "day", "cast": [n for n in (home.get("cast") or []) if n in people]}
    return S


POSITIONAL = {"sit", "walk", "stand", "pockets", "still", "idle"}   # placement / holds, not a visible gag
LIFE = ["nod", "shrug", "think", "react"]   # a cutaway subject with no gesture gets one of these at the cut


def _act(a, who_default):
    o = {"who": a.get("who") or who_default, "do": str(a["do"]).lower()}
    for k in ("to", "cue", "time", "dur", "item"):
        if a.get(k) is not None:
            o[k] = a[k]
    if o.get("cue") not in (None, "") and "time" in o:   # the engine reads time before cue: a gag on a word keeps its word
        o.pop("time")
    return o


def _time_cutaway(acts, subj, cue, i):
    """Gestures of a cutaway play inside the cutaway: after a speaker beat, a gesture timed from the scene start (it would
    play off screen during the beat) moves to the cut's cue word; a subject with no gesture gets a small one at the cut."""
    for a in acts:
        if cue and a["do"] not in POSITIONAL and "time" in a:
            a.pop("time")
            a["cue"] = cue
    if not any(a["who"] == subj and a["do"] not in POSITIONAL for a in acts):
        acts.append({"who": subj, "do": LIFE[i % len(LIFE)], **({"cue": cue} if cue else {"time": 0.6})})
    return acts


def make_spec(script, seed=0, look=None):
    """script → studio video.json (dict). Deterministic for a given look. look: "ps2real" | "cinematic" | None (ps2real when
    the asset packs are built, see ps2_status(); else the cutscene look)."""
    S = validate(script)
    ps2 = (look or (PS2_LOOK if not ps2_status() else LOOK)) == PS2_LOOK
    S = _to_ps2(S) if ps2 else _from_ps2(S)
    lk = PS2_LOOK if ps2 else LOOK
    me, people, home = S["me"], S["people"], S["home"]
    models = ps2_models([(me["name"], me)] + list(people.items()), seed) if ps2 else {}
    world_kind, seated = None, set()   # the current world's set and who sits at the lodge desks in it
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
                if nm in models:
                    d["model"] = models[nm]
                cast.append(d)
            vis.update({"set": {"kind": set_k, "time": world[1]}, "look": lk, "castStyle": lk, "letterbox": LETTERBOX, "cast": cast})
            world_kind, seated = set_k, set()
            desk_ppl = [c["name"] for c in cast if c.get("at") == "desks"] if ps2 and set_k == PS2_LODGE else []
        else:
            desk_ppl = []
        acts = [_act(a, ln.get("subject") or (names[0] if names else me["name"])) for a in (ln.get("actions") or [])]
        if ps2:
            acts = _ps2_acts(acts, desk_ppl, seated, world_kind)
        seated |= {a["who"] for a in acts if a["do"] in ("sit", "laptop") and a.get("to") == "desks"}
        if speaker_line:
            # every speaker line is a to-camera address that keeps moving (a slow drift); the closer pushes in
            shot = {"shot": "address", "subject": me["name"], "camera": "push" if closer else "drift", "crossers": 0,
                    "angle": SPEAKER_ANGLE, "side": "left" if i % 2 else "right", "zoom": SPEAKER_ZOOM, "height": SPEAKER_HEIGHT}
            shots = [shot]
        else:
            subj = ln.get("subject") or next((n for n in names if n != me["name"]), me["name"])
            cut = {"shot": ln.get("shot") or "medium", "subject": subj, "camera": ln.get("camera") or "glide", "crossers": 0}
            desk = ps2 and world_kind == PS2_LODGE and subj in seated
            if desk:   # a desk cutaway in the lodge: over the shoulder of the seated typist, typing (a high wide of a wall of desks
                # shows mostly floor)
                if not any(a["who"] == subj and a["do"] in SEATED_ONLY for a in acts):
                    acts.append({"who": subj, "do": "type", "time": 0.3, "dur": 8})
                cut.update({"shot": "over_shoulder", "camera": "static", **PS2_DESK_SHOT})
                cut.pop("side", None)
                cut.pop("zoom", None)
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
            if subj != me["name"] or not beat:
                acts = _time_cutaway(acts, subj, cut.get("cue"), i)
        vis["shots"] = shots
        if acts:
            vis["actions"] = acts
        scenes.append({"id": f"s{i + 1}", "say": ln["say"], "visual": vis})
        prev_world = world
        prev_speaker = shots[-1]["subject"] == me["name"]
    title = _txt(S.get("title"), 80)
    if not title or check_text(title):   # the title names the output file: same content rules as the lines (no brands, ...)
        title = f"You met me at a very {S['x']} time in my life"
    return {
        "title": title, "mode": "short", "format": "vertical", "theme": "poster", "fps": 30,
        "voice": {"preset": VOICE_PRESET},
        "audio": "ps2cutscene",   # continuous original cutscene bed under the whole read (the profile fills music/sfx/pacing; the voice above wins)
        "captionStyle": "word", "captionWords": 3, "captionLook": "cutscene", "captionY": CAPTION_Y,
        "letterbox": LETTERBOX, "narrator": me["name"],
        "transition": "cut", "progress": False, "chrome": {"chapter": False}, "end": "cut", "endTail": 1.2, "endHold": 1.2,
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
    "finals": {
        "x": "finals week", "title": "A very finals week time",
        "me": {"name": "Theo", "outfit": "hoodie", "hair": "messy", "skin": 2},
        "people": {
            "Ines": {"outfit": "sweater", "hair": "bun", "sex": "f", "skin": 3, "at": "table"},
            "Marco": {"outfit": "tee", "hair": "buzz", "skin": 1, "at": "counter"},
            "Dana": {"outfit": "blazer", "hair": "ponytail", "sex": "f", "skin": 0, "glasses": True},
            "Felix": {"outfit": "track", "hair": "curly", "skin": 4},
        },
        "home": {"set": "coffee_house", "at": "speaker spot", "time": "night", "cast": ["Ines", "Marco"]},
        "lines": [
            {"say": "Finals week, the coffee shop stopped closing.", "speaker": True},
            {"say": "Ines retyped all her notes so they would feel new.", "shot": "medium", "subject": "Ines",
             "places": {"Ines": "table", "Marco": "counter"}, "beat": True, "cue": "retyped",
             "actions": [{"who": "Ines", "do": "sit", "to": "table", "time": 0}, {"who": "Ines", "do": "type", "time": 0.3, "dur": 6}]},
            {"say": "Marco finished his fourth espresso and asked for a fifth.", "shot": "medium", "subject": "Marco",
             "places": {"Marco": "counter", "Ines": "table"},
             "actions": [{"who": "Ines", "do": "sit", "to": "table", "time": 0}, {"who": "Marco", "do": "sip", "cue": "fourth"},
                         {"who": "Marco", "do": "point", "cue": "fifth"}]},
            {"say": "Dana rehearsed her final presentation to an empty hall.", "set": "lecture", "cast": ["Dana"],
             "places": {"Dana": "podium"}, "shot": "full", "subject": "Dana", "camera": "push",
             "actions": [{"who": "Dana", "do": "present", "cue": "rehearsed"}]},
            {"say": "Felix took a ten minute break on the quad.", "set": "stone_quad", "cast": ["Felix"],
             "places": {"Felix": "bench"}, "shot": "full", "subject": "Felix", "camera": "glide",
             "actions": [{"who": "Felix", "do": "sit", "to": "bench", "time": 0}, {"who": "Felix", "do": "phone", "cue": "break", "dur": 4}]},
            {"say": "It lasted until dinner.", "speaker": True},
        ],
        "closer": "You met me at a very finals week time in my life.",
    },
}


# ---------- prompts for a writer model (prompts/story/metme_*.txt) ----------
def prompt(x, notes=""):
    p = (ENGINE / "director" / "prompts" / "story" / "metme_script.txt").read_text()
    return p.replace("{x}", _txt(x, 40)).replace("{notes}", _txt(notes, 400)).replace("{sets}", json.dumps(SETS)).replace("{home_sets}", ", ".join(HOME_SETS)) \
            .replace("{outfits}", ", ".join(OUTFITS)).replace("{hairs}", ", ".join(HAIRS)).replace("{dos}", ", ".join(sorted(DOS)))


SCRIPT_SCHEMA = {"type": "object", "required": ["x", "me", "home", "lines"], "properties": {
    "x": {"type": "string"}, "title": {"type": "string"}, "me": {"type": "object"}, "people": {"type": "object"},
    "home": {"type": "object"}, "lines": {"type": "array"}, "closer": {"type": "string"}}}


def demo_for(x):
    """the built-in demo for an X ('Wharton', 'pre-med', 'premed'), or None"""
    k = re.sub(r"[^a-z]", "", str(x or "").lower())
    return {"wharton": "wharton", "premed": "premed", "finalsweek": "finals", "finals": "finals"}.get(k)


def quality(script):
    """Problems a valid script can still have for this format: '' list when it is good enough to make.
    Every cutaway line needs a visible gag (a gesture that is not just sitting / standing / walking), and when there are two
    or more cutaways they must not all happen in one set (the kit has several; one room for every gag reads flat)."""
    S = validate(script)
    probs, cut_sets, cuts = [], set(), 0
    for i, ln in enumerate(S["lines"]):
        if ln.get("speaker") or i == 0:
            continue
        cuts += 1
        cut_sets.add(ln.get("set") or S["home"]["set"])
        if not any(str(a.get("do", "")).lower() not in POSITIONAL for a in (ln.get("actions") or []) if isinstance(a, dict)):
            probs.append(f"line {i + 1} ({ln['say'][:40]!r}) has no visible gag: give its subject a gesture from the list that shows it")
    if cuts >= 2 and len(cut_sets) < 2:
        probs.append(f"every cutaway happens in {next(iter(cut_sets))}: put at least two cutaways in different sets (a line with its own \"set\" and \"cast\")")
    return probs


def exact_closer(x):
    return f"You met me at a very {_txt(x, 40)} time in my life."


# Claude structured outputs need every object spelled out (additionalProperties false): people as a list, places as pairs
_PERSON = {"type": "object", "required": ["name", "outfit", "hair", "skin"], "properties": {
    "name": {"type": "string"}, "outfit": {"type": "string", "enum": OUTFITS}, "hair": {"type": "string", "enum": HAIRS},
    "skin": {"type": "integer"}, "sex": {"type": "string", "enum": ["f", "m"]}, "glasses": {"type": "boolean"}, "at": {"type": "string"}}}
CLAUDE_SCHEMA = {"type": "object", "required": ["title", "me", "people", "home", "lines"], "properties": {
    "title": {"type": "string"}, "me": _PERSON, "people": {"type": "array", "items": _PERSON},
    "home": {"type": "object", "required": ["set", "time", "cast"], "properties": {
        "set": {"type": "string", "enum": HOME_SETS}, "at": {"type": "string"}, "time": {"type": "string", "enum": ["day", "dusk", "night"]},
        "cast": {"type": "array", "items": {"type": "string"}}}},
    "lines": {"type": "array", "items": {"type": "object", "required": ["say"], "properties": {
        "say": {"type": "string"}, "speaker": {"type": "boolean"}, "set": {"type": "string", "enum": list(SETS)},
        "time": {"type": "string", "enum": ["day", "dusk", "night"]}, "cast": {"type": "array", "items": {"type": "string"}},
        "places": {"type": "array", "items": {"type": "object", "required": ["who", "place"], "properties": {"who": {"type": "string"}, "place": {"type": "string"}}}},
        "shot": {"type": "string", "enum": ["wide", "full", "medium", "close"]}, "subject": {"type": "string"}, "cue": {"type": "string"},
        "actions": {"type": "array", "items": {"type": "object", "required": ["who", "do"], "properties": {
            "who": {"type": "string"}, "do": {"type": "string", "enum": sorted(DOS)}, "to": {"type": "string"}, "cue": {"type": "string"},
            "time": {"type": "number"}}}}}}}}}


def from_claude(obj, x):
    """CLAUDE_SCHEMA answer -> the script dict validate() reads."""
    o = json.loads(json.dumps(obj or {}))
    people = {}
    for p in o.get("people") or []:
        if isinstance(p, dict) and p.get("name"):
            people[p["name"]] = {k: v for k, v in p.items() if k != "name"}
    for ln in o.get("lines") or []:
        if isinstance(ln, dict) and isinstance(ln.get("places"), list):
            ln["places"] = {d["who"]: d["place"] for d in ln["places"] if isinstance(d, dict) and d.get("who") and d.get("place")}
    o["people"], o["x"], o["closer"] = people, _txt(x, 40), exact_closer(x)
    return o


def write_script(x, llm, notes="", role="strong", claude=None, log=print):
    """The writer fills the script: the Claude writer when one is given (director/claude_writer.py), else / after it falls over
    the local model (`llm`: a backend, or a zero-argument callable that makes one). validate() and quality() are the checks;
    a script that still fails them gets one fresh retry with the problems spelled out."""
    why = check_x(x)
    if why:
        raise ValueError(why)
    system = (ENGINE / "director" / "prompts" / "story" / "metme_system.txt").read_text()

    def check(obj):
        try:
            return quality(dict(obj, x=_txt(x, 40), closer=exact_closer(x)))
        except ValueError as e:
            return str(e).split("; ")

    if claude is not None:
        from . import claude_writer as CW
        user, last = prompt(x, notes), None
        for attempt in range(2):
            try:
                obj = from_claude(claude.ask("draft", [(system, True)], user, CLAUDE_SCHEMA, max_tokens=6000), x)
            except CW.Unavailable as e:
                log(f"Claude writer unavailable ({e.reason}), using local model")
                break
            last = check(obj)
            log(f"[met-me] Claude script attempt {attempt + 1}: " + ("ok" if not last else "; ".join(last[:3])))
            if not last:
                return obj
            user = prompt(x, notes) + "\n\nYour previous script was rejected for: " + "; ".join(last[:8]) + ". Write a new one that fixes this."
        else:
            raise ValueError("; ".join(last or ["the Claude writer gave no usable script"]))
    llm = llm() if callable(llm) and not hasattr(llm, "ask_json") else llm
    if llm is None:
        raise ValueError("no writer model available")
    obj, probs = None, None
    for attempt in range(2):
        user = prompt(x, notes) if attempt == 0 else (prompt(x, notes) + "\n\nA previous script was rejected for: " + "; ".join(probs[:8])
                                                     + ". Write a NEW script (new gags, cutaways in at least two different sets).")
        obj = llm.ask_json(system, user, SCRIPT_SCHEMA, role=role, check=check, temperature=0.6 if attempt == 0 else 0.8, tag="metme")
        obj = dict(obj, x=_txt(x, 40), closer=exact_closer(x))
        probs = check(obj)
        if not probs:
            return obj
        log(f"[met-me] local script rejected ({'; '.join(probs[:3])})" + ("; retrying once" if attempt == 0 else ""))
    validate(obj)   # still invalid after the retry: ValueError with the reasons
    log("[met-me] ⚠ using the retried local script although it still has: " + "; ".join(probs[:3]))
    return obj


def project_path(p, projects):
    """--project as every other style reads it (ext/auto.py project_for): a path (absolute, ./, ../ or ~) is used as is, a
    bare name is a folder under projects/. None when not given, False for a bad bare name."""
    if not p:
        return None
    if Path(p).expanduser().is_absolute() or str(p).startswith(("./", "../", "~")):
        return Path(p).expanduser().resolve()
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,80}$", str(p)):
        return False
    return Path(projects) / str(p)


def look_line(why):
    """the one line cmd_auto / main print about the look"""
    if why:
        return (f"[met-me] ps2real assets unavailable ({why}): falling back to the cutscene look "
                f"(build them with engine/ps2assets/build.py, see docs/research/ps2-graphics.md)")
    return "[met-me] look: ps2real (Rocketbox cast, PS2 cutscene look)"


class MakeError(Exception):
    """studio tts / preview / make failed: one printable line."""


def cmd_auto(args, say=print, fail=None, projects=None, llm_backend=None, project_dir=None, claude=None, writer=None):
    """`studio auto --style met-me "<X>"` (ext/auto.py hook): the X from --premise / --topic / the prompt; a built-in demo
    script when the X has one, else the writer (Claude when a key works, else the local model, as the other comedy styles);
    then the project dir (project_dir: --project resolved by the caller exactly as every other style), tts, sting, preview
    repair rounds and make (or stop at video.json on --dry-run). Ends with a [[done]] line; every failure goes through fail()."""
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
        if claude is None:
            from . import claude_writer as CW
            claude, note = CW.for_story("met-me", writer or getattr(args, "writer", None), log=say)
            if note:
                say(note)
        if claude is None and llm_backend is None:
            fail("met-me: no writer model available for a new X (built-in scripts: wharton, pre-med)")
        try:
            script = write_script(x, (lambda: llm_backend(getattr(args, "llm", None) or "local")) if llm_backend else None,
                                  getattr(args, "instructions", "") or "", claude=claude, log=say)
        except SystemExit:
            raise
        except Exception as e:
            fail(f"met-me: the writer could not produce a valid script: {e}")
        say("[met-me] script: " + " / ".join(ln["say"] for ln in script["lines"]) + " / " + script["closer"])
    why_ps2 = ps2_status()
    say(look_line(why_ps2))
    try:
        spec = make_spec(script, 7, look=LOOK if why_ps2 else PS2_LOOK)
    except ValueError as e:
        fail(f"met-me: script rejected: {e}")
    if getattr(args, "look", None) == "maxim-ai":   # the optional AI-look stage (engine/neural), run by make() after the render
        import neural
        neural.enable(spec, 7)
        say("[met-me] AI look on (engine/neural): " + (neural.status() or "installed"))
    projects = Path(projects or (Path.home() / "VideoStudio" / "projects"))
    slug = re.sub(r"[^a-z0-9]+", "-", x.lower()).strip("-") or "x"
    pp = None if project_dir else project_path(getattr(args, "project", None), projects)
    if pp is False:
        fail(f"met-me: bad project name: {args.project!r}")
    pd = Path(project_dir) if project_dir else (pp or projects / (time.strftime("%Y-%m-%d-") + "met-me-" + slug))
    write_project(spec, pd)
    say(f"[met-me] wrote {pd / 'video.json'} ({len(spec['scenes'])} scenes)")
    if getattr(args, "dry_run", False):
        say("[[done]] " + json.dumps({"project": str(pd), "video": None, "spec": str(pd / "video.json")}))
        return pd
    try:
        res = make(pd, log=say, progress=True)
    except MakeError as e:
        fail(f"met-me: {e}")
    if res["failed"]:
        say(f"[met-me] ⚠ the video was made ({res['video']}) but {len(res['failed'])} QA gate(s) failed: "
            + " | ".join(res["failed"][:3]) + f" — see {pd / 'qa' / 'report.md'}")
    say("[[done]] " + json.dumps({"project": str(pd), "video": res["video"], "spec": str(pd / "video.json"), "qa_ok": not res["failed"]}))
    return pd


def write_project(spec, out):
    d = Path(out).expanduser()
    (d / "assets").mkdir(parents=True, exist_ok=True)
    (d / "video.json").write_text(json.dumps(spec, indent=2))
    return d


def studio_cmd():
    return [str(Path.home() / "VideoStudio" / "bin" / "studio")]


def _run(cmd, d, log, progress, env):
    """Run one studio command; its output streams through (minus its own [[done]] line). -> (returncode, last lines)."""
    full = studio_cmd() + [cmd, str(d)] + (["--progress-json"] if progress else [])
    try:
        p = subprocess.Popen(full, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    except OSError as e:
        raise MakeError(f"cannot run studio {cmd}: {e}")
    tail = []
    for line in p.stdout:
        line = line.rstrip("\n")
        tail = (tail + [line])[-20:]
        if not line.startswith("[[done]]"):
            log(line)
    p.stdout.close()
    p.wait()
    return p.returncode, tail


def _why(tail):
    for line in reversed(tail):
        if "ERROR" in line or "error" in line.lower():
            return line.strip()[:240]
    return (tail[-1].strip()[:240] if tail else "no output")


def gate_lines(d):
    """failed QA lines of qa/report.md ('- [ ] ...')"""
    f = Path(d) / "qa" / "report.md"
    if not f.exists():
        return []
    return [ln[6:].strip() for ln in f.read_text().splitlines() if ln.startswith("- [ ] ")]


def flagged_scenes(d):
    """{scene index (0-based): [reasons]} for the per-shot scene3d gates (motion / framing) in qa/layout_issues.txt."""
    f = Path(d) / "qa" / "layout_issues.txt"
    out = {}
    if not f.exists():
        return out
    for line in f.read_text().splitlines():
        m = re.match(r"(motion|framing): .*? — (.*)$", line)
        if not m:
            continue
        for part in m.group(2).split("; "):
            n = re.match(r"scene (\d+)", part.strip())
            if n:
                out.setdefault(int(n.group(1)) - 1, []).append(f"{m.group(1)}: {part.strip()[:160]}")
    return out


STEP = {"medium": "full", "close": "medium", "full": "wide", "wide": "full", "address": "address", "over_shoulder": "wide"}


def repair_scene(spec, i, rnd):
    """One alternative for scene i's flagged shot (the cutaway, or the speaker shot of a speaker line), in this order by
    round: other side, a different angle, a step wider / closer shot type, the subject at a different place of the set.
    -> one-line description, or None when nothing is left to try."""
    sc = spec["scenes"][i]
    v = sc["visual"]
    sh = v["shots"][-1]
    if rnd == 0:
        sh["side"] = "left" if sh.get("side") != "left" else "right"
        return f"side {sh['side']}"
    if rnd == 1:
        old = sh.get("angle")
        sh["angle"] = 0 if old not in (None, 0) else 55
        if sh.get("camera") == "static":
            sh["camera"] = "glide"
        return f"angle {old if old is not None else 'auto'} -> {sh['angle']}"
    # find the world this scene plays in (the last scene at or before i that set up a cast)
    w = next((j for j in range(i, -1, -1) if spec["scenes"][j]["visual"].get("cast")), None)
    kind = (spec["scenes"][w]["visual"].get("set") or {}).get("kind") if w is not None else None
    if rnd == 2 and sh["shot"] != "address":
        old = sh["shot"]
        sh["shot"] = STEP.get(old, "full")
        sh.pop("zoom", None)
        sh.pop("angle", None)
        if sh["shot"] == "wide":
            sh["height"] = WIDE_HEIGHT
        else:
            sh.pop("height", None)
        return f"shot {old} -> {sh['shot']}"
    if w is not None and _places(kind):
        who = sh.get("subject")
        cast = spec["scenes"][w]["visual"]["cast"]
        c = next((c for c in cast if c.get("name") == who), None)
        used = {x.get("at") for x in cast}
        alt = [p for p in _places(kind) if p not in used and p != "speaker spot"]
        if c is not None and alt and w == i:
            old = c.get("at")
            c["at"] = alt[(rnd + i) % len(alt)]
            for a in v.get("actions") or []:   # a seat / walk target at the old place follows the person
                if a.get("who") == who and a.get("to") == old:
                    a["to"] = c["at"]
            return f"{who} moved {old} -> {c['at']}"
    return None


def make(d, log=print, progress=False, rounds=3, tag="met-me", sting=True):
    """tts → sting from the real closing-line time → preview (cheap) with up to `rounds` automatic repair rounds for any shot the
    motion / framing gates flag → full make (the rest of make reuses the tts cache).
    -> {"video": path, "failed": [failed QA lines]}; MakeError when a step fails outright."""
    import os
    d = Path(d)
    env = dict(os.environ, STUDIO_AGENT="1")
    rc, tail = _run("tts", d, log, progress, env)
    if rc != 0:
        raise MakeError(f"studio tts failed (exit {rc}): {_why(tail)}")
    try:
        _m = json.loads((d / "video.json").read_text()).get("music")
    except Exception:
        _m = None
    if sting and isinstance(_m, dict) and _m.get("file") == STING_FILE:   # only specs that still ask for the sting file; the audio profile's bed otherwise
        sys.path.insert(0, str(ENGINE))
        import music_sting
        st, total = music_sting.closing_start(d)
        music_sting.write_wav(d / STING_FILE, music_sting.synth_sting(total, st))
        log(f"[{tag}] sting at {st:.2f}s of {total:.2f}s")
    tries = {}
    for rnd in range(rounds + 1):
        rc, tail = _run("preview", d, lambda m: None, False, env)
        if rc not in (0, 2):
            raise MakeError(f"studio preview failed (exit {rc}): {_why(tail)}")
        bad = flagged_scenes(d)
        if not bad:
            if rnd:
                log(f"[{tag}] preview clean after {rnd} repair round(s)")
            break
        if rnd == rounds:
            log(f"[{tag}] ⚠ {len(bad)} scene(s) still flagged after {rounds} repair rounds: " + "; ".join(r[0] for r in bad.values())[:300])
            break
        spec = json.loads((d / "video.json").read_text())
        for i, why in sorted(bad.items()):
            if i >= len(spec["scenes"]):
                continue
            k = tries.get(i, 0)
            what = None
            while what is None and k < 5:
                what = repair_scene(spec, i, k)
                k += 1
            tries[i] = k
            log(f"[{tag}] repair round {rnd + 1}: scene {i + 1} ({why[0]}) -> " + (what or "no alternative left"))
        (d / "video.json").write_text(json.dumps(spec, indent=2))
    rc, tail = _run("make", d, log, progress, env)
    outs = sorted((d / "out").glob("*.mp4"), key=lambda f: f.stat().st_mtime)
    video = str(outs[-1]) if outs else None
    if rc not in (0, 2) or not video:
        raise MakeError(f"studio make failed (exit {rc}): {_why(tail)}" + ("" if video else " (no video was written)"))
    failed = gate_lines(d) if rc == 2 or gate_lines(d) else []
    try:
        spec = json.loads((d / "video.json").read_text())
    except Exception:
        spec = {}
    if isinstance(spec.get("neural"), (dict, bool)) and spec.get("neural"):
        # the optional AI-look stage (engine/neural, off by default): a new <title>-ai.mp4 beside the normal one, or one
        # printed line and the normal render when it is not installed / refused by memguard / fails
        if str(ENGINE) not in sys.path:
            sys.path.insert(0, str(ENGINE))
        import neural
        res = neural.run(d, video, log=lambda m: log(m), spec=spec)
        if res:
            video, failed = res["video"], failed + res["failed"]
    return {"video": video, "failed": failed}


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
    why_ps2 = ps2_status()
    print(look_line(why_ps2), file=sys.stderr)
    try:
        spec = make_spec(script, a.seed, look=LOOK if why_ps2 else PS2_LOOK)
    except ValueError as e:
        print(f"script rejected: {e}", file=sys.stderr)
        return 2
    if not a.out:
        print(json.dumps(spec, indent=2))
        return 0
    d = write_project(spec, a.out)
    print(f"wrote {d / 'video.json'} ({len(spec['scenes'])} scenes)")
    if a.make:
        try:
            res = make(d)
        except MakeError as e:
            print(f"met-me: {e}", file=sys.stderr)
            return 1
        if res["failed"]:
            print(f"met-me: video made ({res['video']}) but QA gates failed: " + " | ".join(res["failed"][:3]) + f" — see {d / 'qa' / 'report.md'}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

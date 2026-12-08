"""Low-poly staging for shorts: the scene3d vocabulary read live from engine/runtime/catalog.json (+ spec.md), and the
deterministic stage pass that turns a model's script+shot list into scene3d scenes with a motion guarantee.

Contract with the model: it may say anything; we keep only what the catalog knows. Unknown fields are dropped, unknown
values are mapped to the nearest known one (synonym table, then fuzzy match), and nothing here is ever fatal.
Motion numbers come from docs/research/lowpoly-trends.md §C (via the preset's global_rules.motion_targets).
"""
import difflib
import json
import math
import re
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
CATALOG = ENGINE / "runtime" / "catalog.json"
SPEC_MD = ENGINE.parent / "skills" / "video-studio" / "references" / "spec.md"

# ---------------------------------------------------------------- built-in fallbacks (today's runtime)
DEFAULTS = {
    "verbs": ["walk", "run", "sneak", "backwards", "hop", "fly", "teleport", "turn", "look", "wave", "point", "show", "shrug", "nod",
              "shake_head", "laugh", "cheer", "clap", "facepalm", "cry", "think", "stretch", "bow", "crouch", "stomp", "panic", "spin",
              "jump", "fall", "get_up", "sit", "lie", "sleep", "talk", "bubble", "react", "carry", "drop", "wear", "phone", "read",
              "type", "eat", "drink", "dance", "vanish", "appear", "idle"],
    "shot": ["wide", "full", "medium", "close", "over_shoulder", "top_down", "tracking", "insert", "iso"],
    "camera": ["glide", "push", "pull", "orbit", "drone", "rise", "static", "handheld", "snap"],
    "angle": ["front", "side", "back", "low", "high"],
    "kind": ["town", "room"],
    "room": ["bedroom", "kitchen", "living", "classroom", "office"],
    "time": ["day", "morning", "golden", "dusk", "night", "dawn", "overcast"],
    "weather": ["rain", "snow"],
    "world": ["seaside", "meadow", "terracotta", "lilac", "snow"],
    "body": ["base", "round", "slim", "tall", "broad", "kid", "elder"],
    "hair": ["short", "bob", "long", "bun", "ponytail", "spiky", "curly", "afro", "bald"],
    "hat": ["cap", "beanie", "tophat", "chef", "hardhat", "beret", "crown", "party", "bucket", "cowboy", "helmet"],
    "accessory": ["glasses", "sunglasses", "scarf", "backpack", "apron", "tie", "bowtie", "mustache", "beard", "badge", "cape"],
    "items": ["fish", "phone", "cup", "book", "card", "umbrella", "balloon", "baguette", "box", "briefcase", "ball", "flower", "sign",
              "laptop", "broom", "icecream", "banana", "newspaper", "trophy", "key", "guitar", "pizza", "apple", "lantern", "kettle", "plant"],
    "expr": ["neutral", "happy", "smug", "bored", "deadpan", "confused", "shock", "surprised", "panic", "angry", "sad", "determined",
             "sleepy", "asleep", "in_love", "laugh", "disgusted", "proud"],
    "style": ["toon", "flat"],
}
ROBUST_DEFAULT = ["walk", "run", "turn", "look", "wave", "point", "show", "shrug", "nod", "shake_head", "laugh", "cheer", "clap",
                  "facepalm", "talk", "react", "sit", "jump", "dance", "carry", "phone", "read", "type"]
ROOM_PLACES = {"bedroom": ["bed", "desk", "window"], "kitchen": ["stove", "fridge", "table"], "living": ["couch", "window", "table"],
               "classroom": ["board", "desks", "window"], "office": ["desk", "window", "board"]}
TOWN_PLACES = ["street", "bus stop", "plaza", "town hall", "crosswalk"]

# words the model likes -> the nearest thing the engine may know (only used when the exact word is not in the catalog)
SYN = {
    "verbs": {"flex": ["flex", "cheer"], "lift": ["lift", "cheer"], "pitch": ["pitch", "talk", "point"], "count_money": ["count_money", "show"],
              "throw_money": ["throw_money", "throw", "cheer"], "drive": ["drive", "walk"], "walk_and_talk": ["walk_and_talk", "walk"],
              "mic_drop": ["mic_drop", "drop"], "montage": ["montage", "dance"], "slowmo": ["slowmo", "react"], "freeze_frame": ["freeze_frame", "react"],
              "nod_along": ["nod"], "speak": ["talk"], "say": ["talk"], "explain": ["talk", "point"], "present": ["pitch", "point"],
              "gesture": ["point"], "celebrate": ["cheer"], "smile": ["react"], "frown": ["react"], "gasp": ["react"], "stare": ["look"],
              "glance": ["look"], "sigh": ["shrug"], "sprint": ["run"], "jog": ["run"], "stroll": ["walk"], "enter": ["walk"],
              "exit": ["walk"], "leave": ["walk"], "approach": ["walk"], "hand": ["show"], "give": ["show"], "offer": ["show"],
              "hold": ["carry"], "grab": ["carry"], "pick_up": ["carry"], "text": ["phone"], "call": ["phone"], "scroll": ["phone"],
              "write": ["type"], "code": ["type"], "work": ["type"], "study": ["read"], "shiver": ["panic"], "freeze": ["panic"],
              "trip": ["fall"], "collapse": ["fall"], "faint": ["fall"], "nap": ["sleep"], "yawn": ["stretch"], "punch": ["stomp"],
              "high_five": ["clap"], "applaud": ["clap"], "bow_down": ["bow"], "kneel": ["crouch"], "hide": ["crouch"], "sneak": ["sneak", "walk"],
              "flip": ["spin"], "plunge": ["sit"], "squat": ["crouch"], "pushup": ["crouch"], "jumping_jack": ["jump"], "lift_weights": ["lift", "cheer"],
              "point_at_camera": ["point"], "look_at_camera": ["look"], "address": ["talk"], "monologue": ["talk"], "shrugs": ["shrug"]},
    "shot": {"closeup": "close", "close_up": "close", "extreme_close": "close", "ecu": "close", "medium_close": "medium", "two_shot": "medium",
             "establishing": "wide", "long": "wide", "aerial": "top_down", "overhead": "top_down", "pov": "over_shoulder", "ots": "over_shoulder",
             "follow": "tracking", "chase": "tracking", "dolly": "tracking", "detail": "insert", "isometric": "iso", "full_body": "full",
             "address": "address", "to_camera": "address", "talking_head": "address"},
    "camera": {"push_in": "push", "dolly_in": "push", "zoom_in": "push", "pull_out": "pull", "zoom_out": "pull", "pan": "glide",
               "track": "glide", "crane": "rise", "fixed": "static", "locked": "static", "shake": "handheld", "whip": "snap", "snap_zoom": "snap",
               "spin": "orbit", "arc": "orbit"},
    "expr": {"excited": "happy", "joy": "happy", "confident": "smug", "serious": "determined", "focused": "determined", "scared": "panic",
             "afraid": "panic", "nervous": "panic", "tired": "sleepy", "annoyed": "angry", "furious": "angry", "shocked": "shock",
             "surprise": "surprised", "awkward": "confused", "embarrassed": "sad", "cringe": "disgusted", "blank": "deadpan", "neutral_face": "neutral"},
}
# hustle / campus / town wishes -> today's sets
SET_FALLBACK = {
    "office": {"kind": "room", "room": "office"}, "boardroom": {"kind": "room", "room": "office", "time": "dusk"},
    "trading_floor": {"kind": "room", "room": "office"}, "elevator": {"kind": "room", "room": "office"},
    "podcast": {"kind": "room", "room": "office", "time": "night"}, "gym": {"kind": "room", "room": "living"},
    "mansion": {"kind": "room", "room": "living", "time": "golden"}, "garage": {"kind": "town", "time": "night"},
    "downtown": {"kind": "town", "time": "dusk"}, "cafe": {"kind": "town", "shops": ["Café"]}, "coffee_chat": {"kind": "town", "shops": ["Café"]},
    "bedroom_5am": {"kind": "room", "room": "bedroom", "time": "dawn"}, "bedroom": {"kind": "room", "room": "bedroom"},
    "dorm_room": {"kind": "room", "room": "bedroom", "time": "night"}, "kitchen": {"kind": "room", "room": "kitchen"},
    "classroom": {"kind": "room", "room": "classroom"}, "lecture_hall": {"kind": "room", "room": "classroom"},
    "library": {"kind": "room", "room": "classroom", "time": "dusk"}, "career_fair": {"kind": "room", "room": "office"},
    "campus": {"kind": "town", "time": "golden"}, "town": {"kind": "town", "time": "golden"}, "living": {"kind": "room", "room": "living"},
}
# cast presets -> explicit wardrobe when the runtime has no `preset` field yet
PRESET_LOOK = {
    "hustler": {"body": "broad", "hair": "short", "accessory": ["sunglasses", "tie"], "top": "#1f1f24", "holds": "phone"},
    "ceo": {"body": "tall", "hair": "short", "accessory": ["tie", "glasses"], "top": "#2c3e66", "holds": "briefcase"},
    "founder": {"body": "slim", "hair": "spiky", "accessory": ["glasses"], "top": "#59606b", "holds": "laptop"},
    "intern": {"body": "slim", "hair": "curly", "accessory": ["backpack", "badge"], "top": "#e0a33a", "holds": "cup"},
    "gymbro": {"body": "broad", "hair": "bald", "accessory": ["sunglasses"], "top": "#c43d3d"},
    "podcaster": {"body": "round", "hair": "long", "hat": "cap", "accessory": ["beard"], "top": "#3c8db3"},
    "investor": {"body": "elder", "hair": "short", "hair_color": "#d8d4cc", "accessory": ["glasses", "bowtie"], "top": "#3d3a36"},
    "npc": {"body": "base", "hair": "bob", "top": "#7a9a5a"},
    "kid": {"body": "kid", "hair": "spiky", "top": "#3c8db3", "accessory": ["backpack"]},
    "elder": {"body": "elder", "hair": "bun", "hair_color": "#e8e4dc", "accessory": ["glasses"], "top": "#c9567a"},
    "shopkeeper": {"body": "round", "hat": "chef", "accessory": ["apron", "mustache"]},
    "mayor": {"body": "round", "hat": "tophat", "accessory": ["bowtie", "badge"], "top": "#2a2a2a"},
    "anchor": {"body": "tall", "hair": "short", "accessory": ["tie"], "top": "#283b5e", "holds": "newspaper"},
    "reporter": {"body": "slim", "hair": "ponytail", "top": "#b8553a", "holds": "phone"},
    "teacher": {"body": "tall", "hair": "bun", "accessory": ["glasses"], "top": "#6b4f8a", "holds": "book"},
    "friend": {"body": "base", "hair": "afro", "top": "#4f9a6b"},
    "professor": {"body": "elder", "hair": "short", "hair_color": "#cfcac0", "accessory": ["glasses", "beard"], "top": "#5a4636", "holds": "book"},
    "trader": {"body": "broad", "hair": "short", "accessory": ["tie"], "top": "#2f4a7a", "holds": "phone"},
    "analyst": {"body": "slim", "hair": "short", "accessory": ["tie"], "top": "#2c3e50", "holds": "laptop"},
    "dean": {"body": "elder", "hair": "short", "accessory": ["glasses", "bowtie"], "top": "#3a2a4a"},
    "student": {"body": "slim", "hair": "curly", "accessory": ["backpack"], "top": "#9a3b3b", "holds": "book"},
    "recruiter": {"body": "base", "hair": "bob", "accessory": ["badge"], "top": "#3c6e8f", "holds": "card"},
    "banker": {"body": "tall", "hair": "short", "accessory": ["tie"], "top": "#1d2a3a", "holds": "briefcase"},
}
# characteristic business per preset (verbs tried in order, first the catalog knows wins)
BUSINESS = {
    "hustler": ["flex", "phone", "point", "count_money", "cheer"], "ceo": ["type", "phone", "point", "pitch"], "founder": ["type", "pitch", "point", "phone"],
    "intern": ["carry", "nod", "type", "phone"], "gymbro": ["lift", "flex", "cheer", "jump"], "podcaster": ["talk", "laugh", "nod", "point"],
    "investor": ["read", "shake_head", "nod", "look"], "npc": ["wave", "nod", "look"], "kid": ["wave", "jump", "point"], "elder": ["nod", "read", "wave"],
    "shopkeeper": ["nod", "show", "wave"], "mayor": ["wave", "clap", "point"], "anchor": ["read", "talk", "nod"], "reporter": ["talk", "point", "phone"],
    "teacher": ["point", "read", "shake_head"], "professor": ["point", "read", "shake_head"], "trader": ["phone", "point", "type"],
    "analyst": ["type", "phone", "nod"], "dean": ["clap", "wave", "nod"], "student": ["read", "type", "phone"], "recruiter": ["nod", "show", "type"],
    "banker": ["phone", "type", "nod"], "friend": ["laugh", "nod", "wave"],
}
REACT = ["react", "look", "nod", "shrug", "shake_head", "laugh", "facepalm"]
MOVING_CAMS = ["push", "glide", "orbit", "pull", "handheld", "rise", "drone"]
SHOT_ROTATION = ["medium", "close", "wide", "over_shoulder", "tracking", "full", "close", "medium", "iso", "insert", "top_down"]
SAFE_TEXT = re.compile(r"[<>{}`\\]|javascript:|https?://|www\.|file:|data:", re.I)


def clean_text(s, n=None):
    s = SAFE_TEXT.sub("", str(s or "")).replace("\n", " ").strip()
    s = re.sub(r"\s+", " ", s)
    if n:
        s = " ".join(s.split()[:n])
    return s


def _norm(x):
    return re.sub(r"[^a-z0-9]+", "_", str(x or "").strip().lower()).strip("_")


# ---------------------------------------------------------------- vocabulary from the live catalog
VEHICLE_KINDS = ["car", "supercar", "van", "scooter", "bus", "taxi", "bike", "cart"]


class Vocab:
    def __init__(self):
        self.v = {k: list(v) for k, v in DEFAULTS.items()}
        self.fields = {}            # scene3d field name -> desc (what the runtime accepts at the visual level)
        self.robust = list(ROBUST_DEFAULT)
        self.hud_fields, self.hud_robust = {}, []
        self.extra = {}             # new vocabularies: look, hud, preset, sets, frame, pace, cast_style
        self.source = "builtin"
        self._load()

    def _parse_desc(self, desc, into, prefix=""):
        """'shot: wide|full|medium' and '[glasses|sunglasses]' -> lists, merged into `into`."""
        for m in re.finditer(r"([A-Za-z_]+)\s*:\s*\[?([A-Za-z0-9_\-:/]+(?:\s*\|\s*[A-Za-z0-9_\-:/]+)+)\]?", desc or ""):
            key = prefix + m.group(1).lower()
            vals = [x.strip() for x in m.group(2).split("|") if x.strip()]
            cur = into.setdefault(key, [])
            for x in vals:
                if x not in cur:
                    cur.append(x)

    FIELD_KEYS = {"set": {"kind": "kind", "room": "room", "time": "time", "weather": "weather", "world": "world", "palette": "world",
                          "look": "look", "frame": "frame"},
                  "cast": {"body": "body", "hair": "hair", "hat": "hat", "accessory": "accessory", "kind": "animal", "preset": "preset",
                           "style": "cast_style", "holds": "items", "item": "items", "items": "items", "wardrobe": "wardrobe", "face": "expr"},
                  "shots": {"shot": "shot", "camera": "camera", "angle": "angle"},
                  "actions": {"do": "verbs", "verb": "verbs", "expr": "expr", "item": "items"},
                  "hud": {"kind": "hud"}, "crowd": {}, "stickers": {"style": "sticker_style"}}

    def _own_values(self, f):
        """Values a field lists for itself: an enum, or 'desc: a (…) | b (…) | c' (look, frame, pace, style)."""
        if isinstance(f.get("enum"), list):
            return [str(x) for x in f["enum"]]
        d = f.get("desc", "")
        if "|" not in d:
            return []
        body = d.split(":", 1)[1] if ":" in d.split("|")[0] else d
        out = []
        for piece in body.split("|"):
            if "{" in piece:
                break
            m = re.match(r"\s*['\"]?([A-Za-z0-9:_\-]+)", piece)
            if m and not piece.strip().startswith("{"):
                out.append(m.group(1).strip("'\""))
        return [x for x in out if len(x) > 1 or ":" in x]

    def _hud_kinds(self, f):
        """hud desc 'mission {title, sub} | money {from, to, prefix} | … | letterbox' -> {kind: [fields]}."""
        d = f.get("desc", "")
        kinds = {}
        for m in re.finditer(r"(?:^|\|)\s*([a-z_]+)\s*(\{([^}]*)\})?", d.split(":", 1)[1] if ":" in d else d):
            k = m.group(1)
            if k in ("each", "item", "max", "robust", "kind", "cue", "at", "dur", "color"):
                continue
            kinds[k] = [x.strip() for x in (m.group(3) or "").split(",") if x.strip()]
        return kinds

    def _load(self):
        parsed = {}
        try:
            md = SPEC_MD.read_text()
            sec = md[md.find("### `scene3d`"):]
            nxt = sec.find("\n### ", 5)
            sec = sec[:nxt] if nxt > 0 else sec
            m = re.search(r"\*\*Verbs:\*\*(.+?)Expressions:([^\n]+)", sec, re.S)
            if m:
                parsed["verbs"] = [w for w in re.findall(r"\*{0,2}([a-z_]{2,})\*{0,2}", re.sub(r"\([^)]*\)", "", m.group(1)))]
                parsed["expr"] = re.findall(r"[a-z_]{2,}", m.group(2))
            m = re.search(r"Items:\s*([a-z ]+)\.", sec)
            if m:
                parsed["items"] = m.group(1).split()
            self.source = "spec.md"
        except Exception:
            pass
        try:
            cat = json.loads(CATALOG.read_text())
            t = next(x for x in (cat.get("types") or []) if x.get("type") == "scene3d")
            self.source = "catalog.json"
        except Exception:
            t = None
        if t:
            self.robust = list(t.get("robust_verbs") or self.robust)
            for k, f in (t.get("fields") or {}).items():
                f = f if isinstance(f, dict) else {"desc": str(f)}
                self.fields[k] = f
                d = {}
                self._parse_desc(f.get("desc", ""), d)
                for sub, key in self.FIELD_KEYS.get(k, {}).items():
                    if d.get(sub):
                        parsed.setdefault(key, [])
                        parsed[key] += [x for x in d[sub] if x not in parsed[key]]
                if k == "hud":
                    self.hud_fields = self._hud_kinds(f)
                    if self.hud_fields:
                        self.extra["hud"] = list(self.hud_fields)
                    self.hud_robust = list(f.get("robust_kinds") or [])
                elif k not in self.FIELD_KEYS:
                    own = self._own_values(f)
                    if own:
                        self.extra[k] = own
            # structured lists the runtime may add on the type (sets, presets, verbs, hud_kinds, looks, places…)
            for k, x in t.items():
                if k in ("type", "use_for", "fields", "example", "robust_for_local", "robust_verbs"):
                    continue
                names = x if isinstance(x, list) else list(x) if isinstance(x, dict) else []
                names = [i if isinstance(i, str) else (i.get("name") or i.get("id")) if isinstance(i, dict) else None for i in names]
                names = [i for i in names if isinstance(i, str)]
                if names:
                    key = {"verbs": "verbs", "sets": "sets", "presets": "preset", "cast_presets": "preset", "hud_kinds": "hud", "looks": "look",
                           "shots": "shot", "cameras": "camera", "items": "items", "expressions": "expr", "places": "places"}.get(_norm(k), _norm(k))
                    parsed.setdefault(key, [])
                    parsed[key] += [i for i in names if i not in parsed[key]]
        for k, vals in parsed.items():
            if k in self.v:
                if k == "verbs":
                    self.v[k] = list(dict.fromkeys(vals + self.robust + self.v[k]))
                else:
                    self.v[k] += [x for x in vals if x not in self.v[k]]
            else:
                self.extra.setdefault(k, [])
                self.extra[k] += [x for x in vals if x not in self.extra[k]]
        self.v["verbs"] = list(dict.fromkeys(self.v["verbs"] + self.robust))
        # Named set kinds. The set desc also lists vehicle kinds ("vehicles: [{kind: car|supercar|…}]"), which the generic
        # "kind: a|b" parse merged into `kind`: the old code then offered cars and scooters as SETS. Sets come from the
        # catalog's structured `set_kinds` (plus the desc's "More kinds" sentence); vehicle kinds are kept apart.
        veh = set(VEHICLE_KINDS)
        if t:
            for m in re.finditer(r"\{\s*kind\s*:\s*([a-z_|]+)", (t.get("fields") or {}).get("set", {}).get("desc", "") if isinstance((t.get("fields") or {}).get("set"), dict) else ""):
                vals = m.group(1).split("|")
                if "car" in vals:
                    veh |= set(vals)
        self.v["kind"] = [k for k in self.v["kind"] if k not in veh] or ["town", "room"]
        self.extra["vehicles"] = sorted(veh)
        named = list(self.extra.get("set_kinds") or [])
        try:
            sd = (t or {}).get("fields", {}).get("set", {}).get("desc", "") if t else ""
            m = re.search(r"More kinds[^:]*:\s*([a-z_ ]+?)\s*(?:—|-{1,2}|\.|$)", sd)
            if m:
                named += [x for x in m.group(1).split() if x not in named]
        except Exception:
            pass
        named = [k for k in named if k not in veh and k not in ("town", "room")]
        self.extra["sets"] = list(dict.fromkeys(named))
        # "items also a|b|c", "faces also …" in the cast desc: extra values the generic parse misses
        if t:
            cd = ((t.get("fields") or {}).get("cast") or {}).get("desc", "") if isinstance((t.get("fields") or {}).get("cast"), dict) else ""
            for key, target in (("items", "items"), ("faces", "expr")):
                mm = re.search(key + r" also ([a-z_|]+)", cd)
                if mm:
                    self.v[target] += [x for x in mm.group(1).split("|") if x and x not in self.v[target]]
        if self.extra.get("look") is None and "look" in parsed:
            self.extra["look"] = parsed["look"]
        self.places = {}
        if t and isinstance(t.get("set_kinds"), dict):
            self.places = {k: [p for p in v if isinstance(p, str) and not p.startswith("<")] for k, v in t["set_kinds"].items()}

    # -- lookups
    def has_field(self, name):
        return name in self.fields

    def values(self, key):
        return self.v.get(key) or self.extra.get(key) or []

    def nearest(self, key, value, default=None, robust=False):
        if value is None:
            return default
        pool = self.robust if (robust and key == "verbs") else self.values(key)
        allv = self.values(key)
        w = _norm(value)
        if not w:
            return default
        if w in allv:
            return w if (not robust or w in pool or key != "verbs") else self._syn(key, w, pool) or w
        s = self._syn(key, w, allv)
        if s:
            return s
        m = difflib.get_close_matches(w, allv, n=1, cutoff=0.72)
        return m[0] if m else default

    def _syn(self, key, w, pool):
        syn = SYN.get(key, {}).get(w)
        if syn is None:
            return None
        for cand in ([syn] if isinstance(syn, str) else syn):
            if cand in pool:
                return cand
        return None

    def verb(self, v, default="react"):
        return self.nearest("verbs", v, default=default)

    def first_known(self, verbs, default="react"):
        for x in verbs:
            if x in self.values("verbs"):
                return x
        return default

    def summary(self):
        return {"source": self.source, "verbs": len(self.values("verbs")), "robust": len(self.robust), "shots": self.values("shot"),
                "extra": {k: v[:20] for k, v in self.extra.items()}, "fields": sorted(self.fields)}


# ---------------------------------------------------------------- premise props -> what the renderer can show
# World furniture / kit the runtime builds procedurally (46c s3Furn + S3SET_KIT_KINDS; visual.props [{kind, at, text}]).
WORLD_PROPS = ["bed", "desk", "chair", "couch", "shelf", "counter", "fridge", "stove", "table", "tv", "rug", "plant", "lamp", "desklamp",
               "monitor", "board", "window", "door", "poster", "cooler", "clock", "whiteboard", "pingpong", "snackwall", "standdesk",
               "beanbag", "squatrack", "gbench", "treadmill", "punchbag", "armchair", "boommic", "onair", "cafetable", "stool", "espresso",
               "pastry", "alarm", "lectern", "bookshelf", "booth", "boardtable", "teller", "vault", "atm", "gateseats", "lounger", "palm",
               "cartfood", "trafficlight", "streetlamp", "stall", "printer", "moneygun", "confetticannon", "snowmachine", "leafblower", "banner"]
PILE_KINDS = ["cash", "paper", "snow", "foam", "leaves"]
SPRAY_KINDS = ["foam", "snow", "confetti", "cash", "paper", "water"]
ANIMALS = {"bird": "seagull", "pigeon": "seagull", "seagull": "seagull", "gull": "seagull", "duck": "seagull", "crow": "seagull",
           "dog": "dog", "puppy": "dog", "cat": "cat", "kitten": "cat", "rat": "rat", "mouse": "rat", "goat": "goat"}
# a premise noun -> (mode, value). mode: item (held), world (placed furniture), pile, spray, vehicle, animal
PROP_SYN = {
    "money": ("item", "cash"), "dollar": ("item", "cash"), "dollars": ("item", "cash"), "bill": ("item", "cash"), "bills": ("item", "cash"),
    "coin": ("item", "cash"), "coins": ("item", "cash"), "rent": ("item", "cash"), "cash": ("item", "cash"), "wallet": ("item", "cash"),
    "paycheck": ("item", "cash"), "salary": ("item", "cash"), "tip": ("item", "cash"), "tips": ("item", "cash"),
    "coffee": ("item", "coffee"), "latte": ("item", "coffee"), "espresso": ("item", "coffee"), "tea": ("item", "cup"), "mug": ("item", "cup"),
    "lemonade": ("item", "cup"), "juice": ("item", "cup"), "soda": ("item", "cup"), "drink": ("item", "cup"), "smoothie": ("item", "shaker"),
    "bottle": ("item", "energy"), "protein": ("item", "shaker"), "shake": ("item", "shaker"), "energy": ("item", "energy"),
    "phone": ("item", "phone"), "smartphone": ("item", "phone"), "cellphone": ("item", "phone"), "text": ("item", "phone"),
    "laptop": ("item", "laptop"), "computer": ("item", "laptop"), "spreadsheet": ("item", "laptop"), "app": ("item", "laptop"),
    "email": ("item", "laptop"), "website": ("item", "laptop"), "slides": ("item", "laptop"), "deck": ("item", "laptop"),
    "resume": ("item", "clipboard"), "resumes": ("item", "clipboard"), "cv": ("item", "clipboard"), "form": ("item", "clipboard"),
    "forms": ("item", "clipboard"), "contract": ("item", "clipboard"), "application": ("item", "clipboard"), "invoice": ("item", "clipboard"),
    "receipt": ("item", "clipboard"), "receipts": ("pile", "paper"), "paperwork": ("pile", "paper"), "paper": ("pile", "paper"),
    "papers": ("pile", "paper"), "document": ("item", "clipboard"), "clipboard": ("item", "clipboard"), "permit": ("item", "clipboard"),
    "pen": ("item", "marker"), "pens": ("item", "marker"), "pencil": ("item", "marker"), "marker": ("item", "marker"),
    "microphone": ("item", "mic"), "mic": ("item", "mic"), "book": ("item", "book"), "manual": ("item", "book"), "textbook": ("item", "book"),
    "guidebook": ("item", "book"), "rulebook": ("item", "book"), "journal": ("item", "mindset"), "planner": ("item", "mindset"),
    "card": ("item", "card"), "cards": ("item", "card"), "badge": ("item", "card"), "lanyard": ("item", "card"), "ticket": ("item", "card"),
    "tickets": ("item", "card"), "coupon": ("item", "card"), "coupons": ("item", "card"), "flyer": ("item", "card"), "flyers": ("item", "card"),
    "brochure": ("item", "card"), "sticker": ("item", "card"), "stickers": ("item", "card"),
    "briefcase": ("item", "briefcase"), "bag": ("item", "briefcase"), "suitcase": ("item", "briefcase"), "tote": ("item", "briefcase"),
    "key": ("item", "key"), "keys": ("item", "key"), "carkeys": ("item", "carkeys"),
    "dumbbell": ("item", "dumbbell"), "weights": ("item", "dumbbell"), "kettlebell": ("item", "dumbbell"),
    "trophy": ("item", "trophy"), "award": ("item", "trophy"), "medal": ("item", "trophy"), "prize": ("item", "trophy"),
    "sign": ("item", "sign"), "placard": ("item", "sign"), "umbrella": ("item", "umbrella"), "balloon": ("item", "balloon"),
    "balloons": ("item", "balloon"), "pizza": ("item", "pizza"), "apple": ("item", "apple"), "banana": ("item", "banana"),
    "bread": ("item", "baguette"), "baguette": ("item", "baguette"), "fish": ("item", "fish"), "flower": ("item", "flower"),
    "flowers": ("item", "flower"), "bouquet": ("item", "flower"), "broom": ("item", "broom"), "mop": ("item", "broom"),
    "icecream": ("item", "icecream"), "newspaper": ("item", "newspaper"), "magazine": ("item", "newspaper"), "guitar": ("item", "guitar"),
    "lantern": ("item", "lantern"), "flashlight": ("item", "lantern"), "torch": ("item", "lantern"), "kettle": ("item", "kettle"),
    "box": ("item", "box"), "package": ("item", "box"), "parcel": ("item", "box"), "gift": ("item", "box"), "present": ("item", "box"),
    "crate": ("item", "box"), "ball": ("item", "ball"), "cup": ("item", "cup"), "freebie": ("item", "box"), "freebies": ("item", "box"),
    "swag": ("item", "box"), "stapler": ("item", "box"), "cookie": ("item", "pizza"), "cookies": ("item", "pizza"), "cake": ("item", "pizza"),
    "alarm": ("world", "alarm"), "clock": ("world", "clock"), "whiteboard": ("world", "whiteboard"), "chalkboard": ("world", "board"),
    "desk": ("world", "desk"), "chair": ("world", "chair"), "couch": ("world", "couch"), "sofa": ("world", "couch"), "bed": ("world", "bed"),
    "fridge": ("world", "fridge"), "stove": ("world", "stove"), "oven": ("world", "stove"), "table": ("world", "table"),
    "tv": ("world", "tv"), "television": ("world", "tv"), "printer": ("world", "printer"), "copier": ("world", "printer"),
    "atm": ("world", "atm"), "vault": ("world", "vault"), "safe": ("world", "vault"), "podium": ("world", "lectern"),
    "lectern": ("world", "lectern"), "treadmill": ("world", "treadmill"), "bench": ("world", "gbench"), "booth": ("world", "booth"),
    "booths": ("world", "booth"), "kiosk": ("world", "booth"), "stand": ("world", "stall"), "stall": ("world", "stall"),
    "cart": ("world", "cartfood"), "hotdog": ("world", "cartfood"), "banner": ("world", "banner"), "poster": ("world", "poster"),
    "plant": ("world", "plant"), "lamp": ("world", "lamp"), "monitor": ("world", "monitor"), "shelf": ("world", "shelf"),
    "bookshelf": ("world", "bookshelf"), "counter": ("world", "counter"), "door": ("world", "door"), "window": ("world", "window"),
    "rug": ("world", "rug"), "punchbag": ("world", "punchbag"), "beanbag": ("world", "beanbag"), "trafficlight": ("world", "trafficlight"),
    "streetlight": ("world", "streetlamp"), "streetlamp": ("world", "streetlamp"), "moneygun": ("world", "moneygun"),
    "cannon": ("world", "confetticannon"), "snowmachine": ("world", "snowmachine"), "leafblower": ("world", "leafblower"),
    "pastry": ("world", "pastry"), "pastries": ("world", "pastry"), "donut": ("world", "pastry"), "donuts": ("world", "pastry"),
    "confetti": ("spray", "confetti"), "foam": ("spray", "foam"), "bubbles": ("spray", "foam"), "water": ("spray", "water"),
    "snow": ("pile", "snow"), "leaves": ("pile", "leaves"),
    "car": ("vehicle", "car"), "sedan": ("vehicle", "car"), "supercar": ("vehicle", "supercar"), "lambo": ("vehicle", "supercar"),
    "sportscar": ("vehicle", "supercar"), "van": ("vehicle", "van"), "truck": ("vehicle", "van"), "bus": ("vehicle", "bus"),
    "taxi": ("vehicle", "taxi"), "cab": ("vehicle", "taxi"), "bike": ("vehicle", "bike"), "bicycle": ("vehicle", "bike"),
    "scooter": ("vehicle", "scooter"), "golfcart": ("vehicle", "cart"),
}


def _sing(w):
    w = _norm(w)
    for suf, rep in (("ies", "y"), ("ses", "s"), ("s", "")):
        if w.endswith(suf) and len(w) > len(suf) + 2 and w not in PROP_SYN:
            return w[: -len(suf)] + rep
    return w


def map_prop(name, vocab):
    """A premise noun ('stack of resumes', 'golf cart') -> {name, mode, value, exact, shown} the renderer can show.
    exact=False means the nearest available thing stands in (the writer adapts the line; staging records a warning)."""
    raw = clean_text(name, 6)
    toks = [_norm(x) for x in re.findall(r"[A-Za-z]+", raw.lower())]
    joined = "".join(toks)
    items = set(vocab.values("items"))
    cands = [joined, "_".join(toks)] + [_sing(t) for t in reversed(toks)] + list(reversed(toks))
    for c in cands:
        if not c:
            continue
        if c in ANIMALS:
            return {"name": raw, "mode": "animal", "value": ANIMALS[c], "exact": True, "shown": raw}
        if c in PROP_SYN:
            mode, val = PROP_SYN[c]
            if re.search(r"\b(pile|stack|heap|mountain|tower)s?\s+of\b", raw.lower()) and val in ("cash", "clipboard", "card"):
                mode, val = "pile", "cash" if val == "cash" else "paper"
            if mode == "item" and val not in items:
                continue
            return {"name": raw, "mode": mode, "value": val, "exact": c in (joined, toks[-1] if toks else "", _sing(toks[-1]) if toks else ""), "shown": raw}
        if c in items:
            return {"name": raw, "mode": "item", "value": c, "exact": True, "shown": raw}
        if c in WORLD_PROPS:
            return {"name": raw, "mode": "world", "value": c, "exact": True, "shown": raw}
    m = difflib.get_close_matches(_sing(toks[-1]) if toks else "", list(items) + list(PROP_SYN), n=1, cutoff=0.8)
    if m:
        mode, val = PROP_SYN.get(m[0], ("item", m[0]))
        return {"name": raw, "mode": mode, "value": val, "exact": False, "shown": val}
    return {"name": raw, "mode": "sticker", "value": raw.upper()[:18], "exact": False, "shown": "a label"}


def prop_menu(vocab):
    """Short list of nouns the renderer shows well, for premise/script prompts."""
    held = [x for x in vocab.values("items") if x not in ("mindset", "carkeys", "energy", "shaker", "cashcase")]
    world = ["alarm clock", "whiteboard", "desk", "couch", "fridge", "printer", "atm", "vault", "podium", "treadmill", "booth", "food cart",
             "market stall", "banner", "poster", "office plant", "espresso machine", "money gun", "confetti cannon", "snow machine"]
    other = ["pile of cash", "pile of paper", "pile of snow", "foam spray", "confetti", "car", "supercar", "van", "bus", "taxi", "bike",
             "scooter", "golf cart", "pigeon", "dog", "cat", "goat", "rat"]
    return held + world + other


# ---------------------------------------------------------------- story setting -> the nearest set the runtime has
# (keywords, set dict, what is missing when this is only a stand-in). First match by score wins; topic words count 3x.
SETTINGS = [
    (r"bridge|bridges|suspension|span|girder", {"kind": "beach", "time": "day"}, "bridge"),
    (r"river|canal|harbou?r|dock|pier|port|ship|boat|ferry|lake|dam|flood|wave|tide|sea|ocean|coast|water", {"kind": "beach", "time": "day"}, "river/harbour"),
    (r"beach|sand|shore", {"kind": "beach"}, None),
    (r"kitchen|cook|cooking|bake|baking|oven|recipe|chef|molasses|syrup|candy|sugar|food|egg", {"kind": "room", "room": "kitchen"}, None),
    (r"lab|laboratory|experiment|chemist|chemical|physicist|scientist|reactor", {"kind": "classroom"}, "laboratory"),
    (r"factory|plant|mill|warehouse|foundry|brewery|tank|refinery|mine|mining", {"kind": "garage", "time": "dusk"}, "factory/warehouse"),
    (r"skyscraper|tower|facade|building|street|city|downtown|sidewalk|pavement", {"kind": "downtown", "time": "day"}, None),
    (r"airport|plane|flight|aircraft|pilot|airline|runway", {"kind": "airport"}, None),
    (r"train|railway|railroad|station|subway|tram|locomotive", {"kind": "town", "time": "day"}, "train station"),
    (r"car|cars|road|highway|traffic|parking|driver|motor", {"kind": "parking_lot"}, None),
    (r"bank|vault|money|coins?|currency|mint", {"kind": "bank"}, None),
    (r"office|company|clerk|computer|software|email|server|data", {"kind": "office"}, None),
    (r"university|college|campus|student|professor", {"kind": "campus", "time": "golden"}, None),
    (r"school|classroom|teacher|exam|lesson", {"kind": "classroom"}, None),
    (r"library|books?|librar", {"kind": "library"}, None),
    (r"roof|rooftop", {"kind": "rooftop"}, None),
    (r"gym|exercise|workout|athlete", {"kind": "gym"}, None),
    (r"house|home|bedroom|garden|lawn|neighbou?r|suburb|backyard", {"kind": "suburb"}, None),
    (r"cafe|café|coffee|restaurant|diner", {"kind": "cafe"}, None),
    (r"market|shop|store|bakery|stall", {"kind": "town", "time": "golden"}, None),
    (r"snow|ice|winter|arctic|frozen|blizzard", {"kind": "town", "weather": "snow", "world": "snow"}, None),
    (r"space|rocket|moon|satellite|planet|orbit|astronaut", {"kind": "rooftop", "time": "night"}, "space/launch site"),
    (r"volcano|mountain|forest|desert|farm|field|jungle|cave", {"kind": "town", "world": "meadow"}, "outdoors/nature"),
    (r"museum|gallery|stadium|arena|hospital|theater|theatre|court|church|castle", {"kind": "town", "time": "golden"}, "public building"),
]


def setting_for(text, topic="", vocab=None):
    """Story words -> (set dict, matched keyword, warning or None). Scores every row by keyword hits (topic x3)."""
    t, tp = (text or "").lower(), (topic or "").lower()
    best = None
    for k, (rx, setd, missing) in enumerate(SETTINGS):
        r = re.compile(r"\b(?:" + rx + r")\b")
        sc = 3 * len(r.findall(tp)) + len(r.findall(t[:6000]))
        if sc and (best is None or sc > best[0]):
            best = (sc, k, (r.search(tp) or r.search(t)).group(0))
    if not best:
        return {"kind": "town", "time": "day"}, None, "no setting words found; staged in the town"
    _, k, kw = best
    rx, setd, missing = SETTINGS[k]
    setd = dict(setd)
    named = (vocab.extra.get("sets") if vocab else None) or []
    if vocab and setd["kind"] not in ("town", "room") and named and setd["kind"] not in named:
        setd = {"kind": "town", "time": "day"}
        missing = missing or kw
    warn = f"no '{missing}' set in the renderer: the '{kw}' story is staged at {setd['kind']}" if missing else None
    return setd, kw, warn


# ---------------------------------------------------------------- set / cast mapping
def map_set(want, vocab, preset=None):
    """A wished-for set name -> a set dict the runtime knows. Named sets (office, gym, …) pass through when the catalog
    lists them; otherwise the preset's fallback table, then the built-in table, then a town."""
    w = _norm(want) or "town"
    named = vocab.extra.get("sets") or []
    if w in named:
        return {"kind": w}
    m = difflib.get_close_matches(w, named, n=1, cutoff=0.8) if named else []
    if m:
        return {"kind": m[0]}
    fb = ((preset or {}).get("set_fallbacks") or {}).get(w) or SET_FALLBACK.get(w)
    if not fb:
        m = difflib.get_close_matches(w, list(SET_FALLBACK), n=1, cutoff=0.6)
        fb = SET_FALLBACK[m[0]] if m else {"kind": "town", "time": "golden"}
    out = {}
    for k, x in fb.items():
        if k in ("kind", "room", "time", "weather", "world"):
            x = vocab.nearest(k, x, default=None)
            if x:
                out[k] = x
        elif k == "shops":
            out[k] = [clean_text(s, 3) for s in x][:4]
        elif k == "diorama":
            out[k] = bool(x)
    out.setdefault("kind", "town")
    return out


# a shot's camera intent (story.py INTENTS) -> the runtime framing used when the shot names none
INTENT_SHOT = {"establishing": "wide", "two_shot": "medium", "close_up": "close", "reaction": "close", "over_shoulder": "over_shoulder",
               "insert": "insert", "tracking": "tracking"}
_SET_PLACES = None


def _named_set_places():
    """{set kind: [(place, [aliases])]} read from the runtime's set builders (46c), so a cafe's "table" or an office's
    "whiteboard" are known here. {} when the runtime source is not installed next to the director."""
    global _SET_PLACES
    if _SET_PLACES is not None:
        return _SET_PLACES
    _SET_PLACES = {}
    try:
        src = (ENGINE / "runtime" / "src" / "46c-scene3d-sets.js").read_text()
    except OSError:
        return _SET_PLACES
    heads = list(re.finditer(r"^S3SET_BUILD\.(\w+)\s*=", src, re.M))
    for i, h in enumerate(heads):
        body = src[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(src)]
        body = re.split(r"^function ", body, maxsplit=1, flags=re.M)[0]
        out = []
        for m in re.finditer(r"\bP\('([^']+)'([^\n]*)", body):
            am = re.search(r"aliases:\s*\[([^\]]*)\]", m.group(2).split("P('")[0])
            al = re.findall(r"'([^']+)'", am.group(1) if am else "")
            if m.group(1).lower() not in [x[0] for x in out]:
                out.append((m.group(1).lower(), [a.lower() for a in al]))
        if out:
            _SET_PLACES[h.group(1)] = out
    return _SET_PLACES


def places_for(setd):
    if setd.get("kind") == "room":
        return ROOM_PLACES.get(setd.get("room"), ["desk", "window"])
    if setd.get("kind") == "town":
        return TOWN_PLACES + [s.lower() for s in setd.get("shops") or []]
    # named set (cafe, office, ...): its places as the runtime builds them (an alias kind like coffee_chat -> its builder)
    return [n for n, _ in _named_set_places().get(set_builder(setd.get("kind")), [])]


def place_in(setd, tgt):
    """A model's walk / place target -> a place of this set (by name or alias), else None (the runtime would warn)."""
    t = clean_text(tgt).lower().strip()
    if not t or not setd:
        return None
    if t in places_for(setd):
        return t
    for n, al in _named_set_places().get(set_builder(setd.get("kind")), []):
        if t in al:
            return n
    return resolve_place(setd, t)


def _s3n(s):
    """The runtime's s3n(): lower case, letters and digits only."""
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


# the town's places and aliases as s3SetTown / s3SetTownExtras (46c) register them (kept in step by test_lowpoly)
TOWN_SHOPS_DEFAULT = ["Bakery", "Fish Market", "Hat Shop", "Café"]
TOWN_ALIASES = {"home": ["house", "myhouse", "door", "homes"], "town hall": ["hall", "townhall", "council", "mayor", "cityhall", "clock", "steps"],
                "plaza": ["square", "townsquare", "fountain", "park", "center", "centre", "crowd"], "bus stop": ["bus", "busstop", "stop", "station"],
                "street": ["road", "town", "main", "mainstreet", "sidewalk", "everyone", "everybody", "outside"], "crosswalk": ["crossing", "zebra"],
                "market": ["secondstreet", "backstreet", "stalls", "farmersmarket", "stall", "marketstall"], "playground": ["swings", "swing", "slide", "kids"]}


def _shop_kind(n):
    k = _s3n(n)
    for rx, kind in ((r"bak|bread|pastr", "bakery"), (r"fish|sea|sushi", "fish"), (r"caf|coffee|tea", "cafe"), (r"hat|cap", "hats"), (r"book|libr", "books"),
                     (r"flower|florist|garden", "flowers"), (r"ice|cream|gelat", "icecream"), (r"toy", "toys"), (r"pizza", "pizza")):
        if re.search(rx, k):
            return kind
    return "shop"


_SET_KINDS = None


def set_builder(kind):
    """A set kind -> the runtime builder that draws it (S3SET_SET_KINDS in 46c: coffee_chat -> cafe, quad -> campus)."""
    global _SET_KINDS
    if _SET_KINDS is None:
        _SET_KINDS = {}
        try:
            src = (ENGINE / "runtime" / "src" / "46c-scene3d-sets.js").read_text()
            m = re.search(r"const S3SET_SET_KINDS\s*=\s*\{(.*?)\};", src, re.S)
            for k, v in re.findall(r"'?([\w]+)'?\s*:\s*'([\w]+)'", m.group(1) if m else ""):
                _SET_KINDS[k] = v
        except OSError:
            pass
    k = _s3n(kind)
    b = _SET_KINDS.get(k) or str(kind or "")
    builds = _named_set_places()
    if b not in builds and b + "_room" in builds:
        b += "_room"
    return b


def set_places(setd, vocab=None):
    """[(place, [aliases])] of a set dict, as the runtime registers them (town: streets, hall, plaza, its shops, market, playground)."""
    setd = setd or {}
    kind = setd.get("kind") or "town"
    if kind == "town":
        shops = [str(s) for s in (setd.get("shops") if setd.get("shops") is not None else TOWN_SHOPS_DEFAULT)]
        out = [(n, list(a)) for n, a in TOWN_ALIASES.items() if n not in ("market", "playground")]
        for s in shops:
            k = _shop_kind(s)
            out.append((s.lower(), [k, "bread" if k == "bakery" else k, "shop", "store", "counter"] + (["hatshop", "hat shop"] if k == "hats" else [])))
        out += [("market", TOWN_ALIASES["market"]), ("playground", TOWN_ALIASES["playground"])]
        return out
    if kind == "room":
        return [(p, []) for p in ROOM_PLACES.get(setd.get("room"), ["desk", "window"])]
    b = set_builder(kind)
    out = [(n, list(a)) for n, a in _named_set_places().get(b, [])]
    extra = list(((getattr(vocab, "places", None) or {}).get(kind) or [])) if vocab is not None else []
    for p in extra:
        if p.lower() not in [n for n, _ in out] and not p.startswith("<"):
            out.append((p.lower(), []))
    return out


def resolve_place(setd, name, vocab=None):
    """A shot's place -> the set's canonical place name, by the runtime's own rules (exact name, alias, a name inside the
    words, a shop keeper spot), else None. Never a fuzzy guess: an unknown place is the writer's to fix."""
    k = _s3n(name)
    if not k:
        return None
    pl = set_places(setd, vocab)
    for n, al in pl:
        if _s3n(n) == k:
            return n
    for n, al in pl:
        if k in [_s3n(a) for a in al]:
            return n
    if re.search(r"keeper|behind|serving|staff", k):
        k2 = re.sub(r"keeper|behind|counter|the|spot|serving|staff", "", k)
        for n, al in pl:
            if k2 and (k2 in _s3n(n) or _s3n(n) in k2):
                return n
    for n, al in pl:
        nn = _s3n(n)
        if (len(k) > 3 and k in nn) or (len(nn) > 3 and nn in k) or any(len(_s3n(a)) > 3 and _s3n(a) in k for a in al):
            return n
    return None


def map_cast(c, vocab, style=None):
    """Model cast entry -> runtime cast dict (only known keys and values)."""
    name = clean_text(c.get("name"), 2)[:18] or "Hero"
    preset = _norm(c.get("preset"))
    out = {"name": name}
    if c.get("role") == "hero":
        out["role"] = "hero"
    presets = vocab.extra.get("preset") or []
    if presets and preset:
        p = preset if preset in presets else (difflib.get_close_matches(preset, presets, n=1, cutoff=0.7) or [None])[0]
        if p:
            out["preset"] = p
    if "preset" not in out:
        look = PRESET_LOOK.get(preset) or PRESET_LOOK.get((difflib.get_close_matches(preset or "", list(PRESET_LOOK), n=1, cutoff=0.6) or ["npc"])[0])
        for k, x in look.items():
            if k in ("body", "hair", "hat"):
                x = vocab.nearest(k, x)
                if x:
                    out[k] = x
            elif k == "accessory":
                acc = [vocab.nearest("accessory", a) for a in x]
                acc = [a for a in acc if a]
                if acc:
                    out[k] = acc
            elif k == "holds":
                it = vocab.nearest("items", x)
                if it:
                    out[k] = it
            elif k in ("top", "hair_color"):
                out[k] = x
    if c.get("holds"):
        it = vocab.nearest("items", c["holds"])
        if it:
            out["holds"] = it
    if style and "cast_style" in vocab.extra and style in vocab.extra["cast_style"]:
        out["style"] = style
    elif style and vocab.has_field("cast") and "style:" in (vocab.fields["cast"].get("desc") or "") and style in (vocab.fields["cast"].get("desc") or ""):
        out["style"] = style
    return out


# ---------------------------------------------------------------- timing helpers
STOPW = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "at", "is", "it", "i", "my", "me", "he", "she", "we", "you", "his", "her",
         "for", "with", "that", "this", "was", "are", "be", "but", "so", "just", "not", "no", "its", "it's", "i'm", "your", "our", "they"}


def words(s):
    return re.findall(r"[A-Za-z0-9']+", s or "")


def est_seconds(lines, speed):
    wps = 2.45 * speed  # Kokoro ~147 wpm at speed 1.0 (measured on the town short: 3.8 w/s at 1.12 incl. gaps... conservative)
    n = sum(len(words(l["say"])) for l in lines)
    return n / wps + 0.24 * len(lines) + 0.18


def cue_words(lines, k):
    """k distinct, speakable cue words spread through the lines (cuts land on words)."""
    ws = [w for l in lines for w in words(l["say"])]
    if not ws:
        return []
    cands = [(i, w) for i, w in enumerate(ws) if w.lower() not in STOPW and len(w) >= 3 and ws.count(w) == 1]
    if not cands:
        cands = [(i, w) for i, w in enumerate(ws)]
    out = []
    for j in range(k):
        target = (j + 0.5) * len(ws) / k
        best = min(cands, key=lambda x: abs(x[0] - target))
        if best[1] not in out:
            out.append(best[1])
    return out


def split_scene(sc, speed, max_s):
    """Scenes over ~max_s seconds split by line, then by sentence."""
    if est_seconds(sc["lines"], speed) <= max_s:
        return [sc]
    if len(sc["lines"]) > 1:
        out = []
        for k, l in enumerate(sc["lines"]):
            out += split_scene(dict(sc, lines=[l], actions=[a for a in sc.get("actions", []) if a.get("who") in (l.get("who"), None)] or sc.get("actions", [])[:1],
                                    hud=sc.get("hud") if k == 0 else None, sfx=sc.get("sfx") if k == 0 else None, set=sc.get("set") if k == 0 else None), speed, max_s)
        return out
    l = sc["lines"][0]
    sents = re.split(r"(?<=[.!?])\s+", l["say"])
    if len(sents) < 2:
        parts = re.split(r"(?<=,)\s+", l["say"])
        if len(parts) < 2:
            return [sc]
        sents = parts
    half = len(sents) // 2
    a, b = " ".join(sents[:half]), " ".join(sents[half:])
    return split_scene(dict(sc, lines=[dict(l, say=a)]), speed, max_s) + split_scene(dict(sc, lines=[dict(l, say=b)], set=None, hud=None, sfx=None), speed, max_s)


# ---------------------------------------------------------------- the stage pass
HUD_DEFAULT = ["mission", "money", "bar", "dialogue", "objective", "loading", "location", "minimap", "pause"]
TARGETS_DEFAULT = {"cuts_per_10s": [4, 6], "shot_len_s": [1.4, 2.6], "min_distinct_angles": 6, "max_same_angle_run": 3,
                   "camera_moving_pct": 85, "min_moving_things_per_shot": 3, "visual_event_every_s": 1.5, "max_snap_zooms": 3}


def _sfx_names():
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("_studio_sfx", ENGINE / "sfx.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m.SOUNDS.keys(), m.canon
    except Exception:
        names = ["whoosh", "pop", "thud", "boing", "bonk", "record_scratch", "sad_trombone", "rimshot", "deep_boom", "tada", "ding_right",
                 "buzzer_wrong", "counter_tick", "notification_ding", "typing", "blip_receive", "camera_shutter", "gasp", "splash"]
        return names, (lambda n: n if n in names else None)


FULLSCREEN_HUD = {"loading", "pause"}  # cover the picture: at most one per short, only where the preset's beats list them
MAX_FULLSCREEN_HUD = 1


def hud_element(kind, text, vocab, cue=None, value=None, who=None, state=None):
    """A HUD beat as the runtime's `hud` item (per-kind fields from the catalog) when it has one, else a sticker."""
    state = state if state is not None else {}
    kind = _norm(kind) or "objective"
    text = clean_text(text, 9)
    if not text:
        return None, None
    num = value
    if num is None:
        m = re.findall(r"-?\d[\d,]*\.?\d*", text)
        if m:
            try:
                num = float(m[-1].replace(",", ""))
            except ValueError:
                num = None
    if vocab.has_field("hud"):
        kinds = vocab.extra.get("hud") or HUD_DEFAULT
        k = kind if kind in kinds else (difflib.get_close_matches(kind, kinds, n=1, cutoff=0.5) or ["pop" if "pop" in kinds else kinds[0]])[0]
        fields = vocab.hud_fields.get(k) or []
        h = {"kind": k}
        short = clean_text(re.sub(r"^(mission|objective|tip|location)\s*[:\-]\s*", "", text, flags=re.I), 7)
        if k == "mission":
            parts = re.split(r"\s*[:,—-]\s*", short, maxsplit=1)
            h["title"] = parts[0].upper() if len(parts[0].split()) <= 5 else short.upper()
            if len(parts) > 1 and "sub" in fields:
                h["sub"] = parts[1]
        elif k == "money":
            to = num if num is not None else state.get("money", 0) + 1
            # the words before the amount are the prefix ("NET WORTH: $" for "NET WORTH: $0.25"; the runtime shows up to 12)
            mm = re.match(r"^(.*?)-?\d[\d,]*\.?\d*\s*$", text or "")
            pre = (mm.group(1) if mm else "").strip()
            pre = (pre + ("" if pre.endswith("$") or not pre else " ")) if pre else "$"
            if len(pre) > 12:
                pre = "$" if "$" in pre else pre[-12:].lstrip()
            h.update({"from": state.get("money", 0), "to": to, "prefix": pre})   # (cents show by themselves when an end has them)
            state["money"] = to
        elif k == "bar":
            to = max(0, min(100, num if num is not None else 10))
            h.update({"label": clean_text(re.sub(r"[-\d%/.,]+", "", text), 3).upper() or "ENERGY", "from": state.get("bar", 80), "to": to, "max": 100})
            state["bar"] = to
        elif k == "dialogue":
            m = re.match(r"\s*([A-Z][\w .'-]{0,20}):\s*(.+)", text or "")
            if m:  # "Kip: Sounds risky" -> who=Kip, text=Sounds risky
                who, text = m.group(1).strip(), m.group(2)
            h.update({"who": clean_text(who or "???", 3), "text": clean_text(text, 12)})
        elif k == "objective":
            h.update({"text": short, "done": bool(re.search(r"\b(complete|done|cleared|failed)\b", text, re.I))})
        elif k == "loading":
            h.update({"label": "LOADING", "tip": short, "text": short})
        elif k == "location":
            h["text"] = short.upper()
        elif k == "pause":
            h.update({"title": "PAUSED", "items": [clean_text(x, 3) for x in re.split(r"\s*/\s*|\s*,\s*", short) if x][:4] or ["RESUME", "QUIT"], "select": 0})
        else:
            h["text"] = short
        if fields:
            h = {x: y for x, y in h.items() if x == "kind" or x in fields}
        if cue:
            h["cue"] = cue
        else:
            h["at"] = 0.15
        return "hud", h
    st = {"text": ("TIP: " + text if kind == "loading" and not text.upper().startswith("TIP") else text), "dur": 1.8}
    if kind in ("mission", "location", "loading", "objective", "pause"):
        st["style"] = "card"
    if cue:
        st["cue"] = cue
    else:
        st["at"] = 0.1
    return "stickers", st


def _prop_scene(prop, scenes):
    """Index of the first scene whose lines mention the prop (any of its words, singular or plural), else None."""
    keys = {_sing(w) for w in re.findall(r"[A-Za-z]{3,}", prop.get("name") or "")} - {"pile", "stack", "heap", "of", "the"}
    keys |= {prop.get("value")} if prop.get("mode") in ("item", "world", "vehicle") and isinstance(prop.get("value"), str) else set()
    for i, s in enumerate(scenes):
        ws = {_sing(w) for l in s["lines"] for w in words(l["say"])}
        if keys & ws:
            return i, next((w for l in s["lines"] for w in words(l["say"]) if _sing(w) in keys), None)
    return None, None


def place_props(out, scenes, props, names, hero, vocab, report):
    """Every premise prop is on screen and acted on: held items are shown by the speaker, world props are placed and
    pointed at, piles grow, sprays fire, vehicles park in the set, animals join the cast. Mutates `out` (spec scenes)."""
    if not props or not out:
        return
    used_scenes = {}
    for k, p in enumerate(props):
        si, cue = _prop_scene(p, scenes)
        if si is None:  # never mentioned: show it in the escalation, spread over the middle of the short
            si = min(len(out) - 1, 1 + k * max(1, (len(out) - 2) // max(1, len(props))))
            report["warnings"].append(f"prop '{p['name']}' is never named in a line; shown in scene {si + 1} anyway")
        v = out[si]["visual"]
        spk = next((l.get("who") for l in out[si]["lines"] if l.get("who")), None) or hero
        holder = p.get("who") if p.get("who") in names else spk
        act = None
        mode, val = p["mode"], p["value"]
        if mode == "item":
            act = {"who": holder, "do": "show", "item": val}
        elif mode == "world":
            v0 = next(x["visual"] for x in out[: si + 1][::-1] if x["visual"].get("set")) if any(x["visual"].get("set") for x in out[: si + 1]) else out[0]["visual"]
            v0.setdefault("props", []).append({"kind": val, "at": holder, "dx": 1.4 - 0.9 * len(v0.get("props", [])), **({"text": clean_text(p.get("text") or p["name"], 3).upper()[:22]} if val in ("banner", "poster", "board", "whiteboard") else {})})
            act = {"who": holder, "do": "point"}
        elif mode == "pile":
            act = {"who": holder, "do": "pile", "what": val if val in PILE_KINDS else "paper", "at": holder, "size": 1.2, "name": clean_text(p["name"], 3).lower()}
        elif mode == "spray":
            tgt = next((n for n in names if n != holder), holder)
            act = {"who": holder, "do": "spray", "what": val if val in SPRAY_KINDS else "confetti", "to": tgt, "dur": 1.6}
        elif mode == "vehicle":
            vs = out[0]["visual"].get("set")
            if isinstance(vs, dict):
                vs.setdefault("vehicles", [])
                if len(vs["vehicles"]) < 4:
                    nm = clean_text(p["name"], 3).lower()[:20] or val
                    vs["vehicles"].append({"kind": val, "name": nm})
                    act = {"who": holder, "do": "walk", "to": nm}
        elif mode == "animal":
            nm = clean_text(p["name"], 2).title()[:14] or "Pigeon"
            cl = out[0]["visual"].setdefault("cast", [])
            if not any(c.get("name") == nm for c in cl if isinstance(c, dict)):
                cl.append({"name": nm, "kind": val, "at": hero})
            act = {"who": nm, "do": "react", "expr": "smug"}
        else:  # not in the renderer: a labelled card pops on the word
            v.setdefault("stickers", []).append({"text": str(val)[:18], "dur": 1.6, **({"cue": cue} if cue else {"at": 0.2})})
        if act:
            if cue and act["do"] != "walk":
                act["cue"] = cue
            v.setdefault("actions", []).insert(1 if v.get("actions") else 0, act)
            v["actions"] = v["actions"][:8]
        used_scenes[p["name"]] = si
        report.setdefault("props", []).append({"name": p["name"], "mode": mode, "value": val, "scene": si + 1, "exact": p.get("exact", True)})
        if not p.get("exact", True):
            report["warnings"].append(f"prop '{p['name']}' is not in the renderer: shown as {mode} {val}")


# ---------------------------------------------------------------- a written shot script, staged exactly
GROUP_VERBS = ("group_photo", "pose_row")
SEAT_VERBS = ("sit", "lie", "sleep")
MOVE_VERBS = ("walk", "run", "sprint", "sneak", "enter", "exit")
EVERYONE = ("everyone", "everybody", "all", "crowd")
SELF_PROP_VERBS = ("laptop", "count_money", "take_call", "selfie", "phone", "give", "pile", "spray")   # they bring their own prop


def _caps_phrase(s):
    """The longest run of two or more ALL-CAPS words in a description ("under a HAPPY 30TH THEO banner")."""
    m = [x.strip(" ,") for x in re.findall(r"\b[A-Z0-9][A-Z0-9'’!&.]*(?:[ ,]+[A-Z0-9][A-Z0-9'’!&.]*)+", s or "")]
    m = [x for x in m if len(x.split()) >= 2 and re.search(r"[A-Z]{2}", x)]
    return max(m, key=len) if m else None


def stage_scripted(script, preset, vocab, voices, speed, look=None, series=None, log=print, props=None):
    """A written shot script (story.compile_lowpoly: "scripted": true) -> (spec scenes, castinfo, report), followed exactly:
    one scene per line with exactly its shot(s) ("exact": the runtime neither splits nor re-cuts them) and exactly its
    actions; names are the script's own; everyone in a set stands at their first scripted place (a second person at the
    same place stands with the first, facing them); world props appear only in their own set; nothing is added to fill
    time. Unknown targets are dropped with a warning (story check reports them before this)."""
    preset = preset or {}
    sfx_names, sfx_canon = _sfx_names()
    style = preset.get("cast_style")
    report = {"scenes": [], "warnings": []}
    cast_in = [c for c in (script.get("cast") or []) if isinstance(c, dict) and clean_text(c.get("name"))]
    if series and series.get("cast"):
        cast_in = series["cast"]
    has_hero = any(c.get("role") == "hero" for c in cast_in)
    cast, names = [], []
    for i, c in enumerate(cast_in):
        nm = clean_text(c.get("name"), 2)[:18]
        if not nm or nm.lower() in (n.lower() for n in names):
            continue
        mc = map_cast(dict(c, role="hero" if c.get("role") == "hero" or (i == 0 and not has_hero) else c.get("role")), vocab, style)
        mc["name"] = nm
        cast.append(mc)
        names.append(nm)
    byname = {n.lower(): n for n in names}
    hero = next((c["name"] for c in cast if c.get("role") == "hero"), names[0] if names else None)

    def who_of(w):
        w = clean_text(w).lower() if isinstance(w, str) else ""
        if not w or w in ("narrator", "narration", "voiceover", "vo", "none"):
            return None
        if w in byname:
            return byname[w]
        return hero if w in ("hero", "protagonist", "main") else None

    # -- worlds: a run of scenes on one set
    scenes = [s for s in script.get("scenes") or [] if isinstance(s, dict)]
    worlds, cur = [], None
    for si, s in enumerate(scenes):
        st = s.get("set") or (script.get("set") if si == 0 else None) or (cur and cur["set"]) or (preset.get("sets") or ["town"])[0]
        if cur is None or st != cur["set"]:
            cur = {"set": st, "setd": map_set(st, vocab, preset), "scenes": []}
            worlds.append(cur)
        cur["scenes"].append(si)
        s["_w"] = len(worlds) - 1
    for w in worlds:
        sd = w["setd"]
        if sd.get("kind") == "town" and not sd.get("shops"):
            sd["shops"] = list(TOWN_SHOPS_DEFAULT)   # the names the script's places were checked against

        def place(x, sd=sd):
            return resolve_place(sd, x, vocab) if isinstance(x, str) and x.strip() and x.lower() not in byname else None
        w["place"] = place
        # members, in order of first appearance; each one's first scripted place
        mem, first, holds = [], {}, {}
        for si in w["scenes"]:
            s = scenes[si]
            for n in list(s.get("on") or []) + [a.get("who") for a in s.get("actions") or [] if isinstance(a, dict)] + \
                    [a.get("to") for a in s.get("actions") or [] if isinstance(a, dict)]:
                n = who_of(n) if isinstance(n, str) else None
                if n and n not in mem:
                    mem.append(n)
            for n, x in (s.get("at") or {}).items():
                n = who_of(n)
                if n and n not in first and x:
                    first[n] = place(x) or who_of(x)
            for a in s.get("actions") or []:   # what each one holds from the start: the item of their first action here
                n = who_of(a.get("who"))
                if not n or n in holds:
                    continue
                it = vocab.nearest("items", a["item"]) if a.get("item") else None
                holds[n] = it if it and a.get("do") not in SELF_PROP_VERBS else None
        # two people sitting down to each other in their first shot share one table (the second sits across)
        for si in w["scenes"]:
            acts = [a for a in scenes[si].get("actions") or [] if a.get("do") in SEAT_VERBS]
            for a in acts:
                x, y = who_of(a.get("who")), who_of(a.get("to"))
                if x and y and any(who_of(b.get("who")) == y and who_of(b.get("to")) == x for b in acts) and first.get(x) != first.get(y) \
                        and first.get(x) not in names and first.get(y) not in names and mem.index(x) < mem.index(y):
                    first[x] = y
                    w.setdefault("with", set()).add(x)
        cl, at_place = [], {}
        for n in mem:
            c = dict(next(c for c in cast if c["name"] == n))
            pl = first.get(n)
            if pl in names:
                c["at"] = pl
            elif pl:
                c["at"] = at_place.get(pl, pl)   # someone already stands there: stand with them (facing them)
                at_place.setdefault(pl, n)
            c["holds"] = holds.get(n)
            cl.append(c)
        # anyone placed at a person comes after that person
        done, ordered = set(), []
        while cl:
            k = next((i for i, c in enumerate(cl) if c.get("at") not in names or c["at"] in done or c["at"] not in mem), 0)
            c = cl.pop(k)
            ordered.append(c)
            done.add(c["name"])
        w["cast"] = ordered
        w["members"] = mem
        w["first"] = first

    # -- scenes
    out, total_t, hud_state, hist, moving_n = [], 0.0, {}, [], 0
    seen_world = set()
    for si, s in enumerate(scenes):
        w = worlds[s["_w"]]
        place = w["place"]
        lines = []
        for l in s.get("lines") or []:
            say = clean_text(l.get("say"), 40)
            if say:
                lines.append({"who": who_of(l.get("who")), "say": say})
        if not lines:
            continue
        dur = est_seconds(lines, speed)
        v = {"type": "scene3d"}
        first_scene = s["_w"] not in seen_world
        if first_scene:
            seen_world.add(s["_w"])
            v["set"] = dict(w["setd"])
            v["cast"] = w["cast"]
            if (preset.get("cast") or {}).get("crowd") and w["setd"].get("kind") == "town":
                v["crowd"] = {"count": 18, **({"except": hero} if hero else {})}
                if script.get("crowd_rule"):
                    v["crowd"]["rule"] = clean_text(script["crowd_rule"], 8)
            # world props of this set: placed once, where the script first shows them (set places are already there)
            wp = []
            for sj in w["scenes"]:
                sx = scenes[sj]
                for p in sx.get("props") or []:
                    if p.get("mode") not in ("world", "vehicle") or p["name"].lower() in {q["_n"] for q in wp}:
                        continue
                    if place(p["name"]) or place(str(p.get("value") or "")):
                        continue
                    if p.get("value") == "banner" and any(a.get("do") in GROUP_VERBS for a in sx.get("actions") or []):
                        continue   # the group photo carries it
                    holder = next((who_of(a.get("who")) for a in sx.get("actions") or [] if who_of(a.get("who"))), None) \
                        or next((who_of(n) for n in sx.get("on") or [] if who_of(n)), None)
                    wp.append({"_n": p["name"].lower(), "p": p, "who": holder, "s": sx})
            for k, q in enumerate(wp):
                p = q["p"]
                if p["mode"] == "vehicle":
                    v["set"].setdefault("vehicles", []).append({"kind": p["value"], "name": clean_text(p["name"], 3).lower()[:20] or p["value"]})
                    continue
                pr = {"kind": p["value"]}
                if q["who"]:
                    pr.update({"at": q["who"], "dx": round(1.4 - 0.9 * k, 2)})
                if p["value"] in ("banner", "poster", "board", "whiteboard", "sign"):
                    pr["text"] = (p.get("text") or _caps_phrase(q["s"].get("sees")) or
                                  (q["s"].get("text") if q["s"].get("sticker") else None) or p["name"]).upper()[:28]
                v.setdefault("props", []).append(pr)
        # look / 4:3 frame / pace, as stage() does
        if look and vocab.has_field("look"):
            lk = vocab.extra.get("look") or []
            v["look"] = look if (not lk or look in lk) else (difflib.get_close_matches(look, lk, n=1, cutoff=0.5) or [lk[0]])[0]
        elif vocab.has_field("style"):
            v["style"] = "flat" if (look or "").startswith("ps") else "toon"
        if preset.get("frame") and vocab.has_field("frame"):
            v["frame"] = preset["frame"]
        on = [who_of(n) for n in s.get("on") or [] if who_of(n)]
        # shots: exactly the script's
        shots = []
        for shd in s.get("shots") or [s.get("shot") or {}]:
            shd = shd if isinstance(shd, dict) else {"type": shd}
            stt = vocab.nearest("shot", shd.get("type"), default=None) if shd.get("type") else None
            if stt is None and shd.get("intent"):
                stt = vocab.nearest("shot", INTENT_SHOT.get(_norm(shd["intent"]), ""), default=None)
            stt = stt or "medium"
            subj = who_of(shd.get("subject")) or place(shd.get("subject"))
            if subj is None:
                subj = ("everyone" if len(on) > 1 else (on[0] if on else hero)) if stt in ("wide", "top_down", "iso") else (on[0] if on else hero)
            intent = _norm(shd.get("intent"))
            if subj in names and (intent in ("two_shot", "over_shoulder") or stt == "over_shoulder"):
                acts = s.get("actions") or []
                other = next((who_of(a.get("to")) for a in acts if who_of(a.get("who")) == subj and who_of(a.get("to")) not in (None, subj)), None) \
                    or next((who_of(a.get("who")) for a in acts if who_of(a.get("to")) == subj and who_of(a.get("who")) != subj), None) \
                    or next((n for n in on if n != subj), None)
                if other:
                    subj = [other, subj]
            cam = vocab.nearest("camera", shd.get("camera"), default=None) if shd.get("camera") else None
            sh = {"shot": stt, "subject": subj, "camera": cam or ("static" if shd.get("still") else "push"), "exact": True}
            if isinstance(shd.get("angle"), (str, int, float)) and str(shd["angle"]).strip():
                sh["angle"] = clean_text(str(shd["angle"]), 2).lower()
            if shd.get("still"):
                sh["still"] = True
            shots.append(sh)
            hist.append(stt)
            moving_n += sh["camera"] != "static"
        v["shots"] = shots
        # actions: exactly the script's
        acts, group, started = [], None, w.setdefault("_started", set())
        for a in s.get("actions") or []:
            if isinstance(a, str):
                a = {"do": a}
            if not isinstance(a, dict):
                continue
            verb = vocab.verb(a.get("do"), default=None)
            if not verb:
                report["warnings"].append(f"scene {si + 1}: action '{a.get('do')}' is not in the renderer: dropped")
                continue
            wl = clean_text(a.get("who")).lower()
            who = "everyone" if wl in EVERYONE else who_of(a.get("who"))
            if not who:
                continue
            x = {"who": who, "do": verb}
            tgt = a.get("to")
            if verb in SEAT_VERBS:   # sit/lie where they stand (their place), else on the nearest seat
                mine = s.get("at", {}).get(who) or w["first"].get(who)
                tp = None if who in w.get("with", ()) else (place(mine) or place(tgt))
                if tp:
                    x["to"] = tp
            elif isinstance(tgt, str) and tgt.strip():
                if who_of(tgt):
                    x["to"] = who_of(tgt)
                elif tgt.strip().lower() in ("camera", "viewer", "lens"):
                    x["to"] = "camera"
                elif place(tgt):
                    x["to"] = place(tgt)
                else:
                    report["warnings"].append(f"scene {si + 1}: {who} {verb} to '{tgt}': not a person or place in {w['set']}, target dropped")
            if a.get("item"):
                it = vocab.nearest("items", a["item"])
                if it:
                    x["item"] = it
            if a.get("expr"):
                e = vocab.nearest("expr", a["expr"])
                if e:
                    x["expr"] = e
            for k in ("arrive", "dur"):
                if isinstance(a.get(k), (int, float)):
                    x[k] = a[k]
            if verb in SEAT_VERBS and who not in started:
                x["at"] = 0   # already sitting / in bed when the set opens
            started.add(who)
            if verb in GROUP_VERBS:   # one photo of everyone the script lines up
                if group is None:
                    group = dict(x, who=[who])
                    group.pop("to", None)
                    group.pop("item", None)
                    bn = next((p for p in s.get("props") or [] if p.get("value") == "banner"), None)
                    if bn:
                        group["banner"] = (bn.get("text") or _caps_phrase(s.get("sees")) or s.get("text") or bn["name"]).upper()[:40]
                    acts.append(group)
                elif who not in group["who"]:
                    group["who"].append(who)
                continue
            acts.append(x)
        # piles / sprays / animals the shot names
        for p in s.get("props") or []:
            holder = next((a["who"] for a in acts if a["who"] in names), on[0] if on else hero)
            if p.get("mode") == "pile":
                m = re.findall(r"\d[\d,]*", " ".join([lines[0]["say"], s.get("text") or ""]))
                n = int(m[0].replace(",", "")) if m else 40
                acts.append({"who": holder, "do": "pile", "what": p["value"] if p["value"] in PILE_KINDS else "paper", "stack": True,
                             "count": max(3, min(160, n)), "name": clean_text(p["name"], 3).lower()})
            elif p.get("mode") == "spray":
                tgt = next((n for n in on if n != holder), None)
                acts.append({"who": holder, "do": "spray", "what": p["value"] if p["value"] in SPRAY_KINDS else "confetti", **({"to": tgt} if tgt else {}), "dur": 1.6})
            elif p.get("mode") == "animal":
                nm = clean_text(p["name"], 2).title()[:14] or "Pigeon"
                first_v = next((o["visual"] for o in reversed(out) if o["visual"].get("cast") is not None), v) if not first_scene else v
                first_v.setdefault("cast", [])
                if not any(c.get("name") == nm for c in first_v["cast"]):
                    first_v["cast"].append({"name": nm, "kind": p["value"], "at": holder})
            elif p.get("mode") not in ("item", "world", "vehicle", "pile", "spray", "animal"):
                v.setdefault("stickers", []).append({"text": str(p.get("value") or p["name"])[:18].upper(), "dur": 1.6, "at": 0.2})
        v["actions"] = acts
        # HUD / sticker
        h = s.get("hud")
        if isinstance(h, dict) and h.get("text"):
            key, item = hud_element(h.get("kind") or "objective", h["text"], vocab, value=h.get("value") if isinstance(h.get("value"), (int, float)) else None,
                                    who=on[0] if on else hero, state=hud_state)
            if item:
                v.setdefault(key, []).append(item)
        if isinstance(s.get("sticker"), str) and s["sticker"].strip():
            v.setdefault("stickers", []).append({"text": clean_text(s["sticker"], 8).upper(), "at": 0.15, "dur": round(min(2.4, max(1.4, dur - 0.3)), 2)})
        allowed = set(vocab.fields) | {"type"}
        v = {k: x for k, x in v.items() if k in allowed or k in ("set", "cast", "crowd", "shots", "actions", "stickers", "props")}
        sc = {"lines": [{"who": l["who"], "say": l["say"]} if l["who"] else {"say": l["say"]} for l in lines], "visual": v}
        sx = s.get("sfx")
        if isinstance(sx, str) and sx.strip():
            nm = sfx_canon(_norm(sx))
            if nm:
                sc["sfx"] = [{"name": nm, "at": 0.2}]
        out.append(sc)
        report["scenes"].append({"dur_est": round(dur, 2), "shots": len(shots), "actions": len(acts)})
        total_t += dur
    nshots = sum(len(sc["visual"]["shots"]) for sc in out)
    runs, cur_run = 1, 1
    for a, b in zip(hist, hist[1:]):
        cur_run = cur_run + 1 if a == b else 1
        runs = max(runs, cur_run)
    report.update(seconds_est=round(total_t, 1), shots=nshots, cuts_per_10s=round(nshots / max(1, total_t) * 10, 1), distinct_angles=len(set(hist)),
                  max_same_run=runs, camera_moving_pct=round(100 * moving_n / max(1, nshots)),
                  actions_per_s=round(sum(len(sc["visual"]["actions"]) for sc in out) / max(1, total_t), 2), snaps=sum(1 for sc in out for sh in sc["visual"]["shots"] if sh.get("camera") == "snap"),
                  max_scene_s=max((x["dur_est"] for x in report["scenes"]), default=0), scripted=True)
    for wmsg in report["warnings"]:
        log("  stage: " + wmsg)
    cinfo = {"hero": hero, "cast": cast, "names": names, "voices": voices, "cast_in": [dict(c) for c in cast_in]}
    return out, cinfo, report


def stage(script, preset, vocab, voices, speed, look=None, series=None, log=print, props=None):
    """script: {"title", "cast": [...], "set", "scenes": [{"set"?, "lines": [{who, say}], "actions": [...], "shot": {...}|str,
    "subject"?, "hud": {kind, text}?, "sfx"?: name}]} -> (spec scenes, report). Never raises on model junk.
    props: premise props from map_prop(); each is placed on screen and acted on (place_props).
    A script with "scripted": true (a written shot script, story.compile_lowpoly) is staged exactly: stage_scripted()."""
    if isinstance(script, dict) and script.get("scripted"):
        return stage_scripted(script, preset, vocab, voices, speed, look=look, series=series, log=log, props=props)
    preset = preset or {}
    tg = dict(TARGETS_DEFAULT, **((preset.get("_motion") or {})))
    max_s = float((preset.get("pacing") or {}).get("scene_max_s") or 6)
    sfx_names, sfx_canon = _sfx_names()
    # -- cast
    cast_in = [c for c in (script.get("cast") or []) if isinstance(c, dict) and clean_text(c.get("name"))][:4]
    if series and series.get("cast"):
        cast_in = series["cast"]
    if not cast_in:
        h = (preset.get("cast") or {}).get("hero") or {}
        cast_in = [{"name": "Rex", "preset": h.get("preset", "npc"), "role": "hero"}]
    if not any(c.get("role") == "hero" for c in cast_in):
        cast_in[0] = dict(cast_in[0], role="hero")
    style = preset.get("cast_style")
    pool = ["Brayden", "Kip", "Dana", "Tobias", "Marlo", "Jules", "Rex", "Nell"]
    used_names = set()
    fixed = []
    for c in cast_in:  # names that are voice ids, roles or duplicates get an invented first name
        nm = clean_text(c.get("name"), 2)
        # (a role word used as a name - "Mayor", "Baker" - is kept: it is what the script calls them)
        if not nm or re.match(r"^[ab][mf]_", _norm(nm)) or nm.lower() in ("hero", "narrator") or nm.lower() in used_names:
            nm = next(x for x in pool if x.lower() not in used_names)
        used_names.add(nm.lower())
        fixed.append(dict(c, name=nm, _orig=c.get("name")))
    renamed = {str(c["_orig"]).lower(): c["name"] for c in fixed if c.get("_orig")}
    cast_in = fixed
    cast = [map_cast(c, vocab, style) for c in cast_in]
    names = [c["name"] for c in cast]
    byname = {n.lower(): n for n in names}
    presets_of = {mc["name"]: _norm(ci.get("preset")) for mc, ci in zip(cast, cast_in)}
    hero = next((c["name"] for c in cast if c.get("role") == "hero"), names[0])

    def who_of(w):
        w = clean_text(w).lower()
        if not w or w in ("narrator", "narration", "voiceover", "vo", "none"):
            return None
        if w in byname:
            return byname[w]
        if w in renamed:
            return renamed[w]
        if w in ("hero", "protagonist", "main"):
            return hero
        m = difflib.get_close_matches(w, list(byname), n=1, cutoff=0.6)
        return byname[m[0]] if m else None

    # -- scenes: clean lines, split long ones
    raw = []
    for s in script.get("scenes") or []:
        if not isinstance(s, dict):
            continue
        lines = []
        for l in s.get("lines") or ([{"who": "narrator", "say": s.get("say")}] if s.get("say") else []):
            if not isinstance(l, dict):
                continue
            say = clean_text(l.get("say"), 32)
            say = re.sub(r"^\(?[A-Z][a-z]+\)?:\s*", "", say)  # "Rex: …" prefixes
            if len(words(say)) >= 1:
                lines.append({"who": who_of(l.get("who")), "say": say})
        if lines:
            raw.append(dict(s, lines=lines))
    # small models sometimes paste earlier text again: drop a line said twice in a row and a scene that repeats an earlier
    # scene's lines word for word; a single line coming back later (a deliberate callback) stays
    kept, prev, seen_sc = [], None, set()
    for s in raw:
        s = dict(s)
        ls = []
        for l in s["lines"]:
            k = _norm(l["say"])
            if k != prev:
                ls.append(l)
            prev = k
        sk = tuple(_norm(l["say"]) for l in ls)
        if len(ls) > 1 and sk in seen_sc:
            continue
        seen_sc.add(sk)
        s["lines"] = ls
        if s["lines"]:
            kept.append(s)
    raw = kept or raw
    scenes = []
    for s in raw:
        scenes += split_scene(s, speed, max_s)
    if not scenes:
        scenes = [{"lines": [{"who": None, "say": clean_text(script.get("title") or "Mission one: wake up.")}]}]

    # -- staging
    out, report = [], {"scenes": [], "warnings": []}
    shot_types = [x for x in vocab.values("shot")] or ["medium"]
    rotation = [x for x in SHOT_ROTATION if x in shot_types] or shot_types
    cams = [x for x in MOVING_CAMS if x in vocab.values("camera")] or vocab.values("camera") or ["push"]
    addr = "address" if "address" in shot_types else None
    world = None
    hist_shots, snaps, cam_i, rot_i = [], 0, 0, 0
    hud_state = {}
    total_t = 0.0
    first_set = script.get("set") or (preset.get("sets") or ["town"])[0]
    # which characters each world (a run of scenes on one set) needs: speakers, actors, action targets and shot subjects.
    # Only they are placed there (nobody stands in a cafe they never visit)
    present, wk, w0 = {}, -1, None
    for si, s in enumerate(scenes):
        want = s.get("set") if si else (s.get("set") or first_set)
        sd = map_set(want, vocab, preset) if want else None
        if si == 0 or (sd and sd != w0):
            wk += 1
            w0 = sd or w0
        s["_world"] = wk
        got = present.setdefault(wk, [])
        ms = s.get("shot") if isinstance(s.get("shot"), dict) else {"subject": s.get("subject")}
        cand = [l["who"] for l in s["lines"]] + [ms.get("subject")]
        for a in s.get("actions") or []:
            if isinstance(a, dict):
                cand += [a.get("who"), a.get("to"), a.get("at"), a.get("target")]
        for w in cand:
            n = who_of(w) if isinstance(w, str) else w
            if n and n in names and n not in got:
                got.append(n)
    for wk_, got in present.items():
        if not got:
            got.append(hero)
    for si, s in enumerate(scenes):
        v = {"type": "scene3d"}
        dur = est_seconds(s["lines"], speed)
        want_set = s.get("set") if si else (s.get("set") or first_set)
        setd = map_set(want_set, vocab, preset) if want_set else None
        if setd and (world is None or setd != world):
            world = setd
            v["set"] = dict(setd)
            places = places_for(setd)
            here = present.get(s.get("_world"), names)
            cl = []
            for k, c in enumerate([c for c in cast if c["name"] in here]):
                c = dict(c)
                # the first stands at the set's first place, the second beside them (a conversation), the rest spread
                # over the set's other places instead of clumping on the first
                if k == 0 and places:
                    c["at"] = places[0]
                elif k == 1 or (k and len(places) <= k - 1):
                    if places:
                        c["at"] = cl[0]["name"]
                elif k and places:
                    c["at"] = places[k - 1]
                cl.append(c)
            v["cast"] = cl
            if (preset.get("cast") or {}).get("crowd") and setd.get("kind") == "town":
                v["crowd"] = {"count": 18, "except": hero}
                if script.get("crowd_rule"):
                    v["crowd"]["rule"] = clean_text(script["crowd_rule"], 8)
        # picture look / 4:3 frame / pace hold for every scene (the runtime reads them per scene)
        if look and vocab.has_field("look"):
            lk = vocab.extra.get("look") or []
            v["look"] = look if (not lk or look in lk) else (difflib.get_close_matches(look, lk, n=1, cutoff=0.5) or [lk[0]])[0]
        elif vocab.has_field("style"):
            v["style"] = "flat" if (look or "").startswith("ps") else "toon"
        if preset.get("frame") and vocab.has_field("frame"):
            v["frame"] = preset["frame"]
        if vocab.has_field("pace"):
            pv = vocab.extra.get("pace") or []
            fast = [x for x in pv if x in ("fast", "snappy", "brisk", "quick")]
            if fast:
                v["pace"] = fast[0]
        here = present.get(s.get("_world"), names)
        speakers = [l["who"] for l in s["lines"] if l["who"]]
        main = speakers[0] if speakers else (hero if hero in here else here[0])
        others = [n for n in here if n != main]
        # shots: one per ~2.2 s, never longer than 3 s, cuts on words
        n_sh = max(1, math.ceil(dur / 3.0), round(dur / 2.2))
        cues = cue_words(s["lines"], n_sh)
        model_shot = s.get("shot") if isinstance(s.get("shot"), dict) else {"type": s.get("shot"), "subject": s.get("subject")}
        shots = []
        for k in range(n_sh):
            st = None
            if k == 0 and model_shot.get("type"):
                st = vocab.nearest("shot", model_shot.get("type"), default=None)
            if k == 0 and st is None and model_shot.get("intent"):   # the camera intent picks the framing when none is named
                st = vocab.nearest("shot", INTENT_SHOT.get(_norm(model_shot["intent"]), ""), default=None)
            if st is None:
                st = rotation[rot_i % len(rotation)]
                rot_i += 1
            # never the same framing 4 times running
            if len(hist_shots) >= tg["max_same_angle_run"] and all(h == st for h in hist_shots[-tg["max_same_angle_run"]:]):
                st = next(x for x in rotation if x != st)
            if st == "address" and not addr:
                st = "medium"
            subj = who_of(model_shot.get("subject")) if k == 0 else None
            if subj is None:
                pool = [main] + others
                subj = pool[k % len(pool)] if st not in ("wide", "top_down", "iso") else (main if len(names) == 1 else "everyone")
            if st == "insert":
                subj = main
            cam = model_shot.get("camera") if k == 0 else None
            cam = vocab.nearest("camera", cam, default=None) if cam else None
            if cam in (None, "static") or (cam == "snap" and snaps >= tg["max_snap_zooms"]):
                cam = cams[cam_i % len(cams)]
                cam_i += 1
            if cam == "snap":
                snaps += 1
            sh = {"shot": st, "subject": subj, "camera": cam}
            if k == 0 and isinstance(model_shot.get("angle"), (str, int, float)) and str(model_shot["angle"]).strip():
                sh["angle"] = clean_text(str(model_shot["angle"]), 2).lower()   # front / side / back / low / high / degrees (runtime shot.angle)
            if k and k - 1 < len(cues):
                sh["cue"] = cues[k - 1] if len(cues) >= n_sh - 1 else cues[min(k, len(cues) - 1)]
            shots.append(sh)
            hist_shots.append(st)
        if si == 0 and shots[0]["camera"] == "static":
            shots[0]["camera"] = "push"
        # dedupe shot cues (two shots on one word collapse)
        seen = set()
        shots = [x for x in shots if not x.get("cue") or not (x["cue"] in seen or seen.add(x["cue"]))]
        v["shots"] = shots
        # actions: the model's (mapped), then the motion guarantee
        acts = []
        for a in s.get("actions") or []:
            if isinstance(a, str):
                a = {"do": a}
            if not isinstance(a, dict):
                continue
            verb = vocab.verb(a.get("do") or a.get("verb"), default=None)
            if not verb:
                continue
            w = a.get("who")
            wl = clean_text(w).lower()
            who = "everyone" if wl in ("everyone", "crowd", "all") else who_of(w) or main
            x = {"who": who, "do": verb}
            tgt = a.get("to") or a.get("at") or a.get("target")
            if isinstance(tgt, str) and tgt.strip():
                t2 = who_of(tgt)
                if t2:
                    x["to" if verb in ("walk", "run", "sneak", "show", "point") else "at"] = t2
                elif tgt.lower().strip() == "camera":
                    x["at" if verb == "look" else "to"] = "camera"
                elif world and place_in(world, tgt):
                    x["to"] = place_in(world, tgt)
            if a.get("item"):
                it = vocab.nearest("items", a["item"])
                if it:
                    x["item"] = it
            if a.get("expr"):
                e = vocab.nearest("expr", a["expr"])
                if e:
                    x["expr"] = e
            acts.append(x)
        need = max(2, math.ceil(dur / 1.5))
        busy = {a["who"] for a in acts}
        # the speaker talks (characters) / the hero performs (narrator lines)
        for l in s["lines"]:
            if l["who"] and not any(a["who"] == l["who"] and a["do"] == "talk" for a in acts) and "talk" in vocab.values("verbs"):
                acts.insert(0, {"who": l["who"], "do": "talk"})
                busy.add(l["who"])
        if addr and preset.get("address_shot") and "look" in vocab.values("verbs"):
            acts.insert(0, {"who": main, "do": "look", "at": "camera"})
        # nobody idle: every named character in this world gets business
        for n in here:
            if n not in busy:
                bp = BUSINESS.get(presets_of.get(n), []) + REACT
                acts.append({"who": n, "do": vocab.first_known(bp[si % len(bp):] + bp, default="react")})
                busy.add(n)
        k = 0
        while len(acts) < need:
            n = [main] + others
            who = n[k % len(n)]
            pool = BUSINESS.get(presets_of.get(who), []) + REACT
            verb = vocab.first_known(pool[(k + si) % len(pool):] + pool, default="react")
            if acts and acts[-1]["who"] == who and acts[-1]["do"] == verb:
                verb = vocab.first_known(REACT[k % len(REACT):] + REACT, default="nod")
            a = {"who": who, "do": verb}
            if verb == "react":
                a["expr"] = ["smug", "deadpan", "confused", "happy", "proud", "bored"][(si + k) % 6]
            acts.append(a)
            k += 1
        acts = acts[:max(need + 2, 4)]
        acues = cue_words(s["lines"], len(acts))
        for j, a in enumerate(acts):
            if j and j - 1 < len(acues) and "cue" not in a:
                a["cue"] = acues[min(j, len(acues) - 1)] if len(acues) > 1 else acues[0]
        v["actions"] = acts
        # HUD / stickers
        events_extra = 0
        h = s.get("hud")
        if isinstance(h, dict) and h.get("text"):
            h = dict(h)
            hk = _norm(h.get("kind")) or "objective"
            allowed = {_norm(x) for b in preset.get("structure", []) for x in (b.get("hud") or []) if isinstance(x, str)}
            allowed |= {_norm(x) for x in preset.get("hud_kinds") or []}
            full = hk in FULLSCREEN_HUD
            if (allowed and hk not in allowed) or (full and hud_state.get("_full", 0) >= preset.get("max_fullscreen_hud", MAX_FULLSCREEN_HUD)) \
                    or (full and not allowed):
                hk = next((x for x in ("objective", "mission", "dialogue", "location") if not allowed or x in allowed), "objective")
                if hk == "dialogue" and not h.get("who"):
                    hk = "objective"
            if hk in FULLSCREEN_HUD:
                hud_state["_full"] = hud_state.get("_full", 0) + 1
            h["kind"] = hk
            key, item = hud_element(h.get("kind") or "objective", h["text"], vocab, cue=(cues[0] if h.get("kind") not in ("mission", "location", "loading") and cues else None),
                                    value=h.get("value") if isinstance(h.get("value"), (int, float)) else None, who=main, state=hud_state)
            if item:
                v.setdefault(key, []).append(item)
                events_extra += 1
        if isinstance(s.get("sticker"), str) and s["sticker"].strip():
            v.setdefault("stickers", []).append({"text": clean_text(s["sticker"], 5).upper(), "cue": cues[0] if cues else None, "dur": 1.4})
            v["stickers"][-1] = {k2: x for k2, x in v["stickers"][-1].items() if x is not None}
            events_extra += 1
        # unknown visual fields never reach the runtime
        allowed = set(vocab.fields) | {"type"}
        v = {k2: x for k2, x in v.items() if k2 in allowed or k2 in ("set", "cast", "crowd", "shots", "actions", "stickers", "props")}
        sc = {"lines": [{"who": l["who"], "say": l["say"]} if l["who"] else {"say": l["say"]} for l in s["lines"]], "visual": v}
        sx = s.get("sfx")
        if isinstance(sx, str) and sx.strip():
            nm = sfx_canon(_norm(sx))
            if nm:
                sc["sfx"] = [{"name": nm, "cue": cues[-1] if cues else None}] if cues else [{"name": nm, "at": 0.2}]
                sc["sfx"] = [{k2: x for k2, x in e.items() if x is not None} for e in sc["sfx"]]
        out.append(sc)
        n_events = len(v["shots"]) + len(v["actions"]) + events_extra
        report["scenes"].append({"dur_est": round(dur, 2), "shots": len(v["shots"]), "actions": len(v["actions"]), "events": n_events,
                                 "event_gap_est": round(dur / max(1, n_events), 2)})
        total_t += dur
    place_props(out, scenes, props, names, hero, vocab, report)
    # -- whole-short checks (report; the fills above already enforce them)
    moving = sum(1 for sc in out for sh in sc["visual"]["shots"] if sh.get("camera") not in ("static", None))
    nshots = sum(len(sc["visual"]["shots"]) for sc in out)
    runs, cur = 1, 1
    for a, b in zip(hist_shots, hist_shots[1:]):
        cur = cur + 1 if a == b else 1
        runs = max(runs, cur)
    report.update(seconds_est=round(total_t, 1), shots=nshots, cuts_per_10s=round(nshots / max(1, total_t) * 10, 1),
                  distinct_angles=len(set(hist_shots)), max_same_run=runs, camera_moving_pct=round(100 * moving / max(1, nshots)),
                  actions_per_s=round(sum(len(sc["visual"]["actions"]) for sc in out) / max(1, total_t), 2), snaps=snaps,
                  max_scene_s=max((x["dur_est"] for x in report["scenes"]), default=0))
    if report["distinct_angles"] < tg["min_distinct_angles"] and len(rotation) >= tg["min_distinct_angles"]:
        # widen the palette: re-type the most common framing until 6 distinct angles are used
        used = set(hist_shots)
        spare = [x for x in rotation if x not in used]
        for sc in out:
            for sh in sc["visual"]["shots"][1:]:
                if spare and hist_shots.count(sh["shot"]) > 2:
                    hist_shots[hist_shots.index(sh["shot"])] = spare[0]
                    sh["shot"] = spare.pop(0)
        report["distinct_angles"] = len({sh["shot"] for sc in out for sh in sc["visual"]["shots"]})
    lo, hi = tg["cuts_per_10s"]
    if not lo <= report["cuts_per_10s"] <= hi + 1:
        report["warnings"].append(f"cuts per 10 s {report['cuts_per_10s']} outside {lo}-{hi}")
    return out, {"hero": hero, "cast": cast, "names": names, "voices": voices, "cast_in": [{k: x for k, x in c.items() if k != "_orig"} for c in cast_in]}, report

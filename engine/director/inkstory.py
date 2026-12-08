"""Ink story shorts: a true physical cause-and-effect story told as a vertical ink-cartoon short (scene3d look "ink",
castStyle "ink", cameraStyle "glide").

Beat structure (one scene per beat, in this order; beats marked * may repeat):
  hook -> setting -> beat* (escalating) -> snap -> deadpan (two short flat lines) -> analogy -> consequence -> callback
Craft rules carried into the spec:
  * ~3.7 spoken words per second; a scene's words are checked against that budget (warn, never pad).
  * never describe on screen what the viewer already sees: stickers carry numbers and units only, not the narration.
  * reactions land just before their word (the ink runtime leads cued actions by 2 frames in an ink world).
  * the camera grammar (glide) cuts on big jumps and glides on small ones, creeps in on every hold and punches on the snap
    word; shots here only choose framing and subject.

    from engine.director.inkstory import make_spec, DEMO
    spec = make_spec(DEMO, seed=1)          # or make_spec(None) for the demo, or your own outline dict

Outline: {title, voice?, speed?, set: {...scene3d set}, cast: [{name, ...}], hero, beats: [{beat, say, who?, do?, expr?,
cue?, shot?, subject?, sticker?, sticker_cue?, hud?}], sources: [urls]}. Text from an outline is data: it is cleaned
and length-capped; it only ever reaches spoken/caption text and sticker text.
"""
import copy
import random
import re

BEATS = ["hook", "setting", "beat", "snap", "deadpan", "analogy", "consequence", "callback"]
WPS = 3.7
MAX_SAY = 60          # words per beat (hard cap)
MAX_STICKER = 24      # characters

# shot grammar per beat: (shot, camera hint) — the glide grammar decides cut vs glide between them
SHOTS = {
    "hook": [("close", "push")],
    "setting": [("wide", "static")],
    "beat": [("medium", "push"), ("full", "static"), ("close", "push"), ("over_shoulder", "static")],
    "snap": [("close", "snap")],
    "deadpan": [("medium", "static")],
    "analogy": [("insert", "static"), ("close", "push")],
    "consequence": [("wide", "static")],
    "callback": [("close", "push")],
}
DEFAULT_DO = {"hook": ("react", "shock"), "setting": ("look", None), "beat": ("point", "surprised"), "snap": ("react", "shock"),
              "deadpan": ("shrug", "deadpan"), "analogy": ("show", "smug"), "consequence": ("react", "sad"), "callback": ("cheer", "happy")}

# ---------------------------------------------------------------------------------------------------------------------------
# Built-in demo: the 2013 "melting car" skyscraper in the City of London (20 Fenchurch Street). True, physical cause and effect:
# a concave glass facade focused sunlight onto Eastcheap, softening parts of a parked car and scorching a shop's doormat;
# a reporter fried an egg on the pavement; screening went up that autumn and a permanent sunshade in 2014.
# Characters are invented stand-ins (no real people's names); no brands are named.
# Sources:
#   https://en.wikipedia.org/wiki/20_Fenchurch_Street
#   https://www.bbc.co.uk/news/magazine-23944679
#   https://www.bbc.co.uk/news/uk-england-london-23948811
#   https://edition.cnn.com/2013/09/03/world/europe/uk-london-building-melts-car/index.html
#   https://www.cityam.com/eggsclusive-we-use-walkie-talkie-melt-car-fenchurch-street-scorchie-light-beam-fry-egg/
#   https://www.independent.co.uk/news/uk/home-news/walkie-talkie-skyscraper-to-be-fitted-with-permanent-sunshade-after-it-melted-cars-9379037.html
# ---------------------------------------------------------------------------------------------------------------------------
DEMO = {
    "title": "The Tower That Melted a Car",
    "voice": "am_michael", "speed": 1.12,
    "set": {"kind": "downtown", "time": "day", "vehicles": [{"kind": "car", "name": "car", "at": "bus stop", "color": "#e2533f"}]},
    "cast": [
        {"name": "Driver", "role": "hero", "hair": "short", "top": "#2f7fc1", "at": "street"},
        {"name": "Shopkeeper", "body": "round", "accessory": ["apron", "mustache"], "hair": "bald", "at": "lobby"},
        {"name": "Reporter", "hair": "bob", "top": "#f2b33a", "accessory": ["glasses"], "at": "food cart"},
    ],
    "hero": "Driver",
    "beats": [
        {"beat": "hook", "say": "In 2013, a skyscraper in London melted a car.", "who": "Driver", "do": "react", "expr": "shock", "cue": "melted"},
        {"beat": "setting", "say": "Its glass front curved inward, like the inside of a spoon, facing the street.", "subject": "street"},
        {"beat": "beat", "say": "On sunny afternoons that curve collected sunlight and aimed it at one strip of road.", "who": "Driver", "do": "look", "cue": "aimed"},
        {"beat": "beat", "say": "A parked car's mirror and badge went soft and sagged.", "who": "Driver", "do": "point", "expr": "surprised", "cue": "sagged", "subject": "car"},
        {"beat": "beat", "say": "Next door, a shop's doormat started to scorch.", "who": "Shopkeeper", "do": "panic", "expr": "panic", "cue": "scorch", "subject": "Shopkeeper"},
        {"beat": "snap", "say": "So a reporter fried an egg. On the pavement.", "who": "Reporter", "do": "react", "expr": "shock", "cue": "pavement", "subject": "Reporter"},
        {"beat": "deadpan", "say": "It cooked. Nobody ate it.", "who": "Reporter", "do": "shrug", "expr": "deadpan", "cue": "Nobody", "subject": "Reporter"},
        {"beat": "analogy", "say": "The tower was a magnifying glass thirty-eight storeys tall.", "who": "Driver", "do": "point", "expr": "smug", "cue": "magnifying", "sticker": "38 STOREYS", "sticker_cue": "thirty-eight"},
        {"beat": "consequence", "say": "Reflected light was measured at up to six times brighter than direct sun. The owners paid for repairs and added a permanent sunshade.",
         "subject": "street", "who": "Shopkeeper", "do": "nod", "cue": "sunshade", "sticker": "x6 SUN", "sticker_cue": "six"},
        {"beat": "callback", "say": "The street is safe now. Eggs go back in the pan.", "who": "Reporter", "do": "cheer", "expr": "happy", "cue": "pan", "subject": "Reporter"},
    ],
    "sources": [
        "https://en.wikipedia.org/wiki/20_Fenchurch_Street",
        "https://www.bbc.co.uk/news/magazine-23944679",
        "https://www.bbc.co.uk/news/uk-england-london-23948811",
        "https://edition.cnn.com/2013/09/03/world/europe/uk-london-building-melts-car/index.html",
        "https://www.cityam.com/eggsclusive-we-use-walkie-talkie-melt-car-fenchurch-street-scorchie-light-beam-fry-egg/",
        "https://www.independent.co.uk/news/uk/home-news/walkie-talkie-skyscraper-to-be-fitted-with-permanent-sunshade-after-it-melted-cars-9379037.html",
    ],
}


def _clean(s, n=None):
    s = re.sub(r"[<>{}\[\]`\\]", "", str(s or "")).replace("\u0000", "")
    s = re.sub(r"\s+", " ", s).strip()
    if n:
        w = s.split(" ")
        s = " ".join(w[:n]) if len(w) > n else s
    return s


def _words(s):
    return re.findall(r"[A-Za-z0-9'’-]+", s)


def _cue(say, want):
    """A cue must be words copied from the scene's narration: keep `want` if present, else the longest content word."""
    ws = _words(say)
    low = [w.lower().strip("'’") for w in ws]
    if want:
        wl = [w.lower().strip("'’") for w in _words(want)]
        for i in range(len(low) - len(wl) + 1):
            if wl and low[i:i + len(wl)] == wl:
                return " ".join(ws[i:i + len(wl)])
    cand = [w for w in ws if len(w) > 3] or ws
    return max(cand, key=len) if cand else None


def order_beats(beats):
    """Put beats in the house order (hook, setting, escalating beats, snap, deadpan, analogy, consequence, callback);
    unknown beat names become escalating beats; missing required beats are reported, not invented."""
    rank = {b: i for i, b in enumerate(BEATS)}
    out = []
    for i, b in enumerate(beats or []):
        if isinstance(b, str):
            b = {"say": b}
        b = dict(b)
        name = str(b.get("beat") or "beat").lower().strip()
        b["beat"] = name if name in rank else "beat"
        out.append((rank[b["beat"]], i, b))
    out.sort(key=lambda x: (x[0], x[1]))
    beats = [b for _, _, b in out]
    missing = [b for b in BEATS if b != "beat" and not any(x["beat"] == b for x in beats)]
    return beats, missing


def make_spec(outline=None, seed=0):
    """Outline (or the built-in demo) -> a vertical video.json dict for `studio make`."""
    o = copy.deepcopy(outline if outline else DEMO)
    rnd = random.Random(int(seed or 0) * 7919 + 17)
    beats, missing = order_beats(o.get("beats"))
    if not beats:
        raise ValueError("inkstory: outline has no beats")
    names = []
    cast = []
    for c in (o.get("cast") or [])[:6]:
        c = {"name": c} if isinstance(c, str) else dict(c)
        c["name"] = _clean(c.get("name") or "Pip", 3)
        c.pop("src", None); c.pop("lib", None)
        names.append(c["name"])
        cast.append(c)
    hero = o.get("hero") if o.get("hero") in names else (names[0] if names else None)
    warn = [f"missing beat: {m}" for m in missing]
    scenes, beat_k = [], {}
    for i, b in enumerate(beats):
        say = _clean(b.get("say"), MAX_SAY)
        if not say:
            continue
        kind = b["beat"]
        k = beat_k.get(kind, 0); beat_k[kind] = k + 1
        secs = len(_words(say)) / WPS
        if kind == "deadpan" and len(re.findall(r"[.!?]", say)) < 2:
            warn.append(f"deadpan beat should be two short lines: {say!r}")
        if secs > 9:
            warn.append(f"{kind} beat runs ~{secs:.0f}s at {WPS} words/s; consider splitting")
        opts = SHOTS.get(kind, SHOTS["beat"])
        shot, cam = opts[(k + (rnd.randrange(len(opts)) if kind == "beat" else 0)) % len(opts)]
        who = b.get("who") if b.get("who") in names else hero
        subject = b.get("subject") or who or "street"
        if isinstance(subject, str) and subject not in names and shot in ("close", "over_shoulder") and who:
            subject = who   # a close shot needs a person
        do_v, do_e = DEFAULT_DO.get(kind, ("react", None))
        act = {"who": who, "do": b.get("do") or do_v}
        if b.get("expr") or do_e:
            act["expr"] = b.get("expr") or do_e
        cue = _cue(say, b.get("cue"))
        if cue:
            act["cue"] = cue
        if b.get("to"):
            act["to"] = _clean(b["to"], 4)
        sh = {"shot": shot, "subject": subject, "camera": cam}
        if kind == "snap" and cue:
            sh["camera"] = "snap"; sh["cue"] = None
        sh = {k2: v for k2, v in sh.items() if v is not None}
        vis = {"type": "scene3d", "shots": [sh], "actions": [act] if who else []}
        if b.get("sticker"):
            st = {"text": _clean(b["sticker"])[:MAX_STICKER], "dur": 1.6, "style": "card"}
            sc = _cue(say, b.get("sticker_cue")) if b.get("sticker_cue") else None
            if sc:
                st["cue"] = sc
            vis["stickers"] = [st]
        if not scenes:   # the first scene starts the world and carries the look
            vis = {"type": "scene3d", "set": o.get("set") or {"kind": "town", "time": "day"}, "cast": cast,
                   "look": "ink", "castStyle": "ink", "cameraStyle": "glide", "pace": "lively", **vis}
        scenes.append({"id": f"s{len(scenes) + 1}", "beat": kind, "say": say, "visual": vis})
    spec = {
        "title": _clean(o.get("title") or "Ink story", 12),
        "mode": "short", "format": "vertical", "theme": "poster", "fps": 30,
        "voice": {"voice": o.get("voice") or "am_michael", "speed": float(o.get("speed") or 1.1)},
        "music": {"mood": o.get("music") or "sitcom", "volume": 0.07},
        "captionStyle": "pop", "captionWords": 3, "transition": "cut", "progress": False, "chrome": {"chapter": False},
        "sfx": {"auto": True}, "end": "cut",
        "look": "ink", "cameraStyle": "glide",
        "targetSeconds": round(sum(len(_words(s["say"])) for s in scenes) / WPS / float(o.get("speed") or 1.1) * 1.1 + 1),
        "scenes": scenes,
        "director": {"mode": "short", "style": "inkstory", "seed": int(seed or 0), "beats": [s["beat"] for s in scenes],
                     "sources": [str(u) for u in (o.get("sources") or []) if re.match(r"^https://[^\s\"'<>]+$", str(u))],
                     "warnings": warn},
    }
    return spec


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(make_spec(None, int(sys.argv[1]) if len(sys.argv) > 1 else 0), indent=1))

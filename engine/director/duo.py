"""Duo shorts: a human host and a floating robot sidekick talk a topic through (vertical, scene3d, one scene per line).

    make_spec(outline, seed)  -> a complete vertical video.json (dict)
    FORMATS                   -> reusable dialogue shapes: beat structure + a prompt fragment a local LLM can fill
    prompt(fmt, topic)        -> the full fill-in prompt for one format

outline = {"topic": str, "host": name|{...}, "sidekick": name|{...}, "set": "studio_night", "pose": "seated"|"standing",
           "lines": [{"who": "host"|"sidekick"|<name>, "say": str, "emote", "gesture", "sticker", "icon", "react", "look", "shot"}]}

Every line becomes one scene (its own TTS voice via the top-level "cast"); all scenes share one scene3d world, so the set,
the cast, their seats and the camera's 180-degree line carry over between lines. Hosts and the sidekick are original,
generic designs (no real people, no brands).

CLI:  python engine/director/duo.py --demo money|cs --out <project_dir>
      python engine/director/duo.py --formats            (list the formats)
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path

# ---------- vocab the runtime understands (46b / 46d) ----------
EMOTES = ["neutral", "skeptical", "shocked", "smug", "thinking", "laugh", "happy", "sad", "confused", "proud", "deadpan", "panic"]
GESTURES = ["palms", "point", "count", "facepalm", "shrug", "think", "nod", "shake", "laugh", "wave", "cheer", "spin", "bounce"]
ICONS = ["question", "exclaim", "check", "cross", "loading", "heart", "money", "idea"]
TONES = ["yes", "no", "fact", "money", "warning"]
SHOTS = ["close", "medium", "two"]

# ---------- original generic hosts and sidekicks ----------
HOSTS = {
    "Maya": {"look": {"hair": "bun", "hairColor": "#2b1d17", "skin": 3, "outfit": "hoodie", "top": "#3d5a80", "bottom": "#2f3640"}, "voice": "af_bella", "speed": 1.08},
    "Theo": {"look": {"hair": "curly", "hairColor": "#3b2a20", "skin": 1, "outfit": "sweater", "top": "#c46a3a", "bottom": "#3b4a5e", "accessory": ["glasses"]}, "voice": "am_michael", "speed": 1.08},
    "Jun": {"look": {"hair": "fade", "hairColor": "#1d1a1a", "skin": 2, "outfit": "casual", "top": "#2e7d6b", "bottom": "#2b2630"}, "voice": "am_eric", "speed": 1.1},
    "Rosa": {"look": {"hair": "long", "hairColor": "#4a2a1a", "skin": 4, "outfit": "blazer", "top": "#6b4a8a", "shirtColor": "#f2efe6", "bottom": "#2b2630"}, "voice": "af_heart", "speed": 1.08},
}
SIDEKICKS = {
    "Bolt": {"look": {}, "voice": "am_puck", "speed": 1.14},
    "Pip": {"look": {"color": "#dfe9f0", "accent": "#7c5cff", "glow": "#ffd27a"}, "voice": "af_nicole", "speed": 1.12},
    "Nori": {"look": {"color": "#f3dccb", "accent": "#2fb5a5", "glow": "#9cf0ff", "ring": False}, "voice": "af_sky", "speed": 1.12},
}

# ---------- dialogue shapes ----------
_LINE_RULES = ("Return JSON: {\"lines\": [{\"who\": \"host\"|\"sidekick\", \"say\": \"...\", \"emote\": one of " + "|".join(EMOTES)
               + ", \"gesture\": one of " + "|".join(GESTURES) + " (\"count:3\" counts on fingers), \"sticker\": {\"text\": 1-2 words, \"tone\": "
               + "|".join(TONES) + "} (optional, at most every other line), \"icon\": " + "|".join(ICONS) + " (sidekick screen, optional)}]}. "
               "Each line at most 16 words, spoken, plain words (no emoji, no stage directions in say). Facts must be true and checkable; "
               "humour comes from the dynamic, never from ethnicity, religion, nationality, gender or disability.")
FORMATS = {
    "myth_vs_fact": {
        "title": "Myth vs fact",
        "beats": [
            {"who": "sidekick", "beat": "states the popular myth confidently", "emote": "smug", "gesture": "palms"},
            {"who": "host", "beat": "doubts it in a few words", "emote": "skeptical", "gesture": "shrug", "sticker": {"text": "MYTH?", "tone": "warning"}},
            {"who": "sidekick", "beat": "doubles down with the reason people believe it", "emote": "thinking", "icon": "question"},
            {"who": "host", "beat": "the fact, with one number or mechanism", "emote": "neutral", "gesture": "point", "sticker": {"text": "FACT", "tone": "fact"}},
            {"who": "sidekick", "beat": "short shocked reaction", "emote": "shocked", "icon": "exclaim"},
            {"who": "host", "beat": "the one-line takeaway", "emote": "smug", "gesture": "palms"},
        ],
        "prompt": "Format MYTH VS FACT about {topic}: the sidekick believes a common myth, the host corrects it with one concrete fact. ",
    },
    "is_it_true": {
        "title": "Is it true that...",
        "beats": [
            {"who": "sidekick", "beat": "asks 'Is it true that ...?' about a claim", "emote": "thinking", "icon": "question"},
            {"who": "host", "beat": "the verdict in one word plus a hook", "emote": "smug", "gesture": "nod", "sticker": {"text": "YES", "tone": "yes"}},
            {"who": "sidekick", "beat": "asks how", "emote": "confused", "icon": "loading"},
            {"who": "host", "beat": "the mechanism in one sentence", "emote": "neutral", "gesture": "palms"},
            {"who": "host", "beat": "the catch or condition", "emote": "skeptical", "gesture": "point", "sticker": {"text": "BUT", "tone": "warning"}},
            {"who": "sidekick", "beat": "sums it up in plain words", "emote": "happy", "icon": "check"},
        ],
        "prompt": "Format IS IT TRUE THAT about {topic}: the sidekick asks about one claim, the host gives a verdict (yes / no / sort of), the reason and the catch. ",
    },
    "eli5": {
        "title": "Explain it like I'm five",
        "beats": [
            {"who": "sidekick", "beat": "admits it does not get the concept", "emote": "confused", "icon": "question"},
            {"who": "host", "beat": "an everyday analogy", "emote": "happy", "gesture": "palms"},
            {"who": "sidekick", "beat": "repeats the analogy back, slightly wrong", "emote": "thinking", "icon": "loading"},
            {"who": "host", "beat": "the fix, one sentence", "emote": "neutral", "gesture": "point"},
            {"who": "host", "beat": "where it shows up in real life", "emote": "smug", "gesture": "palms", "sticker": {"text": "REAL LIFE", "tone": "fact"}},
            {"who": "sidekick", "beat": "gets it, delighted", "emote": "laugh", "icon": "idea", "gesture": "spin"},
        ],
        "prompt": "Format EXPLAIN LIKE I'M FIVE about {topic}: one everyday analogy, a near-miss, the correction, one real use. ",
    },
    "three_reasons": {
        "title": "Three reasons",
        "beats": [
            {"who": "sidekick", "beat": "asks why the thing happens / matters", "emote": "skeptical", "icon": "question"},
            {"who": "host", "beat": "promises three reasons", "emote": "smug", "gesture": "count:3"},
            {"who": "host", "beat": "reason one", "emote": "neutral", "gesture": "count:1", "sticker": {"text": "ONE", "tone": "fact"}},
            {"who": "host", "beat": "reason two", "emote": "neutral", "gesture": "count:2", "sticker": {"text": "TWO", "tone": "fact"}},
            {"who": "sidekick", "beat": "a quick reaction", "emote": "shocked", "icon": "exclaim"},
            {"who": "host", "beat": "reason three, the surprising one", "emote": "smug", "gesture": "count:3", "sticker": {"text": "THREE", "tone": "money"}},
        ],
        "prompt": "Format THREE REASONS about {topic}: the host gives exactly three short reasons, the third the most surprising. ",
    },
    "hot_take": {
        "title": "Hot take + rebuttal",
        "beats": [
            {"who": "host", "beat": "a bold one-line opinion", "emote": "smug", "gesture": "point", "sticker": {"text": "HOT TAKE", "tone": "warning"}},
            {"who": "sidekick", "beat": "pushes back", "emote": "skeptical", "icon": "cross"},
            {"who": "host", "beat": "the best argument for the take", "emote": "neutral", "gesture": "palms"},
            {"who": "sidekick", "beat": "the best counter-argument", "emote": "thinking", "icon": "loading"},
            {"who": "host", "beat": "concedes the fair part", "emote": "thinking", "gesture": "shrug"},
            {"who": "sidekick", "beat": "the balanced conclusion", "emote": "happy", "icon": "check", "sticker": {"text": "IT DEPENDS", "tone": "fact"}},
        ],
        "prompt": "Format HOT TAKE + REBUTTAL about {topic}: a spicy but fair opinion, a real counter-argument, a balanced ending. ",
    },
    "news_30s": {
        "title": "News in 30 seconds",
        "beats": [
            {"who": "host", "beat": "the headline in one line", "emote": "neutral", "gesture": "palms", "sticker": {"text": "NEWS", "tone": "fact"}},
            {"who": "sidekick", "beat": "asks what it means for normal people", "emote": "confused", "icon": "question"},
            {"who": "host", "beat": "the one number that matters", "emote": "shocked", "gesture": "point", "sticker": {"text": "THE NUMBER", "tone": "money"}},
            {"who": "host", "beat": "what changes next", "emote": "neutral", "gesture": "palms"},
            {"who": "sidekick", "beat": "a short reaction", "emote": "shocked", "icon": "exclaim"},
            {"who": "host", "beat": "what to do about it", "emote": "smug", "gesture": "nod"},
        ],
        "prompt": "Format NEWS IN 30 SECONDS about {topic}: headline, the number, what changes, what to do. Only facts from the sources given. ",
    },
    "quiz_bot": {
        "title": "Quiz the bot",
        "beats": [
            {"who": "host", "beat": "asks the sidekick a trivia question", "emote": "smug", "gesture": "point"},
            {"who": "sidekick", "beat": "confident wrong answer", "emote": "smug", "icon": "check"},
            {"who": "host", "beat": "nope, plus the right answer", "emote": "laugh", "gesture": "shake", "sticker": {"text": "NOPE", "tone": "no"}},
            {"who": "host", "beat": "why the right answer is right", "emote": "neutral", "gesture": "palms"},
            {"who": "sidekick", "beat": "graceful defeat", "emote": "sad", "icon": "cross"},
        ],
        "prompt": "Format QUIZ THE BOT about {topic}: one question, the bot's confident wrong answer, the right answer and why. ",
    },
}


def prompt(fmt, topic):
    """The fill-in prompt for a local LLM: format intro + beat list + output rules."""
    F = FORMATS[fmt]
    beats = "\n".join(f"{i + 1}. {b['who']}: {b['beat']} (emote {b.get('emote', 'neutral')}"
                      + (f", gesture {b['gesture']}" if b.get("gesture") else "") + (f", icon {b['icon']}" if b.get("icon") else "")
                      + (f", sticker {b['sticker']['text']}" if b.get("sticker") else "") + ")" for i, b in enumerate(F["beats"]))
    return F["prompt"].format(topic=_txt(topic, 80)) + "Beats:\n" + beats + "\n" + _LINE_RULES


def skeleton(fmt):
    """The beat list as outline lines with empty `say` (an LLM fills them in)."""
    return [dict({k: v for k, v in b.items() if k != "beat"}, say="") for b in FORMATS[fmt]["beats"]]


# ---------- spec ----------
def _txt(x, n=200):
    s = "" if x is None or isinstance(x, (dict, list)) else str(x)
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f<>`]", " ", s)).strip()[:n]


def _pick(table, want, rnd, avoid=None):
    if isinstance(want, dict):
        name = _txt(want.get("name"), 24) or rnd.choice(sorted(table))
        base = table.get(name, {"look": {}, "voice": None, "speed": 1.1})
        look = dict(base["look"], **{k: v for k, v in want.items() if k not in ("name", "voice", "speed")})
        return {"name": name, "look": look, "voice": want.get("voice") or base.get("voice"), "speed": want.get("speed") or base.get("speed", 1.1)}
    names = [n for n in sorted(table) if n != avoid]
    name = _txt(want, 24) if want else rnd.choice(names)
    base = table.get(name) or table[rnd.choice(names)]
    return {"name": name, "look": dict(base["look"]), "voice": base.get("voice"), "speed": base.get("speed", 1.1)}


def _line(ln, host, bot):
    who = str(ln.get("who", "host")).strip()
    wk = who.lower()
    name = bot["name"] if wk in ("sidekick", "bot", "robot", "drone", bot["name"].lower()) else host["name"]
    out = {"who": name, "say": _txt(ln.get("say"), 220)}
    em = _txt(ln.get("emote") or ln.get("emotion"), 20).lower()
    if em:
        out["emote"] = em
    g = _txt(ln.get("gesture"), 20).lower()
    if g and g.split(":")[0] in GESTURES:
        out["gesture"] = g
    st = ln.get("sticker")
    if isinstance(st, str) and _txt(st, 24):
        out["sticker"] = {"text": _txt(st, 24).upper()}
    elif isinstance(st, dict) and _txt(st.get("text"), 24):
        out["sticker"] = {"text": _txt(st["text"], 24).upper()}
        if st.get("tone") in TONES:
            out["sticker"]["tone"] = st["tone"]
        if st.get("cue"):
            out["sticker"]["cue"] = _txt(st["cue"], 40)
    ic = _txt(ln.get("icon"), 12).lower()
    if ic in ICONS:
        out["icon"] = ic
    for k in ("react", "look", "shot"):
        v = _txt(ln.get(k), 20).lower()
        if v:
            out[k] = v
    return out


def make_spec(outline, seed=0):
    """outline → full vertical video.json (dict). Deterministic for a given (outline, seed)."""
    rnd = random.Random(seed)
    host = _pick(HOSTS, outline.get("host"), rnd)
    bot = _pick(SIDEKICKS, outline.get("sidekick"), rnd)
    if bot["name"] == host["name"]:
        bot["name"] += " Bot"
    topic = _txt(outline.get("topic"), 90) or "a quick explainer"
    standing = str(outline.get("pose", "seated")).lower().startswith("stand")
    lines = [_line(ln, host, bot) for ln in (outline.get("lines") or []) if isinstance(ln, dict) and _txt(ln.get("say"))][:30]
    if not lines:
        raise ValueError("outline has no lines with `say`")
    set_kind = _txt(outline.get("set"), 24) or "studio_night"
    host_def = dict({"name": host["name"], "role": "hero", "style": "faceted", "at": "standing spot" if standing else "host chair"}, **host["look"])
    bot_def = dict({"name": bot["name"], "kind": "sidekick", "at": "bot spot", "hover": 1.0}, **bot["look"])
    if standing:
        bot_def.update(at=[0.55, 0.9], hover=1.2)
    scenes = []
    for i, ln in enumerate(lines):
        vis = {"type": "scene3d"}
        if i == 0:
            vis.update({"set": {"kind": set_kind, "time": "night"}, "style": "flat", "outline": False, "castStyle": "faceted",
                        "cast": [host_def, bot_def], "actions": [] if standing else [{"who": host["name"], "do": "sit", "at": 0}]})
        scenes.append({"id": f"s{i + 1}", "say": ln["say"], "lines": [ln], "visual": vis})
    spec = {
        "title": _txt(outline.get("title"), 80) or topic[:1].upper() + topic[1:],
        "mode": "short", "format": "vertical", "theme": "poster", "fps": 30,
        "voice": {"voice": host["voice"] or "af_bella", "speed": host["speed"]},
        "cast": {host["name"]: {"voice": host["voice"] or "af_bella", "speed": host["speed"]}, bot["name"]: {"voice": bot["voice"] or "am_puck", "speed": bot["speed"]}},
        "music": {"mood": "focus", "volume": 0.18},
        "captionStyle": "word", "captionWords": 3, "transition": "cut", "progress": False, "chrome": {"chapter": False},
        "sfx": {"auto": True}, "end": "cut",
        "director": {"mode": "short", "style": "duo", "format": outline.get("format") or "custom", "topic": topic, "seed": seed},
        "scenes": scenes,
    }
    return spec


# ---------- built-in demos (original scripts) ----------
DEMOS = {
    "money": {
        "topic": "how short-form creators actually get paid", "title": "How Creators Get Paid", "format": "myth_vs_fact",
        "host": "Maya", "sidekick": "Bolt",
        "lines": [
            {"who": "sidekick", "say": "Easy. A million views means a million dollars. Everyone knows that.", "emote": "smug", "gesture": "palms", "icon": "money"},
            {"who": "host", "say": "Not even close.", "emote": "skeptical", "gesture": "shrug", "sticker": {"text": "MYTH", "tone": "no"}, "react": "shocked"},
            {"who": "host", "say": "Short video ads are pooled, then split by each creator's share of views. That works out to cents per thousand.",
             "emote": "neutral", "gesture": "palms", "sticker": {"text": "CENTS", "tone": "money", "cue": "cents"}},
            {"who": "sidekick", "say": "Cents? Then how does anyone pay rent?", "emote": "shocked", "icon": "question"},
            {"who": "host", "say": "Three ways. Brand deals, affiliate links, and their own products.", "emote": "smug", "gesture": "count:3", "react": "thinking"},
            {"who": "host", "say": "The views are the storefront. The deals pay the bills.", "emote": "smug", "gesture": "point", "sticker": {"text": "YES", "tone": "yes", "cue": "deals"}},
            {"who": "sidekick", "say": "So I should stop counting views and start counting sponsors.", "emote": "thinking", "icon": "loading"},
            {"who": "host", "say": "Exactly. Now go pitch.", "emote": "laugh", "gesture": "nod", "react": "laugh"},
        ],
    },
    "cs": {
        "topic": "what a hash table is", "title": "Hash Tables in 30 Seconds", "format": "eli5",
        "host": "Theo", "sidekick": "Pip",
        "lines": [
            {"who": "sidekick", "say": "How do you find one name in a billion so fast?", "emote": "confused", "icon": "question"},
            {"who": "host", "say": "Picture a coat check. You hand over a coat, you get a ticket number.", "emote": "happy", "gesture": "palms"},
            {"who": "host", "say": "A hash function turns the name into that number, so you jump straight to its hook.",
             "emote": "neutral", "gesture": "point", "sticker": {"text": "O(1)", "tone": "fact", "cue": "straight"}},
            {"who": "sidekick", "say": "And if two coats get the same ticket?", "emote": "skeptical", "icon": "exclaim"},
            {"who": "host", "say": "A collision. That hook just holds a short list, and you check each one.", "emote": "thinking", "gesture": "count:2", "react": "thinking"},
            {"who": "host", "say": "Keep the lists short and lookups stay instant. That's every dictionary in your code.",
             "emote": "smug", "gesture": "palms", "sticker": {"text": "FACT", "tone": "yes", "cue": "dictionary"}},
            {"who": "sidekick", "say": "So I'm basically a very fancy coat check.", "emote": "laugh", "gesture": "spin", "icon": "idea", "react": "laugh"},
        ],
    },
}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Duo shorts: host + sidekick dialogue → scene3d video.json")
    ap.add_argument("--demo", choices=sorted(DEMOS))
    ap.add_argument("--outline", help="path to an outline JSON")
    ap.add_argument("--out", help="project dir (video.json is written there)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--formats", action="store_true", help="list the dialogue formats")
    ap.add_argument("--prompt", nargs=2, metavar=("FORMAT", "TOPIC"), help="print the LLM fill-in prompt for a format")
    a = ap.parse_args(argv)
    if a.formats:
        for k, F in FORMATS.items():
            print(f"{k:14s} {F['title']} ({len(F['beats'])} beats)")
        return 0
    if a.prompt:
        print(prompt(a.prompt[0], a.prompt[1]))
        return 0
    if not (a.demo or a.outline):
        ap.error("give --demo or --outline")
    outline = DEMOS[a.demo] if a.demo else json.loads(Path(a.outline).read_text())
    spec = make_spec(outline, a.seed)
    if a.out:
        d = Path(a.out).expanduser()
        d.mkdir(parents=True, exist_ok=True)
        (d / "video.json").write_text(json.dumps(spec, indent=2))
        print(f"wrote {d / 'video.json'} ({len(spec['scenes'])} scenes)")
    else:
        print(json.dumps(spec, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

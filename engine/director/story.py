"""Staged story pipeline for the cartoon shorts (duo, inkstory, every low-poly preset).

One-shot script generation made shorts that did not make sense. Here every short goes through five stages, each saved in
the project's director/ folder so anyone can read why a video came out the way it did:

    premise.json  PREMISE CARD   want / obstacle / rule / ending (+ title, setting, props, cast). Regenerated when a field
                                 is missing, vague, or the ending does not follow (deterministic + a strict model check).
    beats.json    BEAT SHEET     5-8 beats: hook, setup, escalation x2-3, turn, payoff, button; each states what CHANGES.
                                 A beat that changes nothing is cut.
    shots.json    SHOT SCRIPT    per shot: set, who is on screen + where + doing what (a renderer verb), props, emotions, camera,
                                 the line and its speaker, on-screen text, "what the viewer sees". Every value is validated
                                 against the renderer catalog: mapped to the nearest real value or dropped, and each mapping
                                 is recorded (never silently emitted).
    critic.json   CRITIC         deterministic checks (check_shots, below) + a separate model call; only failing shots are
                                 rewritten; at most 2 rounds; the best-scoring draft wins.
    video.json    COMPILE        to the existing spec builders (duo.make_spec, inkstory.make_spec, stage3d.stage).

The schema is documented once in skills/video-studio/references/story-script.md; agents/story-writer.md (Claude) follows it.
Deterministic checks live in code (check_premise, check_beats, check_shots), never only in a prompt.
"""
import difflib
import json
import re
import time
from pathlib import Path

from . import length as L
from . import stage3d as S3

PROMPTS = Path(__file__).resolve().parent / "prompts" / "story"
BEAT_KINDS = ["hook", "setup", "escalation", "turn", "payoff", "button"]
MAX_STATIC_S = 4.0       # a shot longer than this must change action, camera or text inside it
MAX_LINE_S = 7.5         # longer lines are split into two shots
SPEECH_WPS = 3.2         # words per second of speech alone (Kokoro at ~1.1): shot-duration estimate
PRONOUN_START = re.compile(r"^\s*(he|she|they|him|her|them|his|it)\b", re.I)
AMBIGUOUS_NOUNS = {"key", "sign", "card", "plant", "ball", "box", "mindset", "energy", "bar", "case", "tip", "tips", "shake", "bill", "drink",
                   "rent", "salary", "protein", "bottle", "cup", "mug", "book", "bus", "cart", "bike",
                   "app", "application", "board", "bubble", "bubbles", "cards", "award", "badge", "bill", "bills", "line", "screen"}
STOP = set("a an the and or but of to in on at for with from by is are was were be been it its this that these those you your he she they we our "
           "my me i his her their them as so if not no do does did has have had can could will would just than then there here what why how when "
           "where who which into about over under up down out more most very one all every gets get got".split())


def P(name, **kw):
    t = (PROMPTS / f"{name}.txt").read_text()
    for k, v in kw.items():
        t = t.replace(f"<<{k}>>", str(v))
    return re.sub(r"<<[a-z_]+>>", "", t)


def words(s):
    return re.findall(r"[A-Za-z0-9'’]+", str(s or ""))


def content(s):
    return {S3._sing(w.lower()) for w in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", str(s or "")) if w.lower() not in STOP}


def sim(a, b):
    return difflib.SequenceMatcher(None, str(a or "").lower(), str(b or "").lower()).ratio()


def _s(x, n=240):
    return S3.clean_text(x, n) if isinstance(x, str) else ""


# ---------------------------------------------------------------------------------------------- catalog
class Catalog:
    """What the renderer can draw for one style. Every model value goes through norm_*: exact, mapped (recorded) or None."""

    def __init__(self, style, preset=None, vocab=None, cast=None):
        self.style = style
        self.preset = preset or {}
        self.notes = []             # every mapping / drop, saved in shots.json
        self.cast = list(cast or [])  # [{"name", "kind"?, "role"?}]
        if style == "duo":
            from . import duo
            self.family = "duo"
            self.sets = ["studio"]
            self.places = {"studio": ["desk", "screen"]}
            self.verbs = [g for g in duo.GESTURES] + ["talk", "react"]
            self.emotes = list(duo.EMOTES)
            self.framings = list(duo.SHOTS)
            self.moves = ["static"]
            self.icons = list(duo.ICONS)
            self.prop_names = list(self.icons)
            self.narrator = False
            self.vocab = None
        else:
            from .lowpoly import NO_OFFER
            self.family = "scene3d"
            self.vocab = vocab or S3.Vocab()
            v = self.vocab
            named = list((self.preset.get("sets") or [])) + (v.extra.get("sets") or []) + ["town"]
            self.sets = [s for s in dict.fromkeys(named) if s in (v.extra.get("sets") or []) or s in ("town", "room")]
            self.places = {k: list(p) for k, p in (getattr(v, "places", {}) or {}).items()}
            self.places.setdefault("town", list(S3.TOWN_PLACES))
            self.verbs = [x for x in v.values("verbs") if x not in NO_OFFER]
            self.emotes = v.values("expr")
            self.framings = v.values("shot")
            self.moves = v.values("camera")
            self.prop_names = S3.prop_menu(v)
            self.narrator = True
        self._nouns = None

    # -- value normalisation (map or drop, always recorded)
    def _pick(self, kind, val, pool, syn=None, where=""):
        x = str(val or "").strip().lower().replace(" ", "_")
        if not x:
            return None
        if x in pool:
            return x
        if syn:
            y = syn(x)
            if y in pool:
                self.notes.append(f"{where}{kind} '{val}' -> '{y}'")
                return y
        self.notes.append(f"{where}{kind} '{val}' dropped (not in the catalog)")
        return None

    def norm_verb(self, v, where=""):
        if self.family == "duo":
            base = str(v or "").split(":")[0].lower()
            syn = {"explain": "palms", "gesture": "palms", "points": "point", "count_fingers": "count", "laughs": "laugh", "nods": "nod",
                   "shake_head": "shake", "shrugs": "shrug", "thinks": "think", "facepalms": "facepalm", "waves": "wave", "cheers": "cheer",
                   "present": "palms", "show": "point", "react": "react", "talk": "talk", "speak": "talk", "say": "talk", "jump": "bounce"}
            r = self._pick("action", base, self.verbs, lambda x: syn.get(x), where)
            return (r + ":" + str(v).split(":")[1]) if r == "count" and ":" in str(v) else r
        return self._pick("action", v, self.verbs, lambda x: self.vocab.nearest("verbs", x, default=None), where)

    def norm_emote(self, e, where=""):
        if self.family == "duo":
            syn = {"shock": "shocked", "surprised": "shocked", "angry": "skeptical", "smirk": "smug", "bored": "deadpan", "sus": "skeptical",
                   "worried": "panic", "excited": "happy", "proud": "proud", "sad": "sad"}
            return self._pick("emotion", e, self.emotes, lambda x: syn.get(x), where)
        return self._pick("emotion", e, self.emotes, lambda x: self.vocab.nearest("expr", x, default=None), where)

    def norm_framing(self, f, where=""):
        if self.family == "duo":
            syn = {"wide": "two", "full": "two", "two_shot": "two", "over_shoulder": "two", "insert": "close", "closeup": "close", "close_up": "close"}
            return self._pick("framing", f, self.framings, lambda x: syn.get(x), where) or "medium"
        return self._pick("framing", f, self.framings, lambda x: self.vocab.nearest("shot", x, default=None), where) or "medium"

    def norm_move(self, m, where=""):
        if self.family == "duo":
            return "static"
        return self._pick("camera move", m, self.moves, lambda x: self.vocab.nearest("camera", x, default=None), where) or "static"

    def norm_set(self, s, where=""):
        if self.family == "duo":
            return "studio"
        x = str(s or "").strip().lower().replace(" ", "_")
        if x in self.sets:
            return x
        setd, kw, warn = S3.setting_for(str(s or ""), "", self.vocab)
        name = (setd or {}).get("name") or (setd or {}).get("kind")
        if name in self.sets:
            self.notes.append(f"{where}set '{s}' -> '{name}'" + (f" ({warn})" if warn else ""))
            return name
        if (setd or {}).get("kind") in ("town", "room"):
            self.notes.append(f"{where}set '{s}' -> '{setd['kind']}'" + (f" ({warn})" if warn else ""))
            return setd["kind"]
        self.notes.append(f"{where}set '{s}' dropped (not in the catalog)")
        return None

    def norm_prop(self, name, where=""):
        """-> {name, mode, value, exact} or None. Duo: an icon on the sidekick's screen, else a 1-2 word sticker card."""
        nm = _s(name, 4)
        if not nm:
            return None
        if self.family == "duo":
            icon_syn = {"money": "money", "cash": "money", "dollar": "money", "price": "money", "idea": "idea", "lightbulb": "idea", "bulb": "idea",
                        "question": "question", "heart": "heart", "love": "heart", "check": "check", "tick": "check", "cross": "cross", "wrong": "cross",
                        "warning": "exclaim", "alert": "exclaim", "loading": "loading", "clock": "loading", "time": "loading"}
            w = S3._sing(nm.lower().split()[-1])
            if w in self.icons or w in icon_syn:
                return {"name": nm, "mode": "icon", "value": icon_syn.get(w, w), "exact": True}
            self.notes.append(f"{where}prop '{nm}' shown as a sticker card (no drawn prop on the duo set)")
            return {"name": nm, "mode": "sticker", "value": nm.upper()[:18], "exact": False}
        m = S3.map_prop(nm, self.vocab)
        if not m:
            self.notes.append(f"{where}prop '{nm}' dropped")
            return None
        if not m.get("exact", True):
            self.notes.append(f"{where}prop '{nm}' -> {m['mode']} '{m['value']}'")
        return m

    def nouns(self):
        """Words that name a drawable thing: a line that says one of them must show it."""
        if self._nouns is None:
            if self.family == "duo":
                self._nouns = set()
            else:
                n = {S3._sing(w) for w in S3.PROP_SYN if " " not in w}
                n |= {S3._sing(x) for x in self.vocab.values("items")} | set(S3.WORLD_PROPS) | set(S3.VEHICLE_KINDS) | set(S3.ANIMALS)
                self._nouns = {w for w in n if isinstance(w, str) and w.isalpha() and w not in AMBIGUOUS_NOUNS}
        return self._nouns

    def cast_names(self):
        return [c["name"] for c in self.cast]

    def menu(self):
        return {"sets": ", ".join(self.sets), "places": "; ".join(f"{k}: {', '.join(v[:8])}" for k, v in self.places.items() if k in self.sets)[:1500],
                "verbs": ", ".join(self.verbs), "emotes": ", ".join(self.emotes), "framings": ", ".join(self.framings),
                "moves": ", ".join(self.moves), "props": ", ".join(self.prop_names),
                "cast": "; ".join(f"{c['name']}" + (f" ({c.get('kind')})" if c.get("kind") else "") + (f" [{c['role']}]" if c.get("role") else "") for c in self.cast) or "(from the premise card)"}


# ---------------------------------------------------------------------------------------------- deterministic checks
def check_premise(card, cat=None):
    """-> list of problems. Fields present, one sentence each, the ending follows (shares a concrete word with the
    want/obstacle/rule), at least one named character, title present."""
    probs = []
    for k in ("want", "obstacle", "rule", "ending"):
        v = str((card or {}).get(k) or "").strip()
        if len(words(v)) < 4:
            probs.append(f"premise: '{k}' is missing or too vague")
        elif len(words(v)) > 40:
            probs.append(f"premise: '{k}' must be one sentence (at most 30 words)")
        elif re.search(r"[.!?]\s+[A-Z]", v):
            probs.append(f"premise: '{k}' must be ONE sentence")
    if not probs:
        before = content(card.get("want")) | content(card.get("obstacle")) | content(card.get("rule"))
        if not content(card.get("ending")) & before:
            probs.append("premise: the ending does not follow from the want, the obstacle or the rule (it shares nothing with them)")
    if len(words(card.get("title"))) < 2:
        probs.append("premise: title missing")
    cast = [c for c in (card.get("cast") or []) if isinstance(c, dict) and _s(c.get("name"), 3)]
    if not cast:
        probs.append("premise: no named character")
    return probs


def check_beats(beats):
    """-> (kept beats, problems). Beats that change nothing are cut; order and counts are checked."""
    probs, kept = [], []
    for b in beats or []:
        if not isinstance(b, dict):
            continue
        ch = str(b.get("changes") or "").strip()
        if len(words(ch)) < 3 or re.match(r"^(nothing|none|n/?a|no change)\b", ch, re.I) or (kept and sim(ch, kept[-1].get("changes")) > 0.85):
            continue   # a beat that changes nothing is cut
        k = str(b.get("kind") or "").lower().strip()
        b = dict(b, kind=k if k in BEAT_KINDS else "escalation")
        kept.append(b)
    kinds = [b["kind"] for b in kept]
    if not 5 <= len(kept) <= 8:
        probs.append(f"beats: {len(kept)} beats that change something; need 5-8")
    if not kinds or kinds[0] != "hook":
        probs.append("beats: the first beat must be the hook")
    for k, need in (("setup", 1), ("escalation", 2), ("turn", 1), ("payoff", 1), ("button", 1)):
        if kinds.count(k) < need:
            probs.append(f"beats: needs {'at least ' + str(need) + ' ' if need > 1 else 'a '}{k} beat")
    if kinds.count("escalation") > 3:
        probs.append("beats: at most 3 escalation beats")
    order = [BEAT_KINDS.index(k) for k in kinds]
    if order != sorted(order):
        probs.append("beats: out of order (hook, setup, escalation, turn, payoff, button)")
    return kept, probs


def shot_seconds(shot, speed=1.1):
    say = ((shot.get("line") or {}).get("say") or "")
    return round(len(words(say)) / (SPEECH_WPS * speed / 1.1) + 0.35, 2) if say else 1.4


def _shot_has_change(shot):
    acts = [a for a in shot.get("on_screen") or [] if a.get("do")]
    return len(acts) >= 2 or (shot.get("camera") or {}).get("move") not in (None, "", "static") or bool(str(shot.get("text") or "").strip())


def _visible_words(shot, cat):
    seen = set()
    for p in shot.get("props") or []:
        nm = p.get("name") if isinstance(p, dict) else p
        seen |= {S3._sing(w.lower()) for w in words(nm)}
        if isinstance(p, dict) and isinstance(p.get("value"), str):
            seen.add(S3._sing(p["value"].lower()))
    for c in shot.get("on_screen") or []:
        seen |= {S3._sing(w.lower()) for w in words(c.get("name"))}
        kind = next((x.get("kind") for x in cat.cast if x["name"] == c.get("name")), None)
        if kind:
            seen.add(S3._sing(str(kind).lower()))
    st = shot.get("set") or ""
    seen |= {S3._sing(w.lower()) for w in re.split(r"[_ ]", st) if w}
    for pl in cat.places.get(st, []):
        seen |= {S3._sing(w.lower()) for w in words(pl)}
    return seen


def check_shots(shots, cat, card=None, beats=None, speed=1.1):
    """Deterministic checks -> [{"n", "code", "msg"}]. Codes: set, action, speaker, prop_intro, visible, too_long, static,
    teleport, repeat, pronoun, payoff, hook_match, sees, beat_cover, hook."""
    out = []

    def bad(n, code, msg):
        out.append({"n": n, "code": code, "msg": msg})
    names = {c["name"].lower() for c in cat.cast}
    shown = set()                      # props shown so far (words)
    where = {}                         # character -> set of the last shot it was in
    prev_say, says = None, []
    first_named = False
    for k, sh in enumerate(shots):
        n = sh.get("n", k + 1)
        line = sh.get("line") or {}
        say = str(line.get("say") or "")
        who = str(line.get("who") or "")
        if not sh.get("set"):
            bad(n, "set", "the shot's set is not in the catalog")
        acts = [c for c in sh.get("on_screen") or [] if c.get("do")]
        if not acts:
            bad(n, "action", "nobody on screen does a visible action")
        onscreen = {str(c.get("name") or "").lower() for c in sh.get("on_screen") or []}
        if say:
            if who.lower() == "narrator":
                if not cat.narrator:
                    bad(n, "speaker", "this style has no narrator: a character on screen must say it")
            elif who.lower() not in onscreen:
                bad(n, "speaker", f"{who or 'nobody'} speaks but is not on screen")
        vis = _visible_words(sh, cat)
        shown |= vis
        for c in acts:
            tgt = str(c.get("to") or "").strip()
            if tgt and tgt.lower() not in names and tgt.lower() not in ("camera",) and not ({S3._sing(w.lower()) for w in words(tgt)} & shown):
                bad(n, "prop_intro", f"{c.get('name')} acts on '{tgt}', which was never shown")
        if say:
            for w in content(say):
                alias = S3.PROP_SYN.get(w) or S3.PROP_SYN.get(w + "s") or (None, None)
                if w in cat.nouns() and w not in vis and S3._sing(str(alias[1] or "")) not in vis:
                    bad(n, "visible", f"the line names '{w}' but it is not in this shot's props, cast or set")
            secs = shot_seconds(sh, speed)
            if secs > MAX_LINE_S:
                bad(n, "too_long", f"the line runs ~{secs:.1f}s: split it into two shots")
            elif secs > MAX_STATIC_S and not _shot_has_change(sh):
                bad(n, "static", f"~{secs:.1f}s with no change: add a second action, a camera move or on-screen text")
            if prev_say and sim(say, prev_say) > 0.75 or any(sim(say, s) > 0.9 for s in says):
                bad(n, "repeat", "the line restates an earlier line")
            said = {w.lower() for w in words(say)}
            if not first_named and PRONOUN_START.match(say) and not (names & said):
                bad(n, "pronoun", "the line opens with a pronoun before anyone was named")
            first_named = first_named or bool(names & said) or (who.lower() in names)
            prev_say = say
            says.append(say)
        if k and sh.get("set") != shots[k - 1].get("set") and sh.get("transition") != "cut":
            who_moved = [c.get("name") for c in sh.get("on_screen") or [] if str(c.get("name") or "").lower() in where] or ["the scene"]
            bad(n, "teleport", f"{', '.join(who_moved)} jumps from {shots[k - 1].get('set')} to {sh.get('set')} without a cut")
        for c in sh.get("on_screen") or []:
            where[str(c.get("name") or "").lower()] = sh.get("set")
        if len(words(sh.get("sees"))) < 4:
            bad(n, "sees", "say in one plain sentence what the viewer sees")
    if shots:
        hook = str((shots[0].get("line") or {}).get("say") or "")
        if hook:
            from .pipeline import hook_problems
            for p in hook_problems(hook):
                bad(shots[0].get("n", 1), "hook", p)
    if beats:
        covered = {int(s.get("beat") or 0) for s in shots}
        for i, b in enumerate(beats):
            if i + 1 not in covered:
                bad(0, "beat_cover", f"beat {i + 1} ({b.get('kind')}: {str(b.get('happens'))[:60]}) has no shot")
        early = [s for s in shots if 0 < int(s.get("beat") or 0) <= len(beats) and beats[int(s["beat"]) - 1].get("kind") in ("hook", "setup")]
        late = [s for s in shots if 0 < int(s.get("beat") or 0) <= len(beats) and beats[int(s["beat"]) - 1].get("kind") in ("payoff", "button")]
        if early and late:
            def ref(s):   # what a shot refers to: its words and props (not who is in it or where: those are always shared)
                return content((s.get("line") or {}).get("say")) | {S3._sing(w.lower()) for p in s.get("props") or [] for w in words(p.get("name") if isinstance(p, dict) else p)}
            ew = set().union(*[ref(s) for s in early])
            if card:
                ew |= content(card.get("rule"))
            lw = set().union(*[ref(s) for s in late])
            if not (ew - names) & (lw - names):
                bad(late[0].get("n", 0), "payoff", "the payoff refers to nothing the hook or setup established")
    if card and card.get("title"):
        tw = content(card["title"])
        allw = set().union(*([content((s.get("line") or {}).get("say")) | content(s.get("sees")) | _visible_words(s, cat) for s in shots] or [set()]))
        if tw and len(tw & allw) < max(1, len(tw) // 2):
            bad(0, "hook_match", f"the title '{card['title']}' promises things that never happen on screen")
    return out


# ---------------------------------------------------------------------------------------------- normalisation
def normalize_shots(raw_shots, cat, card=None):
    """Model shots -> clean shots: every value validated against the catalog (mapped or dropped, recorded in cat.notes)."""
    out = []
    cast_by = {c["name"].lower(): c["name"] for c in cat.cast}
    for k, s in enumerate(raw_shots or []):
        if not isinstance(s, dict):
            continue
        n = k + 1
        wh = f"shot {n}: "
        st = cat.norm_set(s.get("set") or (card or {}).get("setting"), wh)
        on = []
        for c in (s.get("on_screen") or [])[:4]:
            if not isinstance(c, dict):
                continue
            nm = cast_by.get(str(c.get("name") or "").strip().lower())
            if not nm:
                if c.get("name"):
                    cat.notes.append(f"{wh}'{_s(c.get('name'), 3)}' is not in the cast: dropped from the shot")
                continue
            item = {"name": nm, "at": _s(c.get("at"), 4), "do": cat.norm_verb(c.get("do"), wh), "emote": cat.norm_emote(c.get("emote"), wh)}
            if c.get("to"):
                item["to"] = cast_by.get(str(c["to"]).lower(), _s(c["to"], 4))
            on.append({k2: v for k2, v in item.items() if v})
        props = []
        for p in (s.get("props") or [])[:6]:
            m = cat.norm_prop(p.get("name") if isinstance(p, dict) else p, wh)
            if m and all(m["name"].lower() != x["name"].lower() for x in props):
                props.append(m)
        cam = s.get("camera") if isinstance(s.get("camera"), dict) else {"framing": s.get("camera")}
        camera = {"framing": cat.norm_framing(cam.get("framing"), wh), "move": cat.norm_move(cam.get("move"), wh)}
        subj = cast_by.get(str(cam.get("subject") or "").lower())
        if subj:
            camera["subject"] = subj
        ln = s.get("line") if isinstance(s.get("line"), dict) else None
        line = None
        if ln and _s(ln.get("say")):
            who = str(ln.get("who") or "").strip()
            who = "narrator" if who.lower() == "narrator" else cast_by.get(who.lower(), who[:20])
            line = {"who": who, "say": _s(ln.get("say"), 60)}
            for key in ("facts", "stance"):
                if ln.get(key):
                    line[key] = ln[key]
        out.append({"n": n, "beat": int(s.get("beat") or 0) if str(s.get("beat") or "0").isdigit() else 0, "set": st,
                    "transition": "cut" if str(s.get("transition") or "").lower() == "cut" or k == 0 else "continue",
                    "on_screen": on, "props": props, "camera": camera, "line": line, "text": _s(s.get("text"), 5), "sees": _s(s.get("sees"), 40)})
    return out


# ---------------------------------------------------------------------------------------------- schemas
PREMISE_SCHEMA = {"type": "object", "properties": {
    "title": {"type": "string"}, "want": {"type": "string"}, "obstacle": {"type": "string"}, "rule": {"type": "string"}, "ending": {"type": "string"},
    "setting": {"type": "string"}, "props": {"type": "array", "items": {"type": "string"}, "maxItems": 6},
    "cast": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "object", "properties": {
        "name": {"type": "string"}, "kind": {"type": "string"}, "role": {"type": "string"}, "voice": {"type": "string"}}, "required": ["name", "kind", "role"]}}},
    "required": ["title", "want", "obstacle", "rule", "ending", "setting", "props", "cast"]}
CHECK_SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}, "problems": {"type": "array", "items": {"type": "string"}}}, "required": ["ok", "problems"]}
BEATS_SCHEMA = {"type": "object", "properties": {"beats": {"type": "array", "minItems": 5, "maxItems": 9, "items": {"type": "object", "properties": {
    "kind": {"type": "string", "enum": BEAT_KINDS}, "happens": {"type": "string"}, "changes": {"type": "string"}, "setup_for": {"type": "string"}},
    "required": ["kind", "happens", "changes"]}}}, "required": ["beats"]}


def shot_schema(with_facts=False):
    line = {"type": "object", "properties": {"who": {"type": "string"}, "say": {"type": "string"}}, "required": ["who", "say"]}
    if with_facts:
        line["properties"]["facts"] = {"type": "array", "items": {"type": "string"}, "maxItems": 3}
        line["properties"]["stance"] = {"type": "string", "enum": ["assert", "myth", "guess", "question", "reaction"]}
        line["required"] = ["who", "say", "facts", "stance"]
    char = {"type": "object", "properties": {"name": {"type": "string"}, "at": {"type": "string"}, "do": {"type": "string"}, "to": {"type": "string"},
                                              "emote": {"type": "string"}}, "required": ["name", "do", "emote"]}
    return {"type": "object", "properties": {
        "n": {"type": "integer"}, "beat": {"type": "integer"}, "set": {"type": "string"}, "transition": {"type": "string", "enum": ["cut", "continue"]},
        "on_screen": {"type": "array", "minItems": 1, "maxItems": 4, "items": char}, "props": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "camera": {"type": "object", "properties": {"framing": {"type": "string"}, "move": {"type": "string"}, "subject": {"type": "string"}}, "required": ["framing", "move"]},
        "line": line, "text": {"type": "string"}, "sees": {"type": "string"}},
        "required": ["n", "beat", "set", "on_screen", "props", "camera", "line", "sees"]}


def shots_schema(n_min, n_max, with_facts=False):
    return {"type": "object", "properties": {"shots": {"type": "array", "minItems": n_min, "maxItems": n_max, "items": shot_schema(with_facts)}}, "required": ["shots"]}


CRIT = ["sense", "continuity", "payoff", "hook_match", "visual"]


def critic_schema(axis):
    keys = CRIT + [axis]
    return {"type": "object", "properties": {
        "shots": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "problems": {"type": "array", "items": {"type": "string"}}},
                                              "required": ["n", "problems"]}},
        "scores": {"type": "object", "properties": {k: {"type": "integer", "minimum": 1, "maximum": 10} for k in keys}, "required": keys}},
        "required": ["shots", "scores"]}


# ---------------------------------------------------------------------------------------------- listings
def card_text(card):
    cast = "; ".join(f"{c.get('name')} ({c.get('kind', '')}, {c.get('role', '')})" for c in card.get("cast") or [])
    return "\n".join([f"title: {card.get('title')}", f"want: {card.get('want')}", f"obstacle: {card.get('obstacle')}", f"rule: {card.get('rule')}",
                      f"ending: {card.get('ending')}", f"setting: {card.get('setting')}", f"props: {', '.join(card.get('props') or [])}", f"cast: {cast}"])


def beats_text(beats):
    return "\n".join(f"{i + 1}. [{b['kind']}] {b.get('happens')} -> changes: {b.get('changes')}" for i, b in enumerate(beats))


def shot_line(s):
    on = "; ".join(f"{c['name']}" + (f" at {c['at']}" if c.get("at") else "") + (f" {c['do']}" if c.get("do") else "") + (f" -> {c['to']}" if c.get("to") else "")
                   + (f" ({c['emote']})" if c.get("emote") else "") for c in s.get("on_screen") or [])
    ln = s.get("line") or {}
    props = ", ".join(p["name"] if isinstance(p, dict) else str(p) for p in s.get("props") or [])
    cam = s.get("camera") or {}
    return (f"{s['n']}. [beat {s.get('beat')}] SET {s.get('set')} ({s.get('transition')}) | CAM {cam.get('framing')}/{cam.get('move')}"
            + (f" on {cam['subject']}" if cam.get("subject") else "") + f" | ON SCREEN {on or '-'} | PROPS {props or '-'}"
            + (f" | TEXT \"{s['text']}\"" if s.get("text") else "") + f"\n   SEES: {s.get('sees')}\n   "
            + (f"{ln.get('who')}: \"{ln.get('say')}\"" + (f" [facts {','.join(ln.get('facts') or [])}]" if ln.get("facts") else "") if ln else "(no line)"))


def read_through(shots, title=""):
    """Plain-text read-through: shot number, what we see, who says what."""
    out = [title.upper()] if title else []
    for s in shots:
        ln = s.get("line") or {}
        out.append(f"{s['n']:>2}. WE SEE: {s.get('sees')}")
        if ln:
            out.append(f"    {str(ln.get('who')).upper()}: {ln.get('say')}")
        if s.get("text"):
            out.append(f"    [TEXT: {s['text']}]")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------- the pipeline
class Story:
    """ask(job, system, user, schema, tag=..., **kw) is writers.Roles.ask (or a fake in tests)."""

    def __init__(self, style, cat, ask, log=print, seconds=40, style_name=None, style_notes="", rate_key=None, speed=1.1,
                 extra_rules="", quality_axis="funny", facts_block="", with_facts=False, max_line=16, cast_hint="", fixed_cast=None,
                 n_shots=None, progress=None):
        self.style, self.cat, self.ask_fn, self.log = style, cat, ask, log
        self.seconds, self.speed = float(seconds), float(speed)
        self.style_name = style_name or style
        self.style_notes = style_notes
        self.rate_key = rate_key or style
        self.extra_rules = extra_rules
        self.quality_axis = quality_axis
        self.facts_block = facts_block
        self.with_facts = with_facts
        self.max_line = max_line
        self.cast_hint = cast_hint
        self.fixed_cast = fixed_cast
        self.target = L.target_words(self.seconds, self.rate_key, speed)
        self.n_shots = n_shots or max(7, min(16, round(self.seconds / 2.9)))
        self.timings = {}
        self.record = {"premise_attempts": [], "beats_attempts": [], "drafts": [], "notes": []}
        self.progress = progress or (lambda *a: None)

    def ask(self, job, user, schema, **kw):
        t0 = time.time()
        try:
            return self.ask_fn(job, P("system"), user, schema, tag=f"story-{self.style}-{job}", **kw)
        finally:
            self.timings[job] = round(self.timings.get(job, 0) + time.time() - t0, 1)

    # -- stage a
    def premise(self, topic, avoid=(), attempts=3):
        best, last = None, None
        for a in range(attempts):
            m = self.cat.menu()
            user = P("premise", seconds=int(self.seconds), style_name=self.style_name, style_notes=self.style_notes, topic=topic,
                     facts_block=self.facts_block, sets=m["sets"], props=m["props"], cast_rule=self.cast_hint and f"- cast: {self.cast_hint}",
                     avoid="; ".join(list(avoid)[-10:]) or "(none)", cast_hint=self.cast_hint or "1-3 invented first names; kind from the catalog",
                     extra_rules=self.extra_rules + (f"\nAttempt {a + 1}. The last card was rejected: {'; '.join(last[:5])}. Write a NEW card that fixes this." if last else ""))
            card = self.ask("premise", user, PREMISE_SCHEMA, temperature=0.85 if a == 0 else 0.75, max_tokens=900)
            card = self._clean_card(card)
            probs = check_premise(card, self.cat)
            if not probs:
                chk = self.ask("check", P("check_premise", card=card_text(card), style_notes=self.style_notes[:1500]), CHECK_SCHEMA, temperature=0.1, max_tokens=400)
                if not chk.get("ok"):
                    probs = ["premise check: " + _s(p, 30) for p in (chk.get("problems") or ["the ending does not follow"])][:4]
            self.record["premise_attempts"].append({"card": card, "problems": probs})
            last = probs
            self.log(f"story: premise attempt {a + 1}: " + ("ok" if not probs else "; ".join(probs[:3])))
            if not probs:
                self.cat.cast = card["cast"]
                return card
            if best is None or len(probs) < len(best[1]):
                best = (card, probs)
        self.record["notes"].append("premise kept with problems after 3 attempts: " + "; ".join(best[1]))
        self.cat.cast = best[0]["cast"]   # the cast of the card actually used (each attempt invents its own)
        return best[0]

    def _clean_card(self, card):
        c = {k: _s(card.get(k), 40) for k in ("title", "want", "obstacle", "rule", "ending")}
        c["title"] = _s(card.get("title"), 6)
        c["setting"] = self.cat.norm_set(card.get("setting"), "premise: ") or (self.cat.sets[0] if self.cat.sets else None)
        c["props"] = [p["name"] for p in (self.cat.norm_prop(x, "premise: ") for x in (card.get("props") or [])[:5]) if p]
        if self.fixed_cast:
            c["cast"] = [dict(x) for x in self.fixed_cast]
        else:
            seen, cast = set(), []
            for x in (card.get("cast") or [])[:4]:
                if not isinstance(x, dict):
                    continue
                nm = _s(x.get("name"), 2).split(" ")[0][:16]
                if not nm or nm.lower() in seen or nm.lower() in ("narrator", "hero"):
                    continue
                seen.add(nm.lower())
                cast.append({"name": nm, "kind": _s(x.get("kind"), 2).lower(), "role": _s(x.get("role"), 6), **({"voice": x["voice"]} if re.match(r"^[ab][mf]_[a-z]+$", str(x.get("voice") or "")) else {})})
            c["cast"] = cast
        self.cat.cast = c["cast"]
        return c

    # -- stage b
    def beats(self, card, attempts=3):
        best, last = None, None
        for a in range(attempts):
            user = P("beats", seconds=int(self.seconds), style_name=self.style_name, card=card_text(card), style_notes=self.style_notes,
                     facts_block=self.facts_block, n_min=5, n_max=8,
                     extra_rules=self.extra_rules + (f"\nAttempt {a + 1}. The last beat sheet was rejected: {'; '.join(last[:5])}. Fix exactly that." if last else ""))
            r = self.ask("draft", user, BEATS_SCHEMA, temperature=0.7, max_tokens=1400)
            kept, probs = check_beats(r.get("beats"))
            self.record["beats_attempts"].append({"beats": r.get("beats"), "kept": kept, "problems": probs})
            last = probs
            self.log(f"story: beat sheet attempt {a + 1}: {len(kept)} beats" + (": " + "; ".join(probs[:3]) if probs else " ok"))
            if not probs:
                return kept
            if best is None or len(probs) < len(best[2]):
                best = (r, kept, probs)
        self.record["notes"].append("beat sheet kept with problems: " + "; ".join(best[2]))
        return best[1]

    # -- stage c
    def shots(self, card, beats, notes=None):
        m = self.cat.menu()
        extra = self.extra_rules + (("\nAN EDITOR REJECTED THE LAST DRAFT. Write a NEW shot script that fixes every one of these problems:\n- "
                                     + "\n- ".join(notes[:14])) if notes else "")
        user = P("shots", seconds=int(self.seconds), style_name=self.style_name, card=card_text(card), beats=beats_text(beats), style_notes=self.style_notes,
                 facts_block=self.facts_block, words=self.target, n_shots=self.n_shots, max_line=self.max_line, line_extra=', "facts", "stance"' if self.with_facts else "",
                 narrator_rule=" (or the narrator)" if self.cat.narrator else "", extra_rules=extra, **m)
        r = self.ask("draft", user, shots_schema(max(5, self.n_shots - 4), self.n_shots + 4, self.with_facts), temperature=0.7, max_tokens=500 + 260 * self.n_shots)
        return normalize_shots(r.get("shots"), self.cat, card)

    # -- stage d
    def length_problems(self, shots, beats):
        lines = [s for s in shots if s.get("line")]
        n = L.count([s["line"] for s in lines])
        st = L.status(n, self.target)
        if st["ok"]:
            return [], st
        kinds = [beats[s["beat"] - 1]["kind"] if 0 < s.get("beat", 0) <= len(beats) else "escalation" for s in lines]
        bud = L.budget(kinds, self.target, {"hook": 0.5, "button": 0.6, "turn": 0.9})
        notes = L.feedback([s["line"] for s in lines], kinds, self.target, bud, short_names=("hook", "button"))
        out = []
        for note in notes:
            mm = re.match(r"line (\d+)", note)
            if mm and int(mm.group(1)) - 1 < len(lines):
                out.append({"n": lines[int(mm.group(1)) - 1]["n"], "code": "length", "msg": note.split(": ", 1)[-1]})
            else:
                out.append({"n": 0, "code": "length", "msg": note})
        return out, st

    def critic(self, card, shots):
        r = self.ask("critique", P("critic", style_name=self.style_name, title=card.get("title"), card=card_text(card),
                                   shots="\n".join(shot_line(s) for s in shots), quality_axis=self.quality_axis),
                     critic_schema(self.quality_axis), temperature=0.2, max_tokens=500 + 90 * len(shots))
        valid = {s["n"] for s in shots}
        probs = [{"n": x["n"], "code": "critic", "msg": _s(p, 40)} for x in r.get("shots") or [] if isinstance(x, dict) and x.get("n") in valid
                 for p in (x.get("problems") or [])[:3] if _s(p, 40)]
        sc = r.get("scores") or {}
        return probs, {k: int(sc.get(k) or 0) for k in CRIT + [self.quality_axis]}

    @staticmethod
    def score(det, crit, scores):
        mean = sum(scores.values()) / max(1, len(scores)) if scores else 5
        return round(mean * 10 - 6 * len(det) - 3 * len(crit), 1)

    def rewrite(self, card, shots, flagged):
        m = self.cat.menu()
        bys = {}
        for p in flagged:
            bys.setdefault(p["n"], []).append(p["msg"])
        listing = "\n".join(f"shot {n}: " + " | ".join(ms) for n, ms in sorted(bys.items()))
        user = P("rewrite", style_name=self.style_name, card=card_text(card), shots="\n".join(shot_line(s) for s in shots), flagged=listing,
                 style_notes=self.style_notes, facts_block=self.facts_block, **m)
        r = self.ask("rewrite", user, shots_schema(1, len(bys) + 2, self.with_facts), temperature=0.5, max_tokens=400 + 300 * len(bys))
        fixes = r.get("shots") or []
        for f in fixes:
            if isinstance(f, dict):
                f.setdefault("set", next((s["set"] for s in shots if s["n"] == f.get("n")), None))
        new = normalize_shots(fixes, self.cat, card)
        out = [dict(s) for s in shots]
        for raw, nf in zip(fixes, new):
            n = raw.get("n") if isinstance(raw, dict) else None
            idx = next((i for i, s in enumerate(out) if s["n"] == n), None)
            if idx is None or n not in bys:
                continue
            nf["n"] = n
            nf["beat"] = nf["beat"] or out[idx]["beat"]
            if idx == 0:
                nf["transition"] = "cut"
            out[idx] = nf
        return out

    def run(self, topic, avoid=(), rounds=2):
        T = time.time()
        self.topic = topic
        self.progress("premise", 6, "premise card…")
        card = self.premise(topic, avoid)
        self.progress("beats", 12, "beat sheet…")
        beats = self.beats(card)
        self.progress("shots", 18, "shot script…")
        shots = self.shots(card, beats)
        drafts = []
        for rnd in range(rounds + 1):
            det = check_shots(shots, self.cat, card, beats, self.speed)
            lp, lst = self.length_problems(shots, beats)
            self.progress("critic", 24 + 4 * rnd, f"continuity critic (round {rnd + 1})…")
            crit, scores = self.critic(card, shots)
            sc = self.score(det + lp, crit, scores)
            drafts.append({"round": rnd, "score": sc, "scores": scores, "deterministic": det, "length": lp, "length_status": lst, "critic": crit,
                           "shots": json.loads(json.dumps(shots))})
            self.log(f"story: draft {rnd + 1}: score {sc}, {len(det)} rule problems, {len(crit)} critic problems, {lst['words']}/{lst['target']} words")
            flagged = [p for p in det + lp + crit if p["n"]]
            if rnd == rounds or not flagged:
                break
            sense = (scores.get("sense", 10) + scores.get("continuity", 10)) / 2 if scores else 10
            if sense < 5 or len({p["n"] for p in flagged}) > 0.6 * len(shots):
                # the draft does not hold together: patching shots cannot fix that, so redraft from the beats with the editor's notes
                self.progress("rewrite", 26 + 4 * rnd, "redrafting the shot script with the editor's notes…")
                notes = [f"shot {p['n']}: {p['msg']}" if p["n"] else p["msg"] for p in crit + det + lp]
                shots = self.shots(card, beats, notes=notes)
                self.record["notes"].append(f"round {rnd + 1}: redrafted (sense/continuity {sense:.1f}, {len(flagged)} problems)")
            else:
                self.progress("rewrite", 26 + 4 * rnd, f"rewriting {len({p['n'] for p in flagged})} shot(s)…")
                shots = self.rewrite(card, shots, flagged)
        best = max(drafts, key=lambda d: d["score"])
        self.record["drafts"] = [{k: v for k, v in d.items() if k != "shots"} for d in drafts]
        self.record["picked_round"] = best["round"]
        self.timings["story_total"] = round(time.time() - T, 1)
        return card, beats, best["shots"], best

    def save(self, dd, card, beats, shots, best, extra=None):
        dd = Path(dd)
        dd.mkdir(parents=True, exist_ok=True)
        (dd / "premise.json").write_text(json.dumps({"premise": getattr(self, "topic", None) or card.get("title"), "card": card, "attempts": self.record["premise_attempts"]}, indent=1, ensure_ascii=False))
        (dd / "beats.json").write_text(json.dumps({"beats": beats, "attempts": self.record["beats_attempts"]}, indent=1, ensure_ascii=False))
        (dd / "shots.json").write_text(json.dumps({"title": card.get("title"), "shots": shots, "catalog_mappings": list(dict.fromkeys(self.cat.notes))[:80],
                                                   **(extra or {})}, indent=1, ensure_ascii=False))
        (dd / "critic.json").write_text(json.dumps({"picked_round": self.record.get("picked_round"), "drafts": self.record["drafts"], "notes": self.record["notes"],
                                                    "timings": self.timings, "remaining": best["deterministic"] + best["critic"] + best["length"]},
                                                   indent=1, ensure_ascii=False))
        (dd / "readthrough.txt").write_text(read_through(shots, card.get("title") or ""))


# ---------------------------------------------------------------------------------------------- compile
def compile_duo(card, shots, host, bot):
    """-> duo outline lines (who host|sidekick, say, emote, gesture, sticker, icon, react, shot)."""
    from . import duo
    hn = {host.lower(), "host"}
    lines = []
    for s in shots:
        ln = s.get("line")
        if not ln:
            continue
        who = "host" if str(ln["who"]).lower() in hn else "sidekick"
        me = next((c for c in s["on_screen"] if c["name"].lower() == str(ln["who"]).lower()), {})
        other = next((c for c in s["on_screen"] if c["name"].lower() != str(ln["who"]).lower()), {})
        out = {"who": who, "say": ln["say"]}
        for key in ("facts", "stance"):
            if ln.get(key):
                out[key] = ln[key]
        if me.get("emote"):
            out["emote"] = me["emote"]
        g = me.get("do")
        if g and g.split(":")[0] in duo.GESTURES:
            out["gesture"] = g
        if other.get("emote"):
            out["react"] = other["emote"]
        icon = next((p["value"] for p in s.get("props") or [] if p.get("mode") == "icon"), None)
        if icon:
            out["icon"] = icon
        txt = s.get("text") or next((p["value"] for p in s.get("props") or [] if p.get("mode") == "sticker"), "")
        if txt:
            out["sticker"] = {"text": str(txt).upper()[:24]}
        fr = (s.get("camera") or {}).get("framing")
        if fr in duo.SHOTS:
            out["shot"] = fr
        lines.append(out)
    return lines


INK_BEAT = {"hook": "hook", "setup": "setting", "escalation": "beat", "turn": "snap", "payoff": "consequence", "button": "callback"}


def compile_ink(card, beats, shots, cat):
    """-> (inkstory outline beats, per-beat prop placements). One ink beat per shot with a line."""
    out, props = [], []
    for s in shots:
        ln = s.get("line")
        if not ln:
            continue
        kind = beats[s["beat"] - 1]["kind"] if 0 < s.get("beat", 0) <= len(beats) else "escalation"
        act = next((c for c in s["on_screen"] if c.get("do")), {})
        b = {"beat": INK_BEAT.get(kind, "beat"), "say": ln["say"], "who": act.get("name") or (ln["who"] if ln["who"] != "narrator" else None),
             "do": act.get("do"), "expr": act.get("emote"), "subject": (s.get("camera") or {}).get("subject") or act.get("name")}
        if act.get("to"):
            b["to"] = act["to"]
        if s.get("text"):
            b["sticker"] = s["text"]
        for key in ("facts", "stance"):
            if ln.get(key):
                b[key] = ln[key]
        out.append({k: v for k, v in b.items() if v})
        props.append(s.get("props") or [])
    return out, props


def place_ink_props(spec, props_per_beat, cat, hero):
    """Ink spec scenes are 1:1 with compiled beats: show each shot's props in its scene (held items shown, world props
    placed in the set and pointed at, piles/sprays acted, animals join the cast, other things as labelled cards)."""
    scenes = spec.get("scenes") or []
    if not scenes:
        return []
    world = scenes[0]["visual"]
    report = []
    for si, props in enumerate(props_per_beat[:len(scenes)]):
        v = scenes[si]["visual"]
        holder = next((a.get("who") for a in v.get("actions") or [] if a.get("who")), hero)
        for p in props:
            mode, val = p.get("mode"), p.get("value")
            act = None
            if mode == "item":
                act = {"who": holder, "do": "show", "item": val}
            elif mode == "world":
                if not any(x.get("kind") == val for x in world.get("props") or []):
                    world.setdefault("props", []).append({"kind": val, "at": holder, "dx": 1.4 - 0.9 * len(world.get("props", []))})
                act = {"who": holder, "do": "point"}
            elif mode == "pile":
                act = {"who": holder, "do": "pile", "what": val if val in S3.PILE_KINDS else "paper", "at": holder, "size": 1.2}
            elif mode == "spray":
                act = {"who": holder, "do": "spray", "what": val if val in S3.SPRAY_KINDS else "confetti", "dur": 1.6}
            elif mode == "animal":
                nm = (_s(p.get("name"), 2).title() or "Bird")[:14]
                if not any(c.get("name") == nm for c in world.get("cast") or [] if isinstance(c, dict)):
                    world.setdefault("cast", []).append({"name": nm, "kind": val, "at": hero})
                act = {"who": nm, "do": "react", "expr": "smug"}
            elif mode == "vehicle":
                st = world.get("set")
                if isinstance(st, dict) and len(st.setdefault("vehicles", [])) < 4:
                    st["vehicles"].append({"kind": val, "name": _s(p.get("name"), 3).lower()[:20] or val})
            else:
                v.setdefault("stickers", []).append({"text": str(val)[:18].upper(), "dur": 1.6, "style": "card"})
            if act and act.get("who"):
                v.setdefault("actions", []).append(act)
                v["actions"] = v["actions"][:6]
            report.append({"scene": si + 1, "name": p.get("name"), "mode": mode, "value": val})
    return report


def compile_lowpoly(card, beats, shots, cat, hud_kinds=()):
    """-> (stage3d script, premise props for place_props). Items are acted on in their shots; world props, piles, sprays,
    vehicles and animals go to stage3d.place_props (which puts them in the set and acts on them)."""
    scenes = []
    for s in shots:
        ln = s.get("line")
        acts = []
        for c in s["on_screen"]:
            if not c.get("do"):
                continue
            a = {"who": c["name"], "do": c["do"]}
            if c.get("to"):
                a["to"] = c["to"]
            if c.get("emote"):
                a["expr"] = c["emote"]
            acts.append(a)
        for p in s.get("props") or []:
            if p.get("mode") == "item":
                holder = (ln or {}).get("who") if (ln or {}).get("who") not in (None, "narrator") else (acts[0]["who"] if acts else None)
                if holder:
                    acts.insert(0, {"who": holder, "do": "show", "item": p["value"]})
        cam = s.get("camera") or {}
        sc = {"set": s.get("set"), "lines": [{"who": ln["who"], "say": ln["say"]}] if ln else [], "actions": acts[:4],
              "shot": {"type": cam.get("framing"), "subject": cam.get("subject") or (acts[0]["who"] if acts else None), "camera": cam.get("move")}}
        if s.get("text") and hud_kinds:
            kind = "location" if s.get("transition") == "cut" and "location" in hud_kinds else ("objective" if "objective" in hud_kinds else hud_kinds[0])
            sc["hud"] = {"kind": kind, "text": s["text"]}
        if not sc["lines"]:
            if not scenes:
                continue
            scenes[-1]["actions"] = (scenes[-1]["actions"] + acts)[:5]   # a silent shot rides on the previous line
            continue
        scenes.append(sc)
    seen, props = set(), []
    for s in shots:
        for p in s.get("props") or []:
            if p.get("mode") in ("world", "pile", "spray", "vehicle", "animal") and p["name"].lower() not in seen:
                seen.add(p["name"].lower())
                props.append(dict(p, who=next((c["name"] for c in s["on_screen"]), None)))
    cast = [{"name": c["name"], "preset": c.get("kind") or "npc", "role": "hero" if i == 0 else "support", **({"voice": c["voice"]} if c.get("voice") else {})}
            for i, c in enumerate(card.get("cast") or [])]
    return {"title": card.get("title"), "cast": cast, "set": shots[0].get("set") if shots else None, "scenes": scenes}, props

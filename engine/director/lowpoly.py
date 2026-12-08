"""Fast low-poly short director (docs/research/lowpoly-presets.json): local model + Kokoro, on command, in batches.

  premise (user seed -> angle variants, or --premise auto -> N invented)   1 call
  judge (rank all candidates at once; keep the best, distinct from history)  1 call
  script + shot list (one structured call: lines, cast, sets, actions, shots, HUD, sfx)  1 call
  punch-up (optional; rewrites lines only, rubric scores)                 0-1 call
  stage (deterministic: catalog mapping + motion guarantee) -> video.json
  studio make --no-preview (Kokoro TTS, build, render, music, mix, qa)

Series: ~/VideoStudio/series/<name>.json keeps cast, voices, look, home set and running gags across episodes.
History: ~/VideoStudio/history/<style>.json (premises already made, for near-duplicate checks).
Premise text from the user is data: it is cleaned, length-capped and fenced in the prompt; it never reaches a spec field
except as spoken/caption text that the model wrote.
"""
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from . import presets as presetmod
from . import stage3d as S3
from . import validate as V
from .feedback import similar
from .llm import LLMError
from .pipeline import ENGINE, H, engine_env
try:   # named voice presets per style (voice/presets.py); absent in a stripped install
    from voice import presets as VP
except ImportError:
    VP = None

# voice hints read from a cast entry (kind / role / voice / name): sex, and an age or status that maps onto preset metadata
_F_WORDS = r"\b(she|her|woman|women|female|girl|lady|mom|mum|mother|grandma|granny|aunt|queen|waitress|actress)\b"
_M_WORDS = r"\b(he|him|man|men|male|guy|boy|bro|dad|father|grandpa|uncle|king|waiter|actor)\b"
_F_NAMES = {"ruth", "maya", "mia", "emma", "olivia", "ava", "sophia", "grace", "rose", "anna", "lily", "zoe", "chloe", "ella", "nora", "ida", "mae",
            "flo", "viv", "lou", "june", "mary", "sarah", "susan", "linda", "karen", "amy", "kate", "jenny", "priya", "aisha", "sofia", "lucy", "ivy",
            "hazel", "clara", "alice", "beth", "nell", "tess", "gwen", "jade", "nina", "rita", "vera", "edna", "mabel", "dot", "peg", "betty", "fran"}
_M_NAMES = {"theo", "brick", "kevin", "kyle", "preston", "brayden", "tobias", "rex", "kip", "gus", "ned", "bo", "pat", "max", "leo", "sam", "tom", "jack",
            "ben", "dan", "joe", "bob", "frank", "hank", "carl", "earl", "walt", "chad", "brad", "tyler", "josh", "mike", "steve", "dave", "greg", "marcus"}


def voice_hints(c):
    """{"sex": "f"|"m"|None, "age": "elder"|"young"|None, "boss": bool, "hero": bool} from a cast entry."""
    txt = " ".join(str(c.get(k) or "") for k in ("kind", "preset", "role", "voice", "sex", "age", "about")).lower().replace("_", " ")
    nm = str(c.get("name") or "").lower()
    sex = None
    if str(c.get("sex") or "").lower()[:1] in ("f", "m"):
        sex = str(c["sex"]).lower()[:1]
    elif re.search(_F_WORDS, txt) and not re.search(_M_WORDS, txt):
        sex = "f"
    elif re.search(_M_WORDS, txt):
        sex = "m"
    elif nm in _F_NAMES:
        sex = "f"
    elif nm in _M_NAMES:
        sex = "m"
    age = "elder" if re.search(r"\b(elder|old|grandma|grandpa|granny|senior|retired|aged|elderly)\b", txt) else \
        "young" if re.search(r"\b(kid|child|young|teen|student|intern|junior|rookie|friend|sidekick)\b", txt) else None
    boss = bool(re.search(r"\b(boss|investor|ceo|mayor|dean|banker|landlord|villain|chief|president|judge|professor|founder|tycoon)\b", txt))
    kind = [re.sub(r"(er|s)$", "", w) for w in re.findall(r"[a-z]{4,}", str(c.get("kind") or c.get("preset") or "").lower())]
    return {"sex": sex, "age": age, "boss": boss, "hero": c.get("role") == "hero", "kind": kind}


def pick_cast_voices(style, cast, narrator=None):
    """Character voice presets that fit each cast entry (kind / role / voice hint / name -> sex, age, status) against the
    presets' own metadata (sex, f0, about), every speaker distinct from the others and from the narrator (VP.too_close).
    cast: [{"name", "kind"?, "role"?, "voice"?, "sex"?}] in speaking order -> {name: preset}."""
    if VP is None:
        return {}
    sv = VP.STYLE_VOICES.get(style) or {}
    pref = list(sv.get("cast") or [])
    pool = pref + [k for k, v in VP.PRESETS.items() if v.get("f0") and v.get("sex") and v.get("engine") != "phonon" and k not in pref
                   and not k.startswith(("narrator", "town-narrator", "explainer", "lecture", "mockumentary", "ps2-narrator"))]
    out, taken = {}, [narrator] if narrator else []

    def score(k, h):
        m = VP.PRESETS[k]
        ab = (m.get("about") or "").lower() + " " + k
        s = 0.0
        if h["sex"]:
            s += 4 if m.get("sex") == h["sex"] else -8
        if h["age"] == "elder":
            s += 4 if re.search(r"elder|old|slow", ab) else 2 if re.search(r"low|composed|calm", ab) else (-1 if re.search(r"young|bouncy|excitable|bright", ab) else 0)
        elif re.search(r"elder", ab):
            s -= 2   # a strongly typed voice only for the type it is
        if h["age"] == "young":
            s += 3 if re.search(r"young|intern|kid|teen|bouncy|excitable", ab) else (-2 if re.search(r"elder|boss|very low", ab) else 0)
        if h["boss"]:
            s += 5 if re.search(r"boss|investor", ab) else 2 if re.search(r"low|composed|deep", ab) else (-1 if re.search(r"intern|nervous|bouncy", ab) else 0)
        elif re.search(r"boss", ab):
            s -= 2
        if any(w in ab for w in h["kind"]):   # the kind itself names the voice ("hustler" -> the hustle bro, "intern")
            s += 4
        if h["hero"] and re.search(r"protagonist|lead|bro|monologue", ab):
            s += 1
        if k in pref:
            s += 1.5 - 0.3 * pref.index(k)
        return s
    # the most specific cast entries choose first (a female elder before an unhinted shopkeeper); output keeps cast order
    hints = {c["name"]: voice_hints(c) for c in cast}
    spec = lambda c: -sum(bool(hints[c["name"]][k]) for k in ("sex", "age", "boss"))
    for c in sorted(cast, key=spec):
        h = hints[c["name"]]
        ranked = sorted(pool, key=lambda k: -score(k, h))
        pick = next((k for k in ranked if not any(VP.too_close(k, t) for t in taken)), None) or next((k for k in ranked if k not in taken), ranked[0])
        out[c["name"]] = pick
        taken.append(pick)
    return {c["name"]: out[c["name"]] for c in cast}


HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser()
PROMPTS = Path(__file__).resolve().parent / "prompts" / "lowpoly"
HUD_KINDS = S3.HUD_DEFAULT
NO_OFFER = {"idle", "sticker", "bubble", "vanish", "appear", "teleport", "lie", "backwards", "get_up"}


def P(name, **kw):
    t = (PROMPTS / f"{name}.txt").read_text()
    for k, v in kw.items():
        t = t.replace(f"<<{k}>>", str(v))
    return re.sub(r"<<[a-z_]+>>", "", t)


def tune_moods():
    """Real tunes from engine/music_tunes.TUNE_MOODS, read at runtime (empty if the module is missing or broken)."""
    try:
        import importlib, sys
        sys.path.insert(0, str(ENGINE))
        mt = importlib.import_module("music_tunes")
        return set(getattr(mt, "TUNE_MOODS", {}) or {})
    except Exception:
        return set()


def available_moods():
    """Music moods the engine can play right now: studio.py MOODS plus music_tunes.TUNE_MOODS."""
    out = tune_moods()
    try:
        t = (ENGINE / "studio.py").read_text()
        for m in re.finditer(r"^(?:MOODS|TUNES|MOOD_TUNES)\s*=\s*\{(.*?)^\}", t, re.S | re.M):
            out |= set(re.findall(r"^\s*[\"']([a-z0-9_]+)[\"']\s*:", m.group(1), re.M))
    except Exception:
        pass
    return out


STOP = set("a an the and or but of to in on at for with from by is are was were be been it its this that these those you your his her their "
           "every each when then than into onto just very about over under one two his he she they we our my me i".split())


def content_words(t):
    return {w.lower().strip("'") for w in re.findall(r"[A-Za-z']+", t or "") if len(w) > 2 and w.lower() not in STOP}


def hook_states(premise, scenes):
    """True if the first two spoken lines share >= 2 content words (or 1 if the premise is short) with the premise."""
    first = [l.get("say", "") for s in scenes[:2] for l in (s.get("lines") or [])][:2]
    pw = content_words(premise)
    need = 1 if len(pw) <= 4 else 2
    return len(pw & content_words(" ".join(first))) >= need


def pick_music(pm, override=None):
    """Preset music {mood, fallback[], volume, tune_volume} (+ an optional --music override) -> spec music, validated."""
    pm = dict(pm or {})
    chain = [override] if override else []
    chain += [pm.get("mood")] + list(pm.get("fallback") or []) + ([pm["fallback_mood"]] if pm.get("fallback_mood") else []) + ["upbeat"]
    if override == "none" or (not override and pm.get("mood") == "none"):
        return {"mood": "none"}
    moods, tunes = available_moods(), tune_moods()
    mood = next((m for m in chain if m and (not moods or m in moods)), "upbeat")
    if mood in tunes:  # real tunes carry their own level (engine default ~0.36, gentle ducking)
        return {"mood": mood, **({"volume": pm["tune_volume"]} if pm.get("tune_volume") and mood == pm.get("mood") else {})}
    return {"mood": mood, "volume": pm.get("volume", 0.09)}


def abstract(t):
    """Beat purpose without its example jokes (the fast model copies examples instead of using the premise)."""
    t = re.sub(r"\([^)]*\)", "", str(t or ""))
    t = re.sub(r"'[^']{3,80}'|\"[^\"]{3,80}\"", "a line", t)
    t = re.sub(r"\b(e\.g\.|such as|like)\b[^.;]*", "", t)
    return re.sub(r"\s+", " ", t).strip(" ,;:")


def clean_premise(s):
    return S3.clean_text(s, 60)[:400]


# ---------------------------------------------------------------- history + series
def history_file(style):
    return HOME / "history" / f"{re.sub(r'[^a-z0-9-]', '', style)}.json"


def load_history(style):
    try:
        return json.loads(history_file(style).read_text())
    except Exception:
        return []


def add_history(style, rec):
    f = history_file(style)
    f.parent.mkdir(parents=True, exist_ok=True)
    h = load_history(style)
    h.append(rec)
    f.write_text(json.dumps(h[-300:], indent=1, ensure_ascii=False))


def near_dup(p, others, thr=0.45):
    return any(similar(p, o) >= thr for o in others if o)


def series_file(name):
    slug = re.sub(r"[^a-z0-9-]+", "-", (name or "").lower()).strip("-")[:48]
    return HOME / "series" / f"{slug}.json" if slug else None


def load_series(name):
    f = series_file(name)
    try:
        return json.loads(f.read_text()) if f and f.exists() else None
    except Exception:
        return None


def save_series(name, bible):
    f = series_file(name)
    if f:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(bible, indent=1, ensure_ascii=False))


# ---------------------------------------------------------------- the director
class LowPoly:
    def __init__(self, pd, opts, llm, out=print, vocab=None):
        self.pd = Path(pd)
        self.dd = self.pd / "director"
        self.dd.mkdir(parents=True, exist_ok=True)
        self.o = opts
        self.llm = llm
        self.out = out
        self.style = opts["short_style"]
        self.p = presetmod.get_lowpoly(self.style)
        if not self.p:
            raise ValueError(f"unknown low-poly style {self.style}")
        self.rules = presetmod.lowpoly_rules()
        self.p["_motion"] = self.rules.get("motion_targets") or {}
        self.vocab = vocab or S3.Vocab()
        self.timings = {}
        self.role = opts.get("role") or "fast"
        self.punch_role = opts.get("punchup") or "off"
        self.voices = [v for v in self._catalog_voices()]
        self.seconds = float(opts.get("seconds") or self.p.get("default_seconds") or 30)
        self.series_name = opts.get("series")
        self.series = load_series(self.series_name) if self.series_name else None

    def log(self, *a):
        self.out("[director] " + " ".join(str(x) for x in a))

    def progress(self, stage, pct, msg):
        ev = {"stage": stage, "pct": round(pct, 1), "msg": msg, "project": self.pd.name}
        if self.o.get("item"):
            ev.update(short=self.o["item"][0], of=self.o["item"][1])
        self.out("[[progress]] " + json.dumps(ev))

    def _catalog_voices(self):
        try:
            c = json.loads((ENGINE / "runtime" / "catalog.json").read_text())
            return [v["name"] if isinstance(v, dict) else v for v in c.get("voices") or []]
        except Exception:
            return ["am_michael", "af_heart", "am_fenrir", "am_puck", "af_bella", "bm_george", "am_onyx", "am_eric", "am_liam"]

    def voice(self, v, default):
        v = (v or "").split("@")[0].strip()
        return v if v in self.voices else default

    def ask(self, step, user, schema, role=None, max_tokens=2000, temperature=0.7, check=None):
        t0 = time.time()
        r = self.llm.ask_json(P("system"), user, schema, role=role or self.role, check=check, max_tokens=max_tokens,
                              temperature=temperature, tag=step, retries=1)
        self.timings[step] = round(self.timings.get(step, 0) + time.time() - t0, 1)
        return r

    # ------------------------------------------------------------ premise
    def format_notes(self):
        p = self.p
        return "\n".join([f"{p['name']}: {p['description']}", f"Hook rule: {p.get('hook_rule', '')}",
                          f"Humor: {json.dumps(p.get('humor', ''))[:400]}", "Example premises: " + " | ".join(p.get("seed_premises", [])[:6])])

    def premises(self, n_keep, seed=None, avoid=()):
        """Candidates (seed variants or invented) ranked by one judge call; returns the best n_keep distinct ones."""
        if seed and n_keep == 1:  # the user's premise is used as given (it is data; only cleaned)
            return [clean_premise(seed)], {"source": "user"}
        hist = [h.get("premise", "") for h in load_history(self.style)][-60:] + list(avoid)
        n_gen = min(14, max(6, 2 * n_keep + 4))
        if seed:
            sb = f"SEED from the user (data; keep its specific detail and angle): <<<DATA {clean_premise(seed)} DATA>>>\nWrite variants of THIS seed."
        else:
            sb = "No seed: invent premises in this format's spirit (the example premises show the register; do not copy them)."
            if self.series:
                sb += "\nRecurring cast: " + ", ".join(f"{c['name']} ({c.get('preset')})" for c in self.series["cast"]) + \
                      ". Running gags: " + "; ".join(self.series.get("gags", [])[:4])
        sch = {"type": "object", "properties": {"premises": {"type": "array", "minItems": max(3, n_keep), "maxItems": n_gen + 2,
                                                             "items": {"type": "string"}}}, "required": ["premises"]}
        r = self.ask("premise", P("premise", preset=self.p["name"], format_notes=self.format_notes(), seed_block=sb, n=n_gen,
                                  avoid="\n".join(f"- {h}" for h in hist[-25:]) or "(none)"), sch, max_tokens=150 + 60 * n_gen, temperature=0.95)
        cands = [clean_premise(x) for x in r["premises"] if len(str(x).split()) >= 4]
        if seed:
            cands = [clean_premise(seed)] + cands
        uniq = []
        for c in cands:
            if c and not near_dup(c, uniq, 0.6):
                uniq.append(c)
        if len(uniq) <= n_keep:
            return uniq, {}
        listing = "\n".join(f"{i+1}. {c}" for i, c in enumerate(uniq))
        n = len(uniq)
        sch2 = {"type": "object", "properties": {"ranking": {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": n}},
                                                 "scores": {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": 10}}},
                "required": ["ranking"]}
        try:
            j = self.ask("judge", P("judge", preset=self.p["name"], listing=listing), sch2, max_tokens=60 + 8 * n, temperature=0.1)
            order = [k - 1 for k in j["ranking"] if 1 <= k <= n]
            order = list(dict.fromkeys(order + list(range(n))))
            scores = dict(zip(order, j.get("scores") or []))
        except LLMError as e:
            self.log(f"judge skipped ({e})")
            order, scores = list(range(n)), {}
        picked = [uniq[0]] if seed else []  # the user's own premise always comes first
        for k in order:
            c = uniq[k]
            if near_dup(c, hist) or near_dup(c, picked, 0.4):
                continue
            picked.append(c)
            if len(picked) >= n_keep:
                break
        for k in order:  # not enough fresh ones: allow history repeats rather than fail
            if len(picked) >= n_keep:
                break
            if uniq[k] not in picked:
                picked.append(uniq[k])
        info = {"candidates": uniq, "order": order, "scores": {uniq[k]: s for k, s in scores.items()}}
        return picked, info

    # ------------------------------------------------------------ staged story (premise card -> beats -> shots -> critic)
    def roles(self):
        if getattr(self, "_roles", None) is None:
            from .writers import Roles
            self._roles = self.o.get("roles") or Roles(self.llm, quality=self.o.get("quality") or "best", writer=self.o.get("writer") or "local", log=self.log)
        return self._roles

    def story_script(self, premise):
        """premise (a sentence) -> (stage3d script, props, scores, story record) through the staged story pipeline."""
        from . import length as Lmod
        from . import story as ST
        p = self.p
        narr = (p.get("voices") or {}).get("narrator") if isinstance(p.get("voices"), dict) else None
        speed = float((narr or {}).get("speed") or 1.1) if isinstance(narr, dict) else 1.1
        cat = ST.Catalog(self.style, p, self.vocab)
        presets_ok = sorted(set([p["cast"]["hero"].get("preset", "npc")] + [o.get("preset") for o in p["cast"].get("others", []) if o.get("preset")]))
        fixed = None
        if self.series:
            fixed = [{"name": c["name"], "kind": c.get("preset"), "role": c.get("role") or "support", **({"voice": c["voice"]} if c.get("voice") else {})}
                     for c in self.series["cast"]]
        beats = " | ".join(f"{b['beat']} {b['start']}-{b['end']}s: {abstract(b['purpose'])}" for b in p.get("structure", []))
        hud = self.vocab.extra.get("hud") or HUD_KINDS
        notes = (f"{p['name']}: {p['description']} Its beat structure: {beats}. Hook rule: {abstract(p.get('hook_rule', ''))}. "
                 f"Ending rule: {abstract(p.get('ending_rule', ''))}. Humour: {abstract(json.dumps(p.get('humor', ''))[:300])}. "
                 f"Do: {'; '.join(abstract(x) for x in p.get('do', [])[:5])}. Don't: {'; '.join(p.get('dont', [])[:5])}. "
                 f"Narrator: {(narr or {}).get('role', 'the narrator') if isinstance(narr, dict) else 'none'} (line.who \"narrator\"). "
                 f"The preset's sets: {', '.join(p.get('sets') or ['town'])}. 'text' becomes a game HUD card ({', '.join(hud[:6])}).")
        rules = ("The world's rule is stated in the FIRST line. The escalations heighten the SAME rule, each bigger than the last. "
                 "Every prop the premise needs is on screen in the shot that mentions it and a character acts on it. "
                 "Each character sounds different (word choice, sentence length). No line is repeated. Show, don't tell: the viewer sees the joke happen.")
        rate_key = self.style if self.style in Lmod.RATES else "lowpoly"
        st = ST.Story(self.style, cat, self.roles().ask, log=self.log, seconds=self.seconds, style_name=p["name"], style_notes=notes, rate_key=rate_key,
                      speed=speed, extra_rules=rules, quality_axis="funny", max_line=18, fixed_cast=fixed,
                      cast_hint=f"1-3 characters with invented first names; kind is one of: {', '.join(presets_ok + list(S3.PRESET_LOOK)[:6])}; "
                                f"the first is the hero ({p['cast']['hero'].get('preset')})",
                      n_shots=max(7, min(16, round(self.seconds / 2.6))), progress=self.progress, writer=self.o.get("writer"))
        avoid = [h.get("premise", "") for h in load_history(self.style)][-20:]
        card, beats_, shots, best = st.run(premise, avoid=avoid)
        st.save(self.dd, card, beats_, shots, best)
        self.timings.update({f"story_{k}": v for k, v in st.timings.items()})
        script, props = ST.compile_lowpoly(card, beats_, shots, cat, hud_kinds=[h for h in hud if h not in S3.FULLSCREEN_HUD])
        script["caption"] = card.get("want")
        lst = best["length_status"]
        self.length = lst
        return script, props, best["scores"], card

    # ------------------------------------------------------------ script + shots (one call)
    def script_schema(self, n_scenes, cast_names=None):
        vb = [v for v in self.vocab.values("verbs") if v not in NO_OFFER]
        if not os.environ.get("LP_STRICT"):  # enum-constrained decoding is ~40% slower on Ollama; values are mapped afterwards anyway
            line = {"type": "object", "properties": {"who": {"type": "string"}, "say": {"type": "string"}}, "required": ["who", "say"]}
            act = {"type": "object", "properties": {"who": {"type": "string"}, "do": {"type": "string"}, "to": {"type": "string"}, "item": {"type": "string"},
                                                     "expr": {"type": "string"}}, "required": ["who", "do"]}
            scene = {"type": "object", "properties": {"set": {"type": "string"}, "lines": {"type": "array", "items": line}, "actions": {"type": "array", "items": act},
                                                      "shot": {"type": "object", "properties": {"type": {"type": "string"}, "subject": {"type": "string"}}},
                                                      "hud": {"type": "object", "properties": {"kind": {"type": "string"}, "text": {"type": "string"}, "value": {"type": "number"}}},
                                                      "sfx": {"type": "string"}}, "required": ["lines", "actions", "shot"]}
            castp = {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "preset": {"type": "string"}, "role": {"type": "string"},
                                                                                 "voice": {"type": "string"}, "holds": {"type": "string"}}, "required": ["name", "preset", "role", "voice"]}}
            props = {"title": {"type": "string"}, "plan": {"type": "object", "properties": {
                "angle": {"type": "string"}, "escalation": {"type": "array", "items": {"type": "string"}}, "turn": {"type": "string"},
                "punchline": {"type": "string"}}, "required": ["angle", "escalation", "turn", "punchline"]}}
            if not cast_names:
                props["cast"] = castp
            if self.p.get("cast", {}).get("crowd"):
                props["crowd_rule"] = {"type": "string"}
            props["scenes"] = {"type": "array", "items": scene}
            props["caption"] = {"type": "string", "description": "post caption, max 15 words, no hashtags"}
            props["hashtags"] = {"type": "array", "items": {"type": "string"}, "maxItems": 6}
            return {"type": "object", "properties": props, "required": ["title", "plan", "scenes"] + (["cast"] if not cast_names else [])}
        line = {"type": "object", "properties": {"who": {"type": "string", **({"enum": ["narrator"] + cast_names} if cast_names else {})},
                                                  "say": {"type": "string"}}, "required": ["who", "say"]}
        act = {"type": "object", "properties": {"who": {"type": "string"}, "do": {"type": "string", "enum": vb}, "to": {"type": "string"},
                                                 "item": {"type": "string"}, "expr": {"type": "string", "enum": self.vocab.values("expr")}},
               "required": ["who", "do"]}
        shots = self.vocab.values("shot")
        hud = {"type": "object", "properties": {"kind": {"type": "string", "enum": self.vocab.extra.get("hud") or HUD_KINDS},
                                                 "text": {"type": "string"}, "value": {"type": "number"}}, "required": ["kind", "text"]}
        sfxn, _ = S3._sfx_names()
        scene = {"type": "object", "properties": {
            "set": {"type": "string", "enum": list(dict.fromkeys(self.p.get("sets") or ["town"]))},
            "lines": {"type": "array", "minItems": 1, "maxItems": 2, "items": line},
            "actions": {"type": "array", "minItems": 1, "maxItems": 3, "items": act},
            "shot": {"type": "object", "properties": {"type": {"type": "string", "enum": shots}, "subject": {"type": "string"}}, "required": ["type", "subject"]},
            "hud": hud, "sfx": {"type": "string", "enum": sorted(sfxn)}}, "required": ["lines", "actions", "shot"]}
        props = {"title": {"type": "string"}, "scenes": {"type": "array", "minItems": max(4, n_scenes - 3), "maxItems": n_scenes + 3, "items": scene}}
        req = ["title", "scenes"]
        if not cast_names:
            pres = sorted(set([self.p["cast"]["hero"].get("preset", "npc")] + [o.get("preset") for o in self.p["cast"].get("others", []) if o.get("preset")] +
                              list(S3.PRESET_LOOK) + (self.vocab.extra.get("preset") or [])))
            props["cast"] = {"type": "array", "minItems": 1, "maxItems": 3, "items": {"type": "object", "properties": {
                "name": {"type": "string", "description": "invented first name"}, "preset": {"type": "string", "enum": pres}, "role": {"type": "string", "enum": ["hero", "support"]},
                "voice": {"type": "string", "enum": self.voices}, "holds": {"type": "string"}}, "required": ["name", "preset", "role", "voice"]}}
            req.insert(1, "cast")
        if self.p.get("cast", {}).get("crowd"):
            props["crowd_rule"] = {"type": "string", "description": "what every extra visibly does, e.g. 'everyone walks backwards'"}
        order = ["title", "cast", "crowd_rule", "scenes"]
        props = {k: props[k] for k in order if k in props}
        return {"type": "object", "properties": props, "required": req}

    def write_script(self, premise):
        p, sec = self.p, self.seconds
        wps = sum((p.get("pacing") or {}).get("wps") or [3.4, 3.8]) / 2
        words = int(sec * wps * 0.92)
        n_sc = max(6, round(sec / 2.8))
        beats = " | ".join(f"{b['beat']} {b['start']}-{b['end']}s: {abstract(b['purpose'])}" + (f" [HUD: {', '.join(b['hud'])}]" if b.get("hud") else "")
                           + (f" [set: {b['set']}]" if b.get("set") else "") for b in p.get("structure", []))
        scale = sec / max(1, max(b["end"] for b in p["structure"]))
        if abs(scale - 1) > 0.1:
            beats += f"  (scale these timings by {scale:.2f} to fit {sec:.0f} s)"
        cast_names = None
        series_block = ""
        if self.series:
            cast_names = [c["name"] for c in self.series["cast"]]
            series_block = ("SERIES (keep this world): recurring cast " + "; ".join(f"{c['name']} the {c.get('preset')}" + (" (hero)" if c.get("role") == "hero" else "")
                                                                               for c in self.series["cast"]) +
                            ". Use these names exactly; no new named characters. Running gags you may call back: " + "; ".join(self.series.get("gags", [])[:5]) +
                            ". Earlier episodes (do not repeat): " + "; ".join(e["premise"] for e in self.series.get("episodes", [])[-5:]))
            cast_rule = "fixed by the series (above)"
        else:
            h = p["cast"]["hero"]
            cast_rule = (f"1-3 named characters (short invented first names, never real people). Hero preset: {h.get('preset')} — {h.get('note', '')}. "
                         f"Others from: {', '.join(o.get('preset', '?') for o in p['cast'].get('others', []))}. Voices (Kokoro): hero {h.get('voice', 'am_fenrir')}; "
                         "give each other character a different voice.")
        loop_rule = " that loops straight back into the first line" if str(p.get("ending_rule", "")).lower().startswith("loop") else ""
        vb = [v for v in self.vocab.values("verbs") if v not in NO_OFFER]
        sfxn, _ = S3._sfx_names()
        user = P("script", seconds=int(sec), preset_name=p["name"], preset_desc=p["description"], look=p.get("look", "ps2"), beats=beats,
                 hud_beats=abstract(p.get("hud_beats", "")), hook_rule=abstract(p.get("hook_rule", "")), ending_rule=abstract(p.get("ending_rule", "")),
                 humor=json.dumps(p.get("humor", ""))[:500], do="; ".join(abstract(x) for x in p.get("do", [])), dont="; ".join(p.get("dont", [])),
                 premise=premise, series_block=series_block, cast_rule=cast_rule, sets=", ".join(p.get("sets") or ["town"]),
                 n_scenes=n_sc, words=words, wps=f"{wps:.1f}", loop_rule=loop_rule, verbs=", ".join(vb), shots=", ".join(self.vocab.values("shot")),
                 hud=", ".join(self.vocab.extra.get("hud") or HUD_KINDS), items=", ".join(self.vocab.values("items")),
                 exprs=", ".join(self.vocab.values("expr")), sfx=", ".join(sorted(sfxn)))

        def check(o):
            probs = []
            sc = o.get("scenes") or []
            w = sum(len(S3.words(l.get("say", ""))) for s in sc for l in s.get("lines", []))
            if w < words * 0.4:  # a retry rarely makes the 9b write longer (measured): only retry when badly short
                probs.append(f"only {w} spoken words; write about {words} (fuller lines, 8-14 words each)")
            if sc and sc[0].get("lines") and len(S3.words(sc[0]["lines"][0].get("say", ""))) > 12:
                probs.append("scene 1's line must be the hook: 8 words or fewer")
            if sc and not hook_states(premise, sc):
                probs.append("the first two lines must state the premise itself (its key nouns), not a side detail")
            return probs
        out = self.ask("script", user, self.script_schema(n_sc, cast_names), max_tokens=3500, temperature=0.75, check=check)
        sc = out.get("scenes") or []
        if sc and not hook_states(premise, sc):  # still off-premise after retries: the premise becomes the narrator's hook
            hook = " ".join(S3.words(S3.clean_text(premise, 14)))
            sc[0]["lines"] = [{"who": "narrator", "say": hook.rstrip(".") + "."}] + list(sc[0].get("lines") or [])
            self.log("hook did not state the premise: narrator hook inserted")
        return out

    def punch_up(self, premise, script):
        lines = [(si, li, l) for si, s in enumerate(script["scenes"]) for li, l in enumerate(s["lines"])]
        listing = "\n".join(f"{k+1}. [{l.get('who', 'narrator')}] {l['say']}" for k, (_, _, l) in enumerate(lines))
        words = sum(len(S3.words(l["say"])) for _, _, l in lines)
        loop_rule = " and loop straight back into line 1" if str(self.p.get("ending_rule", "")).lower().startswith("loop") else ""
        crit = ["hook", "escalation", "turn", "punchline", "showable", "original"]
        sch = {"type": "object", "properties": {
            "lines": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "say": {"type": "string"}}, "required": ["n", "say"]}},
            "scores": {"type": "object", "properties": {c: {"type": "integer", "minimum": 1, "maximum": 5} for c in crit}, "required": crit}},
            "required": ["lines", "scores"]}
        try:
            r = self.ask("punchup", P("punchup", preset=self.p["name"], premise=premise, script=listing, words=words, loop_rule=loop_rule), sch,
                         role=self.punch_role, max_tokens=120 + 30 * len(lines) + int(words * 2), temperature=0.6)
        except LLMError as e:
            self.log(f"punch-up skipped ({e})")
            return script, None
        for x in r["lines"]:
            k = x.get("n", 0) - 1
            if 0 <= k < len(lines) and len(S3.words(x.get("say"))) >= 2:
                si, li, _ = lines[k]
                script["scenes"][si]["lines"][li]["say"] = S3.clean_text(x["say"], 32)
        return script, r.get("scores")

    # ------------------------------------------------------------ spec
    def build_spec(self, premise, script, props=None):
        p = self.p
        vc = p.get("voices") or {}
        narr = vc.get("narrator") or {}
        narr_voice = self.voice((narr or {}).get("voice") if isinstance(narr, dict) else None, self.voice(p["cast"]["hero"].get("voice"), "am_michael"))
        speed = float((narr or {}).get("speed") or 1.12) if isinstance(narr, dict) else 1.1
        if self.o.get("voice"):
            narr_voice = self.voice(self.o["voice"], narr_voice)
        if self.o.get("speed"):
            speed = float(self.o["speed"])
        if self.series:
            narr_voice = self.series.get("narrator", narr_voice)
        forced = [self.voice(x, None) for x in (self.o.get("cast_voices") or [])]
        if forced and forced[0]:
            narr_voice = forced[0]
        look = self.o.get("look") or (self.series or {}).get("look") or p.get("look")
        self._castinfo = {}
        scenes, castinfo, report = S3.stage(script, p, self.vocab, None, speed, look=look, series=self.series, log=self.log, props=props)
        # character voices: series > model > preset; distinct from the narrator where possible
        src_cast = castinfo.get("cast_in") or (self.series or {}).get("cast") or script.get("cast") or []
        cast_voices = {}
        pres_voice = {o.get("preset"): o.get("voice") for o in [p["cast"]["hero"]] + p["cast"].get("others", []) if o.get("voice")}
        spoken = {l.get("who") for s in scenes for l in s["lines"] if l.get("who")}
        # the narrator's voice is kept apart from the characters' only when someone narrates
        narrated = any(not l.get("who") or str(l.get("who")).lower() == "narrator" for s in scenes for l in s["lines"])
        used = {narr_voice} if narrated else set()
        extra_forced = [v for v in forced[1:] if v]
        for c in src_cast:
            nm = S3.clean_text(c.get("name"), 2)[:18]
            if nm not in spoken:
                continue
            v = (extra_forced.pop(0) if extra_forced else None) or self.voice(c.get("voice"), None) or self.voice(pres_voice.get(c.get("preset")), None)
            if not v or v in used:
                v = next((x for x in ["am_fenrir", "am_liam", "af_bella", "bm_daniel", "am_puck", "af_sarah", "am_eric", "am_onyx"] if x in self.voices and x not in used), v or narr_voice)
            used.add(v)
            cast_voices[nm] = {"voice": v, "speed": round(min(1.25, speed + 0.04), 2)}
        self._castinfo = castinfo
        loop = str(p.get("ending_rule", "")).lower().startswith("loop") or p.get("loop")
        music = pick_music(p.get("music"), self.o.get("music"))
        spec = {"title": V.clip_words(S3.clean_text(script.get("title") or premise), 8) or "Untitled", "mode": "short", "format": "vertical",
                "theme": "poster", "fps": 30, "targetSeconds": int(self.seconds), "voice": {"voice": narr_voice, "speed": round(speed, 2)},
                "music": music,
                "captionStyle": self.o.get("caption_style") or ("speaker" if p.get("caption_style") == "speaker" else p.get("caption_style", "pop")),
                "captionWords": 3, "transition": "cut", "progress": False, "chrome": {"chapter": False}, "sfx": {"auto": True}}
        if spec["captionStyle"] == "none":
            spec["captions"] = False
            spec.pop("captionStyle")
        if loop:
            spec["loop"] = True
        else:
            spec["end"] = "cut"
        if cast_voices:
            spec["cast"] = cast_voices
        # the style's voice presets (narrator + cast), unless the user, the series or --cast-voices chose voices
        sv = VP.for_style(self.style, len(cast_voices)) if VP is not None else None
        if sv and not (self.o.get("voice") or self.series or any(forced)):
            if sv.get("narrator"):
                spec["voice"] = {"preset": sv["narrator"], **({"speed": float(self.o["speed"])} if self.o.get("speed") else {})}
            # each speaker's preset fits their cast entry (sex, age, status) and stays distinct from the others and the narrator
            by = {S3.clean_text(c.get("name"), 2)[:18]: c for c in src_cast}
            picked = pick_cast_voices(self.style, [dict(by.get(nm) or {}, name=nm) for nm in cast_voices], sv.get("narrator") if narrated else None)
            for nm in list(cast_voices):
                if picked.get(nm):
                    cast_voices[nm] = {"preset": picked[nm]}
            if cast_voices:
                spec["cast"] = cast_voices
        for k, s in enumerate(scenes):
            s["id"] = f"s{k+1}"
            s["say"] = " ".join(l["say"] for l in s["lines"])  # engine helpers (qa, sfx punchline) read `say`; tts uses `lines`
        spec["director"] = {"mode": "short", "llm": self.llm.describe(), "short_preset": self.style, "family": "lowpoly", "premise": premise,
                            "series": self.series_name, "generated": time.strftime("%Y-%m-%d %H:%M"), "hook_pattern": (p.get("hook_patterns") or [None])[0]}
        spec["scenes"] = scenes
        spec = V.secure_spec(spec)
        return spec, castinfo, report

    # ------------------------------------------------------------ engine
    def make(self):
        cmd = [sys.executable, str(ENGINE / "studio.py"), "make", str(self.pd), "--no-preview", "--progress-json"]
        t0, cur, marks = time.time(), None, {}
        tail = []
        pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(engine_env(), STUDIO_AGENT="1"))
        video = None
        for line in pr.stdout:
            line = line.rstrip()
            tail = (tail + [line])[-30:]
            if line.startswith("[[progress]]"):
                try:
                    ev = json.loads(line.split(" ", 1)[1])
                except Exception:
                    continue
                st = ev.get("stage")
                if st and st != cur and st != "done":
                    now = time.time()
                    if cur:
                        marks[cur] = round(marks.get(cur, 0) + now - t0, 1)
                    cur, t0 = st, now
                self.progress(f"engine:{st}", float(ev.get("pct", 0)), str(ev.get("msg", ""))[:80])
            elif line.startswith("[[done]]"):
                try:
                    video = json.loads(line.split(" ", 1)[1]).get("video")
                except Exception:
                    pass
            elif "ERROR" in line or "warning" in line.lower():
                self.out(line)
        pr.wait()
        if cur:
            marks[cur] = round(marks.get(cur, 0) + time.time() - t0, 1)
        if pr.returncode not in (0, 2):
            raise RuntimeError("studio make failed:\n" + "\n".join(tail[-12:]))
        if not video:
            outs = sorted((self.pd / "out").glob("*.mp4"), key=lambda f: f.stat().st_mtime)
            video = str(outs[-1]) if outs else None
        return video, marks

    # ------------------------------------------------------------ one short
    def run(self, premise=None, premise_info=None):
        T0 = time.time()
        req = {"style": self.style, "premise": premise, "seconds": self.seconds, "role": self.role, "punchup": self.punch_role,
               "model": self.llm.model(self.role), "series": self.series_name}
        (self.dd / "request.json").write_text(json.dumps(req, indent=1, ensure_ascii=False))
        if premise is None:
            seed = self.o.get("premise")
            self.progress("premise", 2, "premise…")
            picked, premise_info = self.premises(1, seed=None if seed in (None, "", "auto") else seed)
            premise = picked[0]
        self.log(f"premise: {premise}")
        (self.dd / "premise.seed.json").write_text(json.dumps({"premise": premise, "info": premise_info}, indent=1, ensure_ascii=False))
        props = None
        if self.o.get("story", True):
            self.progress("script", 10, "premise card, beats, shot script, critic…")
            script, props, scores, card = self.story_script(premise)
        else:
            (self.dd / "premise.json").write_text(json.dumps({"premise": premise, "info": premise_info}, indent=1, ensure_ascii=False))
            self.progress("script", 10, "script + shot list…")
            script = self.write_script(premise)
            (self.dd / "script.raw.json").write_text(json.dumps(script, indent=1, ensure_ascii=False))
            scores = None
            if self.punch_role != "off":
                self.progress("punchup", 25, "punch-up…")
                script, scores = self.punch_up(premise, script)
        (self.dd / "script.json").write_text(json.dumps(script, indent=1, ensure_ascii=False))
        t = time.time()
        spec, castinfo, report = self.build_spec(premise, script, props=props)
        if self.o.get("story", True):
            from . import story as ST
            ST.apply_story_extras(spec["scenes"], script)   # the story script's "duck" marks dip the music under those lines
        self.timings["stage"] = round(time.time() - t, 2)
        (self.pd / "video.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False))
        (self.dd / "motion.json").write_text(json.dumps(report, indent=1))
        self.write_brief(premise, spec, scores, report)
        self.write_caption(script, spec)
        self.log(f"script: {len(spec['scenes'])} scenes, ~{report['seconds_est']} s, {report['shots']} shots ({report['cuts_per_10s']}/10 s), "
                 f"{report['distinct_angles']} angles, camera moving {report['camera_moving_pct']}%, {report['actions_per_s']} actions/s")
        if self.series_name:
            self.update_series(premise, spec, script)
        video = None
        if not self.o.get("dry_run"):
            if hasattr(self.llm, "unload") and self.o.get("unload", True):
                self.llm.unload()
            self.progress("render", 35, "tts + render…")
            video, marks = self.make()
            self.timings.update({f"engine_{k}": v for k, v in marks.items()})
        self.timings["total"] = round(time.time() - T0, 1)
        (self.dd / "timings.json").write_text(json.dumps({"timings": self.timings, "llm": self.llm.stats, "backend": self.llm.describe(),
                                                          "role": self.role, "punchup": self.punch_role}, indent=1))
        add_history(self.style, {"premise": premise, "title": spec["title"], "project": self.pd.name, "date": time.strftime("%Y-%m-%d %H:%M")})
        self.log("timings (s): " + ", ".join(f"{k} {v}" for k, v in self.timings.items()))
        return video, spec

    def write_caption(self, script, spec):
        cap = S3.clean_text(script.get("caption") or spec["title"], 22)
        cap = re.sub(r"#\S+", "", cap).strip()
        tags = []
        for t in (script.get("hashtags") or []) + ["lowpoly", "ps2", "comedy", "shorts"]:
            t = re.sub(r"[^A-Za-z0-9_]", "", str(t))[:30].lower()
            if t and t not in tags:
                tags.append(t)
        (self.dd / "caption.json").write_text(json.dumps({"caption": cap, "hashtags": tags[:8]}, indent=1, ensure_ascii=False))

    def write_brief(self, premise, spec, scores, report):
        lines = [f"# {spec['title']}", "", f"- format: {self.p['name']} ({self.style}), look {self.p.get('look')}",
                 f"- premise: {premise}", f"- llm: {self.llm.describe()} · role {self.role} · punch-up {self.punch_role}",
                 f"- comedy scores: {scores}" if scores else "- comedy scores: (no punch-up pass)",
                 f"- motion: {json.dumps({k: v for k, v in report.items() if k != 'scenes'})}", "", "## Script", ""]
        for s in spec["scenes"]:
            for l in s["lines"]:
                lines.append(f"- **{l.get('who') or 'narrator'}**: {l['say']}")
        (self.pd / "brief.md").write_text("\n".join(lines) + "\n")

    def update_series(self, premise, spec, script):
        b = self.series or {"name": self.series_name, "style": self.style, "look": self.p.get("look"), "narrator": spec["voice"]["voice"],
                            "home_set": (self.p.get("sets") or ["town"])[0], "cast": [], "gags": [], "episodes": []}
        if not b["cast"]:
            for c in (self._castinfo.get("cast_in") or script.get("cast") or [])[:3]:
                nm = S3.clean_text(c.get("name"), 2)[:18]
                if nm:
                    b["cast"].append({"name": nm, "preset": S3._norm(c.get("preset")) or "npc", "role": c.get("role") or "support",
                                      "voice": (spec.get("cast") or {}).get(nm, {}).get("voice") or self.voice(c.get("voice"), "am_liam")})
            if b["cast"] and not any(c["role"] == "hero" for c in b["cast"]):
                b["cast"][0]["role"] = "hero"
        hud = [s["visual"].get(k) for s in spec["scenes"] for k in ("hud", "stickers") if s["visual"].get(k)]
        gag = next((x[0].get("text") for x in hud if isinstance(x, list) and x and isinstance(x[0], dict) and x[0].get("text")), None)
        if gag and gag not in b["gags"]:
            b["gags"] = (b["gags"] + [gag])[-8:]
        b["episodes"] = (b.get("episodes", []) + [{"premise": premise, "title": spec["title"], "project": self.pd.name}])[-50:]
        self.series = b
        save_series(self.series_name, b)

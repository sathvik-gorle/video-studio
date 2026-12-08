"""ps2-cutscene director (alias "maxim"): a seated PS2-cutscene monologue short, measured from the viral "maxim style" format.

The format (docs/research/maxim-style.md): one location (the back seat of a chauffeured car, or the couch of a mountain
lodge), a seated hero talking straight to camera with a silent seated sidekick beside him; ~24 s in four long shots:

  1  medium, flat-on address          the hook: "<X> guys will tell you ..." + the turn (a follow-up question)
  2  wide two-shot from the front side  the specifics, in the second person ("You ...")
  3  close-up, slow push              the wistful twist (he envies them a little), then "Haha."
  4  medium address, slow push        the closer "You met me at a very <X> time in my life."

Captions are whole-phrase cards (two lines, sentence case, no end punctuation) low in a 4:3 picture band; the look is the
"maxim" PS2 capture look (runtime 46m: 640x448-class internal render, de-flicker, composite chroma, GS dither, bloom, DOF)
over the 46j Rocketbox cast. The writer is the same Claude-or-local selection as met-me with its own prompt and the same content
rules (director/metme.py: no real people, brands, or jokes about ethnicity, religion, nationality, gender or disability).

Script (a dict; DEMOS below are complete examples):
  x          the <X>: a job, hobby, school or phase ("crypto", "marathon"); never an ethnicity, religion, nationality,
             gender or disability, never a brand
  title      optional
  me         the hero {"name", "outfit", "hair", "skin" 0-5, "sex"}       buddy  the silent sidekick (same keys)
  set        "car" (ps2_car_backseat) | "lodge" (ps2_trading_lodge couch);  time  "day" | "dusk" | "night"
  sky        optional, car only: "alps" (default) | "snow"
  hook       1-2 lines: the generalisation and the turn
  specifics  2-4 lines, second person
  twist      1 line
  laugh      optional, default "Haha."
  closer     optional; always "You met me at a very <X> time in my life."

    python -m director.ps2cutscene --demo crypto --out ~/VideoStudio/projects/maxim-crypto [--make]
    studio auto "crypto" --mode short --style maxim --premise "crypto" --project maxim-crypto
"""
import argparse
import json
import re
import sys
from pathlib import Path

from . import metme as M

STYLE = "ps2-cutscene"
ALIASES = ("maxim", "ps2cutscene", "ps2-maxim", "maxim-style")
LOOK = "maxim"            # runtime 46m preset ps2out (alias maxim)
FALLBACK_LOOK = "cinematic"
LETTERBOX = "4:3"         # 1080x810 picture band at y 555..1365 of the 1080x1920 frame (the PS2's 640x448 shape)
CAPTION_Y = 0.643         # caption centre ~84% down the picture band, as measured (555 + .84 * 810 = 1235 of 1920)
CAPTION_WORDS = 7         # phrase cards of up to 7 words (two lines at the caption size)
AUDIO_PROFILE = "ps2cutscene"   # engine/audio_profiles.py (voice, pacing, bed, ducking, loudness); spec["audio"] selects it
SETS = {"car": ("ps2_car_backseat", "speaker spot", "right seat"), "lodge": ("ps2_trading_lodge", "couch", "couch")}
LAUGH = "Haha."
SKIES = ("alps", "snow")   # the car's view: a summer mountain road or a snowy one
# the four measured shots (angle: azimuth offset from the hero's facing; height: lens elevation in degrees)
SHOTS = [
    {"shot": "address", "camera": "drift", "angle": 0, "zoom": 1.3, "height": 3, "hold": True},
    {"shot": "full", "camera": "drift", "angle": 25, "height": 4, "hold": True, "still": True},   # (a "wide" sits far outside a car cabin)
    {"shot": "close", "camera": "push", "angle": 0, "height": 2, "hold": True, "still": True},
    # ("still": the cabin lens rig (runtime 46m) only creeps a few centimetres on these, as the reference holds its frames;
    # the talking body animation is on the ps2real model, which the motion check cannot see)
    {"shot": "address", "camera": "push", "angle": 0, "zoom": 1.2, "height": 3, "hold": True},   # (a "medium" anchors on the partner)
]
WORDS = (35, 80)


def _txt(x, n=240):
    return M._txt(x, n)


# the reference format's best-known examples are built on a nationality; met-me's list (director/metme.py _PROTECTED) is
# widened here with more demonyms so neither the X nor any line can be "<nationality> guys will tell you ..."
_NATION = re.compile(
    r"\b(\w+stani|azerbaijani|azeri|ukrainian|polish|dutch|swedish|swede|norwegian|danish|dane|finnish|finn|greek|turkish|turk|"
    r"persian|iranian|iraqi|saudi|emirati|israeli|palestinian|egyptian|nigerian|kenyan|ghanaian|ethiopian|somali|brazilian|"
    r"argentin\w*|colombian|venezuelan|peruvian|chilean|cuban|puerto rican|dominican|jamaican|haitian|filipino|filipina|"
    r"vietnamese|thai|indonesian|malaysian|bangladeshi|nepali|nepalese|sri lankan|afghan|kazakh|uzbek|armenian|georgians?|"
    r"serbian|croatian|bosnian|albanian|romanian|bulgarian|hungarian|czech|slovak|austrian|swiss|belgian|portuguese|"
    r"spanish|spaniard|scottish|scots?|welsh|english|australian|aussie|latvian|lithuanian|estonian|belarusian|moldovan|"
    r"mongolian|tibetan|taiwanese|singaporean|lebanese|syrian|jordanian|yemeni|moroccan|algerian|tunisian|libyan|sudanese|"
    r"zimbabwean|asians?|africans?|europeans?|latinx?|caribbean|balkan|slavic|nordic|scandinavian|middle eastern|"
    r"countr(y|ies)|nation\w*|ethnicit\w*|tribe|tribal|ancestr\w*|heritage)\b", re.I)


def check_x(x):
    """'' if the X is allowed (met-me's rules plus the wider demonym list), else the reason."""
    why = M.check_x(x)
    if not why and _NATION.search(_txt(x, 60)):
        why = "the X can't be an ethnicity, religion, nationality, gender, sexuality or disability"
    return why


def check_text(s):
    why = M.check_text(s)
    if not why and _NATION.search(s or ""):
        why = f"nationality / origin word in {s!r} (no jokes about where someone is from)"
    return why


def _lines(v, lo, hi, what, errs):
    v = [v] if isinstance(v, str) else list(v or [])
    v = [_txt(s, 160) for s in v if isinstance(s, str) and _txt(s)]
    if not lo <= len(v) <= hi:
        errs.append(f"{what}: give {lo}-{hi} line(s)")
    for s in v:
        n = len(s.split())
        if not 3 <= n <= 18:
            errs.append(f"{what}: {s[:40]!r} must be 3-18 words")
        w = check_text(s)
        if w:
            errs.append(f"{what}: {w}")
    return v


def _person(d, role):
    d = d if isinstance(d, dict) else {}
    o = M._person(str(d.get("name", "")), d, role)
    return o


def validate(script):
    """Normalised copy, or ValueError with every problem found."""
    S = json.loads(json.dumps(script or {}))
    errs = []
    S["x"] = _txt(S.get("x"), 40)
    why = check_x(S["x"])
    if why:
        errs.append(why)
    me, buddy = S.get("me") or {}, S.get("buddy") or {}
    for who, d in (("me", me), ("buddy", buddy)):
        if not M._NAME.match(str(d.get("name", ""))):
            errs.append(f"{who}.name must be one invented capitalised first name")
    if me.get("name") and me.get("name") == buddy.get("name"):
        errs.append("me and buddy need different names")
    st = str(S.get("set") or "car").lower()
    if st not in SETS:
        errs.append(f"set must be one of {', '.join(SETS)}")
    hook = _lines(S.get("hook"), 1, 2, "hook", errs)
    spec_ = _lines(S.get("specifics"), 2, 4, "specifics", errs)
    twist = _lines(S.get("twist"), 1, 1, "twist", errs)
    laugh = _txt(S.get("laugh"), 30) or LAUGH
    if check_text(laugh) or len(laugh.split()) > 4:
        errs.append("laugh must be a short laugh like 'Haha.'")
    closer = f"You met me at a very {S['x']} time in my life."
    words = sum(len(s.split()) for s in hook + spec_ + twist + [laugh, closer])
    if not errs and not WORDS[0] <= words <= WORDS[1]:
        errs.append(f"{words} spoken words: keep it {WORDS[0]}-{WORDS[1]} (about 24 seconds)")
    title = _txt(S.get("title"), 80)
    if title and check_text(title):
        errs.append(f"title: {check_text(title)}")
    if errs:
        raise ValueError("; ".join(errs))
    S.update({"set": st, "time": S.get("time") if S.get("time") in ("day", "dusk", "night") else "day", "hook": hook,
              "sky": S.get("sky") if S.get("sky") in SKIES and st == "car" else None,
              "specifics": spec_, "twist": twist, "laugh": laugh, "closer": closer,
              "me": _person(me, "hero"), "buddy": _person(buddy, "support"), "title": title})
    return S


def _cue(say, k=-3):
    """a word of the line (the engine cues gestures on a spoken word)"""
    w = [re.sub(r"[^A-Za-z0-9']", "", x) for x in say.split()]
    w = [x for x in w if len(x) > 3] or [x for x in w if x] or ["the"]
    return w[max(-len(w), min(len(w) - 1, k))]


def make_spec(script, seed=0, look=None):
    """script -> studio video.json (dict); deterministic. look: "maxim" (default when the ps2real asset packs are built) or
    "cinematic" (fallback cast and look; the sets are the same)."""
    S = validate(script)
    ps2 = (look or (LOOK if not M.ps2_status() else FALLBACK_LOOK)) != FALLBACK_LOOK
    lk = LOOK if ps2 else FALLBACK_LOOK
    me, bd = S["me"], S["buddy"]
    kind, at_me, at_bd = SETS[S["set"]]
    models = M.ps2_models([(me["name"], me), (bd["name"], bd)], seed) if ps2 else {}
    cast = []
    for d, at in ((me, at_me), (bd, at_bd)):
        c = {k: v for k, v in d.items() if k not in ("at",)}
        c["at"] = at
        if d["name"] in models:
            c["model"] = models[d["name"]]
        if d is me and c.get("expression", "deadpan") == "deadpan":
            c["expression"] = "neutral"   # the narrator's eyes stay open on the lens (deadpan droops the lids); the friend stays deadpan
        cast.append(c)
    side = "right" if seed % 2 == 0 else "left"
    # the laugh ends the close-up so the closer is a scene of its own (the audio profile's beat before the closing line, and
    # each phrase's onset stays on its timing: a laugh's breathy tail running into the closer read as a 250 ms a/v offset)
    says = [" ".join(S["hook"]), " ".join(S["specifics"]), S["twist"][0] + " " + S["laugh"], S["closer"]]
    scenes = []
    for i, say in enumerate(says):
        sh = dict(SHOTS[i], subject=[me["name"], bd["name"]] if i == 1 else me["name"], crossers=0)
        if i == 1:
            sh["side"] = side
        vis = {"type": "scene3d", "narrator": me["name"], "pace": "calm", "shots": [sh]}
        acts = []
        if i == 0:
            vis.update({"set": {"kind": kind, "time": S["time"], **({"sky": S["sky"]} if S.get("sky") else {})}, "look": lk, "castStyle": "ps2real" if ps2 else "cinematic",
                        "letterbox": LETTERBOX, "cast": cast})
            acts += [{"who": me["name"], "do": "sit", "to": at_me, "time": 0}, {"who": bd["name"], "do": "sit", "to": at_bd, "time": 0}]
            last = S["hook"][-1]
            acts.append({"who": me["name"], "do": "shrug", "cue": _cue(last, -2)})
        elif i == 1:
            sp = S["specifics"]
            acts.append({"who": me["name"], "do": "present", "cue": _cue(sp[1] if len(sp) > 1 else sp[0], 2)})
            acts.append({"who": bd["name"], "do": "nod", "cue": _cue(sp[-1], -2)})
        elif i == 2:
            acts.append({"who": me["name"], "do": "smile", "time": 0, "dur": 9})   # a slight smile on the close-up
        # (no gesture on the close-up: the seated laugh clip throws the head back out of a close frame; the talking clip
        # carries the "Haha.")
        if acts:
            vis["actions"] = acts
        scenes.append({"id": f"s{i + 1}", "say": say, "visual": vis})
    title = S["title"] or f"You met me at a very {S['x']} time in my life"
    return {
        "title": title, "mode": "short", "format": "vertical", "theme": "poster", "fps": 30,
        "audio": AUDIO_PROFILE,   # engine/audio_profiles.py fills voice, pacing, music bed, sfx, ducking and loudness
        "captionStyle": "subtle", "captionWords": CAPTION_WORDS, "captionLook": "ps2", "captionY": CAPTION_Y,
        "letterbox": LETTERBOX, "narrator": me["name"],
        "transition": "cut", "progress": False, "chrome": {"chapter": False}, "end": "cut", "endTail": 1.0, "endHold": 1.0,
        "director": {"mode": "short", "style": STYLE, "x": S["x"], "set": S["set"], "seed": seed},
        "scenes": scenes,
    }


# ---------- built-in demos (original scripts, invented people; no API key needed) ----------
DEMOS = {
    "crypto": {
        "x": "crypto", "title": "A very crypto time", "set": "car", "time": "day",
        "me": {"name": "Grant", "outfit": "hoodie", "hair": "curly", "skin": 3},
        "buddy": {"name": "Derek", "outfit": "vest", "hair": "bald", "skin": 0},
        "hook": ["Crypto guys will tell you they got in early.", "Ask them early for what, and they just smile."],
        "specifics": ["You've got four wallets and a password on a napkin.",
                      "You check the price at red lights.",
                      "And every dinner turns into a talk about the future of money."],
        "twist": ["It seems kinda nice, believing in something that much."],
        "laugh": "Haha.",
    },
    "marathon": {
        "x": "marathon", "title": "A very marathon time", "set": "car", "time": "day", "sky": "snow",
        "me": {"name": "Theo", "outfit": "sweater", "hair": "short", "skin": 1},
        "buddy": {"name": "Rafa", "outfit": "polo", "hair": "short", "skin": 4},
        "hook": ["Marathon guys will tell you they just jog a little.", "Ask how far, and it's suddenly twenty six miles."],
        "specifics": ["You've got a spreadsheet of your resting heart rate.",
                      "You bring an energy gel to brunch, just in case.",
                      "And your socks have names."],
        "twist": ["I wish I loved anything the way they love Sunday mornings."],
        "laugh": "Haha.",
    },
}


def demo_for(x):
    k = re.sub(r"[^a-z]", "", str(x or "").lower())
    return {"crypto": "crypto", "marathon": "marathon", "marathontraining": "marathon"}.get(k)


# ---------- writer (Claude when a key works, else the local model; the same selection as met-me) ----------
_P = {"type": "object", "required": ["name", "outfit", "hair", "skin"], "properties": {
    "name": {"type": "string"}, "outfit": {"type": "string", "enum": M.OUTFITS}, "hair": {"type": "string", "enum": M.HAIRS},
    "skin": {"type": "integer"}, "sex": {"type": "string", "enum": ["f", "m"]}}}
CLAUDE_SCHEMA = {"type": "object", "required": ["title", "set", "me", "buddy", "hook", "specifics", "twist"], "properties": {
    "title": {"type": "string"}, "set": {"type": "string", "enum": list(SETS)}, "time": {"type": "string", "enum": ["day", "dusk", "night"]},
    "me": _P, "buddy": _P, "hook": {"type": "array", "items": {"type": "string"}},
    "specifics": {"type": "array", "items": {"type": "string"}}, "twist": {"type": "array", "items": {"type": "string"}},
    "laugh": {"type": "string"}}}
SCRIPT_SCHEMA = {"type": "object", "required": ["me", "buddy", "hook", "specifics", "twist"], "properties": {
    k: {"type": "array" if k in ("hook", "specifics", "twist") else ("object" if k in ("me", "buddy") else "string")}
    for k in ("title", "set", "time", "me", "buddy", "hook", "specifics", "twist", "laugh")}}


def prompt(x, notes=""):
    p = (M.ENGINE / "director" / "prompts" / "story" / "ps2cutscene_script.txt").read_text()
    return p.replace("{x}", _txt(x, 40)).replace("{notes}", _txt(notes, 400)).replace("{outfits}", ", ".join(M.OUTFITS)) \
            .replace("{hairs}", ", ".join(M.HAIRS)).replace("{sets}", ", ".join(SETS))


def write_script(x, llm, notes="", role="strong", claude=None, log=print):
    why = check_x(x)
    if why:
        raise ValueError(why)
    system = (M.ENGINE / "director" / "prompts" / "story" / "ps2cutscene_system.txt").read_text()

    def fix(obj):
        return dict(obj or {}, x=_txt(x, 40))

    def check(obj):
        try:
            validate(fix(obj))
            return []
        except ValueError as e:
            return str(e).split("; ")

    if claude is not None:
        from . import claude_writer as CW
        user, last = prompt(x, notes), None
        for attempt in range(2):
            try:
                obj = fix(claude.ask("draft", [(system, True)], user, CLAUDE_SCHEMA, max_tokens=3000))
            except CW.Unavailable as e:
                log(f"Claude writer unavailable ({e.reason}), using local model")
                break
            last = check(obj)
            log(f"[{STYLE}] Claude script attempt {attempt + 1}: " + ("ok" if not last else "; ".join(last[:3])))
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
        user = prompt(x, notes) if attempt == 0 else prompt(x, notes) + "\n\nA previous script was rejected for: " + "; ".join(probs[:8]) + ". Write a NEW script."
        try:
            obj = fix(llm.ask_json(system, user, SCRIPT_SCHEMA, role=role, check=check, temperature=0.6 if attempt == 0 else 0.8, tag="ps2cutscene"))
        except ValueError as e:
            probs = str(e).split("; ")
            log(f"[{STYLE}] local script rejected ({'; '.join(probs[:3])})")
            continue
        probs = check(obj)
        if not probs:
            return obj
        log(f"[{STYLE}] local script rejected ({'; '.join(probs[:3])})" + ("; retrying once" if attempt == 0 else ""))
    raise ValueError("; ".join(probs or ["the local writer gave no usable script"]))


def look_line(why):
    if why:
        return (f"[{STYLE}] ps2real assets unavailable ({why}): falling back to the cinematic cutscene look "
                f"(build them with engine/ps2assets/build.py)")
    return f"[{STYLE}] look: maxim (PS2 capture look over the Rocketbox cast)"


def cmd_auto(args, say=print, fail=None, projects=None, llm_backend=None, project_dir=None, claude=None, writer=None):
    """`studio auto --style ps2-cutscene|maxim "<X>"` (ext/auto.py): a built-in demo when the X has one, else the writer; then
    the project dir, tts, preview repair rounds and make (metme.make; the music is the audio profile's bed, no sting), or stop at video.json on --dry-run."""
    import time
    fail = fail or (lambda m: (_ for _ in ()).throw(SystemExit(m)))
    x = _txt(getattr(args, "premise", None) or ((getattr(args, "topic", None) or [None])[0]) or getattr(args, "prompt", ""), 40)
    x = re.sub(r"(?i)^you met me at a very\s+|\s+time in my life\.?$", "", x).strip()
    why = check_x(x)
    if why:
        fail(f"{STYLE}: {why}")
    dk = demo_for(x)
    if dk:
        script = DEMOS[dk]
        say(f"[{STYLE}] using the built-in '{dk}' script")
    else:
        if claude is None:
            from . import claude_writer as CW
            claude, note = CW.for_story(STYLE, writer or getattr(args, "writer", None), log=say)
            if note:
                say(note)
        if claude is None and llm_backend is None:
            fail(f"{STYLE}: no writer model available for a new X (built-in scripts: {', '.join(DEMOS)})")
        try:
            script = write_script(x, (lambda: llm_backend(getattr(args, "llm", None) or "local")) if llm_backend else None,
                                  getattr(args, "instructions", "") or "", claude=claude, log=say)
        except SystemExit:
            raise
        except Exception as e:
            fail(f"{STYLE}: the writer could not produce a valid script: {e}")
    why_ps2 = M.ps2_status()
    say(look_line(why_ps2))
    try:
        spec = make_spec(script, 7, look=FALLBACK_LOOK if why_ps2 else LOOK)
    except ValueError as e:
        fail(f"{STYLE}: script rejected: {e}")
    if getattr(args, "look", None) == "maxim-ai":   # the optional AI-look stage (engine/neural): metme.make runs it after the render
        import neural
        neural.enable(spec, 7)
        say(f"[{STYLE}] AI look on (engine/neural): " + (neural.status() or "installed"))
    say(f"[{STYLE}] script: " + " / ".join(s["say"] for s in spec["scenes"]))
    projects = Path(projects or (Path.home() / "VideoStudio" / "projects"))
    slug = re.sub(r"[^a-z0-9]+", "-", x.lower()).strip("-") or "x"
    pp = None if project_dir else M.project_path(getattr(args, "project", None), projects)
    if pp is False:
        fail(f"{STYLE}: bad project name: {args.project!r}")
    pd = Path(project_dir) if project_dir else (pp or projects / (time.strftime("%Y-%m-%d-") + "maxim-" + slug))
    M.write_project(spec, pd)
    say(f"[{STYLE}] wrote {pd / 'video.json'} ({len(spec['scenes'])} scenes)")
    if getattr(args, "dry_run", False):
        say("[[done]] " + json.dumps({"project": str(pd), "video": None, "spec": str(pd / "video.json")}))
        return pd
    try:
        res = M.make(pd, log=say, progress=True, tag=STYLE, sting=False)
    except M.MakeError as e:
        fail(f"{STYLE}: {e}")
    if res["failed"]:
        say(f"[{STYLE}] ⚠ the video was made ({res['video']}) but {len(res['failed'])} QA gate(s) failed: "
            + " | ".join(res["failed"][:3]) + f" — see {pd / 'qa' / 'report.md'}")
    say("[[done]] " + json.dumps({"project": str(pd), "video": res["video"], "spec": str(pd / "video.json"), "qa_ok": not res["failed"]}))
    return pd


def main(argv=None):
    ap = argparse.ArgumentParser(description="ps2-cutscene (maxim) shorts: script -> scene3d video.json")
    ap.add_argument("--demo", choices=sorted(DEMOS))
    ap.add_argument("--script", help="path to a script JSON")
    ap.add_argument("--out", help="project dir (video.json is written there)")
    ap.add_argument("--make", action="store_true", help="also run studio tts, preview repair and make")
    ap.add_argument("--prompt", metavar="X", help="print the writer prompt for an X")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--neural", action="store_true", help="turn on the optional AI-look stage (engine/neural; off by default)")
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
    why_ps2 = M.ps2_status()
    print(look_line(why_ps2), file=sys.stderr)
    try:
        spec = make_spec(script, a.seed, look=FALLBACK_LOOK if why_ps2 else LOOK)
    except ValueError as e:
        print(f"script rejected: {e}", file=sys.stderr)
        return 2
    if a.neural:
        if str(M.ENGINE) not in sys.path:
            sys.path.insert(0, str(M.ENGINE))
        import neural
        neural.enable(spec, a.seed)
    if not a.out:
        print(json.dumps(spec, indent=2))
        return 0
    d = M.write_project(spec, a.out)
    print(f"wrote {d / 'video.json'} ({len(spec['scenes'])} scenes)")
    if a.make:
        try:
            res = M.make(d, tag=STYLE, sting=False)
        except M.MakeError as e:
            print(f"{STYLE}: {e}", file=sys.stderr)
            return 1
        if res["failed"]:
            print(f"{STYLE}: video made ({res['video']}) but QA gates failed: " + " | ".join(res["failed"][:3]), file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

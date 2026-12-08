"""`studio music …`: pick and change the music.

  studio music <project>                                   (re)make the project's music bed (the pipeline stage)
  studio music list [--mood M] [--json]                    library tracks: id, mood, title, kind, duration, credit, accepted
  studio music preview <track id>                          a ~25 s preview file (cached in <library>/previews/); prints its path
  studio music set <project> --track <id|auto|none>        change a finished project's music: updates video.json, then
  studio music set <project> --mood <mood> | --none        re-runs only music -> mix -> qa (picture and voice caches reused)

Validation problems are one line on stderr and exit code 2.
"""
import json
import sys
import time
from pathlib import Path

import music_choice as MC

SUBS = ("list", "preview", "set")


def add_parser(sp, parents):
    a = sp.add_parser("music", parents=parents, help="music bed of a project; or: music list | preview <id> | set <project> …",
                      description=__doc__, formatter_class=__import__("argparse").RawDescriptionHelpFormatter)
    a.add_argument("project", help="a project, or list | preview | set")
    a.add_argument("rest", nargs="*", help=__import__("argparse").SUPPRESS)
    a.add_argument("--mood", help="list: only this library mood; set: a library mood (cutscene, maxim, hustle-slowed) or an engine mood (calm, focus, …)")
    a.add_argument("--track", help="set: a library track id, auto or none")
    a.add_argument("--none", action="store_true", help="set: no music")
    a.add_argument("--json", action="store_true", help="list: machine-readable output")
    return a


def _bad(msg):
    print(f"[studio] ERROR: {msg}", file=sys.stderr, flush=True)
    sys.exit(2)


def run(x, studio):
    """Dispatch for the `music` subcommand. `studio` is the engine module (cmd_music, cmd_mix, cmd_qa, …)."""
    sub = x.project
    if sub not in SUBS:
        if x.rest or x.track or x.none or x.mood or x.json:
            _bad("`studio music <project>` takes no options; to change the music use `studio music set <project> --track …`")
        return studio.cmd_music(studio.proj_dir(sub))
    try:
        if sub == "list":
            if x.rest or x.track or x.none:
                _bad("usage: studio music list [--mood M] [--json]")
            return cmd_list(x.mood, x.json)
        if sub == "preview":
            if len(x.rest) != 1 or x.mood or x.track or x.none or x.json:
                _bad("usage: studio music preview <track id>")
            p = MC.preview(x.rest[0])
            print(p)
            return p
        if len(x.rest) != 1:
            _bad("usage: studio music set <project> --track <id|auto|none> | --mood <mood> | --none")
        given = [k for k, v in (("--track", x.track), ("--mood", x.mood), ("--none", x.none)) if v]
        if len(given) != 1:
            _bad("give exactly one of --track <id|auto|none>, --mood <mood> or --none")
        return cmd_set(studio, x.rest[0], track=x.track, mood=x.mood, none=x.none)
    except MC.Bad as e:
        _bad(str(e))


def cmd_list(mood=None, as_json=False):
    rows = MC.tracks(mood)
    if as_json:
        print(json.dumps({"library": str(MC.lib_dir()), "moods": MC.LIB_MOODS, "tracks": rows}, indent=1))
        return rows
    if not rows:
        print(f"no tracks in {MC.lib_dir()} (build some: python engine/music_library.py build --mood cutscene --source synth)")
        return rows
    print(f"{'':3}{'id':34} {'mood':14} {'kind':9} {'len':>6}  title / credit")
    for r in rows:
        d = r["duration"]
        print(f"{'ok' if r['accepted'] else '--':3}{r['id']:34} {r['mood'] or '?':14} {r['kind']:9} {(f'{d:.0f}s' if d else '?'):>6}  "
              f"{r['title']} — {r['credit'] or 'no credit needed'}" + ("" if r["present"] else "  [file missing]"))
    print(f"\n{sum(r['accepted'] for r in rows)} of {len(rows)} accepted ('--' failed the library gates and is never picked). "
          f"Use one: studio auto … --music-track <id>, or studio music set <project> --track <id>")
    return rows


def cmd_set(studio, project, track=None, mood=None, none=False):
    projects = getattr(studio, "PROJECTS", None)
    if not (Path(project).expanduser().exists() or (projects is not None and (Path(projects) / project).exists())):
        _bad(f"project not found: {project}")
    pd = studio.proj_dir(project)
    f = pd / "video.json"
    if not f.exists():
        _bad(f"{project}: no video.json")
    if not (pd / "render" / "video.mp4").exists():
        _bad(f"{project}: no rendered picture yet; run `studio make {project}` first (music set only re-mixes)")
    raw = json.loads(f.read_text())
    if none:
        new = {"mood": "none"}
    else:
        new = MC.music_for(track, mood)
        if new.get("mood") == "cutscene-bed" and track == "auto" and mood is None:
            st = ((raw.get("director") or {}).get("style") or "")
            lm = {"met-me": "cutscene", "ps2-cutscene": "maxim", "maxim": "maxim"}.get(str(st).lower())
            new = MC.bed(lm or "auto")
    old = raw.get("music")
    keep = {k: v for k, v in (old.items() if isinstance(old, dict) else []) if k in ("volume", "duck", "loop", "ambience", "ride")}
    if new.get("mood") == "cutscene-bed":
        new = {**keep, **new}
    elif new.get("mood") != "none" and "volume" in keep:
        new["volume"] = keep["volume"]
    raw["music"] = new
    tmp = f.with_name("video.json.part")
    tmp.write_text(json.dumps(raw, indent=2, ensure_ascii=False))
    tmp.replace(f)
    studio.log(f"music: set to {MC.describe(new)} (was {MC.describe(old) if old is not None else 'the style default'})")
    t0 = time.time()
    spec = studio.resolve_spec(pd)
    studio._window(0, 30); studio.progress("music", 0, "music")
    studio.cmd_music(pd, spec)
    studio._window(30, 55); studio.progress("mix", 0, "mix")
    final = studio.cmd_mix(pd, spec)
    studio._window(85, 15); studio.progress("qa", 0, "qa")
    ok = studio.cmd_qa(pd)
    studio._window(0, 100)
    studio.log(f"music changed in {time.time() - t0:.1f}s (no frames re-rendered) -> {final}")
    studio.progress("done", 1, "done")
    if studio._PROG["on"]:
        print("[[done]] " + json.dumps({"project": str(pd), "video": str(final), "qa_ok": ok}), flush=True)
    sys.exit(0 if ok else 2)

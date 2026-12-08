"""RELEASE layer (C-OPT): turn a finished video into per-platform release assets, pre-flight it, and learn from stats.

  studio release prepare <project> [--platforms yt,tiktok,ig,fb,x] [--loop-trim] [--no-video] [--llm off|local] [--json]
  studio release check <project> [--platforms ...] [--json]
  studio release stats import [FILE|-] [--text "k=v ..."] [--project P] [--platform p] [--video-id ID] [--json]
  studio release stats pull [--platform yt] [--days 28] [--json]       (a person at a terminal only; never agents)
  studio release stats report [--json]

Nothing here uploads or contacts a platform, except `stats pull`, which reads YouTube Analytics with the token that
`studio publish connect youtube` saved (loaded through ext/publish.py; never read or printed here).
Project files are untrusted: only <project>/release/ is written (plus ~/VideoStudio/publish/stats.db and report.md
for stats); symlinks inside release/ are replaced, never followed; argv lists only, no shell.

JSON MODE (--json): exactly one JSON object on stdout; human logs go to stderr. Stable schema, version 1:

prepare -> {"ok": true, "schema": 1, "project": str, "release_dir": str, "release": <release.json>}
  release.json = {
    "schema": 1, "project": name, "prepared_at": ISO, "title": str, "long_form": bool,
    "master": {"file", "duration", "width", "height", "fps", "size", "faststart"},
    "platforms": {"yt"|"tiktok"|"ig"|"fb"|"x": {
        "label": str, "folder": "release/<p>",
        "video": {"file": rel path | null, "duration": s, "size": bytes, "status": "ok"|"warn"|"fail"|"skipped",
                  "stream_copy": bool, "end_trim": s|null, "notes": [str], "payable": bool (tiktok only)},
        "title": str|null, "caption": str (yt: "description"), "hashtags": [3-5 str], "first_comment": str,
        "search_phrases": [str], "ai_disclosure": bool, "disclosure_how": str|null,
        "limits": {"caption", "title", "hashtags"}, "lengths": {"caption", "title"}, "post_txt": rel path}},
    "cover": {"t": s, "score": float, "files": {"9x16": rel, "4x5": rel, "16x9": rel (landscape only)}},
    "carousel": {"slides": [{"file": rel, "t": s, "line": str}], "txt": rel},
    "thread": rel, "description_longform": rel|null, "publish_meta": rel,
    "text_source": "caption.json"|"template"[+llm], "features": {...}, "grams": [int]}
check -> {"ok": true, "schema": 1, "project", "status": "pass"|"warn"|"fail", "counts": {pass,warn,fail},
          "checks": [{"id", "name", "status", "value", "detail"}], "files": {"md": path, "json": path}}
stats import -> {"ok": true, "imported": n, "db": path}
stats pull   -> {"ok": true, "pulled": n, "platform": "yt", "db": path}
stats report -> {"ok": true, "total": n, "groups": {dim: {value: {n, hold, shares_per_reach, saves_per_reach,
                 follows_per_1k, low_n}}}, "lessons": [{"dimension", "better", "worse", "text", "tentative",
                 "command"}], "report": path}
errors -> {"ok": false, "error": str} and exit code 1.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

import studio  # noqa: E402  (main() aliases the running module as `studio`)
from release import art, checks, media, stats, text  # noqa: E402
from release.limits import ALIASES, ORDER, PLATFORMS  # noqa: E402
from release.project import Project, ProjectError  # noqa: E402

SCHEMA = 1
_JSON = {"on": False}


class ReleaseError(RuntimeError):
    pass


def log(*a):
    print("[release]", *a, file=sys.stderr if _JSON["on"] else sys.stdout, flush=True)


def emit(obj):
    print(json.dumps(obj, indent=1, default=str), flush=True)


# ----------------------------------------------------------------------------- publish.py adapter
def _pub():
    from ext import publish as pub
    return pub


def publish_meta_for(rel):
    """Adapter: release.json -> the per-platform `meta` shape ext/publish.py puts on queue items
    (youtube: title, description, tags, pinned_comment, category_id, contains_synthetic_media, made_for_kids;
    others: caption, pinned_comment, ai_label)."""
    out = {}
    for p, v in (rel.get("platforms") or {}).items():
        name = PLATFORMS[p]["name"]
        if p == "yt":
            out[name] = {"title": v["title"], "description": v["caption"], "tags": v.get("tags") or v["hashtags"],
                         "pinned_comment": v["first_comment"], "category_id": "27" if rel.get("long_form") else "24",
                         "contains_synthetic_media": True, "made_for_kids": False,
                         "video": v["video"].get("file"), "cover": (rel.get("cover") or {}).get("files", {}).get("9x16")}
        else:
            out[name] = {"caption": v["caption"], "pinned_comment": v["first_comment"], "ai_label": bool(v["ai_disclosure"]),
                         "video": v["video"].get("file")}
    return out


# ----------------------------------------------------------------------------- safe writing under <project>/release
PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,80}$")


class Out:
    def __init__(self, pd):
        self.pd = Path(pd).resolve()
        self.root = self.pd / "release"
        if self.root.is_symlink():
            raise ReleaseError(f"refusing: {self.root} is a symlink")
        self.root.mkdir(exist_ok=True)
        self.real = Path(os.path.realpath(self.root))
        if self.real != self.root:
            raise ReleaseError("refusing: release folder resolves elsewhere")

    def path(self, rel):
        parts = Path(rel).parts
        if not parts or any(not PART.match(x) for x in parts):
            raise ReleaseError(f"bad output name: {rel!r}")
        cur = self.root
        for x in parts[:-1]:
            cur = cur / x
            if cur.is_symlink():
                cur.unlink()
            cur.mkdir(exist_ok=True)
        p = cur / parts[-1]
        if p.is_symlink():
            p.unlink()
        if not os.path.realpath(p).startswith(str(self.real) + os.sep):
            raise ReleaseError(f"refusing to write outside release/: {rel}")
        return p

    def write(self, rel, data):
        p = self.path(rel)
        tmp = p.with_name(p.name + ".tmp")
        if tmp.is_symlink():
            tmp.unlink()
        if isinstance(data, (dict, list)):
            data = json.dumps(data, indent=1, ensure_ascii=False, default=str)
        tmp.write_text(data if data.endswith("\n") else data + "\n")
        os.replace(tmp, p)
        return p

    def rel(self, p):
        return str(Path(p).relative_to(self.pd))


def resolve_platforms(s):
    if not s:
        return list(ORDER)
    out = []
    for x in s.split(","):
        x = x.strip().lower()
        if not x:
            continue
        if x not in ALIASES:
            raise ReleaseError(f"unknown platform {x!r} (use {', '.join(ORDER)})")
        if ALIASES[x] not in out:
            out.append(ALIASES[x])
    return out


def project(arg):
    if not arg or "\x00" in arg:
        raise ReleaseError("bad project")
    q = Path(arg).expanduser()
    if not q.exists():
        if not PART.match(arg):
            raise ReleaseError(f"bad project name: {arg!r}")
        q = Path(studio.PROJECTS) / arg
    if not q.is_dir():
        raise ReleaseError(f"project not found: {arg}")
    return Project(q.resolve())


# ----------------------------------------------------------------------------- prepare
def plan_cut(proj, dur, max_s):
    """Largest natural end <= max_s: a chapter start (>= 10 s in) or the end of a narration phrase."""
    cands = [c["start"] for c in proj.chapters if 10 <= c["start"] <= max_s]
    if cands:
        return max(cands), "chapter boundary"
    ends = [p["end"] + 0.25 for p in proj.phrases if p["end"] + 0.25 <= max_s]
    if ends:
        return max(ends), "end of a sentence"
    return max_s - 0.05, "hard limit"


def make_platform_video(proj, out, master, info, p, loop_trim):
    L = PLATFORMS[p]
    dur = info["duration"]
    vertical = info["height"] >= info["width"]
    notes, status, end = [], "ok", None
    if p == "yt":
        max_s = L["short_max_s"] if vertical else L["max_s"]
    else:
        max_s = L["max_s"]
    if loop_trim and p in ("yt", "ig", "tiktok") and vertical and proj.phrases:
        last = proj.phrases[-1]["end"] + 0.15
        if dur - last > 0.4:
            end = round(last, 3)
            notes.append(f"loop trim: cut the {dur - last:.2f}s tail after the last word so the replay starts sooner")
    if dur > max_s:
        cut, why = plan_cut(proj, dur, max_s)
        end = round(min(end or cut, cut), 3)
        status = "warn"
        notes.append(f"master {dur:.1f}s is over the {max_s:.0f}s limit: trimmed to {end:.1f}s at a {why}")
    if not vertical and p in ("tiktok", "ig", "fb"):
        status = "warn"
        notes.append("16:9 master on a vertical feed: it will letterbox; better to cut a vertical short from a chapter")
    if dur < L.get("min_s", 0):
        return {"file": None, "duration": dur, "size": 0, "status": "fail", "stream_copy": True, "end_trim": None,
                "notes": [f"{dur:.1f}s is under the {L['min_s']}s minimum"]}
    dst = out.path(f"{p}/video.mp4")
    media.make_variant(master, dst, end=end)
    vi = media.probe(dst)
    if vi["size"] > L["max_bytes"]:
        status = "fail"
        notes.append(f"{vi['size'] / 1e6:.0f} MB is over the {L['max_bytes'] / 1e6:.0f} MB limit")
    res = {"file": out.rel(dst), "duration": round(vi["duration"], 2), "size": vi["size"], "status": status,
           "stream_copy": True, "end_trim": end, "faststart": vi["faststart"], "notes": notes}
    if p == "tiktok":
        res["payable"] = vi["duration"] >= L["payable_min_s"]
        if not res["payable"]:
            notes.append(f"61 s rule: {vi['duration']:.1f}s is under {L['payable_min_s']}s, so not eligible for Creator "
                         "Rewards; not padded - only a longer cut of real content would qualify")
    if p == "ig" and vi["duration"] > L["reach_max_s"]:
        notes.append(f"over {L['reach_max_s']}s: Instagram reportedly stops recommending it to non-followers (unverified)")
        if res["status"] == "ok":
            res["status"] = "warn"
    if not notes:
        notes.append("stream copy, faststart, no watermark")
    return res


def post_txt(p, v):
    L = [f"# {PLATFORMS[p]['label']}", ""]
    if v.get("title"):
        L += ["TITLE", v["title"], ""]
    L += ["DESCRIPTION" if p == "yt" else "CAPTION", v["caption"], "", "FIRST COMMENT", v["first_comment"], "",
          "SEARCH PHRASES (say or show these early)", ", ".join(v["search_phrases"]), ""]
    if v.get("disclosure_how"):
        L += ["AI DISCLOSURE", f"Turn on: {v['disclosure_how']}", ""]
    vid = v.get("video") or {}
    L += ["VIDEO", f"{vid.get('file') or '-'}  ({vid.get('duration', '-')}s, {vid.get('status')})"] + [f"- {n}" for n in vid.get("notes") or []]
    return "\n".join(L)


def cmd_prepare(a):
    proj = project(a.project)
    plats = resolve_platforms(a.platforms)
    master = proj.master()
    info = media.probe(master)
    out = Out(proj.pd)
    log(f"{proj.name}: {info['duration']:.1f}s {info['width']}x{info['height']} -> {', '.join(plats)}")

    base = text.base_text(proj)
    if a.llm == "local":
        safe = getattr(_pub(), "_safe_field", None)
        base, _ = text.improve_with_llm(base, proj, safe_field=safe, log=log)
    chap_txt = text.chapters_text(proj.chapters) if len(proj.chapters) >= 3 else None
    ptext = text.per_platform(base, proj, plats, chapters_txt=chap_txt)

    rel = {"schema": SCHEMA, "project": proj.name, "prepared_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "title": proj.title,
           "long_form": proj.is_long, "master": {"file": str(master.relative_to(proj.pd)), **{k: info[k] for k in
                                                ("duration", "width", "height", "fps", "size", "faststart")}},
           "platforms": {}, "text_source": base["source"]}
    for p in plats:
        v = ptext[p]
        if p == "yt":
            v["caption"] = v.pop("description")
        if a.no_video:
            v["video"] = {"file": None, "duration": info["duration"], "size": 0, "status": "skipped", "stream_copy": False,
                          "end_trim": None, "notes": ["--no-video"]}
        else:
            log(f"  {p}: video variant")
            v["video"] = make_platform_video(proj, out, master, info, p, a.loop_trim)
        v["label"] = PLATFORMS[p]["label"]
        v["folder"] = f"release/{p}"
        v["post_txt"] = out.rel(out.write(f"{p}/post.txt", post_txt(p, v)))
        out.write(f"{p}/text.json", {k: v[k] for k in v if k != "video"})
        rel["platforms"][p] = v

    # cover
    log("  cover frame")
    t, rows = art.cover_candidates(master, info["duration"], info["width"], info["height"])
    t = art.settle(master, t, info["duration"])
    frame = media.frame_image(master, t)
    files = {}
    if info["width"] > info["height"]:   # landscape master: a designed card for the vertical/4:5 sizes
        art.fit_crop(frame, 1280, 720).save(out.path("cover/cover_16x9.jpg"), quality=92)
        files["16x9"] = out.rel(out.path("cover/cover_16x9.jpg"))
        art.card(frame, proj.title, 1080, 1920).save(out.path("cover/cover_9x16.jpg"), quality=92)
        art.card(frame, proj.title, 1080, 1350).save(out.path("cover/cover_4x5.jpg"), quality=92)
    else:
        c916 = art.fit_crop(frame, 1080, 1920)
        c916.save(out.path("cover/cover_9x16.jpg"), quality=92)
        art.cover_4x5(c916).save(out.path("cover/cover_4x5.jpg"), quality=92)
    files["9x16"] = out.rel(out.path("cover/cover_9x16.jpg"))
    files["4x5"] = out.rel(out.path("cover/cover_4x5.jpg"))
    best = max(rows, key=lambda r: r["score"]) if rows else {"score": 0, "parts": {}}
    rel["cover"] = {"t": t, "score": best["score"], "parts": best.get("parts"), "files": files,
                    "candidates": len(rows)}

    # carousel
    log("  carousel")
    beats = art.carousel_beats(proj.phrases, info["duration"])
    slides = []
    cdir = out.path("carousel/x").parent          # validated: inside the release folder, no symlinked parts
    for old in sorted(cdir.glob("slide_*.jpg")) if cdir.is_dir() and not cdir.is_symlink() else []:
        old.unlink()                              # unlink removes a link itself, never its target
    box = art.video_box(master, info["duration"], info["width"], info["height"])
    for i, b in enumerate(beats, 1):
        fr, b["t"] = art.best_frame(master, b, box)
        im = art.slide(fr, b["line"], i, len(beats), proj.title, box=box)
        name = f"carousel/slide_{i:02d}.jpg"
        im.save(out.path(name), quality=90)
        slides.append({"file": out.rel(out.path(name)), "t": b["t"], "line": b["line"]})
    ig_cap = ptext.get("ig", ptext[plats[0]])
    ctext = [f"Carousel for \"{proj.title}\" ({len(slides)} slides, 1080x1350)", "", "CAPTION",
             text.clean(base["caption"] + "\n\nSave this for later.", 2000), " ".join("#" + h for h in base["hashtags"][:5]), "",
             "SLIDES"] + [f"{i}. {s['line']}" for i, s in enumerate(slides, 1)]
    if ig_cap.get("ai_disclosure"):
        ctext += ["", text.DISCLOSURE_TEXT]
    rel["carousel"] = {"slides": slides, "txt": out.rel(out.write("carousel/carousel.txt", "\n".join(ctext)))}
    if len(slides) < 6:
        rel["carousel"]["note"] = f"only {len(slides)} narration beats - fewer than 6 slides"

    # thread + long-form description
    rel["thread"] = out.rel(out.write("thread.txt", "\n\n".join(text.thread(proj)) or proj.title))
    rel["description_longform"] = None
    if proj.is_long and len(proj.chapters) >= 2:
        rel["description_longform"] = out.rel(out.write("description_longform.txt", text.longform_description(base, proj)))
    rel["features"] = proj.features(info["duration"])
    rel["grams"] = checks.grams(proj.script)
    rel["publish_meta"] = out.rel(out.write("publish_meta.json", publish_meta_for(rel)))
    out.write("release.json", rel)
    if _JSON["on"]:
        emit({"ok": True, "schema": SCHEMA, "project": proj.name, "release_dir": str(out.root), "release": rel})
        return
    for p, v in rel["platforms"].items():
        vid = v["video"]
        log(f"{p:<7} {vid['status']:<7} {vid.get('duration', '-')}s  caption {v['lengths']['caption']}/{v['limits']['caption']}  "
            f"#{' #'.join(v['hashtags'])}" + (f"  payable={vid.get('payable')}" if p == "tiktok" else ""))
        for n in vid.get("notes") or []:
            log(f"         - {n}")
    log(f"cover at {t:.2f}s (score {best['score']}); {len(slides)} carousel slides; thread; -> {out.root}")


# ----------------------------------------------------------------------------- check
def history(me_name, limit=30):
    rows = []
    for f in Path(studio.PROJECTS).glob("*/release/release.json"):
        if f.parent.parent.name == me_name or f.is_symlink():
            continue
        try:
            if f.stat().st_size > 20 * 1024 * 1024:
                continue
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(d, dict):
            rows.append({"project": f.parent.parent.name, "at": str(d.get("prepared_at") or ""),
                         "features": d.get("features") if isinstance(d.get("features"), dict) else {},
                         "grams": [g for g in (d.get("grams") or []) if isinstance(g, int)]})
    rows.sort(key=lambda r: r["at"], reverse=True)
    return rows[:limit]


def cmd_check(a):
    proj = project(a.project)
    master = proj.master()
    info = media.probe(master)
    out = Out(proj.pd)
    relf = out.root / "release.json"
    rel = None
    if relf.is_file() and not relf.is_symlink():
        try:
            rel = json.loads(relf.read_text())
        except ValueError:
            rel = None
    plats = resolve_platforms(a.platforms) if a.platforms else (list((rel or {}).get("platforms") or {}) or list(ORDER))
    plats = [p for p in plats if p in PLATFORMS]
    long_form = proj.is_long
    log(f"{proj.name}: analysing {info['duration']:.1f}s")
    A = checks.Analysis(master, info)
    res = []
    res += checks.hook_checks(proj, A, proj_first_word(proj))
    res += checks.safe_zone_checks(proj, A, plats)
    res.append(checks.dead_time(A, long_form))
    aud, _ = checks.audio_checks(A, long_form, planned_quiet(proj))
    res += aud
    res += checks.loop_seam(proj, A, long_form)
    me = {"features": proj.features(info["duration"]), "grams": checks.grams(proj.script)}
    res.append(checks.variation_check(me, history(proj.name)))
    res.append(checks.disclosure_check(rel, plats))
    res += checks.limit_checks(rel)
    counts = {k: sum(1 for c in res if c["status"] == k) for k in ("pass", "warn", "fail")}
    overall = "fail" if counts["fail"] else ("warn" if counts["warn"] else "pass")
    md = [f"# Release check: {proj.title}", "", f"Project `{proj.name}` - master `{master.name}` "
          f"({info['duration']:.1f}s, {info['width']}x{info['height']}) - platforms {', '.join(plats)}", "",
          f"**Overall: {overall.upper()}** ({counts['pass']} pass, {counts['warn']} warn, {counts['fail']} fail)", "",
          "| status | check | measured | detail |", "|---|---|---|---|"]
    for c in res:
        v = c["value"]
        vs = json.dumps(v) if isinstance(v, (dict, list)) else ("-" if v is None else str(v))
        md.append(f"| {c['status'].upper()} | {c['name']} | {vs.replace('|', '/')} | {str(c['detail']).replace('|', '/')} |")
    md += ["", "Safe-zone bands are conservative estimates (see engine/release/limits.py); dead time uses frame-difference "
           f"energy < {checks.DEAD_THR} on a 0-255 scale."]
    fmd = out.write("check.md", "\n".join(md))
    payload = {"ok": True, "schema": SCHEMA, "project": proj.name, "status": overall, "counts": counts, "checks": res,
               "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    fj = out.write("check.json", payload)
    payload["files"] = {"md": str(fmd), "json": str(fj)}
    if _JSON["on"]:
        emit(payload)
        return
    for c in res:
        log(f"{c['status'].upper():<4}  {c['name']}: {c['detail']}")
    log(f"overall {overall.upper()} -> {fmd}")


def planned_quiet(proj):
    """Scenes meant to be quiet, as `studio qa` defines them: no narration, or pause+hold >= 2 s."""
    try:
        spec = studio.resolve_spec(proj.pd)
    except BaseException:       # resolve_spec may die() on a broken spec; then nothing is planned
        return []
    out = []
    for s, sc in zip(proj.tl.get("scenes") or [], spec.get("scenes") or []):
        if not isinstance(s, dict) or not isinstance(sc, dict):
            continue
        try:
            a, b = float(s.get("start", 0)), float(s.get("start", 0)) + float(s.get("dur", 0))
            quiet = (not str(sc.get("say") or "").strip() and not sc.get("lines")) or \
                float(sc.get("pause") or 0) + float(sc.get("hold") or 0) >= 2
        except (TypeError, ValueError):
            continue
        if quiet:
            out.append((a, b))
    return out


def proj_first_word(proj):
    from release.project import first_word
    return first_word(proj.tl)


# ----------------------------------------------------------------------------- stats
def cmd_stats_import(a):
    defaults = {k: v for k, v in (("project", a.project), ("platform", a.platform), ("video_id", a.video_id)) if v}
    if a.text is not None:
        data = a.text
    elif not a.file or a.file == "-":
        data = sys.stdin.read(5 * 1024 * 1024)
    else:
        f = Path(a.file).expanduser()
        if not f.is_file() or f.stat().st_size > 5 * 1024 * 1024:
            raise ReleaseError(f"not a readable file under 5 MB: {a.file}")
        data = f.read_text(errors="replace")
    rows = stats.parse_text(data, defaults)
    con = stats.connect(Path(studio.HOME))
    n = stats.upsert(con, rows, "import")
    con.close()
    if _JSON["on"]:
        emit({"ok": True, "imported": n, "db": str(stats.db_path(Path(studio.HOME)))})
    else:
        log(f"imported {n} row(s) into {stats.db_path(Path(studio.HOME))}")


def refuse_unless_person(action):
    """Same rule as real uploads in ext/publish.py: never under STUDIO_AGENT; needs a TTY (or the unattended opt-in)."""
    pub = _pub()
    if os.environ.get("STUDIO_AGENT"):
        raise ReleaseError(f"refusing: `{action}` is never run by an agent (STUDIO_AGENT is set). Run it yourself in a terminal.")
    if not (pub.has_tty() or pub.unattended_ok()):
        raise ReleaseError(f"refusing: `{action}` needs a person at a terminal (stdin/stderr are not a TTY).")
    pub.gate(action, allow_unattended=True)   # belt and braces: publish.py's own gate


def cmd_stats_pull(a):
    plat = ALIASES.get((a.platform or "yt").lower())
    if plat != "yt":
        raise ReleaseError(f"no {a.platform} adapter yet: export a CSV from the app and use `studio release stats import`")
    refuse_unless_person("release stats pull")
    pub = _pub()
    led = pub.Store().ledger()
    vids = {}
    for k, v in led.items():
        if k.startswith("youtube:") and isinstance(v, dict) and v.get("id"):
            vids[str(v["id"])] = Path(str(v.get("project") or "")).name
    if not vids:
        raise ReleaseError("no YouTube uploads in the publish ledger yet")
    yt = pub.YouTube()
    got = stats.youtube_pull(list(vids), yt.access_token, lambda m, u, h: pub.request(m, u, h), days=a.days)
    rows = []
    for vid, m in got.items():
        proj = vids.get(vid) or "unknown"
        if not stats.NAME_RE.match(proj):
            continue
        rows.append({"project": proj, "platform": "yt", "video_id": vid, **m})
    con = stats.connect(Path(studio.HOME))
    n = stats.upsert(con, rows, "youtube-analytics")
    con.close()
    if _JSON["on"]:
        emit({"ok": True, "pulled": n, "platform": "yt", "db": str(stats.db_path(Path(studio.HOME)))})
    else:
        log(f"pulled {n} video(s) from YouTube Analytics")


def project_attrs(names):
    attrs = {}
    for n in names:
        if not stats.NAME_RE.match(n):
            continue
        pd = Path(studio.PROJECTS) / n
        f = pd / "release" / "release.json"
        feat, dur = None, None
        if f.is_file() and not f.is_symlink():
            try:
                d = json.loads(f.read_text())
                feat = d.get("features") or None
                dur = (d.get("master") or {}).get("duration")
            except (OSError, ValueError, AttributeError):
                feat = None
        if feat is None and pd.is_dir():
            try:
                feat = Project(pd).features()
            except Exception:
                feat = None
        f = feat or {}
        attrs[n] = {"style": f.get("style"), "hook_type": f.get("hook"), "length_bucket": f.get("length"),
                    "duration": dur if isinstance(dur, (int, float)) else None}
    return attrs


def cmd_stats_report(a):
    con = stats.connect(Path(studio.HOME))
    rows = stats.all_rows(con)
    con.close()
    attrs = project_attrs({r["project"] for r in rows})
    for r in rows:   # duration from the release (hold fallback when only average view duration is known)
        if not r.get("duration"):
            r["duration"] = (attrs.get(r["project"]) or {}).get("duration")
    groups = stats.group_stats(rows, ["style", "hook_type", "length_bucket", "platform"], attrs)
    les = stats.lessons(groups)
    md = stats.report_md(groups, les, len(rows))
    rp = Path(studio.HOME) / "publish" / "report.md"
    rp.parent.mkdir(parents=True, exist_ok=True)
    if rp.is_symlink():
        rp.unlink()
    rp.write_text(md)
    if _JSON["on"]:
        emit({"ok": True, "total": len(rows), "groups": groups, "lessons": les, "report": str(rp)})
    else:
        print(md)
        log(f"-> {rp}  (lessons are suggestions only; accept one with `studio learn add`)")


# ----------------------------------------------------------------------------- CLI
def _wrap(fn):
    def run(args):
        _JSON["on"] = bool(getattr(args, "json", False))
        try:
            return fn(args)
        except (ReleaseError, ProjectError, media.MediaError, stats.StatsError) as e:
            if _JSON["on"]:
                emit({"ok": False, "error": str(e)})
                sys.exit(1)
            studio.die(str(e))
    return run


def register(sp):
    r = sp.add_parser("release", help="per-platform release assets, pre-flight checks and stats (nothing is uploaded)")
    rs = r.add_subparsers(dest="rel_cmd", required=True)
    x = rs.add_parser("prepare", help="variants, text, cover, carousel, thread -> <project>/release/")
    x.add_argument("project"); x.add_argument("--platforms", help="comma list of yt,tiktok,ig,fb,x (default all)")
    x.add_argument("--loop-trim", action="store_true", help="Shorts/Reels/TikTok: cut the tail after the last word")
    x.add_argument("--no-video", action="store_true", help="text, cover and carousel only")
    x.add_argument("--llm", choices=["off", "local"], default="off", help="improve captions with the local model")
    x.add_argument("--json", action="store_true"); x.set_defaults(func=_wrap(cmd_prepare))
    x = rs.add_parser("check", help="pre-flight report -> <project>/release/check.md + check.json")
    x.add_argument("project"); x.add_argument("--platforms"); x.add_argument("--json", action="store_true")
    x.set_defaults(func=_wrap(cmd_check))
    s = rs.add_parser("stats", help="import | pull | report")
    ss = s.add_subparsers(dest="stats_cmd", required=True)
    x = ss.add_parser("import", help="CSV export or key=value lines (file, '-' for stdin, or --text)")
    x.add_argument("file", nargs="?"); x.add_argument("--text"); x.add_argument("--project"); x.add_argument("--platform")
    x.add_argument("--video-id"); x.add_argument("--json", action="store_true"); x.set_defaults(func=_wrap(cmd_stats_import))
    x = ss.add_parser("pull", help="read YouTube Analytics for uploaded videos (a person at a terminal only)")
    x.add_argument("--platform", default="yt"); x.add_argument("--days", type=int, default=28)
    x.add_argument("--json", action="store_true"); x.set_defaults(func=_wrap(cmd_stats_pull))
    x = ss.add_parser("report", help="hold / shares / saves / follows by style, hook, length, platform")
    x.add_argument("--json", action="store_true"); x.set_defaults(func=_wrap(cmd_stats_report))

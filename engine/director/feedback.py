"""`studio feedback` and `studio revise`.

feedback: the LLM distills a free-text reaction into concrete reusable lessons (deduplicated against the stored
notes), saves them with `studio learn add`, and if the reaction is about this video, hands a change request to
revise.

revise: the LLM picks the scenes the request touches; only those are rewritten (narration + visual), then
tts (cached per phrase) → preview → make re-render. Works on any project, also ones written by Claude.
"""
import json
import re
import time
from pathlib import Path

from . import catalog as catmod
from . import prefs as prefmod
from . import validate as V
from .llm import LLMError
from .pipeline import Director, prompt, TYPE_NOTES, core_supports_chapters


def _tok(s):
    return set(re.findall(r"[a-z0-9]+", s.lower())) - {"the", "a", "an", "and", "or", "to", "of", "in", "for", "on", "with", "is", "be", "videos", "video"}


def similar(a, b):
    x, y = _tok(a), _tok(b)
    return len(x & y) / max(1, len(x | y))


def load_chapters(pd):
    spec = json.loads((pd / "video.json").read_text())
    dd = pd / "director"
    cf = dd / "video.chapters.json"
    if cf.exists():
        full = json.loads(cf.read_text())
        n_full = sum(len(c["scenes"]) for c in full["chapters"])
        n_spec = len(spec.get("scenes") or []) or sum(len(c.get("scenes", [])) for c in spec.get("chapters", []))
        if n_full == n_spec:
            return {k: v for k, v in full.items() if k != "chapters"}, full["chapters"]
    if spec.get("chapters") and all("scenes" in c for c in spec["chapters"]):
        return {k: v for k, v in spec.items() if k != "chapters"}, spec["chapters"]
    chapters, cur = [], None
    for k, s in enumerate(spec.get("scenes", [])):
        if cur is None or (s.get("chapter") and s.get("chapter") != cur["title"]):
            cur = {"title": s.get("chapter") or spec.get("title", "Video"), "scenes": []}
            chapters.append(cur)
        s.setdefault("id", f"s{k+1}")
        cur["scenes"].append(s)
    return {k: v for k, v in spec.items() if k != "scenes"}, chapters


def project_mode(spec):
    """The project's own mode: spec "mode", then director.mode, then a known preset name, else explainer."""
    for m in (spec.get("mode"), (spec.get("director") or {}).get("mode"), spec.get("preset")):
        if isinstance(m, str) and m.lower() in prefmod.MODES:
            return m.lower()
    return "short" if spec.get("format") == "vertical" else "explainer"


def _director(pd, llm, out, mode):
    d = Director(pd, {"mode": mode, "prompt": "", "sources": []}, llm, out=out)
    d.pack = None
    pf = pd / "sources" / "pack.json"
    rp = pd / "director" / "research_pack.json"
    if pf.exists():
        d.pack = json.loads(pf.read_text())
    elif rp.exists():
        d.pack = json.loads(rp.read_text())
    dig = pd / "director" / "digest.json"
    d.points = json.loads(dig.read_text())["data"] if dig.exists() else []
    pl = pd / "director" / "plan.json"
    d.plan = json.loads(pl.read_text())["data"] if pl.exists() else []
    br = pd / "director" / "brief.json"
    d.brief = json.loads(br.read_text())["data"] if br.exists() else {"title": "", "minutes": 0}
    has_pages = bool(list((pd / "sources" / "pages").glob("*.jpg"))) if (pd / "sources" / "pages").exists() else False
    d.has_pages = has_pages
    d.types = d.cat.allowed(mode, has_pages=has_pages, local=llm.name not in ("claude", "api"))
    return d


def cmd_feedback(pd, text, rating, llm, out=print, revise=True, render=True):
    spec, chapters = load_chapters(pd)
    mode = project_mode(spec)
    existing = prefmod.notes()
    flat_existing = [n for v in existing.values() for n in v]
    sch = {"type": "object", "properties": {
        "lessons": {"type": "array", "maxItems": 4, "items": {"type": "object", "properties": {"note": {"type": "string"},
                                                                                                "scope": {"type": "string", "enum": ["global", "mode", "engine"]}}, "required": ["note", "scope"]}},
        "about_this_video": {"type": "boolean"}, "change_request": {"type": "string"}}, "required": ["lessons", "about_this_video"]}
    secs = sum(V.estimate_seconds(s.get("say", "")) for c in chapters for s in c["scenes"])
    voice = spec.get("voice", {})
    r = llm.ask_json(prompt("system", grounding=""), prompt("feedback", title=spec.get("title"), mode=mode, minutes=round(secs / 60, 1),
                                                         theme=spec.get("theme"), voice=voice.get("voice") if isinstance(voice, dict) else voice,
                                                         rating=f"{rating}/5" if rating else "(none)", feedback=text,
                                                         existing="\n".join(f"- {n}" for n in flat_existing[-60:]) or "(none)"),
                     sch, role="strong", max_tokens=1200, tag="feedback")
    added = []
    for les in r.get("lessons", []):
        note = re.sub(r"^(global|engine|(?:for\s+)?" + mode + r"s?(?:\s+videos?)?)\s*:\s*", "", les["note"].strip(), flags=re.I)
        note = note[:1].upper() + note[1:]
        if not note or any(similar(note, e) > 0.55 for e in flat_existing + added):
            out(f"[director] skip duplicate lesson: {note}")
            continue
        niche = None if les["scope"] == "global" else ("engine" if les["scope"] == "engine" else mode)
        prefmod.learn_add(note, niche)
        added.append(note)
        out(f"[director] learned ({niche or 'global'}): {note}")
    log = pd / "director" / "feedback.jsonl"
    log.parent.mkdir(exist_ok=True)
    with log.open("a") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M"), "rating": rating, "text": text, "lessons": added,
                            "change_request": r.get("change_request")}) + "\n")
    if revise and r.get("about_this_video") and (r.get("change_request") or "").strip():
        out(f"[director] revising this video: {r['change_request']}")
        return cmd_revise(pd, r["change_request"], llm, out=out, render=render)
    return None


def cmd_revise(pd, request, llm, out=print, render=True):
    spec, chapters = load_chapters(pd)
    mode = project_mode(spec)
    d = _director(pd, llm, out, mode)
    d.script = chapters
    d.brief = d.brief or {}
    d.brief.setdefault("title", spec.get("title"))
    flat = [(ci, k, s) for ci, c in enumerate(chapters) for k, s in enumerate(c["scenes"])]
    ids = {s.get("id") or f"c{ci+1}s{k+1}": (ci, k) for ci, k, s in flat}
    for ci, k, s in flat:
        s.setdefault("id", f"c{ci+1}s{k+1}")
    listing = "\n".join(f"{s['id']} | {chapters[ci]['title']} | {s.get('visual', {}).get('type')} | {s.get('say', '')}" for ci, k, s in flat)
    sch = {"type": "object", "properties": {
        "edits": {"type": "array", "maxItems": 40, "items": {"type": "object", "properties": {"id": {"type": "string", "enum": list(ids)},
                                                                                              "action": {"type": "string", "enum": ["rewrite", "delete", "insert_after"]},
                                                                                              "instruction": {"type": "string"}}, "required": ["id", "action", "instruction"]}},
        "settings": {"type": "object", "properties": {"theme": {"type": "string"}, "voice": {"type": "string"}, "speed": {"type": "string"}, "music": {"type": "string"}}}},
        "required": ["edits"]}
    r = d.ask("revise", prompt("revise", request=request, scenes=listing), sch, max_tokens=2500, temperature=0.2)
    st = r.get("settings") or {}
    if st.get("theme") and st["theme"] in d.cat.themes:
        spec["theme"] = st["theme"]
    if st.get("voice") and st["voice"] in d.cat.voices:
        spec.setdefault("voice", {})["voice"] = st["voice"]
    if st.get("speed"):
        try:
            spec.setdefault("voice", {})["speed"] = max(0.85, min(1.25, float(st["speed"])))
        except ValueError:
            pass
    if st.get("music") and st["music"] in ("calm", "focus", "upbeat", "tense", "epic", "wonder", "none"):
        spec.setdefault("music", {})["mood"] = st["music"]
    vr = prompt("visual_rules", menu=d.cat.menu(d.types))
    changed = []
    scene_sch = {"type": "object", "properties": {"say": {"type": "string"}, "visual_type": {"type": "string", "enum": d.types}, "visual_brief": {"type": "string"}},
                 "required": ["say", "visual_type", "visual_brief"]}
    edits = [e for e in r["edits"] if e["id"] in ids]

    def make(e):
        ci, k = ids[e["id"]]
        scs = chapters[ci]["scenes"]
        if e["action"] == "delete":
            return e, None
        base = scs[k]
        before = scs[k - 1]["say"] if k else ""
        after = scs[k + 1]["say"] if k + 1 < len(scs) else ""
        pts = [p["id"] for p in d.points if any(rf.get("page") == p["page"] and rf.get("source") == p["source"] for rf in base.get("refs", []))][:6]
        src = d.source_for(pts) if pts else "(use the surrounding narration and well-established knowledge)"
        try:
            ns = d.ask("revise_scene", prompt("revise_scene", chapter=chapters[ci]["title"], before=before if e["action"] == "rewrite" else base["say"],
                                          say=base["say"] if e["action"] == "rewrite" else "(new scene)", visual=json.dumps(base.get("visual"), ensure_ascii=False)[:1500],
                                          after=after, instruction=e["instruction"], source=src, visual_rules=vr, types=", ".join(d.types)), scene_sch, max_tokens=1500)
        except LLMError as err:
            out(f"[director] revise {e['id']} skipped ({err})")
            return e, None
        say = V.clean_say(ns["say"])
        t = ns["visual_type"]
        sc = {"say": say, "type": t, "brief": ns["visual_brief"], "points": pts, "kind": "explain"}
        if t in ("page", "figure"):
            v = d.page_visual(sc, ci) if pts else V.fallback(say, sc["brief"], chapters[ci]["title"])
        else:
            v = d._visual_single(t if t in d.cat.types else "statement", sc, ci, {}) or V.fallback(say, sc["brief"], chapters[ci]["title"])
        new = {k2: v2 for k2, v2 in base.items() if k2 in ("refs", "transition", "pause", "min")} if e["action"] == "rewrite" else {}
        new.update({"id": base["id"] if e["action"] == "rewrite" else base["id"] + "b", "say": say, "visual": v})
        return e, new

    made = list(d.pool.map(make, edits))
    # apply from the end so indices stay valid
    for e, new in sorted(made, key=lambda x: ids[x[0]["id"]], reverse=True):
        ci, k = ids[e["id"]]
        scs = chapters[ci]["scenes"]
        if e["action"] == "delete":
            if len(scs) > 1:
                scs.pop(k); changed.append(f"deleted {e['id']}")
            continue
        if new is None:
            continue
        if e["action"] == "rewrite":
            scs[k] = new; changed.append(f"rewrote {e['id']}")
        else:
            scs.insert(k + 1, new); changed.append(f"inserted after {e['id']}")
    d.brief = d.brief or {"title": spec.get("title")}
    d.brief.setdefault("title", spec.get("title"))
    d.write_spec(spec, chapters)
    if d.pack or (pd / "out").exists():
        try:
            d.write_sources(chapters)
        except Exception:
            pass
    rec = pd / "director" / "revisions.jsonl"
    with rec.open("a") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M"), "request": request, "changes": changed, "settings": st}) + "\n")
    out(f"[director] revise: {', '.join(changed) or 'no scene changes'}")
    if not render:
        return None
    d.engine("tts", pd, stage="tts")
    d.do_preview()
    d.engine("make", pd, stage="make")
    outs = sorted((pd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime)
    return str(outs[-1]) if outs else None

"""Long-form helpers for the unified studio: chapter text, YouTube chapters, description, chapter-to-short sources."""
import re
from pathlib import Path

from . import core, library

MAX_CH = 400


def _scenes_of(pd, ch):
    if isinstance(ch.get("scenes"), list):
        return ch["scenes"]
    f = ch.get("file")
    if isinstance(f, str) and f:
        try:
            p = core.inside(pd, f)
        except core.PathError:
            return []
        d = core.read_json(p, {}) or {}
        return d.get("scenes") if isinstance(d, dict) and isinstance(d.get("scenes"), list) else (d if isinstance(d, list) else [])
    return []


def chapters(pd, spec):
    """[{n, title, text}] in order (n is 1-based, as `studio make --chapters` counts)."""
    out = []
    chs = spec.get("chapters")
    if isinstance(chs, list) and chs:
        for i, c in enumerate(chs[:MAX_CH], 1):
            if not isinstance(c, dict):
                continue
            say = " ".join(str(s.get("say") or "") for s in _scenes_of(pd, c) if isinstance(s, dict))
            out.append({"n": i, "title": str(c.get("title") or f"Chapter {i}")[:160], "text": re.sub(r"\s+", " ", say).strip()})
        return out
    cur = None
    for s in spec.get("scenes") or []:
        if not isinstance(s, dict):
            continue
        lab = s.get("chapter")
        if lab and (cur is None or lab != cur["title"]):
            cur = {"n": len(out) + 1, "title": str(lab)[:160], "text": ""}
            out.append(cur)
        if cur is not None:
            cur["text"] = (cur["text"] + " " + str(s.get("say") or "")).strip()
    return out


def extras(pd, spec):
    """Things the project page copies: YouTube chapters text and description + sources (files the engine wrote)."""
    res = {"youtube_chapters": None, "description": None, "chapter_n": [], "long": spec.get("format", "landscape") != "vertical"}
    f = pd / "out" / "chapters.txt"
    if f.is_file() and not f.is_symlink():
        res["youtube_chapters"] = f.read_text(errors="replace")[:6000]
    parts = []
    brief = core.read_json(pd / "director" / "brief.json", {}) or {}
    b = brief.get("data") if isinstance(brief.get("data"), dict) else {}
    for k in ("description", "summary", "logline"):
        if isinstance(b.get(k), str):
            parts.append(b[k].strip()); break
    src = pd / "out" / "sources.md"
    if src.is_file() and not src.is_symlink():
        parts.append(src.read_text(errors="replace")[:12000].strip())
    if parts:
        res["description"] = "\n\n".join(parts)
    res["chapter_n"] = [{"n": c["n"], "title": c["title"], "words": len(c["text"].split())} for c in chapters(pd, spec)]
    return res


def chapter_source(pd, spec, n):
    """Write chapter n's narration to a markdown file inside the project; it becomes the short's only source."""
    chs = chapters(pd, spec)
    c = next((x for x in chs if x["n"] == n), None)
    if not c or len(c["text"].split()) < 20:
        raise ValueError("that chapter has no narration to make a short from")
    d = pd / "app-shorts"
    d.mkdir(exist_ok=True)
    f = core.inside(d, f"chapter-{n:02d}.md")
    title = spec.get("title") or pd.name
    f.write_text(f"# {c['title']}\n\nFrom the video “{title}”, chapter {n}.\n\n{c['text']}\n")
    return f, c

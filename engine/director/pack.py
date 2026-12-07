"""Content packs (contract 6): load `<project>/sources/pack.json`, or build one.

Order of preference:
  1. an existing pack.json
  2. INGEST's module (`engine/ext/ingest.py`) if present — called in-process
  3. a minimal stand-in: PyMuPDF text per page (sections from the outline or font-size headings),
     page images at sources/pages/<source>-<page>.jpg; plain .txt/.md files as one section each
"""
import importlib
import json
import re
import shutil
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent


def load(pd):
    f = Path(pd) / "sources" / "pack.json"
    if f.exists():
        return json.loads(f.read_text())
    return None


def words(s):
    return len(re.findall(r"\w+", s or ""))


def ensure(pd, files, log, as_slides=False):
    pd = Path(pd)
    p = load(pd)
    if p and (not files or _same_sources(p, files)):
        return p
    if not files:
        return None
    files = [str(Path(f).expanduser()) for f in files]
    if (ENGINE / "ext" / "ingest.py").exists():
        try:
            if str(ENGINE) not in sys.path:
                sys.path.insert(0, str(ENGINE))
            import argparse
            ing = importlib.import_module("ext.ingest")
            ap = argparse.ArgumentParser(prog="studio")
            ing.register(ap.add_subparsers(dest="cmd"))
            argv = ["ingest", str(pd)] + files + (["--as", "slides"] if as_slides else [])
            a = ap.parse_args(argv)
            log("ingesting sources with the INGEST module…")
            a.func(a)
            p = load(pd)
            if p and p.get("sections"):
                return p
        except SystemExit:
            log("ingest module exited; using the minimal extractor")
        except Exception as e:
            log(f"ingest module failed ({e}); using the minimal extractor")
    return fallback(pd, files, log)


def _same_sources(p, files):
    have = {Path(s.get("path", "")).name for s in p.get("sources", [])}
    return all(Path(f).name in have for f in files)


def fallback(pd, files, log):
    sd = Path(pd) / "sources"
    (sd / "pages").mkdir(parents=True, exist_ok=True)
    pack = {"sources": [], "sections": [], "stats": {"words": 0, "pages": 0, "figures": 0}, "builder": "director-fallback"}
    for n, f in enumerate(files, 1):
        f = Path(f)
        sid = re.sub(r"[^a-z0-9]+", "-", f.stem.lower()).strip("-")[:24] or f"src{n}"
        if f.suffix.lower() == ".pdf":
            _pdf(f, sid, sd, pack, log)
        elif f.suffix.lower() in (".txt", ".md", ".markdown"):
            txt = f.read_text(errors="replace")
            pack["sources"].append({"id": sid, "title": f.stem, "kind": "text", "path": str(f), "pages": 1})
            for i, (title, body) in enumerate(_split_md(txt)):
                pack["sections"].append({"id": f"{sid}-s{i+1}", "source": sid, "title": title or f.stem, "level": 1,
                                         "page_start": 1, "page_end": 1, "text": body, "figures": [], "equations": [], "code": []})
        else:
            log(f"skipping unsupported source {f.name} (the INGEST module handles more formats)")
    pack["stats"]["words"] = sum(words(s["text"]) for s in pack["sections"])
    pack["stats"]["pages"] = sum(s.get("pages", 0) for s in pack["sources"])
    (sd / "pack.json").write_text(json.dumps(pack, indent=1))
    log(f"minimal pack: {len(pack['sections'])} sections, {pack['stats']['words']} words, {pack['stats']['pages']} pages")
    return pack


def _split_md(txt):
    parts = re.split(r"(?m)^#{1,3}\s+(.+)$", txt)
    if len(parts) == 1:
        return [("", txt)]
    out = [("", parts[0])] if parts[0].strip() else []
    for i in range(1, len(parts), 2):
        out.append((parts[i].strip(), parts[i + 1] if i + 1 < len(parts) else ""))
    return out


def _pdf(f, sid, sd, pack, log):
    import fitz
    doc = fitz.open(str(f))
    pack["sources"].append({"id": sid, "title": (doc.metadata or {}).get("title") or f.stem, "kind": "pdf", "path": str(f), "pages": doc.page_count})
    pages = []
    for i, page in enumerate(doc):
        pages.append(f"[page {i+1}]\n" + page.get_text("text"))
        img = sd / "pages" / f"{sid}-{i+1}.jpg"
        if not img.exists():
            pix = page.get_pixmap(dpi=110)
            pix.save(str(img), jpg_quality=82) if hasattr(pix, "save") else None
    # sections: PDF outline when present, else headings by font size, else one per page
    toc = [t for t in doc.get_toc() if t[0] <= 2]
    bounds = []
    if len(toc) >= 2:
        bounds = [(t[1].strip(), max(1, t[2])) for t in toc]
    else:
        bounds = _font_headings(doc)
    if len(bounds) < 2:
        bounds = [(f"Page {i+1}", i + 1) for i in range(doc.page_count)]
    bounds.sort(key=lambda b: b[1])
    # merge into sections of contiguous pages
    for k, (title, p0) in enumerate(bounds):
        p1 = (bounds[k + 1][1] - 1) if k + 1 < len(bounds) else doc.page_count
        p1 = max(p0, p1)
        text = "\n".join(pages[p0 - 1:p1])
        if bounds[k + 1:] and bounds[k + 1][1] == p0:
            # several headings on one page: split that page's text at the next heading
            nxt = bounds[k + 1][0]
            j = text.find(nxt[:30])
            st = text.find(title[:30])
            text = text[max(0, st):j if j > st else None]
        elif _same_page_prev(bounds, k):
            st = text.find(title[:30])
            text = text[max(0, st):]
        pack["sections"].append({"id": f"{sid}-s{k+1}", "source": sid, "title": title[:90], "level": 1,
                                 "page_start": p0, "page_end": p1, "text": text.strip(), "figures": [], "equations": [], "code": []})


def _same_page_prev(bounds, k):
    return k > 0 and bounds[k - 1][1] == bounds[k][1]


def _font_headings(doc):
    """Headings = lines whose font is clearly larger than body text (or bold short lines)."""
    sizes = {}
    lines = []
    for pno, page in enumerate(doc, 1):
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                spans = [s for s in ln["spans"] if s["text"].strip()]
                if not spans:
                    continue
                txt = "".join(s["text"] for s in spans).strip()
                sz = max(s["size"] for s in spans)
                bold = all("Bold" in s.get("font", "") or (s.get("flags", 0) & 16) for s in spans)
                sizes[round(sz)] = sizes.get(round(sz), 0) + len(txt)
                lines.append((pno, txt, sz, bold))
    if not sizes:
        return []
    body = max(sizes, key=sizes.get)
    out = []
    for pno, txt, sz, bold in lines:
        if 3 <= len(txt) <= 80 and (sz >= body * 1.25 or (bold and sz >= body * 1.1)) and not txt.endswith((".", ",")):
            if not out or out[-1][0] != txt:
                out.append((txt, pno))
    return out[:120]


def page_image(pd, source, page):
    p = Path(pd) / "sources" / "pages" / f"{source}-{page}.jpg"
    return p if p.exists() else None


def section_text(sec, limit_words=None):
    t = sec.get("text", "")
    code = {c.get("id"): c for c in sec.get("code") or []}
    tabs = {c.get("id"): c for c in sec.get("tables") or []}
    t = re.sub(r"\[code ([^\]]+)\]", lambda m: ("\n```" + (code[m.group(1)].get("lang") or "") + "\n" + code[m.group(1)].get("text", "") + "\n```\n") if m.group(1) in code else "", t)
    t = re.sub(r"\[table ([^\]]+)\]", lambda m: ("\n" + tabs[m.group(1)].get("markdown", "") + "\n") if m.group(1) in tabs else "", t)
    t = re.sub(r"[ \t]+", " ", t) if "```" not in t else re.sub(r"(?<=\S)[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    if limit_words:
        w = t.split(" ")
        if len(w) > limit_words:
            t = " ".join(w[:limit_words]) + " …"
    return t


def chunks(pack, max_words=1800):
    """Group sections into chunks of ≲max_words for map steps; big sections are split by paragraphs."""
    out, cur, cw = [], [], 0
    for s in pack.get("sections", []):
        txt = section_text(s)
        w = words(txt)
        if w > max_words:
            if cur:
                out.append(cur); cur, cw = [], 0
            paras, buf, bw = re.split(r"\n\s*\n|\n(?=[A-Z•\-\d])", txt), [], 0
            part = 1
            for p in paras:
                pw = words(p)
                if bw + pw > max_words and buf:
                    out.append([dict(s, text="\n".join(buf), title=f"{s['title']} (part {part})")]); part += 1
                    buf, bw = [], 0
                buf.append(p); bw += pw
            if buf:
                out.append([dict(s, text="\n".join(buf), title=f"{s['title']} (part {part})" if part > 1 else s["title"])])
            continue
        if cw + w > max_words and cur:
            out.append(cur); cur, cw = [], 0
        cur.append(dict(s, text=txt)); cw += w
    if cur:
        out.append(cur)
    return out


def copy_page_asset(pd, source, page):
    """Copy a page image into assets/ (used when the runtime has no native `page` visual)."""
    src = page_image(pd, source, page)
    if not src:
        return None
    dst = Path(pd) / "assets" / "pages" / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy(src, dst)
    return f"assets/pages/{src.name}"

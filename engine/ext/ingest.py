"""studio ingest — turn course PDFs, slide decks, papers, docs and URLs into a content pack.

    studio ingest <project> <paths or URLs or arXiv ids…> [--plan] [--minutes N] [--reset] [--force]

Writes <project>/sources/pack.json (contract 6), sources/pack.md (full readable digest with
token estimates), sources/outline.md (compact outline with line offsets into pack.md),
sources/plan.md (video length / chapter sizing), page images sources/pages/<src>-<page>.jpg,
figures sources/figures/, equation crops sources/equations/.

Incremental: every source is hashed; unchanged sources are reused from sources/cache/.
Repeated `ingest` calls accumulate sources into one pack (use --reset to start over).
"""
import hashlib, io, json, os, re, shutil, subprocess, sys, tarfile, gzip, time, warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=FutureWarning)
ENGINE = Path(__file__).resolve().parent.parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

VERSION = 7          # bump to invalidate per-source caches
WPM = 140            # spoken words per minute used for sizing (range 130-150)
PAGE_PX = 1600       # long edge of rendered page images
EXTS = {".pdf": "pdf", ".pptx": "pptx", ".docx": "docx", ".md": "md", ".markdown": "md", ".txt": "txt",
        ".html": "html", ".htm": "html", ".tex": "tex"}
MATH_FONT = re.compile(r"CMMI|CMSY|CMEX|CMBSY|MSAM|MSBM|Math|Symbol|STIX|rsfs|eufm|esint|LMMath|CambriaMath", re.I)
MONO_FONT = re.compile(r"Mono|Courier|Consol|Menlo|Monaco|Code|SFMono|NimbusMon|CMTT|LMMono|Inconsolata|Typewriter|Fira ?Mono|Source ?Code", re.I)
CAPTION = re.compile(r"^\s*(Figure|Fig\.?|Table|Algorithm|Listing)\s*([0-9]+|[A-Z]\.?[0-9]*)[.:]?", re.I)
BULLET = re.compile(r"^\s*([•▶►▸◦‣∙·▪■□●○]\s*|[\-–—*]\s+|\d+[.)]\s+|[a-z][.)]\s+)")
ARXIV_ID = re.compile(r"(?:arxiv[:/ ]|arxiv\.org/(?:abs|pdf|html)/)?((?:\d{4}\.\d{4,5}|[a-z\-]+(?:\.[A-Z]{2})?/\d{7}))(?:v\d+)?(?:\.pdf)?$", re.I)


def _studio():
    try:
        import studio
        return studio
    except Exception:
        return None


def log(*a):
    print("[studio]", *a, flush=True)


def die(msg):
    print("[studio] ERROR:", msg, file=sys.stderr)
    sys.exit(1)


def slug(s, n=28):
    s = re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")
    return (s[:n].rstrip("-") or "src")


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def words(s):
    return len(re.findall(r"\w+", s or ""))


def tokens(s):
    return max(1, round(len(s or "") / 4))


def sha(path_or_bytes):
    h = hashlib.sha1()
    if isinstance(path_or_bytes, (bytes, bytearray)):
        h.update(path_or_bytes)
    else:
        with open(path_or_bytes, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
    return h.hexdigest()


# ============================================================================ unicode -> LaTeX (best effort)
UNI_TEX = {"∧": r"\land ", "∨": r"\lor ", "¬": r"\neg ", "→": r"\to ", "←": r"\leftarrow ", "↔": r"\leftrightarrow ",
           "⇒": r"\Rightarrow ", "⇔": r"\Leftrightarrow ", "⊕": r"\oplus ", "∀": r"\forall ", "∃": r"\exists ",
           "∈": r"\in ", "∉": r"\notin ", "⊆": r"\subseteq ", "⊂": r"\subset ", "∪": r"\cup ", "∩": r"\cap ",
           "∅": r"\emptyset ", "≤": r"\le ", "≥": r"\ge ", "≠": r"\ne ", "≈": r"\approx ", "≡": r"\equiv ",
           "×": r"\times ", "·": r"\cdot ", "÷": r"\div ", "±": r"\pm ", "∞": r"\infty ", "∑": r"\sum ", "Σ": r"\Sigma ",
           "∏": r"\prod ", "∫": r"\int ", "√": r"\sqrt ", "∂": r"\partial ", "∇": r"\nabla ", "α": r"\alpha ",
           "β": r"\beta ", "γ": r"\gamma ", "δ": r"\delta ", "ε": r"\epsilon ", "θ": r"\theta ", "λ": r"\lambda ",
           "μ": r"\mu ", "π": r"\pi ", "σ": r"\sigma ", "τ": r"\tau ", "φ": r"\phi ", "ω": r"\omega ", "Ω": r"\Omega ",
           "Δ": r"\Delta ", "∼": r"\sim ", "−": "-", "∗": "*", "⌊": r"\lfloor ", "⌋": r"\rfloor ", "⌈": r"\lceil ",
           "⌉": r"\rceil ", "…": r"\ldots ", "⋯": r"\cdots ", "√": r"\sqrt "}


def uni_to_latex(s):
    return "".join(UNI_TEX.get(c, c) for c in s).strip()


# ============================================================================ section helpers
def new_section(sid, idx, title, level, page_start=None, page_end=None):
    return {"id": f"{sid}-s{idx:03d}", "source": sid, "title": title.strip()[:200], "level": level,
            "page_start": page_start, "page_end": page_end, "text": "", "figures": [], "equations": [],
            "code": [], "tables": [], "bullets": [], "notes": ""}


def finish_sections(secs):
    out = []
    for s in secs:
        s["text"] = re.sub(r"\n{3,}", "\n\n", s["text"]).strip()
        s["words"] = words(s["text"]) + sum(words(c["text"]) for c in s["code"])
        s["tokens"] = tokens(s["text"]) + sum(tokens(c["text"]) for c in s["code"]) + sum(tokens(t.get("markdown", "")) for t in s["tables"])
        if not s["bullets"]:
            s.pop("bullets")
        if not s["notes"]:
            s.pop("notes")
        out.append(s)
    return out


def guess_lang(code):
    c = code
    if re.search(r"\b(public|private|class|void|static)\b.*[{;]", c) or "System.out" in c:
        return "java"
    if re.search(r"\blet\b.*=|\bfun\b.*->|\bmatch\b.*\bwith\b|;;|\bbegin\b|\bmodule\b", c):
        return "ocaml"
    if re.search(r"^\s*(def|import|from)\s|print\(|self\.", c, re.M):
        return "python"
    if re.search(r"#include|std::|printf\(", c):
        return "c"
    if re.search(r"\bfunction\b|=>|const |console\.", c):
        return "javascript"
    return ""


# ============================================================================ PDF
def _line_from_spans(spans, pno, bbox):
    text = "".join(s["text"] for s in spans)
    if not text.strip():
        return None
    n = sum(len(s["text"].strip()) for s in spans) or 1
    size = max((s["size"] for s in spans if s["text"].strip()), default=0)
    mono = sum(len(s["text"].strip()) for s in spans if (s["flags"] & 8) or MONO_FONT.search(s["font"])) / n
    math = sum(len(s["text"].strip()) for s in spans if MATH_FONT.search(s["font"])) / n
    bold = sum(len(s["text"].strip()) for s in spans if (s["flags"] & 16) or re.search(r"Bold|Black|Heavy|Semibold|Demi|\.B$|-B\b", s["font"])) / n
    frags = [(s["bbox"][0], s["bbox"][1], s["bbox"][2], s["bbox"][3], s["text"]) for s in spans if s["text"]]
    return {"page": pno, "bbox": [round(v, 1) for v in bbox], "text": text.rstrip(), "size": round(size, 1),
            "mono": mono > .8, "math": math, "bold": bold > .8, "color": spans[0].get("color", 0), "frags": frags}


def _assemble(frags):
    """Text from positioned fragments; vertically stacked pieces (fractions) become (num)/(den)."""
    fr = sorted(frags, key=lambda f: f[0])
    cols = []
    for f in fr:
        c = cols[-1] if cols else None
        if c:
            ox = min(c[2], f[2]) - max(c[0], f[0])
            narrow = min(c[2] - c[0], f[2] - f[0])
            vy = min(c[3], f[3]) - max(c[1], f[1])
            if narrow > 0 and ox > .5 * narrow and vy < .3 * min(c[3] - c[1], f[3] - f[1]):   # stacked
                c[4].append(f)
                c[0], c[2] = min(c[0], f[0]), max(c[2], f[2])
                c[1], c[3] = min(c[1], f[1]), max(c[3], f[3])
                continue
        cols.append([f[0], f[1], f[2], f[3], [f]])
    out = ""
    prev_x1 = None
    for c in cols:
        parts = c[4]
        if len(parts) > 1:
            rows = {}
            for f in sorted(parts, key=lambda f: (f[1], f[0])):
                key = next((k for k in rows if abs(k - f[1]) < 2.5), f[1])
                rows.setdefault(key, []).append(f)
            rs = ["".join(x[4] for x in sorted(v, key=lambda f: f[0])).strip() for _, v in sorted(rows.items())]
            t = "/".join(f"({r})" if len(r) > 1 and re.search(r"[+\-−·, ]", r) else r for r in rs if r)
        else:
            t = parts[0][4]
        if prev_x1 is not None and c[0] - prev_x1 > 1.5 and not out.endswith(" ") and not t.startswith(" "):
            out += " "
        out += t
        prev_x1 = c[2]
    return out.rstrip()


def pdf_page_lines(page, pno):
    d = page.get_text("dict", flags=0)
    out = []
    for b in d["blocks"]:
        if b.get("type") != 0:
            continue
        for l in b["lines"]:
            if abs(l["dir"][1]) > .3:   # rotated text (axis labels, watermarks)
                continue
            ln = _line_from_spans(l["spans"], pno, l["bbox"])
            if ln:
                ln["block"] = b["number"]
                out.append(ln)
    # merge fragments on the same baseline (pdfTeX often splits lines into several "lines")
    out.sort(key=lambda l: l["bbox"][3])
    clusters, cur = [], []
    for l in out:
        if cur and l["bbox"][3] - cur[-1]["bbox"][3] > 2.2:
            clusters.append(cur); cur = []
        cur.append(l)
    if cur:
        clusters.append(cur)
    merged = []
    for cl in clusters:
        cl.sort(key=lambda l: l["bbox"][0])
        row = []
        for l in cl:
            m = row[-1] if row else None
            if m and l["bbox"][0] >= m["bbox"][2] - 2 and l["bbox"][0] - m["bbox"][2] < 40 and m["mono"] == l["mono"]:
                gap = " " if l["bbox"][0] - m["bbox"][2] > 1.2 and not m["text"].endswith(" ") else ""
                wa, wb = len(m["text"]), len(l["text"])
                m["text"] += gap + l["text"]
                m["frags"] = m["frags"] + l["frags"]
                m["math"] = (m["math"] * wa + l["math"] * wb) / max(1, wa + wb)
                m["bold"] = m["bold"] and l["bold"]
                m["size"] = max(m["size"], l["size"])
                m["bbox"] = [min(m["bbox"][0], l["bbox"][0]), min(m["bbox"][1], l["bbox"][1]), max(m["bbox"][2], l["bbox"][2]), max(m["bbox"][3], l["bbox"][3])]
            else:
                row.append(l)
        merged += row
    # absorb small fragments (fraction pieces, sub/superscripts) into the line whose band they sit in
    hosts = sorted(merged, key=lambda l: -(l["bbox"][2] - l["bbox"][0]))
    gone = set()
    for f in sorted(merged, key=lambda l: l["bbox"][2] - l["bbox"][0]):
        if id(f) in gone or f["mono"] or (len(f["text"].strip()) > 14 and f["math"] < .5):
            continue
        fy = (f["bbox"][1] + f["bbox"][3]) / 2
        for h in hosts:
            if h is f or id(h) in gone or h["mono"] or (h["bbox"][2] - h["bbox"][0]) <= (f["bbox"][2] - f["bbox"][0]):
                continue
            if h["bbox"][1] - 4.5 <= fy <= h["bbox"][3] + 4.5 and f["bbox"][0] >= h["bbox"][0] - 3 and f["bbox"][2] <= h["bbox"][2] + 25 \
                    and not (abs(h["bbox"][3] - f["bbox"][3]) < 2.2) and f["size"] <= h["size"] + .5:
                wa, wb = len(h["text"]), len(f["text"])
                h["frags"] = h["frags"] + f["frags"]
                h["math"] = (h["math"] * wa + f["math"] * wb) / max(1, wa + wb)
                h["bbox"] = [min(h["bbox"][0], f["bbox"][0]), min(h["bbox"][1], f["bbox"][1]), max(h["bbox"][2], f["bbox"][2]), max(h["bbox"][3], f["bbox"][3])]
                h["text"] = _assemble(h["frags"])
                gone.add(id(f))
                break
    merged = [l for l in merged if id(l) not in gone]
    for l in merged:
        fr = l.pop("frags", None) or []
        if fr and max(f[3] for f in fr) - min(f[3] for f in fr) > 2 and not l["mono"]:
            l["text"] = _assemble(fr)
    # lines that share their band with prose are inline math / fragments, never display equations
    for l in merged:
        h = l["bbox"][3] - l["bbox"][1]
        for o in merged:
            if o is l or o["mono"] or len(o["text"].strip()) < 12 or o["math"] > .4:
                continue
            ov = min(o["bbox"][3], l["bbox"][3]) - max(o["bbox"][1], l["bbox"][1])
            if ov > .4 * h and (o["bbox"][2] < l["bbox"][0] + 2 or o["bbox"][0] > l["bbox"][2] - 2):
                l["inline"] = True
                break
    merged.sort(key=lambda l: (l["bbox"][1], l["bbox"][0]))
    return merged


def ocr_page(page, pno):
    """OCR a page with the macOS Vision framework (ocrmac); falls back to tesseract; returns lines."""
    import pymupdf
    pix = page.get_pixmap(dpi=220)
    png = pix.tobytes("png")
    W, H = page.rect.width, page.rect.height
    lines = []
    try:
        from ocrmac import ocrmac
        from PIL import Image
        img = Image.open(io.BytesIO(png))
        res = ocrmac.OCR(img, recognition_level="accurate", language_preference=["en-US"]).recognize()
        for text, conf, (x, y, w, h) in res:
            x0, y0 = x * W, (1 - y - h) * H
            lines.append({"page": pno, "bbox": [round(x0, 1), round(y0, 1), round(x0 + w * W, 1), round(y0 + h * H, 1)],
                          "text": text, "size": round(h * H * .82, 1), "mono": False, "math": 0, "bold": False, "ocr": round(conf, 2)})
        return lines, "vision"
    except Exception as e:
        err = str(e)
    if shutil.which("tesseract"):
        r = subprocess.run(["tesseract", "stdin", "stdout", "tsv"], input=png, capture_output=True)
        rows = [r_.split("\t") for r_ in r.stdout.decode(errors="ignore").splitlines()[1:]]
        cur = {}
        for row in rows:
            if len(row) < 12 or not row[11].strip():
                continue
            key = (row[2], row[3], row[4])
            x, y, w, h = (float(v) * 72 / 220 for v in row[6:10])
            c = cur.setdefault(key, {"page": pno, "bbox": [x, y, x + w, y + h], "text": "", "size": h * .82, "mono": False, "math": 0, "bold": False, "ocr": 1})
            c["text"] += (" " if c["text"] else "") + row[11]
            c["bbox"] = [min(c["bbox"][0], x), min(c["bbox"][1], y), max(c["bbox"][2], x + w), max(c["bbox"][3], y + h)]
        return list(cur.values()), "tesseract"
    log(f"  OCR unavailable for page {pno} ({err[:120]})")
    return [], None


def strip_running(lines_by_page, H, npages, top_frac=.3):
    """Drop running headers/footers (repeated text in the top/bottom bands) and bare page numbers.
    top_frac: how often a top-band line must repeat to count as a header (slides repeat frame titles)."""
    if npages < 3:
        return
    cnt = {}
    for pl in lines_by_page:
        seen = set()
        for l in pl:
            if l["bbox"][1] < H * .085 or l["bbox"][3] > H * .92:
                k = re.sub(r"\d+", "#", norm(l["text"]))
                if k not in seen:
                    cnt[k] = cnt.get(k, 0) + 1
                    seen.add(k)
    rep = {k for k, v in cnt.items() if v >= max(3, npages * .3)}
    rep_top = {k for k, v in cnt.items() if v >= max(3, npages * top_frac)}
    def drop(l):
        k = re.sub(r"\d+", "#", norm(l["text"]))
        if l["bbox"][3] > H * .92:
            return k in rep or re.fullmatch(r"[\d\s/ivxlc|.\-–]+", l["text"].strip(), re.I)
        if l["bbox"][1] < H * .085:
            return k in rep_top or re.fullmatch(r"[\d\s/|.\-–]+", l["text"].strip())
        return False
    for pl in lines_by_page:
        pl[:] = [l for l in pl if not drop(l)]


def body_size(lines):
    hist = {}
    for l in lines:
        if not l["mono"]:
            hist[l["size"]] = hist.get(l["size"], 0) + len(l["text"])
    return max(hist, key=hist.get) if hist else 10


def _clip_png(page, rect, path, dpi=200):
    import pymupdf
    pix = page.get_pixmap(clip=rect, dpi=dpi)
    if path.suffix == ".jpg":
        pix.save(str(path), jpg_quality=88)
    else:
        pix.save(str(path))
    return pix.width, pix.height


def pct_rect(r, W, H):
    """[x, y, w, h] in % of the page — the `zoom` / `highlights.rect` unit of the runtime's page visual."""
    return [round(100 * r[0] / W, 2), round(100 * r[1] / H, 2), round(100 * (r[2] - r[0]) / W, 2), round(100 * (r[3] - r[1]) / H, 2)]


def find_caption(lines, rect, H):
    """Caption = a 'Figure N'/'Table N' line just below (or above) the rect, plus its continuation lines."""
    best = None
    for i, l in enumerate(lines):
        if not CAPTION.match(l["text"]):
            continue
        dy_below = l["bbox"][1] - rect[3]
        dy_above = rect[1] - l["bbox"][3]
        xo = min(l["bbox"][2], rect[2]) - max(l["bbox"][0], rect[0])
        if xo < -20:
            continue
        d = dy_below if -6 <= dy_below <= 70 else (dy_above + 15 if -6 <= dy_above <= 45 else None)
        if d is None and rect[1] + (rect[3] - rect[1]) * .5 < l["bbox"][1] < rect[3] and xo > 0:
            d = 5      # caption drawn inside the figure's box (bottom half)
        if d is not None and (best is None or d < best[0]):
            best = (d, i)
    if best is None:
        return None, []
    i = best[1]
    used = [i]
    txt = lines[i]["text"].strip()
    for j in range(i + 1, min(i + 8, len(lines))):
        a, b = lines[j - 1], lines[j]
        if b["bbox"][1] - a["bbox"][3] > a["size"] * .9 or CAPTION.match(b["text"]) or abs(b["size"] - a["size"]) > .6:
            break
        txt += " " + b["text"].strip()
        used.append(j)
    return txt, used


def pdf_figures(page, pno, lines, sid, figdir, H, W, skip_xrefs, scanned, tables=()):
    """Raster images + vector drawings -> figure crops. Vector clusters are classified:
    diagram (kept as figure, its labels removed from prose), table (kept as figure, text stays in prose),
    callout (prose box — skipped)."""
    import pymupdf
    cands = []   # (rect, kind)
    parea = W * H
    for info in page.get_image_info(xrefs=True):
        r = pymupdf.Rect(info["bbox"]) & page.rect
        if r.is_empty or r.width < 36 or r.height < 30 or r.get_area() < parea * .012:
            continue
        if info.get("xref") in skip_xrefs or (scanned and r.get_area() > parea * .6):
            continue
        cands.append((r, "image", True))
    trects = [pymupdf.Rect(t["bbox"]) for t in tables]
    try:
        draws = page.get_drawings()
        if len(draws) >= 2:
            for r in page.cluster_drawings(drawings=draws, x_tolerance=6, y_tolerance=6):
                r = r & page.rect
                if r.width < 60 or r.height < 18 or r.get_area() < parea * .012 or r.get_area() > parea * .92:
                    continue
                if any((r & t).get_area() > .5 * r.get_area() for t in trects):
                    continue
                # grow to the text lines it cuts through
                for l in lines:
                    lr = pymupdf.Rect(l["bbox"])
                    if lr.intersects(r) and (lr & r).get_area() > .2 * lr.get_area():
                        r |= lr
                items = [d for d in draws if pymupdf.Rect(d["rect"]).intersects(r)]
                inside = [l for l in lines if pymupdf.Rect(l["bbox"]).intersects(r) and (pymupdf.Rect(l["bbox"]) & r).get_area() > .5 * pymupdf.Rect(l["bbox"]).get_area()]
                ch = sum(len(l["text"]) for l in inside)
                mono = sum(len(l["text"]) for l in inside if l["mono"])
                its = [it for d in items for it in d["items"]]
                hl = sum(1 for it in its if it[0] == "l" and abs(it[1].y - it[2].y) < 1)
                nre = sum(1 for it in its if it[0] in ("re", "qu"))
                curvy = sum(1 for it in its if it[0] == "c")
                diag = sum(1 for it in its if it[0] == "l" and abs(it[1].y - it[2].y) >= 1 and abs(it[1].x - it[2].x) >= 1)
                avg = ch / max(1, len(inside))
                rows = len({round(l["bbox"][1] / 4) for l in inside})
                xb = {}
                for l in inside:
                    xb[round(l["bbox"][0] / 12)] = xb.get(round(l["bbox"][0] / 12), 0) + 1
                cols = sum(1 for v in xb.values() if v >= max(2, rows * .3))
                ri = r + (6, 6, -6, -6)
                inner = sum(1 for d in items if pymupdf.Rect(d["rect"]) in ri and (d["rect"].width > 3 or d["rect"].height > 3))
                if r.height < 40 and rows <= 1:
                    continue                                    # a banner or header bar
                if diag >= 2 or (not ch and len(its) >= 6):
                    kind = "diagram"
                elif ch and mono / ch > .6:
                    continue                                    # shaded code listing
                elif (hl >= 4 or nre >= 4) and rows >= 3 and cols >= 2 and avg < 60:
                    kind = "table"
                elif avg >= 32 or not ch:
                    continue                                    # callout box of prose / empty frame
                elif inner >= 1 and rows >= 2:
                    kind = "diagram"
                else:
                    continue
                cands.append((r, kind, diag >= 2 or curvy > 40 and avg < 20))
    except Exception:
        pass
    # grow pictures to their short text labels (titles/axis labels set as PDF text)
    for ci, c in enumerate(cands):
        r = pymupdf.Rect(c[0])
        for _ in range(2):
            for l in lines:
                lr = pymupdf.Rect(l["bbox"])
                if len(l["text"].strip()) <= 40 and not CAPTION.match(l["text"]) and \
                        lr.x0 > r.x0 - 30 and lr.x1 < r.x1 + 30 and (0 <= r.y0 - lr.y1 < 14 or 0 <= lr.y0 - r.y1 < 8):
                    r |= lr
        cands[ci] = (r, c[1], c[2])
    merged = []
    for r, kind, drop in sorted(cands, key=lambda c: -c[0].get_area()):
        for m in merged:
            vo = min(m[0].y1, r.y1) - max(m[0].y0, r.y0)
            side = vo > .5 * min(m[0].height, r.height) and (0 <= r.x0 - m[0].x1 < W * .2 or 0 <= m[0].x0 - r.x1 < W * .2)
            if (m[0] & r).get_area() > .3 * min(m[0].get_area(), r.get_area()) or side and kind == m[1]:
                m[0] |= r
                m[2] = m[2] or drop
                break
        else:
            merged.append([pymupdf.Rect(r), kind, drop])
    figs, used = [], set()
    for k, (r, kind, drop) in enumerate(sorted(merged, key=lambda m: (m[0].y0, m[0].x0))):
        cap, ul = find_caption(lines, r, H)
        used.update(ul)
        if cap and cap.lower().startswith("table") and kind == "diagram":
            kind = "table"
        fid = f"{sid}-p{pno}-f{k + 1}"
        path = figdir / f"{fid}.jpg"
        _clip_png(page, r + (-4, -4, 4, 4), path)
        inner = [l for l in lines if pymupdf.Rect(l["bbox"]) in r + (-2, -2, 2, 2)]
        f = {"id": fid, "path": f"figures/{path.name}", "page": pno, "caption": cap or "", "kind": kind,
             "rect": pct_rect(r, W, H), "bbox": [round(v, 1) for v in r], "y": r.y0}
        if kind in ("diagram", "image") and inner:
            f["labels"] = " ".join(l["text"].strip() for l in inner)[:600]
            if drop:          # real drawing: its labels would garble the prose
                for l in inner:
                    l["infig"] = True
        figs.append(f)
    return figs, used


def pdf_tables(page, pno, sid, figdir=None):
    out = []
    try:
        if len(page.get_drawings()) < 6:
            return out
        for k, t in enumerate(page.find_tables().tables):
            if t.row_count < 2 or t.col_count < 2:
                continue
            md = t.to_markdown().strip()
            if len(md) < 20:
                continue
            tid = f"{sid}-p{pno}-t{k + 1}"
            ent = {"id": tid, "page": pno, "rows": t.row_count, "cols": t.col_count,
                   "markdown": md, "bbox": [round(v, 1) for v in t.bbox], "y": t.bbox[1],
                   "rect": pct_rect(t.bbox, page.rect.width, page.rect.height)}
            if figdir is not None:
                import pymupdf
                fp = figdir / f"{tid}.jpg"
                _clip_png(page, pymupdf.Rect(t.bbox) + (-4, -4, 4, 4), fp)
                ent["image"] = f"figures/{fp.name}"
            out.append(ent)
    except Exception:
        pass
    return out


def render_pages(pdf, sid, pagedir, npages, page_px=PAGE_PX, workers=None):
    """Render page JPEGs in parallel subprocesses (skips pages already rendered)."""
    todo = [p for p in range(1, npages + 1) if not (pagedir / f"{sid}-{p}.jpg").exists()]
    if not todo:
        return
    workers = workers or max(1, min(8, (os.cpu_count() or 4) // 2, len(todo) // 8 + 1))
    chunks = [todo[i::workers] for i in range(workers)]
    procs = [subprocess.Popen([sys.executable, "-I", "-W", "ignore", __file__, "_render_pages", str(pdf), sid, str(pagedir),
                               str(page_px), ",".join(map(str, c))]) for c in chunks if c]
    for p in procs:
        p.wait()


def _render_pages_worker(pdf, sid, pagedir, page_px, pages):
    import pymupdf
    doc = pymupdf.open(pdf)
    for p in pages:
        pg = doc[p - 1]
        z = page_px / max(pg.rect.width, pg.rect.height)
        pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
        pix.save(str(Path(pagedir) / f"{sid}-{p}.jpg"), jpg_quality=84)


def classify_equation(l, W):
    t = l["text"].strip()
    if l["mono"] or len(t) < 2 or l.get("inline"):
        return False
    if l["math"] >= .5 and len(t) < 160:
        return True
    cx = (l["bbox"][0] + l["bbox"][2]) / 2
    centered = abs(cx - W / 2) < W * .08 and (l["bbox"][2] - l["bbox"][0]) < W * .6
    mathy = len(re.findall(r"[=≤≥≠≈∑∏∫√∂∇±×·→↔⇒∀∃∈⊆∪∩¬∧∨⊕αβγδεθλμπσφω^_]", t))
    return l["math"] >= .25 and centered and mathy >= 1 or (centered and mathy >= 3 and len(t) < 100 and not re.search(r"[a-z]{6,} [a-z]{4,}", t))


def extract_pdf(path, sid, sdir, opts):
    import pymupdf
    doc = pymupdf.open(path)
    n = doc.page_count
    figdir, eqdir, pagedir = sdir / "figures", sdir / "equations", sdir / "pages"
    for d in (figdir, eqdir, pagedir):
        d.mkdir(parents=True, exist_ok=True)
    W, H = doc[0].rect.width, doc[0].rect.height
    toc = [t for t in doc.get_toc(simple=True) if t[2] >= 1]
    mode = opts.get("as") or ("slides" if W > H * 1.15 and len(toc) < n * .5 else "doc")
    title = (doc.metadata or {}).get("title") or ""
    log(f"  {Path(path).name}: {n} pages, mode={mode}, outline={len(toc)} entries")
    if not opts.get("no_pages"):
        render_pages(path, sid, pagedir, n, opts.get("page_px", PAGE_PX))

    # ---- pass 1: lines, OCR, figures, tables per page
    pages, ocr_pages, ocr_engine = [], [], None
    img_count = {}
    for pg in doc:
        for info in pg.get_images():
            img_count[info[0]] = img_count.get(info[0], 0) + 1
    skip_xrefs = {x for x, c in img_count.items() if n >= 4 and c >= max(3, n * .3)}   # logos/backgrounds
    for pno in range(1, n + 1):
        page = doc[pno - 1]
        lines = pdf_page_lines(page, pno)
        chars = sum(len(l["text"].strip()) for l in lines)
        scanned = False
        if chars < 25 and opts.get("ocr", "auto") != "off":
            imgs = page.get_image_info()
            cover = sum((pymupdf.Rect(i["bbox"]) & page.rect).get_area() for i in imgs) / (W * H)
            if cover > .3 or opts.get("ocr") == "on" or len(page.get_drawings()) > 20:
                ol, eng = ocr_page(page, pno)
                if ol:
                    lines, scanned, ocr_engine = ol, True, eng
                    ocr_pages.append(pno)
        pages.append({"lines": lines, "scanned": scanned})
    strip_running([p["lines"] for p in pages], H, n, .3 if mode == "doc" else .75)
    if ocr_pages:
        log(f"  OCR ({ocr_engine}) on {len(ocr_pages)} scanned page(s): {ocr_pages[:12]}{'…' if len(ocr_pages) > 12 else ''}")
    for pno, p in enumerate(pages, 1):
        page = doc[pno - 1]
        tabs = [] if p["scanned"] else pdf_tables(page, pno, sid, figdir)
        figs, used = pdf_figures(page, pno, p["lines"], sid, figdir, H, W, skip_xrefs, p["scanned"], tabs)
        lines = []
        for i, l in enumerate(p["lines"]):
            if i in used:
                continue
            lr = pymupdf.Rect(l["bbox"])
            if any(lr.intersects(pymupdf.Rect(t["bbox"])) and (lr & pymupdf.Rect(t["bbox"])).get_area() > .5 * lr.get_area() for t in tabs):
                continue
            lines.append(l)
        p["lines"], p["figs"], p["tabs"] = lines, figs, tabs

    if mode == "slides":
        secs = _pdf_slides(doc, pages, sid, W, H, eqdir)
    else:
        secs = _pdf_doc(doc, pages, sid, toc, W, H, eqdir)
    return {"title": title, "pages": n, "mode": mode, "ocr_pages": ocr_pages, "ocr_engine": ocr_engine}, secs


def _eq_entry(doc, ls, sid, k, eqdir):
    import pymupdf
    eid = f"{sid}-e{k}"
    path = eqdir / f"{eid}.png"
    r = pymupdf.Rect(ls[0]["bbox"])
    for x in ls[1:]:
        r |= pymupdf.Rect(x["bbox"])
    l = {"page": ls[0]["page"], "text": " ".join(x["text"].strip() for x in sorted(ls, key=lambda x: (round(x["bbox"][1] / 3), x["bbox"][0])))}
    try:   # grow to every span in the equation's band (big operators, limits, fraction pieces)
        pg = doc[ls[0]["page"] - 1]
        band = pymupdf.Rect(0, r.y0 - 2, pg.rect.width, r.y1 + 2)
        for b in pg.get_text("dict", clip=band)["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    sr = pymupdf.Rect(sp["bbox"])
                    if sp["text"].strip() and (sr.y0 + sr.y1) / 2 > band.y0 and (sr.y0 + sr.y1) / 2 < band.y1:
                        r |= sr
        for dr in pg.get_drawings():   # fraction bars, radicals
            dr_r = pymupdf.Rect(dr["rect"])
            if dr_r.height < 2 and band.y0 <= dr_r.y0 <= band.y1 and dr_r.width < pg.rect.width * .6 and dr.get("fill") is not None or False:
                r |= dr_r
    except Exception:
        pass
    r = r + (-4, -3, 4, 3)
    if True:
        try:
            _clip_png(doc[l["page"] - 1], r, path, dpi=250)
        except Exception:
            path = None
    t = l["text"].strip()
    num = re.search(r"\((\d+(\.\d+)?)\)\s*$", t)
    pr = doc[l["page"] - 1].rect
    return {"id": eid, "page": l["page"], "text": t, "latex": uni_to_latex(re.sub(r"\(\d+(\.\d+)?\)\s*$", "", t)),
            "rect": pct_rect(r, pr.width, pr.height),
            "latex_exact": False, "number": num.group(1) if num else None,
            "image": f"equations/{path.name}" if path else None}


class _Builder:
    """Accumulates lines into a section: paragraphs, code blocks, equations, bullets."""

    def __init__(self, doc, sid, W, eqdir, counters):
        self.doc, self.sid, self.W, self.eqdir, self.c = doc, sid, W, eqdir, counters
        self.para, self.code, self.eq, self.prev = [], [], [], None

    def flush(self, sec):
        if self.eq:
            self.c["eq"] += 1
            e = _eq_entry(self.doc, self.eq, self.sid, self.c["eq"], self.eqdir)
            sec["equations"].append(e)
            sec["text"] += f"[equation {e['id']}: {e['text']}]\n\n"
            self.eq = []
        if self.para:
            txt = ""
            for l in self.para:
                t = l["text"].strip()
                if not txt:
                    txt = t
                elif BULLET.match(t):
                    txt += "\n" + t
                elif txt.endswith("-") and t[:1].islower():
                    txt = txt[:-1] + t
                else:
                    txt += " " + t
            sec["text"] += txt + "\n\n"
            self.para = []
        if self.code:
            base = min(l["bbox"][0] for l in self.code)
            cw = max(3.5, min((l["bbox"][2] - l["bbox"][0]) / max(1, len(l["text"])) for l in self.code))
            txt = "\n".join(" " * int(round((l["bbox"][0] - base) / cw)) + l["text"].rstrip() for l in self.code)
            self.c["code"] += 1
            cid = f"{self.sid}-c{self.c['code']}"
            sec["code"].append({"id": cid, "page": self.code[0]["page"], "lang": guess_lang(txt), "text": txt})
            sec["text"] += f"[code {cid}]\n\n"
            self.code = []

    def add(self, sec, l):
        p = self.prev
        if l.get("infig"):
            return
        if self.eq:
            e = self.eq
            y0, y1 = min(x["bbox"][1] for x in e), max(x["bbox"][3] for x in e)
            sz = max(x["size"] for x in e)
            near = l["page"] == e[-1]["page"] and l["bbox"][1] - y1 < sz * .9 and l["bbox"][3] > y0 - sz * .9
            prose = len(l["text"].strip()) > 25 and l["math"] < .2 and re.search(r"[a-z]{4,} [a-z]{3,}", l["text"])
            if near and not l["mono"] and not prose and (l["math"] > .2 or l["size"] < sz * .85 or len(l["text"].strip()) <= 3 or classify_equation(l, self.W)):
                e.append(l); self.prev = l
                return
            self.flush(sec)
        if l["mono"]:
            if self.para:
                self.flush(sec)
            if self.code and (l["bbox"][1] - self.code[-1]["bbox"][3] > l["size"] * 2.2 or l["page"] != self.code[-1]["page"] and False):
                self.flush(sec)
            self.code.append(l)
        elif classify_equation(l, self.W):
            self.flush(sec)
            self.eq.append(l)
        else:
            if self.code:
                self.flush(sec)
            if self.para and p and (l["page"] != p["page"] and False or BULLET.match(l["text"]) and not self.para[-1]["text"].rstrip().endswith("-")
                                    or (l["page"] == p["page"] and l["bbox"][1] - p["bbox"][3] > max(l["size"], p["size"]) * .75)
                                    or abs(l["size"] - p["size"]) > 1.2):
                self.flush(sec)
            self.para.append(l)
        self.prev = l


def _attach_page_assets(sec, pages, p0, p1, y0=None, y1=None, first=True):
    for pno in range(p0, p1 + 1):
        pg = pages[pno - 1]
        for f in list(pg["figs"]):
            if pno == p0 and y0 is not None and f["y"] < y0 - 20 and not first:
                continue
            if pno == p1 and y1 is not None and f["y"] >= y1:
                continue
            ff = {k: v for k, v in f.items() if k not in ("y", "bbox")}
            sec["figures"].append(ff)
            pg["figs"].remove(f)
        for t in list(pg["tabs"]):
            if pno == p1 and y1 is not None and t["y"] >= y1:
                continue
            sec["tables"].append({k: v for k, v in t.items() if k not in ("y", "bbox")})
            sec["text"] += f"[table {t['id']}]\n\n"
            pg["tabs"].remove(t)


def _pdf_doc(doc, pages, sid, toc, W, H, eqdir):
    all_lines = [l for p in pages for l in p["lines"]]
    body = body_size(all_lines)
    heads = {}  # line id -> (level, title)
    if len(toc) >= 3:
        for lvl, ttl, pno in toc:
            cand = [l for l in pages[pno - 1]["lines"]] if pno <= len(pages) else []
            nt = norm(re.sub(r"^\s*((?i:chapter|section|part|appendix)\s+)?([\dIVX]+|[A-Z])(\.\d+)*\.?\s+", "", ttl))
            hit, best = None, -1
            for i, l in enumerate(cand):
                nl = norm(re.sub(r"^\s*((?i:chapter|section|part|appendix)\s+)?([\dIVX]+|[A-Z])(\.\d+)*\.?\s+", "", l["text"]))
                if not nl or id(l) in heads or l.get("infig"):
                    continue
                if (nl == nt or (len(nl) >= 6 and nt.startswith(nl)) or (len(nt) >= 6 and nl.startswith(nt))) and l["size"] >= body - .5:
                    score = (2 if re.match(r"^\s*(\d+(\.\d+)*|[A-Z]|(?i:chapter|section|appendix)\b)", l["text"]) else 0) + \
                        (1 if l["bold"] else 0) + (1 if l["size"] > body + .4 else 0) + (1 if nl == nt else 0) - (2 if l.get("inline") else 0)
                    if score > best:
                        hit, best, hi = l, score, i
            if hit is not None:   # absorb continuation lines of a wrapped heading
                nl = norm(re.sub(r"^\s*((?i:chapter|section|part|appendix)\s+)?([\dIVX]+|[A-Z])(\.\d+)*\.?\s+", "", hit["text"]))
                j = hi + 1
                while j < len(cand) and len(nl) < len(nt) and nt.startswith(norm(nl + " " + cand[j]["text"])[:len(nt)]) and abs(cand[j]["size"] - hit["size"]) < .6:
                    cand[j]["skip"] = True
                    nl = norm(nl + " " + cand[j]["text"])
                    j += 1
            if hit is None:   # heading not found as text: anchor at top of its page
                hit = {"page": pno, "bbox": [0, -1, 0, -1], "text": ttl, "size": body, "mono": False, "math": 0, "bold": True, "virtual": True}
                pages[pno - 1]["lines"].insert(0, hit)
            heads[id(hit)] = (lvl, ttl)
    else:
        sizes = {}
        for l in all_lines:
            if l["size"] >= body * 1.12 and not l["mono"] and 2 <= len(l["text"].strip()) <= 150 and re.search(r"[A-Za-z]{2}", l["text"]) and l["math"] < .3:
                sizes.setdefault(round(l["size"] * 2) / 2, []).append(l)
        total = len(all_lines) or 1
        levels = sorted((s for s, ls in sizes.items() if len(ls) < total * .25), reverse=True)[:4]
        # body-size bold numbered lines ("3.2 Results", "Lemma") become the deepest level
        bold_num = [l for l in all_lines if l["bold"] and abs(l["size"] - body) < .6 and len(l["text"]) < 90 and
                    re.match(r"^\s*(\d+(\.\d+)*\.?|[A-Z]\.)\s+[A-Z]", l["text"])]
        for s in levels:
            for l in sizes[s]:
                heads[id(l)] = (levels.index(s) + 1, l["text"].strip())
        deep = len(levels) + 1
        for l in bold_num:
            if id(l) not in heads and len(bold_num) < total * .1:
                heads[id(l)] = (deep, l["text"].strip())
        # numbered headings: depth from numbering "2.3.1" overrides size rank when sizes are ambiguous
        # merge wrapped multi-line headings
        for p in pages:
            ls = p["lines"]
            for i in range(1, len(ls)):
                a, b = ls[i - 1], ls[i]
                if id(a) in heads and id(b) in heads and heads[id(a)][0] == heads[id(b)][0] and b["bbox"][1] - a["bbox"][3] < a["size"] * .8 and not a.get("skip"):
                    heads[id(a)] = (heads[id(a)][0], heads[id(a)][1] + " " + b["text"].strip())
                    b["skip"] = True
        if heads:  # re-level so the shallowest used level is 1
            m = min(v[0] for v in heads.values())
            heads = {k: (v[0] - m + 1, v[1]) for k, v in heads.items()}

    # numbered study items ("Problem 22.", "Exercise 3", "Theorem 2.1") become the deepest level
    deep = max([v[0] for v in heads.values()] or [0]) + 1
    for l in all_lines:
        if id(l) not in heads and not l.get("skip") and len(l["text"]) < 120 and (l["bold"] or l["size"] > body + .4) and \
                re.match(r"^\s*(Problem|Exercise|Question|Q|Example|Theorem|Lemma|Definition|Claim|Proposition|Corollary|Practice Problem|Part)\s*\d+[\w.]*[.:)]?(\s|$)", l["text"]):
            heads[id(l)] = (deep, l["text"].strip())

    secs, counters = [], {"code": 0, "eq": 0}
    sec = new_section(sid, 0, "Front matter" if heads else (doc.metadata or {}).get("title") or "Document", 1, 1, 1)
    bld = _Builder(doc, sid, W, eqdir, counters)
    cur_start = (1, -1)
    for pno, p in enumerate(pages, 1):
        for l in p["lines"]:
            if l.get("skip"):
                continue
            if id(l) in heads:
                bld.flush(sec)
                sec["page_end"] = pno if l["bbox"][1] > H * .12 else max(sec["page_start"], pno - 1)
                _attach_page_assets(sec, pages, sec["page_start"], pno, cur_start[1], l["bbox"][1])
                secs.append(sec)
                lvl, ttl = heads[id(l)]
                sec = new_section(sid, len(secs), ttl, lvl, pno, pno)
                cur_start = (pno, l["bbox"][1])
                continue
            bld.add(sec, l)
    bld.flush(sec)
    sec["page_end"] = len(pages)
    _attach_page_assets(sec, pages, sec["page_start"], len(pages), cur_start[1], None)
    secs.append(sec)
    secs = [s for s in secs if s["text"].strip() or s["figures"] or s["level"] <= 2 or s is secs[0] and s["text"].strip()]
    if secs and secs[0]["title"] == "Front matter" and not secs[0]["text"].strip() and not secs[0]["figures"]:
        secs = secs[1:]
    for i, s in enumerate(secs):
        s["id"] = f"{sid}-s{i:03d}"
    return secs


def _pdf_slides(doc, pages, sid, W, H, eqdir):
    secs, counters = [], {"code": 0, "eq": 0}
    for pno, p in enumerate(pages, 1):
        ls = [l for l in p["lines"] if not l.get("skip")]
        top = [l for l in ls if l["bbox"][1] < H * .3 and not l["mono"]]
        title = ""
        if top:
            big = max(l["size"] for l in top)
            tl = [l for l in top if l["size"] >= big - .6]
            title = " ".join(l["text"].strip() for l in tl)
            ls = [l for l in ls if l not in tl]
        sec = new_section(sid, pno, title or f"Slide {pno}", 1, pno, pno)
        bld = _Builder(doc, sid, W, eqdir, counters)
        x0 = min((l["bbox"][0] for l in ls), default=0)
        for l in ls:
            t = l["text"].strip()
            if BULLET.match(t) or (l["bbox"][0] - x0 < 30 and not l["mono"] and len(t) > 3):
                pass
            bld.add(sec, l)
        bld.flush(sec)
        for para in sec["text"].split("\n\n"):
            for b in para.split("\n"):
                b = BULLET.sub("", b).strip()
                if b and not b.startswith("[") and len(b) < 400:
                    sec["bullets"].append(b)
        _attach_page_assets(sec, pages, pno, pno)
        secs.append(sec)
    # merge incremental builds (beamer overlays / animation steps): same title, text grows
    out = []
    for s in secs:
        prev = out[-1] if out else None
        strip = lambda t: norm(re.sub(r"\[(table|code|equation) [^\]]*\]", "", t))
        a, b = strip(prev["text"]) if prev else "", strip(s["text"])
        if prev and prev["title"] == s["title"] and (b.startswith(a[:max(1, len(a) - 2)]) and a or not a and not b and prev["tables"] and s["tables"]):
            s["page_start"] = prev["page_start"]
            s["figures"] = (s["figures"] or prev["figures"])
            s["builds"] = prev.get("builds", 1) + 1
            out[-1] = s
        else:
            out.append(s)
    for i, s in enumerate(out):
        s["id"] = f"{sid}-s{i:03d}"
    return out


# ============================================================================ LaTeX source (arXiv)
def _tex_arg(s, i):
    """Return (content, end) of the {...} group starting at/after index i."""
    while i < len(s) and s[i] in " \t\n*":
        i += 1
    if i < len(s) and s[i] == "[":
        d = 1; i += 1
        while i < len(s) and d:
            d += {"[": 1, "]": -1}.get(s[i], 0); i += 1
        while i < len(s) and s[i] in " \t\n":
            i += 1
    if i >= len(s) or s[i] != "{":
        return "", i
    d, j = 0, i
    while j < len(s):
        if s[j] == "\\":
            j += 2; continue
        if s[j] == "{":
            d += 1
        elif s[j] == "}":
            d -= 1
            if d == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def tex_load(main, root, depth=0):
    root = root.resolve()
    try:
        s = main.read_text(errors="ignore")
    except Exception:
        return ""
    s = re.sub(r"(?<!\\)%.*", "", s)
    if depth > 6:
        return s
    def inc(m):
        name = m.group(2).strip()
        p = (main.parent / name)
        if not p.suffix:
            p = p.with_suffix(".tex")
        p = p.resolve()
        if root not in p.parents and p != root or not p.exists():
            p2 = (root / name).with_suffix(".tex").resolve() if not Path(name).suffix else (root / name).resolve()
            if root not in p2.parents or not p2.exists():
                return ""
            p = p2
        return tex_load(p, root, depth + 1)
    return re.sub(r"\\(input|include)\s*\{([^}]+)\}", inc, s)


def tex_plain(s):
    s = re.sub(r"\\(cite|citep|citet|ref|eqref|label|footnote|url)\*?(\[[^\]]*\])?\{[^}]*\}", lambda m: "" if m.group(1) in ("label", "footnote") else "[ref]" if "ref" in m.group(1) else "", s)
    s = re.sub(r"\\(textbf|textit|emph|texttt|textsc|mathrm|text|underline)\{([^{}]*)\}", r"\2", s)
    s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", s)
    s = s.replace("{", "").replace("}", "").replace("~", " ")
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", s)).strip()


def tex_macros(pre):
    r"""Collect simple user macros: \newcommand{\x}[n]{body}, \newcommand\x{body}, \def\x{body}."""
    out = {}
    for m in re.finditer(r"\\(?:re)?newcommand\*?\s*\{?\\([A-Za-z]+)\}?\s*(?:\[(\d)\])?\s*(?=\{)", pre):
        body, _ = _tex_arg(pre, m.end())
        out[m.group(1)] = (int(m.group(2) or 0), body)
    for m in re.finditer(r"\\def\s*\\([A-Za-z]+)\s*(?=\{)", pre):
        body, _ = _tex_arg(pre, m.end())
        out.setdefault(m.group(1), (0, body))
    return out


def expand_macros(s, macros, rounds=4):
    for _ in range(rounds):
        changed = False
        def sub(m):
            nonlocal changed
            name = m.group(1)
            if name not in macros:
                return m.group(0)
            n, body = macros[name]
            if n == 0:
                changed = True
                return "{" + body + "}" if len(body) > 1 else body
            return m.group(0)
        s2 = re.sub(r"\\([A-Za-z]+)(?![A-Za-z])", sub, s)
        # macros with arguments: \name{a}{b}
        for name, (n, body) in macros.items():
            if n == 0:
                continue
            i = 0
            while True:
                m = re.compile(r"\\" + name + r"(?![A-Za-z])").search(s2, i)
                if not m:
                    break
                args, j = [], m.end()
                for _k in range(n):
                    a, j2 = _tex_arg(s2, j)
                    if j2 == j:
                        break
                    args.append(a); j = j2
                if len(args) != n:
                    i = m.end(); continue
                rep = body
                for k, a in enumerate(args, 1):
                    rep = rep.replace(f"#{k}", a)
                s2 = s2[:m.start()] + "{" + rep + "}" + s2[j:]
                i = m.start() + len(rep) + 2
                changed = True
        s = s2
        if not changed:
            break
    return s


EQ_ENVS = r"equation\*?|align\*?|gather\*?|multline\*?|eqnarray\*?|displaymath|flalign\*?"


def parse_tex(src_dir):
    src_dir = Path(src_dir)
    mains = [p for p in src_dir.rglob("*.tex") if re.search(r"\\documentclass", p.read_text(errors="ignore")[:20000])]
    if not mains:
        return None
    main = max(mains, key=lambda p: p.stat().st_size)
    s = tex_load(main, src_dir)
    m = re.search(r"\\begin\{document\}", s)
    pre, s = (s[:m.start()], s[m.end():]) if m else ("", s)
    tm = re.search(r"\\title", pre + s)
    title = tex_plain(_tex_arg(pre + s, tm.end())[0]) if tm else ""
    # user macros (\newcommand{\x}{...}) so equations can be rendered standalone
    macros = tex_macros(pre)
    secs = [{"title": "Abstract", "level": 1, "body": "", "equations": [], "figures": []}]
    am = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", s, re.S)
    if am:
        secs[0]["body"] = am.group(1)
        s = s[:am.start()] + s[am.end():]
    pos = 0
    for mm in re.finditer(r"\\(part|chapter|section|subsection|subsubsection|paragraph)\*?(?=[\s\[{])", s):
        if mm.start() < pos:
            continue
        secs[-1]["body"] += s[pos:mm.start()]
        ttl, end = _tex_arg(s, mm.end())
        lvl = {"part": 1, "chapter": 1, "section": 1, "subsection": 2, "subsubsection": 3, "paragraph": 4}[mm.group(1)]
        secs.append({"title": tex_plain(ttl), "level": lvl, "body": "", "equations": [], "figures": []})
        pos = end
    secs[-1]["body"] += s[pos:]
    for sec in secs:
        b = sec["body"]
        for em in re.finditer(r"\\begin\{(" + EQ_ENVS + r")\}(.*?)\\end\{\1\}|\\\[(.*?)\\\]|\$\$(.*?)\$\$", b, re.S):
            body = (em.group(2) or em.group(3) or em.group(4) or "").strip()
            lab = re.search(r"\\label\{([^}]*)\}", body)
            body = re.sub(r"\\label\{[^}]*\}|\\nonumber|\\notag", "", body).strip()
            env = (em.group(1) or "").rstrip("*")
            if env in ("align", "eqnarray", "flalign") or "\\\\" in body:
                body = "\\begin{aligned}" + body.replace("&=", "&=") + "\\end{aligned}" if env != "gather" else body
            if body:
                ex = expand_macros(body, macros) if macros else body
                sec["equations"].append({"latex": ex, "label": lab.group(1) if lab else None, **({"latex_raw": body} if ex != body else {})})
        for fm in re.finditer(r"\\begin\{(figure|table)\*?\}(.*?)\\end\{\1\*?\}", b, re.S):
            cm = re.search(r"\\caption", fm.group(2))
            cap = tex_plain(_tex_arg(fm.group(2), cm.end())[0]) if cm else ""
            gfx = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", fm.group(2))
            sec["figures"].append({"kind": fm.group(1), "caption": cap, "files": gfx})
        txt = re.sub(r"\\begin\{(" + EQ_ENVS + r")\}.*?\\end\{\1\}|\\\[.*?\\\]", " [equation] ", b, flags=re.S)
        txt = re.sub(r"\\begin\{(figure|table)\*?\}.*?\\end\{\1\*?\}", " ", txt, flags=re.S)
        sec["text"] = tex_plain(txt)
        del sec["body"]
    return {"title": title, "main": str(main.relative_to(src_dir)), "sections": secs}


def merge_tex(secs, tex):
    """Put exact LaTeX equations and captions from the source into the matching PDF sections."""
    if not tex:
        return 0
    def key(t):
        return norm(re.sub(r"^\s*(\d+(\.\d+)*|[A-Z])\.?\s+", "", t))
    idx = {key(s["title"]): s for s in secs}
    last, hits = None, 0
    for ts in tex["sections"]:
        k = key(ts["title"])
        target = idx.get(k) or next((s for kk, s in idx.items() if k and (kk.startswith(k) or k.startswith(kk)) and min(len(k), len(kk)) > 5), None)
        target = target or last or (secs[0] if secs else None)
        if not target:
            continue
        last = target
        if not ts["equations"]:
            continue
        hits += 1
        pdf_eqs = [e for e in target["equations"] if not e.get("latex_exact")]
        new = []
        for i, e in enumerate(ts["equations"]):
            ent = {"id": f"{target['id']}-x{len([q for q in target['equations'] if q.get('latex_exact')]) + i + 1}",
                   "latex": e["latex"], "latex_exact": True, "label": e["label"], "page": target["page_start"]}
            if len(pdf_eqs) == len(ts["equations"]):
                ent.update({"page": pdf_eqs[i]["page"], "image": pdf_eqs[i].get("image"), "text": pdf_eqs[i]["text"], "number": pdf_eqs[i].get("number")})
            new.append(ent)
        target["equations"] = [e for e in target["equations"] if e.get("latex_exact")] + new
        # captions: fill empty PDF figure captions in order
        caps = [f["caption"] for f in ts["figures"] if f["caption"]]
        for f in target["figures"]:
            if not f.get("caption") and caps:
                f["caption"] = caps.pop(0)
    return hits


# ============================================================================ other formats
def extract_pptx(path, sid, sdir, opts):
    from pptx import Presentation
    from pptx.util import Emu
    prs = Presentation(path)
    figdir = sdir / "figures"; figdir.mkdir(parents=True, exist_ok=True)
    secs = []
    for i, slide in enumerate(prs.slides, 1):
        title = ""
        if slide.shapes.title is not None and slide.shapes.title.has_text_frame:
            title = slide.shapes.title.text_frame.text.strip()
        sec = new_section(sid, i, title or f"Slide {i}", 1, i, i)
        fk = 0
        def walk(shapes):
            nonlocal fk
            for sh in shapes:
                if sh.shape_type == 6 and hasattr(sh, "shapes"):   # group
                    walk(sh.shapes); continue
                if slide.shapes.title is not None and sh.shape_id == slide.shapes.title.shape_id:
                    continue
                if sh.has_text_frame:
                    for para in sh.text_frame.paragraphs:
                        t = "".join(r.text for r in para.runs).strip()
                        if t:
                            mono = all(MONO_FONT.search(r.font.name or "") for r in para.runs if r.text.strip())
                            if mono:
                                sec["code"].append({"id": f"{sid}-c{i}-{len(sec['code']) + 1}", "page": i, "lang": guess_lang(t), "text": t})
                            else:
                                sec["bullets"].append(("  " * para.level) + t)
                                sec["text"] += ("  " * para.level) + "- " + t + "\n"
                if getattr(sh, "has_table", False) and sh.has_table:
                    rows = [[c.text.strip().replace("|", "/") for c in r.cells] for r in sh.table.rows]
                    if rows:
                        md = "| " + " | ".join(rows[0]) + " |\n|" + "---|" * len(rows[0]) + "\n" + "\n".join("| " + " | ".join(r) + " |" for r in rows[1:])
                        tid = f"{sid}-p{i}-t{len(sec['tables']) + 1}"
                        sec["tables"].append({"id": tid, "page": i, "rows": len(rows), "cols": len(rows[0]), "markdown": md})
                        sec["text"] += f"[table {tid}]\n"
                if sh.shape_type == 13 and hasattr(sh, "image"):    # picture
                    try:
                        if sh.width and sh.height and Emu(sh.width).inches < .6 and Emu(sh.height).inches < .6:
                            continue
                        fk += 1
                        fid = f"{sid}-p{i}-f{fk}"
                        ext = sh.image.ext if sh.image.ext in ("png", "jpg", "jpeg", "gif") else "png"
                        fp = figdir / f"{fid}.{ext}"
                        fp.write_bytes(sh.image.blob)
                        sec["figures"].append({"id": fid, "path": f"figures/{fp.name}", "page": i, "caption": (sh.name if not re.match(r"(Picture|Image|Content)", sh.name or "") else "")})
                    except Exception:
                        pass
        walk(slide.shapes)
        if slide.has_notes_slide:
            sec["notes"] = slide.notes_slide.notes_text_frame.text.strip()
            if sec["notes"]:
                sec["text"] += "\nSpeaker notes: " + sec["notes"] + "\n"
        secs.append(sec)
    pages = len(secs)
    # page images via LibreOffice when present (pptx -> pdf -> jpg)
    soffice = shutil.which("soffice") or ("/Applications/LibreOffice.app/Contents/MacOS/soffice" if Path("/Applications/LibreOffice.app").exists() else None)
    if soffice and not opts.get("no_pages"):
        tmp = sdir / "cache" / f"{sid}-pdf"; tmp.mkdir(parents=True, exist_ok=True)
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(tmp), str(path)], capture_output=True, timeout=600)
        pdfs = list(tmp.glob("*.pdf"))
        if pdfs:
            (sdir / "pages").mkdir(exist_ok=True)
            render_pages(pdfs[0], sid, sdir / "pages", pages)
    elif not opts.get("no_pages"):
        log("  (no LibreOffice: slide images not rendered — export the deck to PDF for page images)")
    return {"title": prs.core_properties.title or "", "pages": pages, "mode": "slides"}, secs


def extract_docx(path, sid, sdir, opts):
    import docx
    d = docx.Document(path)
    figdir = sdir / "figures"; figdir.mkdir(parents=True, exist_ok=True)
    secs = [new_section(sid, 0, d.core_properties.title or Path(path).stem, 1)]
    code = []
    def flush_code():
        if code:
            sec = secs[-1]
            t = "\n".join(code)
            cid = f"{sid}-c{sum(len(s['code']) for s in secs) + 1}"
            sec["code"].append({"id": cid, "lang": guess_lang(t), "text": t})
            sec["text"] += f"[code {cid}]\n\n"
            code.clear()
    from docx.oxml.ns import qn
    body = d.element.body
    fk = 0
    for el in body.iterchildren():
        if el.tag == qn("w:p"):
            from docx.text.paragraph import Paragraph
            p = Paragraph(el, d)
            sty = (p.style.name if p.style is not None else "") or ""
            t = p.text
            m = re.match(r"Heading (\d)|Title", sty)
            mono = p.runs and all(MONO_FONT.search(r.font.name or "") for r in p.runs if r.text.strip()) and t.strip()
            if mono or re.search(r"Code|Source|HTML Preformatted", sty):
                code.append(t); continue
            flush_code()
            for blip in el.iter(qn("a:blip")):
                rid = blip.get(qn("r:embed"))
                part = d.part.related_parts.get(rid)
                if part is not None:
                    fk += 1
                    ext = Path(part.partname).suffix or ".png"
                    fid = f"{sid}-f{fk}"
                    (figdir / f"{fid}{ext}").write_bytes(part.blob)
                    secs[-1]["figures"].append({"id": fid, "path": f"figures/{fid}{ext}", "page": None, "caption": ""})
            if not t.strip():
                continue
            if m:
                secs.append(new_section(sid, len(secs), t, int(m.group(1) or 1)))
            elif re.match(r"Caption", sty) and secs[-1]["figures"]:
                secs[-1]["figures"][-1]["caption"] = t.strip()
            else:
                bullet = "List" in sty
                secs[-1]["text"] += ("- " if bullet else "") + t.strip() + ("\n" if bullet else "\n\n")
        elif el.tag == qn("w:tbl"):
            flush_code()
            from docx.table import Table
            tb = Table(el, d)
            rows = [[c.text.strip().replace("|", "/").replace("\n", " ") for c in r.cells] for r in tb.rows]
            if rows:
                md = "| " + " | ".join(rows[0]) + " |\n|" + "---|" * len(rows[0]) + "\n" + "\n".join("| " + " | ".join(r) + " |" for r in rows[1:])
                tid = f"{sid}-t{sum(len(s['tables']) for s in secs) + 1}"
                secs[-1]["tables"].append({"id": tid, "rows": len(rows), "cols": len(rows[0]), "markdown": md})
                secs[-1]["text"] += f"[table {tid}]\n\n"
    flush_code()
    if len(secs) > 1 and not secs[0]["text"].strip() and not secs[0]["figures"]:
        secs = secs[1:]
    for i, s in enumerate(secs):
        s["id"] = f"{sid}-s{i:03d}"
    return {"title": d.core_properties.title or "", "pages": 0, "mode": "doc"}, secs


def extract_markdown(path, sid, sdir, opts, text=None):
    text = text if text is not None else Path(path).read_text(errors="ignore")
    figdir = sdir / "figures"; figdir.mkdir(parents=True, exist_ok=True)
    secs = [new_section(sid, 0, Path(path).stem if path else "Document", 1)]
    lines = text.splitlines()
    i, para = 0, []
    def flush():
        if para:
            secs[-1]["text"] += "\n".join(para).strip() + "\n\n"
            para.clear()
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"^(#{1,6})\s+(.*)", ln)
        if m:
            flush(); secs.append(new_section(sid, len(secs), m.group(2).strip("# "), len(m.group(1)))); i += 1; continue
        if i + 1 < len(lines) and ln.strip() and re.fullmatch(r"(=+|-+)\s*", lines[i + 1]) and len(lines[i + 1].strip()) >= 3 and not para:
            flush(); secs.append(new_section(sid, len(secs), ln.strip(), 1 if "=" in lines[i + 1] else 2)); i += 2; continue
        fm = re.match(r"^(```|~~~)\s*([\w+-]*)", ln)
        if fm:
            flush(); j = i + 1; buf = []
            while j < len(lines) and not lines[j].startswith(fm.group(1)):
                buf.append(lines[j]); j += 1
            t = "\n".join(buf)
            if fm.group(2) in ("math", "latex", "tex"):
                secs[-1]["equations"].append({"id": f"{sid}-e{sum(len(s['equations']) for s in secs) + 1}", "latex": t.strip(), "latex_exact": True})
            else:
                cid = f"{sid}-c{sum(len(s['code']) for s in secs) + 1}"
                secs[-1]["code"].append({"id": cid, "lang": fm.group(2) or guess_lang(t), "text": t})
                secs[-1]["text"] += f"[code {cid}]\n\n"
            i = j + 1; continue
        if ln.strip().startswith("$$"):
            flush(); buf = [ln.strip()[2:]]; j = i
            if not (ln.strip().endswith("$$") and len(ln.strip()) > 4):
                j = i + 1
                while j < len(lines) and "$$" not in lines[j]:
                    buf.append(lines[j]); j += 1
                buf.append(lines[j].split("$$")[0] if j < len(lines) else "")
            t = "\n".join(buf).replace("$$", "").strip()
            eid = f"{sid}-e{sum(len(s['equations']) for s in secs) + 1}"
            secs[-1]["equations"].append({"id": eid, "latex": t, "latex_exact": True})
            secs[-1]["text"] += f"[equation {eid}: {t}]\n\n"
            i = j + 1; continue
        for im in re.finditer(r"!\[([^\]]*)\]\(([^)\s]+)", ln):
            src = im.group(2)
            fid = f"{sid}-f{sum(len(s['figures']) for s in secs) + 1}"
            fig = {"id": fid, "path": None, "page": None, "caption": im.group(1), "src": src}
            if path and not src.startswith(("http:", "https:", "data:")):
                p = (Path(path).parent / src).resolve()
                if p.exists() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"):
                    shutil.copy(p, figdir / f"{fid}{p.suffix.lower()}")
                    fig["path"] = f"figures/{fid}{p.suffix.lower()}"
            secs[-1]["figures"].append(fig)
            ln = ln.replace(im.group(0) + ")", f"[figure {fid}]")
        if not ln.strip():
            flush()
        else:
            para.append(ln)
        i += 1
    flush()
    if len(secs) > 1 and not secs[0]["text"].strip():
        secs = secs[1:]
    for k, s in enumerate(secs):
        s["id"] = f"{sid}-s{k:03d}"
        s["bullets"] = [re.sub(r"^\s*[-*+]\s+", "", l) for l in s["text"].splitlines() if re.match(r"^\s*[-*+]\s+", l)][:40]
    return {"title": secs[0]["title"] if secs else "", "pages": 0, "mode": "doc"}, secs


def extract_html(path, sid, sdir, opts, html=None, base_url=None):
    from bs4 import BeautifulSoup
    html = html if html is not None else Path(path).read_text(errors="ignore")
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "nav", "footer", "header", "noscript", "svg", "form", "aside", "button"]):
        if t.name == "script" and "math/tex" in (t.get("type") or ""):
            continue
        t.decompose()
    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    root = soup.find("article") or soup.find("main") or soup.body or soup
    figdir = sdir / "figures"; figdir.mkdir(parents=True, exist_ok=True)
    secs = [new_section(sid, 0, title or "Document", 1)]
    for el in root.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "figure", "table", "math", "blockquote", "img"]):
        if el.find_parent(["pre", "figure", "table", "li", "blockquote"]) and el.name not in ("math",):
            if el.name != "img" or el.find_parent("figure"):
                continue
        sec = secs[-1]
        if el.name[0] == "h" and len(el.name) == 2:
            t = el.get_text(" ", strip=True)
            if t:
                secs.append(new_section(sid, len(secs), t, int(el.name[1])))
        elif el.name == "pre":
            t = el.get_text()
            cid = f"{sid}-c{sum(len(s['code']) for s in secs) + 1}"
            cls = " ".join((el.find("code") or el).get("class") or [])
            lang = (re.search(r"language-(\w+)", cls) or [None, guess_lang(t)])[1]
            sec["code"].append({"id": cid, "lang": lang, "text": t.rstrip()})
            sec["text"] += f"[code {cid}]\n\n"
        elif el.name == "math":
            ann = el.find("annotation", {"encoding": "application/x-tex"})
            if ann and el.get("display") == "block":
                eid = f"{sid}-e{sum(len(s['equations']) for s in secs) + 1}"
                sec["equations"].append({"id": eid, "latex": ann.get_text().strip(), "latex_exact": True})
                sec["text"] += f"[equation {eid}]\n\n"
        elif el.name in ("figure", "img"):
            img = el if el.name == "img" else el.find("img")
            cap = el.find("figcaption").get_text(" ", strip=True) if el.name == "figure" and el.find("figcaption") else (img.get("alt", "") if img else "")
            if img is not None and img.get("src"):
                src = img["src"]
                if base_url:
                    from urllib.parse import urljoin
                    src = urljoin(base_url, src)
                fid = f"{sid}-f{sum(len(s['figures']) for s in secs) + 1}"
                fig = {"id": fid, "path": None, "page": None, "caption": cap, "src": src}
                if path and not src.startswith(("http", "data:")):
                    p = (Path(path).parent / src).resolve()
                    if p.exists():
                        shutil.copy(p, figdir / f"{fid}{p.suffix.lower()}")
                        fig["path"] = f"figures/{fid}{p.suffix.lower()}"
                elif src.startswith("http") and opts.get("fetch_images", True):
                    try:
                        data, ctype = http_get(src, max_bytes=8 << 20)
                        ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp", "image/svg+xml": ".svg"}.get(ctype.split(";")[0])
                        if ext:
                            (figdir / f"{fid}{ext}").write_bytes(data)
                            fig["path"] = f"figures/{fid}{ext}"
                    except Exception:
                        pass
                sec["figures"].append(fig)
        elif el.name == "table":
            rows = [[c.get_text(" ", strip=True).replace("|", "/") for c in r.find_all(["td", "th"])] for r in el.find_all("tr")]
            rows = [r for r in rows if r]
            if rows:
                ncol = max(len(r) for r in rows)
                rows = [r + [""] * (ncol - len(r)) for r in rows]
                md = "| " + " | ".join(rows[0]) + " |\n|" + "---|" * ncol + "\n" + "\n".join("| " + " | ".join(r) + " |" for r in rows[1:])
                tid = f"{sid}-t{sum(len(s['tables']) for s in secs) + 1}"
                sec["tables"].append({"id": tid, "rows": len(rows), "cols": ncol, "markdown": md})
                sec["text"] += f"[table {tid}]\n\n"
        else:
            t = el.get_text(" ", strip=True)
            if t:
                sec["text"] += ("- " + t + "\n" if el.name == "li" else t + "\n\n")
    if len(secs) > 1 and not secs[0]["text"].strip():
        secs = secs[1:]
    for k, s in enumerate(secs):
        s["id"] = f"{sid}-s{k:03d}"
    return {"title": title, "pages": 0, "mode": "doc"}, secs


def extract_tex(path, sid, sdir, opts):
    tex = parse_tex(Path(path).parent)
    if not tex:
        return extract_markdown(path, sid, sdir, opts)
    secs = []
    for ts in tex["sections"]:
        s = new_section(sid, len(secs), ts["title"], ts["level"])
        s["text"] = ts["text"]
        for e in ts["equations"]:
            s["equations"].append({"id": f"{sid}-e{sum(len(x['equations']) for x in secs) + len(s['equations']) + 1}", "latex": e["latex"], "label": e["label"], "latex_exact": True})
        secs.append(s)
    return {"title": tex["title"], "pages": 0, "mode": "doc"}, secs


# ============================================================================ fetching
class FetchRefused(RuntimeError):
    pass


def check_url(url):
    """SSRF guard: only http(s) to hosts whose EVERY resolved address is public."""
    import ipaddress, socket
    from urllib.parse import urlsplit
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise FetchRefused(f"refused (only http/https URLs): {url[:120]}")
    try:
        infos = socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except socket.gaierror as e:
        raise FetchRefused(f"refused (cannot resolve {u.hostname}): {e}")
    if not infos:
        raise FetchRefused(f"refused (no address for {u.hostname})")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if getattr(ip, "ipv4_mapped", None):
            ip = ip.ipv4_mapped
        if (ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_multicast or ip.is_reserved
                or ip.is_unspecified or not ip.is_global):
            raise FetchRefused(f"refused (non-public address {ip} for {u.hostname})")
    return url


def http_get(url, max_bytes=200 << 20, timeout=60, max_hops=5, _transport=None):
    """GET with SSRF protection: every hop (redirects followed manually) is re-validated."""
    import httpx
    from urllib.parse import urljoin
    with httpx.Client(follow_redirects=False, timeout=timeout, headers={"User-Agent": "studio-ingest/1.0"}, transport=_transport) as c:
        for _ in range(max_hops + 1):
            check_url(url)
            with c.stream("GET", url) as r:
                if r.status_code in (301, 302, 303, 307, 308):
                    loc = r.headers.get("location")
                    if not loc:
                        raise RuntimeError(f"redirect without Location: {url}")
                    url = urljoin(url, loc)
                    continue
                r.raise_for_status()
                buf = bytearray()
                for ch in r.iter_bytes():
                    buf += ch
                    if len(buf) > max_bytes:
                        raise RuntimeError(f"download larger than {max_bytes >> 20} MB: {url}")
                return bytes(buf), r.headers.get("content-type", "")
    raise FetchRefused(f"refused (more than {max_hops} redirects): {url[:120]}")


def safe_extract_tar(data, dest):
    """Extract an arXiv e-print (tar.gz or single gzipped .tex) without path traversal or links."""
    dest.mkdir(parents=True, exist_ok=True)
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
            for m in tf.getmembers():
                if not m.isfile() or m.size > 50 << 20:
                    continue
                name = Path(m.name)
                if name.is_absolute() or ".." in name.parts:
                    continue
                out = (dest / name).resolve()
                if dest.resolve() not in out.parents:
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(tf.extractfile(m).read())
        return True
    except tarfile.ReadError:
        try:
            (dest / "main.tex").write_bytes(gzip.decompress(data))
            return True
        except Exception:
            return False


def fetch_arxiv(aid, dl):
    d = dl / f"arxiv-{slug(aid, 40)}"
    d.mkdir(parents=True, exist_ok=True)
    pdf = d / "paper.pdf"
    meta = d / "meta.json"
    if not pdf.exists():
        log(f"  fetching arXiv {aid} PDF…")
        data, ct = http_get(f"https://arxiv.org/pdf/{aid}")
        if not data.startswith(b"%PDF"):
            raise RuntimeError(f"arXiv {aid}: response is not a PDF ({ct})")
        pdf.write_bytes(data)
    src = d / "src"
    if not src.exists():
        try:
            log(f"  fetching arXiv {aid} LaTeX source…")
            data, ct = http_get(f"https://arxiv.org/e-print/{aid}")
            if data[:4] == b"%PDF":
                log("  (no LaTeX source on arXiv — PDF only)")
                src.mkdir()
            else:
                safe_extract_tar(data, src)
        except Exception as e:
            log(f"  (LaTeX source unavailable: {str(e)[:100]})")
            src.mkdir(exist_ok=True)
    if not meta.exists():
        info = {"id": aid}
        try:
            data, _ = http_get(f"https://export.arxiv.org/api/query?id_list={aid}", timeout=20)
            x = data.decode(errors="ignore")
            ent = x.split("<entry>", 1)[-1]
            t = re.search(r"<title>(.*?)</title>", ent, re.S)
            info["title"] = re.sub(r"\s+", " ", t.group(1)).strip() if t else ""
            info["authors"] = re.findall(r"<name>(.*?)</name>", ent)
            a = re.search(r"<summary>(.*?)</summary>", ent, re.S)
            info["abstract"] = re.sub(r"\s+", " ", a.group(1)).strip() if a else ""
        except Exception:
            pass
        meta.write_text(json.dumps(info, indent=1))
    return pdf, src, json.loads(meta.read_text())


def selftest_fetch():
    """Show the SSRF guard refusing local/metadata targets and redirects into private space."""
    import httpx
    ok = True
    def expect_refused(label, fn):
        nonlocal ok
        try:
            fn()
            print(f"FAIL  {label}: fetched"); ok = False
        except FetchRefused as e:
            print(f"ok    {label}: {e}")
        except Exception as e:
            print(f"FAIL  {label}: unexpected {type(e).__name__}: {e}"); ok = False
    expect_refused("http://127.0.0.1/", lambda: http_get("http://127.0.0.1/"))
    expect_refused("http://localhost:8080/x", lambda: http_get("http://localhost:8080/x"))
    expect_refused("http://169.254.169.254/latest/meta-data/", lambda: http_get("http://169.254.169.254/latest/meta-data/"))
    expect_refused("http://[::1]/", lambda: http_get("http://[::1]/"))
    expect_refused("http://10.0.0.1/", lambda: http_get("http://10.0.0.1/"))
    expect_refused("file:///etc/passwd", lambda: http_get("file:///etc/passwd"))
    # redirect from a public host to a private address (mock transport; DNS check still real)
    def handler(req):
        return httpx.Response(302, headers={"location": "http://192.168.1.1/admin"})
    expect_refused("public -> 302 -> http://192.168.1.1/ (mock)", lambda: http_get("https://example.com/", _transport=httpx.MockTransport(handler)))
    def loop(req):
        return httpx.Response(302, headers={"location": "https://example.com/again"})
    expect_refused("redirect loop (>5 hops, mock)", lambda: http_get("https://example.com/", _transport=httpx.MockTransport(loop)))
    try:   # live redirect to loopback via a public redirector, when online (informational)
        http_get("https://httpbin.org/redirect-to?url=http%3A%2F%2F127.0.0.1%2F", timeout=15)
        print("FAIL  live redirect -> 127.0.0.1: fetched"); ok = False
    except FetchRefused as e:
        print(f"ok    live httpbin redirect -> 127.0.0.1: {e}")
    except Exception as e:
        print(f"skip  live redirect test (redirector unavailable: {str(e)[:60]})")
    return ok


def _private_path(p):
    """True for anything inside the studio's .secrets, .trust or publish folders (after resolving symlinks)."""
    home = Path(os.environ.get("STUDIO_HOME") or Path.home() / "VideoStudio").expanduser().resolve()
    try:
        rp = Path(p).resolve()
    except OSError:
        return True
    for name in (".secrets", ".trust", "publish"):
        d = home / name
        if rp == d or d in rp.parents:
            return True
    return False


def resolve_inputs(items, sdir):
    """Expand directories/URLs/arXiv ids into [(kind, path, extra)]."""
    dl = sdir / "downloads"
    out = []
    for it in items:
        p = Path(it).expanduser()
        if p.exists():
            if _private_path(p):
                log(f"  refusing {p.name}: the studio's secrets, trust and publish folders are never ingested")
                continue
            if p.is_dir():
                for f in sorted(p.rglob("*")):
                    if f.is_file() and not _private_path(f) and f.suffix.lower() in EXTS and not any(part.startswith(".") for part in f.relative_to(p).parts):
                        out.append((EXTS[f.suffix.lower()], f.resolve(), {}))
            elif p.suffix.lower() in EXTS:
                out.append((EXTS[p.suffix.lower()], p.resolve(), {}))
            else:
                log(f"  skipping unsupported file {p.name}")
            continue
        m = ARXIV_ID.search(it.strip()) if ("arxiv" in it.lower() or re.fullmatch(r"\d{4}\.\d{4,5}(v\d+)?", it.strip())) else None
        if m:
            dl.mkdir(parents=True, exist_ok=True)
            try:
                pdf, src, meta = fetch_arxiv(m.group(1), dl)
                out.append(("pdf", pdf, {"arxiv": m.group(1), "tex_dir": src, "meta": meta, "url": f"https://arxiv.org/abs/{m.group(1)}"}))
            except Exception as e:
                log(f"  ERROR fetching arXiv {m.group(1)}: {e}")
            continue
        if re.match(r"https?://", it):
            dl.mkdir(parents=True, exist_ok=True)
            try:
                data, ct = http_get(it)
            except Exception as e:
                log(f"  ERROR fetching {it}: {e}")
                continue
            name = slug(re.sub(r"^https?://", "", it), 50)
            if data[:4] == b"%PDF" or "pdf" in ct:
                f = dl / f"{name}.pdf"; f.write_bytes(data)
                out.append(("pdf", f, {"url": it}))
            else:
                f = dl / f"{name}.html"; f.write_bytes(data)
                out.append(("html", f, {"url": it}))
            continue
        log(f"  not found: {it}")
    return out


# ============================================================================ pack assembly
EXTRACTORS = {"pdf": extract_pdf, "pptx": extract_pptx, "docx": extract_docx, "md": extract_markdown,
              "txt": extract_markdown, "html": extract_html, "tex": extract_tex}


def source_id(path, extra, taken):
    base = slug(extra.get("arxiv") and "arxiv-" + extra["arxiv"] or Path(path).stem, 24)
    sid, k = base, 2
    while sid in taken:
        sid, k = f"{base}-{k}", k + 1
    return sid


def ingest_one(kind, path, extra, sid, sdir, opts):
    cache = sdir / "cache" / f"{sid}.json"
    h = sha(path) + f"|v{VERSION}-{sha(__file__)[:8]}|" + json.dumps({k: opts.get(k) for k in ("as", "ocr")}, sort_keys=True)
    if extra.get("tex_dir") and Path(extra["tex_dir"]).exists():
        h += "|tex"
    fh = h.split("|")[0]
    if cache.exists():
        c = json.loads(cache.read_text())
        if c.get("hash") == h and not opts.get("force"):
            return c, True
        changed = c.get("hash", "").split("|")[0] != fh   # the file itself changed: drop its page renders too
        for sub in (("pages", "figures", "equations") if changed else ("figures", "equations")):
            for f in (sdir / sub).glob(f"{sid}-*"):
                f.unlink()
    t0 = time.time()
    if kind == "html":
        info, secs = extract_html(path, sid, sdir, opts, base_url=extra.get("url"))
    else:
        info, secs = EXTRACTORS[kind](path, sid, sdir, opts)
    secs = finish_sections(secs)
    src = {"id": sid, "title": info.get("title") or extra.get("meta", {}).get("title") or Path(path).stem, "kind": kind,
           "path": str(path), "pages": info.get("pages", 0), "mode": info.get("mode")}
    for k in ("url", "arxiv"):
        if extra.get(k):
            src[k] = extra[k]
    if extra.get("meta", {}).get("authors"):
        src["authors"] = extra["meta"]["authors"]
    if info.get("ocr_pages"):
        src["ocr_pages"], src["ocr_engine"] = info["ocr_pages"], info["ocr_engine"]
    if extra.get("tex_dir"):
        try:
            tex = parse_tex(extra["tex_dir"])
        except Exception as e:
            tex = None
            log(f"  LaTeX parse failed: {e}")
        if tex:
            n = merge_tex(secs, tex)
            src["latex"] = {"main": tex["main"], "equations": sum(len(s["equations"]) for s in tex["sections"]), "sections_matched": n}
            if not src["title"] or src["title"] == Path(path).stem:
                src["title"] = tex["title"] or src["title"]
            log(f"  LaTeX source: {src['latex']['equations']} exact equations merged into {n} section(s)")
    if extra.get("meta", {}).get("abstract") and secs and not any(norm(s["title"]) == "abstract" for s in secs):
        a = new_section(sid, 0, "Abstract", 1, 1, 1)
        a["text"] = extra["meta"]["abstract"]
        secs = finish_sections([a]) + secs
        for i, s in enumerate(secs):
            s["id"] = f"{sid}-s{i:03d}"
    c = {"hash": h, "source": src, "sections": secs, "seconds": round(time.time() - t0, 1)}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(c))
    return c, False


def plan(pack, minutes=None, wpm=WPM):
    """Size the video: spoken minutes for full coverage, suggested range, chapter split."""
    W = pack["stats"]["words"]
    full = W / wpm
    # a good review narrates ~1 word per 3-6 source words (dense notes compress more than slides)
    lo, hi = max(3, round(W / 6 / wpm)), max(5, round(W / 2.5 / wpm))
    if W < 1200:
        lo, hi = max(2, round(full * .6)), max(3, round(full * 1.2))
    secs = pack["sections"]
    # chapters: top-level groups (per source, level-1 sections; slides grouped in runs)
    chaps = []
    for s in secs:
        if not chaps or s["level"] <= 1 and (chaps[-1]["words"] > W * .04 or chaps[-1]["source"] != s["source"]) or chaps[-1]["source"] != s["source"]:
            chaps.append({"title": s["title"], "source": s["source"], "sections": [], "topics": [], "words": 0, "pages": [s.get("page_start"), s.get("page_end")]})
        c = chaps[-1]
        if s["level"] <= 2 and s["title"] not in c["topics"] and len(c["topics"]) < 12:
            c["topics"].append(s["title"])
        c["sections"].append(s["id"]); c["words"] += s["words"]
        if s.get("page_end"):
            c["pages"][1] = s["page_end"]
    # merge tiny chapters into their predecessor; cap at ~16 chapters
    target = max(1, min(16, round((minutes or (lo + hi) / 2) / 5)))
    while len(chaps) > target:
        pairs = [(chaps[k]["words"] + chaps[k + 1]["words"] + (10 ** 9 if chaps[k]["source"] != chaps[k + 1]["source"] else 0), k)
                 for k in range(len(chaps) - 1)]
        if not pairs:
            break
        _, k = min(pairs)
        a, b = chaps[k], chaps[k + 1]
        a["sections"] += b["sections"]; a["words"] += b["words"]
        if a["source"] != b["source"]:
            a["source"] += "+" + b["source"]
            a["pages"] = [None, None]
        elif b["pages"][1]:
            a["pages"][1] = b["pages"][1]
        a["topics"] += [t for t in b["topics"] if t not in a["topics"]][:max(0, 12 - len(a["topics"]))]
        chaps.remove(b)
    m = minutes or round((lo + hi) / 2)
    for c in chaps:
        c["minutes"] = round(max(1.0, m * c["words"] / max(1, W)), 1)
        c["narration_words"] = round(c["minutes"] * wpm)
    out = {"words": W, "wpm": wpm, "full_read_minutes": round(full, 1), "suggested_minutes": [lo, hi],
           "chapters": chaps, "minutes": m}
    if minutes:
        nar = round(minutes * wpm)
        out["coverage"] = {"narration_words": nar, "ratio_source_words_per_spoken_word": round(W / max(1, nar), 2),
                           "verdict": ("covers everything in depth (expand with examples)" if nar >= W * .6 else
                                       "thorough review — summarize, keep every topic" if nar >= W / 4 else
                                       "selective — main ideas of each chapter, skip derivations/examples" if nar >= W / 10 else
                                       "highlights only — pick the most-tested topics")}
    return out


def write_digest(pack, sdir):
    L = [f"# Content pack — {len(pack['sources'])} source(s), {pack['stats']['pages']} pages, ~{pack['stats']['words']:,} words, ~{pack['stats']['tokens']:,} tokens", ""]
    offsets = {}
    for src in pack["sources"]:
        L += [f"## SOURCE {src['id']}: {src['title']}", f"kind={src['kind']} pages={src['pages']} path={src['path']}" + (f" url={src['url']}" if src.get("url") else ""), ""]
        for s in [x for x in pack["sections"] if x["source"] == src["id"]]:
            offsets[s["id"]] = len(L) + 1
            pg = f"pp. {s['page_start']}–{s['page_end']}" if s.get("page_start") else ""
            L.append(f"{'#' * min(6, s['level'] + 2)} [{s['id']}] {s['title']}  ({pg} · {s['words']} words · ~{s['tokens']} tok)")
            if s["text"]:
                txt = s["text"]
                for t in s["tables"]:
                    txt = txt.replace(f"[table {t['id']}]", "\n" + t["markdown"] + "\n")
                for c in s["code"]:
                    txt = txt.replace(f"[code {c['id']}]", f"```{c.get('lang', '')}\n{c['text']}\n```")
                L.append(txt)
            for e in s["equations"]:
                if e.get("latex_exact"):
                    L.append(f"$$ {e['latex']} $$  <!-- {e['id']}{' ' + e['label'] if e.get('label') else ''} -->")
            for f in s["figures"]:
                L.append(f"[figure {f['id']} p{f.get('page')}] {f.get('caption') or '(no caption)'} → {f.get('path')}")
            if s.get("notes"):
                pass
            L.append("")
    (sdir / "pack.md").write_text("\n".join(L))
    O = [f"# Outline — {pack['stats']['pages']} pages · ~{pack['stats']['words']:,} words · ~{pack['stats']['tokens']:,} tokens",
         "Line numbers point into sources/pack.md (Read it with offset=<line>).", ""]
    for src in pack["sources"]:
        O.append(f"## {src['id']} — {src['title']} ({src['kind']}, {src['pages']} pages)")
        for s in [x for x in pack["sections"] if x["source"] == src["id"]]:
            extra = []
            for k, lab in (("figures", "fig"), ("equations", "eq"), ("code", "code"), ("tables", "tab")):
                if s[k]:
                    extra.append(f"{len(s[k])} {lab}")
            pg = f"p{s['page_start']}" + (f"–{s['page_end']}" if s.get("page_end") and s["page_end"] != s["page_start"] else "") if s.get("page_start") else ""
            O.append(f"{'  ' * (s['level'] - 1)}- {s['title']} — {pg} · {s['words']}w · ~{s['tokens']}tok{' · ' + ', '.join(extra) if extra else ''} · L{offsets[s['id']]} · `{s['id']}`")
        O.append("")
    (sdir / "outline.md").write_text("\n".join(O))


def write_plan(pl, sdir):
    P = [f"# Video sizing plan", "",
         f"- Source words: {pl['words']:,} · narration pace {pl['wpm']} wpm (130–150 typical)",
         f"- Reading everything aloud would take {pl['full_read_minutes']} min",
         f"- Suggested length: {pl['suggested_minutes'][0]}–{pl['suggested_minutes'][1]} min"]
    if pl.get("coverage"):
        c = pl["coverage"]
        P.append(f"- At {pl['minutes']:g} min: {c['narration_words']:,} spoken words = 1 per {c['ratio_source_words_per_spoken_word']} source words → {c['verdict']}")
    P += ["", f"## Chapter split for {pl['minutes']:g} min", "", "| # | chapter | pages | source words | minutes | spoken words |", "|---|---|---|---|---|---|"]
    for i, c in enumerate(pl["chapters"], 1):
        pg = f"{c['pages'][0]}–{c['pages'][1]}" if c["pages"][0] else ""
        tp = "; ".join(t for t in c["topics"][1:6])
        P.append(f"| {i} | {c['title'][:60]}{' — ' + tp[:90] if tp else ''} | {pg} | {c['words']:,} | {c['minutes']} | {c['narration_words']:,} |")
    (sdir / "plan.md").write_text("\n".join(P) + "\n")
    return "\n".join(P)


def project_dir(name):
    st = _studio()
    p = Path(name).expanduser()
    if p.exists() and p.is_dir():
        return p.resolve()
    projects = st.PROJECTS if st else Path(os.environ.get("STUDIO_HOME", Path.home() / "VideoStudio")).expanduser() / "projects"
    d = projects / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_pack(pd):
    f = Path(pd) / "sources" / "pack.json"
    return json.loads(f.read_text()) if f.exists() else None


def cmd_ingest(args):
    pd = project_dir(args.project)
    sdir = pd / "sources"
    sdir.mkdir(parents=True, exist_ok=True)
    man_f = sdir / "manifest.json"
    man = json.loads(man_f.read_text()) if man_f.exists() and not args.reset else {"sources": []}
    opts = {"force": args.force, "ocr": args.ocr, "as": args.as_, "no_pages": args.no_pages, "page_px": args.page_px}
    if args.inputs:
        new = resolve_inputs(args.inputs, sdir)
        if not new and not man["sources"]:
            die("no usable inputs")
        known = {m["path"]: m for m in man["sources"]}
        for kind, path, extra in new:
            if str(path) in known:
                known[str(path)]["extra"] = {k: (str(v) if isinstance(v, Path) else v) for k, v in extra.items()}
                continue
            sid = source_id(path, extra, {m["id"] for m in man["sources"]})
            man["sources"].append({"id": sid, "kind": kind, "path": str(path), "extra": {k: (str(v) if isinstance(v, Path) else v) for k, v in extra.items()}})
    if not man["sources"]:
        die("nothing to ingest — pass files, directories, URLs or arXiv ids")
    man_f.write_text(json.dumps(man, indent=1))
    pack = {"version": VERSION, "sources": [], "sections": [], "stats": {}}
    t0 = time.time()
    for m in man["sources"]:
        if not Path(m["path"]).exists():
            log(f"  missing source (skipped): {m['path']}")
            continue
        log(f"ingest {m['id']} ← {Path(m['path']).name}")
        try:
            c, cached = ingest_one(m["kind"], Path(m["path"]), m.get("extra", {}), m["id"], sdir, opts)
        except Exception as e:
            import traceback
            traceback.print_exc()
            log(f"  ERROR: failed to ingest {m['path']}: {e}")
            continue
        if cached:
            log(f"  unchanged (cached) — {len(c['sections'])} sections")
        else:
            log(f"  {len(c['sections'])} sections in {c['seconds']}s")
        pack["sources"].append(c["source"])
        pack["sections"] += c["sections"]
    S = pack["sections"]
    st = {"sources": len(pack["sources"]), "pages": sum(s["pages"] or 0 for s in pack["sources"]), "sections": len(S),
          "words": sum(s["words"] for s in S), "tokens": sum(s["tokens"] for s in S), "figures": sum(len(s["figures"]) for s in S),
          "equations": sum(len(s["equations"]) for s in S), "code": sum(len(s["code"]) for s in S), "tables": sum(len(s["tables"]) for s in S)}
    pack["stats"] = st
    pl = plan(pack, args.minutes, args.wpm)
    st["plan"] = {k: v for k, v in pl.items() if k != "chapters"}
    st["plan"]["chapters"] = [{k: v for k, v in c.items()} for c in pl["chapters"]]
    (sdir / "pack.json").write_text(json.dumps(pack, indent=1, ensure_ascii=False))
    write_digest(pack, sdir)
    ptxt = write_plan(pl, sdir)
    log(f"pack: {st['sources']} sources · {st['pages']} pages · {st['sections']} sections · {st['words']:,} words · "
        f"{st['figures']} figures · {st['equations']} equations · {st['code']} code · {st['tables']} tables ({time.time() - t0:.0f}s)")
    log(f"wrote {sdir / 'pack.json'}, pack.md, outline.md, plan.md")
    if args.plan or args.minutes:
        print(ptxt)
    else:
        log(f"suggested length {pl['suggested_minutes'][0]}–{pl['suggested_minutes'][1]} min (full read-aloud {pl['full_read_minutes']} min) — see sources/plan.md")
    if args.json:
        print(json.dumps({"project": str(pd), "stats": st}))


def register(sub):
    a = sub.add_parser("ingest", help="sources (PDF/PPTX/DOCX/MD/HTML/dirs/URLs/arXiv) -> sources/pack.json")
    a.add_argument("project")
    a.add_argument("inputs", nargs="*", help="files, directories, URLs or arXiv ids (omit to rebuild from the manifest)")
    a.add_argument("--plan", action="store_true", help="print the sizing plan (length + chapter split)")
    a.add_argument("--minutes", type=float, help="target video length for the plan")
    a.add_argument("--wpm", type=int, default=WPM)
    a.add_argument("--reset", action="store_true", help="forget previously ingested sources")
    a.add_argument("--force", action="store_true", help="re-extract even if unchanged")
    a.add_argument("--ocr", choices=["auto", "on", "off"], default="auto")
    a.add_argument("--as", dest="as_", choices=["doc", "slides"], help="force PDF layout mode")
    a.add_argument("--no-pages", action="store_true", help="skip rendering page images")
    a.add_argument("--page-px", type=int, default=PAGE_PX)
    a.add_argument("--json", action="store_true")
    a.set_defaults(func=cmd_ingest)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "_selftest_fetch":
        sys.exit(0 if selftest_fetch() else 1)
    if len(sys.argv) > 1 and sys.argv[1] == "_render_pages":
        _, _, pdf, sid, pagedir, px, pages = sys.argv
        _render_pages_worker(pdf, sid, pagedir, int(px), [int(x) for x in pages.split(",") if x])
        sys.exit(0)
    import argparse
    ap = argparse.ArgumentParser(prog="ingest")
    sp = ap.add_subparsers(dest="cmd", required=True)
    register(sp)
    x = ap.parse_args()
    x.func(x)

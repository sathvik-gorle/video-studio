"""Deterministic validation and repair of scenes the LLM wrote.

`problems(type, visual, say)` lists issues (fed back to the model in repair loops);
`sanitize(type, visual, say)` fixes what can be fixed without a model (clips text, lays out diagrams,
repairs cues); `fallback(...)` gives a safe visual when repairs fail.
"""
import math
import re

MARK = re.compile(r"\*\*|==|__")


def norm(s):  # identical to studio.norm — cue matching must agree with the engine
    return re.sub(r"[^a-z0-9%$ ]+", "", str(s).lower().replace("-", " "))


def nwords(s):
    return len(MARK.sub("", str(s or "")).split())


STOP = {"a", "an", "the", "of", "in", "on", "to", "for", "and", "or", "with", "by", "at", "from", "is", "are", "that", "this",
        "every", "each", "its", "it", "as", "be", "into", "than", "then", "when", "if", "but", "so", "single", "very"}


def clip_words(s, n):
    s = str(s or "").strip()
    w = s.split()
    if len(w) <= n:
        return s
    w = w[:n]
    while len(w) > 2 and re.sub(r"\W", "", w[-1].lower()) in STOP:
        w.pop()
    out = " ".join(w).rstrip(",;:—-")
    if out.count("**") % 2:
        out += "**"
    if out.count("==") % 2:
        out += "=="
    return out


# ----------------------------------------------------------------------------- narration
SPOKEN = [(r"\be\.g\.,?", "for example"), (r"\bi\.e\.,?", "that is"), (r"\bvs\.?(?=\s)", "versus"), (r"\betc\.", "and so on"),
          (r"~\s?(?=\d)", "about "), (r"\s&\s", " and "), (r"\s=>\s", " gives "), (r"\s->\s", " to "), (r"→", " to "),
          (r"≤", " less than or equal to "), (r"≥", " greater than or equal to "), (r"≠", " not equal to ")]


OPERATORS = [(r"`==`|(?<=\s)==(?=\s)|(?<=\w)==(?=\w)", " double equals "), (r"`?!=`?", " not equals "), (r"`=`", " equals "),
             (r"(?<=\s)<-(?=\s)|`<-`", " gets "), (r"(?<=\s):=(?=\s)", " gets "), (r"&&", " and "), (r"\|\|", " or "),
             (r"(?<![\w)])\.(\w+)\(\)", r" dot \1"), (r"(\w)\.(equals|length|size|get|set)\b(?:\(\))?", r"\1 dot \2"), (r"(\w)\(\)", r"\1")]


def clean_say(s):
    s = str(s or "")
    for a, b in OPERATORS:  # spoken forms of code operators, before markup stripping eats "=="
        s = re.sub(a, b, s)
    s = MARK.sub("", s)
    s = re.sub(r"[`#*_]", "", s)
    s = re.sub(r"\b([A-Za-z])\(([^()]{1,30})\)", r"\1 of \2", s)  # O(log n) -> O of log n, f(x) -> f of x
    s = re.sub(r"\s*\(([^()]{0,80})\)", r", \1,", s)  # other parentheses read badly
    s = s.replace(";", ".")
    for a, b in SPOKEN:
        s = re.sub(a, b, s)
    s = re.sub(r"[\U0001F300-\U0001FAFF☀-➿]", "", s)
    s = re.sub(r"\s+([,.!?])", r"\1", s)
    s = re.sub(r",\s*([,.!?])", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip(" ,")
    s = re.sub(r"([.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)
    s = re.sub(r'([.!?])(["\u201d\u2019\'])\.$', r"\1\2", s)
    if s and s[-1] not in ".!?" and not (s[-1] in "\"\u201d'" and len(s) > 1 and s[-2] in ".!?"):
        s += "."
    return s


# ----------------------------------------------------------------------------- cues
def _best_window(cue, say):
    cw = norm(cue).split()
    sw_orig = say.split()
    sw = [norm(w).strip() for w in sw_orig]
    if not cw or not sw:
        return None
    n = len(cw)
    best, bi = 0.0, None
    for L in (n, n + 1, max(1, n - 1)):
        for i in range(0, max(1, len(sw) - L + 1)):
            win = sw[i:i + L]
            ov = sum(1 for w in cw if w in win) / max(n, L)
            if ov > best:
                best, bi = ov, (i, L)
    if bi and best >= 0.5:
        i, L = bi
        phrase = " ".join(sw_orig[i:i + L])
        phrase = re.sub(r"^[^\w$%]+|[^\w%]+$", "", phrase)
        if norm(phrase).strip() and norm(phrase) in norm(say):
            return phrase
    return None


def fix_cues(v, say, stats=None):
    """Every cue must literally appear (after normalisation) in the scene narration."""
    ns = norm(say)
    if isinstance(v, dict):
        for k in list(v.keys()):
            if k == "cue":
                c = v[k]
                if not isinstance(c, str) or not norm(c).strip():
                    v.pop(k); continue
                if norm(c).strip() and norm(c).strip() in ns:
                    continue
                alt = _best_window(c, say)
                if alt:
                    v[k] = alt
                    if stats is not None:
                        stats["cues_repaired"] = stats.get("cues_repaired", 0) + 1
                else:
                    v.pop(k)
                    if stats is not None:
                        stats["cues_dropped"] = stats.get("cues_dropped", 0) + 1
            else:
                fix_cues(v[k], say, stats)
    elif isinstance(v, list):
        for x in v:
            fix_cues(x, say, stats)
    return v


def cue_problems(v, say, acc=None):
    acc = [] if acc is None else acc
    ns = norm(say)
    if isinstance(v, dict):
        for k, x in v.items():
            if k == "cue" and isinstance(x, str) and norm(x).strip() not in ns:
                acc.append(f'cue "{x}" is not an exact phrase of the narration')
            else:
                cue_problems(x, say, acc)
    elif isinstance(v, list):
        for x in v:
            cue_problems(x, say, acc)
    return acc


# ----------------------------------------------------------------------------- checks
LIMITS = {"heading": 7, "title": 9, "kicker": 4, "subtitle": 14, "text": 14, "sub": 12, "label": 6, "caption": 14, "cta": 10, "date": 4, "by": 6, "role": 8}
LIST_ITEM_WORDS = 12


def problems(t, v, say, with_cues=False):
    p = []
    if not isinstance(v, dict):
        return ["visual must be an object"]
    for k, n in LIMITS.items():
        if t in ("statement", "quote") and k == "text":
            n = 22
        if isinstance(v.get(k), str) and nwords(v[k]) > n:
            p.append(f"{k} has {nwords(v[k])} words (max {n})")
    for key in ("items", "steps", "events", "stats", "notes", "nodes", "data"):
        for i, it in enumerate(v.get(key) or []):
            if isinstance(it, str) and nwords(it) > LIST_ITEM_WORDS:
                p.append(f"{key}[{i}] is {nwords(it)} words (max {LIST_ITEM_WORDS})")
            if isinstance(it, dict):
                for f in ("text", "title", "label"):
                    if isinstance(it.get(f), str) and nwords(it[f]) > LIST_ITEM_WORDS:
                        p.append(f"{key}[{i}].{f} is {nwords(it[f])} words (max {LIST_ITEM_WORDS})")
    if t == "chart":
        c = v.get("chart")
        if c == "line":
            labels, series = v.get("labels") or [], v.get("series") or []
            if not labels or not series:
                p.append("line chart needs labels and series")
            for s in series:
                if len(s.get("values") or []) != len(labels):
                    p.append("each series needs one value per label")
        elif not v.get("data") or len(v["data"]) < 2:
            p.append(f"{c} chart needs at least 2 data points")
    if t == "diagram":
        ids = {n.get("id") for n in v.get("nodes") or []}
        for e in v.get("edges") or []:
            if e.get("from") not in ids or e.get("to") not in ids:
                p.append(f"edge {e.get('from')}->{e.get('to')} references an unknown node id")
    if t == "code":
        lines = str(v.get("code", "")).strip("\n").split("\n")
        if len(lines) > 16:
            p.append(f"code has {len(lines)} lines (max 16)")
        if max((len(x) for x in lines), default=0) > 72:
            p.append("a code line is longer than 72 characters")
    if t == "equation" and v.get("latex"):
        try:
            from latex2mathml.converter import convert
            convert(v["latex"])
        except ImportError:
            pass
        except Exception:
            p.append("latex does not parse")
    if t == "compare":
        for side in ("left", "right"):
            if not (v.get(side) or {}).get("items"):
                p.append(f"{side}.items missing")
    if with_cues:
        p += cue_problems(v, say)
    return p


# ----------------------------------------------------------------------------- sanitize
def _clip_list(lst, n):
    return lst[:n] if isinstance(lst, list) else lst


def sanitize(t, v, say, stats=None):
    v = {k: x for k, x in (v or {}).items() if x not in (None, "", [], {})}
    v["type"] = t
    for k, n in LIMITS.items():
        if t in ("statement", "quote") and k == "text":
            n = 26
        if isinstance(v.get(k), str):
            v[k] = clip_words(v[k], n)
    for key in ("items", "steps", "events", "stats", "notes", "data", "nodes"):
        if isinstance(v.get(key), list):
            out = []
            for it in v[key]:
                if isinstance(it, str):
                    out.append(clip_words(it, LIST_ITEM_WORDS))
                elif isinstance(it, dict):
                    it = {a: b for a, b in it.items() if b not in (None, "")}
                    for f in ("text", "title", "label"):
                        if isinstance(it.get(f), str):
                            it[f] = clip_words(it[f], LIST_ITEM_WORDS)
                    if "sub" in it and isinstance(it["sub"], str):
                        it["sub"] = clip_words(it["sub"], 10)
                    out.append(it)
            v[key] = out
    caps = {"bullets": ("items", 5), "cards": ("items", 6), "checklist": ("items", 6), "flow": ("steps", 5), "timeline": ("events", 6),
            "stat": ("stats", 3), "diagram": ("nodes", 7), "chart": ("data", 8), "equation": ("notes", 4)}
    if t in caps:
        k, n = caps[t]
        v[k] = _clip_list(v.get(k), n)
    if t == "bullets":
        v["items"] = [x if isinstance(x, (dict, str)) else str(x) for x in v.get("items", [])]
    if t == "checklist":
        v["items"] = [x.get("text") or x.get("title") if isinstance(x, dict) else x for x in v.get("items", [])]
        v["items"] = [x for x in v["items"] if x]
    if t == "compare":
        for side in ("left", "right"):
            s = v.get(side) or {}
            s["items"] = [clip_words(x if isinstance(x, str) else x.get("text", ""), 10) for x in (s.get("items") or [])][:4]
            if s.get("tone") == "neutral":
                s.pop("tone")
            v[side] = s
    if t == "diagram":
        _layout(v)
    if t == "code":
        code = str(v.get("code", "")).replace("\t", "  ").strip("\n")
        lines = code.split("\n")[:16]
        v["code"] = "\n".join(lines)
        n = len(lines)
        v["highlight"] = [h for h in (v.get("highlight") or []) if isinstance(h.get("line"), int) and 1 <= h["line"] <= n]
    if t == "chart":
        if v.get("chart") not in ("bar", "hbar", "line", "donut"):
            v["chart"] = "bar"
        if v["chart"] != "line":
            v.pop("series", None); v.pop("labels", None)
            v["data"] = [d for d in (v.get("data") or []) if isinstance(d.get("value"), (int, float))]
        else:
            v.pop("data", None)
    if t == "stat":
        v["stats"] = [s for s in (v.get("stats") or []) if isinstance(s.get("value"), (int, float))]
    if t == "equation" and v.get("latex"):
        try:
            from latex2mathml.converter import convert
            convert(v["latex"])
        except ImportError:
            pass
        except Exception:
            v["text"] = re.sub(r"\\[a-zA-Z]+|[{}]", " ", v.pop("latex")).strip()
    fix_cues(v, say, stats)
    return v


def _layout(v):
    """Give diagram nodes positions when the model did not (layered left→right by edges)."""
    nodes = v.get("nodes") or []
    seen, uniq = set(), []
    for i, n in enumerate(nodes):
        n["id"] = str(n.get("id") or f"n{i+1}")
        if n["id"] in seen:
            n["id"] += f"_{i}"
        seen.add(n["id"]); uniq.append(n)
    v["nodes"] = nodes = uniq
    ids = {n["id"] for n in nodes}
    v["edges"] = [e for e in (v.get("edges") or []) if e.get("from") in ids and e.get("to") in ids and e.get("from") != e.get("to")][:10]
    ok = all(isinstance(n.get("x"), (int, float)) and isinstance(n.get("y"), (int, float)) and 0 <= n["x"] <= 100 and 0 <= n["y"] <= 100 for n in nodes)
    if ok and len({(round(n["x"] / 8), round(n["y"] / 8)) for n in nodes}) == len(nodes):
        for n in nodes:
            n["x"] = min(88, max(12, n["x"])); n["y"] = min(82, max(18, n["y"]))
        return
    depth = {n["id"]: 0 for n in nodes}
    for _ in range(len(nodes)):
        for e in v["edges"]:
            if depth[e["to"]] < depth[e["from"]] + 1 <= len(nodes):
                depth[e["to"]] = depth[e["from"]] + 1
    layers = {}
    for n in nodes:
        layers.setdefault(depth[n["id"]], []).append(n)
    L = max(layers) + 1
    tree_like = len(layers) > 1 and any(len(x) > 1 for x in layers.values())
    for d, members in layers.items():
        for k, n in enumerate(members):
            a = 12 + (76 * d / max(1, L - 1) if L > 1 else 38)
            b = 50 if len(members) == 1 else 20 + 60 * k / (len(members) - 1)
            if tree_like:  # top→bottom reads like a tree
                n["x"], n["y"] = round(b, 1), round(18 + (64 * d / max(1, L - 1)), 1)
            else:
                n["x"], n["y"] = round(a, 1), round(b, 1)


def usable(t, v, say):
    """Hard requirements after sanitize; False → use the fallback."""
    if not isinstance(v, dict):
        return False
    req = {"title": ["title"], "statement": ["text"], "bullets": ["items"], "stat": ["stats"], "compare": ["left", "right"],
           "timeline": ["events"], "flow": ["steps"], "diagram": ["nodes"], "quote": ["text"], "code": ["code"], "cards": ["items"],
           "checklist": ["items"], "outro": ["title"], "equation": [], "chart": ["chart"]}
    for k in req.get(t, []):
        if not v.get(k):
            return False
    mins = {"bullets": ("items", 2), "cards": ("items", 2), "checklist": ("items", 2), "flow": ("steps", 2), "timeline": ("events", 2), "diagram": ("nodes", 2)}
    if t in mins and len(v.get(mins[t][0]) or []) < mins[t][1]:
        return False
    if t == "equation" and not (v.get("latex") or v.get("text")):
        return False
    if t == "chart" and not (v.get("data") or v.get("series")):
        return False
    return True


def fallback(say, brief="", heading=""):
    """A safe visual: the key sentence as a statement, or the sentences as bullets."""
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", say) if s.strip()]
    if heading and 2 <= len(sents) <= 4:
        return {"type": "bullets", "heading": clip_words(heading, 6),
                "items": [{"text": clip_words(re.sub(r"[.!?]$", "", s), 10)} for s in sents]}
    src = brief or (sents[0] if sents else heading or "…")
    src = re.split(r"(?<=[.!?:])\s", src)[0]
    return {"type": "statement", "text": clip_words(re.sub(r"[.!?:]$", "", src), 16)}


# ----------------------------------------------------------------------------- variety
def enforce_variety(scenes):
    """No three identical visual types in a row: convert the middle one where a lossless swap exists."""
    swaps = {"bullets": "cards", "cards": "bullets", "checklist": "bullets", "statement": None}
    for i in range(2, len(scenes)):
        a, b, c = (scenes[j]["visual"].get("type") for j in (i - 2, i - 1, i))
        if a == b == c and swaps.get(b):
            v = scenes[i - 1]["visual"]
            if b == "bullets":
                v["type"] = "cards"
                v["items"] = [{"title": x.get("text") if isinstance(x, dict) else x, **({"cue": x["cue"]} if isinstance(x, dict) and x.get("cue") else {})} for x in v.get("items", [])]
            elif b == "cards":
                v["type"] = "bullets"
                v["items"] = [{"text": x.get("title", ""), **({"sub": x["text"]} if x.get("text") else {}), **({"cue": x["cue"]} if x.get("cue") else {})} for x in v.get("items", [])]
            elif b == "checklist":
                v["type"] = "bullets"; v["items"] = [{"text": x} for x in v.get("items", [])]
    return scenes


def estimate_seconds(say, wpm=150):
    return max(2.0, nwords(say) / wpm * 60 + 0.6)


def wc(scenes):
    return sum(nwords(s.get("say", "")) for s in scenes)


def ceil(x):
    return int(math.ceil(x))


# ----------------------------------------------------------------------------- security (coordinator rule)
PATH_KEYS = ("src", "path", "file", "url", "href", "poster", "frames")
PAGE_SRC_RE = re.compile(r"assets/pages/[A-Za-z0-9_.-]+\.(?:jpg|jpeg|png)")


def secure(v, trusted=False, say=""):
    """Strip what a generated visual may never carry. The director never emits `html` (no markup sanitising here:
    the whole visual is replaced by a text fallback), never `allowScripts`, never manim `code`, and no src/path
    unless the director built the visual itself from pack.json ids (trusted=True)."""
    if not isinstance(v, dict):
        return v
    if v.get("type") == "html":
        return fallback(say or "", "", "")
    v.pop("allowScripts", None)
    for k in ("js", "script", "scripts"):
        v.pop(k, None)
    if v.get("type") == "manim":
        v.pop("code", None)
    # The only path a generated visual may keep is the page image the director copied itself, and only at the
    # top level. page/figure are addressed by pack ids (source/page/id), so they never need a path key.
    keep_src = trusted and v.get("type") == "image" and isinstance(v.get("src"), str) and PAGE_SRC_RE.fullmatch(v["src"])
    for k in PATH_KEYS:
        if not (k == "src" and keep_src):
            v.pop(k, None)
    for k, x in list(v.items()):
        if isinstance(x, dict):
            v[k] = secure(x, False, say)
        elif isinstance(x, list):
            v[k] = [secure(it, False, say) for it in x]
    return v


def secure_spec(spec):
    spec.pop("allowScripts", None)
    for c in spec.get("chapters") or [{"scenes": spec.get("scenes") or []}]:
        for sc in c.get("scenes", []):
            v = sc.get("visual")
            if isinstance(v, dict) and v.get("type") == "html":
                sc["visual"] = v = fallback(sc.get("say", ""))
            if isinstance(v, dict):
                sc["visual"] = v = secure(v, trusted=v.get("type") == "image", say=sc.get("say", ""))
                if (v.get("type") == "manim" and not v.get("template")) or (v.get("type") in ("image", "video", "clip") and not v.get("src") and not v.get("frames")):
                    sc["visual"] = secure(v.get("fallback") or fallback(sc.get("say", "")))
    return spec

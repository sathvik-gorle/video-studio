"""Visual catalog for the director: what visuals exist, when to use them, and a JSON schema for each.

Source of truth is engine/runtime/catalog.json (VISUALS, contract 5). Until it exists, the table in
skills/video-studio/references/spec.md is parsed. A built-in table of precise schemas for the core types is
always used for structured output, because a local model needs exact shapes; catalog.json adds new types,
`use_for` text, `robust_for_local` flags and themes/voices.
"""
import json
import re
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
REPO = ENGINE.parent
CATALOG_JSON = ENGINE / "runtime" / "catalog.json"
SPEC_MD = REPO / "skills" / "video-studio" / "references" / "spec.md"

S = {"type": "string"}
N = {"type": "number"}
CUE = {"type": "string", "description": "exact words copied from this scene's narration"}


def obj(props, req=(), **kw):
    return {"type": "object", "properties": props, "required": list(req), **kw}


def arr(items, lo=None, hi=None):
    a = {"type": "array", "items": items}
    if lo is not None:
        a["minItems"] = lo
    if hi is not None:
        a["maxItems"] = hi
    return a


# type -> (schema, use_for, teaching role). Text limits are enforced by validate.py, not the schema.
BUILTIN = {
    "title": (obj({"kicker": S, "title": S, "subtitle": S}, ["title"]),
              "opening hook frame or a chapter opener"),
    "statement": (obj({"text": S, "sub": S}, ["text"]),
                  "one big idea, a definition, the motivating question, a punchline; mark the key phrase with ==double equals=="),
    "bullets": (obj({"heading": S, "items": arr(obj({"text": S, "sub": S, "cue": CUE}, ["text"]), 2, 5), "numbered": {"type": "boolean"}},
                    ["heading", "items"]),
                "2-5 short parallel points, properties, rules"),
    "stat": (obj({"heading": S, "stats": arr(obj({"value": N, "prefix": S, "suffix": S, "decimals": {"type": "integer"}, "label": S, "cue": CUE},
                                                 ["value", "label"]), 1, 3)}, ["stats"]),
             "a number worth feeling (only numbers stated in the sources)"),
    "chart": (obj({"chart": {"type": "string", "enum": ["bar", "hbar", "line", "donut"]}, "heading": S, "suffix": S, "prefix": S,
                   "data": arr(obj({"label": S, "value": N, "highlight": {"type": "boolean"}, "cue": CUE}, ["label", "value"]), 2, 8),
                   "labels": arr(S, 2, 12),
                   "series": arr(obj({"name": S, "values": arr(N, 2, 12)}, ["name", "values"]), 1, 3),
                   "note": S}, ["chart", "heading"]),
              "comparing amounts (bar/hbar), parts of a whole (donut), change over time (line with labels+series)"),
    "compare": (obj({"heading": S, "left": obj({"title": S, "items": arr(S, 1, 4), "tone": {"type": "string", "enum": ["good", "bad", "neutral"]}}, ["title", "items"]),
                     "right": obj({"title": S, "items": arr(S, 1, 4), "tone": {"type": "string", "enum": ["good", "bad", "neutral"]}}, ["title", "items"]),
                     "vs": S}, ["heading", "left", "right"]),
                "A vs B, wrong vs right, common mistake vs fix, before/after"),
    "timeline": (obj({"heading": S, "events": arr(obj({"date": S, "title": S, "text": S, "cue": CUE}, ["date", "title"]), 2, 6)}, ["heading", "events"]),
                 "history, ordered events, phases"),
    "flow": (obj({"heading": S, "steps": arr(obj({"title": S, "text": S, "icon": S, "cue": CUE}, ["title"]), 2, 5)}, ["heading", "steps"]),
             "a process or algorithm step by step, cause and effect, a worked example's steps"),
    "diagram": (obj({"heading": S,
                     "nodes": arr(obj({"id": S, "label": S, "sub": S, "x": N, "y": N, "style": {"type": "string", "enum": ["accent", "solid", "plain"]}, "cue": CUE},
                                      ["id", "label"]), 2, 7),
                     "edges": arr(obj({"from": S, "to": S, "label": S, "cue": CUE}, ["from", "to"]), 0, 10)}, ["heading", "nodes", "edges"]),
                "a system of parts and their relationships, a structure (tree, graph, class hierarchy)"),
    "quote": (obj({"text": S, "by": S, "role": S}, ["text", "by"]),
              "a sentence quoted word for word from the source"),
    "equation": (obj({"heading": S, "latex": S, "caption": S, "notes": arr(obj({"text": S, "cue": CUE}, ["text"]), 0, 4)}, ["latex"]),
                 "a formula, then what each part means"),
    "code": (obj({"heading": S, "lang": S, "code": S, "highlight": arr(obj({"line": {"type": "integer"}, "cue": CUE}, ["line"]), 0, 4)}, ["code"]),
             "a short code snippet (max ~14 lines) walked through line by line"),
    "cards": (obj({"heading": S, "items": arr(obj({"icon": S, "title": S, "text": S, "cue": CUE}, ["title"]), 2, 6)}, ["heading", "items"]),
              "categories, options, tips, a set of related terms"),
    "checklist": (obj({"heading": S, "items": arr(S, 2, 6)}, ["heading", "items"]),
                  "chapter recap, what to remember, study checklist"),
    "rank": (obj({"rank": {"type": "integer"}, "title": S, "text": S}, ["rank", "title"]), "top-N countdown items"),
    "outro": (obj({"title": S, "subtitle": S, "cta": S}, ["title"]), "the final frame: the one takeaway"),
    "page": (obj({"source": S, "page": {"type": "integer"}, "heading": S, "caption": S}, ["source", "page"]),
             "show the actual source page (slide, textbook page, paper figure) while explaining it"),
}

# Precise schemas for VISUALS' teaching types; used only when catalog.json lists the type.
EXTRA = {
    "quiz": obj({"question": S, "choices": arr(S, 2, 4), "answer": {"type": "integer", "description": "0-based index of the right choice"},
                 "explain": S, "countdown": {"type": "integer"}}, ["question", "choices", "answer"]),
    "definition": obj({"term": S, "text": S, "example": S}, ["term", "text"]),
    "example": obj({"heading": S, "problem": S, "steps": arr(obj({"text": S, "why": S, "cue": CUE}, ["text"]), 1, 6), "answer": S}, ["problem", "steps"]),
    "recap": obj({"heading": S, "items": arr(obj({"title": S, "text": S}, ["title"]), 2, 5)}, ["items"]),
    "chapter": obj({"title": S, "subtitle": S, "kicker": S}, ["title"]),
    "table": obj({"heading": S, "columns": arr(S, 1, 6), "rows": arr(arr(S, 1, 6), 1, 8)}, ["rows"]),
}

# Types a local model fills reliably. Others (html, image, manim, clip) are left to Claude or deterministic code.
LOCAL_SAFE = {"title", "statement", "bullets", "stat", "chart", "compare", "timeline", "flow", "diagram", "equation",
              "code", "cards", "checklist", "outro", "page", "quote", "rank"}
NEVER_LLM = {"html", "image", "clip", "rig2d", "skit2d", "stick"}  # assets/code, or retired (the 2D stick-figure skit type): never chosen by the scripter

DEFAULT_THEMES = {
    "chalk": {"look": "chalkboard, yellow chalk", "good_for": ["lecture", "explainer", "study"]},
    "paper": {"look": "warm paper, serif, rust ink", "good_for": ["paper", "history"]},
    "clean": {"look": "white, blue", "good_for": ["slides", "paper", "business"]},
    "finance": {"look": "black-green, emerald and gold", "good_for": ["finance"]},
    "space": {"look": "starfield, teal", "good_for": ["science"]},
    "sport": {"look": "charcoal, orange, condensed caps", "good_for": ["short", "sports"]},
    "midnight": {"look": "navy, violet and cyan", "good_for": ["tech"]},
    "neon": {"look": "black, pink and cyan", "good_for": ["short"]},
}
DEFAULT_VOICES = ["af_heart", "am_michael", "bf_emma", "bm_george", "af_bella", "am_fenrir", "am_puck"]


def _loose_schema(t):
    t = str(t or "").lower()
    if t.startswith(("array", "list", "[")) or t.endswith("[]"):
        return {"type": "array", "items": {}}
    if t in ("number", "float", "int", "integer"):
        return N
    if t in ("bool", "boolean"):
        return {"type": "boolean"}
    if t in ("object", "dict", "map"):
        return {"type": "object"}
    return S


def _parse_spec_md():
    """type -> {fields:[names], use_for} from the markdown table in spec.md."""
    out = {}
    if not SPEC_MD.exists():
        return out
    for line in SPEC_MD.read_text().splitlines():
        m = re.match(r"\|\s*`([a-z_]+)`\s*\|(.*)\|(.*)\|\s*$", line)
        if not m:
            continue
        typ, fields, use = m.group(1), m.group(2), m.group(3).strip()
        names = re.findall(r"`([a-zA-Z_]+)`", fields)
        out[typ] = {"fields": names, "use_for": use}
    return out


class Catalog:
    def __init__(self):
        self.types = {}  # type -> {"schema", "use_for", "robust", "example"}
        self.themes = dict(DEFAULT_THEMES)
        self.voices = list(DEFAULT_VOICES)
        self.source = "builtin"
        for t, (schema, use) in BUILTIN.items():
            self.types[t] = {"schema": schema, "use_for": use, "robust": t in LOCAL_SAFE, "example": None}
        md = _parse_spec_md()
        if md:
            self.source = "spec.md"
            for t, d in md.items():
                if t in NEVER_LLM:
                    continue
                if t not in self.types:
                    props = {f: S for f in d["fields"]}
                    self.types[t] = {"schema": obj(props, []), "use_for": d["use_for"], "robust": False, "example": None}
        self._add_manim()
        if CATALOG_JSON.exists():
            try:
                self._merge(json.loads(CATALOG_JSON.read_text()))
                self.source = "catalog.json"
            except Exception as e:
                print(f"[director] catalog.json unreadable ({e}); using spec.md", flush=True)
        # `page` is native when the catalog/spec lists it; otherwise the director emits an `image` of the page
        self.native_page = "page" in md or "page" in self._catalog_types

    _catalog_types = set()
    manim_docs = {}

    def _add_manim(self):
        """Manim templates (INGEST's manim_lib) as a visual type, when prebuild can render them."""
        cat = ENGINE / "manim_lib" / "catalog.py"
        tpl = ENGINE / "manim_lib" / "templates.py"
        if not (cat.exists() and tpl.exists() and (ENGINE / "prebuild.py").exists()):
            return
        ns = {}
        try:
            exec(compile(cat.read_text(), str(cat), "exec"), ns)  # plain dicts, no manim import
        except Exception:
            return
        classes = ns.get("CLASSES") or {}
        src = tpl.read_text()
        for name, cls in classes.items():
            m = re.search(r"class\s+" + cls + r"\b.*?\n\s+\"\"\"(.*?)\"\"\"", src, re.S)
            self.manim_docs[name] = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        if not self.manim_docs:
            return
        schema = obj({"template": {"type": "string", "enum": sorted(self.manim_docs)}, "heading": S,
                      "args": {"type": "object", "description": "template arguments (see the template's args list)"}}, ["template", "args"])
        self.types["manim"] = {"schema": schema, "robust": True, "example": None,
                               "use_for": "an animated math/CS visualization when one of these templates fits exactly: " + ", ".join(sorted(self.manim_docs))}

    def _merge(self, cat):
        vis = cat.get("visuals") or cat.get("types") or []
        if isinstance(vis, dict):
            vis = [dict(v, type=k) for k, v in vis.items()]
        self._catalog_types = set()
        for v in vis:
            t = v.get("type")
            if not t:
                continue
            self._catalog_types.add(t)
            cur = self.types.get(t) if t in BUILTIN else None  # spec.md-derived guesses are replaced by catalog fields
            fields = v.get("fields") or {}
            if t in EXTRA and t not in BUILTIN:
                cur = self.types[t] = {"schema": json.loads(json.dumps(EXTRA[t])), "use_for": "", "robust": True, "example": None}
            if cur is None:
                if t in NEVER_LLM:
                    continue
                props, req = {}, []
                for name, f in fields.items():
                    f = f if isinstance(f, dict) else {"type": f}
                    props[name] = _loose_schema(f.get("type"))
                    if f.get("desc"):
                        props[name] = dict(props[name], description=str(f["desc"])[:120])
                    if f.get("required"):
                        req.append(name)
                cur = self.types[t] = {"schema": obj(props, req), "use_for": "", "robust": False, "example": None}
            else:
                for name, f in fields.items():  # add fields the builtin schema lacks
                    if name not in cur["schema"]["properties"]:
                        f = f if isinstance(f, dict) else {"type": f}
                        cur["schema"]["properties"][name] = _loose_schema(f.get("type"))
            if v.get("use_for"):
                cur["use_for"] = v["use_for"] if isinstance(v["use_for"], str) else "; ".join(v["use_for"])
            verbs = v.get("robust_verbs") or v.get("verbs")
            acts = cur.get("schema", {}).get("properties", {}).get("actions")
            if verbs and isinstance(acts, dict):  # verb vocabulary as an enum, so the model cannot invent verbs
                acts["items"] = {"type": "object", "properties": {"who": {"type": "string"}, "do": {"type": "string", "enum": list(verbs)},
                                                                  "text": {"type": "string"}, "cue": {"type": "string"}}, "required": ["do"]}
            if "robust_for_local" in v:
                cur["robust"] = bool(v["robust_for_local"]) and t not in NEVER_LLM
            if v.get("example"):
                cur["example"] = v["example"]
        th = cat.get("themes")
        if th:
            if isinstance(th, dict):
                th = [dict(v, name=k) for k, v in th.items()]
            self.themes = {x["name"]: x for x in th if x.get("name")}
        self.theme_aliases = dict(cat.get("theme_aliases") or {})
        vo = cat.get("voices")
        if vo:
            self.voices = [x if isinstance(x, str) else x.get("name") or x.get("id") for x in vo]

    theme_aliases = {}

    def theme_name(self, text, default=None):
        """First real theme named in free text like "finance or clean (dark variant ok)"; else default."""
        for w in re.findall(r"[a-z][a-z0-9_-]*", str(text or "").lower()):
            if w in self.themes:
                return w
            if w in self.theme_aliases:
                return self.theme_aliases[w] if isinstance(self.theme_aliases[w], str) else w
        return default

    def allowed(self, mode, has_pages=False, local=True):
        out = []
        for t, d in self.types.items():
            if t in NEVER_LLM:
                continue
            if local and not d["robust"]:
                continue
            if t in ("page", "figure") and not has_pages:
                continue
            if t == "rank" and mode != "short":
                continue
            if t == "manim" and mode in ("short", "slides"):
                continue
            if t == "quote" and mode in ("explainer", "short"):
                continue  # no sources → no quotes (they would be invented)
            out.append(t)
        return out

    def menu(self, types):
        return "\n".join(f"- {t}: {self.types[t]['use_for']}" for t in types)

    def schema(self, t):
        return self.types[t]["schema"]

    def example(self, t):
        return self.types[t].get("example")


_CAT = None


def get():
    global _CAT
    if _CAT is None:
        _CAT = Catalog()
    return _CAT

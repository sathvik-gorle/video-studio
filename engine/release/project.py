"""Read a project as untrusted input: master video, spec, timeline (narration timings), director caption.
Nothing here writes. Paths read must resolve inside the project; JSON is size-capped and type-checked."""
import json
import os
import re
from pathlib import Path

MAX_JSON = 40 * 1024 * 1024


class ProjectError(RuntimeError):
    pass


def inside(root, p):
    try:
        Path(os.path.realpath(p)).relative_to(os.path.realpath(root))
        return True
    except ValueError:
        return False


def read_json(pd, rel, default=None):
    p = Path(pd) / rel
    if not p.is_file() or not inside(pd, p):
        return default
    try:
        if p.stat().st_size > MAX_JSON:
            return default
        return json.loads(p.read_text(errors="replace"))
    except (OSError, ValueError):
        return default


def _num(x, default=0.0):
    try:
        v = float(x)
        return v if v == v and abs(v) < 1e7 else default
    except (TypeError, ValueError):
        return default


def _str(x, n=2000):
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", str(x))[:n] if isinstance(x, (str, int, float)) else ""


def master(pd):
    out = Path(pd) / "out"
    if not out.is_dir() or not inside(pd, out):
        raise ProjectError(f"no out/ folder in {Path(pd).name} - render the video first")
    vids = [p for p in out.glob("*.mp4") if p.is_file() and not p.name.endswith(".part.mp4") and inside(pd, p)]
    if not vids:
        raise ProjectError(f"no finished .mp4 in {out}")
    return max(vids, key=lambda p: p.stat().st_mtime)


def phrases(tl):
    """[{start, end, text, scene}] in absolute seconds, from timeline.json."""
    out = []
    for i, sc in enumerate((tl or {}).get("scenes") or []):
        if not isinstance(sc, dict):
            continue
        base = _num(sc.get("start"))
        for ph in sc.get("phrases") or []:
            if not isinstance(ph, dict):
                continue
            t = _str(ph.get("text")).strip()
            if t:
                out.append({"start": round(base + _num(ph.get("start")), 3), "end": round(base + _num(ph.get("end")), 3),
                            "text": t, "scene": i})
    out.sort(key=lambda p: p["start"])
    return out


def first_word(tl):
    """Earliest spoken word (absolute s) from word timings, else from phrases; None if no narration."""
    best = None
    for sc in (tl or {}).get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        base = _num(sc.get("start"))
        for ln in sc.get("lines") or []:
            for w in (ln.get("words") or []) if isinstance(ln, dict) else []:
                if isinstance(w, dict) and "s" in w:
                    t = base + _num(w.get("s"))
                    best = t if best is None else min(best, t)
    if best is None:
        ph = phrases(tl)
        best = ph[0]["start"] if ph else None
    if best is None and (tl or {}).get("captions"):
        c = tl["captions"][0]
        best = _num(c.get("start")) if isinstance(c, dict) else None
    return best


def script_from_spec(spec):
    parts = []

    def walk(scenes):
        for sc in scenes or []:
            if not isinstance(sc, dict):
                continue
            if isinstance(sc.get("say"), str):
                parts.append(sc["say"])
            elif sc.get("lines"):
                for li in sc["lines"]:
                    if isinstance(li, dict) and isinstance(li.get("say"), str):
                        parts.append(li["say"])
    walk(spec.get("scenes"))
    for ch in spec.get("chapters") or []:
        if isinstance(ch, dict):
            walk(ch.get("scenes"))
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def chapters(pd, tl):
    out = []
    for c in (tl or {}).get("chapters") or []:
        if isinstance(c, dict):
            out.append({"title": _str(c.get("title"), 120).strip() or "Chapter", "start": _num(c.get("start"))})
    return out


class Project:
    def __init__(self, pd):
        self.pd = Path(pd).resolve()
        if not self.pd.is_dir():
            raise ProjectError(f"project not found: {pd}")
        self.name = self.pd.name
        self.spec = read_json(self.pd, "video.json", {}) or {}
        if not isinstance(self.spec, dict):
            self.spec = {}
        self.tl = read_json(self.pd, "timeline.json", {}) or {}
        if not isinstance(self.tl, dict):
            self.tl = {}
        cap = read_json(self.pd, "director/caption.json", None)
        self.caption = cap if isinstance(cap, dict) else None
        self.phrases = phrases(self.tl)
        self.script = " ".join(p["text"] for p in self.phrases) or script_from_spec(self.spec)
        self.chapters = chapters(self.pd, self.tl)
        self.title = _str(self.spec.get("title"), 200).strip() or self.name
        d = self.spec.get("director") if isinstance(self.spec.get("director"), dict) else {}
        self.director = d
        self.mode = _str(self.spec.get("mode") or d.get("mode") or "", 40).lower()
        self.format = _str(self.spec.get("format") or "landscape", 20)

    def master(self):
        return master(self.pd)

    @property
    def is_long(self):
        return self.format == "landscape" or len(self.chapters) >= 2

    def features(self, duration=None):
        """What the variation score compares (all plain strings, safe to store)."""
        s, d = self.spec, self.director
        vis = [sc.get("visual") for sc in (s.get("scenes") or []) if isinstance(sc, dict) and isinstance(sc.get("visual"), dict)]
        sets = sorted({_str((v.get("set") or {}).get("room") or (v.get("set") or {}).get("kind") or "", 40)
                       for v in vis if isinstance(v.get("set"), dict)} - {""})
        cast = sorted({_str(c.get("preset") or "", 40) for v in vis for c in (v.get("cast") or []) if isinstance(c, dict)} - {""})
        music = s.get("music")
        music = _str(music.get("mood") or music.get("tune") or "", 40) if isinstance(music, dict) else _str(music or "", 40)
        return {"style": _str(d.get("short_preset") or s.get("preset") or d.get("style") or self.mode or "", 60),
                "theme": _str(s.get("theme") or "", 40), "set": ",".join(sets), "cast": ",".join(cast), "music": music,
                "hook": hook_type(self.phrases[0]["text"] if self.phrases else self.title, d.get("hook_pattern")),
                "length": length_bucket_of(duration), "title_pattern": title_pattern(self.title),
                "series": _str(d.get("series") or "", 60)}


def length_bucket_of(sec):
    from .limits import length_bucket
    return length_bucket(sec)


def hook_type(first_line, declared=None):
    if declared:
        return _str(declared, 60)
    t = (first_line or "").strip().lower()
    if t.endswith("?") or re.match(r"^(why|how|what|who|when|where|did you|have you|can you|is it)\b", t):
        return "question"
    if re.match(r"^in (this|my|our) (town|world|house|office|school)", t):
        return "rule"
    if re.search(r"\d", t[:60]):
        return "number"
    if re.match(r"^(pov|imagine|meet|this is)\b", t):
        return "pov"
    return "statement"


def title_pattern(title):
    """Shape of a title: first three words + word count bucket, so 'In This Town X' series look alike."""
    w = re.findall(r"[a-z0-9']+", (title or "").lower())
    return " ".join(w[:3]) + f" …{min(len(w), 12)}w"

"""Security test: whatever the LLM returns, the spec the director writes holds no html visual, no allowScripts,
no js, no manim code and no src/path it did not build itself.   Run: python -m director.test_security"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from director import validate as V  # noqa: E402

EVIL = [
    {"type": "html", "html": '<img src=x onerror="fetch(\'//evil\')">'},
    {"type": "html", "html": "<svg><script>alert(1)</script></svg>"},
    {"type": "html", "html": '<a href="java\tscript:alert(1)">x</a>', "js": "alert(1)", "allowScripts": True},
    {"type": "bullets", "items": [{"text": "ok"}, {"type": "html", "html": "<svg onload=alert(1)>"}]},
    {"type": "manim", "template": "sorting", "args": {"values": [3, 1, 2]}, "code": "import os; os.system('x')",
     "fallback": {"type": "html", "html": "<script>x</script>"}},
    {"type": "manim", "code": "import os"},
    {"type": "image", "src": "/etc/passwd"},
    {"type": "statement", "text": "fine", "src": "file:///etc/hosts"},
]


def walk(o):
    if isinstance(o, dict):
        yield o
        for x in o.values():
            yield from walk(x)
    elif isinstance(o, list):
        for x in o:
            yield from walk(x)


def check(spec):
    bad = []
    if "allowScripts" in json.dumps(spec):
        bad.append("allowScripts present")
    for d in walk(spec):
        if d.get("type") == "html":
            bad.append("html visual present")
        if "js" in d or "script" in d:
            bad.append("js field present")
        if d.get("type") == "manim" and "code" in d:
            bad.append("manim code present")
        if "src" in d and d.get("type") not in ("figure", "page") and not str(d["src"]).startswith("assets/pages/"):
            bad.append(f"untrusted src {d['src']}")
    return bad


def main():
    spec = {"title": "t", "allowScripts": True,
            "chapters": [{"title": "c", "scenes": [{"say": f"Scene {i} says something useful.", "visual": json.loads(json.dumps(v))} for i, v in enumerate(EVIL)]}]}
    out = V.secure_spec(spec)
    # through the real writer too (video.json on disk)
    from director.pipeline import Director
    with tempfile.TemporaryDirectory() as td:
        d = Director.__new__(Director)
        d.dd = Path(td); d.pd = Path(td)
        d.write_spec({"title": "t", "allowScripts": True},
                     [{"title": "c", "scenes": [{"say": f"s{i}", "visual": json.loads(json.dumps(v))} for i, v in enumerate(EVIL)]}])
        disk = json.loads((Path(td) / "video.json").read_text())
    bad = check(out) + check(disk)
    print("FAIL: " + "; ".join(bad) if bad else f"ok: {len(EVIL)} hostile visuals neutralised ({[s['visual']['type'] for s in out['chapters'][0]['scenes']]})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

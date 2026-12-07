"""Security tests for the manim bridge + prebuild static-asset handling (spec is untrusted input).

    ~/VideoStudio/.venv/bin/python engine/manim_lib/test_security.py

Covers: raw manim `code` without allowScripts -> fallback and nothing executed; template-arg code injection
(math expressions, LaTeX primitives, non-JSON args); remote/absolute/.. srcs for figure/image/page, including ones
nested in a failing manim scene's fallback. Runs in a temp project; no network.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ENGINE), str(ENGINE / "ext")]

import prebuild  # noqa: E402
import manim_clip as mc  # noqa: E402
from manim_lib import safemath  # noqa: E402

FAILS = []


def check(cond, what):
    print(("ok    " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def project():
    pd = Path(tempfile.mkdtemp(prefix="studio-sec-"))
    (pd / "sources" / "figures").mkdir(parents=True)
    from PIL import Image
    Image.new("RGB", (40, 30), (10, 20, 30)).save(pd / "sources" / "figures" / "ok.png")
    (pd / "timeline.json").write_text(json.dumps({"scenes": [{"id": f"s{i}", "dur": 1.0, "phrases": [], "cues": {}}
                                                             for i in range(1, 9)]}))
    return pd, pd / "render"


def all_srcs(x, out):
    if isinstance(x, dict):
        if "src" in x:
            out.append(x["src"])
        for y in x.values():
            all_srcs(y, out)
    elif isinstance(x, list):
        for y in x:
            all_srcs(y, out)
    return out


def test_code_gate():
    pd, rd = project()
    marker = pd / "EXECUTED"
    code = (f"open({str(marker)!r}, 'w').write('x')\n"
            "class Evil(StudioScene):\n    def construct(self):\n        self.wait(1)\n")
    spec = {"scenes": [{"id": "s1", "visual": {"type": "manim", "code": code, "heading": "Evil scene"}}]}
    prebuild.prebuild(spec, pd, rd)
    v = spec["scenes"][0]["visual"]
    check(v["type"] == "statement" and "allowScripts" in v.get("_manim_error", ""), "manim code w/o allowScripts -> fallback statement")
    check(not marker.exists(), "manim code w/o allowScripts -> nothing executed")
    check(not list((pd / "cache" / "manim").glob("*/scene.py")) if (pd / "cache" / "manim").exists() else True,
          "manim code w/o allowScripts -> no scene file written")
    try:
        mc.validate_visual({"code": code}, allow_code=True)
        check(True, "validate_visual accepts code when allowScripts is true")
    except Exception as e:
        check(False, f"validate_visual with allow_code: {e}")
    shutil.rmtree(pd)


def test_template_injection():
    bad_fns = ["__import__('os').system('touch /tmp/pwn')", "().__class__.__bases__[0].__subclasses__()",
               "x.__class__", "open('/etc/passwd')", "eval('1')", "(lambda: 1)()", "[x for x in (1,)]",
               "'a'*10", "sin.__globals__", "x if x else 1", "getattr(x, 'real')", "9**9**9**9**9 + exec"]
    for f in bad_fns:
        try:
            mc.validate_visual({"template": "function_plot", "args": {"fn": f}})
            check(False, f"fn rejected: {f}")
        except mc.ManimError:
            check(True, f"fn rejected: {f}")
    f = safemath.make_fn("x**2 - 3*sin(x) + e^x", ("x",))
    check(abs(f(0.0) - 1.0) < 1e-9, "safe math still evaluates x**2 - 3*sin(x) + e^x")
    import time
    t0 = time.time(); safemath.make_fn("9**9**9**9", ("x",))(0)
    check(time.time() - t0 < 1, "huge power does not hang (floats only)")
    for bad in [{"fn": {"__class__": 1}}, {"title": float("nan")}, {"x": object()}]:
        try:
            mc.validate_visual({"template": "function_plot", "args": bad})
            ok = False
        except mc.ManimError:
            ok = True
        check(ok, f"non-JSON / non-math args rejected: {str(bad)[:40]}")
    try:
        mc.scene_source({"template": "../../evil"})
        check(False, "unknown template rejected")
    except mc.ManimError:
        check(True, "unknown template name rejected (catalog only)")
    # build_file embeds args only as a quoted JSON string literal
    src = mc.build_file("", 1, {"x\"); import os #": 1}, {"bg": "#000"}, {"t": "\"\"\")\nimport os\n"}, [], 64, 64, 30)
    check("\nimport os" not in src.replace("import os\\n", ""), "args/cues cannot break out of the generated header")
    import manim_lib
    bad_tex = [r"\input{/etc/passwd}", r"\immediate\write18{ls}", r"\catcode`\^=7", "^^5cinput", r"\csname input\endcsname",
               r"\makeatletter\@@input /etc/passwd \makeatother", r"\begin{filecontents}{x.tex}\end{filecontents}",
               r"\expandafter\input\string", r"\ExplSyntaxOn", r"\begin{verbatim}x\end{verbatim}", r"\def\x{1}",
               r"\csname@input\endcsname", r"\text{\@input{a}}", r"\lowercase{\INPUT}", r"\^^5c", "x # y", "a % b"]
    for tex in bad_tex:
        try:
            manim_lib.safe_latex(tex)
            check(False, f"LaTeX rejected: {tex}")
        except manim_lib.LatexRejected as e:
            check(True, f"LaTeX rejected: {tex}  ({e})")
    for tex in [r"\frac{a}{b} + \sum_{i=1}^{n} x_i", r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}",
                r"\left( \mathbb{R}^n \right) \to \operatorname{softmax}(x)", r"\begin{cases} 1 & x>0 \\ 0 & \text{else} \end{cases}",
                r"\hat{y} = \sigma(W\,x + b)", r"\lim_{n \to \infty} \left(1+\frac{1}{n}\right)^n = e"]:
        try:
            manim_lib.safe_latex(tex); check(True, f"math LaTeX accepted: {tex}")
        except manim_lib.LatexRejected as e:
            check(False, f"math LaTeX accepted: {tex} ({e})")
    from manim import Text
    check(isinstance(manim_lib.M(r"\makeatletter\@@input /etc/passwd"), Text), "rejected LaTeX falls back to text (scene keeps going)")


def test_tex_paranoid():
    """TeX runs with openin_any/openout_any=p, shell_escape=f, -no-shell-escape. Checked against the real TeX install
    *without* the sandbox, so paranoid mode is the only defence; then the absolute-path read is retried in the sandbox."""
    import subprocess
    bins = mc.tex_bin_dirs()
    if not bins:
        print("skip  TeX paranoid-mode tests (no LaTeX install)")
        return
    base = Path.home() / "VideoStudio" / "projects" / "test-ingest-sec"   # under /Users, like real secrets
    base.mkdir(parents=True, exist_ok=True)
    td = Path(tempfile.mkdtemp(prefix="tex-", dir=base))
    sub = td / "w"; sub.mkdir()
    out_abs = td / "OUT.tex"
    secret = td / "secret.tex"                       # absolute path outside the TeX working dir
    secret.write_text("\\message{SECRET-WAS-READ}\n")
    (sub / "t.tex").write_text("\\documentclass{article}\\begin{document}"
                               f"\\input{{{secret}}}\\input{{/etc/passwd}}"
                               f"\\immediate\\openout5={out_abs}\\immediate\\write5{{x}}\\immediate\\closeout5"
                               "\\immediate\\write18{touch W18}x\\end{document}\n")
    env = {"PATH": f"{bins[0]}:/usr/bin:/bin", "HOME": str(sub), "openin_any": "p", "openout_any": "p",
           "shell_escape": "f", "TEXMFOUTPUT": str(sub)}
    cmd = [str(bins[0] / "latex"), "-no-shell-escape", "-interaction=nonstopmode", "t.tex"]
    subprocess.run(cmd, cwd=sub, env=env, capture_output=True, timeout=120)
    logt = (sub / "t.log").read_text(errors="ignore")
    check(not out_abs.exists() and "can't write on file" in logt, "paranoid only: \\openout to an absolute path refused")
    check(not (sub / "W18").exists() and "write18 enabled" not in logt, "paranoid only: shell escape disabled")
    leaked = "SECRET-WAS-READ" in logt
    print(f"info  paranoid only: \\input of an absolute path {'IS STILL READ (TeX Live p mode allows absolute reads)' if leaked else 'refused'}"
          " -> the allowlist (no \\input) and the sandbox are the defences")
    if mc.sandbox_available():
        (sub / "t.log").unlink()
        subprocess.run(mc._sandbox_argv(cmd, sub), cwd=sub, env=env, capture_output=True, timeout=120)
        logt = (sub / "t.log").read_text(errors="ignore") if (sub / "t.log").exists() else ""
        check("SECRET-WAS-READ" not in logt and "(/etc/passwd" not in logt,
              "sandboxed: absolute \\input of a home-dir file and /etc/passwd not readable")
    shutil.rmtree(td)
    # manim's own compile command gets -no-shell-escape
    import manim_lib
    manim_lib.tex_paranoid()
    from manim.utils import tex_file_writing as tfw
    cmd = tfw.make_tex_compilation_command("latex", ".dvi", Path("a.tex"), Path("."))
    check("-no-shell-escape" in cmd, f"manim TeX command has -no-shell-escape ({cmd[:2]})")


def test_fail_closed():
    real = mc.sandbox_available
    mc.sandbox_available = lambda: False
    try:
        mc.validate_visual({"code": "class X(Scene): pass"}, allow_code=True)
        check(False, "raw code refused when sandbox-exec is unavailable (even with allowScripts)")
    except mc.ScriptsDisabled:
        check(True, "raw code refused when sandbox-exec is unavailable (even with allowScripts)")
    finally:
        mc.sandbox_available = real
    check(isinstance(mc.sandbox_available(), bool), f"sandbox_available() helper exposed ({mc.sandbox_available()})")


def test_remote_and_paths():
    pd, rd = project()
    spec = {"scenes": [
        {"id": "s1", "visual": {"type": "figure", "src": "https://example.com/x.png"}},
        {"id": "s2", "visual": {"type": "image", "src": "http://169.254.169.254/latest"}},
        {"id": "s3", "visual": {"type": "page", "source": "doc", "page": 1, "image": "https://evil/x.jpg"}},
        {"id": "s4", "visual": {"type": "image", "src": "file:///etc/hosts"}},
        {"id": "s5", "visual": {"type": "figure", "path": "figures/ok.png"}},
        {"id": "s6", "visual": {"type": "image", "src": "//evil.example/x.png"}},
        {"id": "s7", "visual": {"type": "manim", "code": "class X(Scene): pass", "fallback": {
            "type": "split", "left": {"type": "figure", "src": "/etc/hosts"},
            "right": {"type": "figure", "src": "../../x.jpg"}}}},
        {"id": "s8", "visual": {"type": "manim", "code": "class X(Scene): pass",
                                "fallback": {"type": "image", "src": "https://example.com/y.png"}}},
    ]}
    prebuild.prebuild(spec, pd, rd)
    vs = [s["visual"] for s in spec["scenes"]]
    srcs = all_srcs(spec, [])
    check(all(isinstance(s, str) and s.startswith("assets/") and ".." not in s for s in srcs),
          f"every remaining src is under assets/ ({srcs})")
    check(vs[0]["type"] == "statement", "figure https src refused")
    check(vs[1]["type"] == "statement", "image http src refused")
    check("image" not in vs[2], "page: spec-supplied image URL dropped")
    check(vs[3]["type"] == "statement", "image file:// src refused")
    check(vs[4]["type"] == "figure" and vs[4]["src"].startswith("assets/figures/"), "project-relative figure still works")
    check(vs[5]["type"] == "statement", "protocol-relative //host src refused")
    fb = vs[6]
    check(fb.get("left", {}).get("type") == "statement" and fb.get("right", {}).get("type") == "statement",
          "failing manim fallback: nested /etc/hosts and ../../x.jpg figures refused")
    copied = [p.name for p in rd.rglob("*") if p.is_file()]
    check("hosts" not in copied and "x.jpg" not in copied, f"nothing outside the project copied ({copied})")
    check(vs[7]["type"] == "statement", "failing manim fallback: remote image refused")
    shutil.rmtree(pd)


if __name__ == "__main__":
    test_code_gate()
    test_template_injection()
    test_tex_paranoid()
    test_fail_closed()
    test_remote_and_paths()
    print(f"\n{'ALL OK' if not FAILS else f'{len(FAILS)} FAILED'}")
    sys.exit(1 if FAILS else 0)

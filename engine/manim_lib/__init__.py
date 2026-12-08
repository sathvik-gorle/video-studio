"""manim_lib — helpers for 3Blue1Brown-style clips rendered by studio's prebuild.

Generated scene files start with:

    from manim import *
    import manim_lib as studio_lib
    from manim_lib import *
    DURATION, CUES, PHRASES, PALETTE, ARGS = ...
    studio_lib.setup(DURATION, CUES, PALETTE, ARGS, PHRASES)

Write scenes as `class MyScene(StudioScene)` and use:
    self.D            scene duration in seconds (from narration timing)
    self.cue("word")  seconds at which that cue phrase is spoken (None if unknown)
    self.at(t)        wait until scene time t (no-op if already past)
    self.beat(t, *anims, rt=1.0)   wait until t, then play anims (run_time clipped to fit)
    self.finish()     hold the last frame until DURATION
    self.P            palette dict: bg fg muted acc acc2 c3 c4 (flat colours only)
    T(text, size)     theme text;  M(latex, size)  math (MathTex when LaTeX exists, else Unicode text)
"""
import math
import os
import re
import shutil
import sys

from manim import (Scene, Text, MathTex, VGroup, config, Write, FadeIn, FadeOut, Create, UP, DOWN, LEFT,
                   RIGHT, ORIGIN, ManimColor, interpolate_color)

DURATION = 8.0
CUES = {}
PHRASES = []
PALETTE = {"bg": "#0b0f1a", "fg": "#f2f4fa", "muted": "#9aa3b8", "acc": "#7c6cff", "acc2": "#33d6ff",
           "c3": "#ff7ab6", "c4": "#ffd166"}
ARGS = {}
FONT = "Helvetica Neue"
MONO = "Menlo"
_LATEX = None


def setup(duration=8.0, cues=None, palette=None, args=None, phrases=None):
    global DURATION, CUES, PALETTE, ARGS, PHRASES
    DURATION = float(duration or 8.0)
    CUES = dict(cues or {})
    global FONT
    PALETTE = {**PALETTE, **{k: v for k, v in (palette or {}).items() if isinstance(v, str) and v.startswith("#")}}
    FONT = resolve_font(palette or {}) or FONT
    ARGS = dict(args or {})
    PHRASES = list(phrases or [])
    config.background_color = PALETTE["bg"]
    tex_paranoid()


_KATEX_FONTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "runtime", "vendor", "katex", "fonts")
_SERIF = ("serif", "iowan", "latin modern", "cmu", "new york", "caslon", "times", "georgia", "charter", "baskerville", "palatino")


def resolve_font(pal):
    """The theme's text font, as Pango can actually use it. Themes name CSS stacks ("KaTeX_Main, 'Latin Modern Roman',
    Georgia, serif"); Pango on macOS (CoreText) knows fewer families than fc-list, and an unknown name silently falls
    back to Helvetica. Walk the stack (palette "font_stack", then "font"/"font_display"): KaTeX_* families are
    registered from the runtime's vendored KaTeX woff2 files (so slate/midnight clips match the page), installed
    families are used as-is, and otherwise a serif stack falls back to an installed serif, a sans stack to sans."""
    try:
        import manimpango
        have = set(manimpango.list_fonts())
    except Exception:
        return pal.get("font")
    stack = [f.strip().strip("'\"") for f in str(pal.get("font_stack") or "").split(",") if f.strip()]
    stack += [f for f in (pal.get("font"), pal.get("font_display")) if f]
    for fam in stack:
        if fam in have:
            return fam
        if re.fullmatch(r"KaTeX_(Main|SansSerif)", fam):
            ok = False
            for style in ("Regular", "Bold", "Italic", "BoldItalic"):
                f = os.path.join(_KATEX_FONTS, f"{fam}-{style}.woff2")
                if os.path.isfile(f):
                    try:
                        ok = bool(manimpango.register_font(f)) or ok
                    except Exception:
                        pass
            if ok and fam in set(manimpango.list_fonts()):
                return fam
    serif = any(any(k in f.lower() for k in _SERIF) for f in stack if f.lower() != "sans-serif") and not any(
        f.lower() == "sans-serif" for f in stack)
    for fam in (("Charter", "Georgia", "Palatino", "Times New Roman") if serif else ("Avenir Next", "Helvetica Neue", "Helvetica")):
        if fam in have:
            return fam
    return pal.get("font")


def tex_paranoid():
    """TeX in paranoid mode for this process and its children: no reads of dotfiles/absolute/parent paths, no writes
    outside the output dir, no shell escape; and manim's compile command gets -no-shell-escape."""
    os.environ.update({"openin_any": "p", "openout_any": "p", "shell_escape": "f"})
    try:
        from manim.utils import tex_file_writing as tfw
        orig = getattr(tfw, "_studio_orig_cmd", None) or tfw.make_tex_compilation_command

        def cmd(tex_compiler, *a, **k):
            c = orig(tex_compiler, *a, **k)
            return c[:1] + ["-no-shell-escape"] + c[1:] if c and "-no-shell-escape" not in c else c
        tfw._studio_orig_cmd = orig
        tfw.make_tex_compilation_command = cmd
    except Exception as e:   # pragma: no cover — manim layout changed; env vars above still apply
        print(f"[studio] warning: could not add -no-shell-escape to manim's TeX command: {e}", file=sys.stderr)


def _norm(s):
    return re.sub(r"[^a-z0-9%$ ]+", "", str(s).lower().replace("-", " "))


def cue_time(name):
    """Seconds (scene-local) at which `name` is spoken: from CUES, else searched in the narration PHRASES."""
    if name is None:
        return None
    if isinstance(name, (int, float)):
        return float(name)
    if name in CUES:
        return float(CUES[name])
    nc = _norm(name).strip()
    for p in PHRASES:
        npt = _norm(p.get("text", ""))
        j = npt.find(nc) if nc else -1
        if j >= 0:
            return round(p["start"] + (p["end"] - p["start"]) * j / max(1, len(npt)), 3)
    return None


def has_latex():
    global _LATEX
    if _LATEX is None:
        _LATEX = bool(shutil.which("latex") and shutil.which("dvisvgm"))
    return _LATEX


def C(name):
    """Palette colour by name (or pass-through hex)."""
    return ManimColor(PALETTE.get(name, name))


def mix(a, b, t):
    return interpolate_color(C(a), C(b), t)


# ------------------------------------------------------------------ text / math
_UNI = [(r"\\left|\\right|\\displaystyle|\\,|\\;|\\!|\\quad|\\qquad", " "),
        (r"\\mathrm\{([^{}]*)\}|\\text\{([^{}]*)\}|\\mathbf\{([^{}]*)\}|\\operatorname\{([^{}]*)\}", None)]
_SYM = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "theta": "θ",
        "lambda": "λ", "mu": "μ", "pi": "π", "sigma": "σ", "tau": "τ", "phi": "φ", "omega": "ω", "Sigma": "Σ",
        "Delta": "Δ", "Omega": "Ω", "nabla": "∇", "partial": "∂", "infty": "∞", "sum": "∑", "prod": "∏", "int": "∫",
        "cdot": "·", "times": "×", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠",
        "approx": "≈", "equiv": "≡", "to": "→", "rightarrow": "→", "Rightarrow": "⇒", "iff": "⇔", "land": "∧",
        "wedge": "∧", "lor": "∨", "vee": "∨", "neg": "¬", "lnot": "¬", "oplus": "⊕", "in": "∈", "notin": "∉",
        "subseteq": "⊆", "cup": "∪", "cap": "∩", "forall": "∀", "exists": "∃", "emptyset": "∅", "pm": "±",
        "ldots": "…", "cdots": "⋯", "sqrt": "√", "mid": "|", "sim": "∼", "log": "log", "exp": "exp", "max": "max",
        "min": "min", "softmax": "softmax", "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉"}
_SUP = str.maketrans("0123456789+-=()niTkx", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵀᵏˣ")
_SUB = str.maketrans("0123456789+-=()ijknx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ᵢⱼₖₙₓ")


def latex_to_unicode(s):
    """Readable Unicode approximation of simple LaTeX (used when no LaTeX install is present)."""
    s = re.sub(r"\\begin\{[a-z*]+\}|\\end\{[a-z*]+\}|&|\\\\", " ", s)
    s = re.sub(_UNI[0][0], " ", s)
    s = re.sub(r"\\(?:mathrm|text|mathbf|operatorname|mathit|mathcal|boldsymbol)\{([^{}]*)\}", r"\1", s)
    for _ in range(3):
        s = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", lambda m: f"({m.group(1)})/({m.group(2)})" if len(m.group(1)) > 1 or len(m.group(2)) > 1 else f"{m.group(1)}/{m.group(2)}", s)
        s = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", s)
        s = re.sub(r"\\binom\{([^{}]*)\}\{([^{}]*)\}", r"C(\1,\2)", s)
    def sup(m):
        t = m.group(1) or m.group(2)
        return t.translate(_SUP) if all(c in "0123456789+-=()niTkx" for c in t) else "^(" + t + ")"
    def sub(m):
        t = m.group(1) or m.group(2)
        return t.translate(_SUB) if all(c in "0123456789+-=()ijknx" for c in t) else "_" + t
    s = re.sub(r"\^\{([^{}]*)\}|\^(\w)", sup, s)
    s = re.sub(r"_\{([^{}]*)\}|_(\w)", sub, s)
    s = re.sub(r"\\([A-Za-z]+)", lambda m: _SYM.get(m.group(1), m.group(1)), s)
    s = s.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", s).strip()


def T(text, size=36, color="fg", weight="NORMAL", font=None, **kw):
    """Theme text (Pango). size is in pixels at 1080p-equivalent."""
    return Text(str(text), font=font or FONT, font_size=size, color=C(color), weight=weight, **kw)


def CODE(text, size=26, color="fg"):
    return Text(str(text), font=MONO, font_size=size, color=C(color))


# ------------------------------------------------------------------ LaTeX allowlist (template args are untrusted)
_TEX_WORDS = set("""
alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi rho varrho
sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega
frac dfrac tfrac binom dbinom tbinom sqrt sum prod coprod int iint iiint oint lim limsup liminf sup inf max min
arg det dim exp ker gcd lcm log ln lg sin cos tan cot sec csc arcsin arccos arctan sinh cosh tanh Pr deg hom mod
bmod pmod
cdot times div pm mp ast star circ bullet oplus ominus otimes oslash odot cap cup sqcap sqcup vee wedge setminus
wr amalg land lor lnot neg
le leq ge geq ne neq lt gt equiv approx cong sim simeq propto prec succ preceq succeq ll gg subset supset subseteq
supseteq sqsubseteq sqsupseteq in ni notin mid nmid parallel perp vdash dashv models asymp doteq bowtie
leftarrow rightarrow Leftarrow Rightarrow leftrightarrow Leftrightarrow longleftarrow longrightarrow
Longleftarrow Longrightarrow longleftrightarrow Longleftrightarrow mapsto longmapsto to gets uparrow downarrow
Uparrow Downarrow updownarrow nearrow searrow swarrow nwarrow implies iff hookrightarrow hookleftarrow
rightleftharpoons
infty partial nabla forall exists nexists emptyset varnothing aleph hbar ell Re Im wp angle triangle top bot
prime backslash ldots cdots vdots ddots dots dotsb dotsc colon
hat check tilde acute grave dot ddot breve bar vec widehat widetilde overline underline overbrace underbrace
overrightarrow overleftarrow
mathbb mathcal mathbf mathrm mathit mathsf mathtt mathfrak boldsymbol text textbf textit textrm operatorname
displaystyle textstyle scriptstyle
left right big Big bigg Bigg bigl bigr Bigl Bigr biggl biggr
langle rangle lfloor rfloor lceil rceil lbrace rbrace vert Vert lvert rvert lVert rVert
quad qquad hspace phantom
begin end substack stackrel overset underset cancel boxed color
""".split())
_TEX_SYMBOLS = set(",;:! {}|\\&_#$%")            # control symbols: \, \; \: \! \  \{ \} \| \\ \& \_ \# \$ \%
_TEX_ENVS = {"aligned", "align*", "matrix", "pmatrix", "bmatrix", "Bmatrix", "vmatrix", "Vmatrix", "cases", "array",
             "smallmatrix", "gathered"}
_TEX_CS = re.compile(r"\\([A-Za-z]+|.)", re.S)


class LatexRejected(ValueError):
    pass


def safe_latex(latex):
    """Allowlist check for TeX from untrusted args: only known math control sequences, \\begin/\\end only for a fixed
    set of environments, no `@`, no `^^` escapes, no raw `#`/`%`, bounded length. Raises LatexRejected naming the
    offending token. (TeX also runs in paranoid mode — openin/openout_any=p, no shell escape — see setup().)"""
    s = str(latex)
    if len(s) > 2000:
        raise LatexRejected("LaTeX longer than 2000 chars")
    if "@" in s:
        raise LatexRejected("'@' is not allowed in LaTeX")
    if "^^" in s:
        raise LatexRejected("'^^' character escapes are not allowed in LaTeX")
    bare = _TEX_CS.sub(" ", s)
    for ch in "#%":
        if ch in bare:
            raise LatexRejected(f"raw '{ch}' is not allowed in LaTeX")
    if any(ord(c) < 32 and c not in "\n\t" for c in s):
        raise LatexRejected("control characters are not allowed in LaTeX")
    for m in _TEX_CS.finditer(s):
        name = m.group(1)
        if name.isalpha():
            if name not in _TEX_WORDS:
                raise LatexRejected(f"\\{name} is not an allowed math command")
            if name in ("begin", "end"):
                env = re.match(r"\s*\{([A-Za-z*]+)\}", s[m.end():])
                if not env or env.group(1) not in _TEX_ENVS:
                    raise LatexRejected(f"\\{name} only for environments: {', '.join(sorted(_TEX_ENVS))}")
        elif name not in _TEX_SYMBOLS:
            raise LatexRejected(f"control symbol \\{name!s} is not allowed")
    return s


def M(latex, size=48, color="fg", **kw):
    """Math: MathTex when LaTeX is installed and the string passes safe_latex(); otherwise (or if TeX fails) a
    Unicode rendering in italic serif, so a rejected formula never fails the scene."""
    ok = True
    try:
        safe_latex(latex)
    except LatexRejected as e:
        ok = False
        print(f"[studio] LaTeX rejected, using text: {e}", file=sys.stderr, flush=True)
    if ok and has_latex():
        try:
            return MathTex(latex, font_size=size, color=C(color), **kw)
        except Exception:
            pass
    return Text(latex_to_unicode(str(latex)[:2000]), font="Times New Roman", slant="ITALIC", font_size=size * 1.05,
                color=C(color))


def fit(mob, max_w=None, max_h=None):
    """Scale mob down to fit within the frame (or given limits)."""
    max_w = max_w or config.frame_width * .9
    max_h = max_h or config.frame_height * .8
    k = min(1, max_w / max(mob.width, 1e-6), max_h / max(mob.height, 1e-6))
    if k < 1:
        mob.scale(k)
    return mob


def schedule(n, names=None, lead=.4, tail=1.0, duration=None):
    """Start times for n beats: from CUES where a name is given and spoken, else evenly spaced."""
    D = float(duration or DURATION)
    span = max(.5, D - lead - tail)
    even = [lead + span * i / max(1, n) for i in range(n)]
    out = []
    for i in range(n):
        nm = names[i] if names and i < len(names) else None
        t = cue_time(nm) if nm else None
        out.append(float(t) if t is not None else even[i])
    for i in range(1, n):                     # keep monotone
        out[i] = max(out[i], out[i - 1] + .25)
    return out


class StudioScene(Scene):
    """Scene base: timing helpers bound to the narration."""

    def setup(self):
        self.D = DURATION
        self.cues = CUES
        self.P = PALETTE
        self.A = ARGS
        self.camera.background_color = C("bg")

    def now(self):
        return float(self.renderer.time)

    def cue(self, name, default=None):
        t = cue_time(name)
        return default if t is None else t

    def at(self, t):
        if t is None:
            return
        dt = float(t) - self.now()
        if dt > 1 / 60:
            self.wait(dt)

    def beat(self, t, *anims, rt=1.0, until=None):
        """Wait until t then play anims; run_time shrinks so the beat ends before `until` (or DURATION)."""
        self.at(t)
        end = min(until if until is not None else self.D, self.D) - .05
        run = max(.15, min(rt, end - self.now())) if end > self.now() else .15
        if anims:
            self.play(*anims, run_time=run)

    def finish(self):
        self.at(self.D)

    def title(self, text, size=40, color="fg"):
        t = T(text, size, color, weight="BOLD")
        fit(t, config.frame_width * .85)
        t.to_edge(UP, buff=.45)
        return t

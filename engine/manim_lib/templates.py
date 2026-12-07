"""Parameterized 3b1b-style templates. Each class reads its JSON args from manim_lib.ARGS.

Every template:
  * takes simple JSON args (see README.md), plus optional "title" and "cues"
  * paces its beats across DURATION (or onto spoken cue words via "cues")
  * uses only the palette (flat background, no gradients)
  * works without a LaTeX install (math falls back to Unicode text)
"""
import math
import random

import numpy as np
from manim import *  # noqa: F401,F403

import manim_lib as L
from manim_lib import StudioScene, T, M, CODE, C, mix, fit, schedule, has_latex
from manim_lib.catalog import CLASSES, ALIASES, resolve  # noqa: F401

SAFE = {k: getattr(np, k) for k in ("sin", "cos", "tan", "exp", "log", "sqrt", "abs", "tanh", "arctan", "sinh", "cosh",
                                     "floor", "ceil", "minimum", "maximum", "sign", "log2", "log10")}
SAFE.update({"pi": np.pi, "e": np.e, "ln": np.log, "relu": lambda x: np.maximum(0, x),
             "sigmoid": lambda x: 1 / (1 + np.exp(-x)), "max": np.maximum, "min": np.minimum})


def make_fn(expr, vars=("x",)):
    """Compile a math expression string like 'x**2 - 3*sin(x)'.
    eval is restricted on purpose: every name in the bytecode (attributes included) must be a whitelisted
    numpy function or a variable, builtins are empty and dunder access is refused. (Raw `code` manim
    visuals are full Python by design — this only keeps template args to plain math.)"""
    expr = str(expr).replace("^", "**")
    if "__" in expr or "import" in expr or "lambda" in expr or ";" in expr:
        raise ValueError(f"unsupported expression: {expr}")
    code = compile(expr, "<fn>", "eval")
    for name in code.co_names:
        if name not in SAFE and name not in vars:
            raise ValueError(f"unknown name '{name}' in expression {expr!r}")
    def f(*a):
        return float(eval(code, {"__builtins__": {}}, {**SAFE, **dict(zip(vars, a))}))
    return f


def place(group, top):
    """Fit a group into the content area (below the title if any) and centre it there."""
    y1 = (top.get_bottom()[1] - .3) if top is not None else config.frame_height / 2 - .35
    y0 = -config.frame_height / 2 + .35
    fit(group, config.frame_width * .92, y1 - y0)
    group.move_to([0, (y0 + y1) / 2, 0])
    return group


def _title(scene):
    if scene.A.get("title"):
        t = scene.title(scene.A["title"])
        scene.add(t)
        return t
    return None


def _cue(scene, key, default):
    """Template beat time: args.cues may map beat names to spoken cue phrases (or seconds)."""
    c = (scene.A.get("cues") or {})
    if isinstance(c, dict) and key in c:
        v = c[key]
        t = L.cue_time(v)
        if t is not None:
            return float(t)
    return default


# ============================================================================ 1. equation chain
class EquationChain(StudioScene):
    """args: steps [latex…], notes [str…] (optional, one per step), size, title, cues [cue phrase per step]"""

    def construct(self):
        A = self.A
        steps = A.get("steps") or ["a^2 + b^2 = c^2"]
        notes = A.get("notes") or []
        _title(self)
        names = A.get("cues") if isinstance(A.get("cues"), list) else None
        times = schedule(len(steps), names, lead=.3, tail=1.2)
        cur, note = None, None
        size = A.get("size", 72)
        for i, (s, t) in enumerate(zip(steps, times)):
            m = fit(M(s, size), config.frame_width * .86, config.frame_height * .45)
            m.move_to(UP * .2)
            nxt = times[i + 1] if i + 1 < len(times) else self.D - .3
            anims = []
            if cur is None:
                anims.append(Write(m))
            elif isinstance(cur, MathTex) and isinstance(m, MathTex):
                anims.append(TransformMatchingTex(cur, m, path_arc=.4))
            else:
                anims.append(TransformMatchingShapes(cur, m, path_arc=.4))
            nn = None
            if i < len(notes) and notes[i]:
                nn = fit(T(notes[i], 34, "muted"), config.frame_width * .8).next_to(m, DOWN, buff=.7)
                anims.append(FadeIn(nn, shift=UP * .2))
            if note is not None:
                self.at(t - .25)
                self.play(FadeOut(note), run_time=.25)
            self.beat(t, *anims, rt=1.4 if cur is None else 1.2, until=nxt)
            cur, note = m, nn
        box = SurroundingRectangle(cur, color=C("acc"), buff=.25, corner_radius=.12, stroke_width=4)
        self.beat(max(self.now() + .3, self.D - 1.0), Create(box), rt=.6)
        self.finish()


# ============================================================================ 2. function plot
class FunctionPlot(StudioScene):
    """args: fn 'x**2', x_range [a,b], y_range [c,d] (auto), mode plot|tangent|area|riemann|all,
    from/to (area bounds), tangent [x0,x1] (sweep), label (latex), title, cues {draw,tangent,area}"""

    def construct(self):
        A = self.A
        f = make_fn(A.get("fn", "x**2"))
        a, b = A.get("x_range", [-3, 3])[:2]
        xs = np.linspace(a, b, 200)
        ys = [f(x) for x in xs]
        lo, hi = A.get("y_range", [min(ys), max(ys)])[:2]
        pad = (hi - lo) * .1 or 1
        lo, hi = (lo - pad, hi + pad) if "y_range" not in A else (lo, hi)
        mode = A.get("mode", "all")
        top = _title(self)
        ax = Axes(x_range=[a, b, (b - a) / 10], y_range=[lo, hi, (hi - lo) / 8],
                  x_length=config.frame_width * .78, y_length=config.frame_height * (.66 if top else .74),
                  tips=False, axis_config={"color": C("muted"), "stroke_width": 2, "include_ticks": True})
        ax.move_to(DOWN * (.35 if top else 0))
        g = ax.plot(f, x_range=[a, b], color=C("acc"), stroke_width=5)
        lab = None
        if A.get("label"):
            lab = M(A["label"], 40, "acc").next_to(ax.c2p(b, f(b)), UL, buff=.15)
            fit(lab, config.frame_width * .35)
        t_draw = _cue(self, "draw", .3)
        self.beat(t_draw, Create(ax), rt=1.0)
        self.play(Create(g), *( [FadeIn(lab)] if lab else []), run_time=min(1.6, max(.5, self.D * .15)))
        rest = self.D - self.now() - .8
        if mode in ("tangent", "all"):
            x0, x1 = A.get("tangent", [a + (b - a) * .15, b - (b - a) * .15])[:2]
            xt = ValueTracker(x0)
            h = (b - a) * 1e-4
            def tline():
                x = xt.get_value()
                m = (f(x + h) - f(x - h)) / (2 * h)
                L_ = (b - a) * .18
                p0, p1 = ax.c2p(x - L_, f(x) - m * L_), ax.c2p(x + L_, f(x) + m * L_)
                return Line(p0, p1, color=C("acc2"), stroke_width=4)
            dot = always_redraw(lambda: Dot(ax.c2p(xt.get_value(), f(xt.get_value())), color=C("fg"), radius=.07))
            tl = always_redraw(tline)
            slope = always_redraw(lambda: T(f"slope = {(f(xt.get_value() + h) - f(xt.get_value() - h)) / (2 * h):+.2f}", 30, "acc2")
                                  .to_corner(DR, buff=.5))
            self.beat(_cue(self, "tangent", self.now() + .2), FadeIn(tl), FadeIn(dot), FadeIn(slope), rt=.5)
            span = rest * (.5 if mode == "all" else .85)
            self.play(xt.animate.set_value(x1), run_time=max(1, span), rate_func=smooth)
            if mode == "all":
                self.play(FadeOut(tl), FadeOut(dot), FadeOut(slope), run_time=.4)
        if mode in ("area", "riemann", "all"):
            fa, fb = A.get("from", a + (b - a) * .2), A.get("to", b - (b - a) * .2)
            self.at(_cue(self, "area", self.now()))
            rest = max(1.5, self.D - self.now() - .8)
            rects = None
            for dx in ((b - a) / 6, (b - a) / 14, (b - a) / 40):
                r = ax.get_riemann_rectangles(g, x_range=[fa, fb], dx=dx, fill_opacity=.55, stroke_width=.5,
                                              stroke_color=C("bg"), color=C("acc2"), show_signed_area=False)
                for rr in r:
                    if rr.get_center()[1] < ax.c2p(0, 0)[1]:
                        rr.set_fill(C("c3"), opacity=.55)
                if rects is None:
                    self.play(Create(r), run_time=rest * .25)
                else:
                    self.play(Transform(rects, r), run_time=rest * .2)
                rects = rects or r
            area = ax.get_area(g, x_range=[fa, fb], color=C("acc2"), opacity=.45)
            if A.get("integral", True):
                xs_ = np.linspace(fa, fb, 400)
                val = float(np.trapezoid([f(x) for x in xs_], xs_)) if hasattr(np, "trapezoid") else float(np.trapz([f(x) for x in xs_], xs_))
                it = T(f"signed area = {0 if abs(val) < 1e-9 else val:.3g}", 30, "acc2").to_corner(DR, buff=.5)
                self.add(it)
            self.play(FadeOut(rects), FadeIn(area), run_time=rest * .15)
        self.finish()


# ============================================================================ 3. linear transformation of a grid
class MatrixTransform(StudioScene):
    """args: matrix [[a,b],[c,d]], vectors [[x,y],…], show_basis true, show_det true, then [[…]] (second matrix), title"""

    def construct(self):
        A = self.A
        mtx = np.array(A.get("matrix", [[1, 1], [0, 1]]), dtype=float)
        plane = NumberPlane(x_range=[-8, 8, 1], y_range=[-5, 5, 1],
                            background_line_style={"stroke_color": C("acc2"), "stroke_width": 1.5, "stroke_opacity": .45},
                            axis_config={"stroke_color": C("muted"), "stroke_width": 2})
        ghost = NumberPlane(x_range=[-8, 8, 1], y_range=[-5, 5, 1],
                            background_line_style={"stroke_color": C("muted"), "stroke_width": 1, "stroke_opacity": .18},
                            axis_config={"stroke_opacity": .2, "stroke_color": C("muted")})
        self.add(ghost)
        self.beat(.2, Create(plane), rt=min(1.5, self.D * .15))
        objs = []
        if A.get("show_det", True):
            sq = Polygon(ORIGIN, RIGHT, RIGHT + UP, UP, color=C("c4"), fill_opacity=.35, stroke_width=2)
            objs.append(sq)
        if A.get("show_basis", True):
            objs += [Vector(RIGHT, color=C("acc"), stroke_width=6), Vector(UP, color=C("c3"), stroke_width=6)]
        for v in A.get("vectors", []):
            objs.append(Vector([v[0], v[1], 0], color=C("fg"), stroke_width=5))
        if objs:
            self.play(*[GrowFromPoint(o, ORIGIN) if isinstance(o, Vector) else FadeIn(o) for o in objs], run_time=.8)
        def mlabel(m):
            rows = [" ".join(f"{x:g}" for x in r) for r in m]
            tex = r"\begin{bmatrix}" + r"\\".join(" & ".join(f"{x:g}" for x in r) for r in m) + r"\end{bmatrix}"
            g = M(tex, 48) if has_latex() else VGroup(*[CODE(r, 34) for r in rows]).arrange(DOWN, buff=.15)
            box = BackgroundRectangle(g, color=C("bg"), fill_opacity=.92, buff=.25)
            return VGroup(box, g).to_corner(UL, buff=.4)
        lab = mlabel(mtx)
        self.play(FadeIn(lab), run_time=.5)
        mats = [mtx] + ([np.array(A["then"], dtype=float)] if A.get("then") else [])
        times = schedule(len(mats), None, lead=self.now() + .4, tail=1.2)
        for i, m in enumerate(mats):
            self.at(_cue(self, f"transform{i + 1}" if i else "transform", times[i]))
            nl = mlabel(m) if i else None
            span = max(1.2, min(3.0, (times[i + 1] if i + 1 < len(times) else self.D - 1) - self.now() - .3))
            anims = [ApplyMatrix(m, plane)] + [ApplyMatrix(m, o) for o in objs]
            if nl:
                anims.append(Transform(lab, nl))
            self.play(*anims, run_time=span)
        if A.get("show_det", True):
            det = float(np.linalg.det(np.prod(mats[::-1], axis=0) if len(mats) == 1 else mats[-1] @ mats[0]))
            d = T(f"area × {det:g}", 34, "c4")
            d.add_background_rectangle(color=C("bg"), opacity=.9, buff=.15)
            d.to_corner(DR, buff=.5)
            self.play(FadeIn(d), run_time=.5)
        self.finish()


# ============================================================================ 4. neural network forward pass
class NeuralNetwork(StudioScene):
    """args: layers [3,5,4,2], inputs ["x1",…], outputs ["cat","dog"], layer_names [...], passes 1, title, seed"""

    def construct(self):
        A = self.A
        layers = A.get("layers", [3, 5, 4, 2])
        rnd = random.Random(A.get("seed", 7))
        top = _title(self)
        W, H = config.frame_width * .78, config.frame_height * (.66 if top else .76)
        xs = np.linspace(-W / 2, W / 2, len(layers))
        r = min(.32, H / (max(layers) * 2.6))
        cols = []
        for li, n in enumerate(layers):
            ys = np.linspace(H / 2, -H / 2, n) if n > 1 else [0]
            col = VGroup(*[Circle(radius=r, color=C("fg"), stroke_width=3, fill_color=C("bg"), fill_opacity=1)
                           .move_to([xs[li], y - (.35 if top else 0), 0]) for y in ys])
            cols.append(col)
        edges = []
        for li in range(len(layers) - 1):
            eg = VGroup(*[Line(a.get_right(), b.get_left(), stroke_width=1.4, color=C("muted"), stroke_opacity=.45)
                          for a in cols[li] for b in cols[li + 1]])
            edges.append(eg)
        labels = VGroup()
        for i, name in enumerate(A.get("inputs", [])[:layers[0]]):
            labels.add(T(name, 26, "muted").next_to(cols[0][i], LEFT, buff=.25))
        for i, name in enumerate(A.get("outputs", [])[:layers[-1]]):
            labels.add(T(name, 26, "fg").next_to(cols[-1][i], RIGHT, buff=.25))
        for i, name in enumerate(A.get("layer_names", [])[:len(layers)]):
            labels.add(T(name, 24, "muted").next_to(cols[i], DOWN, buff=.35))
        self.beat(.2, LaggedStart(*[FadeIn(c, scale=.8) for c in cols], lag_ratio=.15),
                  rt=min(1.4, self.D * .15))
        self.play(*[Create(e) for e in edges], FadeIn(labels), run_time=min(1.2, self.D * .1))
        passes = int(A.get("passes", 1))
        steps = len(layers) * passes
        times = schedule(steps, None, lead=self.now() + .2, tail=1.0)
        k = 0
        for p in range(passes):
            for li in range(len(layers)):
                acts = [rnd.random() ** 1.5 for _ in range(layers[li])]
                if li == len(layers) - 1:
                    m = max(range(len(acts)), key=lambda i: acts[i])
                    acts = [1.0 if i == m else a * .35 for i, a in enumerate(acts)]
                nxt = times[k + 1] if k + 1 < len(times) else self.D - .5
                anims = [c.animate.set_fill(mix("bg", "acc", a), opacity=1).set_stroke(mix("fg", "acc2", a)) for c, a in zip(cols[li], acts)]
                if li > 0:
                    flash = edges[li - 1].copy().set_stroke(C("acc2"), width=2.2, opacity=1)
                    anims.append(ShowPassingFlash(flash, time_width=.6))
                self.beat(times[k], *anims, rt=min(1.0, max(.3, nxt - times[k] - .1)), until=nxt)
                k += 1
            if p + 1 < passes:
                self.play(*[c.animate.set_fill(C("bg"), opacity=1).set_stroke(C("fg")) for col in cols for c in col], run_time=.4)
        self.finish()


# ============================================================================ 5. attention heatmap
class AttentionHeatmap(StudioScene):
    """args: tokens [...], weights [[...]] (rows=queries, optional), query index, causal false, show_values true, title"""

    def construct(self):
        A = self.A
        toks = A.get("tokens", ["The", "cat", "sat", "on", "the", "mat"])[:14]
        n = len(toks)
        Wt = A.get("weights")
        if not Wt:
            rnd = np.random.default_rng(A.get("seed", 3))
            emb = rnd.normal(size=(n, 6))
            for i, t in enumerate(toks):           # same word -> similar vector
                for j in range(i):
                    if t.lower() == toks[j].lower():
                        emb[i] = emb[j] + rnd.normal(scale=.2, size=6)
            s = emb @ emb.T / 1.6
            s -= np.abs(np.subtract.outer(np.arange(n), np.arange(n))) * .25
            if A.get("causal"):
                s = np.where(np.tril(np.ones((n, n))) > 0, s, -1e9)
            Wt = np.exp(s - s.max(1, keepdims=True))
            Wt = (Wt / Wt.sum(1, keepdims=True)).tolist()
        Wt = np.array(Wt, dtype=float)
        top = _title(self)
        size = min(.8, (config.frame_height * .8) / n)
        cells = VGroup()
        for i in range(n):
            for j in range(n):
                sq = Square(side_length=size * .94, stroke_width=0, fill_color=mix("bg", "acc", float(Wt[i, j]) ** .7), fill_opacity=1)
                sq.move_to([(j - (n - 1) / 2) * size, ((n - 1) / 2 - i) * size, 0])
                cells.add(sq)
        frame = SurroundingRectangle(cells, color=C("muted"), buff=.06, stroke_width=1.5)
        grid = VGroup(cells, frame).shift(RIGHT * .6 + DOWN * (.45 if top else .1))
        fs = int(max(16, min(28, size * 44)))
        rows = VGroup(*[T(t, fs, "fg").next_to(cells[i * n], LEFT, buff=.2) for i, t in enumerate(toks)])
        cols = VGroup(*[T(t, fs, "muted").rotate(PI / 3).next_to(cells[j], UP, buff=.15) for j, t in enumerate(toks)])
        qlab = T(A.get("rows_label", "queries"), 24, "muted").rotate(PI / 2).next_to(rows, LEFT, buff=.3)
        klab = T(A.get("cols_label", "keys"), 24, "muted").next_to(cols, UP, buff=.2)
        place(VGroup(grid, rows, cols, qlab, klab), top)
        times = schedule(3, None, lead=.3, tail=1.2)
        self.beat(times[0], FadeIn(rows), FadeIn(cols), FadeIn(qlab), FadeIn(klab), Create(frame), rt=.8)
        self.play(LaggedStart(*[FadeIn(c, scale=.6) for c in cells], lag_ratio=.6 / max(1, len(cells)) * 8),
                  run_time=max(1.0, min(3.0, times[1] - self.now() - .2)))
        q = int(A.get("query", n // 2)) % n
        row = VGroup(*cells[q * n:(q + 1) * n])
        hl = SurroundingRectangle(row, color=C("acc2"), buff=.04, stroke_width=4)
        self.beat(_cue(self, "query", times[1]), Create(hl), rows[q].animate.set_color(C("acc2")), rt=.6)
        if A.get("show_values", True) and size > .4:
            vals = VGroup(*[T(f"{Wt[q, j]:.2f}", int(fs * .8), "fg" if Wt[q, j] < .45 else "bg").move_to(row[j]) for j in range(n)])
            self.beat(times[2], LaggedStart(*[FadeIn(v) for v in vals], lag_ratio=.15), rt=1.0)
        best = int(np.argmax(Wt[q]))
        self.play(Indicate(cols[best], color=C("acc2"), scale_factor=1.3), run_time=.8)
        self.finish()


# ============================================================================ 6. gradient descent
class GradientDescent(StudioScene):
    """args: fn 'x**2 + 3*y**2' (2-D) or 'x**4-3*x**2+x' with dim 1, start [x,y], lr 0.1, steps 12,
    x_range [-3,3], y_range [-2,2], levels 7, title"""

    def construct(self):
        A = self.A
        dim = int(A.get("dim", 2 if "y" in str(A.get("fn", "x**2 + 3*y**2")) else 1))
        top = _title(self)
        lr, steps = float(A.get("lr", .1)), int(A.get("steps", 12))
        if dim == 1:
            return self._one_d(A, lr, steps, top)
        f = make_fn(A.get("fn", "x**2 + 3*y**2"), ("x", "y"))
        xr, yr = A.get("x_range", [-3, 3])[:2], A.get("y_range", [-2, 2])[:2]
        ax = Axes(x_range=[*xr, 1], y_range=[*yr, 1], x_length=config.frame_width * .7,
                  y_length=config.frame_height * (.68 if top else .78), tips=False,
                  axis_config={"color": C("muted"), "stroke_opacity": .5})
        ax.move_to(DOWN * (.35 if top else 0))
        sx = (xr[1] - xr[0]) / ax.x_length
        sy = (yr[1] - yr[0]) / ax.y_length
        o = ax.c2p(0, 0)
        def data(X, Y):
            return (X - o[0]) * sx, (Y - o[1]) * sy
        gx, gy = np.meshgrid(np.linspace(*xr, 60), np.linspace(*yr, 40))
        vals = np.array([[f(x, y) for x, y in zip(rx, ry)] for rx, ry in zip(gx, gy)])
        lv = np.quantile(vals, np.linspace(.04, .85, int(A.get("levels", 7))))
        contours = VGroup()
        for k, c in enumerate(lv):
            try:
                cf = ImplicitFunction(lambda X, Y, c=c: f(*data(X, Y)) - c,
                                      x_range=[ax.c2p(xr[0], 0)[0], ax.c2p(xr[1], 0)[0]],
                                      y_range=[ax.c2p(0, yr[0])[1], ax.c2p(0, yr[1])[1]],
                                      color=mix("acc2", "muted", k / max(1, len(lv) - 1)), stroke_width=2.5,
                                      min_depth=5, max_quads=2000)
                contours.add(cf)
            except Exception:
                pass
        self.beat(.2, Create(ax), rt=.6)
        self.play(LaggedStart(*[Create(c) for c in contours], lag_ratio=.2), run_time=min(2.0, self.D * .2))
        p = np.array(A.get("start", [xr[0] * .8, yr[1] * .8]), dtype=float)
        h = 1e-4
        path = [p.copy()]
        for _ in range(steps):
            g = np.array([(f(p[0] + h, p[1]) - f(p[0] - h, p[1])) / (2 * h), (f(p[0], p[1] + h) - f(p[0], p[1] - h)) / (2 * h)])
            p = p - lr * g
            p = np.clip(p, [xr[0], yr[0]], [xr[1], yr[1]])
            path.append(p.copy())
        dot = Dot(ax.c2p(*path[0]), color=C("c4"), radius=.1)
        self.play(FadeIn(dot, scale=1.6), run_time=.4)
        lab = T("step 0", 28, "muted").to_corner(DR, buff=.5)
        self.add(lab)
        avail = max(1.0, self.D - self.now() - 1.0)
        dt = max(.12, avail / max(1, steps))
        for i in range(1, len(path)):
            a, b = ax.c2p(*path[i - 1]), ax.c2p(*path[i])
            seg = Arrow(a, b, buff=0, color=C("c4"), stroke_width=4, max_tip_length_to_length_ratio=.25) if np.linalg.norm(b - a) > .25 else Line(a, b, color=C("c4"), stroke_width=4)
            nl = T(f"step {i}   loss {f(*path[i]):.3f}", 28, "muted").to_corner(DR, buff=.5)
            lab.become(nl)          # swap counters instantly: morphing glyphs reads as garbage mid-frame
            self.play(GrowArrow(seg) if isinstance(seg, Arrow) else Create(seg), dot.animate.move_to(b), run_time=dt)
        self.finish()

    def _one_d(self, A, lr, steps, top):
        f = make_fn(A.get("fn", "x**4 - 3*x**2 + x"))
        a, b = A.get("x_range", [-2.2, 2.2])[:2]
        ys = [f(x) for x in np.linspace(a, b, 200)]
        lo, hi = min(ys), max(ys)
        ax = Axes(x_range=[a, b, (b - a) / 8], y_range=[lo - .1 * (hi - lo), hi + .1 * (hi - lo), (hi - lo) / 6],
                  x_length=config.frame_width * .78, y_length=config.frame_height * (.64 if top else .74), tips=False,
                  axis_config={"color": C("muted")})
        ax.move_to(DOWN * (.35 if top else 0))
        g = ax.plot(f, x_range=[a, b], color=C("acc"), stroke_width=5)
        self.beat(.2, Create(ax), rt=.5)
        self.play(Create(g), run_time=1.0)
        x = float(A.get("start", [b * .9])[0] if isinstance(A.get("start"), list) else A.get("start", b * .9))
        h = 1e-4
        ball = Dot(ax.c2p(x, f(x)), color=C("c4"), radius=.12)
        self.play(FadeIn(ball, scale=1.5), run_time=.4)
        dt = max(.15, (self.D - self.now() - 1.0) / max(1, steps))
        for _ in range(steps):
            gr = (f(x + h) - f(x - h)) / (2 * h)
            x = float(np.clip(x - lr * gr, a, b))
            self.play(ball.animate.move_to(ax.c2p(x, f(x))), run_time=dt)
        self.finish()


# ============================================================================ 7. probability distribution / sampling
class Distribution(StudioScene):
    """args: kind normal|binomial|uniform|poisson|exponential|geometric|dice, params {…}, samples 400, bins 20, title"""

    def construct(self):
        A = self.A
        kind = A.get("kind", "normal")
        P = A.get("params", {})
        rng = np.random.default_rng(A.get("seed", 1))
        N = int(A.get("samples", 400))
        discrete = kind in ("binomial", "poisson", "geometric", "dice")
        if kind == "binomial":
            n, p = int(P.get("n", 10)), float(P.get("p", .5))
            data = rng.binomial(n, p, N); support = np.arange(0, n + 1)
            pm = np.array([math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in support])
        elif kind == "poisson":
            lam = float(P.get("lam", P.get("lambda", 3)))
            data = rng.poisson(lam, N); support = np.arange(0, int(lam * 3 + 4))
            pm = np.array([math.exp(-lam) * lam ** k / math.factorial(k) for k in support])
        elif kind == "geometric":
            p = float(P.get("p", .3))
            data = rng.geometric(p, N); support = np.arange(1, int(4 / p) + 2)
            pm = np.array([(1 - p) ** (k - 1) * p for k in support])
        elif kind == "dice":
            k = int(P.get("dice", 2))
            data = rng.integers(1, 7, size=(N, k)).sum(1); support = np.arange(k, 6 * k + 1)
            cnt = np.zeros(len(support))
            for t in np.ndindex(*([6] * k)):
                cnt[sum(t) + k - k] += 1
            pm = cnt / cnt.sum()
        else:
            if kind == "uniform":
                lo, hi = float(P.get("a", 0)), float(P.get("b", 1)); data = rng.uniform(lo, hi, N)
                pdf = lambda x: 1 / (hi - lo) if lo <= x <= hi else 0
            elif kind == "exponential":
                lam = float(P.get("lam", 1)); data = rng.exponential(1 / lam, N); lo, hi = 0, 5 / lam
                pdf = lambda x: lam * math.exp(-lam * x) if x >= 0 else 0
            else:
                mu, sd = float(P.get("mu", 0)), float(P.get("sigma", 1)); data = rng.normal(mu, sd, N); lo, hi = mu - 3.5 * sd, mu + 3.5 * sd
                pdf = lambda x: math.exp(-(x - mu) ** 2 / (2 * sd * sd)) / (sd * math.sqrt(2 * math.pi))
            bins = int(A.get("bins", 20))
            edges = np.linspace(lo, hi, bins + 1)
            support = (edges[:-1] + edges[1:]) / 2
            width = edges[1] - edges[0]
            pm = np.array([pdf(x) * width for x in support])
        top = _title(self)
        ymax = max(pm.max() * 1.35, .05)
        ax = Axes(x_range=[0, len(support), 1], y_range=[0, ymax, ymax / 4], x_length=config.frame_width * .8,
                  y_length=config.frame_height * (.6 if top else .7), tips=False,
                  axis_config={"color": C("muted"), "include_ticks": False})
        ax.move_to(DOWN * (.4 if top else .1))
        idx = (np.searchsorted(support, data) if discrete else np.clip(np.digitize(data, np.linspace(support[0] - (support[1] - support[0]) / 2, support[-1] + (support[1] - support[0]) / 2, len(support) + 1)) - 1, 0, len(support) - 1))
        idx = np.clip(idx, 0, len(support) - 1)
        k = ValueTracker(0)
        bw = ax.x_length / len(support)
        def bars():
            n = int(k.get_value())
            cnt = np.bincount(idx[:n], minlength=len(support)) / max(1, n)
            g = VGroup()
            for i, c in enumerate(cnt):
                hgt = max(1e-3, ax.c2p(0, c)[1] - ax.c2p(0, 0)[1])
                g.add(Rectangle(width=bw * .86, height=hgt, fill_color=C("acc"), fill_opacity=.85, stroke_width=0)
                      .move_to(ax.c2p(i + .5, 0), aligned_edge=DOWN))
            return g
        bg = always_redraw(bars)
        curve = VMobject(color=C("c4"), stroke_width=4)
        curve.set_points_smoothly([ax.c2p(i + .5, v) for i, v in enumerate(pm)]) if not discrete else \
            curve.set_points_as_corners([ax.c2p(i + .5, v) for i, v in enumerate(pm)])
        dots = VGroup(*[Dot(ax.c2p(i + .5, v), radius=.05, color=C("c4")) for i, v in enumerate(pm)]) if discrete else VGroup()
        ticks = VGroup()
        stride = max(1, len(support) // 8)
        for i in range(0, len(support), stride):
            v = support[i]
            ticks.add(T(f"{v:g}" if discrete else f"{v:.1f}", 22, "muted").next_to(ax.c2p(i + .5, 0), DOWN, buff=.15))
        counter = always_redraw(lambda: T(f"n = {int(k.get_value())}", 30, "fg").to_corner(UR, buff=.6).shift(DOWN * (.7 if top else 0)))
        self.beat(.2, Create(ax), FadeIn(ticks), rt=.6)
        self.add(bg, counter)
        avail = max(2.0, self.D - self.now() - 2.0)
        self.play(k.animate.set_value(N), run_time=avail * .75, rate_func=lambda t: t ** 2)
        self.beat(_cue(self, "curve", self.now()), Create(curve), FadeIn(dots), rt=1.0)
        mean = float(np.mean(data))
        mi = (np.searchsorted(support, mean) if discrete else np.argmin(np.abs(support - mean)))
        ml = DashedLine(ax.c2p(mi + .5, 0), ax.c2p(mi + .5, ymax * .95), color=C("acc2"))
        mt = T(f"mean ≈ {mean:.2f}", 26, "acc2").next_to(ml, UP, buff=.1)
        self.play(Create(ml), FadeIn(mt), run_time=.6)
        self.finish()


# ============================================================================ 8. sorting / array operations
class ArraySort(StudioScene):
    """args: values [5,2,8,…], algorithm bubble|insertion|selection|quick, style bars|boxes, title"""

    def construct(self):
        A = self.A
        vals = list(A.get("values", [5, 2, 8, 1, 9, 3, 7, 4]))[:16]
        alg = A.get("algorithm", "bubble")
        style = A.get("style", "bars")
        ops = self._ops(list(vals), alg)
        top = _title(self)
        n = len(vals)
        w = min(1.0, config.frame_width * .8 / n)
        vmax = max(abs(v) for v in vals) or 1
        items = []
        for i, v in enumerate(vals):
            if style == "boxes":
                box = Square(side_length=w * .9, color=C("fg"), stroke_width=3, fill_color=C("bg"), fill_opacity=1)
                lab = T(str(v), int(w * 44), "fg").move_to(box)
                g = VGroup(box, lab)
                g.move_to([(i - (n - 1) / 2) * w, 0, 0])
            else:
                hgt = .3 + 3.6 * abs(v) / vmax
                bar = Rectangle(width=w * .78, height=hgt, fill_color=C("acc"), fill_opacity=.9, stroke_width=0)
                lab = T(str(v), int(min(30, w * 40)), "fg").next_to(bar, DOWN, buff=.12)
                g = VGroup(bar, lab)
                g.move_to([(i - (n - 1) / 2) * w, -2.0 + hgt / 2, 0], aligned_edge=ORIGIN)
                g.shift(UP * (-(g[0].get_bottom()[1]) - 2.0 + (0 if not top else -.2)))
            items.append(g)
        idx = VGroup(*[T(str(i), 20, "muted").move_to([(i - (n - 1) / 2) * w, -.8, 0]) for i in range(n)]) if style == "boxes" else VGroup()
        self.beat(.2, LaggedStart(*[FadeIn(g, shift=UP * .3) for g in items], lag_ratio=.1), FadeIn(idx), rt=min(1.5, self.D * .15))
        avail = max(1.0, self.D - self.now() - 1.2)
        if len(ops) * .25 > avail:
            ops = [o for o in ops if o[0] != "cmp"] or ops
        dt = max(.08, min(.8, avail / max(1, len(ops))))
        pos = list(range(n))   # pos[slot] -> item index
        def color(slot, c):
            g = items[pos[slot]]
            return g[0].animate.set_fill(C(c)) if style == "bars" else g[0].animate.set_stroke(C(c))
        for op in ops:
            if op[0] == "cmp":
                i, j = op[1], op[2]
                self.play(color(i, "c4"), color(j, "c4"), run_time=dt * .5)
                self.play(color(i, "acc" if style == "bars" else "fg"), color(j, "acc" if style == "bars" else "fg"), run_time=dt * .5)
            elif op[0] == "swap":
                i, j = op[1], op[2]
                if i == j:
                    continue
                gi, gj = items[pos[i]], items[pos[j]]
                xi, xj = gi.get_x(), gj.get_x()
                self.play(gi.animate.set_x(xj), gj.animate.set_x(xi), run_time=dt, path_arc=PI / 3 if style == "boxes" else 0)
                pos[i], pos[j] = pos[j], pos[i]
            elif op[0] == "done":
                self.play(color(op[1], "acc2"), run_time=max(.05, dt * .3))
        self.play(*[(items[p][0].animate.set_fill(C("acc2")) if style == "bars" else items[p][0].animate.set_stroke(C("acc2"))) for p in pos], run_time=.5)
        self.finish()

    @staticmethod
    def _ops(a, alg):
        ops, n = [], len(a)
        if alg == "insertion":
            for i in range(1, n):
                j = i
                while j > 0:
                    ops.append(("cmp", j - 1, j))
                    if a[j - 1] > a[j]:
                        a[j - 1], a[j] = a[j], a[j - 1]; ops.append(("swap", j - 1, j)); j -= 1
                    else:
                        break
        elif alg == "selection":
            for i in range(n):
                m = i
                for j in range(i + 1, n):
                    ops.append(("cmp", m, j))
                    if a[j] < a[m]:
                        m = j
                a[i], a[m] = a[m], a[i]; ops.append(("swap", i, m)); ops.append(("done", i))
        elif alg == "quick":
            def qs(lo, hi):
                if lo >= hi:
                    if lo == hi:
                        ops.append(("done", lo))
                    return
                p, i = a[hi], lo
                for j in range(lo, hi):
                    ops.append(("cmp", j, hi))
                    if a[j] < p:
                        a[i], a[j] = a[j], a[i]; ops.append(("swap", i, j)); i += 1
                a[i], a[hi] = a[hi], a[i]; ops.append(("swap", i, hi)); ops.append(("done", i))
                qs(lo, i - 1); qs(i + 1, hi)
            qs(0, n - 1)
        else:
            for k in range(n - 1, 0, -1):
                for j in range(k):
                    ops.append(("cmp", j, j + 1))
                    if a[j] > a[j + 1]:
                        a[j], a[j + 1] = a[j + 1], a[j]; ops.append(("swap", j, j + 1))
                ops.append(("done", k))
            ops.append(("done", 0))
        return ops


# ============================================================================ 9. tree / graph traversal
class GraphTraversal(StudioScene):
    """args: nodes [...], edges [[u,v],…], start, algorithm bfs|dfs, layout tree|circle|spring, directed false, title"""

    def construct(self):
        A = self.A
        edges = [tuple(map(str, e[:2])) for e in A.get("edges", [["A", "B"], ["A", "C"], ["B", "D"], ["B", "E"], ["C", "F"], ["C", "G"]])]
        nodes = [str(x) for x in A.get("nodes", [])] or sorted({u for e in edges for u in e}, key=lambda s: (len(s), s))
        start = str(A.get("start", nodes[0]))
        alg = A.get("algorithm", "bfs")
        adj = {v: [] for v in nodes}
        for u, v in edges:
            adj.setdefault(u, []).append(v)
            if not A.get("directed"):
                adj.setdefault(v, []).append(u)
        top = _title(self)
        pos = self._layout(nodes, edges, start, A.get("layout", "tree"), top)
        R = min(.38, 4.5 / max(6, len(nodes)))
        vg = {v: VGroup(Circle(radius=R, color=C("fg"), stroke_width=3, fill_color=C("bg"), fill_opacity=1),
                        T(v, int(R * 70), "fg")).move_to(pos[v]) for v in nodes}
        eg = {}
        for u, v in edges:
            a, b = vg[u][0], vg[v][0]
            d = b.get_center() - a.get_center()
            d = d / (np.linalg.norm(d) or 1)
            cls = Arrow if A.get("directed") else Line
            kw = {"buff": 0, "stroke_width": 3, "color": C("muted")}
            if cls is Arrow:
                kw["max_tip_length_to_length_ratio"] = .12
            eg[(u, v)] = cls(a.get_center() + d * R, b.get_center() - d * R, **kw)
        self.beat(.2, *[Create(e) for e in eg.values()], rt=.8)
        self.play(LaggedStart(*[FadeIn(g, scale=.7) for g in vg.values()], lag_ratio=.08), run_time=min(1.2, self.D * .12))
        order, tree = [], []
        if alg == "dfs":
            seen = set()
            def dfs(u, parent=None):
                seen.add(u); order.append(u)
                if parent is not None:
                    tree.append((parent, u))
                for w in adj.get(u, []):
                    if w not in seen:
                        dfs(w, u)
            dfs(start)
        else:
            from collections import deque
            seen, q = {start}, deque([start])
            while q:
                u = q.popleft(); order.append(u)
                for w in adj.get(u, []):
                    if w not in seen:
                        seen.add(w); q.append(w); tree.append((u, w))
        label = T(("BFS" if alg != "dfs" else "DFS") + " from " + start, 28, "muted").to_corner(DL, buff=.5)
        frontier = T("", 26, "fg").to_corner(DR, buff=.5)
        self.add(label, frontier)
        times = schedule(len(order), None, lead=self.now() + .3, tail=1.2)
        parent = {v: u for u, v in tree}
        visited = []
        for i, v in enumerate(order):
            anims = [vg[v][0].animate.set_fill(C("acc"), opacity=1).set_stroke(C("acc2")), vg[v][1].animate.set_color(C("bg"))]
            if v in parent:
                e = eg.get((parent[v], v)) or eg.get((v, parent[v]))
                if e is not None:
                    anims.append(e.animate.set_stroke(C("acc2"), width=6))
            visited.append(v)
            nf = T("visited: " + " → ".join(visited[-8:]), 26, "fg").to_corner(DR, buff=.5)
            nxt = times[i + 1] if i + 1 < len(times) else self.D - .5
            self.at(times[i])
            frontier.become(nf)     # instant swap (a glyph morph is unreadable mid-frame)
            self.beat(times[i], *anims, rt=min(.7, max(.2, nxt - times[i] - .05)), until=nxt)
        self.finish()

    @staticmethod
    def _layout(nodes, edges, root, kind, top):
        # leave a clear band at the bottom for the "BFS from" / "visited:" labels
        W, H = config.frame_width * .8, config.frame_height * (.54 if top else .62)
        yoff = .05 if top else .4
        if kind == "circle":
            return {v: np.array([math.cos(2 * PI * i / len(nodes) + PI / 2) * H / 2, math.sin(2 * PI * i / len(nodes) + PI / 2) * H / 2 + yoff, 0]) for i, v in enumerate(nodes)}
        if kind == "spring":
            import networkx as nx
            G = nx.Graph(); G.add_nodes_from(nodes); G.add_edges_from(edges)
            p = nx.spring_layout(G, seed=4)
            xs = np.array([p[v][0] for v in nodes]); ys = np.array([p[v][1] for v in nodes])
            sx = W / max(1e-6, xs.max() - xs.min()); sy = H / max(1e-6, ys.max() - ys.min())
            return {v: np.array([(p[v][0] - xs.mean()) * sx, (p[v][1] - ys.mean()) * sy + yoff, 0]) for v in nodes}
        children = {v: [] for v in nodes}
        seen, frontier, depth = {root}, [root], {root: 0}
        und = {v: [] for v in nodes}
        for u, v in edges:
            und[u].append(v); und[v].append(u)
        while frontier:
            nf = []
            for u in frontier:
                for w in und[u]:
                    if w not in seen:
                        seen.add(w); children[u].append(w); depth[w] = depth[u] + 1; nf.append(w)
            frontier = nf
        for v in nodes:
            if v not in depth:
                depth[v] = max(depth.values()) + 1
        leaves = []
        def walk(u):
            if not children[u]:
                leaves.append(u)
            for w in children[u]:
                walk(w)
        walk(root)
        for v in nodes:
            if v not in seen:
                leaves.append(v)
        x = {}
        def place(u):
            if not children[u]:
                x[u] = leaves.index(u)
            else:
                for w in children[u]:
                    place(w)
                x[u] = sum(x[w] for w in children[u]) / len(children[u])
        place(root)
        for v in nodes:
            x.setdefault(v, leaves.index(v) if v in leaves else 0)
        maxd = max(depth.values()) or 1
        nl = max(1, len(leaves) - 1)
        return {v: np.array([(x[v] / nl - .5) * W, H / 2 - depth[v] / maxd * H + yoff, 0]) for v in nodes}


# ============================================================================ 10. number line / induction
class NumberLineSteps(StudioScene):
    """args: range [0,10], hops [[from,to,"label"],…], points [[x,"label"],…],
    induction {base:1, upto:6, label:"P(n)"}, title"""

    def construct(self):
        A = self.A
        a, b = A.get("range", [0, 10])[:2]
        top = _title(self)
        nl = NumberLine(x_range=[a, b, 1], length=config.frame_width * .86, color=C("muted"), include_numbers=False,
                        include_tip=False, stroke_width=3).shift(DOWN * (.4 if top else 0))
        nums = VGroup(*[T(str(i), 24, "muted").next_to(nl.n2p(i), DOWN, buff=.25) for i in range(int(a), int(b) + 1)])
        self.beat(.2, Create(nl), FadeIn(nums), rt=.8)
        beats = []
        for p in A.get("points", []):
            beats.append(("pt", p))
        for h in A.get("hops", []):
            beats.append(("hop", h))
        ind = A.get("induction")
        if ind:
            n0, n1 = int(ind.get("base", a)), int(ind.get("upto", b))
            beats.append(("base", n0))
            for k in range(n0, n1):
                beats.append(("step", k))
        times = schedule(len(beats), None, lead=self.now() + .3, tail=1.2)
        lab = ind.get("label", "P(n)") if ind else ""
        for (kind, x), t in zip(beats, times):
            if kind == "pt":
                v, name = (x[0], x[1]) if isinstance(x, list) else (x, "")
                d = Dot(nl.n2p(v), color=C("acc"), radius=.11)
                anims = [FadeIn(d, scale=2)]
                if name:
                    anims.append(FadeIn(T(str(name), 28, "acc").next_to(d, UP, buff=.25)))
                self.beat(t, *anims, rt=.5)
            elif kind == "hop":
                u, v = x[0], x[1]
                arc = CurvedArrow(nl.n2p(u) + UP * .12, nl.n2p(v) + UP * .12, angle=-PI / 2 if v > u else PI / 2, color=C("acc2"))
                anims = [Create(arc)]
                if len(x) > 2:
                    anims.append(FadeIn(T(str(x[2]), 26, "acc2").next_to(arc, UP, buff=.08)))
                self.beat(t, *anims, rt=.7)
            elif kind == "base":
                d = Dot(nl.n2p(x), color=C("acc"), radius=.13)
                tx = T(lab.replace("n", str(x)) + " ✓ base case", 28, "acc").next_to(d, UP, buff=.5)
                self.beat(t, FadeIn(d, scale=2), FadeIn(tx), rt=.6)
                self._last = tx
            elif kind == "step":
                arc = CurvedArrow(nl.n2p(x) + UP * .12, nl.n2p(x + 1) + UP * .12, angle=-PI / 2, color=C("acc2"))
                d = Dot(nl.n2p(x + 1), color=C("acc"), radius=.13)
                tx = T(f"{lab.replace('n', str(x))} ⇒ {lab.replace('n', str(x + 1))}", 28, "acc2").to_edge(UP, buff=1.4 if top else .8)
                anims = [Create(arc), FadeIn(d, scale=2), FadeOut(self._last) if hasattr(self, "_last") else Wait(0)]
                self.beat(t, *anims, FadeIn(tx), rt=.6)
                self._last = tx
        self.finish()


# ============================================================================ 11. counting grid
class CountingGrid(StudioScene):
    """args: rows 3, cols 4, row_items [...], col_items [...], mode product|pairs|choose, row_label, col_label, title"""

    def construct(self):
        A = self.A
        ri = A.get("row_items") or [str(i + 1) for i in range(int(A.get("rows", 3)))]
        ci = A.get("col_items") or [str(j + 1) for j in range(int(A.get("cols", 4)))]
        R, Cn = len(ri), len(ci)
        mode = A.get("mode", "product")
        top = _title(self)
        s = min(1.6, config.frame_width * .6 / Cn, config.frame_height * (.55 if top else .62) / R)
        cells = VGroup()
        for i in range(R):
            for j in range(Cn):
                cells.add(Square(side_length=s * .9, color=C("muted"), stroke_width=2, fill_color=C("bg"), fill_opacity=1)
                          .move_to([(j - (Cn - 1) / 2) * s, ((R - 1) / 2 - i) * s, 0]))
        cells.shift(DOWN * (.35 if top else 0) + RIGHT * .5)
        fs = int(max(18, min(30, s * 36)))
        rl = VGroup(*[T(t, fs, "acc").next_to(cells[i * Cn], LEFT, buff=.25) for i, t in enumerate(ri)])
        cl = VGroup(*[fit(T(t, fs, "acc2"), s * .92, s).next_to(cells[j], UP, buff=.2) for j, t in enumerate(ci)])
        heads = VGroup()
        if A.get("row_label"):
            heads.add(T(A["row_label"], 24, "acc").next_to(rl, LEFT, buff=.3))
        if A.get("col_label"):
            heads.add(T(A["col_label"], 24, "acc2").next_to(cl, UP, buff=.25))
        grp = place(VGroup(cells, rl, cl, heads), top)
        grp.scale(.86).shift(UP * .35)
        times = schedule(4, None, lead=.3, tail=1.4)
        self.beat(times[0], LaggedStart(*[FadeIn(x, shift=RIGHT * .2) for x in rl], lag_ratio=.2), rt=.8)
        self.beat(times[1], LaggedStart(*[FadeIn(x, shift=DOWN * .2) for x in cl], lag_ratio=.2), FadeIn(heads), rt=.8)
        self.play(FadeIn(cells), run_time=.4)
        if mode == "pairs":   # unordered pairs from one set: upper triangle (i<j)
            pick = [i * Cn + j for i in range(R) for j in range(Cn) if j > i]
            total, expr = len(pick), f"{R}·{Cn - 1} / 2 = {len(pick)}"
        elif mode == "choose":
            pick = [i * Cn + j for i in range(R) for j in range(Cn) if j != i]
            total, expr = len(pick), f"{R} × {Cn - 1} = {len(pick)}  (no repeats)"
        else:
            pick = list(range(R * Cn))
            total, expr = len(pick), f"{R} × {Cn} = {R * Cn}"
        cnt = ValueTracker(0)
        counter = always_redraw(lambda: T(f"count = {int(round(cnt.get_value()))}", 30, "fg").to_corner(DR, buff=.5))
        self.add(counter)
        span = max(1.0, times[3] - self.now() - .2)
        self.play(LaggedStart(*[cells[k].animate.set_fill(C("acc"), opacity=.75) for k in pick], lag_ratio=1 / max(1, len(pick)) * 3),
                  cnt.animate.set_value(total), run_time=span, rate_func=linear)
        res = T(expr, 40, "c4").to_edge(DOWN, buff=.5)
        self.beat(times[3], FadeIn(res, shift=UP * .2), rt=.6)
        self.finish()


TEMPLATES = {name: globals()[cls] for name, cls in CLASSES.items()}

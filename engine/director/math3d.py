#!/usr/bin/env python3
"""3D math shorts (M-3D): topics whose idea needs depth — loss surfaces, networks, point clouds, 3D linear algebra.

The visuals are the WebGL types of engine/runtime/src/49-math3d.js (surface3d, vectors3d, neural_net3d, points3d), drawn in
the same chalk look as the 2D mathshort types. The runtime generates the step sequence from compact data; this module only
supplies data + narration written for that sequence, in the mathshort.topic() format, and registers itself into
director/mathshort.py through a small hook there (register(M)). Nothing here is ever a formula or code: surfaces are
named functions from a whitelist, matrices / vectors / points are plain numbers.

Python mirrors (surf_sim, eig3, cross, det3) re-run what the runtime will show, so every claim the narration makes
("it settles at the bottom", "too big blows up", "the volume becomes 1.8") is checked when the spec is built.
"""
import math

TYPES3D = ("surface3d", "vectors3d", "neural_net3d", "points3d")
FIELDS3D = {
    "surface3d": {"fn", "a", "b", "rot", "domain", "height", "grid", "iters", "lr", "momentum", "noise", "seed", "start", "runs", "contours", "az", "el", "sequence"},
    "vectors3d": {"mode", "vectors", "matrix", "names", "az", "el"},
    "neural_net3d": {"layers", "input", "inputs", "outputs", "activation", "target", "lr", "seed", "mode", "az", "el"},
    "points3d": {"mode", "points", "clusters", "n", "seed", "k", "init", "sd", "query", "kn", "classes", "az", "el"},
}


# ----------------------------------------------------------------------------------------------- python mirrors
def _bowl_f(P, x, y):
    u, w = P["cr"] * x + P["sr"] * y, -P["sr"] * x + P["cr"] * y
    return .5 * (P["a"] * u * u + P["b"] * w * w)


def _bowl_g(P, x, y):
    u, w = P["cr"] * x + P["sr"] * y, -P["sr"] * x + P["cr"] * y
    gu, gw = P["a"] * u, P["b"] * w
    return P["cr"] * gu - P["sr"] * gw, P["sr"] * gu + P["cr"] * gw


def _sad_f(P, x, y):
    Y = y / 1.5
    q = Y * Y - 1
    return .5 * P["a"] * x * x + P["b"] * q * q


def _sad_g(P, x, y):
    Y = y / 1.5
    q = Y * Y - 1
    return P["a"] * x, P["b"] * 4 * q * Y / 1.5


def _e12(x, y):
    e1 = math.exp(-((x + 1.3) * (x + 1.3) + (y - .9) * (y - .9)) / (2 * .75 * .75))
    e2 = math.exp(-((x - 1.3) * (x - 1.3) + (y + .8) * (y + .8)) / (2 * .95 * .95))
    return e1, e2


def _two_f(P, x, y):
    e1, e2 = _e12(x, y)
    return .045 * P["a"] * (x * x + y * y) - .9 * P["b"] * e1 - 1.6 * P["b"] * e2


def _two_g(P, x, y):
    e1, e2 = _e12(x, y)
    k1, k2 = .9 * P["b"] * e1 / (.75 * .75), 1.6 * P["b"] * e2 / (.95 * .95)
    return .09 * P["a"] * x + k1 * (x + 1.3) + k2 * (x - 1.3), .09 * P["a"] * y + k1 * (y - .9) + k2 * (y + .8)


def _ros_f(P, x, y):
    X, Y = x / 1.5, y / 1.5
    return P["a"] * (1 - X) * (1 - X) + P["b"] * (Y - X * X) * (Y - X * X)


def _ros_g(P, x, y):
    X, Y = x / 1.5, y / 1.5
    return (-2 * P["a"] * (1 - X) - 4 * P["b"] * X * (Y - X * X)) / 1.5, 2 * P["b"] * (Y - X * X) / 1.5


def _rip_f(P, x, y):
    return .06 * P["a"] * (x * x + y * y) + .32 * P["b"] * (2 - math.cos(2.4 * x) - math.cos(2.4 * y))


def _rip_g(P, x, y):
    return .12 * P["a"] * x + .32 * P["b"] * 2.4 * math.sin(2.4 * x), .12 * P["a"] * y + .32 * P["b"] * 2.4 * math.sin(2.4 * y)


FN = {
    "bowl": dict(disc=1, a=1, b=1, start=(-2.3, 1.2), f=_bowl_f, g=_bowl_g),
    "saddle": dict(disc=1, a=1, b=.6, start=(-2.6, .03), f=_sad_f, g=_sad_g),
    "two_minima": dict(disc=0, a=1, b=1, start=(-2.6, 2.2), f=_two_f, g=_two_g),
    "rosenbrock": dict(disc=0, a=1, b=4, start=(-2.4, 2.6), f=_ros_f, g=_ros_g),
    "ripples": dict(disc=1, a=1, b=1, start=(-2.5, 1.6), f=_rip_f, g=_rip_g),
}
ALIAS = {"valley": "bowl", "elongated": "bowl", "elongated_bowl": "bowl", "ravine": "bowl", "local_minima": "two_minima", "twominima": "two_minima",
         "banana": "rosenbrock", "rosenbrock_like": "rosenbrock", "egg_crate": "ripples", "bumpy": "ripples"}


def _cl(x, lo, hi):
    return max(lo, min(hi, x))


def surf_sim(v):
    """Mirror of m3SurfInit (49-math3d.js): the iterates and the outcome of every run (noise-free runs only)."""
    raw = str(v.get("fn", "bowl")).lower().replace(" ", "_").replace("-", "_")
    name = ALIAS.get(raw, raw)
    name = name if name in FN else "bowl"
    F = FN[name]
    valley = any(k in raw for k in ("valley", "elongat", "ravine"))
    P = dict(a=_cl(v.get("a", F["a"]), .05, 20), b=_cl(v.get("b", 6 if valley else F["b"]), .05, 20), rot=_cl(v.get("rot", .5 if valley else 0), -7, 7))
    P["cr"], P["sr"] = math.cos(P["rot"]), math.sin(P["rot"])
    disc = 1 if v.get("domain") == "disc" else 0 if v.get("domain") == "square" else F["disc"]
    R = 3
    inside = (lambda x, y: x * x + y * y <= R * R + 1e-9) if disc else (lambda x, y: abs(x) <= R + 1e-9 and abs(y) <= R + 1e-9)
    fmin, fmax, at = math.inf, -math.inf, [0.0, 0.0]
    for i in range(81):
        for j in range(81):
            x, y = -R + 2 * R * i / 80, -R + 2 * R * j / 80
            if not inside(x, y):
                continue
            f = F["f"](P, x, y)
            if f < fmin:
                fmin, at = f, [x, y]
            fmax = max(fmax, f)
    for _ in range(400):
        g = F["g"](P, at[0], at[1])
        at = [at[0] - .02 * g[0], at[1] - .02 * g[1]]
    fmin = min(fmin, F["f"](P, at[0], at[1]))
    N = int(round(_cl(v.get("iters", 14), 1, 120)))
    rs = (v.get("runs") or [v])[:4]
    out = []
    for r in rs:
        multi = len(rs) > 1
        lr = _cl(r.get("lr", .1 if multi else v.get("lr", .1)) if multi else v.get("lr", .1), 1e-4, 5)
        mom = _cl(r.get("momentum", 0) if multi else v.get("momentum", 0), 0, .99)
        st = r.get("start", v.get("start")) or F["start"]
        x, y = _cl(st[0], -R, R), _cl(st[1], -R, R)
        path, vx, vy, div, exit_, far = [(x, y)], 0.0, 0.0, False, False, 0.0
        RX = R * 1.12
        for k in range(N * 4):
            if div:
                break
            try:
                g = F["g"](P, x, y)
                px, py = x, y
                vx, vy = mom * vx - lr * g[0], mom * vy - lr * g[1]
                x, y = x + vx, y + vy
                rr = math.hypot(x, y)
            except OverflowError:
                rr = math.inf
            if not math.isfinite(rr) or rr > R * 3:
                div = True
            if k >= N or exit_:
                far = max(far, rr if math.isfinite(rr) else 1e9)
                continue
            if not math.isfinite(rr) or rr > RX:
                exit_ = True
                path.append((px, py))   # (the crossing point; only its existence matters here)
                continue
            path.append((x, y))
        div = exit_ and (div or far > R * 1.6)
        ex, ey = path[-1]
        fe, g = F["f"](P, ex, ey), F["g"](P, ex, ey)
        if div:
            o = "diverged"
        elif (fe - fmin) < .04 * (fmax - fmin) * (.1 if name == "rosenbrock" else 1) and (name != "rosenbrock" or math.hypot(ex - at[0], ey - at[1]) < .45):
            o = "minimum"
        elif math.hypot(*g) < .05:
            o = "saddle" if name == "saddle" and abs(ey) < .4 else "local"
        else:
            o = "moving"
        out.append(dict(out=o, n=len(path) - 1, lr=lr, mom=mom))
    return out


def det3(M):
    return M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1]) - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0]) + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0])


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def eig_sym3(M):
    """Eigenvalues of a symmetric 3x3 (Jacobi), descending."""
    A = [row[:] for row in M]
    for _ in range(50):
        off = abs(A[0][1]) + abs(A[0][2]) + abs(A[1][2])
        if off < 1e-12:
            break
        for p, q in ((0, 1), (0, 2), (1, 2)):
            if abs(A[p][q]) < 1e-15:
                continue
            th = .5 * math.atan2(2 * A[p][q], A[q][q] - A[p][p])
            c, s = math.cos(th), math.sin(th)
            for k in range(3):
                x, y = A[k][p], A[k][q]
                A[k][p], A[k][q] = c * x - s * y, s * x + c * y
            for k in range(3):
                x, y = A[p][k], A[q][k]
                A[p][k], A[q][k] = c * x - s * y, s * x + c * y
    return sorted((A[i][i] for i in range(3)), reverse=True)


def num(x):
    """How the runtime prints a number (msG(x, 2)): at most two decimals, trailing zeros dropped."""
    x = round(x + 0.0, 2)
    return str(int(x)) if x == int(x) else f"{x:g}"


# ----------------------------------------------------------------------------------------------- topic data
def _pick_surface(r, cands, want):
    """The first candidate (seeded order) whose simulated outcome matches `want` (a function of the run outcomes)."""
    cs = list(cands)
    r.shuffle(cs)
    for v in cs:
        sim = surf_sim(v)
        if want(sim):
            return v, sim
    raise ValueError("no surface candidate gives the narrated outcome")


def _d_gd(r):
    cands = [{"fn": "valley", "lr": lr, "start": st, "iters": 14} for lr in (.1, .12, .14) for st in ([-2.3, 1.2], [2.2, 1.5], [-2.1, -1.5])]
    v, sim = _pick_surface(r, cands, lambda s: s[0]["out"] == "minimum")
    return v, dict(lr=num(v["lr"]))


def _d_lr(r):
    small, good, big = r.choice([.03, .04]), r.choice([.3, .35, .4]), r.choice([.72, .75, .8])
    st = r.choice([[-2.0, 1.0], [-1.9, -1.2], [1.8, 1.4]])
    # the three runs play one after another (too small -> about right -> too large), each pinned to the line that names it
    cands = [{"fn": "bowl", "b": 3, "iters": 14, "start": st, "sequence": True, "runs": [{"lr": small, "label": f"lr {num(small)}"}, {"lr": good, "label": f"lr {num(good)}"}, {"lr": bb, "label": f"lr {num(bb)}"}]}
             for bb in (big, .8, .85)]
    v, sim = _pick_surface(r, cands, lambda s: [x["out"] for x in s] == ["moving", "minimum", "diverged"])
    return v, dict(small=num(small), good=num(good), big=num(v["runs"][2]["lr"]))


def _d_mom(r):
    cands = [{"fn": "two_minima", "iters": 40, "start": st, "runs": [{"lr": lr, "label": "plain"}, {"lr": lr, "momentum": m, "label": "momentum"}]}
             for lr in (.3, .25) for m in (.85, .8, .9) for st in ([-2.6, 2.2], [-2.4, 2.4], [-2.7, 1.9])]
    v, sim = _pick_surface(r, cands, lambda s: s[0]["out"] == "local" and s[1]["out"] == "minimum")
    return v, dict(beta=num(v["runs"][1]["momentum"]))


def _d_saddle(r):
    cands = [{"fn": "saddle", "lr": lr, "iters": 40, "start": [-2.6, y0]} for lr in (.15, .12) for y0 in (.004, .003, .006)]
    v, sim = _pick_surface(r, cands, lambda s: s[0]["out"] == "minimum" and s[0]["n"] >= 30)
    return v, {}


def _d_land(r):
    cands = [{"fn": "ripples", "lr": lr, "iters": 24, "start": st} for lr in (.1, .12, .08) for st in ([-2.6, .2], [.2, 2.6], [2.6, -.3], [-.3, -2.6])]
    v, sim = _pick_surface(r, cands, lambda s: s[0]["out"] == "local")
    return v, {}


def _d_net(mode):
    def f(r):
        names = r.choice([(["cat", "dog"], ["ears", "fur", "size"]), (["spam", "ham"], ["links", "caps", "length"]), (["apple", "pear"], ["colour", "shape", "weight"])])
        v = {"layers": r.choice([[3, 4, 4, 2], [3, 5, 4, 2], [3, 4, 3, 2]]), "outputs": names[0], "inputs": names[1], "seed": r.randint(1, 50), "mode": mode, "target": 1}
        return v, dict(right=names[0][1])
    return f


def _d_pca(r):
    return {"mode": "pca", "n": r.choice([100, 110, 120]), "seed": r.randint(1, 40)}, {}


def _d_kmeans(r):
    return {"mode": "kmeans", "k": 3, "seed": r.randint(1, 40)}, {}


def _d_cls(r):
    return {"mode": "classify", "seed": r.randint(1, 40), "classes": r.choice([["spam", "not spam"], ["cats", "dogs"], ["green", "coral"]])}, {}


def _d_knn(r):
    return {"mode": "knn", "kn": 5, "seed": r.randint(1, 40), "classes": r.choice([["animals", "foods", "places"], ["sports", "music", "science"]])}, dict(kn=5)


def _d_map(r):
    M = r.choice([[[1.5, 1, 0], [0, 1, 0], [0, .5, 1.2]], [[2, 0, 0], [0, 1, .5], [0, 0, 1.5]], [[1, .5, 0], [0, 1.5, 0], [.5, 0, 1]]])
    d = det3(M)
    assert abs(d) > .1
    return {"mode": "transform", "matrix": M, "vectors": [{"v": [1, 1, 1], "label": "v"}]}, dict(det=num(d))


def _d_cross(r):
    a, b = r.choice([([1.8, .3, 0], [.6, 1.6, 0]), ([2, 0, 0], [.5, 1.5, 0]), ([1.5, .5, 0], [.4, 1.8, 0])])
    c = cross(a, b)
    area = math.sqrt(sum(x * x for x in c))
    return {"mode": "cross", "vectors": [{"v": a}, {"v": b}]}, dict(area=num(area))


def _d_eig(r):
    M = r.choice([[[2, 1, 0], [1, 2, 0], [0, 0, .5]], [[2.5, 0, .5], [0, 1, 0], [.5, 0, 2.5]]])
    ls = eig_sym3(M)
    assert len({round(x, 6) for x in ls}) == 3, "distinct eigenvalues only"
    return {"mode": "eigen", "matrix": M}, dict(l1=num(ls[0]))


# ----------------------------------------------------------------------------------------------- the catalogue
def _topics(topic):
    topic("gradient_descent_3d", "ml basics", "surface3d", ["Gradient Descent in 3D", "Rolling Down the Loss"],
          ["height is the loss", "always step downhill"], _d_gd,
          dict(q=["How does a model find the lowest point of its loss?", "How do you reach the bottom without a map?"],
               wrong=["People think training searches everywhere. It only feels the slope.", "You'd think the model sees the whole surface. It can't."],
               bet=["I bet the slope alone finds the bottom of this valley.", "I bet one simple rule reaches the bottom every time."],
               wow=["Every step of training is a ball rolling downhill.", "A model learns by rolling downhill. Literally."]),
          [["Every point on this surface is a setting of two weights. Height is the loss: how wrong the model is.", "Two weights on the floor, and the height above them is the loss."],
           ["At the ball, the gradient points straight uphill, the steepest way up.", "The gradient is the direction of steepest ascent."],
           ["So step the other way, against the gradient, scaled by the learning rate, {lr}.", "Take a step against it. The learning rate, {lr}, sets how far."],
           ["Step after step, the loss drops, and the ball settles at the bottom.", "Repeat, and it settles into the bottom of the valley."]],
          [["Steps are long where the surface is steep, and shrink as the ground flattens out.", "Notice the path curves: in a narrow valley the steepest way down isn't toward the minimum."]],
          ["So the next time a model is training, picture this:", "That's what learning looks like from above:"],
          "Part two: what happens when the steps are too big.",
          "Quick check: does the gradient point uphill or downhill? Comment.")

    topic("learning_rate_3d", "ml basics", "surface3d", ["The Learning Rate", "Too Small, Too Big"],
          ["one knob, three fates", "the size of every step"], _d_lr,
          dict(q=["Why can a bigger learning rate make training fail?", "How big should each step downhill be?"],
               wrong=["You'd think bigger steps always train faster. Watch the red one.", "People crank the learning rate up to go faster. It backfires."],
               bet=["I bet the biggest step size never reaches the bottom.", "Three step sizes, one bowl. I bet only one lands."],
               wow=["Same bowl, same rule, three completely different endings.", "Change only the step size, and training blows up."]),
          [["Same bowl, same start. Three step sizes, one at a time.", "One surface, one starting point, three learning rates, in turn."],
           ["First, too small: {small}. Every step is a crawl, and it is still far from the bottom.", "Too small first: {small}. It crawls and never gets there."],
           ["Then about right: {good}. It rolls straight down and settles at the bottom.", "Now {good}, about right: it heads straight down and settles."],
           ["Last, too large: {big}. It overshoots the valley again and again, until it flies off the surface.", "And {big}, too large: it jumps past the bottom every time, and finally blows up."]],
          [["Along the steepest direction, any step bigger than two over the curvature diverges.", "Real training often starts with a larger rate and shrinks it as the loss settles."]],
          ["So the next time training explodes, remember:", "That's why the learning rate matters:"],
          "Part two: momentum, a ball with memory.",
          "Quick check: loss rising every step, raise or lower the learning rate? Comment.")

    topic("momentum_3d", "ml basics", "surface3d", ["Momentum", "A Ball With Memory"],
          ["rolling past the small dips", "keep some of the last step"], _d_mom,
          dict(q=["How does an optimiser roll past a small dip?", "Why do optimisers give the ball a memory?"],
               wrong=["You'd think following the slope is enough. It gets stuck.", "People think momentum is just speed. It's memory."],
               bet=["I bet the ball with memory finds the deeper valley.", "I bet momentum ends somewhere completely different."],
               wow=["Same start, same slope, two completely different endings.", "One ball gets stuck. Only one rolls on."]),
          [["This surface has two valleys: a shallow one and a deeper one.", "Two dips: a shallow one, and a deeper one further on."],
           ["Plain gradient descent stops in the first dip it finds: the slope there is zero.", "Without memory, the ball settles in the shallow dip and stays."],
           ["Momentum keeps a running velocity: each step adds most of the last one, here {beta} of it.", "With momentum, {beta} of every step carries into the next."],
           ["So it rolls through the shallow dip and settles in the deeper valley.", "That carried speed takes it over the bump, into the deeper valley."]],
          [["Too much momentum overshoots and circles the bottom before it settles.", "Adam, the most popular optimiser, is momentum plus a separate step size per direction."]],
          ["So the next time you see beta in an optimiser, remember:", "That's why optimisers have memory:"],
          "Part two: Adam, and per-direction step sizes.",
          "Quick check: momentum of zero is which algorithm? Comment.")

    topic("saddle_points", "ml basics", "surface3d", ["Saddle Points", "Flat, But Not the Bottom"],
          ["up one way, down the other", "where the gradient vanishes"], _d_saddle,
          dict(q=["Why does training sometimes stall for no reason?", "What's flat but isn't the bottom?"],
               wrong=["People think a zero gradient means you're done. Not here.", "You'd think flat means minimum. It can be a saddle."],
               bet=["I bet the ball stalls here, then escapes.", "I bet this flat spot isn't the bottom."],
               wow=["The slope is zero here, and it's not a minimum.", "A zero gradient that isn't the answer."]),
          [["This surface curves up in one direction and down in the other, like a saddle.", "Up along one axis, down along the other: a saddle."],
           ["The ball rolls along the ridge toward the middle.", "Starting on the ridge, it heads for the centre."],
           ["At the centre the slope nearly vanishes, so the steps shrink to almost nothing.", "Near the saddle the gradient is tiny, and progress stalls."],
           ["Then a tiny sideways drift grows, and the ball rolls off into a valley.", "Eventually it slips sideways and drops into one of the valleys."]],
          [["In a model with millions of weights, most flat spots are saddles, not minima.", "Noise from mini-batches helps here: it nudges the ball off the ridge sooner."]],
          ["So the next time training plateaus, remember:", "That's why plateaus end:"],
          "Part two: how noise helps escape saddles.",
          "Quick check: at a saddle, is the gradient zero? Comment.")

    topic("loss_landscape", "ml basics", "surface3d", ["Loss Landscapes", "Bumpy Ground"],
          ["full of little dips", "where descent gets stuck"], _d_land,
          dict(q=["What does a real loss surface look like?", "Why doesn't descent always find the best answer?"],
               wrong=["People picture one smooth bowl. Real losses are bumpy.", "You'd think downhill always ends at the best point. It doesn't."],
               bet=["I bet the ball stops before the lowest point.", "I bet the ball never reaches the centre."],
               wow=["One big bowl, covered in little dips.", "Downhill isn't the same as the bottom."]),
          [["This loss is a big bowl covered in ripples: lots of small dips.", "Overall it's a bowl, but the surface is full of little pits."],
           ["The ball follows the gradient downhill, as always.", "Same rule: step against the gradient."],
           ["But it rolls into a small dip, where the slope is zero in every direction.", "It lands in a pit where every direction goes up."],
           ["Stuck in a local minimum, short of the lowest point.", "A local minimum: low, but not the lowest."]],
          [["Deep networks have so many weights that most local minima turn out almost as good as the best.", "Restarting from many points, or adding noise, helps escape small dips."]],
          ["So the next time you hear local minimum, picture this:", "That's the landscape training explores:"],
          "Part two: saddles, the other kind of flat spot.",
          "Quick check: in a local minimum, which way does the gradient point? Comment.")

    topic("forward_pass", "ml basics", "neural_net3d", ["The Forward Pass", "How a Network Answers"],
          ["layer by layer", "weighted sums, then a bend"], _d_net("forward"),
          dict(q=["What actually happens inside a neural network?", "How does a neural network turn numbers into an answer?"],
               wrong=["People think neural networks are magic. It's sums and bends.", "You'd think each neuron is smart. Each one just adds."],
               bet=["I bet every neuron does the exact same simple thing.", "I bet you can follow every number through this network."],
               wow=["Every neuron here does one multiply, one add, one bend.", "A whole network is only weighted sums, layer after layer."]),
          [["The inputs go in on the left, one neuron each.", "Numbers enter on the left."],
           ["Every line is a weight: blue pushes up, coral pushes down, thicker pushes harder.", "Each connection has a weight. Thick lines matter most."],
           ["Each neuron adds up its inputs times their weights, then bends the result with ReLU.", "A weighted sum, then a bend: ReLU keeps positives and zeroes the rest."],
           ["Layer after layer, until the last layer gives the answer as probabilities.", "The output layer turns the final sums into probabilities."]],
          [["Without the bend, every layer would collapse into one big linear map.", "Training never changes this process, only the weights on the lines."]],
          ["So the next time a model makes a prediction, remember:", "That's all a forward pass is:"],
          "Part two: backprop, how the weights learn.",
          "Quick check: what does ReLU do to a negative number? Comment.")

    topic("backprop", "ml basics", "neural_net3d", ["Backpropagation", "Blame, Flowing Backward"],
          ["the error flows back", "who's to blame for the mistake?"], _d_net("backprop"),
          dict(q=["How does a network learn from a wrong answer?", "How does each weight know how to change?"],
               wrong=["People think networks learn by trial and error. They learn by blame.", "You'd think you test each weight separately. One backward pass does all."],
               bet=["I bet one backward pass updates every weight at once.", "I bet the error itself tells every weight what to do."],
               wow=["Every weight gets its share of the blame at once.", "Errors actually flow backward through the network."]),
          [["The network made its guess, but the right answer was {right}.", "Its guess was off: the answer was {right}."],
           ["The loss measures how wrong it was. Now that error flows backward, layer by layer.", "Start from the error at the output, and send it back through the layers."],
           ["Each weight gets blame in proportion to how much it pushed the answer the wrong way.", "Bright lines carry big gradients: they mattered most."],
           ["Nudge every weight a little downhill, and the right answer gets more likely.", "One small step for every weight, and the right answer's probability goes up."]],
          [["It's the chain rule, applied once per layer, reusing what the layer above already computed.", "That reuse is why backprop costs about the same as one forward pass."]],
          ["So the next time a model trains, remember:", "That's what learning means inside a network:"],
          "Part two: why gradients can vanish in deep networks.",
          "Quick check: does backprop change the inputs or the weights? Comment.")

    topic("pca", "ml basics", "points3d", ["PCA", "Squashing a Cloud Flat"],
          ["keep the directions that matter", "the best flat view of a cloud"], _d_pca,
          dict(q=["How do you shrink data without losing what matters?", "How do you flatten a cloud of data and keep its shape?"],
               wrong=["You'd think dropping a dimension loses a third of the data. Barely.", "People think compression means losing detail. Not here."],
               bet=["I bet this cloud is almost flat already.", "I bet two directions explain almost everything here."],
               wow=["Three numbers per point, and one of them barely matters.", "Most data is flatter than it looks."]),
          [["Each point here has three numbers, so the data is a cloud in space.", "A cloud of points, three coordinates each."],
           ["The first principal component is the direction the cloud stretches the most.", "Find the direction of greatest spread: that's the first component."],
           ["The second is the most spread at right angles to it. The third is what's left, and it's thin.", "Then the next most spread, at right angles. What remains is tiny."],
           ["Keep the top two, project every point onto that plane, and almost all the spread survives.", "Flatten onto the plane of the top two, and the shape barely changes."]],
          [["The components are the eigenvectors of the data's covariance matrix.", "The variance along each component is its eigenvalue."]],
          ["So the next time you see a flat plot of big data, remember:", "That's how PCA compresses data:"],
          "Part two: when PCA fails, and curved data.",
          "Quick check: are principal components always at right angles? Comment.")

    topic("kmeans", "ml basics", "points3d", ["K-Means Clustering", "Finding Groups Without Labels"],
          ["assign, move, repeat", "three centres find three groups"], _d_kmeans,
          dict(q=["How does a computer find groups no one labelled?", "How do you sort points into groups without labels?"],
               wrong=["People think clustering needs labels. It needs just two rules.", "You'd think the starting guesses must be good. They don't."],
               bet=["I bet random starting centres still find the groups.", "I bet two tiny rules find these groups."],
               wow=["Two simple rules, repeated, and the groups appear.", "Nobody labelled these points. The algorithm finds the groups."]),
          [["Points in space, with no labels at all.", "A cloud of unlabelled points."],
           ["Drop three centres at random.", "Start with three centroids, placed anywhere."],
           ["Rule one: every point joins its nearest centre.", "Each point picks the closest centroid."],
           ["Rule two: each centre moves to the average of its points. Repeat until nothing moves.", "Move each centroid to the mean of its group, and repeat until it settles."]],
          [["Every round can only shrink the total spread, which is why it always stops.", "It can settle on a poor split, so in practice you run it from several random starts."]],
          ["So the next time an app groups your photos, remember:", "That's how k-means finds structure:"],
          "Part two: choosing the number of clusters.",
          "Quick check: what does the k in k-means stand for? Comment.")

    topic("linear_classifier", "ml basics", "points3d", ["Linear Classifiers", "One Flat Cut"],
          ["a plane splits the space", "which side are you on?"], _d_cls,
          dict(q=["How does a model separate two kinds of points?", "How can one flat plane classify things?"],
               wrong=["You'd think classifiers need complicated boundaries. Often one plane works.", "People think a model memorises examples. This one draws a plane."],
               bet=["I bet one flat plane separates almost all of these.", "I bet a single plane gets nearly every point right."],
               wow=["One plane, and most points land on the right side.", "A whole classifier is only one flat cut."]),
          [["Two kinds of points, mixed together in space.", "Two classes of points in space."],
           ["A linear classifier draws a flat plane through the space: w dot x plus b equals zero.", "The model is a plane: w dot x plus b equals zero."],
           ["The weight vector w sticks out of the plane and points to one class.", "The arrow w is perpendicular to the plane."],
           ["Points on one side get one label, points on the other side get the other. A few land on the wrong side.", "Which side you're on is the prediction. The circled ones are mistakes."]],
          [["Logistic regression and a single neuron are both this same plane.", "Neural networks bend the space first, so that a flat cut works at the end."]],
          ["So the next time a model says yes or no, remember:", "That's a linear classifier:"],
          "Part two: when no flat plane can separate the classes.",
          "Quick check: in 2D, what does the plane become? Comment.")

    topic("embeddings_knn", "ml basics", "points3d", ["Embeddings", "Similar Things, Close Together"],
          ["meaning as position", "the nearest neighbours vote"], _d_knn,
          dict(q=["How does a computer know two things are similar?", "How do recommendations know what you'll like?"],
               wrong=["You'd think similarity needs rules. It's just distance.", "People think AI understands meaning. It measures distance."],
               bet=["I bet the closest points tell you what this is.", "I bet distance alone can sort these points."],
               wow=["Meaning becomes position: similar things always sit close together.", "Similar things end up close together. Every time."]),
          [["An embedding turns each item into a point, so similar items land close together.", "Each item becomes a point in space: an embedding."],
           ["Here are three kinds of points, each in its own neighbourhood.", "Three groups, each clustered in its own region."],
           ["A new point arrives. Find its {kn} nearest neighbours.", "For a new point, measure the distance to everything and keep the closest {kn}."],
           ["They vote, and the new point joins the majority.", "The neighbours vote, and the majority wins."]],
          [["Real embeddings have hundreds of dimensions, but nearest neighbours works exactly the same way.", "Search engines and recommenders find nearest neighbours among billions of points."]],
          ["So the next time something recommends a song, remember:", "That's how similarity works in AI:"],
          "Part two: how embeddings are learned.",
          "Quick check: with an even number of neighbours, what can go wrong? Comment.")

    topic("linear_map_3d", "linear algebra", "vectors3d", ["Matrices in 3D", "Moving All of Space"],
          ["columns are where the axes land", "the cube's volume is the determinant"], _d_map,
          dict(q=["What does a 3 by 3 matrix actually do?", "What does a matrix do to all of space?"],
               wrong=["People think matrices are tables of numbers. They move space.", "You'd think you must track every point. Three arrows are enough."],
               bet=["I bet three arrows tell you everything about this matrix.", "I bet the columns tell you exactly where space goes."],
               wow=["Nine numbers, and the whole of space moves.", "A matrix moves every point in space at once."]),
          [["Here are the three basis arrows, and the unit cube they build.", "Three unit arrows, one along each axis, and their cube."],
           ["The matrix moves the whole grid at once, keeping lines straight and the origin fixed.", "Apply the matrix: every grid line stays straight, the origin stays put."],
           ["Each basis arrow lands on one column of the matrix.", "Where the arrows land is written in the columns."],
           ["And the cube's volume becomes the determinant, here {det}.", "The determinant, {det}, is how much volume grows."]],
          [["If the determinant were zero, the cube would be crushed flat into a plane.", "A negative determinant would mean space got flipped, like a mirror."]],
          ["So the next time you see a matrix, picture this:", "That's what a matrix really is:"],
          "Part two: composing two matrices.",
          "Quick check: what's the determinant of the identity matrix? Comment.")

    topic("cross_product", "linear algebra", "vectors3d", ["The Cross Product", "Perpendicular to Both"],
          ["an arrow out of the plane", "its length is the area"], _d_cross,
          dict(q=["Why does the cross product point out of the plane?", "What does a cross b actually mean?"],
               wrong=["People think the cross product is just a formula. It's an area.", "You'd think multiplying two arrows gives a number. Not this one."],
               bet=["I bet its length is exactly the parallelogram's area.", "I bet this arrow is perpendicular to both of them."],
               wow=["Two flat arrows make a third one standing straight up.", "Two arrows in, one perpendicular arrow out."]),
          [["Two arrows, a and b, lying in a plane.", "Start with two vectors, a and b."],
           ["Together they span a parallelogram.", "They form a parallelogram."],
           ["The cross product is a new arrow standing perpendicular to both.", "a cross b points straight out of that plane."],
           ["Its length is the parallelogram's area, here {area}.", "And its length equals the area, {area}."]],
          [["Swap the order and it points the other way: b cross a is minus a cross b.", "Use your right hand: fingers from a to b, thumb along a cross b."]],
          ["So the next time you compute a normal vector, remember:", "That's the cross product:"],
          "Part two: torque, a cross product you can feel.",
          "Quick check: what is a cross a? Comment.")

    topic("eigenvectors_3d", "linear algebra", "vectors3d", ["Eigenvectors in 3D", "Directions That Don't Turn"],
          ["only stretched, never turned", "the stretch is the eigenvalue"], _d_eig,
          dict(q=["Which directions does a matrix leave pointing the same way?", "What makes an eigenvector special?"],
               wrong=["You'd think a matrix turns every arrow. Some only stretch.", "People think eigenvectors are abstract. They're directions that don't turn."],
               bet=["I bet some directions survive this matrix without turning.", "I bet three lines here never turn at all."],
               wow=["Space twists, but these lines never turn.", "Most arrows turn. These just stretch."]),
          [["A matrix moves almost every arrow off its own line.", "Apply a matrix and most arrows rotate away."],
           ["But a few directions are special: arrows along them stay on their line.", "Some directions only get longer or shorter."],
           ["These are the eigenvectors. The matrix just stretches them.", "Those are eigenvectors: stretched, never turned."],
           ["The stretch factor is the eigenvalue: the biggest here is {l1}.", "How much each one stretches is its eigenvalue, up to {l1}."]],
          [["A symmetric matrix always has eigenvectors at right angles to each other.", "PCA is exactly this: the eigenvectors of the data's covariance."]],
          ["So the next time someone says eigenvector, remember:", "That's what eigenvectors are:"],
          "Part two: diagonalising with eigenvectors.",
          "Quick check: does a pure rotation have real eigenvectors? Comment.")


DEEP3D = {
    "gradient_descent_3d": ["Real models have millions of weights, so the surface has millions of dimensions, but the rule is the same.",
                            "The learning rate is the one number that decides whether this works at all."],
    "learning_rate_3d": ["Many teams warm up: start small, grow the rate, then decay it as training ends."],
    "momentum_3d": ["A momentum of nine tenths makes a steady slope move about ten times faster."],
    "saddle_points": ["Along the ridge the surface curves up; across it, down. The gradient is zero in both."],
    "loss_landscape": ["Wider valleys tend to generalise better than sharp, narrow ones."],
    "forward_pass": ["Each layer is a matrix multiply plus a bend, which is why GPUs are so good at it."],
    "backprop": ["Backprop was popularised in the nineteen eighties, and every modern network still trains this way."],
    "pca": ["Images of faces, gene data, word counts: most real data sits near a much flatter shape."],
    "kmeans": ["Colour quantisation in images is k-means on pixel colours."],
    "linear_classifier": ["Training moves the plane to make the mistakes as few and as small as possible."],
    "embeddings_knn": ["Distance in embedding space is often measured by the angle between arrows, called cosine similarity."],
    "linear_map_3d": ["Graphics cards apply matrices like this to every vertex of every frame."],
    "cross_product": ["Physics uses it everywhere: torque, angular momentum, magnetic force."],
    "eigenvectors_3d": ["Google's original PageRank was an eigenvector of the web's link matrix."],
}


def register(M):
    """Add the 3D topics to director/mathshort.py's catalogue (called from the marked hook at the end of that file)."""
    if getattr(M, "_m3d_registered", False):
        return
    _topics(M.topic)
    for k, v in DEEP3D.items():
        M.DEEP.setdefault(k, v)
    M.TYPES = tuple(M.TYPES) + tuple(t for t in TYPES3D if t not in M.TYPES)
    for k, v in FIELDS3D.items():
        M._FIELDS.setdefault(k, v)
    M._m3d_registered = True

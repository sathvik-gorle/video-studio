# manim_lib — 3Blue1Brown-style clips for studio

A spec visual of type `manim` is rendered at build time by `engine/prebuild.py`. The steps are:

1. The visual is rendered with Manim, timed to the scene's narration.
2. The result becomes a JPEG frame sequence.
3. The visual is rewritten to a runtime `clip` visual.

## Using it in a spec

**Template form** (preferred):

```json
{"type": "manim", "template": "function_plot",
 "args": {"fn": "sin(x)", "x_range": [-3, 3], "mode": "tangent", "title": "Slope of sin",
          "cues": {"tangent": "the slope"}},
 "heading": "Derivatives", "caption": "tangent line sweep"}
```

**Raw code form** (full Python, for one-off scenes). This form runs only when the spec has top-level `"allowScripts": true`, the same gate as the html visual's `js`. Without it the scene is refused before anything is written or executed, and its fallback is shown. Never set `allowScripts` for specs drafted from ingested or web content.

Every render, template or code, runs with:
- a minimal environment;
- cwd and HOME set to the clip's cache dir;
- on macOS, `sandbox-exec`, which denies network, writes outside that dir, and reads of files under `/Users`, `/Volumes` and `/etc` other than the Python install, the engine, fonts and the TeX tree. Raw `code` is refused when `sandbox_available()` is false.
- TeX in paranoid mode (`openin_any=p`, `openout_any=p`, `shell_escape=f`, `-no-shell-escape`). Paranoid mode blocks absolute writes and shell escape, but TeX Live still allows `\input` of absolute paths; the allowlist and the sandbox cover that.

Template input is checked:
- `args` must be plain JSON;
- `fn` expressions go through `safemath.py`, an AST whitelist interpreter with no `eval`;
- `M()` LaTeX is allowlisted: only known math commands, `\begin`/`\end` only for aligned, align\*, gathered, matrix variants, cases and array, and no `@`, `^^`, raw `#` or `%`. Rejected formulas render as Unicode text instead of failing the scene.

`test_security.py` covers all of this.

```json
{"type": "manim", "scene": "Pulse", "code": "class Pulse(StudioScene):\n    def construct(self):\n        c = Circle(color=C('acc'))\n        self.beat(self.cue('circle', .5), Create(c))\n        self.finish()"}
```

Optional keys:

| Key | Purpose |
|---|---|
| `heading`, `caption`, `kicker`, `credit`, `fit` | Passed through to the resulting `clip`. |
| `fallback` | A visual used if the render fails. Without it, a `statement` built from the heading or caption is used. |
| `palette` | Per-visual colour overrides, e.g. `{"acc": "#ff8800"}`. |
| `scale` | Render-resolution multiplier, e.g. `0.5` for drafts. |

**What prebuild does:**
- The duration is the scene's `dur` from `timeline.json`.
- `CUES` are the scene's cues. The clip is padded to the exact duration by holding the last frame.
- Results are cached by a content hash in `<project>/cache/manim/<key>/`. The hash covers the code, args, resolution, fps, duration, cues, this library and the Manim version.
- Clips render in parallel.
- A failure never stops the build:
  - the error is printed;
  - the full log goes to `<project>/logs/manim/<scene>.log`;
  - the fallback visual is shown instead.
- Failures are cached. Set `STUDIO_MANIM_RETRY=1` to retry them.

## Injected globals (every generated scene file)

| Name | Meaning |
|---|---|
| `DURATION` | Scene length in seconds, taken from the narration. |
| `CUES` | `{phrase: seconds}` (scene-local) from the spec's `cue` keys. |
| `PHRASES` | Narration phrases `[{text, start, end}]` (scene-local). `cue_time()` searches these when a phrase is not in `CUES`, so template `args.cues` work without declaring cues. |
| `PALETTE` | Theme colours as flat hex: `bg fg muted acc acc2 c3 c4 blue teal green yellow red purple orange`, plus `font`. |
| `ARGS` | The visual's `args`. |
| `WIDTH`, `HEIGHT`, `FPS` | Output format. |

## StudioScene helpers

Subclass `StudioScene` instead of `Scene`.

| Helper | What it does |
|---|---|
| `self.D`, `self.A`, `self.P` | Duration, args and palette. |
| `self.cue("phrase", default)` | Time when the phrase is spoken. |
| `self.at(t)` | Waits until scene time `t`. |
| `self.beat(t, *anims, rt=1, until=None)` | Waits until `t`, then plays the animations. The run time is clipped so the beat finishes before `until`/`DURATION`. |
| `self.finish()` | Holds until `DURATION`. |
| `self.title(text)` | Builds a title mobject. |

Module-level helpers:

| Helper | What it does |
|---|---|
| `T(text, size, color)` | Theme-font text. |
| `CODE(text)` | Monospace text. |
| `M(latex)` | Math (see below). |
| `C("acc")` | A palette colour. |
| `mix(a, b, t)` | Blends two colours. |
| `fit(mob, w, h)` | Scales a mobject to fit. |
| `schedule(n, names)` | Beat times from cues, or evenly spaced. |

**Rules:**
- Backgrounds and fills are flat palette colours only. No gradients, glows or mesh backgrounds.
- `M()` uses `MathTex` when `latex` and `dvisvgm` are installed. Otherwise it renders a Unicode approximation, e.g. `e^{i\pi}` becomes `e^(iπ)`.

## Templates

All templates also accept `title`.

`cues` maps beat names to a phrase or to seconds. `equation_chain` is the exception: it takes a list, one entry per step.

Math expressions (`fn`) are restricted to:
- `x`, `y`;
- numpy math (`sin cos tan exp log sqrt abs tanh …`);
- `pi`, `e`, `relu`, `sigmoid`.

The example frames below are frame 200 of an 8 s, 1280x720 render in the `slate` theme with default args.

| template (aliases) | args (defaults) | cue beats | example |
|---|---|---|---|
| `equation_chain` (equation) | `steps` [latex…], `notes` [str per step], `size` 72 | list, one per step | ![](examples/equation_chain.jpg) |
| `function_plot` (plot, tangent, area) | `fn` "x\*\*2", `x_range` [-3,3], `y_range` auto, `mode` plot/tangent/area/riemann/all ("all"), `from`/`to` area bounds, `tangent` [x0,x1] sweep, `label` latex, `integral` true | draw, tangent, area | ![](examples/function_plot.jpg) |
| `matrix_transform` (matrix, linear_transform) | `matrix` [[1,1],[0,1]], `vectors` [[x,y]…], `show_basis` true, `show_det` true, `then` second matrix | transform, transform2 | ![](examples/matrix_transform.jpg) |
| `neural_network` (nn) | `layers` [3,5,4,2], `inputs`, `outputs`, `layer_names` (label lists), `passes` 1, `seed` 7 | — | ![](examples/neural_network.jpg) |
| `attention` (heatmap) | `tokens` ["The","cat",…], `weights` [[…]] rows=queries (random if absent), `query` index, `causal` false, `show_values` true, `rows_label`/`cols_label` | query | ![](examples/attention.jpg) |
| `gradient_descent` (gd) | `fn` "x\*\*2 + 3\*y\*\*2" (2-D contours) or a function of x with `dim` 1, `start` [x,y], `lr` 0.1, `steps` 12, `x_range`, `y_range` [-2,2], `levels` 7 | — | ![](examples/gradient_descent.jpg) |
| `distribution` (probability, sampling) | `kind` normal/binomial/uniform/poisson/exponential/geometric/dice, `params` {mu,sigma / n,p / a,b / lam / p / dice}, `samples` 400, `bins` 20, `seed` | curve | ![](examples/distribution.jpg) |
| `sorting` (sort, array) | `values` [5,2,8,1,9,3,7,4], `algorithm` bubble/insertion/selection/quick, `style` bars/boxes | — | ![](examples/sorting.jpg) |
| `graph_traversal` (bfs, dfs, tree, graph) | `nodes`, `edges` [[u,v]…], `start`, `algorithm` bfs/dfs, `layout` tree/circle/spring, `directed` false | — | ![](examples/graph_traversal.jpg) |
| `number_line` (induction) | `range` [0,10], `points` [[x,"label"]…], `hops` [[from,to,"label"]…], `induction` {base, upto, label "P(n)"} | — | ![](examples/number_line.jpg) |
| `counting_grid` (counting, combinatorics) | `rows` 3, `cols` 4 or `row_items`/`col_items`, `mode` product/pairs/choose, `row_label`, `col_label` | — | ![](examples/counting_grid.jpg) |

Beats with no cue are spread evenly across the narration. `catalog.py` holds the name and alias registry, and importing it does not import Manim.

## Checking a clip: `studio manim-test`

```sh
studio manim-test --template attention --args '{"tokens":["I","like","tea"],"query":1}' --dur 6 --theme slate
studio manim-test my_scene.py MyScene --dur 10 --cues '{"circle": 2.5}' --res 1080x1920
```

The command:
1. renders the clip;
2. prints the frame-cache path;
3. writes a 6-frame contact sheet to `~/VideoStudio/manim-test/<name>.jpg`.

Look at the sheet before you use a template in a video.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `STUDIO_MANIM_WORKERS` | min(6, cpus/2) | Number of parallel renders. |
| `STUDIO_MANIM_TIMEOUT` | 900 | Per-clip timeout in seconds. |
| `STUDIO_MANIM_SCALE` | 1 | Render-resolution multiplier. Frames stay at the smaller size, and the runtime `clip` scales them with `fit: contain`. |
| `STUDIO_MANIM_RETRY` | unset | `1` re-renders clips whose cached render failed. |

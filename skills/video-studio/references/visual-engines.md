# Choosing a visual engine

Prefer the first option that can show the idea. Native types are fast, crisp, cue-synced and need no trust. Manim and 3D cost render time, so use them where motion *is* the explanation.

## 1. Native runtime types (default; most scenes)

The full list is in `engine/runtime/catalog.json`. Fields are in [spec.md](spec.md); when to use each type is in [visual-library.md](visual-library.md).

- **Teaching:** `derivation` `equation` `plot` `proof` `definition` `theorem` `example` `quiz` `recap` `table` `structure` `trace` `network` `figure` `page` `chapter` `agenda`
- **General:** `title` `statement` `bullets` `stat` `chart` `compare` `timeline` `flow` `diagram` `code` `cards` `checklist` `quote` `rank` `image` `outro`

`plot` handles tangents, secants, Riemann sums and parameter sweeps. `structure` animates arrays, lists, stacks, queues, trees, graphs, hashes and matrices op by op. `trace` steps through code with variables or a stack/heap view. Reach for these before Manim.

## 2. Manim templates (`{"type": "manim", "template": …, "args": {…}}`)

Use a template when a continuous transformation teaches the point:

| Template | Use it for |
|---|---|
| `equation_chain` | an equation morphing through steps |
| `function_plot` | tangent, area and Riemann views of a function |
| `matrix_transform` | linear maps, determinants |
| `neural_network` | a forward pass through layers |
| `attention` | an attention heatmap, with a query row |
| `gradient_descent` | descent on a contour plot or a curve |
| `distribution` | sampling building a histogram |
| `sorting` | bubble, insertion, selection or quick sort |
| `graph_traversal` | BFS and DFS |
| `number_line` | hops, induction |
| `counting_grid` | products, pairs, choose |

- Args, aliases and cue beats: `engine/manim_lib/README.md`. Pass `heading`, `caption` and an optional `fallback` visual.
- **Try an unfamiliar template before using it:**
  `studio manim-test --template attention --args '{"tokens":["I","like","tea"],"query":1}' --dur 6 --theme slate`
  Then Read the contact sheet it writes to `~/VideoStudio/manim-test/<name>.jpg`.
- **Cost:** seconds per clip, about 20 s for a clip's first LaTeX compile. Clips are cached by content hash and render in parallel. A failed clip never stops the build: its fallback is shown, and the log is in `logs/manim/<scene>.log`.
- **Raw Manim `code` needs the user's trust**, because it is arbitrary Python. Don't write it. If no template fits, use `plot`, `derivation` or `structure`, or ask the user whether a trusted custom scene is worth it.

## 3. `model3d` (physical objects)

- **Use it for** mechanisms, assemblies and cut-aways: gears, engines, a CPU package, a cell model, a bridge truss. Use 1–3 per video. The model is a Sculta script (Z-up, mm), run sandboxed and cached as a GLB.
- **Steps:** `orbit` `focus` `explode` `section` `highlight` `label` `spin`. Recipes are in [visual-library.md](visual-library.md) under "3D scenes".
- **If Sculta is missing or the script fails,** the scene falls back to a `statement`. The reason is in `logs/models/<scene>.log`.

## 4. Characters and worlds (`scene3d`, `chat`)

- Mainly for entertainment shorts (see the **shorts** skill).
- In long-form, a short `scene3d` cameo can dramatize a misconception (two characters arguing wrong vs right). Use at most one per chapter.
- The 2D stick-figure type `rig2d` is retired (quality); never write new `rig2d` scenes. Old projects that have them still render.

## 5. `html` signature scenes

- HTML and CSS always render. The `js` runs only after the user trusts the project (`studio trust <project>`, their decision).
- Without trust, design the markup so its static state is a good final frame. Set `static_after`.
- Use 1–3 per video at most, for moments no type covers (a dot matrix, a bar race, a product UI mock). Recipes: [visual-library.md](visual-library.md).
- At delivery, list the scenes whose animation waits on trust.

## 6. Source material (`page`, `figure`)

- **`page`:** `source` and `page` from `sources/pack.json`; `zoom` is `[x, y, w, h]` in %; `highlights` are `{rect, cue}`. It shows the user's own slide or reading. Use it at least once per chapter in class reviews.
- **`figure`:** a pack figure `id` or `src`, plus `callouts` and `zooms`. For a paper's key figure: rebuild it natively first, then show the original as evidence.

## Images

`studio images <project> "<query>" -n 5` downloads openly licensed photos and their credits (`assets/credits.json`). Use photos only when they add truth (a place, a historical object). Credit them on screen. If nothing is found, draw it with code instead.

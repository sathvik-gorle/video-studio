# Educational short presets

Distilled from `docs/research/shorts.md` and `shorts-presets.json`. Times are seconds.

| Preset | Length | Beats | Visuals | Voice | Captions |
|---|---|---|---|---|---|
| `explain-45` | 40–50 | hook 0–3 · setup 3–10 · build 10–30 · twist 30–40 · payoff + loop 40–45 | one evolving canvas: `diagram`, `flow`, `stat`, `statement` | am_michael 1.08 | karaoke |
| `guess-reveal` | 38–45 | hook 0–3.4 · setup 3.4–12 · quiz 12–15 (2.5 s "pause and guess") · reveal 15–32 · twist 32–39 · loop 39–42 | `quiz` (with `countdown`), `structure`, `stat`, Manim templates | am_puck 1.08 | karaoke |
| `algo-race` | 35–45 | hook 0–3 · setup 3–9 · race 9–27 · why 27–37 · loop 37–41 | Manim `sorting` or `graph_traversal`, `structure`, `code` with highlights | am_michael 1.06 | minimal |
| `visual-proof` | 35–55 | hook 0–3.5 · construct 3.5–18 · transform 18–35 · connect 35–44 · loop 44–48 | Manim `equation_chain`, `function_plot`, `counting_grid`; `derivation` | bf_emma 1.02 | minimal |
| `number-hurts` | 35–45 | hook 0–3 · setup 3–10 · show 10–28 · twist 28–37 · loop 37–41 | `stat` counters, a line `chart`, `compare` | am_michael 1.06 | pop |
| `myth-fact` | 22–35 | hook 0–2.5 · evidence 2.5–18 · fact 18–26 · loop 26–29 | `compare` (MYTH vs FACT), `statement`, one supporting graphic | am_fenrir 1.1 | pop |
| `paper-in-60` | 45–60 | hook 0–3.5 · problem 3.5–13 · trick 13–35 · evidence 35–47 · loop 47–52 | `page` (ingested), `network` or `diagram`, `stat` or `chart` | bm_george 1.04 | karaoke |
| `map-history` | 40–60 | hook 0–3.5 · context 3.5–14 · events 14–40 · twist 40–50 · loop 50–54 | `timeline`, `image` (credited), `diagram`; theme `editorial` | bm_george 1.04 | minimal |
| `stick-scenario` | 35–50 | hook 0–3 · setup 3–10 · steps 10–34 · twist 34–42 · loop 42–45 | `rig2d` (stick, paper set), `cards` | af_bella 1.08 | karaoke |
| `two-voice` | 30–45 | hook 0–3 · exchange 3–28 · twist 28–36 · loop 36–39 | `rig2d` with two characters and `lines`, a shared `diagram` | am_puck + af_heart 1.05–1.08 | speaker |

**Default:** `explain-45`. For math or CS prefer `guess-reveal`, `algo-race` or `visual-proof`. When the user hands over a paper, use `paper-in-60` (run `studio ingest` first).

## Hook patterns (rotate them)

1. Counter-intuitive claim.
2. "Most people get this wrong."
3. A shocking number.
4. "Stop doing X."
5. "Why does X?"
6. "Pause and guess."
7. The answer first, then "here's why."
8. A myth stamp.

## Craft

- **One persistent canvas.** Evolve one board, equation or array rather than cutting between unrelated scenes. Use `continue`-style sequences: the same visual type across scenes with `"transition": "cut"`.
- **Twist at about 70%** to re-hook.
- **On-screen text:**
  - ≤ 6 words of non-caption text at once;
  - key numbers huge;
  - the accent colour only on the focal element.
- **Text-heavy formats** (proofs, maps) use `minimal` or `karaoke` captions so the visual keeps its room.
- **Themes:** `poster` for punchy formats, `slate` or `chalkboard` for proofs, `ledger` for money, `editorial` for history and papers, `swiss` for clean explainers. Flat backgrounds only.
- **Audio:** music 8–12 dB under the voice; 1–3 hero SFX; no whoosh on every cut.
- **Lengths:** 35–50 s for YouTube-first shorts; 61–75 s only when TikTok's over-a-minute rewards matter; 20–30 s for punchline formats.

## Checklist

- [ ] Frame 0 is thumbnail-grade, with the hook text visible.
- [ ] Hook ≤ 8 words, and a specific claim.
- [ ] One idea, a twist at about 70%, the payoff at the end, loop or cut.
- [ ] Every number fact-checked, with sources in the delivery note.
- [ ] Anti-template comparison against the last 3 shorts is written in `brief.md`.
- [ ] Captions in the band; nothing under the UI rails; `safeZone` removed before `make`.

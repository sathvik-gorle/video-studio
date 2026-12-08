# Educational short presets

Distilled from `docs/research/shorts.md` and `shorts-presets.json`. Times are seconds.

**All the generic educational presets are retired** (2026-12-07, for quality: they rendered as static text slides). The app, `studio auto --style` and the director no longer offer them; `--style <id>` stops and names the replacement. Old projects still render.

| Retired | Use instead |
|---|---|
| `explain-45`, `guess-reveal`, `algo-race`, `visual-proof`, `number-hurts` | `mathshort` (animated maths and algorithms) |
| `myth-fact`, `paper-in-60`, `two-voice` | `duo` (host + robot sidekick explainer); for a whole paper use `--mode paper` |
| `map-history` | `inkstory` (sourced true stories) |
| `stick-scenario` | `inkstory` (2D stick figures were cut) |

**Default:** `mathshort` for maths or CS, `duo` for any other explainer, `inkstory` for history and true stories. The hooks and craft notes below still apply to them.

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

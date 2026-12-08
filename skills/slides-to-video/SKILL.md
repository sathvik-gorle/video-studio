---
name: slides-to-video
description: Turn a slide deck (.pptx, .key exported to PDF, or a slides PDF, plus optional speaker notes) into a narrated walkthrough video in which each slide is zoomed and highlighted on the spoken word, and key diagrams are rebuilt as animations. Use when the user says turn my slides or deck or presentation into a video, narrate my slides, record a lecture from my PowerPoint, or uploads a .pptx and wants a video.
---

# Slides to video

This skill runs the **video-studio** loop (read its SKILL.md for the commands) with a slide-walkthrough structure. Mode name: `slides`.

## Defaults (don't ask)

| Item | Default |
|---|---|
| Length | 0.6–1.2 min per content slide (title, agenda and thank-you slides are skipped). The user's minutes win |
| Theme | matched to the deck: `swiss` for light, clean decks; `lecture` or `slate` for dark ones |
| Voice | `af_heart` or `am_michael` at 1.0 |
| Music | `calm` at 0.10 |
| Format | landscape |

**Input formats.** Ingest reads PDF, PPTX, DOCX, Markdown, TXT, HTML, TeX, folders and URLs.
- **Keynote `.key`:** not read. Ask the user to export it to PDF (File → Export To → PDF), or export it yourself if you can open it.
- **PPTX:** text and speaker notes come through, but slide *images* (needed for `page` visuals) only appear when LibreOffice (`soffice`) is installed. If `sources/pages/` is empty after ingest, ingest a PDF export of the same deck too (`studio ingest <project> deck.pdf --as slides`). Use the PPTX for the notes and the PDF for the pictures.

## Steps

1. **Recall** (`studio learn show`, `presets.slides`), then `studio new "<deck-name>" --format landscape --theme <theme>`.
2. **Ingest:** `studio ingest <project> <deck.pdf | deck.pptx> --plan --minutes <N>`.
   - Add `--as slides` when a PDF deck is detected as a document.
   - Page images land in `sources/pages/<source>-<page>.jpg`.
   - Speaker notes (PPTX) appear in the pack text as "Speaker notes: …". They are the author's intent, so use them.
3. **Read the deck:**
   - `sources/outline.md` gives the section titles, which become the agenda and chapters;
   - `sources/pack.json` `sources[].id` and page numbers drive the `page` visuals.
   Look at a few page images to judge layout density.
4. **Outline** using the structure below. Group slides into chapters of 4–8 min, using the deck's own sections.
5. **Per slide, write 1–4 scenes:**
   - **`page`** with `source` and `page`;
   - **`zoom`** `[x, y, w, h]` (%) on the region being discussed, so slide text is at least 28 px tall at 1080p;
   - **`highlights`** `[{rect, cue}]` timed to the phrase that names each part.
   Explain what the slide *doesn't* say. Never read its bullets aloud.
6. **Every 3–5 slides, cut away from the slide** to one natively rebuilt visual: the slide's diagram as `diagram` or `flow`, its formula as `equation` or `derivation`, its code as `code` or `trace`, its chart as `chart`. The slide is evidence; the rebuild is the explanation.
7. **TTS → preview → look → fix → make → QA → deliver.**

## Structure (share of runtime)

| Segment | Share | Content |
|---|---|---|
| Hook + agenda | 0.05 | Why this deck matters; an `agenda` built from its section titles |
| Slide blocks | 0.82 | As above, with a rebuild every 3–5 slides |
| Checks | 0.08 | One `quiz` per deck section |
| Recap | 0.05 | A `recap` or `checklist` |

Cadence: a quiz at least every 5 min; segments ≤ 5 min.

## Rules

- Skip the title, agenda, "questions?" and thank-you slides (cover the agenda in the hook).
- One idea per scene. If a slide carries 3 ideas, use 3 scenes on the same `page` with different `zoom` and `highlights` (`transition: "cut"` between them, so it doesn't flicker).
- Match the deck's terminology exactly.
- If the deck has almost no text (image slides), lean on speaker notes or the user's prompt. If neither exists, ask once what each section is about, or proceed and list your assumptions.

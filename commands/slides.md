---
description: Turn a slide deck (PPTX or PDF) into a narrated walkthrough video with zooms and highlights
argument-hint: "<deck.pptx | deck.pdf> [minutes]"
---

Use the **slides-to-video** skill to turn this deck into a narrated video, then deliver the MP4.

Request: $ARGUMENTS

- If the deck is a Keynote file, ask the user to export it to PDF first.
- If no deck path is given, look for `.pptx` or `.pdf` files in the current directory and propose the likeliest one.

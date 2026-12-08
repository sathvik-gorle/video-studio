---
description: Make a narrated, animated video (long-form by default) from a topic, files or a voice memo
argument-hint: "<what the video is about> [files, URLs or arXiv ids] [length]"
---

Use the **video-studio** skill to produce this video end to end, then deliver the MP4 path with a short summary.

Request: $ARGUMENTS

- If the request is empty, ask in one line what the video should be about, and offer an example.
- Route to lecture-review, paper-explainer, slides-to-video or shorts if the request fits one of them better (video-studio's routing table).
- Don't ask questions a reasonable default answers. List your assumptions at delivery instead.

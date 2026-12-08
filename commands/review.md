---
description: Make a class review or exam-cram video from course files (PDFs, slides, notes, study guides), up to an hour
argument-hint: "<files or folder> [minutes] [exam/topic scope]"
---

Use the **lecture-review** skill to turn these course materials into a chaptered review video, and deliver the MP4 with its chapter list.

Request: $ARGUMENTS

- Treat paths, folders and globs in the request as the sources for `studio ingest`. If no files are given, look for recent PDFs or slides in the current directory and propose them. If there are none, ask for the folder.
- A number followed by "min", "minutes" or "hour" sets the length. Otherwise size it from `studio ingest --plan`.
- "cram", "tomorrow" or "last minute" means the exam-cram structure.

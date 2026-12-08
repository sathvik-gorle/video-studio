---
description: Open the Video Studio app (local web UI for designs, voices, presets, jobs and feedback)
allowed-tools: Bash(studio app*), Bash(~/VideoStudio/bin/studio app*)
---

Open the Studio app for the user.

1. Run `studio app` (or `~/VideoStudio/bin/studio app` if `studio` is not on PATH) **in the background**: it is a long-running server.
   - If an instance is already running, it says so, reopens the browser and exits.
   - Otherwise it serves on 127.0.0.1:8765, or the next free port, and opens the browser.
2. Read the first lines of its output and give the user the URL.
3. Tell the user it only listens on this computer (127.0.0.1). In the app they can pick designs, voices and per-mode presets, start videos, and leave feedback. Both Claude and the local director read what it saves.

$ARGUMENTS

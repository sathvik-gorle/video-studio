---
description: Check the Video Studio installation (engine, voice, renderer, LaTeX/Manim, local LLMs, plugin) and suggest fixes
allowed-tools: Bash(studio doctor*), Bash(studio models*), Bash(~/VideoStudio/bin/studio *), Bash(ls *), Bash(du -sh *), Bash(df -h *), Bash(command -v *), Bash(claude plugin list*), Bash(bash -c *)
---

Run a health check of the Video Studio setup and report it as a short ✓/✗ table with one fix per ✗. Use the **studio-local** skill's troubleshooting table for the fixes. Change nothing without asking.

Checks:
1. `studio doctor`. If `studio` is not on PATH, use `~/VideoStudio/bin/studio doctor`, and report that the PATH link is missing.
2. LaTeX and Manim: `bash -c 'source ~/VideoStudio/bin/env.sh && command -v latex dvisvgm manim'`.
3. Local LLMs: `studio models`. Is Ollama running? Which models are installed? What are the role mappings?
4. 3D: `ls ~/VideoStudio/tools/sculta/node_modules/sculta-3d/package.json` (Sculta for `model3d`). Optional: `command -v blender`.
5. Plugin: `claude plugin list` should show `studio@videostudio` enabled.
6. Disk: `du -sh ~/VideoStudio/projects ~/VideoStudio/models` and `df -h ~`.

End with the single most important fix, if any.

$ARGUMENTS

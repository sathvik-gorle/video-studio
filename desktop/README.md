# Video Studio.app (macOS)

A thin native window around the local Studio web app. Swift + AppKit + WKWebView, built with
`swiftc` from the Xcode Command Line Tools. No Xcode project, no dependencies.

## Build, install, test

```bash
desktop/build.sh      # -> desktop/build/Video Studio.app (universal, ad-hoc signed)
desktop/install.sh    # build + copy to ~/Applications/Video Studio.app (no sudo, asks nothing)
desktop/test.sh       # smoke test: build, launch, server reachable, quit/crash cleanup, missing-engine alert
```

Needs the engine installed first (`./install.sh` in the repo root, see the main README).

## What it does

- Looks for the engine in `~/VideoStudio` (`VIDEOSTUDIO_HOME` overrides it). If it is missing, it shows the one install step (the only thing done outside the app).
- If a Studio server is already running (`~/VideoStudio/app/server.json`), it attaches to it and leaves it running on quit.
  Otherwise it runs the Studio server (127.0.0.1, port 8765 or the next free one), waits until it answers,
  and stops it on quit. If the app crashes, a small watchdog stops the server too. Video jobs run in their own
  sessions and keep going either way.
- The window only shows `http://127.0.0.1:<port>`; other http(s) links open in your browser; every other scheme is blocked.
- Project files the page links to are opened with the default app (video, audio, images, text only) or revealed in Finder,
  and only if they resolve (symlinks included) inside `~/VideoStudio/projects` or the repo's `samples/`.
  Other downloads (e.g. sources.zip) go to ~/Downloads.
- Files dropped anywhere on the window go to the Long-form page's existing upload drop zone.
- Posts "Video ready: <title>" when a job finishes (asks for notification permission the first time it sees a job);
  clicking it opens the project in the app.
- Menus: New Short ⌘N, New Video ⇧⌘N; Go: New Video ⌘1, Shorts ⌘2, Music ⌘3, Library ⌘4, System ⌘5, Open Projects Folder ⇧⌘O;
  Reload ⌘R, Open Samples Folder, Check Installation (opens System, where Run check lists problems and fixes), zoom.
- Everything — the Claude key, local models, add-ons, cleanup, allowing a project's scripts — is done with buttons in the window.
- Lifecycle log (no server output, no secrets): `~/Library/Logs/Video Studio/desktop.log`.

## Limits

- Ad-hoc signed, not notarized: fine on the Mac that built it; another Mac would need right-click > Open (or its own build).
- Notifications only while the app is open. The server's own log lines are kept in memory only (shown if it fails to start).
- `VIDEOSTUDIO_HOME` only changes where the app looks; `~/VideoStudio/bin/env.sh` still sets the engine's own `STUDIO_HOME`.

## Uninstall

Quit the app, then delete it and its small leftovers (your projects are untouched):

```bash
rm -rf "$HOME/Applications/Video Studio.app" "$HOME/Library/Logs/Video Studio" \
       "$HOME/Library/WebKit/local.videostudio.app" "$HOME/Library/Caches/local.videostudio.app" \
       "$HOME/Library/Preferences/local.videostudio.app.plist" "$HOME/Library/HTTPStorages/local.videostudio.app"
```

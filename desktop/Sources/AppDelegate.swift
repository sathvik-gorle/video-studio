import AppKit
import UserNotifications
import WebKit

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, UNUserNotificationCenterDelegate {
    private var window: NSWindow!
    private let server = ServerManager()
    private var web: WebController?
    private var watcher: JobWatcher?
    private var loading: LoadingView?
    private var pendingRoute: String?
    private var terminating = false
    private var sigterm: DispatchSourceSignal?
    private let installCommand = "./install.sh"

    // ------------------------------------------------------------------ lifecycle
    func applicationWillFinishLaunching(_ notification: Notification) {
        // Set before launch finishes so a click on a notification that launched the app is delivered here.
        UNUserNotificationCenter.current().delegate = self
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.mainMenu = buildMenu()
        buildWindow()
        // SIGTERM (e.g. `kill`, logout scripts) quits cleanly, stopping the server like ⌘Q does.
        signal(SIGTERM, SIG_IGN)
        let s = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main)
        s.setEventHandler { [weak self] in
            if let w = self?.window, let sheet = w.attachedSheet { w.endSheet(sheet, returnCode: .abort) }
            NSApp.terminate(nil)
        }
        s.resume()
        sigterm = s
        AppLog.write("launch (engine \(Paths.homeOverridden ? "override" : "~/VideoStudio"))")
        startServer()
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if terminating { return .terminateLater }
        watcher?.stop()
        guard server.owned else { AppLog.write("quit (server left running: not started by this app)"); return .terminateNow }
        terminating = true
        loading?.setText("Stopping the Studio server…")
        DispatchQueue.global(qos: .userInitiated).async {
            self.server.stop()
            // While a terminate is pending AppKit runs the loop in modal-panel mode, which the main dispatch
            // queue is not serviced in; schedule the reply in that mode explicitly.
            RunLoop.main.perform(inModes: [.common, .modalPanel]) {
                AppLog.write("quit")
                NSApp.reply(toApplicationShouldTerminate: true)
            }
            CFRunLoopWakeUp(CFRunLoopGetMain())
        }
        return .terminateLater
    }

    // ------------------------------------------------------------------ window
    private func buildWindow() {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1240, height: 820),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                          backing: .buffered, defer: false)
        window.title = "Video Studio"
        window.minSize = NSSize(width: 860, height: 580)
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.tabbingMode = .disallowed
        window.collectionBehavior.insert(.fullScreenPrimary)
        window.titlebarAppearsTransparent = false
        window.styleMask.remove(.fullSizeContentView)
        window.center()
        window.setFrameAutosaveName("VideoStudioMainWindow")   // restores and remembers size/position
        showLoading("Starting Video Studio…")
        window.makeKeyAndOrderFront(nil)
    }

    private func setContent(_ v: NSView) {
        v.frame = window.contentView?.bounds ?? .zero
        window.contentView = v
    }

    private func showLoading(_ text: String) {
        let l = LoadingView(frame: .zero)
        l.setText(text)
        loading = l
        setContent(l)
    }

    private func showError(title: String, message: String, log: String) {
        loading = nil
        let v = ErrorView(title: title, message: message, log: log, actions: [
            ("Try Again", { [weak self] in self?.startServer() }),
            ("Check Installation", { [weak self] in self?.checkInstallation(nil) }),
            ("Quit", { NSApp.terminate(nil) }),
        ])
        setContent(v)
    }

    // ------------------------------------------------------------------ server
    private func startServer() {
        watcher?.stop(); watcher = nil
        web = nil
        showLoading("Starting Video Studio…")
        server.onUnexpectedExit = { [weak self] log in
            guard let self = self, !self.terminating else { return }
            AppLog.write("server exited unexpectedly")
            self.watcher?.stop()
            self.showError(title: "The Studio server stopped",
                           message: "The local Studio server this app started exited unexpectedly. Running video jobs keep going in the background.",
                           log: log)
        }
        DispatchQueue.global(qos: .userInitiated).async {
            let r = self.server.start()
            DispatchQueue.main.async { self.handle(r) }
        }
    }

    private func handle(_ r: ServerManager.Outcome) {
        if terminating { return }
        switch r {
        case .missingEngine:
            showMissingEngine()
        case .failed(let msg, let log):
            AppLog.write("server failed to start")
            showError(title: "Video Studio could not start", message: msg, log: log)
        case .ready(let port, let owned):
            loading?.setText(owned ? "Loading…" : "Connecting to the running Studio…")
            let w = WebController(port: port)
            w.onLoaded = { [weak self] in
                guard let self = self, let w = self.web, !w.shown else { return }
                w.shown = true
                AppLog.write("ui loaded http://127.0.0.1:\(port)/ (\(owned ? "started by app" : "attached"))")
                self.setContent(w.webView)
                self.window.makeFirstResponder(w.webView)
                self.debugSnapshotIfAsked(w.webView)
            }
            w.onLoadFailed = { [weak self] err in
                guard let self = self else { return }
                self.showError(title: "Video Studio could not load", message: err, log: self.server.lastLog())
            }
            web = w
            w.load(route: pendingRoute)
            pendingRoute = nil
            let jw = JobWatcher(port: port)
            jw.start()
            watcher = jw
        }
    }

    /// Test hook (desktop/test.sh): VIDEOSTUDIO_SNAPSHOT=<dir> writes PNGs of the web view after load, at the
    /// window's size and, with VIDEOSTUDIO_SNAPSHOT_SIZES="1100x720,900x640", at those sizes for a few routes.
    /// Only ever writes into that directory; off unless the variable is set.
    private func debugSnapshotIfAsked(_ wv: WKWebView) {
        guard let dir = ProcessInfo.processInfo.environment["VIDEOSTUDIO_SNAPSHOT"], !dir.isEmpty else { return }
        let base = URL(fileURLWithPath: (dir as NSString).expandingTildeInPath, isDirectory: true)
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        var shots: [(String, NSSize?, String)] = [("window", nil, "")]
        let sizes = (ProcessInfo.processInfo.environment["VIDEOSTUDIO_SNAPSHOT_SIZES"] ?? "").split(separator: ",").compactMap { s -> NSSize? in
            let p = s.split(separator: "x").compactMap { Double($0) }
            return p.count == 2 ? NSSize(width: p[0], height: p[1]) : nil
        }
        for sz in sizes {
            for r in ["home", "new", "shorts", "library", "system", "release", "voices", "designs"] {
                shots.append(("\(r)-\(Int(sz.width))x\(Int(sz.height))", sz, "#/" + r))
            }
        }
        func next(_ i: Int) {
            guard i < shots.count else { AppLog.write("snapshots done"); return }
            let (name, size, route) = shots[i]
            if let s = size { window.setContentSize(s) }
            if !route.isEmpty { web?.go(route: route) }
            DispatchQueue.main.asyncAfter(deadline: .now() + (i == 0 ? 2.5 : 2.0)) {
                wv.takeSnapshot(with: nil) { img, _ in
                    if let img = img, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t),
                       let png = rep.representation(using: .png, properties: [:]) {
                        try? png.write(to: base.appendingPathComponent(name + ".png"))
                    }
                    next(i + 1)
                }
            }
        }
        next(0)
    }

    private func showMissingEngine() {
        let where_ = Paths.homeOverridden ? Paths.home.path : "~/VideoStudio"
        showError(title: "Video Studio isn't installed yet",
                  message: "This app is a window onto the Video Studio engine, which it looks for in \(where_). It is not there.",
                  log: "")
        let a = NSAlert()
        a.alertStyle = .warning
        a.messageText = "The Video Studio engine is not installed"
        a.informativeText = """
        Video Studio looks for its engine in \(where_) and could not find \(where_)/bin/studio.

        To install it, open Terminal in the Video Studio source folder (the one with README.md and install.sh) and run:

            \(installCommand)

        Add --no-models to skip the ~26 GB of local language models if you will always use Claude. The installer never uses sudo. Then open Video Studio again.
        """
        a.addButton(withTitle: "Quit")
        a.addButton(withTitle: "Copy Install Command")
        a.beginSheetModal(for: window) { resp in
            if resp == .alertSecondButtonReturn {
                NSPasteboard.general.clearContents()
                NSPasteboard.general.setString(self.installCommand, forType: .string)
            }
            NSApp.terminate(nil)
        }
        AppLog.write("engine missing alert shown")
    }

    // ------------------------------------------------------------------ menu actions
    @objc func reload(_ sender: Any?) {
        if let w = web, window.contentView === w.webView { w.webView.reload() } else { startServer() }
    }

    @objc func newShort(_ sender: Any?) { navigate("#/shorts") }
    @objc func newVideo(_ sender: Any?) { navigate("#/new") }
    @objc func goShorts(_ sender: Any?) { navigate("#/shorts") }
    @objc func goMusic(_ sender: Any?) { navigate("#/music") }
    @objc func goLibrary(_ sender: Any?) { navigate("#/library") }
    @objc func goSystem(_ sender: Any?) { navigate("#/system") }

    private func navigate(_ route: String) {
        window.makeKeyAndOrderFront(nil)
        if let w = web { w.go(route: route) } else { pendingRoute = route }
    }

    @objc func openProjects(_ sender: Any?) {
        let p = Paths.projects
        if FileManager.default.fileExists(atPath: p.path) { NSWorkspace.shared.open(p) }
        else { info("No projects folder yet", "It is created at ~/VideoStudio/projects when you make your first video.") }
    }

    @objc func openSamples(_ sender: Any?) {
        if let s = Paths.samples, FileManager.default.fileExists(atPath: s.path) { NSWorkspace.shared.open(s) }
        else { info("No samples folder", "The samples/ folder in the Video Studio source folder was not found.") }
    }

    @objc func zoomIn(_ sender: Any?) { if let w = web?.webView { w.pageZoom = min(2.0, w.pageZoom + 0.1) } }
    @objc func zoomOut(_ sender: Any?) { if let w = web?.webView { w.pageZoom = max(0.6, w.pageZoom - 0.1) } }
    @objc func zoomReset(_ sender: Any?) { web?.webView.pageZoom = 1.0 }

    /// Check Installation: the System page (Run check, with plain-language fixes) when the app is up;
    /// the engine's own check in a sheet only when the page couldn't load.
    @objc func checkInstallation(_ sender: Any?) {
        guard Paths.engineInstalled else { showMissingEngine(); return }
        if let w = web, window.contentView === w.webView { navigate("#/system"); return }
        let p = Process()
        p.executableURL = Paths.studioBin
        p.arguments = ["doctor"]
        var env = ProcessInfo.processInfo.environment
        if Paths.homeOverridden { env["STUDIO_HOME"] = Paths.home.path }
        env.removeValue(forKey: "VIDEOSTUDIO_HOME")
        p.environment = env
        p.currentDirectoryURL = Paths.home
        let out = Pipe()
        p.standardOutput = out
        p.standardError = out
        p.standardInput = FileHandle.nullDevice
        var data = Data()
        let q = DispatchQueue(label: "doctor")
        out.fileHandleForReading.readabilityHandler = { h in
            let d = h.availableData
            if d.isEmpty { h.readabilityHandler = nil } else { q.sync { data.append(d) } }
        }
        let progress = NSAlert()
        progress.messageText = "Checking the installation…"
        progress.informativeText = "Checking the video tools, renderer and voices."
        progress.addButton(withTitle: "Cancel")
        p.terminationHandler = { pr in
            Thread.sleep(forTimeInterval: 0.2)
            let text = q.sync { String(data: data, encoding: .utf8) ?? "" }
                .replacingOccurrences(of: "\u{1B}\\[[0-9;]*[A-Za-z]", with: "", options: .regularExpression)
            DispatchQueue.main.async {
                if let s = self.window.attachedSheet { self.window.endSheet(s, returnCode: .stop) }
                let ok = pr.terminationStatus == 0
                let a = textAlert(title: ok ? "Installation looks good" : "Installation has problems",
                                  text: text.isEmpty ? "(no output)" : text)
                a.beginSheetModal(for: self.window, completionHandler: nil)
            }
        }
        do { try p.run() } catch { info("Could not run the check", error.localizedDescription); return }
        AppLog.write("studio doctor started")
        progress.beginSheetModal(for: window) { r in
            if r == .alertFirstButtonReturn, p.isRunning { p.terminate() }
        }
        DispatchQueue.global().asyncAfter(deadline: .now() + 180) { if p.isRunning { p.terminate() } }
    }

    private func info(_ title: String, _ text: String) {
        let a = NSAlert(); a.messageText = title; a.informativeText = text
        a.beginSheetModal(for: window, completionHandler: nil)
    }

    // ------------------------------------------------------------------ notifications
    func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification,
                                withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        completionHandler([.banner, .sound])
    }

    func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
                                withCompletionHandler completionHandler: @escaping () -> Void) {
        let route = JobWatcher.route(for: response.notification.request.content.userInfo)
        DispatchQueue.main.async {
            NSApp.activate(ignoringOtherApps: true)
            self.navigate(route)
        }
        completionHandler()
    }

    // ------------------------------------------------------------------ menu
    private func buildMenu() -> NSMenu {
        let main = NSMenu()
        func item(_ title: String, _ sel: Selector?, _ key: String = "", _ mods: NSEvent.ModifierFlags = [.command], target: AnyObject? = nil) -> NSMenuItem {
            let i = NSMenuItem(title: title, action: sel, keyEquivalent: key)
            i.keyEquivalentModifierMask = mods
            if let t = target { i.target = t }
            return i
        }
        func sub(_ title: String, _ items: [NSMenuItem]) -> NSMenuItem {
            let top = NSMenuItem(title: title, action: nil, keyEquivalent: "")
            let m = NSMenu(title: title)
            items.forEach { m.addItem($0) }
            top.submenu = m
            main.addItem(top)
            return top
        }
        let appName = "Video Studio"
        _ = sub(appName, [
            item("About \(appName)", #selector(NSApplication.orderFrontStandardAboutPanel(_:)), target: NSApp),
            .separator(),
            item("Check Installation…", #selector(checkInstallation(_:)), target: self),
            .separator(),
            item("Hide \(appName)", #selector(NSApplication.hide(_:)), "h", target: NSApp),
            item("Hide Others", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option], target: NSApp),
            item("Show All", #selector(NSApplication.unhideAllApplications(_:)), target: NSApp),
            .separator(),
            item("Quit \(appName)", #selector(NSApplication.terminate(_:)), "q", target: NSApp),
        ])
        _ = sub("File", [
            item("New Short", #selector(newShort(_:)), "n", target: self),
            item("New Video", #selector(newVideo(_:)), "n", [.command, .shift], target: self),
            .separator(),
            item("Open Projects Folder", #selector(openProjects(_:)), target: self),
            item("Open Samples Folder", #selector(openSamples(_:)), target: self),
            .separator(),
            item("Close Window", #selector(NSWindow.performClose(_:)), "w"),
        ])
        _ = sub("Edit", [
            item("Undo", Selector(("undo:")), "z"),
            item("Redo", Selector(("redo:")), "z", [.command, .shift]),
            .separator(),
            item("Cut", #selector(NSText.cut(_:)), "x"),
            item("Copy", #selector(NSText.copy(_:)), "c"),
            item("Paste", #selector(NSText.paste(_:)), "v"),
            item("Paste and Match Style", #selector(NSTextView.pasteAsPlainText(_:)), "v", [.command, .option, .shift]),
            item("Delete", #selector(NSText.delete(_:))),
            item("Select All", #selector(NSText.selectAll(_:)), "a"),
        ])
        _ = sub("Go", [
            item("New Video", #selector(newVideo(_:)), "1", target: self),
            item("Shorts", #selector(goShorts(_:)), "2", target: self),
            item("Music", #selector(goMusic(_:)), "3", target: self),
            item("Library", #selector(goLibrary(_:)), "4", target: self),
            item("System", #selector(goSystem(_:)), "5", target: self),
            .separator(),
            item("Open Projects Folder", #selector(openProjects(_:)), "o", [.command, .shift], target: self),
        ])
        _ = sub("View", [
            item("Reload", #selector(reload(_:)), "r", target: self),
            .separator(),
            item("Actual Size", #selector(zoomReset(_:)), "0", target: self),
            item("Zoom In", #selector(zoomIn(_:)), "+", target: self),
            item("Zoom Out", #selector(zoomOut(_:)), "-", target: self),
            .separator(),
            item("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control]),
        ])
        let win = sub("Window", [
            item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"),
            item("Zoom", #selector(NSWindow.performZoom(_:))),
            .separator(),
            item("Bring All to Front", #selector(NSApplication.arrangeInFront(_:)), target: NSApp),
        ])
        NSApp.windowsMenu = win.submenu
        return main
    }
}

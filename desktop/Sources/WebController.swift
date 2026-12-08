import AppKit
import WebKit

/// The WKWebView showing the local Studio, locked to one origin: http://127.0.0.1:<port>.
final class WebController: NSObject, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    let port: Int
    let origin: URL
    let webView: WKWebView
    var onLoaded: (() -> Void)?
    var shown = false
    var onLoadFailed: ((String) -> Void)?
    private var downloadDest: [ObjectIdentifier: URL] = [:]

    init(port: Int) {
        self.port = port
        self.origin = URL(string: "http://127.0.0.1:\(port)/")!
        let cfg = WKWebViewConfiguration()
        cfg.websiteDataStore = .default()          // keeps the web app's localStorage (drafts, theme)
        cfg.preferences.javaScriptCanOpenWindowsAutomatically = false
        cfg.preferences.isElementFullscreenEnabled = true
        cfg.defaultWebpagePreferences.allowsContentJavaScript = true
        cfg.suppressesIncrementalRendering = false
        // No file-URL access is ever enabled (allowFileAccessFromFileURLs / allowUniversalAccessFromFileURLs stay off).

        // Drag-and-drop: forward files dropped anywhere on the window to the web app's own drop zone on the
        // Long-form page (it uploads them with its existing /api/uploads code). Runs in an isolated JS world,
        // only on the Studio origin, and only for drags that carry files.
        let js = """
        (function () {
          if (location.origin !== "http://127.0.0.1:\(port)") return;
          var isFiles = function (e) { var t = e.dataTransfer && e.dataTransfer.types; return !!t && Array.prototype.indexOf.call(t, "Files") >= 0; };
          var zone = function () { return document.querySelector("#main .drop"); };
          window.addEventListener("dragenter", function (e) {
            if (!isFiles(e)) return;
            if (!zone() && !/^#\\/new(\\/|$)/.test(location.hash)) location.hash = "#/new";
          }, true);
          window.addEventListener("dragover", function (e) {
            if (!isFiles(e)) return;
            var z = zone();
            if (!z || !z.contains(e.target)) { e.preventDefault(); e.dataTransfer.dropEffect = z ? "copy" : "none"; }
          }, true);
          window.addEventListener("drop", function (e) {
            if (!isFiles(e)) return;
            var z = zone();
            if (z && z.contains(e.target)) return;      // the page's own handler takes it
            e.preventDefault(); e.stopPropagation();
            if (!z) return;
            z.scrollIntoView({ block: "center" });
            z.dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: e.dataTransfer }));
          }, true);
        })();
        """
        cfg.userContentController.addUserScript(WKUserScript(source: js, injectionTime: .atDocumentEnd,
                                                             forMainFrameOnly: true, in: .defaultClient))
        webView = WKWebView(frame: .zero, configuration: cfg)
        super.init()
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.allowsBackForwardNavigationGestures = false
        webView.allowsMagnification = false
        webView.setValue(false, forKey: "drawsBackground")   // no white flash before the page paints
        webView.customUserAgent = nil
    }

    func load(route: String? = nil) {
        var u = origin
        if let r = route, r.hasPrefix("#/") { u = URL(string: origin.absoluteString + r) ?? origin }
        webView.load(URLRequest(url: u))
    }

    func go(route: String) {
        guard route.hasPrefix("#/"), route.range(of: "^#/[A-Za-z0-9/%._\\-]*$", options: .regularExpression) != nil else { return }
        if let cur = webView.url, isLocal(cur),
           let lit = try? JSONSerialization.data(withJSONObject: [route]), let arr = String(data: lit, encoding: .utf8) {
            // Same document: change only the fragment (the web app routes on hashchange).
            webView.evaluateJavaScript("location.hash = \(arr)[0]", in: nil, in: .defaultClient) { _ in }
        } else {
            load(route: route)
        }
    }

    // ------------------------------------------------------------------ helpers
    func isLocal(_ u: URL) -> Bool {
        u.scheme == "http" && u.host == "127.0.0.1" && u.port == port
    }

    private func isExternalWeb(_ u: URL) -> Bool {
        guard let s = u.scheme?.lowercased(), s == "http" || s == "https", u.host != nil else { return false }
        return !isLocal(u)
    }

    /// /files/p/<slug>/<rel> -> open with the default app (media/text only) or reveal in Finder.
    @discardableResult
    private func handleProjectFile(_ u: URL, reveal: Bool) -> Bool {
        guard isLocal(u), let f = Paths.projectFile(forURLPath: u.path) else { return false }
        if !reveal && Paths.isOpenable(f) {
            AppLog.write("open file in default app (\(f.pathExtension))")
            NSWorkspace.shared.open(f)
        } else {
            AppLog.write("reveal file in Finder")
            NSWorkspace.shared.activateFileViewerSelecting([f])
        }
        return true
    }

    // ------------------------------------------------------------------ WKNavigationDelegate
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = action.request.url else { return decisionHandler(.cancel) }
        let mainFrame = action.targetFrame?.isMainFrame ?? true
        if isLocal(u) {
            if u.path.hasPrefix("/files/") {
                if action.shouldPerformDownload || u.query?.contains("dl=1") == true {
                    handleProjectFile(u, reveal: true); return decisionHandler(.cancel)
                }
                if mainFrame { handleProjectFile(u, reveal: false); return decisionHandler(.cancel) }
            }
            if action.shouldPerformDownload { return decisionHandler(.download) }
            return decisionHandler(.allow)
        }
        if !mainFrame, u.scheme == "about" { return decisionHandler(.allow) }   // about:blank / srcdoc subframes
        if isExternalWeb(u) && action.navigationType == .linkActivated {
            AppLog.write("open external link in default browser")
            NSWorkspace.shared.open(u)
        } else {
            AppLog.write("blocked navigation (scheme \(u.scheme ?? "none"))")
        }
        decisionHandler(.cancel)
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        guard let u = response.response.url, isLocal(u) else { return decisionHandler(.cancel) }
        var attachment = false
        if let h = response.response as? HTTPURLResponse,
           let cd = h.value(forHTTPHeaderField: "Content-Disposition"), cd.lowercased().hasPrefix("attachment") {
            attachment = true
        }
        if attachment || !response.canShowMIMEType {
            if u.path.hasPrefix("/files/") { handleProjectFile(u, reveal: true); return decisionHandler(.cancel) }
            return decisionHandler(.download)
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        if let u = webView.url, isLocal(u) { onLoaded?() }
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        let e = error as NSError
        if e.domain == NSURLErrorDomain && e.code == NSURLErrorCancelled { return }
        if e.domain == "WebKitErrorDomain" && e.code == 102 { return }   // frame load interrupted (we cancelled it)
        onLoadFailed?(error.localizedDescription)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        AppLog.write("web content process ended; reloading")
        webView.reload()
    }

    // ------------------------------------------------------------------ WKUIDelegate
    /// target=_blank / window.open: external http(s) links go to the default browser, project files are opened
    /// natively; nothing ever gets a second web view.
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        guard let u = action.request.url else { return nil }
        if isLocal(u) {
            if u.path.hasPrefix("/files/") { handleProjectFile(u, reveal: u.query?.contains("dl=1") == true) }
            else { webView.load(URLRequest(url: u)) }
        } else if isExternalWeb(u) && action.navigationType == .linkActivated {
            AppLog.write("open external link in default browser")
            NSWorkspace.shared.open(u)
        }
        return nil
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let p = NSOpenPanel()
        p.allowsMultipleSelection = parameters.allowsMultipleSelection
        p.canChooseDirectories = parameters.allowsDirectories
        p.canChooseFiles = !parameters.allowsDirectories
        p.resolvesAliases = true
        if let w = webView.window {
            p.beginSheetModal(for: w) { r in completionHandler(r == .OK ? p.urls : nil) }
        } else {
            completionHandler(p.runModal() == .OK ? p.urls : nil)
        }
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = "Video Studio"; a.informativeText = String(message.prefix(2000))
        a.addButton(withTitle: "OK")
        runAlert(a) { _ in completionHandler() }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = "Video Studio"; a.informativeText = String(message.prefix(2000))
        a.addButton(withTitle: "OK"); a.addButton(withTitle: "Cancel")
        runAlert(a) { completionHandler($0 == .alertFirstButtonReturn) }
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (String?) -> Void) {
        let a = NSAlert(); a.messageText = "Video Studio"; a.informativeText = String(prompt.prefix(2000))
        let f = NSTextField(frame: NSRect(x: 0, y: 0, width: 320, height: 24)); f.stringValue = defaultText ?? ""
        a.accessoryView = f
        a.addButton(withTitle: "OK"); a.addButton(withTitle: "Cancel")
        runAlert(a) { completionHandler($0 == .alertFirstButtonReturn ? f.stringValue : nil) }
    }

    private func runAlert(_ a: NSAlert, _ done: @escaping (NSApplication.ModalResponse) -> Void) {
        if let w = webView.window { a.beginSheetModal(for: w, completionHandler: done) } else { done(a.runModal()) }
    }

    // ------------------------------------------------------------------ WKDownloadDelegate (non-file downloads, e.g. sources.zip)
    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String,
                  completionHandler: @escaping (URL?) -> Void) {
        guard let src = download.originalRequest?.url, isLocal(src) else { return completionHandler(nil) }
        var name = suggestedFilename.replacingOccurrences(of: "[^A-Za-z0-9._\\- ]+", with: "_", options: .regularExpression)
        name = String(name.trimmingCharacters(in: CharacterSet(charactersIn: ". ")).prefix(150))
        if name.isEmpty { name = "download" }
        let dir = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask).first
            ?? URL(fileURLWithPath: NSHomeDirectory()).appendingPathComponent("Downloads")
        var dest = dir.appendingPathComponent(name)
        let base = dest.deletingPathExtension().lastPathComponent, ext = dest.pathExtension
        var n = 2
        while FileManager.default.fileExists(atPath: dest.path) {
            dest = dir.appendingPathComponent(ext.isEmpty ? "\(base) \(n)" : "\(base) \(n).\(ext)"); n += 1
        }
        downloadDest[ObjectIdentifier(download)] = dest
        completionHandler(dest)
    }

    func downloadDidFinish(_ download: WKDownload) {
        if let d = downloadDest.removeValue(forKey: ObjectIdentifier(download)) {
            AppLog.write("download saved to Downloads")
            NSWorkspace.shared.activateFileViewerSelecting([d])
        }
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        downloadDest.removeValue(forKey: ObjectIdentifier(download))
        AppLog.write("download failed: \(error.localizedDescription)")
    }
}

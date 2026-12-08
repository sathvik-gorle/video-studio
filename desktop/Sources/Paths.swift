import Foundation

/// Where the engine lives and which folders native actions may touch.
/// Nothing here is hard-coded to a user: everything is derived from NSHomeDirectory() at run time.
enum Paths {
    /// ~/VideoStudio, or $VIDEOSTUDIO_HOME when set (used by tests to point at an empty folder).
    static var home: URL {
        if let o = ProcessInfo.processInfo.environment["VIDEOSTUDIO_HOME"], !o.isEmpty {
            return URL(fileURLWithPath: (o as NSString).expandingTildeInPath, isDirectory: true)
        }
        return URL(fileURLWithPath: NSHomeDirectory(), isDirectory: true).appendingPathComponent("VideoStudio", isDirectory: true)
    }

    static var homeOverridden: Bool {
        !(ProcessInfo.processInfo.environment["VIDEOSTUDIO_HOME"] ?? "").isEmpty
    }

    static var studioBin: URL { home.appendingPathComponent("bin/studio") }
    static var projects: URL { home.appendingPathComponent("projects", isDirectory: true) }
    static var serverInfo: URL { home.appendingPathComponent("app/server.json") }

    static var engineInstalled: Bool {
        FileManager.default.isExecutableFile(atPath: studioBin.path)
    }

    /// The source folder the `studio` wrapper runs from (the repo, or ~/VideoStudio/plugin after `install.sh --copy`).
    /// install.sh writes the wrapper as: exec "<python>" "<repo>/engine/studio.py" "$@"
    static func repoRoot() -> URL? {
        if let text = try? String(contentsOf: studioBin, encoding: .utf8),
           let rx = try? NSRegularExpression(pattern: "\"([^\"\\n]+)/engine/studio\\.py\""),
           let m = rx.firstMatch(in: text, range: NSRange(text.startIndex..., in: text)),
           let r = Range(m.range(at: 1), in: text) {
            let u = URL(fileURLWithPath: String(text[r]), isDirectory: true)
            if FileManager.default.fileExists(atPath: u.appendingPathComponent("engine/studio.py").path) { return u }
        }
        let copy = home.appendingPathComponent("plugin", isDirectory: true)
        if FileManager.default.fileExists(atPath: copy.appendingPathComponent("engine/studio.py").path) { return copy }
        return nil
    }

    static var samples: URL? { repoRoot()?.appendingPathComponent("samples", isDirectory: true) }

    /// Real (symlink-resolved) path, or nil if it does not exist.
    static func real(_ path: String) -> String? {
        guard let p = realpath(path, nil) else { return nil }
        defer { free(p) }
        return String(cString: p)
    }

    /// Folders native file actions are confined to.
    static func allowedRoots() -> [String] {
        var roots: [String] = []
        if let p = real(projects.path) { roots.append(p) }
        if let s = samples, let p = real(s.path) { roots.append(p) }
        return roots
    }

    /// Returns the resolved file URL only if `path` exists and, after resolving every symlink, stays inside
    /// ~/VideoStudio/projects or the repo's samples/ folder.
    static func confined(_ path: String) -> URL? {
        if path.isEmpty || path.contains("\u{0}") { return nil }
        guard let r = real(path) else { return nil }
        for root in allowedRoots() where r == root || r.hasPrefix(root + "/") {
            return URL(fileURLWithPath: r)
        }
        return nil
    }

    /// Maps a server URL path `/files/p/<slug>/<rel>` to the file on disk, confined as above.
    static func projectFile(forURLPath p: String) -> URL? {
        let parts = p.split(separator: "/", omittingEmptySubsequences: false).map(String.init)
        // ["", "files", "p", slug, rel...]
        guard parts.count >= 5, parts[0].isEmpty, parts[1] == "files", parts[2] == "p" else { return nil }
        let slug = parts[3]
        let rel = Array(parts[4...])
        let bad: (String) -> Bool = { $0.isEmpty || $0 == "." || $0 == ".." || $0.contains("\u{0}") }
        if bad(slug) || rel.contains(where: bad) { return nil }
        let f = projects.appendingPathComponent(slug, isDirectory: true).appendingPathComponent(rel.joined(separator: "/"))
        return confined(f.path)
    }

    /// File types the app may hand to their default app. Anything else is only revealed in Finder,
    /// so a project folder can never make the app launch a script or an application bundle.
    static let openableExtensions: Set<String> = ["mp4", "m4v", "mov", "webm", "mp3", "wav", "m4a", "aac",
                                                  "png", "jpg", "jpeg", "gif", "webp", "heic",
                                                  "srt", "vtt", "txt", "md", "json", "pdf"]

    static func isOpenable(_ u: URL) -> Bool {
        var isDir: ObjCBool = false
        guard FileManager.default.fileExists(atPath: u.path, isDirectory: &isDir), !isDir.boolValue else { return false }
        return openableExtensions.contains(u.pathExtension.lowercased())
    }

    static let slugPattern = try! NSRegularExpression(pattern: "^[A-Za-z0-9][A-Za-z0-9._\\-]{0,120}$")
    static func validSlug(_ s: String) -> Bool {
        !s.contains("..") && slugPattern.firstMatch(in: s, range: NSRange(s.startIndex..., in: s)) != nil
    }
}

/// A tiny lifecycle log (no secrets, no server output) at ~/Library/Logs/Video Studio/desktop.log.
enum AppLog {
    static let url: URL = {
        let d = URL(fileURLWithPath: NSHomeDirectory()).appendingPathComponent("Library/Logs/Video Studio", isDirectory: true)
        try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true)
        return d.appendingPathComponent("desktop.log")
    }()
    private static let q = DispatchQueue(label: "applog")
    private static let fmt: ISO8601DateFormatter = ISO8601DateFormatter()

    static func write(_ msg: String) {
        let line = "\(fmt.string(from: Date())) [\(getpid())] \(msg)\n"
        q.async {
            if let attrs = try? FileManager.default.attributesOfItem(atPath: url.path),
               let size = attrs[.size] as? NSNumber, size.intValue > 512 * 1024 {
                try? FileManager.default.removeItem(at: url)
            }
            if let h = try? FileHandle(forWritingTo: url) {
                h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); try? h.close()
            } else {
                try? line.data(using: .utf8)!.write(to: url)
            }
        }
    }
}

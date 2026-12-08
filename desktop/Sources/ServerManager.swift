import Foundation

/// Starts `studio app --no-open` as a child process (or attaches to one that is already running),
/// waits until it answers on 127.0.0.1, and stops it on quit if this app started it.
final class ServerManager {
    enum Outcome {
        case ready(port: Int, owned: Bool)
        case missingEngine
        case failed(message: String, log: String)
    }

    /// The server's own default first port. Keeping it stable keeps the web view's origin (and so the
    /// web app's localStorage drafts and theme) the same across launches; the server walks forward if taken.
    static let preferredPort = 8765

    private(set) var port: Int?
    private(set) var owned = false
    private var proc: Process?
    private var stdinPipe: Pipe?
    private var serverPid: pid_t = 0
    private var stopping = false
    private var finished = false
    private let lock = NSLock()
    private var lines: [String] = []
    private var partial = ""

    /// Called on the main queue if a server this app started exits on its own after it was ready.
    var onUnexpectedExit: ((String) -> Void)?

    // ------------------------------------------------------------------ log ring (memory only)
    private func append(_ data: Data) {
        guard let s = String(data: data, encoding: .utf8) ?? String(data: data, encoding: .isoLatin1) else { return }
        lock.lock(); defer { lock.unlock() }
        partial += s
        var parts = partial.components(separatedBy: "\n")
        partial = parts.removeLast()
        for l in parts {
            lines.append(l)
            if lines.count > 400 { lines.removeFirst(lines.count - 400) }
            if port == nil, let p = Self.parsePort(l, marker: "Studio running at ") { port = p }
            if port == nil, let p = Self.parsePort(l, marker: "already running at ") { port = p; attachedByRace = true }
            if l.hasPrefix("[desktop] server pid "), let n = Int32(l.dropFirst("[desktop] server pid ".count).trimmingCharacters(in: .whitespaces)) {
                serverPid = n
            }
        }
    }
    private var attachedByRace = false

    static func parsePort(_ line: String, marker: String) -> Int? {
        guard let r = line.range(of: marker + "http://127.0.0.1:") else { return nil }
        let rest = line[r.upperBound...]
        let digits = rest.prefix(while: { $0.isNumber })
        guard let p = Int(digits), (1...65535).contains(p) else { return nil }
        return p
    }

    func lastLog(_ n: Int = 40) -> String {
        lock.lock(); defer { lock.unlock() }
        var all = lines
        if !partial.isEmpty { all.append(partial) }
        return all.suffix(n).joined(separator: "\n")
    }

    // ------------------------------------------------------------------ probing
    private static let session: URLSession = {
        let c = URLSessionConfiguration.ephemeral
        c.connectionProxyDictionary = [:]          // never route loopback through a proxy
        c.requestCachePolicy = .reloadIgnoringLocalCacheData
        c.timeoutIntervalForRequest = 2
        c.httpCookieAcceptPolicy = .never
        return URLSession(configuration: c)
    }()

    /// True if 127.0.0.1:port serves the Studio page (GET / with the studio-token meta). Blocking; call off-main.
    static func answers(port: Int, timeout: TimeInterval = 2) -> Bool {
        guard let url = URL(string: "http://127.0.0.1:\(port)/") else { return false }
        var req = URLRequest(url: url, timeoutInterval: timeout)
        req.httpMethod = "GET"
        let sem = DispatchSemaphore(value: 0)
        var ok = false
        session.dataTask(with: req) { data, resp, _ in
            if let h = resp as? HTTPURLResponse, h.statusCode == 200, let d = data,
               let s = String(data: d, encoding: .utf8), s.contains("name=\"studio-token\"") {
                ok = true
            }
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + timeout + 1)
        return ok
    }

    /// The server records {pid, port} in ~/VideoStudio/app/server.json while it runs.
    static func existing() -> Int? {
        guard let d = try? Data(contentsOf: Paths.serverInfo),
              let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
              let pid = (o["pid"] as? NSNumber)?.int32Value, let port = (o["port"] as? NSNumber)?.intValue,
              pid > 0, (1...65535).contains(port) else { return nil }
        if kill(pid, 0) != 0 && errno != EPERM { return nil }
        return answers(port: port) ? port : nil
    }

    // ------------------------------------------------------------------ start
    /// Blocking: call on a background queue.
    func start() -> Outcome {
        guard Paths.engineInstalled else { return .missingEngine }
        if let p = Self.existing() {
            port = p; owned = false
            AppLog.write("attached to running server on port \(p)")
            return .ready(port: p, owned: false)
        }
        lock.lock(); lines = []; partial = ""; port = nil; serverPid = 0; attachedByRace = false; finished = false; stopping = false; lock.unlock()

        // The wrapper starts the server, then waits on its stdin: when this app closes the pipe (quit) or dies
        // (crash: the kernel closes the pipe), it stops the server with SIGTERM, then SIGKILL after 5 s.
        // Jobs the server started run in their own sessions and keep going either way.
        let wrapper = """
        exec 3<&0
        "$1" app --no-open --port "$2" </dev/null 3<&- &
        child=$!
        echo "[desktop] server pid $child"
        stop() {
          kill -TERM "$child" 2>/dev/null
          i=0; while kill -0 "$child" 2>/dev/null && [ $i -lt 50 ]; do sleep 0.1; i=$((i+1)); done
          kill -KILL "$child" 2>/dev/null
        }
        ( cat <&3 >/dev/null; stop ) </dev/null &
        watcher=$!
        exec 3<&-
        trap 'stop' TERM INT HUP
        wait "$child"; code=$?
        while kill -0 "$child" 2>/dev/null; do wait "$child"; code=$?; done
        kill "$watcher" 2>/dev/null
        exit $code
        """
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/bash")
        p.arguments = ["-c", wrapper, "videostudio-server", Paths.studioBin.path, String(Self.preferredPort)]
        var env = ProcessInfo.processInfo.environment
        env["PYTHONUNBUFFERED"] = "1"
        if Paths.homeOverridden { env["STUDIO_HOME"] = Paths.home.path }
        env.removeValue(forKey: "VIDEOSTUDIO_HOME")
        p.environment = env
        p.currentDirectoryURL = FileManager.default.fileExists(atPath: Paths.home.path) ? Paths.home : URL(fileURLWithPath: NSHomeDirectory())
        let inPipe = Pipe(), outPipe = Pipe()
        p.standardInput = inPipe
        p.standardOutput = outPipe
        p.standardError = outPipe
        outPipe.fileHandleForReading.readabilityHandler = { [weak self] h in
            let d = h.availableData
            if d.isEmpty { h.readabilityHandler = nil; return }
            self?.append(d)
        }
        p.terminationHandler = { [weak self] pr in
            guard let self = self else { return }
            self.lock.lock()
            let wasReady = self.port != nil && !self.attachedByRace
            let expected = self.stopping
            self.finished = true
            self.lock.unlock()
            AppLog.write("server wrapper exited (status \(pr.terminationStatus))")
            if wasReady && !expected {
                DispatchQueue.main.async { self.onUnexpectedExit?(self.lastLog()) }
            }
        }
        do {
            try p.run()
        } catch {
            return .failed(message: "Could not start \(Paths.studioBin.path): \(error.localizedDescription)", log: "")
        }
        proc = p; stdinPipe = inPipe; owned = true
        AppLog.write("started server wrapper pid \(p.processIdentifier)")

        let deadline = Date().addingTimeInterval(90)
        while Date() < deadline {
            lock.lock(); let pt = port; let race = attachedByRace; let done = finished; lock.unlock()
            if let pt = pt {
                if Self.answers(port: pt, timeout: 1) {
                    if race {  // another `studio app` won the race: use it, do not own it
                        owned = false; proc = nil; stdinPipe = nil
                        AppLog.write("attached to server started concurrently on port \(pt)")
                        return .ready(port: pt, owned: false)
                    }
                    AppLog.write("server ready on port \(pt)")
                    return .ready(port: pt, owned: true)
                }
            }
            if done && !race {
                Thread.sleep(forTimeInterval: 0.2)  // let the last output arrive
                return .failed(message: "The Studio server exited before it was ready.", log: lastLog())
            }
            Thread.sleep(forTimeInterval: 0.25)
        }
        stop(wait: 5)
        return .failed(message: "The Studio server did not answer within 90 seconds.", log: lastLog())
    }

    // ------------------------------------------------------------------ stop
    /// Stops the server only if this app started it. Blocking up to `wait` seconds; call off-main.
    func stop(wait: TimeInterval = 6) {
        guard owned, let p = proc else { return }
        lock.lock(); stopping = true; let spid = serverPid; lock.unlock()
        AppLog.write("stopping server")
        try? stdinPipe?.fileHandleForWriting.close()   // wrapper sees EOF -> SIGTERM to the server
        let deadline = Date().addingTimeInterval(wait)
        while p.isRunning && Date() < deadline { Thread.sleep(forTimeInterval: 0.1) }
        if p.isRunning {
            if spid > 0 { kill(spid, SIGKILL) }
            p.terminate()
        }
        proc = nil; stdinPipe = nil; owned = false
        AppLog.write("server stopped")
    }
}

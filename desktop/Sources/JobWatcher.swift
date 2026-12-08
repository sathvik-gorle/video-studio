import Foundation
import UserNotifications

/// Polls GET /api/jobs (read-only, no token needed) and posts "Video ready: <title>" when a job finishes.
/// Notification permission is requested lazily, the first time a queued or running job is seen.
final class JobWatcher: NSObject {
    private let port: Int
    private var timer: Timer?
    private var known: [String: String] = [:]   // job id -> last status
    private var baselined = false
    private var asked = false
    private var inFlight = false

    private static let session: URLSession = {
        let c = URLSessionConfiguration.ephemeral
        c.connectionProxyDictionary = [:]
        c.timeoutIntervalForRequest = 5
        c.httpCookieAcceptPolicy = .never
        return URLSession(configuration: c)
    }()

    init(port: Int) {
        self.port = port
        super.init()
    }

    func start() {
        poll()
        timer = Timer.scheduledTimer(withTimeInterval: 4, repeats: true) { [weak self] _ in self?.poll() }
    }

    func stop() { timer?.invalidate(); timer = nil }

    private func poll() {
        guard !inFlight, let url = URL(string: "http://127.0.0.1:\(port)/api/jobs") else { return }
        inFlight = true
        Self.session.dataTask(with: URLRequest(url: url)) { [weak self] data, resp, _ in
            DispatchQueue.main.async {
                guard let self = self else { return }
                self.inFlight = false
                guard let h = resp as? HTTPURLResponse, h.statusCode == 200, let d = data,
                      let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
                      let jobs = o["jobs"] as? [[String: Any]] else { return }
                self.update(jobs)
            }
        }.resume()
    }

    private func update(_ jobs: [[String: Any]]) {
        let active: Set<String> = ["queued", "running"]
        for j in jobs {
            guard let id = j["id"] as? String, let status = j["status"] as? String else { continue }
            let prev = known[id]
            known[id] = status
            if active.contains(status) { askOnce() }
            guard baselined, let p = prev, active.contains(p), !active.contains(status) else { continue }
            let title = (j["title"] as? String).map { String($0.prefix(120)) } ?? "your video"
            let project = j["project"] as? String
            if status == "done" {
                post(title: "Video ready: \(title)", body: "Click to open it in Video Studio.", id: id, project: project)
            } else if status == "failed" || status == "interrupted" {
                post(title: "Video failed: \(title)", body: "Open Video Studio to see the job log.", id: id, project: nil)
            }
        }
        baselined = true
    }

    private func askOnce() {
        guard !asked else { return }
        asked = true
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { granted, err in
            AppLog.write("notification permission: \(granted ? "granted" : "not granted")\(err.map { " (\($0.localizedDescription))" } ?? "")")
        }
    }

    private func post(title: String, body: String, id: String, project: String?) {
        let c = UNMutableNotificationContent()
        c.title = title
        c.body = body
        c.sound = .default
        var info: [String: String] = ["job": id]
        if let p = project, Paths.validSlug(p) { info["project"] = p }
        c.userInfo = info
        let req = UNNotificationRequest(identifier: "job-" + id, content: c, trigger: nil)
        UNUserNotificationCenter.current().add(req) { err in
            AppLog.write("notification for job \(id): \(err == nil ? "posted" : "failed: \(err!.localizedDescription)")")
        }
    }

    /// In-app route for a clicked notification (validated).
    static func route(for info: [AnyHashable: Any]) -> String {
        if let p = info["project"] as? String, Paths.validSlug(p) {
            return "#/p/" + (p.addingPercentEncoding(withAllowedCharacters: .alphanumerics.union(CharacterSet(charactersIn: "-._"))) ?? p)
        }
        if let j = info["job"] as? String, j.range(of: "^[A-Za-z0-9\\-]{1,64}$", options: .regularExpression) != nil {
            return "#/job/" + j
        }
        return "#/library"
    }
}

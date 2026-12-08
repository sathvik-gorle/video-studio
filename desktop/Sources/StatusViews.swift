import AppKit

/// Native view shown while the server starts.
final class LoadingView: NSView {
    private let label = NSTextField(labelWithString: "Starting Video Studio…")
    private let spinner = NSProgressIndicator()

    override init(frame: NSRect) {
        super.init(frame: frame)
        spinner.style = .spinning
        spinner.controlSize = .regular
        spinner.startAnimation(nil)
        label.font = .systemFont(ofSize: 14, weight: .medium)
        label.textColor = .secondaryLabelColor
        let stack = NSStackView(views: [spinner, label])
        stack.orientation = .vertical
        stack.spacing = 12
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)
        NSLayoutConstraint.activate([stack.centerXAnchor.constraint(equalTo: centerXAnchor),
                                     stack.centerYAnchor.constraint(equalTo: centerYAnchor)])
    }

    required init?(coder: NSCoder) { fatalError() }

    func setText(_ s: String) { label.stringValue = s }
}

/// Readable error view with the server's last log lines and a few actions.
final class ErrorView: NSView {
    init(title: String, message: String, log: String, actions: [(String, () -> Void)]) {
        super.init(frame: .zero)
        let t = NSTextField(labelWithString: title)
        t.font = .systemFont(ofSize: 18, weight: .semibold)
        let m = NSTextField(wrappingLabelWithString: message)
        m.font = .systemFont(ofSize: 13)
        m.textColor = .secondaryLabelColor
        m.preferredMaxLayoutWidth = 640

        let scroll = NSScrollView()
        scroll.hasVerticalScroller = true
        scroll.borderType = .bezelBorder
        let tv = NSTextView()
        tv.isEditable = false
        tv.isSelectable = true
        tv.font = .monospacedSystemFont(ofSize: 11, weight: .regular)
        tv.string = log.isEmpty ? "(no output from the server)" : log
        tv.textContainerInset = NSSize(width: 6, height: 6)
        tv.autoresizingMask = [.width]
        tv.isVerticallyResizable = true
        tv.textContainer?.widthTracksTextView = true
        scroll.documentView = tv
        scroll.translatesAutoresizingMaskIntoConstraints = false
        scroll.heightAnchor.constraint(equalToConstant: 260).isActive = true
        scroll.widthAnchor.constraint(equalToConstant: 640).isActive = true
        tv.scrollToEndOfDocument(nil)

        let buttons = NSStackView()
        buttons.orientation = .horizontal
        buttons.spacing = 8
        for (i, (name, fn)) in actions.enumerated() {
            let b = ClosureButton(title: name, action: fn)
            if i == 0 { b.keyEquivalent = "\r" }
            buttons.addArrangedSubview(b)
        }
        let label = NSTextField(labelWithString: "Last lines from the server:")
        label.font = .systemFont(ofSize: 11)
        label.textColor = .tertiaryLabelColor
        let stack = NSStackView(views: [t, m, label, scroll, buttons])
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 10
        stack.setCustomSpacing(18, after: scroll)
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)
        NSLayoutConstraint.activate([stack.centerXAnchor.constraint(equalTo: centerXAnchor),
                                     stack.centerYAnchor.constraint(equalTo: centerYAnchor)])
    }

    required init?(coder: NSCoder) { fatalError() }
}

final class ClosureButton: NSButton {
    private var fn: () -> Void = {}
    convenience init(title: String, action: @escaping () -> Void) {
        self.init(frame: .zero)
        self.title = title
        self.bezelStyle = .rounded
        self.fn = action
        self.target = self
        self.action = #selector(fire)
    }
    @objc private func fire() { fn() }
}

/// Scrollable read-only text in an alert (used for `studio doctor`).
func textAlert(title: String, text: String, ok: String = "OK") -> NSAlert {
    let a = NSAlert()
    a.messageText = title
    let scroll = NSScrollView(frame: NSRect(x: 0, y: 0, width: 620, height: 340))
    scroll.hasVerticalScroller = true
    scroll.borderType = .bezelBorder
    let tv = NSTextView(frame: scroll.bounds)
    tv.isEditable = false
    tv.font = .monospacedSystemFont(ofSize: 11, weight: .regular)
    tv.string = text
    tv.autoresizingMask = [.width]
    tv.textContainerInset = NSSize(width: 6, height: 6)
    scroll.documentView = tv
    a.accessoryView = scroll
    a.addButton(withTitle: ok)
    return a
}

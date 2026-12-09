import JevBarCore
import SwiftUI

/// Menu bar icon: one glyph, no text. A plain SF Symbol in the `MenuBarExtra` label
/// renders as a template image, so it follows the menu bar's light, dark and tinted looks.
/// Filled when all is well, half filled when a subscription runs hot, hollow when the
/// router can't be reached or needs the admin token.
struct MenuBarIcon: View {
    let store: AppStore

    var body: some View {
        Image(systemName: symbol)
            .accessibilityLabel(accessibilityText)
    }

    private var problem: String? {
        switch store.health {
        case .offline: return "router offline"
        case .unauthorized: return "token needed"
        case .online, .unknown: return nil
        }
    }

    private var hot: QuotaEntry? { Format.hotQuota(store.quota) }

    private var symbol: String {
        if problem != nil { return "diamond" }
        return hot == nil ? "diamond.fill" : "diamond.lefthalf.filled"
    }

    private var accessibilityText: String {
        if let problem { return "JevBar, \(problem)" }
        if let hot { return "JevBar, \(hot.displayLabel) running hot" }
        return "JevBar"
    }
}

struct MenuBarView: View {
    @Bindable var store: AppStore
    var openCommandBar: () -> Void

    @State private var showSettings = false
    @State private var isRefreshing = false
    @State private var routerURLText = ""
    @State private var tokenText = ""
    @State private var settingsMessage: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            VStack(alignment: .leading, spacing: 12) {
                header
                problemBanner
                StartTaskButton(action: openCommandBar)
                subscriptions
                if let proposal = store.status.pendingProposals.first {
                    NudgeCard(proposal: proposal) { Task { await store.openProposal(proposal) } }
                }
                if let notice = store.notice {
                    noticeLine(notice)
                }
                recent
                if showSettings { settings }
            }
            .padding(16)
            Divider()
            footer
        }
        .frame(width: 340)
        .task { await refresh() }
    }

    private func refresh() async {
        guard !isRefreshing else { return }
        isRefreshing = true
        await store.refreshStatus()
        isRefreshing = false
    }

    // MARK: Header

    private var header: some View {
        HStack(spacing: 8) {
            Image(systemName: "diamond.fill")
                .font(.system(size: 13, weight: .semibold))
                .foregroundStyle(Color.accentColor.gradient)
            Text("JevBar").font(.system(size: 13, weight: .semibold))
            Spacer(minLength: 8)
            HStack(spacing: 5) {
                Circle().fill(healthColor).frame(width: 6, height: 6)
                Text(healthText)
                    .font(.system(size: 11))
                    .foregroundStyle(hasProblem ? HierarchicalShapeStyle.secondary : .tertiary)
            }
            .accessibilityElement(children: .combine)
            Button {
                Task { await refresh() }
            } label: {
                ZStack {
                    if isRefreshing {
                        ProgressView().controlSize(.mini)
                    } else {
                        Image(systemName: "arrow.clockwise").font(.system(size: 11, weight: .medium))
                    }
                }
                .frame(width: 16, height: 16)
            }
            .buttonStyle(.borderless)
            .foregroundStyle(.secondary)
            .padding(.leading, 2)
            .help(store.lastStatusAt.flatMap { Format.ago($0) }.map { "Updated \($0)" } ?? "Refresh")
        }
    }

    private var hasProblem: Bool {
        switch store.health {
        case .offline, .unauthorized: return true
        case .online, .unknown: return false
        }
    }

    private var healthColor: Color {
        switch store.health {
        case .online: return .green
        case .unknown: return .secondary
        case .unauthorized: return .orange
        case .offline: return .red
        }
    }

    private var healthText: String {
        switch store.health {
        case .online: return "Online"
        case .unknown: return "Connecting"
        case .unauthorized: return "Token needed"
        case .offline: return "Offline"
        }
    }

    // MARK: Problem banner

    @ViewBuilder private var problemBanner: some View {
        switch store.health {
        case .offline:
            ProblemBanner(
                symbol: "exclamationmark.triangle.fill",
                message: "Can't reach jev-router at \(routerAddress).",
                actionTitle: "Retry",
                tint: .red
            ) { Task { await refresh() } }
        case .unauthorized:
            ProblemBanner(
                symbol: "key.fill",
                message: "jev-router needs the admin token.",
                actionTitle: "Add token",
                tint: .orange
            ) { showSettings = true }
        case .online, .unknown:
            EmptyView()
        }
    }

    /// `127.0.0.1:8318`, or the whole URL if it has no host.
    private var routerAddress: String {
        let url = store.routerBaseURL
        guard let host = url.host(), !host.isEmpty else { return url.absoluteString }
        return url.port.map { "\(host):\($0)" } ?? host
    }

    // MARK: Subscriptions

    @ViewBuilder private var subscriptions: some View {
        let entries = store.quota
        if let hint = Format.quotaSetupHint(entries) {
            Text(hint)
                .font(.system(size: 11))
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
                .frame(maxWidth: .infinity)
        } else if entries.isEmpty {
            Text("No quota data yet")
                .font(.system(size: 12))
                .foregroundStyle(.tertiary)
                .frame(maxWidth: .infinity)
        } else {
            HStack(alignment: .top, spacing: 0) {
                ForEach(Format.orderedQuota(entries)) { QuotaGauge(entry: $0, size: .regular) }
            }
            .padding(.vertical, 2)
        }
    }

    // MARK: Notice

    private func noticeLine(_ notice: String) -> some View {
        HStack(spacing: 6) {
            Image(systemName: "exclamationmark.triangle.fill")
            Text(notice).lineLimit(1).truncationMode(.tail)
        }
        .font(.system(size: 11))
        .foregroundStyle(.orange)
        .help(notice)
    }

    // MARK: Recent threads

    private var recent: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text("Recent")
                .font(.system(size: 11, weight: .semibold))
                .foregroundStyle(.secondary)
            if store.status.recentDecisions.isEmpty {
                Text("Threads you start with ⌥Space show up here.")
                    .font(.system(size: 12))
                    .foregroundStyle(.tertiary)
            } else {
                VStack(spacing: 0) {
                    ForEach(store.status.recentDecisions.prefix(5)) { decision in
                        RecentRow(
                            decision: decision,
                            machine: decision.workspaceTarget?.environmentID.map { environment in
                                store.t3Machines.first { $0.id == environment }?.label ?? "Linked machine"
                            },
                            verdict: store.feedbackSent[decision.decisionID],
                            onFocus: { Task { await store.focus(decision) } },
                            onFeedback: { verdict in Task { await store.sendFeedback(decision.decisionID, verdict) } },
                            onEscalate: { Task { await store.escalate(decision) } }
                        )
                    }
                }
                // Rows pad their own content, so the hover fill reaches a little past the text column.
                .padding(.horizontal, -8)
            }
        }
    }

    // MARK: Settings

    private var settings: some View {
        VStack(alignment: .leading, spacing: 10) {
            VStack(alignment: .leading, spacing: 4) {
                fieldLabel("Router URL")
                HStack(spacing: 6) {
                    TextField("http://127.0.0.1:8318", text: $routerURLText)
                        .textFieldStyle(.roundedBorder)
                        .font(.system(size: 11.5, design: .monospaced))
                    Button("Apply") {
                        settingsMessage = store.updateRouterURL(routerURLText) ? "Router URL saved." : "Enter an http(s) URL."
                        Task { await refresh() }
                    }
                }
            }
            VStack(alignment: .leading, spacing: 4) {
                fieldLabel("Admin token")
                HStack(spacing: 6) {
                    SecureField(tokenPlaceholder, text: $tokenText)
                        .textFieldStyle(.roundedBorder)
                    Button("Save to Keychain") {
                        do {
                            try store.saveToken(tokenText)
                            tokenText = ""
                            settingsMessage = "Token saved to Keychain."
                            Task { await refresh() }
                        } catch {
                            settingsMessage = error.localizedDescription
                        }
                    }
                }
            }
            VStack(alignment: .leading, spacing: 4) {
                fieldLabel("T3 permission mode")
                Picker("T3 permission mode", selection: Binding(
                    get: { store.t3RuntimeMode },
                    set: { store.setT3RuntimeMode($0) }
                )) {
                    ForEach(T3RuntimeMode.allCases) { mode in
                        Text(mode.label).tag(mode)
                    }
                }
                .labelsHidden()
                .pickerStyle(.menu)
                .fixedSize()
                Text(store.t3RuntimeMode.summary).font(.system(size: 11)).foregroundStyle(.secondary)
            }
            if let settingsMessage {
                Text(settingsMessage).font(.system(size: 11)).foregroundStyle(.secondary)
            }
        }
        .controlSize(.small)
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(Color.primary.opacity(0.04)))
        .onAppear { routerURLText = store.routerBaseURL.absoluteString }
    }

    private func fieldLabel(_ text: String) -> some View {
        Text(text).font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary)
    }

    private var tokenPlaceholder: String {
        switch store.tokenSource {
        case .keychain: return "Saved in Keychain (paste to replace)"
        case .environment: return "Using JEV_ROUTER_ADMIN_TOKEN"
        case .none: return "Paste X-Router-Admin-Token"
        }
    }

    // MARK: Footer

    private var footer: some View {
        HStack(spacing: 14) {
            Button("Dashboard") { Task { await store.openDashboard() } }
            Spacer()
            Button {
                showSettings.toggle()
            } label: {
                Image(systemName: showSettings ? "gearshape.fill" : "gearshape")
            }
            .help("Settings")
            Button {
                NSApplication.shared.terminate(nil)
            } label: {
                Image(systemName: "power")
            }
            .help("Quit JevBar")
        }
        .buttonStyle(.borderless)
        .font(.system(size: 12))
        .foregroundStyle(.secondary)
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
    }
}

/// Shown only when the router is offline or needs the token: one sentence and one fix.
private struct ProblemBanner: View {
    let symbol: String
    let message: String
    let actionTitle: String
    let tint: Color
    let action: () -> Void

    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: symbol)
                .font(.system(size: 12, weight: .semibold))
                .foregroundStyle(tint)
            Text(message)
                .font(.system(size: 12))
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
            Button(actionTitle, action: action)
                .controlSize(.small)
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 8)
        .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(tint.opacity(0.1)))
    }
}

/// Looks like a search field; opens the command bar.
private struct StartTaskButton: View {
    let action: () -> Void

    @State private var hovering = false

    private var shape: RoundedRectangle { RoundedRectangle(cornerRadius: 8, style: .continuous) }

    var body: some View {
        Button(action: action) {
            HStack(spacing: 8) {
                Image(systemName: "sparkle")
                    .font(.system(size: 12, weight: .medium))
                    .foregroundStyle(.secondary)
                Text("Start a task…")
                    .font(.system(size: 13))
                    .foregroundStyle(.secondary)
                Spacer(minLength: 8)
                Text("⌥ Space")
                    .font(.system(size: 10.5, weight: .medium, design: .rounded))
                    .foregroundStyle(.tertiary)
                    .padding(.horizontal, 5)
                    .padding(.vertical, 1.5)
                    .background(RoundedRectangle(cornerRadius: 4, style: .continuous).strokeBorder(Color.primary.opacity(0.12)))
            }
            .padding(.horizontal, 10)
            .frame(height: 32)
            .background(shape.fill(Color.primary.opacity(hovering ? 0.08 : 0.05)))
            .overlay(shape.strokeBorder(Color.primary.opacity(0.08)))
            .contentShape(shape)
        }
        .buttonStyle(.plain)
        .onHover { hovering = $0 }
        .animation(.easeOut(duration: 0.12), value: hovering)
        .help("Open the command bar (⌥Space)")
    }
}

private struct RecentRow: View {
    let decision: RecentDecision
    let machine: String?
    let verdict: Verdict?
    let onFocus: () -> Void
    let onFeedback: (Verdict) -> Void
    let onEscalate: () -> Void

    @State private var hovering = false

    var body: some View {
        HStack(spacing: 8) {
            Button(action: onFocus) {
                HStack(spacing: 10) {
                    hostIcon
                    VStack(alignment: .leading, spacing: 1) {
                        HStack(spacing: 4) {
                            if decision.overridden == true {
                                Image(systemName: "hand.point.up.left.fill")
                                    .font(.system(size: 9))
                                    .foregroundStyle(.secondary)
                                    .help("You overrode JevBar's pick")
                            }
                            Text(decision.displayTitle)
                                .font(.system(size: 12.5, weight: .medium))
                                .lineLimit(1)
                        }
                        if !subtitle.isEmpty {
                            Text(subtitle)
                                .font(.system(size: 11))
                                .foregroundStyle(.secondary)
                                .lineLimit(1)
                        }
                    }
                    Spacer(minLength: 0)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .help("Focus this thread")

            trailing
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 5)
        .background(RoundedRectangle(cornerRadius: 7, style: .continuous).fill(hovering ? Color.primary.opacity(0.06) : .clear))
        .onHover { hovering = $0 }
        .contextMenu {
            Button("Focus thread", action: onFocus)
            Button("Good fit") { onFeedback(.good) }
            Button("Too weak") { onFeedback(.tooWeak) }
            Button("Too strong") { onFeedback(.tooStrong) }
            Divider()
            Button("Escalate to a stronger model", action: onEscalate)
                .disabled(decision.hostThreadID == nil)
        }
    }

    private var hostIcon: some View {
        Image(systemName: decision.hostID?.symbol ?? "bubble.left")
            .font(.system(size: 11, weight: .medium))
            .foregroundStyle(.secondary)
            .frame(width: 24, height: 24)
            .background(RoundedRectangle(cornerRadius: 6, style: .continuous).fill(Color.primary.opacity(0.06)))
            .help(decision.hostID?.label ?? "Unknown host")
    }

    /// `Codex · gpt-6.2-sol · high · Mac mini`. The leading icon already shows the host.
    private var subtitle: String {
        var parts = [HarnessName.display(decision.harness), decision.model, decision.effort].compactMap { $0 }
        if let machine { parts.append(machine) }
        return parts.joined(separator: " · ")
    }

    /// Age and any verdict at rest; the two feedback buttons on hover. Both layers stay in
    /// the layout so the row never shifts.
    private var trailing: some View {
        ZStack(alignment: .trailing) {
            HStack(spacing: 6) {
                if let verdict {
                    Image(systemName: verdict.filledSymbol)
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(Color.accentColor)
                        .help("Marked \(verdict.title.lowercased())")
                }
                if let age = Format.age(decision.createdAt) {
                    Text(age)
                        .font(.system(size: 11).monospacedDigit())
                        .foregroundStyle(.tertiary)
                }
            }
            .opacity(hovering ? 0 : 1)
            .onTapGesture(perform: onFocus)

            HStack(spacing: 2) {
                feedbackButton(.good)
                feedbackButton(.tooWeak)
            }
            .opacity(hovering ? 1 : 0)
            .allowsHitTesting(hovering)
        }
    }

    private func feedbackButton(_ choice: Verdict) -> some View {
        let sent = verdict == choice
        return Button { onFeedback(choice) } label: {
            Image(systemName: sent ? choice.filledSymbol : choice.symbol)
                .font(.system(size: 11, weight: .medium))
                .foregroundStyle(sent ? Color.accentColor : Color.secondary)
                .frame(width: 22, height: 20)
                .background(RoundedRectangle(cornerRadius: 5, style: .continuous)
                    .fill(sent ? Color.accentColor.opacity(0.14) : Color.primary.opacity(0.06)))
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(choice.title)
    }
}

private extension Verdict {
    var title: String {
        switch self {
        case .good: return "Good fit"
        case .tooWeak: return "Too weak"
        case .tooStrong: return "Too strong"
        }
    }

    var symbol: String {
        switch self {
        case .good: return "hand.thumbsup"
        case .tooWeak: return "arrow.up"
        case .tooStrong: return "arrow.down"
        }
    }

    /// There is no `arrow.up.fill` symbol, so the arrows use their filled circle form.
    var filledSymbol: String {
        switch self {
        case .good: return "hand.thumbsup.fill"
        case .tooWeak: return "arrow.up.circle.fill"
        case .tooStrong: return "arrow.down.circle.fill"
        }
    }
}

/// The weekly rule nudge. Opening it only previews the change in the dashboard.
private struct NudgeCard: View {
    let proposal: Proposal
    let onPreview: () -> Void

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: "wand.and.stars")
                .font(.system(size: 13, weight: .medium))
                .foregroundStyle(.purple)
                .help("Weekly nudge")
            VStack(alignment: .leading, spacing: 3) {
                Text(proposal.headline)
                    .font(.system(size: 12.5, weight: .medium))
                    .fixedSize(horizontal: false, vertical: true)
                if let evidence = proposal.evidenceSummary {
                    Text(evidence)
                        .font(.system(size: 11))
                        .foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                HStack(spacing: 8) {
                    Text("Nothing changes until you apply it.")
                        .font(.system(size: 10.5))
                        .foregroundStyle(.tertiary)
                    Spacer(minLength: 0)
                    Button("Preview", action: onPreview)
                        .buttonStyle(.bordered)
                        .controlSize(.small)
                        .help("Preview the rule change in the dashboard")
                }
                .padding(.top, 4)
            }
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(Color.purple.opacity(0.06)))
    }
}

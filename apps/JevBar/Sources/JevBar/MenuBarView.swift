import JevBarCore
import SwiftUI

/// Menu bar title: a diamond plus percent used per subscription (`◆ 38 · 14 · 84`).
struct QuotaBadgeView: View {
    let store: AppStore

    var body: some View {
        HStack(spacing: 4) {
            Image(systemName: badgeSymbol)
            Text(Format.menuBarQuota(store.quota)).monospacedDigit()
        }
    }

    private var badgeSymbol: String {
        switch store.health {
        case .offline, .unauthorized: return "diamond"
        default: return store.quota.contains { $0.paceLevel == .hot } ? "diamond.lefthalf.filled" : "diamond.fill"
        }
    }
}

struct MenuBarView: View {
    @Bindable var store: AppStore
    var openCommandBar: () -> Void

    @State private var showSettings = false
    @State private var routerURLText = ""
    @State private var tokenText = ""
    @State private var settingsMessage: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            header
            section {
                if store.quota.isEmpty {
                    emptyLine("No quota data yet")
                } else {
                    QuotaRows(entries: store.quota, compact: true)
                }
            }
            if let proposal = store.status.pendingProposals.first {
                NudgeCard(proposal: proposal) { Task { await store.openProposal(proposal) } }
                    .padding(.horizontal, 12)
                    .padding(.bottom, 10)
            }
            Divider().opacity(0.6)
            recent
            if let notice = store.notice {
                Text(notice)
                    .font(.system(size: 11))
                    .foregroundStyle(.orange)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 6)
            }
            Divider().opacity(0.6)
            if showSettings { settings; Divider().opacity(0.6) }
            footer
        }
        .frame(width: 380)
        .task { await store.refreshStatus() }
    }

    // MARK: Header

    private var header: some View {
        HStack(spacing: 8) {
            Image(systemName: "diamond.fill").foregroundStyle(Color.accentColor.gradient)
            Text("JevBar").font(.system(size: 13, weight: .semibold))
            HealthPill(health: store.health)
            Spacer()
            Button {
                Task { await store.refreshStatus() }
            } label: {
                Image(systemName: "arrow.clockwise").font(.system(size: 11, weight: .medium))
            }
            .buttonStyle(.borderless)
            .help(store.lastStatusAt.flatMap { Format.ago($0) }.map { "Updated \($0)" } ?? "Refresh")
        }
        .padding(.horizontal, 14)
        .padding(.top, 12)
        .padding(.bottom, 10)
    }

    private func section<Content: View>(@ViewBuilder _ content: () -> Content) -> some View {
        content()
            .padding(.horizontal, 14)
            .padding(.bottom, 12)
    }

    private func emptyLine(_ text: String) -> some View {
        Text(text).font(.system(size: 12)).foregroundStyle(.tertiary)
    }

    // MARK: Recent threads

    private var recent: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("RECENT THREADS")
                .font(.system(size: 10, weight: .semibold))
                .tracking(0.5)
                .foregroundStyle(.tertiary)
                .padding(.horizontal, 14)
                .padding(.top, 10)
                .padding(.bottom, 4)
            if store.status.recentDecisions.isEmpty {
                emptyLine("Threads you start with ⌥Space show up here")
                    .padding(.horizontal, 14)
                    .padding(.bottom, 10)
            } else {
                ForEach(store.status.recentDecisions.prefix(6)) { decision in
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
                .padding(.horizontal, 6)
                .padding(.bottom, 6)
            }
        }
    }

    // MARK: Settings

    private var settings: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Router URL").font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary)
            HStack {
                TextField("http://127.0.0.1:8318", text: $routerURLText)
                    .textFieldStyle(.roundedBorder)
                    .font(.system(size: 12, design: .monospaced))
                Button("Apply") {
                    settingsMessage = store.updateRouterURL(routerURLText) ? "Router URL saved." : "Enter an http(s) URL."
                    Task { await store.refreshStatus() }
                }
            }
            Text("Admin token").font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary)
            HStack {
                SecureField(tokenPlaceholder, text: $tokenText)
                    .textFieldStyle(.roundedBorder)
                Button("Save to Keychain") {
                    do {
                        try store.saveToken(tokenText)
                        tokenText = ""
                        settingsMessage = "Token saved to Keychain."
                        Task { await store.refreshStatus() }
                    } catch {
                        settingsMessage = error.localizedDescription
                    }
                }
            }
            if let settingsMessage {
                Text(settingsMessage).font(.system(size: 11)).foregroundStyle(.secondary)
            }
        }
        .padding(14)
        .onAppear { routerURLText = store.routerBaseURL.absoluteString }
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
        HStack(spacing: 12) {
            Button {
                openCommandBar()
            } label: {
                HStack(spacing: 6) {
                    Text("New task")
                    Text("⌥Space").foregroundStyle(.secondary)
                }
            }
            .buttonStyle(.borderless)
            Spacer()
            Button("Dashboard") { Task { await store.openDashboard() } }
                .buttonStyle(.borderless)
            Button {
                showSettings.toggle()
            } label: {
                Image(systemName: "gearshape")
            }
            .buttonStyle(.borderless)
            .help("Settings")
            Button {
                NSApplication.shared.terminate(nil)
            } label: {
                Image(systemName: "power")
            }
            .buttonStyle(.borderless)
            .help("Quit JevBar")
        }
        .font(.system(size: 12))
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
    }
}

private struct HealthPill: View {
    let health: RouterHealth

    var body: some View {
        HStack(spacing: 4) {
            Circle().fill(color).frame(width: 6, height: 6)
            Text(text).font(.system(size: 10.5, weight: .medium))
        }
        .padding(.horizontal, 7)
        .padding(.vertical, 2)
        .background(Capsule().fill(color.opacity(0.12)))
        .foregroundStyle(color)
    }

    private var color: Color {
        switch health {
        case .online: return .green
        case .unknown: return .secondary
        case .unauthorized: return .orange
        case .offline: return .red
        }
    }

    private var text: String {
        switch health {
        case .online: return "Router online"
        case .unknown: return "Connecting"
        case .unauthorized: return "Token needed"
        case .offline: return "Router offline"
        }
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
                VStack(alignment: .leading, spacing: 2) {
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
                    Text(subtitle)
                        .font(.system(size: 11))
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .help("Focus this thread")

            feedbackButton("hand.thumbsup", filled: verdict == .good, help: "Good fit") { onFeedback(.good) }
            feedbackButton("arrow.up", filled: verdict == .tooWeak, help: "Too weak") { onFeedback(.tooWeak) }
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 6)
        .background(RoundedRectangle(cornerRadius: 6).fill(hovering ? Color.primary.opacity(0.06) : .clear))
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

    private var subtitle: String {
        var parts: [String] = []
        if let h = decision.hostID?.label { parts.append(h) }
        if let machine { parts.append(machine) }
        let target = [HarnessName.display(decision.harness), decision.model, decision.effort].compactMap { $0 }.joined(separator: " · ")
        if !target.isEmpty { parts.append(target) }
        if let ago = Format.ago(decision.createdAt) { parts.append(ago) }
        return parts.joined(separator: "  ·  ")
    }

    private func feedbackButton(_ symbol: String, filled: Bool, help: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: filled ? "\(symbol).fill" : symbol)
                .font(.system(size: 11, weight: .medium))
                .frame(width: 24, height: 22)
                .foregroundStyle(filled ? Color.accentColor : .secondary)
                .background(RoundedRectangle(cornerRadius: 5).fill(filled ? Color.accentColor.opacity(0.14) : Color.primary.opacity(0.04)))
        }
        .buttonStyle(.plain)
        .help(help)
        .opacity(hovering || filled ? 1 : 0.55)
    }
}

private struct NudgeCard: View {
    let proposal: Proposal
    let onPreview: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Image(systemName: "wand.and.stars").foregroundStyle(.purple)
                Text("WEEKLY NUDGE")
                    .font(.system(size: 10, weight: .semibold))
                    .tracking(0.5)
                    .foregroundStyle(.secondary)
            }
            Text(proposal.headline)
                .font(.system(size: 12.5, weight: .medium))
                .fixedSize(horizontal: false, vertical: true)
            if let evidence = proposal.evidenceSummary {
                Text(evidence).font(.system(size: 11)).foregroundStyle(.secondary)
            }
            HStack {
                Text("Nothing changes until you apply it.")
                    .font(.system(size: 10.5))
                    .foregroundStyle(.tertiary)
                Spacer()
                Button("Preview rule change", action: onPreview)
                    .controlSize(.small)
                    .buttonStyle(.borderedProminent)
                    .tint(.purple)
            }
        }
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 9).fill(Color.purple.opacity(0.08)))
        .overlay(RoundedRectangle(cornerRadius: 9).strokeBorder(Color.purple.opacity(0.18)))
    }
}

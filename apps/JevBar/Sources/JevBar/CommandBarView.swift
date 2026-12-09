import JevBarCore
import SwiftUI

struct CommandBarView: View {
    @Bindable var store: AppStore
    @Bindable var ui: PanelUIState
    var onClose: () -> Void

    @FocusState private var promptFocused: Bool

    var body: some View {
        VStack(alignment: .trailing, spacing: 8) {
            card
            // Hangs below the card so the prompt and the routing reason stay visible.
            if ui.isOverrideOpen {
                OverrideList(store: store, ui: ui)
                    .transition(.opacity.combined(with: .offset(y: -6)))
            }
            Spacer(minLength: 0)
        }
        .frame(width: CommandPanelController.cardWidth)
        .padding(.horizontal, CommandPanelController.shadowMargin)
        .padding(.top, 12)
        .frame(width: CommandPanelController.size.width, height: CommandPanelController.size.height, alignment: .top)
        .onChange(of: ui.focusToken) { promptFocused = true }
        .onAppear { promptFocused = true }
    }

    private var card: some View {
        VStack(spacing: 0) {
            promptRow
            contextRow
            if store.isPreviewOpen {
                Divider().opacity(0.5)
                GlassBoxPreview(store: store)
                    .transition(.asymmetric(insertion: .opacity.combined(with: .move(edge: .top)), removal: .opacity))
            }
            Divider().opacity(0.5)
            footer
        }
        .background(VisualEffectBackground(material: .popover, cornerRadius: 16))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Color.primary.opacity(0.1)))
        .shadow(color: .black.opacity(0.28), radius: 24, y: 12)
        .animation(.spring(response: 0.28, dampingFraction: 0.9), value: store.isPreviewOpen)
        .animation(.easeOut(duration: 0.14), value: ui.isOverrideOpen)
    }

    // MARK: Prompt

    private var promptRow: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Image(systemName: "diamond.fill")
                .font(.system(size: 14, weight: .semibold))
                .foregroundStyle(Color.accentColor.gradient)
                .offset(y: -1)
            TextField(placeholder, text: $store.prompt, axis: .vertical)
                .textFieldStyle(.plain)
                .font(.system(size: 21))
                .lineLimit(1...7)
                .focused($promptFocused)
                .disabled(store.isLaunching)
            if store.isLaunching {
                ProgressView().controlSize(.small)
            }
        }
        .padding(.horizontal, 20)
        .padding(.top, 18)
        .padding(.bottom, 10)
    }

    private var placeholder: String {
        switch store.workspace {
        case .project(let p): return "What should the agent do in \(p.name)?"
        case .chooseProject: return "Choose a T3 project"
        case .scratch: return "Try something in Scratch…"
        case .newProject: return "Describe the new project…"
        }
    }

    // MARK: Context row

    /// Where the thread runs on the left, what the router picked on the right.
    private var contextRow: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 12) {
                breadcrumb.fixedSize(horizontal: true, vertical: false)
                Spacer(minLength: 0)
                RoutingPickButton(store: store)
            }
            VStack(alignment: .trailing, spacing: 8) {
                breadcrumb.frame(maxWidth: .infinity, alignment: .leading)
                RoutingPickButton(store: store)
            }
        }
        .padding(.horizontal, 20)
        .padding(.bottom, 14)
        .disabled(store.isLaunching)
    }

    /// host › machine (T3 only) › workspace. Pulled left by the crumb padding so
    /// the first symbol lines up with the diamond above.
    private var breadcrumb: some View {
        HStack(spacing: 1) {
            hostMenu.fixedSize()
            if store.host == .t3Code {
                crumbSeparator
                machineMenu
            }
            crumbSeparator
            workspaceMenu
            if case .newProject(let name) = store.workspace {
                newProjectField(name)
            }
        }
        .padding(.leading, -6)
    }

    private var crumbSeparator: some View {
        Image(systemName: "chevron.compact.right")
            .font(.system(size: 11, weight: .medium))
            .foregroundStyle(.tertiary)
            .accessibilityHidden(true)
    }

    private func newProjectField(_ name: String) -> some View {
        TextField("project-name", text: Binding(get: { name }, set: { store.setNewProjectName($0) }))
            .textFieldStyle(.plain)
            .font(.system(size: 12, design: .monospaced))
            .frame(width: 140)
            .padding(.vertical, 2)
            .overlay(alignment: .bottom) {
                Rectangle().fill(Color.accentColor.opacity(0.6)).frame(height: 1)
            }
            .padding(.leading, 6)
    }

    private var hostMenu: some View {
        CrumbMenu(systemImage: store.host.symbol, text: store.host.label) {
            ForEach(HostID.allCases) { host in
                Button {
                    store.setHost(host)
                } label: {
                    Label(host.label, systemImage: store.host == host ? "checkmark" : host.symbol)
                }
            }
        }
        .help("Where the thread runs (remembered per project)")
    }

    private var machineMenu: some View {
        let label = store.t3Machine.map(machineLabel) ?? "Linked machine · Unavailable"
        return CrumbMenu(systemImage: "desktopcomputer", text: label) {
            ForEach(store.t3Machines) { machine in
                Button {
                    store.selectT3Machine(machine.id)
                } label: {
                    Label(machineLabel(machine), systemImage: machine.id == store.t3EnvironmentID ? "checkmark" : "desktopcomputer")
                }
            }
        }
        .help(label)
        .accessibilityLabel("T3 Code machine")
    }

    private func machineLabel(_ machine: T3Machine) -> String {
        if machine.isChecking { return "\(machine.label) · Checking…" }
        if !machine.isReachable { return "\(machine.label) · Unavailable" }
        if !machine.canLaunch { return "\(machine.label) · Read only" }
        return machine.label
    }

    private var workspaceMenu: some View {
        let registered = store.registeredProjects
        let folders = store.otherFolders
        return CrumbMenu(systemImage: workspaceSymbol, text: store.workspace.label,
                         tint: store.workspace == .scratch ? .purple : nil) {
            if !registered.isEmpty {
                Section("Projects") { projectButtons(registered) }
            }
            if !folders.isEmpty {
                Section(store.host == .t3Code ? "Other folders" : "Projects") { projectButtons(folders) }
            }
            if store.allowsLocalWorkspaces {
                if !registered.isEmpty || !folders.isEmpty { Divider() }
                Button("New project…") { store.selectWorkspace(.newProject(name: "")) }
                Button("Scratch") { store.selectWorkspace(.scratch) }
            } else if registered.isEmpty {
                Text("No projects on this machine")
            }
        }
        .help(store.workspace.label)
    }

    private func projectButtons(_ projects: [ProjectRef]) -> some View {
        ForEach(projects) { project in
            Button(project.name) { store.selectWorkspace(.project(project)) }
        }
    }

    private var workspaceSymbol: String {
        switch store.workspace {
        case .project, .chooseProject: return "folder.fill"
        case .scratch: return "scribble.variable"
        case .newProject: return "plus.rectangle.on.folder"
        }
    }

    // MARK: Footer

    private var footer: some View {
        HStack(spacing: 14) {
            statusLine
            Spacer(minLength: 8)
            Keycap(keys: "↵", label: "Launch")
            Keycap(keys: "⇥", label: store.isPreviewOpen ? "Hide" : "Why")
            Keycap(keys: "⌘E", label: "Override")
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 9)
        .background(Color.primary.opacity(0.025))
    }

    @ViewBuilder
    private var statusLine: some View {
        if let hint = linkedMachineHint {
            statusHint(hint)
        } else if let notice = store.notice {
            Label(notice, systemImage: "exclamationmark.triangle.fill")
                .font(.system(size: 11))
                .foregroundStyle(.orange)
                .lineLimit(1)
                .truncationMode(.tail)
        } else if let override = store.override {
            Label("Override: \(override.title)", systemImage: "hand.point.up.left.fill")
                .font(.system(size: 11, weight: .medium))
                .foregroundStyle(Color.accentColor)
                .lineLimit(1)
        } else if store.isPreviewOpen, let ms = store.preview.response?.latencyMs {
            Text(store.preview.response?.cacheHit == true ? "Decided in \(ms) ms · cached" : "Decided in \(ms) ms")
                .font(.system(size: 11).monospacedDigit())
                .foregroundStyle(.tertiary)
        } else {
            statusHint(idleHint)
        }
    }

    private func statusHint(_ hint: String) -> some View {
        Text(hint)
            .font(.system(size: 11))
            .foregroundStyle(.tertiary)
            .lineLimit(1)
    }

    private var linkedMachineHint: String? {
        guard store.host == .t3Code, store.t3EnvironmentID != nil else { return nil }
        if store.t3Machine?.isChecking == true { return "Checking linked machine…" }
        if store.t3Machine?.isReachable != true { return "Linked machine unavailable" }
        return nil
    }

    private var idleHint: String {
        if store.host == .t3Code, store.t3EnvironmentID != nil, store.t3Machine?.canLaunch != true {
            return "This T3 link is read only"
        }
        switch store.health {
        case .unauthorized: return "Router needs an admin token"
        case .offline: return "Router offline: launches use the host default"
        default: return "JevBar picks the model when you launch"
        }
    }
}

/// The router's pick, or the override, as a quiet capsule. Clicking it opens or
/// closes the preview, the same as ⇥.
struct RoutingPickButton: View {
    let store: AppStore
    @State private var isHovering = false

    var body: some View {
        let binding = store.override?.binding ?? store.effectiveBinding
        let overridden = store.override != nil
        let text = binding.map(AppStore.describe) ?? "Auto"
        Button { store.togglePreview() } label: {
            HStack(spacing: 6) {
                if store.preview == .loading {
                    ProgressView().controlSize(.mini).frame(width: 11, height: 11)
                } else {
                    Image(systemName: overridden ? "hand.point.up.left.fill" : "sparkle")
                        .font(.system(size: 10.5, weight: .medium))
                        .frame(width: 11, height: 11)
                }
                Text(text)
                    .font(.system(size: 12, weight: .medium))
                    .lineLimit(1)
            }
            .foregroundStyle(overridden ? AnyShapeStyle(Color.accentColor) : AnyShapeStyle(.secondary))
            .padding(.horizontal, 10)
            .padding(.vertical, 4)
            .background(Capsule().fill(Color.primary.opacity(isHovering ? 0.09 : 0.05)))
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .fixedSize()
        .onHover { isHovering = $0 }
        .help(store.isPreviewOpen ? "Hide why (⇥)" : "Why this pick (⇥)")
        .accessibilityLabel(overridden ? "Override: \(text)" : "Routing pick: \(text)")
    }
}

// MARK: - Glass box

/// What the router would pick and why, with the quota that drove it.
struct GlassBoxPreview: View {
    let store: AppStore

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            switch store.preview {
            case .idle:
                hint("Type a task to see where it would go.")
            case .loading:
                HStack(spacing: 8) {
                    ProgressView().controlSize(.small)
                    Text("Asking jev-router…").font(.system(size: 12)).foregroundStyle(.secondary)
                }
                .frame(height: 44, alignment: .leading)
            case .unavailable(let message):
                hint(message, warning: true)
            case .ready(let response):
                decision(response)
            }
            quotaStrip
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 16)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder
    private var quotaStrip: some View {
        if let hint = Format.quotaSetupHint(store.quota) {
            Text(hint).font(.system(size: 11)).foregroundStyle(.secondary)
        } else if !store.quota.isEmpty {
            HStack(spacing: 16) {
                ForEach(Format.orderedQuota(store.quota)) { QuotaGauge(entry: $0, size: .mini) }
            }
        }
    }

    private func hint(_ text: String, warning: Bool = false) -> some View {
        Label(text, systemImage: warning ? "bolt.horizontal.circle" : "sparkle")
            .font(.system(size: 12))
            .foregroundStyle(warning ? Color.orange : Color.secondary)
            .frame(minHeight: 28, alignment: .leading)
    }

    @ViewBuilder
    private func decision(_ r: LaunchResponse) -> some View {
        let binding = store.override?.binding ?? store.effectiveBinding
        VStack(alignment: .leading, spacing: 6) {
            Text(store.override == nil ? "Routed to" : "Overridden to")
                .font(.system(size: 11, weight: .semibold))
                .foregroundStyle(.secondary)
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(binding.map(AppStore.describe) ?? [r.selected.harness, r.selected.model, r.selected.effort].compactMap { $0 }.joined(separator: " · "))
                    .font(.system(size: 16, weight: .semibold))
                if r.adaptiveEffort?.enabled == true {
                    Text("adaptive effort")
                        .font(.system(size: 10, weight: .medium))
                        .padding(.horizontal, 6).padding(.vertical, 2)
                        .background(Capsule().fill(Color.accentColor.opacity(0.14)))
                        .foregroundStyle(Color.accentColor)
                }
            }
            if let summary = r.explanation?.summary {
                Text(summary)
                    .font(.system(size: 12.5))
                    .foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            facts(r).padding(.top, 4)
            if r.explanation?.quotaSteered == true {
                Label("quota-steered away from \(TargetName.display(r.explanation?.intendedTarget) ?? "the first choice")", systemImage: "arrow.triangle.swap")
                    .font(.system(size: 11))
                    .foregroundStyle(.orange)
            }
        }
    }

    /// Scores first, then lane, rule and cache, as one wrapping row of chips.
    private func facts(_ r: LaunchResponse) -> some View {
        FlowLayout(spacing: 6, lineSpacing: 6) {
            ForEach(scoreItems(r), id: \.0) { key, value in
                FactChip {
                    HStack(spacing: 4) {
                        Text(key).foregroundStyle(.tertiary)
                        Text(value).foregroundStyle(.secondary)
                    }
                }
            }
            if let lane = r.explanation?.lane { tag(lane, symbol: "road.lanes") }
            if let rule = r.explanation?.rule { tag(rule, symbol: "list.bullet.rectangle") }
            if r.cacheHit == true { tag("cached", symbol: "bolt.fill") }
        }
    }

    private func scoreItems(_ r: LaunchResponse) -> [(String, String)] {
        guard let scores = r.explanation?.scores else { return [] }
        let preferred = ["task", "difficulty", "harm_if_wrong"]
        let keys = preferred.filter { scores[$0] != nil } + scores.keys.filter { !preferred.contains($0) }.sorted()
        return keys.prefix(5).compactMap { k in
            scores[k].map { (k == "harm_if_wrong" ? "harm" : k.replacingOccurrences(of: "_", with: " "), $0.display) }
        }
    }

    private func tag(_ text: String, symbol: String) -> some View {
        FactChip {
            Label(text, systemImage: symbol)
                .labelStyle(.titleAndIcon)
                .foregroundStyle(.secondary)
        }
    }
}

// MARK: - Override (⌘E)

struct OverrideList: View {
    let store: AppStore
    @Bindable var ui: PanelUIState

    var body: some View {
        let choices = store.overrideChoices
        VStack(alignment: .leading, spacing: 0) {
            Text("Launch with…")
                .font(.system(size: 11, weight: .semibold))
                .foregroundStyle(.secondary)
                .padding(.horizontal, 12)
                .padding(.top, 10)
                .padding(.bottom, 6)
            ScrollViewReader { proxy in
                ScrollView {
                    VStack(alignment: .leading, spacing: 1) {
                        row(index: 0, title: "JevBar's pick", subtitle: store.preview.response.flatMap { store.binding(for: $0.selected) }.map(AppStore.describe), symbol: "sparkle", selected: store.override == nil)
                        let suggested = choices.filter(\.isSuggested)
                        if !suggested.isEmpty { section("Suggested") }
                        ForEach(Array(choices.enumerated()), id: \.element.id) { offset, choice in
                            if offset == suggested.count, !choices.filter({ !$0.isSuggested }).isEmpty { section("All targets") }
                            row(index: offset + 1, title: choice.title, subtitle: choice.subtitle,
                                symbol: choice.isSuggested ? "arrow.up.arrow.down" : "cpu",
                                selected: store.override?.binding == choice.binding)
                        }
                    }
                    .padding(.horizontal, 6)
                    .padding(.bottom, 6)
                }
                .frame(maxHeight: 300)
                .onChange(of: ui.highlighted) { proxy.scrollTo(ui.highlighted, anchor: .center) }
            }
            Divider().opacity(0.5)
            HStack(spacing: 10) {
                Keycap(keys: "↑↓", label: "Choose")
                Keycap(keys: "↵", label: "Pick")
                Keycap(keys: "esc", label: "Back")
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 7)
        }
        // Half the card, aligned to its right edge under the routing pick.
        .frame(width: CommandPanelController.cardWidth / 2)
        .background(VisualEffectBackground(material: .popover, cornerRadius: 12))
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).strokeBorder(Color.primary.opacity(0.1)))
        .shadow(color: .black.opacity(0.25), radius: 16, y: 6)
    }

    private func section(_ title: String) -> some View {
        Text(title)
            .font(.system(size: 11, weight: .medium))
            .foregroundStyle(.tertiary)
            .padding(.horizontal, 8)
            .padding(.top, 8)
            .padding(.bottom, 3)
    }

    private func row(index: Int, title: String, subtitle: String?, symbol: String, selected: Bool) -> some View {
        let highlighted = ui.highlighted == index
        return Button {
            ui.highlighted = index
            let choices = store.overrideChoices
            store.chooseOverride(index == 0 ? nil : choices[safe: index - 1])
            ui.isOverrideOpen = false
        } label: {
            HStack(spacing: 8) {
                Image(systemName: symbol)
                    .font(.system(size: 11))
                    .frame(width: 16)
                    .foregroundStyle(highlighted ? .white : .secondary)
                VStack(alignment: .leading, spacing: 1) {
                    Text(title).font(.system(size: 12.5, weight: .medium)).lineLimit(1)
                    if let subtitle {
                        Text(subtitle).font(.system(size: 11)).lineLimit(1)
                            .foregroundStyle(highlighted ? Color.white.opacity(0.8) : .secondary)
                    }
                }
                Spacer()
                if selected { Image(systemName: "checkmark").font(.system(size: 11, weight: .semibold)) }
            }
            .foregroundStyle(highlighted ? .white : .primary)
            .padding(.horizontal, 8)
            .padding(.vertical, 5)
            .background(RoundedRectangle(cornerRadius: 6, style: .continuous).fill(highlighted ? Color.accentColor : .clear))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .id(index)
    }
}

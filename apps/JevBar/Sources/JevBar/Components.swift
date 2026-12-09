import AppKit
import JevBarCore
import SwiftUI

/// Behind-window blur with rounded corners. The mask keeps the blur inside the card.
struct VisualEffectBackground: NSViewRepresentable {
    var material: NSVisualEffectView.Material = .popover
    var cornerRadius: CGFloat = 16

    func makeNSView(context: Context) -> NSVisualEffectView {
        let view = NSVisualEffectView()
        view.material = material
        view.blendingMode = .behindWindow
        view.state = .active
        view.maskImage = Self.mask(cornerRadius)
        return view
    }

    func updateNSView(_ view: NSVisualEffectView, context: Context) {
        view.material = material
        view.maskImage = Self.mask(cornerRadius)
    }

    /// A stretchable rounded-rect mask (cap insets keep the corners exact at any size).
    static func mask(_ radius: CGFloat) -> NSImage {
        let edge = radius * 2 + 1
        let image = NSImage(size: NSSize(width: edge, height: edge), flipped: false) { rect in
            NSColor.black.setFill()
            NSBezierPath(roundedRect: rect, xRadius: radius, yRadius: radius).fill()
            return true
        }
        image.capInsets = NSEdgeInsets(top: radius, left: radius, bottom: radius, right: radius)
        image.resizingMode = .stretch
        return image
    }
}

enum Palette {
    static func pace(_ entry: QuotaEntry) -> Color {
        if let pct = entry.pctUsed, pct >= 92 { return Color(nsColor: .systemRed) }
        switch entry.paceLevel {
        case .underPace: return Color(nsColor: .systemGreen)
        case .onPace: return Color(nsColor: .systemBlue)
        case .hot: return Color(nsColor: .systemOrange)
        case .unknown: return Color.secondary
        }
    }
}

struct QuotaRows: View {
    let entries: [QuotaEntry]
    var compact = false

    var body: some View {
        VStack(alignment: .leading, spacing: compact ? 8 : 7) {
            if let hint = Format.quotaSetupHint(entries) {
                Text(hint).font(.system(size: 11)).foregroundStyle(.secondary)
            } else {
                ForEach(Format.orderedQuota(entries)) { QuotaRow(entry: $0, compact: compact) }
            }
        }
    }
}

struct QuotaRow: View {
    let entry: QuotaEntry
    var compact = false

    var body: some View {
        let status = Format.quotaStatus(entry)
        HStack(spacing: 10) {
            HStack(spacing: 5) {
                Circle()
                    .fill(entry.picked == true ? Color.accentColor : .clear)
                    .frame(width: 5, height: 5)
                Text(entry.displayLabel)
                    .font(.system(size: 12, weight: entry.picked == true ? .semibold : .regular))
                    .foregroundStyle(entry.picked == true ? .primary : .secondary)
                    .lineLimit(1)
            }
            .frame(width: compact ? 96 : 112, alignment: .leading)

            if let status {
                Text(status)
                    .font(.system(size: 11))
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            } else if let used = entry.pctUsed {
                QuotaBar(fraction: used / 100, color: Palette.pace(entry))
                    .frame(height: 5)

                Text("\(Int(used.rounded()))%")
                    .font(.system(size: 12, weight: .medium).monospacedDigit())
                    .frame(width: 36, alignment: .trailing)

                Text(detail)
                    .font(.system(size: 11))
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                    .frame(width: compact ? 100 : 150, alignment: .leading)
            }
        }
        .accessibilityElement(children: .combine)
        .help("\(entry.displayLabel) · \(status ?? detail)")
    }

    private var detail: String {
        var parts = [entry.paceLevel.label]
        if let reset = Format.duration(entry.resetsInSec) { parts.append(compact ? reset : "resets \(reset)") }
        return parts.joined(separator: " · ")
    }
}

struct QuotaBar: View {
    let fraction: Double
    let color: Color

    var body: some View {
        GeometryReader { geo in
            ZStack(alignment: .leading) {
                Capsule().fill(Color.primary.opacity(0.08))
                Capsule()
                    .fill(color.gradient)
                    .frame(width: max(4, geo.size.width * min(1, max(0, fraction))))
            }
        }
        .animation(.easeOut(duration: 0.25), value: fraction)
    }
}

/// `⌘E` style key hint.
struct Keycap: View {
    let keys: String
    let label: String

    var body: some View {
        HStack(spacing: 5) {
            Text(keys)
                .font(.system(size: 10.5, weight: .semibold, design: .rounded))
                .padding(.horizontal, 5)
                .padding(.vertical, 1.5)
                .background(RoundedRectangle(cornerRadius: 4).fill(Color.primary.opacity(0.08)))
                .overlay(RoundedRectangle(cornerRadius: 4).strokeBorder(Color.primary.opacity(0.08)))
            Text(label)
                .font(.system(size: 11))
        }
        .foregroundStyle(.secondary)
    }
}

/// Rounded pill used for Project / Worktree / Host chips.
struct ChipLabel: View {
    let systemImage: String
    let text: String
    var tint: Color? = nil
    var showsChevron = true

    var body: some View {
        HStack(spacing: 5) {
            Image(systemName: systemImage)
                .font(.system(size: 11, weight: .medium))
                .foregroundStyle(tint ?? .secondary)
            Text(text)
                .font(.system(size: 12, weight: .medium))
                .lineLimit(1)
            if showsChevron {
                Image(systemName: "chevron.down")
                    .font(.system(size: 8, weight: .bold))
                    .foregroundStyle(.tertiary)
            }
        }
        .padding(.horizontal, 9)
        .padding(.vertical, 4.5)
        .background(Capsule().fill(Color.primary.opacity(0.06)))
        .overlay(Capsule().strokeBorder(Color.primary.opacity(0.07)))
        .contentShape(Capsule())
    }
}

/// `Quick | Normal | Careful` pills.
struct StakesPicker: View {
    let selection: Stakes
    let onSelect: (Stakes) -> Void
    @Namespace private var namespace

    var body: some View {
        HStack(spacing: 2) {
            ForEach(Stakes.allCases) { stakes in
                Button { onSelect(stakes) } label: {
                    Text(stakes.label)
                        .font(.system(size: 12, weight: selection == stakes ? .semibold : .regular))
                        .foregroundStyle(selection == stakes ? .primary : .secondary)
                        .padding(.horizontal, 10)
                        .padding(.vertical, 4)
                        .background {
                            if selection == stakes {
                                Capsule()
                                    .fill(Color(nsColor: .controlBackgroundColor).opacity(0.9))
                                    .shadow(color: .black.opacity(0.12), radius: 1, y: 0.5)
                                    .matchedGeometryEffect(id: "pill", in: namespace)
                            }
                        }
                        .contentShape(Capsule())
                }
                .buttonStyle(.plain)
                .help("\(stakes.label) (⌘\(stakes.shortcutDigit))")
            }
        }
        .padding(2)
        .background(Capsule().fill(Color.primary.opacity(0.06)))
        .animation(.spring(response: 0.25, dampingFraction: 0.85), value: selection)
    }
}

extension HostID {
    var symbol: String {
        switch self {
        case .t3Code: return "terminal"
        case .omnigent: return "circle.hexagongrid"
        }
    }
}

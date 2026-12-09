import JevBarCore
import SwiftUI

/// One subscription window as a ring. The ring fills with percent used and takes
/// the pace color, so green means room to spare and orange or red means slow down.
struct QuotaGauge: View {
    enum Size {
        /// 44pt ring with the percent inside, label and reset time below. Menu bar popover.
        case regular
        /// 13pt ring followed by label and percent on one line. Command bar preview.
        case mini
    }

    let entry: QuotaEntry
    var size: Size = .regular

    var body: some View {
        switch size {
        case .regular: regular
        case .mini: mini
        }
    }

    private var status: String? { Format.quotaStatus(entry) }
    private var fraction: Double? { status == nil ? entry.pctUsed.map { min(1, max(0, $0 / 100)) } : nil }
    private var color: Color { Palette.pace(entry) }
    private var percentText: String { entry.pctUsed.map { "\(Int($0.rounded()))" } ?? "–" }
    private var isHot: Bool { entry.paceLevel == .hot || (entry.pctUsed ?? 0) >= 92 }

    private var regular: some View {
        VStack(spacing: 7) {
            ZStack {
                Ring(fraction: fraction, color: color, lineWidth: 4.5)
                if fraction != nil {
                    HStack(alignment: .firstTextBaseline, spacing: 0.5) {
                        Text(percentText).font(.system(size: 13, weight: .semibold, design: .rounded))
                        Text("%").font(.system(size: 8.5, weight: .semibold, design: .rounded)).foregroundStyle(.secondary)
                    }
                    .monospacedDigit()
                } else {
                    Text("–").font(.system(size: 13, weight: .medium, design: .rounded)).foregroundStyle(.tertiary)
                }
            }
            .frame(width: 44, height: 44)

            VStack(spacing: 1) {
                Text(entry.displayLabel)
                    .font(.system(size: 11.5, weight: .medium))
                    .lineLimit(1)
                Text(caption)
                    .font(.system(size: 10.5).monospacedDigit())
                    .foregroundStyle(isHot && status == nil ? AnyShapeStyle(color) : AnyShapeStyle(.tertiary))
                    .lineLimit(1)
            }
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(accessibilityText)
        .help(accessibilityText)
    }

    private var mini: some View {
        HStack(spacing: 6) {
            Ring(fraction: fraction, color: color, lineWidth: 2.5)
                .frame(width: 13, height: 13)
            Text(entry.displayLabel)
                .font(.system(size: 11.5, weight: entry.picked == true ? .semibold : .regular))
                .foregroundStyle(entry.picked == true ? .primary : .secondary)
                .lineLimit(1)
            Text(fraction == nil ? "–" : "\(percentText)%")
                .font(.system(size: 11.5).monospacedDigit())
                .foregroundStyle(.tertiary)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(accessibilityText)
        .help(accessibilityText)
    }

    /// `Resets 2h 10m`, `Hot · 1h`, or the status that replaced the reading.
    private var caption: String {
        if let status { return shortStatus(status) }
        let reset = Format.duration(entry.resetsInSec)
        if isHot { return ["Hot", reset].compactMap { $0 }.joined(separator: " · ") }
        return reset.map { "Resets \($0)" } ?? entry.paceLevel.label
    }

    private func shortStatus(_ status: String) -> String {
        switch status {
        case "Quota off": return "Off"
        case "Quota data is stale": return "Stale"
        case "Couldn’t read quota": return "Unreadable"
        default: return "Unknown"
        }
    }

    private var accessibilityText: String {
        if let status { return "\(entry.displayLabel): \(status)" }
        var parts = ["\(entry.displayLabel): \(percentText)% used", entry.paceLevel.label]
        if let reset = Format.duration(entry.resetsInSec) { parts.append("resets in \(reset)") }
        return parts.joined(separator: ", ")
    }
}

/// Track plus progress arc starting at 12 o'clock. A nil fraction draws only the track, dashed.
private struct Ring: View {
    let fraction: Double?
    let color: Color
    let lineWidth: CGFloat

    var body: some View {
        ZStack {
            Circle()
                .stroke(Color.primary.opacity(0.09),
                        style: StrokeStyle(lineWidth: lineWidth, dash: fraction == nil ? [2, 3] : []))
            if let fraction {
                Circle()
                    .trim(from: 0, to: max(0.015, fraction))
                    .stroke(color.gradient, style: StrokeStyle(lineWidth: lineWidth, lineCap: .round))
                    .rotationEffect(.degrees(-90))
            }
        }
        .padding(lineWidth / 2)
        .animation(.easeOut(duration: 0.35), value: fraction)
    }
}

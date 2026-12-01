import SwiftUI

/// Before a session, the session in cards (design-system §6.61): a line that
/// says where it sits and when it was last done, how its exercises stand
/// against last time, then one card a part of the session — what opens it,
/// each block of the main work, what closes it — swiped sideways under a
/// header that says which part this is. A movement the briefing follows shows
/// today's numbers, every earlier time as a strip, and which way today goes;
/// its history is one tap away. The document is the server's
/// (`SessionBriefing`); this only lays it out. Used before the start in the
/// workout player and in the detail of a session that is not done.
struct SessionBriefView: View {
    @ObservedObject var loader: SessionBriefingLoader
    var tint: Color = AppColor.accent
    /// Opens an earlier session to confirm it, from a movement's history.
    var onOpenSession: ((String) -> Void)? = nil
    /// Shows a movement's history. A caller that is itself a sheet pushes it
    /// (§6.48: never a sheet on a sheet); without it the brief presents the
    /// history as its own sheet.
    var onShowHistory: ((SessionBriefing.Row) -> Void)? = nil
    let retry: () async -> Void

    @State private var shown: SessionBriefing.Row?
    @State private var page = 0
    @State private var opened: [String] = []

    var body: some View {
        VStack(alignment: .leading, spacing: AppMetrics.gapMedium) {
            if let briefing = loader.briefing {
                let cards = briefing.cards
                if let session = briefing.session { BriefSummary(session: session) }
                if !cards.isEmpty {
                    let pages = 0...(cards.count - 1)
                    if cards.count > 1 {
                        BriefPartsBar(cards: cards, selection: page, tint: tint)
                        AppPagerHeader(pages: pages, selection: $page, unit: "part") {
                            Text(SessionBriefing.pageTitle(cards, page))
                                .font(.caption.weight(.semibold)).textCase(.uppercase)
                                .foregroundStyle(.secondary)
                                .frame(maxWidth: .infinity, alignment: .center)
                        }
                    }
                    AppPager(pages: pages, selection: $page, inset: 0, fitsPage: true) { index in
                        BriefPartCard(card: cards[index], tint: tint, open: show)
                    }
                    .task(id: cards.map(\.id)) { settle(cards) }
                }
            } else if loader.isLoading {
                BriefPartCard.placeholder
                    .redacted(reason: .placeholder)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel("Reading your earlier sessions")
            } else if let error = loader.error {
                AppErrorBanner(message: error, retry: retry)
            }
        }
        .sheet(item: $shown) { row in
            BriefingHistorySheet(row: row, tint: tint,
                                 pending: Set(loader.briefing?.pending.map(\.sessionKey) ?? []),
                                 onOpenSession: onOpenSession.map { open in
                                     { key in shown = nil; open(key) }
                                 })
        }
    }

    private func show(_ row: SessionBriefing.Row) {
        if let onShowHistory { onShowHistory(row) } else { shown = row }
    }

    /// Opens on the first card of the main work, once per session shown.
    private func settle(_ cards: [SessionBriefing.Card]) {
        let ids = cards.map(\.id)
        guard ids != opened else { return }
        opened = ids
        page = min(max(0, WorkoutPlayerDebug.briefPage ?? SessionBriefing.firstMain(cards)), cards.count - 1)
        let rows = cards.flatMap { $0.movements.compactMap(\.row) }
        if let index = WorkoutPlayerDebug.briefingSheet, rows.indices.contains(index) { show(rows[index]) }
    }
}

// MARK: - The line above the cards

/// Where the session sits and when it was last done, then how many of its
/// exercises go up, stay or go down against their last time — a symbol and a
/// count each, the server's sentence for VoiceOver.
private struct BriefSummary: View {
    let session: SessionBriefing.Session

    var body: some View {
        let facts = [session.weekText, session.isDeload ? "Deload" : nil, session.last?.text]
            .compactMap { $0 }.filter { !$0.isEmpty }
        VStack(alignment: .leading, spacing: AppMetrics.gapSmall) {
            if !facts.isEmpty {
                Text(facts.joined(separator: " · "))
                    .font(.footnote).monospacedDigit().foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if let summary = session.summary {
                HStack(spacing: AppMetrics.gapMedium) {
                    ForEach(SessionBriefing.Direction.allCases, id: \.self) { direction in
                        if let count = summary.counts[direction] {
                            HStack(spacing: AppMetrics.gapTight) {
                                Image(systemName: direction.symbol).font(.footnote.weight(.semibold))
                                Text("\(count) \(direction.word)").font(.subheadline.weight(.medium)).monospacedDigit()
                            }
                        }
                    }
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("Against last time: \(summary.text)")
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        // The cards reach the row's edges; words alone need a margin.
        .padding(.horizontal, AppMetrics.gapSmall)
    }
}

// MARK: - The parts, as a bar

/// One segment a card: the session's shape at a glance — what opens and closes
/// it thin, the main work thick — with the card on show in the session's
/// colour. Drawn only; the header under it is the control.
private struct BriefPartsBar: View {
    let cards: [SessionBriefing.Card]
    let selection: Int
    let tint: Color

    var body: some View {
        HStack(alignment: .center, spacing: AppMetrics.gapTight) {
            ForEach(Array(cards.enumerated()), id: \.element.id) { index, card in
                Capsule()
                    .fill(index == selection ? AnyShapeStyle(tint) : AnyShapeStyle(.fill.secondary))
                    .frame(height: card.isMain ? 8 : 4)
                    .frame(maxWidth: .infinity)
            }
        }
        .frame(height: 8)
        .animation(AppAnimation.springSnappy, value: selection)
        .accessibilityHidden(true)
    }
}

// MARK: - One part

/// A part of the session: its shape and headline, then its movements. A
/// movement the briefing follows is a button — name, today's numbers, the
/// strip, the change — that opens its history; any other is its name.
struct BriefPartCard: View {
    let card: SessionBriefing.Card
    let tint: Color
    let open: (SessionBriefing.Row) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: AppMetrics.gapMedium) {
            if let headline = card.headline, !headline.isEmpty {
                Label {
                    Text(headline).font(.subheadline.weight(.semibold)).monospacedDigit()
                } icon: {
                    Image(systemName: SessionBlocksView<EmptyView>.symbol(card.shape))
                        .foregroundStyle(card.isMain ? tint : .secondary)
                }
                .accessibilityAddTraits(.isHeader)
            }
            ForEach(Array(card.movements.enumerated()), id: \.element.id) { index, movement in
                if index > 0, movement.row != nil || card.movements[index - 1].row != nil { Divider() }
                if let row = movement.row {
                    FollowedMovement(name: movement.name, row: row, tint: tint) { open(row) }
                } else {
                    AppAdaptiveStack(alignment: .firstTextBaseline, spacing: AppMetrics.gapSmall) {
                        Text(movement.name).font(.subheadline)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        if let count = movement.count, !count.isEmpty {
                            Text(count).font(.subheadline).monospacedDigit().foregroundStyle(.secondary)
                        }
                    }
                    .accessibilityElement(children: .combine)
                }
            }
            if let foot = card.foot {
                Label(foot, systemImage: "arrow.turn.left.up").font(.caption).foregroundStyle(.secondary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .appCard()
    }

    /// The card's shape while the briefing loads.
    static var placeholder: some View {
        VStack(alignment: .leading, spacing: AppMetrics.gapMedium) {
            Text("Every minute for ten").font(.subheadline.weight(.semibold))
            HStack { Text("A movement's name").font(.subheadline.weight(.semibold)); Spacer(); Text("10 × 12").font(.headline) }
            Text("Last time and what it was").font(.caption)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .appCard()
    }

    private struct FollowedMovement: View {
        let name: String
        let row: SessionBriefing.Row
        let tint: Color
        let open: () -> Void

        var body: some View {
            Button(action: open) {
                VStack(alignment: .leading, spacing: AppMetrics.gapSmall) {
                    AppAdaptiveStack(alignment: .firstTextBaseline, spacing: AppMetrics.gapSmall) {
                        Text(name).font(.subheadline.weight(.semibold))
                            .multilineTextAlignment(.leading)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        Text(row.todayText).font(.headline).monospacedDigit()
                            .multilineTextAlignment(.trailing)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    HStack(alignment: .center, spacing: AppMetrics.gapSmall) {
                        BriefingStrip(row: row, tint: tint)
                        if let change = row.change, let direction = change.direction, let text = change.text {
                            BriefChangeChip(direction: direction, text: text)
                        } else {
                            Text(row.caption).font(.caption).monospacedDigit().foregroundStyle(.secondary).fixedSize()
                        }
                        Image(systemName: "chevron.right").font(.caption.weight(.semibold))
                            .foregroundStyle(.tertiary)
                    }
                    if let line = row.change?.againstLine {
                        HStack(alignment: .firstTextBaseline, spacing: AppMetrics.gapTight) {
                            if let status = row.change?.againstStatus {
                                Image(systemName: status.symbol).foregroundStyle(status.color)
                            }
                            Text(line).monospacedDigit().foregroundStyle(.secondary)
                                .multilineTextAlignment(.leading)
                                .fixedSize(horizontal: false, vertical: true)
                            if row.item.exercises.count <= 1, row.item.cycleStep != nil, row.change?.direction != nil {
                                Spacer(minLength: AppMetrics.gapSmall)
                                Text(row.caption).monospacedDigit().foregroundStyle(.tertiary).fixedSize()
                            }
                        }
                        .font(.caption)
                    }
                    if let suggestion = row.suggestion, suggestion.kind == "confirm_pending" {
                        // The one sentence that changes what to do first; the
                        // others are the history's, where there is room to read.
                        Text(suggestion.text).font(.footnote).foregroundStyle(AppColor.warning)
                            .multilineTextAlignment(.leading)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(row.accessibilityLabel)
            .accessibilityHint("Shows every earlier session")
        }
    }
}

/// Today against the last time: a symbol and a few words. The direction is
/// said by the symbol and the words, never by a colour — more is not better.
struct BriefChangeChip: View {
    let direction: SessionBriefing.Direction
    let text: String

    var body: some View {
        HStack(spacing: AppMetrics.gapTight) {
            Image(systemName: direction.symbol)
            Text(text).monospacedDigit()
        }
            .font(.caption.weight(.semibold))
            .padding(.horizontal, AppMetrics.gapSmall)
            .padding(.vertical, AppMetrics.gapTight)
            .background(.fill.tertiary, in: Capsule())
            .fixedSize()
    }
}

// MARK: - The strip

/// Every earlier time as one mark, oldest first, then today's as the plan in
/// the modality colour: height is the row's number, colour how it went.
/// Missed and unconfirmed are outlined — the shape differs with the colour —
/// and a deload is ghosted. A run longer than the strip shows its newest.
struct BriefingStrip: View {
    let row: SessionBriefing.Row
    let tint: Color

    static let height: CGFloat = 24
    private static let gap: CGFloat = 2
    private static let todayGap: CGFloat = 6
    private static let markWidth: ClosedRange<CGFloat> = 3...10

    var body: some View {
        GeometryReader { geo in
            let room = geo.size.width - Self.markWidth.lowerBound - Self.todayGap
            let places = max(0, Int((room + Self.gap) / (Self.markWidth.lowerBound + Self.gap)))
            let marks = row.marks(fitting: places)
            let values = marks.compactMap(\.value) + (row.todayValue.map { [$0] } ?? [])
            let width = min(Self.markWidth.upperBound, max(Self.markWidth.lowerBound,
                (room - Self.gap * CGFloat(max(0, marks.count - 1))) / CGFloat(max(1, marks.count))))
            HStack(alignment: .bottom, spacing: Self.gap) {
                ForEach(Array(marks.enumerated()), id: \.offset) { _, mark in
                    MarkShape(outlined: mark.status == .missed || mark.status == .unconfirmed,
                              color: mark.status.color.opacity(mark.isDeload ? AppColor.Opacity.ghost : 1))
                        .frame(width: width, height: Self.height * SessionBriefing.markHeight(mark.value, in: values))
                }
                MarkShape(outlined: false, color: tint)
                    .frame(width: width, height: Self.height * SessionBriefing.markHeight(row.todayValue, in: values))
                    .padding(.leading, Self.todayGap - Self.gap)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottomLeading)
        }
        .frame(height: Self.height)
        .accessibilityHidden(true)
    }

    private struct MarkShape: View {
        let outlined: Bool
        let color: Color

        var body: some View {
            let shape = RoundedRectangle(cornerRadius: 1.5, style: .continuous)
            if outlined { shape.strokeBorder(color, lineWidth: 1) } else { shape.fill(color) }
        }
    }
}

extension SessionBriefing.Status {
    /// Clean and made are done; missed, unconfirmed and merely logged each
    /// have their own (the symbol and the strip's outline are the twin).
    var color: Color {
        switch self {
        case .clean, .made: return AppColor.complete
        case .missed: return AppColor.destructive
        case .unconfirmed: return AppColor.warning
        case .logged: return .secondary
        }
    }
}

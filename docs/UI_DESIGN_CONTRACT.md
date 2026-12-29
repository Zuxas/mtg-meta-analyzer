# UI Design Contract

*Canonical reference for the systematic UI revamp. Created 2026-12-28.
Claude + Tom (ChatGPT) reviewed and agreed; verdict: architecture approved,
amendments folded in. Supersedes the ui-revamp-skeleton.md draft.*

## Principle: propagate the system, not a new look

The app already has a complete design system — `gui/theme.py` (tokens, styles,
`empty_state_label`, winrate palette) and `gui/widgets/kit.py` (StatCard,
KpiStrip, WinRateBar, RecordPill, SegmentedControl, toasts). The "AI-slop" look
is **adoption failure**, not missing design direction: ~13 tabs ignore the kit
and hand-roll raw widgets and blank voids.

**One visual language, multiple page archetypes.** The goal is not every tab
looking identical — it's every tab feeling designed by the same person for the
same product. A consistent app can have different page layouts; forcing Deck
Analyzer into Charts' structure would make it *worse*.

## Reference implementations — read before rebuilding a tab

`gui/tabs/dashboard.py` · `gui/widgets/matchup_spread_card.py` ·
`gui/tabs/settings.py`. These already do it right.

## Page archetypes (pick the structure that fits the page's job)

| Archetype | Structure |
|---|---|
| Analytics | header → filters → KPIs → charts/tables |
| Search / H2H | search controls → results → contextual detail |
| Simulator / Optimizer | configuration → run action → results |
| Tournament Prep | event config → strategic recommendations → supporting analysis |
| Card / Deck Browser | search + filters → master-detail |
| AI / Knowledge Base | query/conversation → response → sources |
| Settings | grouped preferences |

Every archetype shares the visual language (tokens, kit components, one
`h1_style()` title top-left) — only the content hierarchy differs.

## Page state contract (the happy path is not enough)

Standardize these states; cover the ones that **apply** to the page:

| State | Presentation |
|---|---|
| Awaiting input | explain what the user must do to begin |
| Loading | show progress without collapsing the layout |
| Results | normal content |
| No results | query completed, found nothing — say so |
| Error | explain the failure, offer retry where sensible |
| Stale | keep existing results, flag that inputs/data changed |

**Awaiting-input ≠ no-results.** This distinction is the real fix for the empty
voids on Predictions, Search/H2H, Simulate, and Event Optimizer — they aren't
"empty," they're waiting for the user to act, and must say so.

## Conventions

- **Primary actions:** page-wide actions right-aligned in the header; actions
  that run a query/calc sit next to their inputs.
- **KPIs earn their place:** never add a StatCard just because there's room —
  every KPI must inform a decision.
- **Table density:** consistent row height, padding, header treatment,
  selection, hover, sort indicators.
- **Numeric formatting:** consistent % precision, right-aligned numeric columns,
  one representation for unavailable data.
- **Win rates:** the existing `theme.winrate_*` semantic palette everywhere,
  consistent thresholds.
- **Filters:** consistent ordering, placement, reset behavior, keyboard access.
- **Charts:** consistent legends, axis formatting, typography, tooltips, and
  background — not just toolbar styling.
- **Progressive disclosure:** advanced config behind expandable sections.

## Hard rules

1. **No hardcoded spacing/typography/sizing where a token exists** (`theme.FONT_*`,
   `SPACE_*`, `RADIUS_*`).
2. **One brand accent** (`ACCENT`) + **separate semantic colors** for outcomes
   (win/loss) and status (ok/warn/err). Semantic ≠ accent.
3. **SegmentedControl only for short, mutually-exclusive, stable options when
   space permits.** A 5-option selector with long archetype names stays a combo
   box — don't trade usability for component uniformity.
4. **No duplicate components** when `kit.py` already has an equivalent. Add to
   `kit.py` once; never inline a second copy.
5. **Behavior, queries, and calculations are untouched.** This is layout +
   styling + state handling only.

## Component mapping

| Slop today | Use instead |
|---|---|
| hand-built "label: big number" | `StatCard` / `KpiStrip` (if it aids a decision) |
| blank table / void on first load | state contract: `empty_state_label(title, hint)` for awaiting-input / no-results |
| raw `font-size`/`margin`/radius literals | `theme` tokens |
| win% as plain colored text | `WinRateBar` |
| "5-2" typed inline | `RecordPill` |
| inline `QTableWidget::item { background }` (silently kills `setBackground`) | a `QStyledItemDelegate` painting `BackgroundRole` |
| stock matplotlib toolbar (~49px) | objectName `mplNavToolbar` + `CHART_TOOLBAR_*`, or hide if not zoomed |
| ad-hoc `QMessageBox.information` for "saved"/"done" | `kit.toast_info()` |
| `QComboBox` of short stable options, space permitting | `SegmentedControl` (NOT for long archetype lists) |

## Behavioral-regression watch list (PyQt6 — cosmetic changes that aren't)

Replacing or relaying a widget can change behavior with no SQL touched. Per tab,
verify:

- Signals not firing twice after widget replacement.
- Default filter selections unchanged.
- Sorting, selection, scroll position preserved.
- No queries firing during init that didn't before.
- Keyboard shortcuts and tab order intact.
- No worker signals referencing deleted widgets.
- Stylesheet inheritance not overriding delegate rendering.
- Persistent UI state still restoring.
- No content clipped at min window size / higher display scaling.
- No new expensive chart redraws or table repopulation.

A `QComboBox` → `SegmentedControl` swap is **not** inherently cosmetic — its
value/event semantics must stay equivalent.

## Definition of done (per tab)

- [ ] Existing tokens/components reused; no duplicate primitives added.
- [ ] Awaiting-input, loading, no-results, error states covered where applicable.
- [ ] Identical results for identical inputs, before vs after.
- [ ] Default filters and saved preferences preserved.
- [ ] Signal connections and query-execution counts verified.
- [ ] Sorting, selection, keyboard navigation preserved.
- [ ] Screenshots verified at normal and minimum window size.
- [ ] Spot-checked at 125%/150% display scaling (pilots; others only if the app runs at non-100% scaling).
- [ ] No unintended changes to analytics/queries/calculations.
- [ ] Existing test suite passes.

## Implementation order (small PRs — max 2–3 tabs each)

Ordered by an RCQ-prep workflow, pilots first:

| Phase | Tabs | Purpose |
|---|---|---|
| Pilot 1 | Predictions | validate the analytics archetype (states, KPIs, filters, charts, tables) |
| Pilot 2 | Search / H2H | validate an input-first archetype (interaction + results handling) |
| 2 | Simulate, Event Optimizer | config + execution archetype |
| 3 | Tournament Prep, Breaker Math, Scout | competitive tournament workflow |
| 4 | Charts, Deck Analyzer, Card Browser | data exploration + master-detail |
| 5 | Ask Claude, Set Analysis, Knowledge Base | secondary research tools |

Two structurally different pilots (Predictions = analytics, Search/H2H =
input-first) land and get reviewed before scaling. No single mega-refactor.

## Enforcement (so it doesn't rot back in six months)

- This file is the canonical reference; link it in UI PRs.
- A UI PR checklist = the Definition of Done above.
- Targeted anti-pattern checks (extend the existing style-debt ratchet): flag new
  raw px/font-size literals and inline `QTableWidget::item` background overrides.
- Prohibit duplicate components when `kit.py` has an equivalent.
- **No universal `BasePage` class** with mandatory header/KPI/filter/content
  slots — prefer composable shared components over rigid inheritance, so a page
  with legitimate differences isn't fighting the framework.

## Deferred (separate later PR)

Nav/IA regrouping (METAGAME / COMPETITIVE TOOLS / DECKS & CARDS / RESEARCH).
13+ flat tabs is a discoverability question, but it's orthogonal to page
coherence — do it after the pages are consistent, on its own.

## Status

Contract AGREED (Claude + Tom, 2026-12-28). Pilot 1 (Predictions) next.
Tom's review was based on the described implementation, not a fresh code
inspection — treat the per-tab behavioral checklist as the backstop.

# CLAUDE.md — MTG Meta Analyzer

Last updated: 2026-12-30. **Session history lives in `docs/CHANGELOG.md`** (newest first), not here: this file holds the current state only, so it stays small enough to load every session (#66). Add a dated entry there for each change; edit this file only when the current state it describes changes.

> **Cross-project context:** This project is part of a local multi-repo
> ecosystem alongside mtg-sim and My-Website. Sibling clones at
> `../mtg-sim/` and `../My-Website/` if you want the full picture.

---

**Goal and order of work: `GOAL.md`. Progress log: `docs/PROGRESS.md`. Read both first.**

---

## NON-NEGOTIABLE RULES

1. **ALWAYS add a dated entry to `docs/CHANGELOG.md`, and update NEXT_STEPS.md and ROADMAP.md, before every commit.** Edit CLAUDE.md itself only when the current state it describes changes (a new file, a changed design, a new rule) -- never append history here.
2. **ALWAYS `git push` after every commit**
3. **ALWAYS run `--counts` or verify output after any scrape**
4. **Documentation must reflect actual current state, not planned state**

---

## 1. OVERVIEW

**Project:** Automated competitive MTG tournament data analysis tool.
**Goal:** Give Team Resolve a competitive edge for Pro Tour qualification — surface meta trends, identify rising archetypes, evaluate decklists against historical performance.
**GitHub:** https://github.com/Zuxas/mtg-meta-analyzer (public)

**User:** Jermey Wallace (Zuxas), team captain of Team Resolve.
5x RC qualifier. Current format focus: Modern.
Goal: Pro Tour qualification via RC conversion.

**Workspace:**

| Project | Relative path | Purpose |
|---|---|---|
| MTG Meta Analyzer | `./` (this repo) | Tournament data, meta analysis, GUI |
| Team Resolve | `../Team Resolve/` (private, local only) | Sideboard guides, gauntlet, RC prep |
| Road to Pro Tour | `../My-Website/` (private, local only) | Public-facing website source |

**Team Resolve workflow integration:**
- Dashboard meta share → gauntlet archetype selection
- Field Optimizer → best deck vs expected RC field
- Matchup matrix → sideboard guide builds in `Team Resolve/guides/`
- Sideboard guides synced from Skill Issue Magic sheet
- Event Optimizer binomial top-cut probability → RC entry decisions

---

## 2. ENVIRONMENT & SETUP

- **OS:** Windows 11, VS Code, Python 3.13
- **Shell:** cmd (Command Prompt) — set in .vscode/settings.json (avoids path space issues)
- **Project root:** the directory containing this CLAUDE.md
- **User context:** Limited coding experience; AI assistants are primary dev support

### Python interpreter layout (Windows)
Two Python **3.13** installs coexist: all-users `C:\Program Files\Python313` (what bare `python`/`pythonw` and the `.bat` launchers resolve to via machine PATH) and a per-user one under `%LOCALAPPDATA%\Programs\Python\Python313` (the `py` launcher default). Because both are 3.13 they **share** the user-site dir `%APPDATA%\Python\Python313\site-packages`, which is on the import path of both and is user-writable.

**Reinstall deps without admin** (the Program Files `site-packages` needs elevation; the shared user-site does not):
```bat
python -m ensurepip --user --upgrade
python -m pip install --user --no-warn-script-location -r requirements.txt PyQt6
```
`PyQt6` is **not** pinned in `requirements.txt` (only `qtawesome`/`matplotlib`) — install it explicitly. Bare `pip` won't be on PATH (scripts land in the user-site `Scripts` dir); use `python -m pip`. Verify with `python -m pytest -q` (baseline 355 green as of 2026-06-18). On 2026-06-18 the deps had been wiped (cause unidentified, correlated with a restart) and were restored exactly this way.

### First-Run Setup
1. `fill_database.bat` — builds local DB from scratch
2. Setup wizard on first GUI launch: format selection → Scryfall download → backfill → 50-event unlock
3. First-run UAC dialog (`gui/first_run_setup.py`) → registers 3 Task Scheduler tasks (one-time, never re-shown)

### User Preferences
`data/preferences.json` (gitignored) — format selection, date window, auto-update, API key.
Setup wizard page 0 saves formats immediately. `fill_database.py` and `scripts/run_fill_from_prefs.py` read at runtime.

### Automated Tasks
| Task | Script | Time |
|---|---|---|
| MTG-Meta-Analyzer-Background-6AM | `background_fill.bat` → `scripts/run_fill_from_prefs.py` | 6 AM daily |
| MTG-Meta-Analyzer-Daily | `run_daily.bat` | 5 PM daily |
| MTG-Meta-Analyzer-Scryfall-Weekly | `run_scryfall_weekly.bat` | Sunday midnight |

**Checkout guard (#67):** all three scheduled `.bat`s run `scripts/checkout_guard.py` first. It logs `[checkout] branch=... commit=...` and refuses (exit 2) unless HEAD is verifiably `main`; override with `MTG_ALLOW_NON_MAIN=1`. Keep the scheduled checkout on `main`; do feature work in worktrees. `.gitattributes` pins `*.bat` to CRLF (cmd.exe misparses LF launchers).

**Per-source throttling** (inside `scripts/run_fill_from_prefs.py`):
- **MTGDecks: AUTO-PULL DISABLED** (2026-06-04) — the M/W/F throttle was replaced with a hard skip per user request. Task Scheduler still fires the pipeline daily; the MTGDecks block prints `MTGDecks SKIPPED (auto-pull disabled)` and moves on. Manual escape hatches preserved: `fill_database.bat` (full rebuild), Settings tab refresh button, Matchup Data tab "scrape" action. To re-enable, restore `MTGDECKS_DAYS = (0, 2, 4)` and the surrounding `if today_dow in MTGDECKS_DAYS:` gate.

---

## 3. DATABASE

### Schema
- **Active:** `data/mtg_meta.db` — events within retention window (gitignored)
- **Archive:** `data/mtg_archive.db` — older data (moved, never deleted)
- **Tables:** events, decks, cards, deck_cards, card_data, matches, predictions, guides, bookmarks, saved_decks, saved_sb_plans, matchup_matrix, matchup_notes, match_log, deck_variants, untapped_decklists (per-player canonical decklist from local replay corpus), match_log_sb_plans (per-match SB plan extracted from MTGA Player.log SubmitDeckReq events), match_log_games (per-game stats: life endpoints, mull-to, turn count), rank_snapshots (MTGA constructed/limited rank time series)
- **card_data:** keyed by card name (TEXT PK) — works across both DBs. Populated by `python -m scrapers.scryfall`
- **Use** `get_combined_connection()` to query across both DBs

### Retention Policy
- All formats: 3-year rolling window (1095 days)
- Standard + Foundations (FDN): 5-year window
- Archive-based: old data → `mtg_archive.db`, never deleted
- Configurable per-format in `config.ini`

### Primary Format
Standard is primary. Pioneer, Modern, Legacy, and Pauper actively scraped.

---

## 4. DATA COLLECTION

### Scrapers
- **MTGTop8** (`scrapers/mtgtop8.py`) — events, decklists (main + sideboard), player names
- **MTGO Challenges** (`scrapers/challenges.py`) — Challenge-specific scraper
- **MTGDecks.net** (`scrapers/mtgdecks.py`) — uses `cloudscraper` for Cloudflare bypass; Arena export format
- **Historical backfill** (`scrapers/backfill.py`) — pages backwards year-by-year
- **Scryfall** (`scrapers/scryfall.py`) — 3-tier lookup: SQLite → local bulk JSON → live API. Weekly auto-refresh
- **MTGMelee** (`scrapers/mtgmelee_scraper.py`) — real match W/L from melee.gg (not mtgmelee.com)
- **Matchup scraper** (`scrapers/matchup_scraper.py`) — MTGDecks.net `/winrates` table
- **Mythic Spoiler** (`scrapers/mythicspoiler_scraper.py`) — set card lists + Scryfall enrichment
- **Guides** (`scrapers/guides.py`) — Skill Issue Magic Google Sheet → guides table Synced weekly (Monday) by `scripts/run_fill_from_prefs.py` as a best-effort step (#69); also from the Knowledge Base button.
- **Untapped.gg pipeline** (`scrapers/untapped_*.py`) — mythic ladder, archetype/matchup matrices, replays, sideboard plans. Public endpoints unauthenticated; premium per-archetype data needs `data/untapped/untapped_cookies.txt`. See `scrapers/UNTAPPED_README.md`. Throttled to M/W/F.
- **Player handles** (`scrapers/player_handles.py`) — Twitter/X handle discovery + tweet fetching for top finishers

### MTGMelee Endpoints (verified 2026-03-25)
- Tournament list: `POST https://melee.gg/Tournament/TournamentSearch`
- Pairings: `GET /Tournament/View/{tid}` → parse round buttons → `POST /Match/GetRoundMatches/{roundId}`
- Match JSON: `Competitors[i].Team.Players[0].DisplayName`, `Competitors[i].Decklists[0].DecklistName`, `Competitors[i].GameWins`
- Swagger API (`/swagger/ui/index`) requires staff auth — not usable

### Paper vs online
`analysis/win_rates.py::_ONLINE_SQL`: an event is online when `event_type` starts with `mtgo`, or `event_type` is empty and the event name contains "MTGO" / "Magic Online" (most recent events have no `event_type`). `set_event_scope("paper" | "online" | None)` is one process-wide switch set by the Dashboard's All events / Paper / Online control; every query that names no `event_type` follows it.

### Archetype Normalization (`analysis/archetypes.py`)
Three-layer system: (1) `pre_normalize()` for spacing/WUBRG codes, (2) 250+ ALIASES, (3) optional fuzzy match.
Card-based dedup: `find_card_based_duplicates()` finds similar-named archetypes with ≥67% card overlap.

---

## 5. ANALYSIS ENGINES

| Module | Purpose |
|---|---|
| `analysis/win_rates.py` | Meta standings, weekly trend, H2H, matchup matrix, field optimizer, real match WR |
| `analysis/deck_analysis.py` | Average deck calculator, deck comparison |
| `analysis/predictions.py` | Auto-generated predictions, validation, accuracy tracking |
| `analysis/blunders.py` | Deck scoring: land count, curve, color consistency, interaction (Major/Moderate/Minor) |
| `analysis/chapin.py` | 6-principle evaluation: Threats/Answers/Consistency/Velocity/Mana/Clock (0-10 each) |
| `analysis/card_text.py` | Shared oracle-text predicates — `is_damage_removal` (used by blunders / chapin / deck_roles / archetype_detail, and via that by slot_analysis) |
| `analysis/sideboard_guides.py` | Guide parsing (regex IN/OUT), post-board WR model, flip detection |
| `analysis/tournament.py` | Event equity, standings, ID recommendation, EVENT_PRESETS, x-loss cutoff. Since 2026-11-30 (#74): `rcq_equity` uses real head-to-head results first (`get_real_matchup_winrates`, shrunk toward 50% by `REAL_PRIOR = 20` pseudo-matches; each row carries `wr_source` `real`/`estimate` + `wr_n`, exact canonical-name lookup) and falls back to the strength ratio only with no matches; `cut_threshold(rounds, players, top_cut)` derives the record from the player count for 9+ rounds (8 and fewer unchanged). `tests/test_event_optimizer_math.py` |
| `analysis/tournament.py` (ban + venue helpers) | `newest_ban` / `ban_evidence` / `mostly_pre_ban` / `ban_evidence_text`: how many of a deck's matches are since the format's newest ban (see "After a ban" in section 9). `ban_venue_shares` / `venue_window` / `lead_with_paper` / `field_line`: paper vs online share of posted lists since the ban, or over the last 28 days when the ban is more than 90 days old; prep screens lead with PAPER when the app is on "All events" and there are 300+ paper lists. `event_spread` / `paper_event_spread`: how many separate events a deck's lists come from. `sample_shape`: lists per event, depth of placings. `ban_share_shift` / `ban_week_shift`: share before vs since the ban, and the last 7 days. `matchup_verdict` / `matchup_edge`: Favored / Unfavored only when the 95% range clears 50% |
| `analysis/variants.py` | Builds of one archetype from registered lists, no clustering library: `list_distance` (maindeck card replacements), `group_variants` (most central real list + every list within 5 cards, repeat; a build needs 5 lists and 10% of the sample; max 3), `distinguishing_cards`, `archetype_lists`, `complete`. A build is always a list someone registered, never an average |
| `analysis/gauntlet.py` | The testing gauntlet: field shares over a window, one test list per archetype, weights, snapshot file (schema `mtg-meta-analyzer/gauntlet@1`, read by mtg-sim's `gauntlet_snapshot.py`). `central_deck` = the list at the centre of the archetype's main build (paper build first) with `paper_cover` [paper lists within 5 cards, paper lists] and `paper_alt` (the paper list adding the most uncovered paper lists, with `together`); `representative_deck` (newest list) is the fallback under 5 lists alike |
| `analysis/meta_scoring.py` | Prep priority (0-100), status labels (Pillar/Trap/Underplayed/**Established**/Fringe — `_ESTABLISHED` is the high-share/ordinary-WR cell added 2026-09-22; the word is a one-line rename) |
| `analysis/ratings.py` | Glicko-2 power ratings, weekly periods, 260k+ matches, 120s TTL cache |
| `analysis/equilibrium.py` | Nash LP solver, replicator dynamics, RPS cycle detection, Monte Carlo sim |
| `analysis/card_embeddings.py` | 768-dim ModernBERT vectors for 32k cards (HuggingFace parquet) |
| `analysis/cooccurrence_embeddings.py` | Card2Vec — Word2Vec trained on local decklists |
| `analysis/knn_classifier.py` | KNN archetype classifier using deck embeddings |
| `analysis/ml_status.py` | Which optional ML features can run (`python -m analysis.ml_status`). pyarrow / gensim / scikit-learn live in `requirements-ml.txt`; without them `card_embeddings.is_available()`, `load_knn` and `load_card2vec` report unavailable instead of raising, and the pipeline log prints an `[ml]` line (#72, 2026-11-30). `knn_classifier.classify_deck` prints one `[ml] KNN classifier unavailable: <reason>` per process; `load_knn` refuses a pickle from another scikit-learn major version and names an untrained format; `card_embeddings.unavailable_reason()` (single guarded stat, pyarrow import, schema check + 8-row decode, cached per file version; never raises) is the readiness check behind `is_available()` and the Settings label; the full load is atomic, cached per file version, and a failed load makes readiness report it (2026-12-06) |
| `analysis/label_crosswalk.py` | Read-only measurement of the gap between the `decks` and `matches` archetype vocabularies (`python -m analysis.label_crosswalk --format modern --since 2026-06-01`). `CROSSWALK` = per-format map of owner-approved pairs (Modern only so far), applied by `apply_crosswalk()` in `get_meta_standings` and `get_real_matchup_winrates` and by `field_label()` in `rcq_equity`. Since 2026-12-29 `decks.archetype` also stores the crosswalk name (`upsert_deck` at write; history via `scripts/repair_labels.py --crosswalk`, which skips decks unlike the target's list); `matches` rows are renamed at read time only. Modern/Standard/Pioneer tables were extended that day by card-vector cosine. Source of the pairs: `docs/reports/2026-11-30-label-crosswalk.md` (#70 part 2) |
| `analysis/card_knn.py` | Archetype from the 5 nearest *clean* labeled decks by tf-idf card overlap (unanimous, mean similarity >= 0.8, colors must fit). `plays()` = the color rule, `recolored()` = swap a wrong color word. Used by `scripts/repair_labels.py` (relabels only unlabeled / color-wrong decks; dry run default; manifests in `data/label_repairs/`) and `scripts/audit_label_colors.py`. The embedding `knn_classifier` is NOT trusted to write labels (2026-12-29) |
| `analysis/nbac_classifier.py` | NBAC API wrapper (Videre Project Naive Bayes archetype classifier) |
| `analysis/deck_ev.py` | Single-deck field-weighted EV: paper WR + Untapped Bo3 + SB difficulty bumps |
| `analysis/mulligan_study.py` | Monte Carlo mulligan simulator (1000+ hands) reusing primer-rule evaluator |
| `analysis/scout.py` | Pre-event pilot intel: top-cut finishers by archetype + handle resolution |
| `db/untapped_queries.py` | Untapped Bo3 matchup matrix + archetype-color resolver + SB plans by color identity + card-level Mythic inclusion |
| `analysis/wilson.py` | Wilson score interval + tweak classifier (validated / promising / noisy) |
| `analysis/my_deck_classifier.py` | Overlap-score classifier mapping observed grpIds -> saved_decks.id |
| `db/untapped_decklists.py` | Per-player Untapped decklist storage — extract from local replay corpus, grpId resolver, upsert/query, batch populate |

### Sideboard WR Model (calibration constants)
`opp_per_card=0.013, my_per_card=0.010, cap=0.13, clamp=[0.18, 0.84]`

---

## 6. GUI

**Entry point:** `run_gui.py` | **Theme:** `gui/theme.py` — modern dark theme, Inter font, Team Resolve branding
**8 top-level tabs** (consolidated from 13): Dashboard, Meta (Charts/Matchup Data/Predictions/Simulate/Calibration/Ladder), Decks (Analyze/My Decks), Search, Tournament (Event Optimizer/Match Log), Resources (Guides/Ask Claude/Set Analysis), Puzzles (Solve), Settings

### Dashboard (Untapped.gg-inspired)
- Three-column top: Recent Top Finishes / Win Rate / Popular
- Win Rate panel columns: Pips | Archetype | Win% | Change | Rating | Prep | Status | Tier | Role
- "Meta Shift" button: compare current vs prior period (rising/falling/new/gone)
- "Best Deck" button: meta-based deck recommendation with composite scoring
- Popularity/Win Rate Over Time charts with Weekly|Daily toggle, event markers, archetype checkboxes. **Default = Win Rate Over Time** (2026-05-14). X-axis uses real datetime objects (not categorical strings) so chronological order is invariant to archetype plot order; year shows in tick labels only when data crosses a year boundary. Per-bucket appearance threshold is `n>=1` (was `n>=3`, too aggressive for short windows).
- Dynamic panel titles update with timeframe selector
- **Recent Top Finishes ordering (fixed 2026-09-22):** the SQL ends
  `ORDER BY (date) DESC, d.placement ASC`, but `_populate_recent` then calls
  `setSortingEnabled(True)` + `sortByColumn(5, Descending)` on the Date column. Qt's sort is
  **not stable** and enabling sorting re-sorts immediately, so rows sharing a date were free to
  move — in practice inverting them, so the panel showed 4th above 1st. Fix = fold placement
  into the Date column's sort key: `date_sort_key` returns a `"YYYYMMDD"` **string**, so the
  tiebreak is a zero-padded `999 - placement` suffix, and a DESC sort puts the best finish first
  within a day. Found only by driving the Dashboard against a POPULATED db — every earlier check
  this session used an empty one.
- Dedup-aware Meta Impact bar shows filter effects
- **Empty states (2026-09-22):** each of the three panels carries a hidden
  `theme.empty_state_label` (`_EMPTY_STATE_TEXT`, keyed by the panel's **construction-time**
  title — the visible titles are later rewritten by the timeframe selector) that swaps in for the
  table when it has no rows, via `_apply_empty_state`. Win Rate uses `_BELOW_THRESHOLD_TEXT`
  instead when standings exist but nothing cleared the 15-appearance floor. Before this, a
  never-scraped DB showed three blank tables.
- **Chart empty states (2026-09-22):** the chart surfaces were never blank — the Dashboard canvas
  said "No data to display." and CHARTS said "No meta data available *for this selection*" — but
  neither named a fix, and "for this selection" blamed the dropdowns for what is usually an empty
  DB. `chart_canvas._no_data_hint()` now appends a second line branching on whether `events` has
  any rows: nothing scraped → Settings → Collect More Data; data present → widen the timeframe /
  change format. Best-effort (any failure returns `""`, so a hint can never break a chart) and
  applied to the 6 terse messages only — loading, error, "No archetypes selected", and the
  already-actionable Untapped/heatmap copy are untouched. Overlay got `setWordWrap(True)`.

### Key GUI Features
- **Archetype detail dialog:** 7 tabs (This List / Average Deck / Recent Lists / Tech Choices / Bo3 SB Plans / Card Trends / Resources) + "View Event" + Export. Average Deck tab includes Mythic % column with ↑/↓ tech-divergence arrows.
- **Bo3 SB Plans tab:** Sideboard plans extracted from Untapped Mythic-level ladder replays via game-to-game decklist diffs. Matched to archetype by color identity. KNN-refined matching when game-1 deck is available. Opponent archetype classified from MTGA replay log. Matchup filter dropdown narrows plans by opponent. Top section aggregates most-common cards IN/OUT; below lists individual plans.
- **Ladder sub-tab (Meta group):** MTGA-ladder meta surface. Format selector (Standard / Pioneer / Historic / Timeless / Alchemy). Mythic archetype rollup at top (Mythic-having archetypes pinned), Bo3-only skill curve with 8 columns (Bronze→Silver→Gold→Platinum→Diamond→Mythic + Br→My delta) — Br/Si/Go responsively hide on narrow viewport. Mythic leaderboard top-30 on the right with **deck linkout**: double-click a row to open that player's deck on Untapped.gg, right-click for "Open deck" / "Copy deck URL" / "Save to My Decks". URL builder lives at `db.untapped_queries.untapped_deck_url` (`mtga.untapped.gg/decks/<short_id>` — no profile prefix). **Decklist panel** below the leaderboard table populates on row selection — main + SB from `db.untapped_decklists.get_decklist(short_id)`. Two toolbar buttons: **↻ Cache local** extracts pre-board mainDeck/sideboard from every locally-stored Untapped replay (no network — pulls from the corpus the replay fetcher already downloaded). **↻ Pull current top 30** fetches replays for the currently-displayed leaderboard from Untapped (rate-limited 2 req/sec), then runs the cache step — use this to see today's leaderboard decks, not older snapshot decks. Save-to-My-Decks copies the canonical decklist into `saved_decks` for side-by-side EV comparison vs your build. Bo3-filtered everywhere via `Traditional_<format>` data source.
- **Tech Choices:** Flex slots (15-80% inclusion) grouped by role (Threat/Removal/Card Advantage/Mana/Protection/Utility)
- **Event peers:** Click Event column → `EventPeersDialog` showing all decks from tournament
- **Card image tooltips:** Scryfall API, in-memory cache, floating widget
- **Matchup Data:** Three sources merged (real★ + scraped + paste) + Untapped Bo3 ladder as 4th gap-fill source, team notes via right-click, equilibrium button
- **My Decks:** CRUD + SB plans + export (MTGO/MTGA/decklist.org) + Share/Import JSON. Deck-detail panel has 5 sub-tabs: Decklist / Sideboard Plans (master-detail layout) / Test Hand / EV vs Field / Match History.
- **Test Hand sub-tab:** Primer-rule mulligan evaluator — random 7-card draw, classifies cards (land/cantrip/threat/answer), KEEP/MARGINAL/MULL verdict with reasoning by play-draw and matchup. "Run 1000-hand study" button opens MulliganStudyDialog (12k Monte Carlo simulations across primer's 5 matchups × play/draw, keep/mull-to-6/mull-to-5/mull-to-4 rates).
- **EV vs Field sub-tab:** Field-weighted WR for the saved deck — combines paper matchup data + Untapped Bo3 + SB difficulty bumps (Easy +5pp / Hard -5pp). Headline EV number, top favorable/unfavorable matchups, per-matchup breakdown table with source color-coding (paper/untapped/mirror/guess) and low-N flagging.
- **Match History sub-tab (2026-05-14):** Per-deck match log filtered by `my_deck_id`. Summary header shows overall W-L + WR%, plus per-category breakdown (Ranked Bo3 / Ranked Bo1 / Unranked / Limited / Other) sourced from the raw MTGA event_name. Filter dropdown narrows to one category. Matchup aggregation table sums W-L per opponent archetype. Recent-matches list (top 50, newest first) with date / event / opponent / archetype / result / play-draw. **Click a recent-matches row** → right pane (horizontal splitter) shows per-game W/L + class (close/blowout/normal) + turn count + mull-to + life endpoints, followed by the SB plan (G1→G2 / G2→G3 with +N CardName in / -N CardName out from `match_log_sb_plans` table). A **`▶ Watch` split button** (`QToolButton`) on the detail panel: primary action opens the full-depth viewer (`gui/widgets/replay_viewer_window.py::ReplayViewerWindow`, M2 — 2026-05-24); the dropdown also offers **Watch (Classic)** (the legacy `gui/widgets/replay_transcript_dialog.py` text dump). Last-used mode persists in `tabs.match_history.replay_viewer_mode` and becomes the primary click. The full viewer (a non-modal QMainWindow with `WA_DeleteOnClose` + reopen guard) shows a left timeline tree (Game→Turn→Phase→Step→Event), a lazy `QAbstractTableModel` event table with kind-filter chips + substring search, right detail tabs (Event Details / Stack / read-only Notes) + card preview, Jump-To-key-events menu, and nav buttons — all driven off the M1 `events[]` data layer (`analysis/replay_events.build_event_stream`). All display logic is Qt-free in `gui/replay_view_model.py` (timeline tree, event summaries, kind groups, navigation, jump-to, detail/stack rows — fully unit-tested). The bottom board panel (M3, `gui/widgets/replay_board_panel.py::ReplayBoardPanel`, fed by `analysis.replay_events.replay_board_at`) renders a two-row board — life/mana + Hand/Lib/GY/Exile counts + battlefield card thumbnails — synced to the cursor, with a current-card highlight, a Show-Board-Changes toggle, and hover-to-full-image (`card_tooltip.install_card_hover`). Tap/counters/auras/combat are deferred (not in the M1 `events[]`/`board_diff` data contract). Speed/Animate are M5 placeholders. **M4 review annotation:** the right-pane **Notes** tab is editable and persists to `match_log.replay_notes` (`db.match_log.get_replay_notes`/`save_replay_notes`; saved on the Save button + on window close); a top-bar **★ Mark** toggle flags the current event (marks persist + appear as a section in the Jump-To menu); an **Export review** button writes a Markdown summary (notes + marked events) via `gui.replay_view_model.replay_markdown`. Both viewers cache to `data/match_replays/<arena_match_id>.json`. Lives at `gui/widgets/deck_match_history.py`.
- **Deck Analyzer:** Arena/URL paste → Blunder + Chapin + Legality + auto-classify (KNN) + baseline comparison vs average deck
- **Card Browser:** Scryfall query syntax, Similar Cards + Functional Substitutes
- **Prep Checklist (Tournament Prep, first sub-tab; `gui/tabs/prep_checklist.py`):** three parts. (1) Deck table ("Your decks vs this field"): after a ban it is a preparedness table, not a ranking -- status word (`deck_status`: prepared / partly prepared / unprepared, tested / untested), plan coverage (`plan_coverage`, share of the WHOLE field; "of published paper lists" when the paper field is shown), your matches since the ban with where they were played (`env_note`: "Arena only") and the top three untested field decks (`tested_coverage` / `top_untested`; paper and MTGO only), then the old benchmark, dim. (2) Opponent table: the paper top 12 when `lead_with_paper`, Meta % as "9.3% paper, 27 events (11.2 all)", Since ban, Matchup WR (dim when mostly pre-ban), Ready; columns that are empty in every row are hidden when the line above the table says so. (3) Plan pane: sideboard overview, or for a picked opponent the plan + `builds_html` (builds of that deck since the ban, paper first, "paper lists not settled" warning, plan-vs-builds note) + sideboard cards across lists + flex slots. The deck table's plans cell also answers "does this hold if the field differs?": `robustness` / `robustness_text` run `plan_coverage` / `tested_coverage` against the field shown, events with 8+ posted lists, and all events over 14 days (the first equals the table's own number). `plan_issues` / `plans_issues` check that a plan is POSSIBLE with the saved 75 (cards out in the main deck, cards in in the sideboard, copies, equal counts) -- not that it is good; shown on the Prep Checklist and in My Decks > Sideboard Plans.
- **Ranking "the field":** move the window up with `analysis.tournament.since_after_ban` first; never rank decks across a ban.
- **Dashboard ban cut:** `dashboard._ban_cut`: Win Rate / Popular start at the newest ban when it is inside the window and 300+ lists were posted since. Chart, match win rates, ratings and personal cards keep the chosen window.
- **Matchup Data layers:** `heatmap_tab.layered_real_matchups` = window (20+), since last ban (20+), all dates (5+); source tags `real` / `real_ban` / `real_all`. The tab always opens on the merged view, never the MTGDecks cache.
- **Finishes:** show a placing with `analysis.finishes.finish_text(placement, event_name)`: an MTGO League list is "5-0", not the number MTGTop8 gives it.
- **Field in Forge:** `analysis/forge_field.py` + Simulate button; cache in data/forge_cache.json (gitignored). No overall win rate, by design.
- **Matches named by cards:** `card_matches.db` beside the main DB (`analysis/card_matches.py`, written by `scripts/import_decklistcache.py`). `get_real_matchup_winrates` prefers it per event over the typed names in `matches`; nothing else reads it. Never copy its rows into `matches` (every other reader would count them twice).
- **Plan's opposing build:** `saved_sb_plans.opp_build` (NULL = never said; saving with None keeps it). Offered names come from `analysis.variants.build_names`, never invented.
- **Games 2-3:** `db.match_log.game_split` (his own record, complete scores only) on the Match Log; `match_math.plan_games_23` (estimate: match rate per game + the plan's difficulty label) on the Event Optimizer.
- **Why I lost:** last line of `match_log.notes`, "Lost because: <reason>" (`db.match_log.set_loss_reason`, `loss_reason_tally`); Match Log column and summary line.
- **Styles:** in a multi-piece f-string every piece with `}}` needs its own `f`; a stray `}}` makes Qt drop the whole style silently (`tests/test_gui_styles_and_tables.py` scans for it). `QFrame { border }` also borders every QLabel inside: write `.QFrame`.
- **Refilling a table:** `setRowCount(0)` before `setRowCount(n)`; refilling laid-out rows with ResizeToContents columns is quadratic (535 rows froze the app 50 s).
- **Default field = paper since the last ban** (28 days when the ban is over 90 days old), 300+ paper lists, Dashboard Paper / Online choice wins: `analysis.tournament.paper_field_rows` for `compute_deck_ev`, the same rule in `build_gauntlet(days=None, venue="paper")`. Otherwise all events, last 14 days, and the screen says so.
- **Gauntlet (Tournament Prep sub-tab; `gui/tabs/gauntlet.py`):** builds on a worker; each row's list note reads "centre of the build: N of M lists within 5 cards; covers X of P paper lists"; Warnings names a second paper list to test when cover is under half.
- **Tournament Prep:** 7 sub-tabs: Gauntlet (above) sits before Hypotheses, which must stay last for Basic/Pro. In order, without Gauntlet — Prep Checklist / Event Optimizer / Event Hub / Scout / Breaker Math / Hypotheses.
- **Scout sub-tab:** Pre-event pilot intel. Surfaces top-N finishers playing target archetypes (defaults to Tokyo Prowess priority matchups) in last K days. "Repeat offenders" table ranks pilots by top-cut count; "All finishes" table lists every result. Right-click context menu opens decklist URL or `@handle` on x.com (handles from `data/player_handles.json`). Double-click finisher row opens deck URL.
- **Match Log (refreshed 2026-05-13):** Each row links to a specific saved-deck variant (mainboard+sideboard hash). Right-side **Variant Timeline** panel renders the deck's history when you filter to one deck: per-variant match count, WR, Wilson-significance flag (validated / promising / noisy), +/- card-swap delta from the previous variant. "↻ Sync Untapped" button kicks off `scrapers.untapped_match_log_writer.run()` ad-hoc; same writer runs in the M/W/F pipeline. Orphan banner + "Resolve..." dialog walks historical rows where `my_deck_id IS NULL`.
- **Puzzles tab (Phase 2)**: MTGA-style "find-the-line" practice with
  Solve | Inbox sub-modes. Solve = render saved scenes (life circles,
  mirrored zones, fanned hand, Scryfall card images) + typed-answer +
  reveal + self-grade; attempts recorded in `puzzle_attempts`. Inbox =
  scanner-extracted candidates from `data/match_replays/` ranked by
  per-category heuristics (find_lethal / stabilize / simplified-tempo);
  Promote opens the Author dialog with scene preview pre-loaded; Dismiss
  hides the row. Author dialog (`gui/widgets/puzzle_author_dialog.py`)
  also reachable from Match History recent-matches right-click → "Create
  puzzle from this turn". Scanner CLI: `python scripts/scan_for_puzzles.py`.
  Card data verified via `db.card_data` at every authoring path —
  invented cards can't ship. Spec at
  `docs/superpowers/specs/2026-05-16-puzzle-tool-design.md`. **Phase 3
  shipped 2026-05-17:** `analysis/puzzles/graders.py` provides
  `grade_keyword` (rapidfuzz partial_ratio threshold 80 for typo tolerance),
  `grade_llm` (inline Anthropic claude-haiku-4-5 ~$0.001/grading),
  and a `grade()` dispatcher with fallback chain
  (llm → keyword → self). Verdict appears as a colored chip below the
  author's solution on Reveal; self-grade ✓/✗ buttons remain as user override.
  **Puzzle Trainer v0 — Track T1 (2026-07-03):** new `drill_outs` category —
  hypergeometric "odds to hit an out" drills grounded in real decklists
  sampled from `mtg_meta.db` (attribution in `notes`; house rule 8).
  `analysis/puzzles/drill_generator.py` (raw / scry-keep-or-bottom / compound
  templates, all 5 difficulty tiers) + `scripts/seed_drills.py`
  (`python -m scripts.seed_drills --count 40 --replace`). New exact-number
  grader `graders.py::grade_number` (`grading_mode="number"`) — accepts the
  [exact, looks×outs-shorthand] band ±3pp; fixes fuzzy keyword false-positives
  on short numbers. Solve tab has a "🎲 Outs math" filter. Gates T1-G1
  (solver vs independent oracle + scipy) + T1-G2 green. Spec:
  `../harness/specs/2026-07-03-puzzle-trainer-v0.md`.
  **Track T2 (2026-07-03, goldfish slice):** sim-mined `find_lethal` puzzles.
  `mtg-sim/scripts/mine_lethal_puzzles.py` mines "you have lethal this turn —
  find the line" positions (play-dependent lethal, engine-`run_combat` oracle,
  replay-gated); `scripts/import_lethal_puzzles.py` -> `puzzle_inbox` (scene +
  line in `evidence`). The Inbox Promote path now prefers an embedded scene
  (`_prefill_from_evidence` in `gui/tabs/puzzles.py`; optional pre-fill kwargs
  on `PuzzleAuthorDialog`) so synthetic candidates promote into solvable
  Solve-tab puzzles without a cached replay. 42 candidates from a 500-game run.
  **Track T3 (2026-07-03) — Glicko-2 puzzle ratings.** Each attempt is a
  one-game Glicko-2 match (correct=win / incorrect=loss / partial=draw). New
  `puzzle_ratings` table + `get_rating`/`upsert_rating` in `db/puzzles.py`;
  `analysis/puzzles/rating_loop.py` reuses `analysis.ratings._update_rating`
  (no reimplementation), cold-starts each puzzle's mu from its difficulty stars
  (`1500+(d-3)*150`), updates user + puzzle simultaneously. Solve tab shows the
  solver's rating + last-attempt delta in the session line
  (`_record_and_next`, best-effort try/except). Gates T3-G1 (matches
  `_update_rating` on literal-input reference) + T3-G2 (survives restart) green;
  `tests/test_puzzle_ratings.py` (11) + GUI smoke in `test_puzzles_tab.py`.
  Known limit (tracked): rating farmable on re-attempt — IMPERFECTIONS
  `puzzle-rating-farmable-on-reattempt`. **Puzzle Trainer v0 COMPLETE.**
  **T1.1 spaced repetition + daily feed (2026-09-21):** the Solve tab serves
  `analysis/puzzles/feed.py::todays_feed` -- overdue reviews first (ladder
  1/3/7/14/30/90d derived from `puzzle_attempts`, a miss resets to tomorrow),
  then new puzzles, up to a persisted daily target; outs drills are
  auto-generated when the feed runs short. Header shows `Today n/N`, due/new
  counts and the streak; done state offers **Keep going**. Board scrolls.
- **System tray:** Team Resolve logo + green/orange/red status dot, close-to-tray, Run Now menu
- **F5 / ↻ Reload Tab button** in branded header — reloads current tab's data from DB (walks nested QTabWidgets to find leaf, calls reload/refresh). Renamed from "Refresh" in Wave A (GR-5) so the dashboard filter-row "Refresh" is the only Refresh-labeled control.

### Basic / Pro progressive disclosure (shipped 2026-07-01, commit `9e6bcda`)
A **Basic|Pro** segmented control in the branded header hides advanced surfaces for
newcomers. Documented retroactively on 2026-09-22 — it shipped to `main` undocumented,
its commit message says *"visual check pending"* (still true — a GUI session is owed). It had
**zero test coverage** until `tests/test_basic_pro_disclosure.py` (14 tests, 2026-09-22) pinned
the label set, the `_is_existing_user()` default across five cases, both toggle directions,
`_path_has_pro_part`, persistence, and the META order across a Pro→Basic→Pro round trip.
**Fragility that test guards:** `_add_pro_tabs` re-adds with plain `addTab`, so the round trip
only preserves order because the four META Pro tabs are contiguous at the end — a Basic tab
inserted after a Pro one would silently reorder META on every toggle.

- **Pro-only sub-tabs** (`main_window.py::_PRO_TAB_LABELS`): `LADDER`, `SIMULATE`,
  `PREDICTIONS`, `CALIBRATION` (all in META) + `HYPOTHESES` (inside Tournament Prep).
  Basic removes them; Pro re-adds them with plain `addTab` in Pro order so the original
  positions are restored exactly.
- **META order changed** by the same commit — now CHARTS / MATCHUP DATA / **LADDER** /
  SIMULATE / PREDICTIONS / CALIBRATION (LADDER moved ahead of PREDICTIONS).
- **First-run default** via `_is_existing_user()`: any row in `saved_decks` or `match_log`
  → **Pro** (existing users see no change); otherwise **Basic**. Resolved *before*
  `_build_ui`, persisted to `global.ui_level`, then never consulted again. Each table read
  is individually try/except'd, so a missing table reads as "fresh install".
- **Basic-mode navigation safety:** a persisted `global.last_active_tab_path` pointing at a
  Pro tab is not restored (`_path_has_pro_part`); the command palette still indexes Pro
  tabs and jumping to one from Basic **auto-reveals Pro** first; the SIMULATE hand-off
  paths force Pro for the same reason.
- **Dashboard banner:** dismissible "First 3 things to try" strip (links → Decks / Search /
  Meta), persisted via `global.dash_banner_dismissed`.
- State keys live in `gui/state_keys.py`: `UI_LEVEL`, `DASH_BANNER_DISMISSED`.

### Forge (real games)
`analysis/forge_runner.py` plays rules-correct AI-vs-AI games with Forge's headless `sim` mode; Simulate > 'Play in Forge' uses it, and `python -m analysis.forge_runner <format> "A" "B" -n 100` runs it from a shell. Forge and Java live outside the repo; `config.ini` [forge] home / java (or FORGE_HOME / FORGE_JAVA) say where. The loser of a game starts the next one, so the rate leans toward 50% by up to a few points. Main decks only, no sideboarding. The AI is fair on aggro / midrange and poor on control / combo. Measured 2026-12-30: 19 points off recorded results on average with the stronger AI settings (`AI_FLAGS`), 29 with the default (four Modern pairs); cards Forge marks unusable for its AI are listed per deck (`dead_cards`). Never blend Forge into win rates (docs/reports/2026-12-30-forge-calibration.md).

### Card legality is a snapshot
`card_data.legalities` is written once per card (first enrichment) and refreshed by step 3 of the weekly Scryfall job (`scripts.refresh_card_legalities`); right after a ban announcement run it by hand. Every "is this list legal" answer goes through `analysis/legality.py::check_list` (sizes, 4 copies, format, unknown names). `legality_age_note` warns when the Scryfall file behind it is over `LEGALITY_STALE_DAYS` old.

### Simulate tab honesty
`gui/tabs/simulate.py`: `margin_pts(pct, n)` (95% half-width shown beside a sim rate), `sim_vs_real_text` (no verdict under `SMALL_SAMPLE` real matches or inside the combined noise), `mismodel_record(label)` reads mtg-sim's `mismodeled_matchups.py` read-only and flags known-wrong matchups in matchup and Field results. mtg-sim is never edited from here.

### What's new
`docs/WHATS_NEW.md` is the player-facing change list (dated `## YYYY-MM-DD` sections, newest first, plain words). `gui/widgets/whats_new.py::WhatsNewButton` in the header opens it non-modally and shows '(new)' until the newest section was opened (`global.whats_new_seen`). Add a bullet there for every player-visible change; never open it automatically.

### Button icons
`gui/icons_util.py::btn_icon(name)` maps a semantic action name to a font-awesome glyph via
`_ICON_MAP`, returning a **null QIcon** when qtawesome is missing or the name is unknown — Qt
then renders a bare button, so icons are always optional and a typo cannot crash a tab.
Convention: `QPushButton(btn_icon("search"), "Search")`. `gui/tabs/search.py` wraps this in its
local `_btn(text, style, icon=None)`. As of 2026-09-22 the Dashboard/Charts/Predictions/
AskClaude/CardBrowser/EventOptimizer/Search/DeckEv buttons carry icons; **HeatmapTab (8),
MyDecksTab (13) and SettingsTab (11) deliberately do not yet** — see ROADMAP.

### Timeframe System
`theme.TIMEFRAME_OPTIONS`: 1w/2w/4w/8w/3m/6m/1y/2y/All Time. `None` = All Time = no date filter.
All query functions handle `since=None` via `if since:` guards.
Special case: `get_archetype_trend()` uses `window_start = since or (window_end - timedelta(weeks=weeks or 520))`.

### Persisted UI state (sticky)
`gui/state.py::UIState` is a singleton wrapping `data/preferences.json` under a `ui_state` key. Tabs hydrate from it in `showEvent` (with `blockSignals(True)` to avoid loops) and persist on widget change. Slices today (paths centralized in `gui/state_keys.py`):
- `global.last_active_tab_path` — app reopens where you closed it
- `global.format` — written by palette `act:format-*`, read by archetype detail dialog
- `tabs.dashboard.timeframe`
- `tabs.my_decks.selected_deck_id` — Tokyo Prowess (id=17) pre-selects on launch via async-safe `_pending_select_id` pattern
- `tabs.charts.timeframe` + `chart_type` + `format` + `top_n` + `compare_archetypes`
- `tabs.matchup_data.format` + `timeframe` (heatmap top_n / source_filter widgets don't exist on the tab)
- `tabs.scout.days` + `format` + `top` + `target_archetypes`
- `tabs.prep_checklist.last_archetype` -- last archetype opened without a saved deck; restored into the typed box only, never auto-opened
- `palette_recents` — last 20 palette command IDs

Schema-tolerant (`get(path, default)` always returns the default for missing paths). Reset via palette `> Reset UI state` or Settings tab "Reset UI state" button.

### Command palette
**Ctrl+K** opens `gui/widgets/command_palette.py::CommandPalette`. Fuzzy-searches `gui/widgets/palette_registry.py::PaletteRegistry`, populated at startup by `gui/widgets/_palette_actions.py::register_all`. Categories: TAB / ARCH / DECK / CARD / ACT. Prefixes: `>` actions, `#` tabs, `@` archetypes, `:` decks, `c:` cards. Recents persisted in `ui_state.palette_recents` (top 20, stale entries pruned by `PaletteRegistry.prune_recents`). 80ms debounce on input; `rapidfuzz` is the C-backed fuzzy backend (added to `requirements.txt` for `c:` card-search performance).

---

## 7. KEY FILES

```
# ── Launchers ──────────────────────────────────────────────
run_gui.py                      GUI entry point (--register-tasks mode)
main.py                         CLI entry point
fill_database.py                Standalone DB builder (reads preferences.json)
mcp_server/server.py            MCP server entry (FastMCP/stdio; agent-callable analytics)
mcp_server/tools.py             MCP tool logic (pure, wraps analysis/win_rates.py)
mtg.bat                         Consolidated menu launcher (7 options)
launch_app.bat                  Double-click GUI launcher

# ── Scrapers ───────────────────────────────────────────────
scrapers/mtgtop8.py             MTGTop8 events + decklists
scrapers/challenges.py          MTGO Challenge scraper
scrapers/mtgdecks.py            MTGDecks.net (cloudscraper)
scrapers/backfill.py            Historical backfill
scrapers/scryfall.py            Card database + enrichment
scrapers/mtgmelee_scraper.py    Real match W/L from melee.gg
scrapers/matchup_scraper.py     MTGDecks.net win-rate matrix
scrapers/mythicspoiler_scraper.py  Set spoiler scraper
scrapers/guides.py              Skill Issue Magic sheet sync
scrapers/constants.py           Shared headers, format maps, delays, base URLs
scrapers/mtgo_log_parser.py     Local MTGO game logs / mtgo.log / game history (pure)
scrapers/nrbf.py                .NET BinaryFormatter reader (mtgo_game_history)
scripts/import_mtgo_matches.py  MTGO -> match_log importer (dry-run default, --commit)
scrapers/mtgo_snapshot.py       Save MTGO files before MTGO overwrites them (raw_root() beside the DB)
gui/mtgo_snapshot_watcher.py    GUI thread: MTGO snapshot 30 s after launch, then every 10 min
gui/widgets/kit.py              UI kit: StatCard, KpiStrip, WinRateBar, RecordPill, SegmentedControl, toasts
analysis/observed_deck_classifier.py  Archetype from a partial (cards-seen) list

# ── Database ───────────────────────────────────────────────
db/database.py                  Schema, connections, active + archive
db/maintenance.py               Archive maintenance + orphan cleanup
db/saved_decks.py               Saved decks + SB plans (CASCADE delete, upsert)
db/matches_queries.py           Match records CRUD
db/matchup_queries.py           Matchup matrix + team notes
db/helpers.py                   Shared DB helpers (ensure_table, utc_now, JSON)

# ── Analysis ──────────────────────────────────────────────
analysis/win_rates.py           Performance tracking, matchup matrix, field optimizer
analysis/archetypes.py          Name normalization + alias table + migration
analysis/deck_analysis.py       Average deck + comparison
analysis/predictions.py         Self-validation predictions
analysis/blunders.py            Deck scoring / blunder detection
analysis/chapin.py              Chapin Principles evaluation
analysis/tournament.py          Event equity, ID recommendation, presets, ban / venue helpers
analysis/variants.py            Builds of an archetype (maindeck distance)
analysis/gauntlet.py            Testing gauntlet: field, test lists, snapshot
analysis/sideboard_guides.py    Guide parsing, post-board WR model
analysis/meta_scoring.py        Prep priority + trap detection
analysis/ratings.py             Glicko-2 power ratings
analysis/equilibrium.py         Nash equilibrium, RPS cycles, Monte Carlo
analysis/card_embeddings.py     ModernBERT embeddings
analysis/cooccurrence_embeddings.py  Card2Vec (Word2Vec on decklists)
analysis/knn_classifier.py      KNN archetype classifier
analysis/meta_change.py         Compare two time periods (rising/falling/new/gone)
analysis/deck_roles.py          Classify archetypes as Aggro/Midrange/Control/Combo/Tempo
analysis/card_text.py           Shared oracle-text predicates (is_damage_removal)
analysis/deck_recommender.py    Best Deck: ranks only with enough matchup evidence, else lists the field
analysis/card_adoption.py       Card inclusion rate tracking over time
analysis/slot_analysis.py       "Why this card?" — role, trend, substitutes, competitors
analysis/cross_source_dedup.py  Cross-source duplicate event detection + confidence scoring
analysis/date_parsing.py        Natural language date range parsing
analysis/field_optimizer.py     Weighted WR vs expected field
analysis/rotation.py            What a Standard list loses at the 2027-01-29 rotation (pool: rotation_pool_2027.json, built by scripts/build_rotation_pool.py)
analysis/deck_ev.py             Single-deck field-weighted EV (paper + Untapped + SB bumps)
analysis/mulligan_study.py      Monte Carlo mulligan simulator (primer-rule evaluator backend)
analysis/scout.py               Pre-event pilot intel (priority finishers + handle resolution)
analysis/replay_position.py     A recorded game -> one position per turn start, in the simulator's format
scripts/replay_win_curve.py     Win chance per turn of a recorded game (calls mtg-sim scripts/win_curve.py)
analysis/query.py               CLI query interface

# ── GUI ────────────────────────────────────────────────────
gui/theme.py                    Design system: colors, fonts, Inter, TIMEFRAME_OPTIONS
gui/main_window.py              Main window, branded header, tab container
gui/setup_wizard.py             First-time setup wizard
gui/tray_icon.py                System tray (Team Resolve logo + status dot)
gui/first_run_setup.py          UAC dialog + task registration
gui/worker_threads.py           QThread workers
gui/worker_utils.py             Shared cancel_worker() pattern
gui/widgets/table_helpers.py    SortItem, NumItem, DateItem, make_table()
gui/widgets/chart_canvas.py     Matplotlib FigureCanvasQTAgg
gui/widgets/archetype_detail.py Archetype detail (6 tabs + View Event)
gui/widgets/event_peers.py      Event peers dialog
gui/widgets/card_tooltip.py     Card image tooltips
gui/widgets/deck_export.py      MTGO/MTGA/decklist.org export
gui/tabs/dashboard.py           Dashboard (3-panel + charts)
gui/tabs/deck_analyzer.py       Deck Analyzer
gui/tabs/my_decks.py            My Decks CRUD
gui/tabs/match_log.py           Match Log (personal results)
gui/tabs/search.py              Card Browser / Deck Search / H2H
gui/tabs/tournament_prep.py     Tournament Prep wrapper (composes 7 sub-tabs)
gui/tabs/prep_checklist.py      Prep Checklist sub-tab (deck table / opponent table / plan pane)
gui/tabs/gauntlet.py            Gauntlet sub-tab
gui/tabs/ladder_meta.py         Meta > Ladder sub-tab
gui/main_thread_gc.py           Cyclic GC on the GUI thread only (see section 9)
gui/tabs/event_optimizer.py     Event Optimizer sub-tab
gui/tabs/breaker_math.py        Breaker Math sub-tab
gui/tabs/scout.py               Scout sub-tab -- pilot intel + handle linkout
gui/widgets/mulligan_evaluator.py  Test Hand sub-tab + 1000-hand mulligan study dialog
gui/widgets/deck_ev_widget.py   EV vs Field sub-tab
gui/tabs/heatmap_tab.py         Matchup Data grid + team notes
gui/tabs/charts.py              Interactive chart controls
gui/tabs/card_browser.py        Scryfall-style card search
gui/tabs/knowledge_base.py      Bookmarks + guides
gui/tabs/predictions.py         Prediction management
gui/tabs/ask_claude.py          AI chat (API-gated)
gui/tabs/set_analysis.py        New Set Break Protocol (API-gated)
gui/tabs/settings.py            Preferences UI
gui/icons/                      Team Resolve logo (16-256px + .ico)
gui/fonts/                      Inter (Regular/Medium/SemiBold/Bold) + Orbitron

# ── Config ─────────────────────────────────────────────────
config.example.ini              Committed config template
config.ini                      Local config (gitignored)
data/preferences.json           User preferences (gitignored)
data/rules_reference/           MTG Comprehensive Rules + Scryfall rulings/oracle cards
```

---

## 8. HOW TO RUN

```bash
# GUI
python run_gui.py

# Build database from scratch
fill_database.bat

# Manual scrapes
python main.py                                          # Standard latest
python -m scrapers.backfill --format pioneer             # Historical backfill
python -m scrapers.mtgmelee_scraper --format standard --pages 9
python -m scrapers.scryfall --download                   # Refresh Scryfall bulk

# Analysis queries
python -m analysis.query meta --format standard
python -m analysis.query trend "Izzet Prowess" --weeks 8
python -m analysis.query h2h "Izzet Prowess" "Azorius Control"
python -m analysis.query matrix --top 12
python -m analysis.query field-optimizer --field "Izzet Prowess x4, Mono Green x3"
python -m analysis.query average "Izzet Prowess"
python -m analysis.query blunder "Izzet Prowess" --format standard
python -m analysis.query chapin "Izzet Prowess" --format standard
python -m analysis.query card "Sheoldred, the Apocalypse"

# Maintenance
python -m analysis.archetypes --apply
python -m scrapers.guides
python -m db.maintenance
```

---

## 9. CRITICAL IMPLEMENTATION NOTES

### matplotlib backend
`analysis/charts.py` sets `matplotlib.use("Agg")` at import. **Never import it in GUI code.**
GUI uses `gui/widgets/chart_canvas.py`. `run_gui.py` calls `matplotlib.use("QtAgg")` first.

### Test-infra: modals wedge the suite
`gui/crash_handler.py::_exception_hook` ends in a **modal** `QMessageBox.critical`, guarded only
by `QApplication.instance() is not None`. `tests/test_crash_handler.py` calls that hook directly,
so it only terminated because nothing alphabetically earlier had created a QApplication — it
passed by accident of ordering for as long as it existed. Adding a Qt test file earlier in the
alphabet hung the whole suite (a hang, not a failure — indistinguishable from "still running").
Fixed with an autouse fixture no-op'ing `gui.crash_handler.QMessageBox.critical`. **Rule:** any
test that calls a GUI code path directly must neutralise modals, and cross-file interaction
checks should include alphabetical neighbours, not just topically related files.

### After a ban
Dates of bans / releases live in `format_events.json` at the repo root (`newest_ban`). When under half of a deck's recorded matches are since the format's newest ban (`mostly_pre_ban(ban_evidence(...))`), every screen shows its matchup numbers as HISTORY: worded "historical", uncoloured, and never used to rank or auto-pick a deck (Event Optimizer, Prep Checklist, EV vs Field, My Deck vs Field). "Since the ban" counts start the day AFTER the ban date (`analysis.win_rates._ban_floor`): events dated on the ban day were played with pre-ban lists.

The same rule on the Dashboard: its "Vs <my deck>" column is dim when the deck's results are mostly pre-ban, and a deck with no lists since the ban (`ban_share_shift(...)["_meta"]["gone"]`) reads Status "Gone" with no prep score or tier. `since_after_ban(format, since)` moves a window's start to the day after a ban that is inside it and at most 90 days old; `recommend_deck` (Best Deck) uses it.

### Thin evidence, match seats and event size
- **Unknown is not even.** `analysis.deck_recommender.recommend_deck` counts the matchups between the listed decks that have 10+ recorded matches; under half (`insufficient_evidence`) it returns `insufficient: True`, no scores, decks ordered by share, and the dialog says "Not enough evidence to rank decks". Never rank on defaulted 50% matchups.
- **Small samples are marked**, not hidden: a matchup number on under 20 matches reads "(5: too few)" on the Prep Checklist (`SMALL_SAMPLE`); `theme.edge_fg` dims it elsewhere.
- **Match seats are not decklists.** When a slice has under 100 decklists (or its top deck under 20) `get_meta_standings` answers from the matches table: rows carry `_source: "matches"`, "appearances" are seats, and venue is not applied. `analysis.tournament.from_matches(rows)` detects it; `SEATS_NOTE` is the sentence the Prep Checklist and Event Optimizer show; `ban_venue_shares` returns {} for it; the Dashboard and Gauntlet label it too. Today only Pioneer paper falls back.
- **Event size.** `events` has no player count, so "8 or more posted lists" (a top 8 or deeper) stands in for a larger event. `field_by_event_size` / `event_size_text`: the decks whose share differs by 2+ points between larger and smaller paper events since the ban (silent under 100 lists a side) -- shown on the Prep Checklist, the Event Optimizer field note and the Gauntlet summary. `larger_event_rows` / `larger_event_standings`: the field at the larger events only, used by the Event Optimizer's "Events with 8+ posted lists" button (named for what is measured, not "larger events") -- an explicit choice, never the default. The saved gauntlet file (`gauntlet@1`) is unchanged by any of this. The Gauntlet's own field is the Dashboard scope (paper + online pooled by default) over its "Last N days"; its "Paper only" box (`build_gauntlet(venue="paper")`) uses paper lists and, when the window is too thin for decklists, reaches back to the day after the newest ban.
- **Which window is "current".** `analysis.tournament.recent_floor(format)`: since the newest ban when it is at most 90 days old, else the last 28 days. The paper-event helpers and `ban_venue_shares` use it; never read "since the ban" for a ban that is months old (Standard).
- **Pooled field, paper event.** When there are too few paper lists to lead with (under 300), the Event Optimizer fills from all events and `pooled_vs_paper_note` says which decks' paper share differs.
- **Standard match results are thin, not stopped** (6 matchup pairs with 10+ matches in the last 8 weeks on 2026-12-30; newest match 2026-12-26 -- `newest_match_date`); labels are not the cause. See `docs/reports/2026-12-30-standard-label-crosswalk.md`.

### Prep screens: one set of words and floors
The Prep Checklist, the Event Optimizer (screen and printable package), EV vs Field, My Deck
vs Field and the Dashboard must say the same thing about the same matchup. The shared rules
live in `analysis/tournament.py`; change them there, never per screen, and after changing one
re-read the live rows of BOTH the checklist and the optimizer for a Standard and a Modern deck.

| Constant | Value | Meaning |
|---|---|---|
| `REAL_MIN_MATCHES` | 5 | fewest matches for a pair's results to be shown anywhere (all dates) |
| `SMALL_SAMPLE` | 20 | under this a number is marked "too few" on every screen |
| `REAL_MIN_WINDOW` | 20 | optimizer: fewest matches INSIDE the chosen window; fewer falls through to all dates |
| `REAL_PRIOR` | 20 | optimizer only: pseudo-matches at 50% a pair is shrunk toward (so its number differs from the checklist's raw rate for a thin pair; the cell says "pulled toward 50%") |
| `EV_MIN_MATCHES` (`analysis/deck_ev.py`) | 10 | EV vs Field: fewest matches for a raw rate to enter the total; 5-9 = row source `thin` (shown, counted as 50%) |

- **Verdict words** (`matchup_verdict`): Favored / Unfavored (range clears 50%), Close (range
  inside 44-56%), No clear edge / No clear disadvantage (range includes 50%, middle 52%+ / 48%-),
  Too few matches (under `SMALL_SAMPLE`), Unclear, No data. `HISTORY_VERDICTS` get the
  "Historically ..." prefix when the results are mostly pre-ban.
- **Prep Checklist status** (`row_status` wraps `_readiness`): READY / PLAN (plan, current
  results), PLAN SET (plan saved, results mostly pre-ban: saved is not tested), GAP (no plan
  against 5%+ of the field, or against a deck that is top-5 in every reading of the field --
  `robustness()["always_untested"]`), LOW PRIO. **Export summary** writes the checklist as
  Markdown (`prep_summary_markdown`, pure, built from the rows on screen) to
  `exports/prep_summary_<deck>_<time>.md`: notes, opponent table, checkbox lists, the plans.
- **No saved deck.** `open_archetype(archetype, fmt)` opens the checklist on a `pseudo_deck` (no id, no cards):
  everything except plans works; code that reads plans must keep tolerating `deck["id"] is None`.
- **Practice card.** Clicking an opponent row shows `session_header_html(row, top)` (status and why, share,
  results with their footing, own testing, what is still open) above the plan and a current list of that
  deck; `next_to_test(rows, top)` puts one "Test next: ..." line above the table. Both are pure and read
  only the opponent-table row.
- **Joins by name are normalised.** A saved plan's opponent, a match-log label and a field
  archetype meet on `normalize(name).lower()`: `arch_key` / `plans_by_key` / `plan_cell`
  (gui/tabs/event_optimizer.py), `stats_by_archetype` (own record: merges the labels as typed).
  Never look a plan or a record up by the raw string.
- **The sideboard-guide model has no input today.** The guides table holds links (none of
  814 lists a card), so `rcq_equity` sets `flip.has_data` only when a guide lists cards to
  bring in; without it there is no games-2-3 number, column or FLIP warning. EV vs Field's
  "Post-board WR" is a different thing: the pre-board rate moved 5 points by the owner's own
  Easy / Hard label on the plan (the tooltips say so).
- **A selected row keeps its colours**: decision tables get `keep_colors(table)` (gui/widgets/table_helpers.py,
  `KeepColorDelegate`); the theme's `selection-color` would otherwise repaint a red GAP or a dimmed number.
- **A column that cannot vary is hidden**: optimizer "With SB (est.)", Dashboard Rating under
  `RATED_ROWS_MIN` (3) rated decks, My Deck vs Field "Placings sample". The optimizer table
  has a Plan column (yes / draft / no / dash without a matching saved deck).

### Garbage collection and Qt
`gui/main_thread_gc.py` disables automatic cyclic GC and runs it from a QTimer on the GUI thread (installed in `MainWindow.__init__`; `tests/conftest.py` does the same per test). A collection that starts inside a worker thread can destroy Qt objects off the GUI thread: an access violation with no traceback. Never call `gc.collect()` / `gc.enable()` from a worker.

### Arena import
`scrapers/mtga_log_parser.py::save_matches_to_db` skips Brawl events (`is_brawl`): no match row, no auto-created deck.

### Worker lifecycle
All workers: `finished → deleteLater()`. All tabs expose `cleanup()`. `_cancel_worker()` uses `blockSignals(True)` with `RuntimeError` guard.

### Single-instance enforcement
`gui/single_instance.py::SingleInstanceLock` wraps `QLockFile` with a 30s stale-lock TTL. `run_gui.py` acquires at startup (after `QApplication(sys.argv)` since the error dialog needs an event loop) and releases via `aboutToQuit`. Lock at `data/.run_gui.lock` (gitignored). A second launch attempt shows a `QMessageBox` and exits with code 1. After an ungraceful crash, wait ~30s for the stale-lock to clear before relaunching.

### PyInstaller packaging (when ready)
```bash
pyinstaller --onefile --windowed run_gui.py --name "MTG Meta Analyzer" \
  --add-data "gui/fonts;gui/fonts" --add-data "gui/icons;gui/icons"
```
`--register-tasks` reuses same .exe elevated. `data/` stays external. `anthropic` package optional.

### Arena match format
`scrapers.mtga_log_parser.arena_format(event_name, fallback)` decides the format of an Arena match from its event name; the `format_name` passed to `save_matches_to_db` is only the fallback for events that do not say (direct games, bot matches). Limited events are stored as `limited` and never matched to or turned into a saved deck. `scripts/retag_arena_formats.py` re-applies the rule to stored rows (dry run by default).

### Event types tracked
`mtgo_challenge_32`, `mtgo_challenge_64`, `mtgo_league`, `mtgo_preliminary`, `mtgo_other` (online, none of the others: Last Chance, RC / Showcase Qualifier), `paper`. One classifier: `scrapers.challenges.classify_event_type(name, source=None)`; pass `source="mtgtop8"` for that site (there only names containing the word MTGO are online). `upsert_event` never blanks a stored type. `scripts/backfill_event_types.py` types untyped rows (dry run by default)

---

## 10. END-OF-SESSION PROTOCOL

1. Add a dated entry to `docs/CHANGELOG.md`; update CLAUDE.md only where current state, files or design decisions changed
2. Update NEXT_STEPS.md — accurate priorities
3. Update ROADMAP.md — check off completed items
4. `git add`, commit with clear message, `git push`
5. After any scrape: verify output with `--counts`

**These steps are NON-NEGOTIABLE.**

---

## Installed Skills

Project-scoped (in `.agents/skills/`, managed via `npx skills`):

| Skill | Source | Trigger |
|---|---|---|
| `triage-issue` | local | Bug reports, "triage", investigate and plan a fix |
| `improve-codebase-architecture` | local | Architecture review, refactoring opportunities |
| `grill-me` | local | Stress-test a plan or design decision |
| `modern-python` | trailofbits/skills | Configuring pyproject.toml, ruff/uv/pytest, migrating off Poetry/black |
| `pdf` | anthropics/skills | Reading + manipulating PDFs (MTG Comp Rules in `data/rules_reference/`) |
| `xlsx` | anthropics/skills | Excel/tabular work (Skill Issue Magic guide exports, .csv data) |
| `query` | duckdb/duckdb-skills | DuckDB SQL queries — can `ATTACH 'data/mtg_meta.db'` for fast OLAP on the project DB without writing Python |
| `playwright` | openai/skills | Real-browser scraping via playwright-cli. For sites the cloudscraper path can't handle (JS-rendered, complex session capture) |
| `mcp-builder` | anthropics/skills | Patterns for building MCP servers. Used to build `mcp_server/` (2026-06-11), which exposes the meta DB as agent-callable tools — see `mcp_server/README.md` |

To restore on a fresh clone: `npx skills experimental_install` (reads `skills-lock.json`).

---
## graphify

This project has a graphify knowledge graph at graphify-out/.

Rules:
- Before answering architecture or codebase questions, read graphify-out/GRAPH_REPORT.md for god nodes and community structure
- If graphify-out/wiki/index.md exists, navigate it instead of reading raw files
- After modifying code files in this session, run `python3 -c "from graphify.watch import _rebuild_code; from pathlib import Path; _rebuild_code(Path('.'))"` to keep the graph current

## Verification & Hot-Zone Protocol

- **State verification first.** Before starting any work, state how you will verify it.
- **Verify after.** After finishing, run that verification and report the results -- evidence, not just assertion.
- **Hot zones require sign-off.** Before changing any code in a hot zone, ASK first and explain the blast radius (what breaks if it's wrong, and how far it reaches). Hot zones in this project: the live `mtg_meta.db` schema and write paths, the scrapers, and the MTGA log parser (`mtga_log_parser.py`). Blast radius = corrupted tournament/meta data feeding every downstream analysis.

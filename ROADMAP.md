# ROADMAP.md — MTG Meta Analyzer Feature Roadmap

> Last updated: 2026-09-21

> Last updated: 2026-09-22

> 2026-12-28: Matchup estimator (`get_real_matchup_winrates`) now defaults to observed pairings; inferred bracket finals are opt-in (`sources="inferred"/"combined"`). Follow-ups: ratings Glicko source filter, Dashboard championship-view toggle, elimination-bracket validation before inferring.

---

## DONE/OPEN — Hot-zone sprint (2026-11-23, Tom-vetted 6-wave plan; owner signed off Waves 2-5)
- [x] #69 (part 1) predictions validated on ended weeks + scheduled  ·  [x] #69 (part 2) freshness tooltip for guides / scraped matrix / predictions  ·  [ ] #69 guides sync, Untapped cookie age
- [x] #70 (part 1) standings default to most-played  ·  [x] #68 (part 1) `idx_decks_arch`  ·  [ ] #70.2 label crosswalk  ·  [x] #68.2 date-window expression indexes + nightly ANALYZE (2026-12-06)
- [x] #69 (part 1) predictions validated on ended weeks + scheduled  ·  [x] #69 (part 2) freshness tooltip for guides / scraped matrix / predictions  ·  [x] #69 guides sync (weekly)  ·  [x] #69 Untapped premium age  ·  [x] #69 unused surfaces: keep (decision)
- [x] #70 (part 1) standings default to most-played  ·  [x] #68 (part 1) `idx_decks_arch`  ·  [ ] #70.2 label crosswalk  ·  [ ] #68.2 ISO date columns
- [x] #73 (part 1) scrapes store the canonical archetype label  ·  [ ] #73 Spicerack source fails every run
- [x] #54 removed no-op `--include-archive` CLI flags (merged)  ·  [x] #17 nightly `--apply` → dry-run (merged)
- [x] #74 Event Optimizer: real matchups + player-count cut record
- [x] #71 (part 1) startup: no log parse, no scipy import during construction  ·  [x] #71 (part 2) Puzzles images off the UI thread  ·  [x] replay viewer and board panel too (`image_loader`)
- [x] #66 CLAUDE.md history moved to docs/CHANGELOG.md
- [x] #67 scheduled .bats log branch+commit and refuse off `main` (`scripts/checkout_guard.py`)  ·  [ ] #67 move the scheduled checkout to `main` + #19/#25 one-offs (on the box)
- [x] #70.2 Modern label crosswalk applied at the join (standings, real matchups, Event Optimizer)  ·  [x] trends / conversion / per-deck win rates / placement matchups  ·  [ ] Standard pairs
- [x] #70.2 Modern label crosswalk applied at the join (standings, real matchups, Event Optimizer)  ·  [x] trends / conversion / per-deck win rates / placement matchups  ·  [x] EV vs Field + data-coverage headline  ·  [ ] Standard pairs  ·  [ ] per-event label instability
- [x] #72 (part 1) ML features report unavailable; requirements-ml.txt  ·  [ ] #72 retrain models
- [x] #72 (part 1) ML features report unavailable; requirements-ml.txt  ·  [x] #72 (part 2) warn-once + pickle version check  ·  [ ] #72 retrain models
- [x] #16 pipeline fails loud (exit 2 + `.bat` exit code; Windows smoke owed) (merged)  ·  [x] #14 per-match Melee format tag (merged)
- [~] = PR open, not merged: #11 Arena user id config-driven (`db/helpers.py::arena_user_id`, env→prefs→default)
- [~] #13 Melee pairings paged past 500 + `IncompleteTournament` guard (`fetch_round_rows` shared with relabel; failed round stores nothing, `sys.exit(2)`)
- [~] #25 Bracket inference skips League/Preliminary + sub-8 fields, collapses `event_fingerprint_cs` dups, skips events with real rows; `--cleanup-league-brackets` (gated)
- [~] #19 Melee `_normalise_date` -> `normalize_event_date` (DD/MM fix), `get_matches`/ratings compare via `SQL_NORM_DATE`, `bracket_sf` guesses dropped; read-only `--date-health`
- [~] #18 (code) Melee discovery failures raise `DiscoveryFailed` -> `main()` exits 2 (was silent `ok`/no-data); `min_players` filter count (distinct ids) logged; unusable/empty/all-malformed pages, failed newest-page re-read and confirmed mid-walk shrink handled (2026-12-06 follow-up, PR pending). Pioneer probe done. LIVE AC1 (recover_source run) owed on the owner's box
- [~] #34 mtgtop8 tied ranks (3-4, 5-8) stored as the range START so tied decks share a placement -> head-to-head reads them as a tie; verified on live e=94182
- Remaining: #18 AC1 only (recover_source live run on the owner's box). #34 shipped.

## DONE — Issue sweep (2026-10-15/16)
- [x] #15 privacy scrub + pre-push lists out of the repo + `sensitive-scan.yml` CI
- [x] #12 per-DB query cache  ·  [x] #23 whole-field meta_share  ·  [x] #26 mirrors excluded from real WR
- [x] #29 exact archetype matching + CLI resolver  ·  [x] #27 `format_clause` everywhere in win_rates  ·  [x] #31 backfill stdout
- [x] #42 site meta.json: 30-day window, ISO dates
- [~] = PR open, not merged: #33 tweak verdicts (PR #43)  ·  [~] #28 fallback seats + `until` (PR #44)  ·  [~] #21 pytest in CI (PR #45)  ·  [~] #20 .bat paths (PR #46)

## OPEN — Data pipeline (`docs/prompts/DATA_PIPELINE_FIXES.md` + `CHAPIN_METRICS.md`)
- [x] **Bug 2 — Scryfall bulk API shape change** (2026-09-20) — `jsonl_download_uri` gz-JSONL -> single JSON array on disk (tmp + `os.replace`); `fill_database.py` steps 2/5 degrade to warnings; stdio double-wrap crash fixed. 38,906 cards; 8 tests; 527 green.
- [~] **`fill_database.py` re-run** — 04:20 run died to a DNS blip (+101 Modern events first); relaunch pending. Verify with `--counts` + `--freshness-only` + per-format events/decks diff.
- [x] **Backfill resilience + correct year ids** (2026-09-21) — fetch failures retry then abort loudly (INCOMPLETE / exit 2); `fetch_year_metas()` from the live page; `YEAR_META` was wrong for Pioneer/Modern/Legacy 2022-2025 and lacked pauper/vintage. 11 tests; 755 green.
- [x] **UIState test-leak / preferences.json corruption** (2026-09-21) — process-wide lock, atomic replace, `cancel_all_pending()` + autouse conftest guard. 3 tests.
- [x] **backfill ImportError (`HEADERS`)** (2026-09-21) — unused import removed; `test_scraper_imports.py` pins every scraper module.
- [x] **Bug 1 — silent format default** (2026-09-20) — `db/helpers.py::load_active_formats` is the one implementation (both drivers delegate); loud `DEFAULTING to standard only` warning on every fallback; real leak was `UIState._save_now` merging its launch snapshot over disk (fixed: UIState owns only `ui_state`); `run_fill_from_prefs.py` stdio double-wrap fixed. 11 tests; 538 green.
- [x] **Stdio sweep** (2026-09-21) — `db/helpers.py::force_utf8_stdio()` at all 6 unguarded sites; `tests/test_stdio_hygiene.py` AST guard. 740 green.
- [x] **Bug 3 / Task 1 — per-format freshness guard** (2026-09-20) — `db/helpers.py::normalize_event_date` + `SQL_NORM_DATE`; `analysis/data_health.py::format_freshness` (fresh/stale/dead); dashboard chip + dead-data banner on every panel; per-format `scrape_state.json` (`db/scrape_state.py`) written by the 6AM driver; `deck_ev.py` on the shared normalizer. `test_is_all_formats` failure fixed (matches-fallback `format='all'`). 40 tests; 568 green.
- [x] **Date-normalization sweep** (2026-09-21) — 14 SQL sites + 2 Python copies -> `SQL_NORM_DATE` / `normalize_event_date`, literals to ISO in the same edits; dead `field_optimizer` EV function deleted; `search._deck_search_sql()` extracted. 18 tests + grep guard; live-DB old-vs-new = 0 diffs. 783 green.
- [x] **Melee historical labels** (2026-10-02) -- fuzzy-guessed labels relabelled (32,585 rows), trios formats fixed per pairing, Limited rounds quarantined via the new `matches_excluded` registry. See `docs/reports/2026-10-02-melee-relabel.md`.
- [ ] **Melee recency check** — Modern/Standard/Legacy stop at 09-13, Pauper at 09-19. See NEXT_STEPS #7.
- [ ] **Pioneer** — zero `matches` rows since 2026-05 even after a 20-page melee pass; MTGTop8 step 3 is the untested source.
- [x] **CHAPIN Task 2 — conversion ratio + Cascade status** (2026-09-21) — `analysis/conversion.py` (matches-only field/top-cut, Wilson CI, normalized dates), `classify_status(conversion=)` -> Cascade, dashboard Status column + tooltip; reference script delegates. 10 tests; 578 green.
- [x] **CHAPIN Task 3 — match math** (2026-09-21) — `analysis/match_math.py` (Chapin's cases to 3dp), `compute_deck_ev(use_match_math=)` with the flat bump still default, `required_q_for_even` + `g1_prior`, EV widget 'Q for 50%' column. 24 tests; 602 green.
- [x] **EV field-share fallback** (2026-09-21) — `_default_field_shares()` returns `(shares, source)`, matches-derived fallback via `conversion_by_archetype`; `field_source` in the EV result + widget subtitle. 4 tests.
- [~] **CHAPIN Task 4 — Chapin corpus into strategy search** — `--counts` verified 2026-09-21 (1,495 chunks; 1,137 Chapin over 847 rules; metadata correct). Ingest blocked: no Pinecone key.

## OPEN — GUI follow-ups
- [x] **Settings "Storage" groupbox wired in** (2026-07-12) — never-rendered panel now visible; slots click-only-audited; 5 tests; suite 520 passed/2 skipped. Live-pass 7/7 confirmed the whole polish arc in real pixels.
- [ ] Card-image tooltip "Image not available" — re-check with a warm Scryfall image cache (mechanism works, fails soft).
- [ ] Decklist-pane color pips — presentation polish (groups/curve shipped fine).

## OPEN — GUI polish (9-gripe handoff, `../harness/handoffs/mta-gui-polish-2026-07-10.md`)
- [x] **Wave A: GR-1 window sizing + GR-9 labeled Top metric + GR-5 grouped heatmap toolbar** (2026-07-11, branch `bob/bob-20260710-231652-ed02`) — maximize-on-first-launch + persisted/clamped geometry + FlowLayout filter row (1200x700 safe); "Top meta share (<window>)" strip now shows the true meta-share leader; heatmap toolbar grouped Sources|Analysis|Export with wrap, header Refresh → "Reload Tab". 29 new tests; suite 441 passed/2 skipped; refute-council-verified with live screenshots.
- [x] **Wave B: GR-4 auto-load on open + GR-2 heatmap headers (+ legend min-width) + GR-8 low-N cell tinting** (2026-07-11) — CHARTS auto-generates last-used/Meta-Share and MATCHUP DATA auto-loads cache on first show (one-shot guard, no double-fire); matchup columns fill the viewport (0px dead gutter) with unique middle-out-elided headers + full-name tooltips (`gui/widgets/header_elide.py`); legend rebuilt on FlowLayout (tab min-width ~1660→~520px); `theme.winrate_bg_n()` alpha-ramps cell tint by sample size (opaque at N≥20) + low-N legend key + N in tooltips. 31 new tests; suite 472 passed/2 skipped; verifier + refute-council 0/3. Known ceiling: 23 archetype headers can't render full names at any width — unique stubs + tooltips are the escape hatch. Min-height (~1460px) diagnosed to `event_optimizer.py::EventWidget` (un-scrolled, 3 tab levels deep) — fix deferred to Wave C scope decision.
- [x] **Wave C: GR-3 matplotlib chrome + GR-6 My Decks decklist pane + GR-7 drill layout + min-height** (2026-07-11) — compact 32px icon-only chart toolbar (objectName-scoped QSS) + legends outside the axes (entry-per-series, overlap impossible by construction, multi-column at high N) + constrained_layout; My Decks Decklist pane rebuilt (`gui/widgets/decklist_pane.py`): type groups w/ counts, mana-curve mini-bar, pips, card-hover, "(auto-imported)" stripped to tooltip/meta line (DB untouched); boardless puzzles (drill_outs) render a question-card layout (scene hidden, panel ~97% width; board puzzles regression-tested); EventWidget+SettingsTab+DeckAnalyzerTab QScrollArea-wrapped — **MainWindow min-height ~1460px → 746px** (fits 1366x768). 40 new tests; suite 515 passed/2 skipped; verify + refute-council (min-height gap caught, extended, re-verified). **All 9 gripes CLOSED.** Pre-existing bug found (open): settings.py "Storage" QGroupBox never added to a layout — invisible since creation.
- [x] **Follow-up: Storage groupbox orphan fixed + private-corpus gitignore guardrail** (2026-09-22) — the Wave C find is closed by the one missing `outer.addWidget(store_box)` in `gui/tabs/settings.py::_build_ui`; the Storage label + Collect More Data / Refresh / Scan Duplicates buttons now render for the first time. Test pin in `tests/test_settings_deck_analyzer_scroll.py` flipped from documenting the bug to asserting the fix, +3 new tests (tree membership, buttons reachable+wired, label refreshed off placeholder); all 4 verified to fail when the addWidget is reverted. Separately, `.gitignore` now blocks the private paraphrased strategy corpus (`chapin*`, `*_rules_reference.md`, `data/corpus/`) — this repo is public and had no such rule.
- [x] **Test hygiene: debug PNG no longer written into the repo** (2026-09-22) — `tests/test_heatmap_low_n_tint.py` hardcoded `C:/temp/gr8_lowN_render_check.png`, which is *relative* on Linux and so created a literal `C:/` dir in the repo root (and would in the ubuntu-latest CI checkout). New `_debug_png_dir()` keeps `C:/temp` on Windows, uses the platform temp dir elsewhere. Found while verifying the Storage fix.
- [x] **App would not launch without Untapped data — FIXED** (2026-09-22) — the untapped_* tables/views are created only by the Untapped scrapers, never by `init_db`; `LadderMetaTab.__init__`'s eager `refresh()` hit `no such table: untapped_entries`, which propagated out of `MainWindow._build_ui` and prevented startup for any fresh clone. Narrow `_empty_if_untapped_tables_missing` guard on all 8 DB functions in `db/untapped_queries.py` (corrupt DBs still raise). 10 tests; verified against a purpose-built fresh DB.
- [x] **Intermittent full-suite segfault — RESOLVED as a symptom of the above** (2026-09-22) — aborted MainWindow construction orphaned `EventHubTab`'s running worker, whose queued lambda fired into freed memory on a later `processEvents()`. 5 consecutive clean full-suite runs post-fix, 510 passed each (was crashing ~30-50%).
- [x] **Fresh-DB launch regression test** (2026-09-22) — `tests/test_fresh_db_launch.py` (19 tests) constructs every tab + MainWindow against a database built only by `init_db()`, making the one-off audit permanent. Falsifiable (stripping the untapped guard fails exactly LadderMetaTab + MainWindow) and self-checking (a deliberately broken probe target must be reported). ~9s.
- [x] **Worker-lifecycle hardening + launch-path audit** (2026-09-22) — all six `event_optimizer.py` `_done` callbacks guarded against post-teardown widget access; `_all_workers_idle` now scans every `*_worker` attribute (was missing `EventHubTab._mtgo_worker`); `win = ...` moved inside the `try` so a failed construction can't skip the quiesce. Audit probing all 17 tabs against a fresh DB found **no other launch-blocking query** (harness validated against the known bug first). Suite 515 passed. Original details: in `tests/test_event_optimizer_scroll.py`, `win = _build_mainwindow_offscreen()` sits outside the `try`, so a construction failure skips `_quiesce_mainwindow` entirely; and `_all_workers_idle` only scans `_workers`/`_worker` attributes, missing `EventHubTab._mtgo_worker`. Neither bites now that construction succeeds, but both would mask the next such leak.

## OPEN — Puzzles / Training
- [x] **Puzzle Trainer v0 — Track T1: outs-math drills** (2026-07-03) — `drill_outs` category; hypergeometric odds drills grounded in real decklists (`analysis/puzzles/drill_generator.py`, `scripts/seed_drills.py`); new exact-number grader (`grade_number`, `grading_mode="number"`) fixing fuzzy-numeric false positives; "🎲 Outs math" Solve filter. Gates T1-G1 (solver vs independent oracle + scipy) + T1-G2 green; 29/29 puzzle tests. Spec `../harness/specs/2026-07-03-puzzle-trainer-v0.md`.
- [~] **T2 — sim-mined positional puzzles ("how do I win from here")** — miner + Scene exporter + inbox bridge SHIPPED (goldfish slice, 2026-07-03): `mtg-sim/scripts/mine_lethal_puzzles.py` finds play-dependent lethal lines (independent engine oracle, replay-gated), `scripts/import_lethal_puzzles.py` -> `puzzle_inbox`. 42 candidates/500 games; determinism byte-identical. Promote-from-embedded-scene GUI path SHIPPED (`_prefill_from_evidence` + pre-fill kwargs on PuzzleAuthorDialog) — mined `find_lethal` candidates promote straight into a solvable Solve-tab puzzle (pre-filled question/solution/difficulty/keywords). Goldfish-only for now. Later: gauntlet (real-opponent) slice + no-untapped-blocker filter (same pipeline).
- [x] **T3 — Glicko-2 puzzle ratings** (2026-07-03) — `puzzle_ratings` table (entity_type user|puzzle, REAL mu/phi/sigma/matches) + `get_rating`/`upsert_rating` in `db/puzzles.py`; `analysis/puzzles/rating_loop.py` reuses `analysis/ratings.py::_update_rating` (no reimpl), cold-starts puzzle mu from difficulty stars, updates user + puzzle simultaneously; Solve tab shows `Rating <mu>±<phi> (delta)`. Gates T3-G1 (matches `_update_rating` on literal-input reference) + T3-G2 (survives restart) green; 11 tests + GUI smoke; suite 412 passed. Known limit: farmable on re-attempt (IMPERFECTIONS `puzzle-rating-farmable-on-reattempt`). **Puzzle Trainer v0 COMPLETE.**
- [x] **T1.1 — spaced repetition + daily feed** (2026-09-21) — `analysis/puzzles/spaced_repetition.py` + `feed.py`; ladder 1/3/7/14/30/90d derived from `puzzle_attempts` (no table), due-first feed that never repeats a puzzle the same day, daily target (persisted) + streak, deterministic drill auto top-up, Solve header/done state/Keep going; board scroll-wrapped for the 900px gate. 26 tests; 816 green.

## Infra / CI
- [~] **MCP tool: `search_strategy_docs` (Pinecone semantic search)** (2026-06-19, `feat/strategy-doc-search`) — 5th MCP tool over `../mtg-sim/docs/` via Pinecone integrated inference; chunking + adapter + ingest CLI + graceful degradation; 382 tests green offline. **Live ingest/query gate NOT yet run — blocked on a Pinecone API key** (add to `config.ini [pinecone]`, run `scripts/ingest_strategy_docs.py`, then `tests/test_strategy_search_live.py`). See NEXT_STEPS.md.
- [x] **CI: retire unprovisioned self-hosted jobs** (2026-06-18) — `gui-imports` moved to hosted `ubuntu-latest`, runs on push, headless PyQt6 import check (Python 3.12, `QT_QPA_PLATFORM=offscreen`); `predictions-gate` removed (needs local DB). Self-hosted runner dependency dropped.

## OPEN — Event Discovery
- [x] **Event Finder UX overhaul** (2026-06-04, branch `feat/event-finder-ux`) — numeric sort on Distance/Entry; new Time column from `scheduledStartTime`; Date column shows "Sat Jun 7" with ISO sort; new "When" filter (`Next 2 wk / 4 wk default / 8 wk / 6 mo / All upcoming`); 300 mi radius option + API limit 500; RCQ row tint replaces foreground accent; right-click row → Open in Google Maps (uses new `venue { city state }` GraphQL field); all filters persisted to `tabs.event_finder.*` UIState keys. 26 new tests; 328/328 green. Plan: `docs/superpowers/plans/2026-06-04-event-finder-ux-fix.md`.
- [x] **Event Finder bookmarks + calendar export** — Scope B from the 6/4 brainstorm. Bookmarks + status/notes (`db/event_hub_db.py`, Event Hub sub-tab) shipped 2026-06-04; the `.ics` export was made RFC 5545-valid 2026-09-22 (TEXT escaping, DTSTAMP per VEVENT, 75-octet folding, `write_ics(newline='')` for the CR CR LF Windows text mode was writing). 12 tests. CSV export not built — the gauntlet CSV button is a different export.
- [ ] **Event Finder dashboard** — saved searches + background polling + Tournament Prep integration. (Scope C from the 6/4 brainstorm; deferred.)

## OPEN — Deck Intelligence
- [ ] Meta clustering by playstyle

## OPEN — Query & Discovery
- [x] **MCP server** (2026-06-11, branch `feat/mcp-server`) — `mcp_server/` exposes the meta DB as four read-only, agent-callable tools over FastMCP/stdio (`list_decks`, `get_matchup`, `get_field_position`, `search_matchups`), wrapping `analysis/win_rates.py`. Explicit win-rate **provenance** (real melee.gg vs placement-proxy `source` field, real preferred, data-quality notes preserved); self-correcting deck-name resolution via `analysis.archetypes.normalize` (unknown → structured `deck_not_found` + fuzzy suggestions). Registered via project-scope `.mcp.json`. 9 tests; 347/347 green. README: `mcp_server/README.md`. NEXT (deferred): Pinecone-backed `search_strategy_docs` semantic search over the mtg-sim doc corpus.
- [x] **Card-name decklist search (exact + multi-card AND/OR)** — shipped 2026-04-21 (`b47780a` AND via one EXISTS per name, `a0ef161` OR via a single EXISTS + IN) in the Search tab's Deck Search; exact case-insensitive names, both clauses combine. Verified + pinned by test 2026-09-21 (`test_search_deck_sql_card_filters_and_or`).
- [x] **Global "All Formats" option everywhere** (2026-05-14) — `analysis.win_rates.is_all_formats()` helper rolled across 7 analysis sites + 2 GUI inline-SQL sites

## OPEN — Testing & Iteration
- [ ] Card swap rationale tracker (why you changed cards)
- [x] **Matchup hypothesis tracker** — `db/hypotheses.py` + `gui/tabs/hypotheses.py` (Tournament Prep sub-tab): log a matchup prediction, validate it against the personal match log. Shipped; 0 hypotheses logged so far.
- [ ] Gauntlet builder (auto top decks to test against) -- built in PR #51 (Tournament Prep > GAUNTLET), awaiting merge
- [ ] Test recommendation engine
- [ ] Testing insights from logged matches

## OPEN — Match Logging Enhancements
- [x] **Track record by event type** (2026-05-14) — Match History sub-tab shows per-category breakdown (Ranked Bo3 / Ranked Bo1 / Unranked / Limited / Other) with filter dropdown
- [x] **Mulligan analysis from logged matches** (2026-05-14) — `db.match_games.keep_stats_for_deck` aggregates keep-7 / mull-to-6 / mull-to-5 / mull-to-4 buckets with per-bucket WR; surfaced in Match History sub-tab with reliability coloring + actionable warning
- [x] **Canonical vs Actual SB plan diff** (2026-05-14) — `analysis.sb_plan_diff.compare_match_to_canonical` shows IN-match % colored by reliability under each plan line in Match Detail panel
- [ ] Trend analysis: personal WR over time, improving/declining matchups
- [x] **Integration with SB advisor** (2026-09-28) — Match Log 'Matchup spread' card (`gui/widgets/matchup_spread_card.py` over `analysis/personal_spread.py`): KPIs + per-opponent record, advice only at 5+ games, Competitive/All, unknown opponents unrated
- [x] **Dashboard KPI strip** (2026-09-28) — 'your record' strip under the summary bar (`personal_kpis`), follows format + timeframe

## OPEN — MTGO Local Integration (spec `../harness/specs/2026-09-27-mtgo-match-import.md`)
- [x] **Import local MTGO matches into match_log** (2026-09-27, branch `feat/mtgo-match-import`) — `scrapers/mtgo_log_parser.py` + `scrapers/nrbf.py` + `scripts/import_mtgo_matches.py` (dry-run default). Live `--commit` awaiting sign-off.
- [x] **Live-DB commit** (2026-09-27) — 402 rows after a backup; casual included, labeled `MTGO Casual`. Re-run any time: `python -m scripts.import_mtgo_matches --commit` (idempotent)
- [x] **Auto-snapshot** (2026-09-27) — `scrapers/mtgo_snapshot.py` + `gui/mtgo_snapshot_watcher.py` (every 10 min while the GUI is open), captures in `E:\mtg-data\raw\mtgo`
- [ ] **Auto-import** — run the importer after each snapshot (DB write path: needs sign-off)
- [x] **MTGO replay viewer** (2026-09-28) — Match Log right-click -> Watch replay; play-by-play for every MTGO match, board for captured sessions (`analysis/mtgo_replay.py`)
- [ ] **MTGO replay notes** — notes/marks keyed to mtgo_match_id (new write path: sign-off)
- [x] **Puzzle real-opponent slice** (2026-09-29) — NOT from MTGO frames (no MTGO game reaches 0 life; all concede) but from sim games vs the real field: `../mtg-sim/scripts/mine_gauntlet_puzzles.py`, 17 clean puzzles (real blockers, survive best blocks, no answer in the revealed hand)
- [ ] **MTGO "decisive turn" puzzles** — real boards at the turn the opponent conceded; your line as the (self-graded) reference answer
- [ ] **Archetype alias typos** — scraped labels like "Izzet Pheonix" split one deck across names; add aliases in `analysis/archetypes.py`

## OPEN — MTGA Live Integration (next: 5/16 chain)
- [x] **Auto-import MTGA Player.log into match_log** (2026-05-14) — wired into M/W/F pipeline + auto-sync on GUI launch + 30s live-tail QThread
- [x] **Per-match SB plan extraction** (2026-05-14) — `match_log_sb_plans` from SubmitDeckReq events, alt-art collapsed at name level
- [x] **Per-game stats** (2026-05-14) — `match_log_games` with life endpoints, mull-to, turn count, close/blowout classifier
- [x] **Auto-create saved deck on unknown match** (2026-05-14) — alt-art-safe grpId/name overlap classifier with 70% threshold; creates `<archetype> (auto-imported YYYY-MM-DD)` deck when no existing match clears threshold; sideboard auto-fill on creation + on opportunistic backfill
- [x] **Turn-by-turn replay viewer** (2026-05-14, v0.6) — `analysis/replay_transcript.build_transcript` walks gameStateMessage.annotations + ClientToGREMessage; covers opening hand, mulligans, draws, surveils, scry top/bottom, lands played, casts with countered-target attribution via look-ahead, abilities + targets, declared attackers/blockers, damage, tokens, life trajectory
- [x] **Auto-cache replay transcripts before MTGA log rotation** (2026-05-22) — `gui/mtga_log_watcher.py::_build_missing_transcripts` runs after every parse + once at startup. Eagerly calls `build_transcript` for every completed match in the current rotation window that lacks `data/match_replays/<arena_match_id>.json`. Skips in-progress games. Closes the silent failure mode where the user lost replays because the lazy "Watch replay" path was the only thing that ever wrote a cache.
- [x] **Replay-viewer M1: event-stream data layer** (2026-05-22) — `analysis/replay_events.py::build_event_stream` extracts a flat events[] list with phase/step/priority/stack/board_diff/revealed_cards/shuffle_cause coverage. match_meta header with per-game decklists + key_events_by_turn. schema_version + self-describing capabilities block enable safe migration. Watcher invokes both builders. CLI dump at `scripts/replay_event_dump.py`. 25+ tests covering all M1 acceptance gates including surveil_top/surveil_gy distinction. Zero GUI changes — data layer only. Data contract locked in for future Odds Engine.
- [x] **Replay-viewer M2: full-depth viewer window** (2026-05-24) — `gui/widgets/replay_viewer_window.py` (QMainWindow): left timeline tree (Game→Turn→Phase→Step→Event) + lazy `QAbstractTableModel` event table + kind-filter chips + search proxy + right detail tabs (Event Details / Stack / read-only Notes) + card preview + Jump-To menu + nav buttons + bottom controls (board panel is an M3 placeholder; speed/Animate are M5 placeholders). Qt-free view-model logic in `gui/replay_view_model.py` (fully unit-tested). "Watch (Full)" / "Watch (Classic)" split button from Match History with persisted mode (`tabs.match_history.replay_viewer_mode`). 35 new tests; 270/270 green. Plan: `docs/superpowers/plans/2026-05-23-replay-viewer-m2.md`.
- [x] **Replay-viewer M3: board state panel** (2026-05-25) — `analysis.replay_events.replay_board_at(events, seq)` (per-game zone reconstruction from `board_diff`, never stored) + `gui/widgets/replay_board_panel.py::ReplayBoardPanel` (two-row board: life/mana + Hand/Lib/GY/Exile counts + battlefield thumbnails via card_image_cache + current-card highlight + Show-Board-Changes + hover-full-image via generalized `card_tooltip.install_card_hover`). Driven from `_select_seq`. Built subagent-driven over 5 TDD tasks; 14 new tests; 285/285 green. **Deferred (not in the M1 data contract):** tap rotation, +1/+1 counters, attached auras, combat highlighting (opp combat absent), lands/creatures split — these need an M1 extractor extension and are M4/future. Plan: `docs/superpowers/plans/2026-05-24-replay-viewer-m3.md`.
- [x] **Replay-viewer M4: review annotation** (2026-05-25) — editable per-replay notes persisted to a new `match_log.replay_notes` column (JSON `{text, marks}`, keyed by arena_match_id, stub-row created if the match isn't in the log); ★ Mark-important event toggle (marks feed the Jump-To menu); Markdown export of a replay review (`gui/replay_view_model.replay_markdown`). Event search / kind chips / Jump-To were already shipped in M2. Built subagent-driven over 6 TDD tasks; 15 new tests; 300/300 green. Plan: `docs/superpowers/plans/2026-05-25-replay-viewer-m4.md`.
- [ ] **Replay-viewer: retire classic dialog** — remove the "Watch (Classic)" button + `gui/widgets/replay_transcript_dialog.py` once Full has been the default ~1 week with no regressions (Full shipped 2026-05-24 → revisit ~2026-06-01). **BLOCKED as of 2026-09-22:** the gate says "no regressions" but the M2 AND M3 manual smoke checklists are still outstanding, so Full has never been human-verified — deleting the fallback first is the wrong order. Scope is UI-only: `analysis/replay_transcript.py` stays (the MTGA watcher calls `build_transcript` for every match; the puzzle scene builder reads that cache).
- [x] **M1 data-quality fix (gates board zone-counts + tap/counters/auras)** — game_num oscillation **DONE** (2026-06-16, `feat/replay-match-scoping`, commit d8963c4): `build_event_stream` now scopes to the target `arena_match_id` region + `SCHEMA_VERSION` 1→2 to rebuild stale caches. **Zone-tracking DONE** (2026-06-18, `feat/replay-zone-tracking`): MTGA sends mostly partial `GameStateType_Diff` messages (1395:5) but the code treated each `zones[]` as a full snapshot → ~50k spurious evictions/match. New pure `reconcile_zones()` reconciles per `zoneId` only for present zones (draw = MOVE), with hidden-zone cards attributed to the zone owner so both seats' counts are accurate; `SCHEMA_VERSION` 2→3 + `zone_counts` cap; board panel shows all zone counts. 11 tests; 364 green. Plan: `docs/superpowers/plans/2026-06-18-replay-zone-tracking-fix.md`. **Still deferred** (absent from the data contract): tap/counters/auras/combat — an extractor extension for the M-future Odds Engine.
- [ ] **Replay-viewer M-future: Odds Engine** — analysis/deck_odds.py + out_calculator.py + line_ev.py consuming the events[] data contract; right-side Odds tab in replay viewer + live overlay mode mirroring Untapped.gg. Deferred — separate spec + plan when ready to start.
- [x] **Rank progression tracking** (2026-05-14) — `rank_snapshots` table + `analysis.rank_tracker.capture_current_rank()` + Dashboard rank label with clickable chart popup + dedup-on-insert
- [x] **Crash logger** (2026-05-15) — `gui/crash_handler.py` with sys.excepthook + qInstallMessageHandler writing to `logs/gui_crash_*.log` and `logs/qt_msgs_*.log`; QApplication-instance guard prevents C++ abort path on early-failure modals
- [x] **Transparent overlay for MTGA** (2026-05-15) — frameless always-on-top + WA_TranslucentBackground + conditional WindowTransparentForInput when locked; Win32 RegisterHotKey listener for true global Ctrl+Shift+M / Ctrl+Shift+L / Ctrl+Shift+Q; horizontal 240×44 compact pip at bottom-right with click-anywhere-to-expand; foreground watcher auto-shows when MTGA or meta-analyzer has focus, auto-hides on alt-tab elsewhere; deck dropdown + matchup dropdown with Auto fallback; record vs archetype + per-game chips; cards-seen-vs-archetype aggregated; notes panel (saved_sb_plans.notes); decklist quick-reference; opacity slider; 8+ state slices persisted
- [x] **Google Maps deeplink for events** (2026-05-17) — right-click event row in Event Hub RCQ search → "Open store in Google Maps" → URL built from `store + lat,lng` (already in event dict). No API key; uses `maps.google.com/maps/search/?api=1&query=`. `gui/tabs/event_hub_tab.py::SearchView._open_in_maps`.
- [x] **Single-instance enforcement** (2026-05-16) — `gui/single_instance.py::SingleInstanceLock` wrapping `QLockFile` with 30s stale-lock TTL; 2nd-launch attempts get a `QMessageBox` and exit; crash-recovery verified end-to-end (Ctrl+C kill + relaunch shows refusal; 31s wait clears stale lock). 6 unit tests.
- [x] **Crash handler BaseException fix** (2026-05-17) — defensive wrappers in `gui/crash_handler.py` changed from `except Exception` to `except BaseException` so KeyboardInterrupt + SystemExit raised inside Python 3.13's buggy traceback formatter (when SIGINT arrives mid-format) don't propagate. 3 regression tests.
- [x] **Thread lifecycle audit** (2026-05-15) — 4 real bugs: dead-coded closeEvent in main_window.py:357 (watcher.stop never ran), tournament_prep.cleanup walked only 2 of 6 sub-tabs, hypotheses + prep_checklist used pre-Qt-6.10 raw blockSignals pattern; all fixed
- [x] **Responsiveness profiling** (2026-05-15) — `_refresh_orphan_banner` cache+invalidate, Watch Replay async via DataLoadWorker, recent-matches table wraps populate with setUpdatesEnabled(False)+setSortingEnabled(False)
- [x] **Force-quit + smart-X-button** (2026-05-15) — Ctrl+Shift+Q global hotkey (Win32 + local ApplicationShortcut fallback), `closeEvent` checks `tray.isVisible()` before hiding; prevents zombie process accumulation when tray icon is hidden
- [x] **UIState atomic-write robustness** (2026-05-15) — switched from tmp+replace (was leaving leftover tail bytes corrupting preferences.json) to truncate+write+fsync with re-read+merge of non-ui_state keys

## OPEN — Puzzle Tool (RC training)
- [x] **Phase 1 — Solve mode + hand-authored seeder** (2026-05-16) — `db/puzzles.py` schema + CRUD, `analysis/puzzles/scene_builder.py`, `gui/widgets/puzzle_scene.py` MTGA-style renderer, `gui/widgets/card_image_cache.py` Scryfall JPEG cache, PUZZLES top-level tab. `scripts/seed_puzzles.py` with 3 hand-authored puzzles + `_card()` assertion against `card_data` so invented cards can't ship.
- [x] **Phase 2 — Scanner + Inbox + Author + Match-History right-click** (2026-05-16) — `analysis/puzzles/scanner.py` walks `data/match_replays/*.json` with 3 heuristics (find_lethal / stabilize / simplified-tempo); regex matches the real transcript format (`You life: 20 → 18 (-2)` and `<OppName> life: ...`). `gui/widgets/puzzle_author_dialog.py` reused by Inbox-promote AND Match-History right-click. PUZZLES tab restructured to `Solve | Inbox` sub-tabs.
- [x] **Phase 3 — Keyword + LLM graders** (2026-05-17, 5 days early vs 5/22 plan) — `analysis/puzzles/graders.py` with `grade_keyword` (rapidfuzz threshold 80, typo-tolerant), `grade_llm` (inline Anthropic claude-haiku-4-5, ~$0.001/grading), and `grade()` dispatcher with fallback chain (llm → keyword → self). Verdict appears as colored chip below author's solution on Reveal; self-grade ✓/✗ buttons remain as override.
- [x] **5 real-data puzzles seeded from cached replays** (2026-05-17) — `scripts/seed_real_puzzles.py` references real `arena_match_id`s (Opponent A + Opponent B), uses verified cards from Tokyo Prowess (saved_decks.id=17), all with `grading_mode='keyword'` so Phase 3 graders auto-grade. `scripts/enrich_puzzle_notes.py` patches notes with GY state + card abilities (until Scene gets a graveyard field).
- [ ] **Phase 4 — Sharing format** (JSON import/export of puzzles) — deferred
- [ ] **Scene enhancement: graveyard zone** (data + render) — currently captured in notes text only

## OPEN — Tournament System
- [ ] Pre-event prep mode (deck + SB guide + expected meta)
- [ ] Round tracking during event
- [ ] Post-event analysis (expected vs actual matchups)
- [ ] Blocking/teammate support math

## OPEN — UI/UX
- [x] **Recent Top Finishes listed a day's results backwards** (2026-09-22) — 4th above 1st.
      Query was correct; the Date-column re-sort scrambled same-day ties because Qt's sort is
      unstable. Placement folded into the date sort key. 5 tests. Found by driving the Dashboard
      against a populated DB instead of an empty one.
- [x] **Icons on the named text-only buttons** (2026-09-22) — 3 of the 5 surfaces the item
      listed already had icons; SearchTab (h2h + search) and the vs-field Recalc button did
      not, and now do. 5 tests, including pins on the already-done tabs.
- [ ] **Icons on the remaining ~32 buttons** — HeatmapTab (8), MyDecksTab (13), SettingsTab
      (11). Not part of the original item and a real design decision: HeatmapTab's toolbar
      was deliberately grouped in Wave A, and icon choice can't be verified headlessly.
- [x] **Dashboard empty-state polish** (2026-09-22) — the three panels rendered as blank 0-row
      tables on a never-scraped database (verified against a fresh `init_db()` DB). Each now
      swaps in a `theme.empty_state_label` when it has no rows, with separate Win Rate copy for
      "filtered out by the 15-appearance floor" vs "no data at all". 9 tests. Heatmap already
      had empty states and needed no change.
- [x] **Chart empty states** (2026-09-22) — the charts were never blank, but said nothing
      actionable and (on CHARTS) blamed the user's selection for what is usually an empty
      database. `chart_canvas._no_data_hint()` appends advice branched on whether `events`
      has any rows. 7 tests.
- [ ] **Basic/Pro progressive disclosure: verify + test what already shipped** — `9e6bcda`
      (2026-07-01) put a Basic|Pro header toggle, a Pro-only tab set
      (LADDER/SIMULATE/PREDICTIONS/CALIBRATION/HYPOTHESES), a META reorder and a dismissible
      Dashboard banner on `main`. It was undocumented until 2026-09-22 (now in CLAUDE.md §6),
      its commit says "visual check pending", and it had **zero test coverage**. Tests SHIPPED
      2026-09-22 (`tests/test_basic_pro_disclosure.py`, 14 tests, falsifiable). **Remaining: the
      visual checklist in NEXT_STEPS** — needs a GUI session, and includes the fresh-install
      Basic default (the only item needing a throwaway DB).
- [ ] Interaction speed (filters update in place)

## OPEN — Format Expansion
- [ ] Premodern support
- [ ] Format-specific banned lists + archetype dictionaries

## OPEN — Team Collaboration
- [ ] Export/import gauntlet results as JSON (share on Discord)

## OPEN — Packaging
- [ ] PyInstaller .exe packaging + clean machine testing

---
---

## COMPLETED

### 2026-09-27 — MTGO local match import (dry-run + tested write path)
- Three MTGO sources merged per match: `mtgo_game_history` (.NET BinaryFormatter, read by the new `scrapers/nrbf.py`) for result/format/event/round, `Match_GameLog_*.dat` for per-game winner/play-draw/mulligans/turns/cards seen, `mtgo.log` for exact 75s. Opponent + own archetype from cards seen via `analysis/observed_deck_classifier.py`. Gates on the 443-file corpus: parse 100%, score cross-check 378/378, .dat vs history 0 conflicts, 415 decided matches. Ideas from github.com/mymtgo, no code copied.

### 2026-09-21 — Puzzle Trainer T1.1 (spaced repetition + daily feed)
- Spec + plan in `docs/superpowers/`. Schedule is a pure function of the attempt log; feed serves overdue reviews first, then new, up to the daily target, topping up outs drills deterministically. Solve tab: target spinbox, `Today n/N · due · new · streak`, done state + Keep going. Fixes: guarded slot (PyQt6 aborts on raising slots), board in a QScrollArea.

### 2026-09-21 — Live-DB test guard
- `tests/conftest.py::_no_live_db`: empty tmp DB for every test unless `@pytest.mark.live_db`; sweeps import-time `CENTRAL_DB_PATH` copies in and out. 15 silent live-DB readers + 3 silent skips made explicit (21 marked); drill determinism test snapshotted. 789 green, 0 skipped.

### 2026-09-21 — Date-normalization sweep (NEXT_STEPS #6)
- Every inline `CASE WHEN instr(date,'/')` copy -> `db.helpers.SQL_NORM_DATE`; `since`/bucket literals to ISO; `card_adoption` Python buckets, `search` inputs, `cross_source_dedup._normalize_date`, `win_rates._parse_match_date` follow. Dead `field_optimizer._legacy_unused_compute_deck_ev_moved_to_deck_ev_module` removed. `tests/test_date_normalization_sweep.py` (18).

### 2026-09-21 — UIState test-leak fix + backfill ImportError + stdio sweep
- [x] `gui/state.py` — `_FILE_LOCK`, atomic `.tmp` + `os.replace()`, `cancel_all_pending()`; `tests/conftest.py` autouse guard; `preferences.json` restored.
- [x] `scrapers/backfill.py` — unused `HEADERS` import (broken since a397da8) removed; `tests/test_scraper_imports.py`.
- [x] `db/helpers.py::force_utf8_stdio()` at `main.py`, `scrapers/mtgmelee_scraper.py`, `scripts/analyze_duplicates.py`, `scripts/backfill_fingerprints.py`, `scripts/sync_archetypes.py`, `analysis/query.py`; `fill_database.py` + `run_fill_from_prefs.py` delegate; `tests/test_stdio_hygiene.py`.

### 2026-09-21 — CHAPIN Task 3 (Bo3 match math)
- [x] `analysis/match_math.py` — `match_winrate`, `implied_q` (closed form), `required_q`; pure, no I/O, does not import `analysis/chapin.py`.
- [x] `analysis/deck_ev.py` — `use_match_math` flag (default off), per-row `math`/`p1`/`implied_q`/`required_q_for_even`, `_game_one_prior()` from `match_log` -> `g1_prior`.
- [x] `gui/widgets/deck_ev_widget.py` — 'Q for 50%' column (under-50% rows only, tooltip), G1 prior + math-path note in the subtitle.
- [x] `tests/test_match_math.py` (24) — worked cases, round-trips, boundaries, unreachable target, both `compute_deck_ev` paths with stubbed collaborators, widget column.

### 2026-09-21 — CHAPIN Task 2 (conversion ratio + Cascade)
- [x] `analysis/conversion.py::conversion_by_archetype` — ported from `scripts/data_health_report.py` (digit-identical), `events_total`, `SQL_NORM_DATE` window, Wilson CI.
- [x] `analysis/meta_scoring.py` — optional `conversion` axis -> `Cascade`; `score_standings(conversions=)`; old behaviour pinned by tests.
- [x] `gui/tabs/dashboard.py` — conversions in `_load_panel_data`, Status tooltip (`_status_tooltip`).
- [x] `scripts/data_health_report.py::conversion` delegates to the module.

### 2026-09-20 — Data pipeline Bug 3 / CHAPIN Task 1 (per-format freshness guard)
- [x] `db/helpers.py`: `normalize_event_date()` + `SQL_NORM_DATE` (ISO for `YYYY-MM-DD` / `dd/mm/yy` / `dd/mm/yyyy`); `analysis/deck_ev.py` refactored onto it (byte-identical output).
- [x] `analysis/data_health.py`: `format_freshness()` / `classify()` / `describe_freshness()` — MAX over normalized dates, junk rows ignored, injectable `con`/`today`.
- [x] `gui/tabs/dashboard.py`: freshness chip (`_freshness_chip`) + dead-data banners on all three panels and the chart (`_stale_banner_text`, `_apply_freshness`); computed in the panel worker. `theme.ERR_BG` added.
- [x] `db/scrape_state.py` (Qt-free, per-format, old shape compatible); `gui/tray_icon.py` delegates; `scripts/run_fill_from_prefs.py::record_format_outcomes` records per-format status.
- [x] `analysis/win_rates.py::_archetype_trend_from_matches` honours `is_all_formats` (fixes `test_regression_archetype_trend_all_returns_data`).
- [x] Tests: `test_data_health.py` (23), `test_dashboard_freshness.py` (4), + driver + fallback tests. Suite 568 green.

### 2026-09-20 — Data pipeline Bug 1 (silent format default) + UIState clobber
- [x] `db/helpers.py::load_active_formats` + `DEFAULT_FORMATS`; `fill_database._load_formats` and `scripts/run_fill_from_prefs.load_formats` delegate; loud warning names the reason on every fallback.
- [x] `gui/state.py::UIState._save_now` — disk is the source of truth for non-`ui_state` keys; launch snapshot only as unreadable-disk fallback (was reverting Settings' saved formats / writing `ui_state`-only files).
- [x] `scripts/run_fill_from_prefs.py` — in-place UTF-8 `reconfigure()` (import no longer closes a caller's stdout).
- [x] `tests/test_active_formats.py` (9) + 2 UIState clobber tests.

### 2026-09-20 — Data pipeline Bug 2 (Scryfall JSONL) + backfill stdio crash
- [x] `scrapers/scryfall.py`: `_pick_bulk_download` / `_stream_to_json_array` / `_ProgressReader`; on-disk JSON array unchanged for `_build_bulk_cache` + `enrich_cards`.
- [x] `fill_database.py`: `_run_optional()` around Scryfall steps; `_force_utf8_stdio()` reconfigures in place (was closing the shared buffer via orphaned-wrapper GC).
- [x] `tests/test_scryfall_bulk_download.py` (8) — new/legacy/neither index keys, gz-JSONL round-trip, legacy copy, truncated-stream leaves prior file intact, `main()` continues past Scryfall failure, stdio buffer stays open.

### 2026-09-22 — Populated-DB correctness pass

Driving real data through paths that had only ever been checked against an empty
database. Both finds were invisible to every prior headless check because an empty
DB renders them identically to "no data".

- [x] **Recent Top Finishes listed a day's results backwards** — Qt's unstable sort
      re-ordered same-date ties after `setSortingEnabled(True)`; fixed by folding
      placement into the Date column's sort key. `tests/test_dashboard_recent_order.py`
      (5 tests).
- [x] **Top-8 rate was not a rate** — numerator counted all appearances with
      `placement <= 8` while the denominator counted only appearances in events whose
      recorded field reached 8th, so the ratio spanned two different sets. Produced
      **142%** on real standings, **92% where the truth was 50%** on a mixed field, and a
      confident **0%** for an archetype that had made the cut in every event it played.
      Rendered verbatim by `meta_table.py` and plotted as a "Top 8 Rate %" chart series.
      Numerator now restricted to the measurable set; `None` (the sentinel the
      match-derived paths already emit) when nothing is measurable.
      `tests/test_top8_rate.py` (7 tests). Also guarded the one display site,
      `analysis/query.py:216`, that would have raised `TypeError` on the sentinel.
- [x] **Burn spells invisible to every deck-evaluation engine** — `blunders.py`,
      `chapin.py` and `deck_roles.py` each tested for the literal substring
      `"deals damage to target"`, which cannot match real oracle text (the amount sits
      in between: *"deals 3 damage to any target"*). A burn deck therefore reported
      **0 interactive spells** and scored **0.0 on Chapin Answers**. All three engines
      had zero test coverage. Fixed with one shared predicate,
      `analysis/card_text.py::is_damage_removal`. A repo-wide sweep found a fourth copy in
      `gui/widgets/archetype_detail.py:721` (Tech Choices role grouping).
      `tests/test_damage_removal_detection.py` (19 tests) is the first coverage any of them
      has had.
- [x] **A format's most-played deck was labelled "Fringe"** — `classify_status`'s three
      specific rules all require an extreme win rate, so any deck with a big share and an
      ordinary 48-54% win rate fell through to the catch-all. The code contradicted its own
      docstring and the Dashboard legend, which both define Fringe as LOW share. Added a
      fifth label (`_ESTABLISHED`) for that cell plus the matching legend line.
      `tests/test_meta_status_labels.py` (37 tests). `meta_scoring` had no coverage either.
- [x] **Prep Checklist could never flag a sideboard GAP** — `get_meta_standings`' default
      placement path never emitted `meta_share` (only its sparse-data fallback did), so
      `prep_checklist.py`'s `.get("meta_share", 0)` always read 0, the Meta % column showed
      0.0% for every opponent and the `>= 5% -> GAP` branch was unreachable. Fixed at the
      root so both standings paths agree. `tests/test_meta_share_on_standings.py` (6 tests).
- [x] **Self-inflicted regression caught pre-release** — the new `top8_rate=None` sentinel
      put a None in the standings sort key, raising TypeError whenever two archetypes tied
      on `avg_points`. The 637-green suite did not catch it; an audit of all 20 `top8_rate`
      uses did. Unmeasurable now sorts last. +2 tests.
- [x] **Equilibrium button failed on every fresh install** — `nash_equilibrium`'s scipy
      import sat outside the `try` that holds its documented replicator fallback, and scipy
      is not in requirements.txt. Moving the import inside the try made the intended
      behaviour reachable. `tests/test_nash_scipy_fallback.py` (5 tests). Declaring scipy as
      a dependency is left as a product decision — the codebase treats it as optional.


### 2026-05-14 / 2026-05-15 — MTGA Live Import + Match History + Replay Viewer
**Huge build day. RC DC 14 days out. Everything below shipped in one session.**

- [x] **MTGA Player.log auto-import** — `scrapers/mtga_log_parser.py` migrated from `save_match` -> `db.match_log.resolve_and_save` with `source='mtga_log'`, auto-classified `my_deck_id`, `opp_grp_ids_json` for future re-classification. Wired into M/W/F pipeline.
- [x] **classify_opponent_deck SQL fix** — was referencing non-existent `dc.card_name`; now JOINs `cards` table for `c.name`. Backfilled 15 historical rows with real archetypes.
- [x] **classify_my_deck schema fix + alt-art bug** — was querying `card_data.arena_id` which doesn't exist in production (lives in `untapped_card_db.grpid`); also fixed name-overwrite bug for basic lands. Rewrote name-based comparison, alt-art-safe.
- [x] **`analysis/auto_save_deck.find_or_create_deck`** — when classifier returns None, auto-creates `<archetype> (auto-imported YYYY-MM-DD)` deck. Skips Limited + <20 unique grpids. Sideboard auto-populated from connectResp.deckMessage.sideboardCards. Backfilled 4 pre-fix decks (Dimir Aggro, Izzet Looting, Bant Rhythm, Esper Pixie).
- [x] **`db/match_sb_plans.py`** — per-match SB plan extraction from SubmitDeckReq events. Diff at card-name level (alt-art swaps net to zero). 17 plan rows backfilled across 14 multi-game matches.
- [x] **`db/match_games.py`** — per-game stats (life_min/end, mull_to, n_turns) + `classify_game(stat, my_won)` returning close/blowout/normal from winner's perspective. 57 stat rows backfilled. `keep_stats_for_deck` aggregates mull buckets.
- [x] **Match History sub-tab** (`gui/widgets/deck_match_history.py`) — 5th sub-tab on My Decks deck-detail panel. Horizontal QSplitter: Recent Matches left, Match Detail right. Summary header + per-category breakdown + filter dropdown (default "Ranked (any)"). Matchup aggregation table. Recent-matches list (top 50). Click a row -> per-game W/L/class/turn/mull/life + SB plan diff + Watch Replay button.
- [x] **`analysis/replay_transcript.build_transcript`** (v0.6) — cached file-per-match transcript at `data/match_replays/<arena_match_id>.json`. Walks gameStateMessage.annotations (ZoneTransfer/AbilityInstanceCreated/PlayerSubmittedTargets/DamageDealt/TokenCreated/CounterAdded/Scry/RevealedCardCreated) + ClientToGREMessage (MulliganResp/SubmitAttackersReq/SubmitBlockersReq). Resets instance_to_grpid + current_turn + prev_life on game change (Arena reuses instance IDs).
- [x] **Counter-spell target attribution via look-ahead** — track pending_counters as (name, turn_entry, action_idx); on Countered event, pop and mutate earlier cast line in-place to append "-> targets: X". Both lines remain.
- [x] **Scry top/bottom resolution** — details.topIds/bottomIds resolved to card names ("scry 1 -> top: Kaito, Bane of Nightmares").
- [x] **`gui/widgets/replay_transcript_dialog.ReplayTranscriptDialog`** — popup QDialog with monospace QTextEdit; HTML coloring for life changes; Refresh-from-log button.
- [x] **`analysis/sb_plan_diff.compare_match_to_canonical`** — fuzzy archetype matching (exact -> normalized -> first-word with W/U/B/R/G excluded); per-transition cards-followed/missing/unplanned with IN-match % colored.
- [x] **Mulligan analysis UI on Match History** — keep-7/mull-to-6/mull-to-5/mull-to-4 buckets with reliability coloring. Yellow warning when mull-to-6 has n>=3 AND WR<30%.
- [x] **3-layer MTGA freshness** — ↻ Sync MTGA button on Match Log toolbar + auto-sync on GUI launch (QTimer.singleShot(500)) + 30s live-tail QThread (`gui/mtga_log_watcher.py`). Clean shutdown via closeEvent. Effective latency: 30s from match end to Match History appearance.
- [x] **`db/rank_snapshots.py`** + **`analysis/rank_tracker.capture_current_rank`** — scans both Player.log + Player-prev.log (older first so latest wins) for rank objects; dedup'd on insert (only inserts when class/level/wins/losses actually changed). Captures constructed + limited.
- [x] **Dashboard rank label** — `⚔ MTGA: Platinum 3 (25-28)` (ranked-only constructed W-L). Underlined + clickable; opens `RankProgressionDialog` with matplotlib chart (tier-name Y-axis ticks, format dropdown). Click refreshes the label first.
- [x] **Spicerack HTTP 400 fix** — title-case `Standard`/`Modern` at API boundary so either casing works from callers.
- [x] **Untapped pipeline expansion** — meta_scraper + matchup_scraper + replay_fetcher (--top 50) + mtga_log_parser + capture_current_rank + populate_for_all_local_replays wired into M/W/F pipeline.
- [x] **Mythic decklist ingestion** — `db/untapped_decklists.py` schema + extract_decklist_from_replay + resolve_grpids + populate_for_short_ids + populate_for_all_local_replays. Ladder sub-tab gets ↻ Cache local + ↻ Pull current top 30 buttons + decklist panel below leaderboard + right-click Save to My Decks.

### 2026-05-13 — Match Log Variant Tracking + Timeline Panel
- [x] `deck_variants` table + 5 additive columns on `match_log` (`my_deck_id`, `my_variant_hash`, `opp_grp_ids_json`, `source`, `backfill_status`) + `arena_match_id` for Untapped dedup
- [x] `analysis/wilson.py` — Wilson score interval + validated / promising / noisy classifier
- [x] `analysis/my_deck_classifier.py` — overlap-score classifier mapping grpIds -> saved_decks.id
- [x] `scrapers/untapped_match_log_writer.py` — ingest MTGA replays into match_log (M/W/F pipeline)
- [x] `scripts/backfill_match_log_decks.py` — auto-resolve historical orphan rows by archetype + date proximity
- [x] `gui/widgets/variant_timeline_panel.py` — per-variant match count, WR, Wilson flag, card-swap delta
- [x] Layout B Option C — right panel replaced by VariantTimelinePanel; orphan banner + OrphanResolverDialog
- [x] Match dialog refactored to saved-deck dropdown via `db.match_log.resolve_and_save()`

### 2026-05-13 — GUI Quick Wins (palette + sticky state)
- [x] **Ctrl+K command palette** (`gui/widgets/command_palette.py` + `palette_registry.py` + `_palette_actions.py`) — fuzzy search across tabs / archetypes / saved decks / cards / actions; prefixes `>` `#` `@` `:` `c:`; 80ms debounce; rapidfuzz backend
- [x] **`gui/state.py` UIState singleton** — debounced JSON persistence (250ms), atomic write via `.tmp`+replace, corrupt-recovery, threading.Timer (no Qt dep so unit-testable)
- [x] **`gui/state_keys.py`** — central registry of 17 dotted-path constants for all persisted slices
- [x] **Sticky UI state** across 5 tabs: Dashboard timeframe; My Decks selected deck (Tokyo Prowess id=17 pre-selects on launch via async-safe `_pending_select_id` pattern); Charts timeframe + chart_type + format + top_n + compare archetypes; Heatmap format + timeframe; Scout days + format + top + target archetypes
- [x] **Tab-bar navigation persistence** — `currentChanged` on top-level QTabWidget writes `LAST_ACTIVE_TAB_PATH`; app reopens on last-used tab
- [x] Settings tab "Reset UI state" button + palette `> Reset UI state` action
- [x] Test infra bootstrapped (no prior tests): pytest>=8.0 added, `tests/test_ui_state.py` (9 tests), `tests/test_palette_registry.py` (20 tests)
- [x] Spec at `docs/superpowers/specs/2026-05-13-gui-palette-sticky-state-design.md`; plan at `docs/superpowers/plans/2026-05-13-gui-palette-sticky-state.md`; 14 commits (`6fd084e..1fdd97f`); branch `feat/gui-palette-sticky-state` merged + deleted

### 2026-05-13 — RC May 29 Prep Toolkit
- [x] Print SB Guide 1-page fix — `_summarize_notes()` clips primer prose to TL;DR per matchup (Tokyo guide 50KB → 12KB)
- [x] Tokyo Prowess saved (saved_decks.id=17) + 17 SB plans + primer prose backfill
- [x] `analysis/deck_ev.py` — field-weighted EV calculator (paper + Untapped Bo3 + SB difficulty bumps)
- [x] EV vs Field sub-tab in My Decks (`gui/widgets/deck_ev_widget.py`)
- [x] Test Hand mulligan evaluator sub-tab + 1000-hand Monte Carlo study
- [x] `analysis/mulligan_study.py` — Monte Carlo simulator reusing primer-rule evaluator
- [x] SCOUT sub-tab in Tournament Prep (`gui/tabs/scout.py`, `analysis/scout.py`) — top-cut pilots + handle resolution
- [x] Untapped follow-ups closed: opponent classifier from MTGA replay log (91% accuracy), KNN-refined SB plan matching (96%), card-level Mythic inclusion, Untapped Ladder Trend chart type
- [x] Master-detail layout for Sideboard Plans tab
- [x] F5 / Refresh button in main header
- [x] Bo3-only data filter applied to Ladder rollup + leaderboard + chart; Br→My columns retained with responsive hide
- [x] 4 project-scoped skills installed (triage-issue, improve-codebase-architecture, grill-me, modern-python) + playwright + mcp-builder
- [x] Hardcoded path scrubbing across 54 scraper files
- [x] Pre-push hook hardened with cookies-file-aware skip-list

### 2026-05-12 — Untapped.gg Pipeline + DD/MM/YY Sort Fixes
- [x] Untapped scraper suite: mythic ladder, archetype meta WR, matchup matrix, MTGA card db, replay fetcher, sideboard plan extractor
- [x] Untapped Bo3 ladder wired into Matchup Data heatmap as gap-fill 4th source
- [x] Bo3 SB Plans tab in Archetype Detail dialog (real game-to-game SB diffs from Untapped replays)
- [x] Ladder sub-tab in Meta group: mythic rollup + Bo1 skill curve + leaderboard
- [x] Player handle DB — top finisher Twitter/X discovery + tweet fetch
- [x] NBAC API classifier (Videre Project) — alternative to local KNN classifier
- [x] DD/MM/YY date-sort regressions fixed in 3 sites (deck_analysis, archetype_detail, challenges)
- [x] MTGDecks + Untapped throttled to Mon/Wed/Fri in `run_fill_from_prefs.py`

### 2026-05-03 — Bug Fixes + Qt 6.10 Compatibility
- [x] Qt 6.10 crash fix: QThread destroyed while running — all cleanup() methods upgraded to stop_worker() (quit+wait+terminate), main_window cleanup loop expanded from 9 to 15 tabs
- [x] Best Deck timeframe bug: matches table DD/MM/YY dates compared as plain strings; _MATCH_DATE_KEY normalization applied to both real matchup and archetype winrate queries
- [x] Predictions tab: timeframe selector added (was hardcoded to 4 weeks), weeks_back now passed to generate_predictions
- [x] Sync Guides: now fetches up to 3 sheet tabs (not just gid=0), shows added/skipped counts in status bar

### 2026-05-01 — Event Hub + CI/CD + Scrapers
- [x] Event Hub tab (Session 1): Search, Calendar, My Events, My Stores, .ics export, MTGO calendar
- [x] Event Hub tab (Session 2): RC countdown, drive time, conflict detection, Spicerack enrichment
- [x] Spicerack historical scraper — tournament + top-8 data
- [x] Event Finder — Wizards GraphQL API, geocode + radius search
- [x] GitHub Actions CI/CD — lint/tests/imports/GUI gates, self-hosted runners, failure reporter
- [x] MTGTop8 date normalization (DD/MM/YY → YYYY-MM-DD)

### 2026-04-08 — Deck Intelligence + Codebase Consolidation + UX
- [x] Card adoption tracking (analysis/card_adoption.py) — week-by-week inclusion rates per archetype
- [x] Baseline vs deviation — Deck Analyzer compares pasted list vs average deck
- [x] Slot analysis (analysis/slot_analysis.py) — role, trend, substitutes, competitors
- [x] Deck recommendation engine (analysis/deck_recommender.py) — "Best Deck" button on Dashboard
- [x] Deck role classification (analysis/deck_roles.py) — Aggro/Midrange/Control/Combo/Tempo column
- [x] Meta change detection (analysis/meta_change.py) — Dashboard "Meta Shift" with share + WR deltas
- [x] Cross-source duplicate detection (analysis/cross_source_dedup.py) — Settings "Scan Duplicates"
- [x] Codebase Phase 1: shared utilities (scrapers/constants, db/helpers, gui/worker_utils, table_helpers)
- [x] Codebase Phase 2: split tournament_prep (1,626→3 files), split win_rates (1,407→3 files)
- [x] Tab consolidation: 13→7 (Meta, Decks, Tournament, Resources merge related tabs)
- [x] UX: tab tooltips, empty states, friendly_error() on 30+ sites, progress bars
- [x] Docs reorganized: CLAUDE.md 680→330, NEXT_STEPS 725→53, ROADMAP 165→101

### 2026-04-07 — Quick Wins + UI/UX Overhaul
- [x] UI/UX overhaul: Inter font, near-black dark theme, Team Resolve branding
- [x] Team Resolve logo: window icon, tray icon, branded header, setup wizard
- [x] Chart readability: sample size + timeframe subtitles on all 6 chart types
- [x] Event peer navigation: "View Event" button in ArchetypeDetailDialog
- [x] Flex slot competition view: Tech Choices tab grouped by role
- [x] Team notes on heatmap cells: right-click context menu, matchup_notes DB table
- [x] MTG rules reference downloaded (Comprehensive Rules + Scryfall rulings/oracle)

### 2026-04-06 — Advanced Analytics (6 phases)
- [x] `analysis/meta_scoring.py` — prep_priority (0-100), classify_status (Pillar/Trap/Underplayed/Fringe)
- [x] `analysis/ratings.py` — Glicko-2 power ratings, weekly periods, 262k+ matches
- [x] `analysis/equilibrium.py` — Nash LP, replicator dynamics, RPS cycles, Monte Carlo
- [x] `analysis/card_embeddings.py` — ModernBERT 768-dim embeddings, 32k cards
- [x] `analysis/cooccurrence_embeddings.py` — Card2Vec on 33k+ decklists
- [x] `analysis/knn_classifier.py` — KNN archetype classifier, hybrid_classify()
- [x] Dashboard: Prep, Status, Rating, Change columns on Win Rate panel
- [x] Card Browser: Similar Cards + Functional Substitutes
- [x] Deck Analyzer: Deck Similarity + auto-classify archetype
- [x] Heatmap: Equilibrium button, timeframe selector

### 2026-03-29/30 — Match Log + Set Analysis + Card Browser
- [x] Match logging: opponent deck, W/L/D, play/draw, game-by-game, notes
- [x] Set Analysis tab: Mythic Spoiler scraper, AI card classification, format legality
- [x] Card Browser: Scryfall query syntax, filters, meta usage, card detail
- [x] Hypergeometric encounter probability in Event Optimizer
- [x] "Collect More Data" button in Settings
- [x] Quick-glance summary bars (reusable SummaryBar widget)
- [x] Share/Import JSON for decks + SB plans

### 2026-03-25/26/27 — Core Infrastructure
- [x] MTGMelee scraper rewrite — real match W/L pipeline (262k+ matches)
- [x] User Preferences System — format selection wired end-to-end
- [x] My Decks tab — CRUD + SB plans + export
- [x] Heatmap rewrite — combined real+scraped data, Overall WR, source indicators
- [x] Archetype normalization — 250+ aliases, card-based dedup
- [x] Dashboard performance: 918 queries → 1, load time 9s → 0.07s
- [x] Worker lifecycle audit — all workers cleaned up properly
- [x] Card image tooltips, URL import, Charts Compare Mode
- [x] Event type presets, x-loss cutoff, day-2 conversion math
- [x] Legacy + Pauper format support
- [x] System tray icon, first-run UAC wizard, consolidated mtg.bat launcher

## Replay review (GOAL.md, use 2) -- started 2027-01-01

- [x] A recorded game as positions the simulator can play on from (`analysis/replay_position.py`)
- [x] Win chance per turn start and the biggest drop, command line (`scripts/replay_win_curve.py`)
- [ ] Arena card-name table refreshed so newer cards are named (owner decision: scraper area)
- [ ] Deck keys chosen from the match log instead of typed
- [ ] Win curve panel in the replay viewer
- [ ] Tapped state, counters and token sizes carried in the replay data

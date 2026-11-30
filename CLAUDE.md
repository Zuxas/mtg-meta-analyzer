# CLAUDE.md — MTG Meta Analyzer

Last updated: 2026-11-30 (**#69 (part 1) -- predictions are scored, on weeks that have ended, by canonical label.** `validate_predictions` selected `target_week <= today`, but `target_week` is the Monday the week STARTS, so a prediction was scored against a week with no data yet; it now waits until the week has ended. Labels on both sides go through `canonical_label` (shares of labels that normalise to the same name are summed). With #70's most-played default, `top_meta` is now the 5 most-played decks and the validator ranks the target week the same way. `scripts/run_fill_from_prefs.py` runs `validate-predictions` daily and `predict` per format on Mondays, best-effort (nothing ran them before: 214 predictions, 0 validated). `tests/test_predictions_validation.py` (3 hand-checked cases). Hot zone (scheduled write to `predictions`); owner go-ahead 2026-11-29.)

Earlier 2026-11-30 (**#70 (part 1) + #68 (part 1).** `get_meta_standings` now defaults to `sort_by="appearances"`: "top N" is the N most-played decks. The old default (average placement points, floor 3) returned decks almost nobody plays -- the default top 12 covered 2.5% of the Modern field with 0 of the 12 most-played decks -- and ~35 callers treat the result as "the field". `sort_by="avg_points"` is the explicit opt-in. New index `idx_decks_arch(archetype, event_id)` in `_apply_schema` (per-archetype card lookups 764 ms -> 3 ms on the live DB; created on next `init_db()`, ~1 s). Still open: the decks/matches label crosswalk (#70.2), ISO date columns (#68.2). Hot zone (schema); owner go-ahead 2026-11-29.)

Earlier 2026-11-30 (**#73 (part 1) -- scrapes store the canonical archetype label.** `db/database.py::upsert_deck` runs the label through `analysis.archetypes.canonical_label()` (non-fuzzy `normalize()` followed to the end of an alias chain; the same helper `apply_normalization` now uses), so re-scraping an event no longer resets renamed decks to the source's raw name. No schema change; the Spicerack half of #73 is still open. `tests/test_upsert_deck_normalises.py` (2). Hot zone (write path); owner go-ahead 2026-11-29.)

Earlier 2026-11-24 (**#34 — mtgtop8 tied ranks (3-4, 5-8) are kept instead of numbering decks by page order.** `scrape_event_decks` set `placement = len(decks)+1`, inventing a strict order inside a tie: two decks that both finished 5-8 became a decisive win/loss in placement-based head-to-head (`win_rates._matchup_stats`, `sp < op`), `infer_bracket_matches` treated arbitrary 3rd/4th as distinct seeds, and `_performance_score` ranked tied decks differently. Fix (`scrapers/mtgtop8.py`): new `_parse_rank(text)` reads the leading rank token of the deck's row (the grandparent `div` of each `div.S14`) and returns the range **start** — `3-4 -> 3`, `5-8 -> 5` — so tied decks store the SAME placement; falls back to page order only when no rank token is present. `_matchup_stats` already counts `sp == op` as a tie, so equal placements flow through as ties with **no win_rates change and no schema change**; `infer_bracket_matches` (final only, ranks 1 & 2 after #19) and `_performance_score` are correct for free. **UNPARKED:** the earlier "needs a live event-page sample" note was wrong — the agent shell reaches mtgtop8 through the proxy. Verified on live Challenge 32 `e=94182`: `scrape_event_decks` on the real HTML (with `_get` stubbed, the issue's own evidence method) now emits `1,2,3,3,5,5,5,5,9..16` (was `1..16`). `tests/test_mtgtop8_tied_ranks.py` (4, synthetic fixture mirroring the real nesting: `_parse_rank` range-start, ties flatten to the start, no-rank falls back to page order, `_matchup_stats` ties the 5-8 pair). Existing truncated/mis-ranked `decks` rows are NOT auto-corrected — a re-scrape overwrites placement on next run. Hot zone (scraper); owner-approved under the Waves 2-5 sign-off. Branch `fix/34-mtgtop8-tied-ranks`; PR open for owner review.)

Earlier 2026-11-24 (**#18 (code portion) — a failed MTGMelee discovery no longer looks like "no new events".** `fetch_tournament_list` returned `[]` on three outage modes — the `recordsTotal` probe raising, `recordsTotal == 0`, or a page POST failing (silent `break`) — so `scrape_and_store` returned 0, `main()` exited 0, and the #16 pipeline recorded `ok`; a Cloudflare block or API change was indistinguishable from a genuine empty result, which is how the September gap went unnoticed. Fix (`scrapers/mtgmelee_scraper.py`): all three modes now raise the new `DiscoveryFailed`; `main()` catches it, logs `*** MELEE DISCOVERY FAILED ***`, and `sys.exit(2)` so the source records an error outcome. `--test` catches it and prints instead of aborting. Each run also logs how many events were dropped by `min_players` (AC4: `N below min_players=M, filtered`). `tests/test_melee_discovery.py` (5, synthetic `_SearchSession`: probe-fail/recordsTotal-0/page-fail all raise, success returns only qualifying events + logs the filtered count, `main()` exits 2). **The two live-probe ACs are NOT done — they need the owner's melee.gg:** run `recover_source.py --format modern|standard|legacy --source mtgmelee` recording `last_date` before/after, and a live `--test` probe of Pioneer to document whether its gap (stops 2026-05-09) is a bad `FORMATS_DISPLAY` map or a genuine lack of 32+-player events (the 09-13..09-19 cap for Modern/Standard/Legacy is partly genuine — the 10-01 fixture shows the newest Modern events have 29/17/6 players, below the default 32). Issue left OPEN for those. Hot zone (scraper discovery path); owner-approved under the Waves 2-5 sign-off. Branch `fix/18-melee-recency-loud`; PR open for owner review.)

Earlier 2026-11-24 (**#19 — melee date parsing fixed, windowed queries normalize the column, and guessed `bracket_sf` rows are gone.** Three date defects feeding recent-window WR, Glicko ratings and conversion: (1) `scrapers/mtgmelee_scraper.py::_normalise_date` tried `%m/%d/%Y` before `%d/%m/%Y` and had no two-digit-year pattern, so MTGTop8 `events.date` (DD/MM/YY | DD/MM/YYYY) fed to `infer_bracket_matches` was mis-dated (`05/03/2026`→`2026-05-03`, `21/03/24` unchanged) — now delegates to `db.helpers.normalize_event_date` (returns the raw string only on genuine failure, so melee ISO dates are untouched); (2) `db/matches_queries.py::get_matches` and `analysis/ratings.py::compute_archetype_ratings` compared the raw `event_date` column (`'21/03/24' >= '2026-06-01'` is `True` as strings, leaking old rows into the window) — both now wrap the column in `SQL_NORM_DATE`, matching the pattern `win_rates.py` already used; ratings' week-bucket parse also normalizes first so a dd/mm row no longer lands in the 1970 bucket; (3) `infer_bracket_matches` no longer emits `bracket_sf` rows — the 1st-vs-3rd / 2nd-vs-4th semifinal pairing was a seeding guess that counted as a real match with no way to tell it from an observed pairing. Only the certain final (`bracket_finals`, 1st beat 2nd) is recorded. New read-only `date_health(format=None)` + CLI `--date-health` counts non-ISO `matches.event_date` rows and `bracket_*` rows (AC4; run it on the owner's live DB). `tests/test_date_norm_bracket_sf.py` (6: DD/MM order, two-digit year, ISO passthrough + raw-on-failure, get_matches window excludes a dd/mm row, ratings window excludes it, date_health counts) + `tests/test_bracket_inference.py` updated (real top-8 → final only, no SF). **Existing `bracket_sf` rows in the live DB are NOT auto-removed** — delete them with a backed-up one-off after reviewing `--date-health`. Hot zone (scraper + the matches/ratings read path); owner-approved under the Waves 2-5 sign-off. Branch `fix/19-date-norm-bracket-sf`; PR open for owner review.)

Earlier 2026-11-24 (**#25 — bracket inference no longer fabricates finals for Leagues or double-counts cross-source events.** `infer_bracket_matches` recorded "placement 1 beat placement 2" (+ two semifinal rows) for every event in `decks` with a 1st and 2nd, ignoring `event_type`: so an MTGO League 5-0 list (mtgtop8 numbers it 1..N in page order, no cut) got a fake final, and a tournament scraped from both mtgtop8 and mtgdecks got its final recorded twice — all feeding real-match WR, matchup cells and the heatmap. Fix (`scrapers/mtgmelee_scraper.py`): the query now also pulls `name`/`event_type`/`event_fingerprint_cs`/`MAX(placement)` and the loop (a) skips League/Preliminary — using the name via `classify_event_type` when mtgtop8 stored `event_type` NULL — (b) skips any event whose deepest placement is `< 8` (a 5-0 list, not a top 8), (c) collapses cross-source duplicates by `event_fingerprint_cs` to ONE final, and (d) skips an event that already has real (non-`bracket%`) pairing rows. New `cleanup_league_bracket_rows(dry_run=True)` + CLI `--cleanup-league-brackets` / `--commit-cleanup` deletes bracket rows wrongly recorded for League/Preliminary events (dry-run by default; live-DB DELETE gated on `--commit-cleanup`). **Known limit (documented in the docstring):** a Melee-scraped tournament and its mtgtop8/mtgdecks placement copy live under different `event_id` namespaces (`mtgmelee_*` vs integer ids) with no shared key, so that specific cross-source overlap is not dedup'd — no reliable join exists. `tests/test_bracket_inference.py` (7, tmp-DB: league→0, name-fallback league→0, 5-0 list→0, real top-8→final+2 SF, fp_cs dup→one final, event-with-real-rows→0, cleanup deletes league bracket rows only). **Existing bad bracket rows in the live DB are NOT auto-removed** — run the cleanup with `--commit-cleanup` after a backup. Hot zone (scraper + a gated live-DB delete); owner-approved under the Waves 2-5 sign-off. Branch `fix/25-bracket-inference`; PR open for owner review.)

Earlier 2026-11-23 (**#13 — Melee round pairings are now paged past 500, and an event with a failed round stores nothing.** `fetch_tournament_pairings` fired one `GetRoundMatches` POST per round at the hardcoded `length=500` and never read `recordsTotal`, so every pairing past row 500 of a >1,000-player RC/MagicCon Swiss round was dropped with no log line; a single transient 5xx stored the other 14 rounds of a 15-round event permanently, and the already-stored skip meant it was never re-fetched — all skewing conversion/WR/Glicko on the biggest, most heavily weighted events. Fix: one shared `scrapers/mtgmelee_scraper.py::fetch_round_rows(session, tid, rid)` pages until `len(rows) >= recordsTotal` (raising on any HTTP/JSON failure); `scripts/relabel_melee_history.py::_fetch_event` now calls it too (the correct loop already lived there). `fetch_tournament_pairings` collects per-round and **raises `IncompleteTournament`** if any round failed; both store paths (`scrape_and_store`, `scrape_tournaments`) catch it, store nothing, and append the tid to module-level `LAST_INCOMPLETE` so the already-stored skip can't hide it next run; `main()` `sys.exit(2)` when `LAST_INCOMPLETE` is non-empty, so the #16 pipeline records an error outcome for that source. `tests/test_melee_paging.py` (4; synthetic paged `_PagedSession`: 1,200 rows across 3 pages with the start offsets 0/500/1000, pass-through, failed-round raises, scrape_and_store skips + leaves the event retryable). **Existing truncated rows are NOT touched** — re-scraping a bad event is gated on the usual backed-up remediation. Hot zone (scraper); owner-approved under the Waves 2-5 sign-off. Branch `fix/13-melee-paging`; PR open for owner review.)

Earlier 2026-11-23 (**#11 — the hardcoded Arena user id is now config-driven.** The MTGA log/replay parsers picked the "you" seat by comparing `reservedPlayers[].userId` against a single checked-in id (`GCIUQPR6DRC4XL7L2ZTNU2OMNI`) in three places — `scrapers/mtga_log_parser.py:45`, `analysis/replay_transcript.py:122`, `analysis/replay_events.py:210` — so on any other Arena account seat attribution could flip win/loss, play/draw, mulligan and opponent-card data. Fix: one `db/helpers.py::arena_user_id(prefs_path=None)` resolving env `MTGA_USER_ID` -> `arena_user_id` in preferences.json -> `DEFAULT_ARENA_USER_ID` (the historical id, so the owner's own setup is byte-for-byte unchanged until he sets the pref). All three literals now call it. `tests/test_arena_user_id.py` (6): precedence, blank-env fall-through, missing-key/malformed fallback, and that the parser constant still resolves to the default. **Deferred (noted on the issue):** first-run auto-detection / setup UI, and the issue's "prefer replay-local userId" suggestion — that already applies only to the Untapped path (`untapped_match_log_writer.py` reads `replay.get("userId")`); the raw MTGA GRE log has no self-id marker, which is exactly why it compares against the configured id. Not a hot zone by itself (config plumbing, default preserves current behaviour), shipped under the Waves 2-5 sign-off. Branch `fix/11-arena-userid`; PR open for owner review.)

Earlier 2026-11-23 (**#14 — each Melee match is tagged with its OWN format; multi-format events no longer pollute a single format.** `scrapers/mtgmelee_scraper.py` stamped every pairing of a scrape with the requested `format_name` (`_match_rows`), and `_parse_pairing_row` never read the per-match `Format`, so a Pro Tour's Draft rounds and a trios event's other-format pairings landed in Modern/Standard win rates. Fix: `_parse_pairing_row` now returns `match_format` from the row-level `Format` (`FormatDescription` fallback; a comma-joined event bundle like "Modern, Standard" is ignored) or the competitor's decklist `Format`; `_match_rows` keeps only matches whose real format == the requested format, DROPS Limited (`_is_limited`, `("draft","sealed")`, mirrored from `quarantine_matches.py`) and other-constructed-format rows (left for that format's own nightly scrape), and logs per-event kept/dropped counts. A match with no per-match Format (ordinary single-format event) is kept as before. Both `scrape_tournaments` and `scrape_and_store` get the fix for free. `tests/test_melee_match_format.py` (6; synthetic GetRoundMatches rows mirroring the real shape the quarantine script reads from live data). **Existing contaminated rows are NOT touched by this code fix** — the 10/02 quarantine already moved the known PT/Worlds Limited rows + re-tagged 437430; any newly-found bad rows remain a separate, backed-up remediation gated on a dry-run report. Hot zone (scraper); owner-approved under the Waves 2-5 sign-off. Branch `fix/14-melee-multiformat`; PR open for owner review.)

Earlier 2026-11-23 (**#16 — the nightly pipeline now reports failure instead of silent success.** Two mechanisms hid failures: (1) `background_fill.bat` self-relaunched (`start /min "" "%~f0" -minimized` + `exit`), so the Task-Scheduler process returned exit 0 INSTANTLY, before any work ran — a failed nightly fill always looked successful; (2) `run_fill_from_prefs.main()` returned no code and the `.bat` ignored the Python exit code anyway. Fix: the self-relaunch is removed (Task Scheduler already runs the task hidden), the `.bat` captures `%ERRORLEVEL%` into `FILL_RC` and `exit /b`s it, and `main()` now `sys.exit(2)` with a loud `*** PIPELINE INCOMPLETE ***` line when any CORE step fails. Core = the per-format scrape steps (already recorded in the `outcomes` dict as `(label, rc)`) + archive maintenance; enrichment/throttled steps (Scryfall, Untapped, Spicerack, MTGA-log import) stay best-effort, decided by the pure `pipeline_failures(outcomes, maint_rc)` helper. The DB-contention angle (concurrent 6 AM / 5 PM runs) is already covered by `_make_connection(timeout=60)` (09-27), so a separate run-lock was deliberately NOT added. `tests/test_pipeline_failure_exit.py` (6): 4 on the helper + 2 source-scanning the `.bat` (REM lines stripped so the explanatory comment doesn't trip them). **NOTE:** the `.bat` + Task-Scheduler behaviour can't run in the Linux sandbox — a final smoke is owed on the owner's Windows box (confirm the scheduled task now surfaces the real exit code). Hot zone (scheduled pipeline write path); owner-approved under the Waves 2-5 sign-off. Branch `fix/16-pipeline-fail-loud`; PR open for owner review.)

Earlier 2026-11-23 (**#17 — the nightly pipeline no longer mass-renames the live DB unattended.** `scripts/run_fill_from_prefs.py` (the 6 AM background job) ran `python -m analysis.archetypes --apply` every morning — a format-blind `UPDATE decks SET archetype` on the active DB with no backup and no audit, so any new or wrong alias was applied overnight with no rollback (contradicting NEXT_STEPS' own "DO NOT run --apply"). Now the scheduled step runs `-m analysis.archetypes` in **dry-run** mode: it logs every pending `raw -> canonical (N decks, M seats)` rename and writes nothing (non-interactive — the interactive path is only `--card-similarity`, which this call doesn't use). Applying is now a manual, backed-up step (`--apply`, or `scripts/audit_pending_renames.py` for a read-only report first). `fill_database.py`'s `apply_normalization(dry_run=False)` — the attended manual full rebuild — is unchanged, out of scope. README pipeline step 8 updated. `tests/test_nightly_no_apply.py` (2) source-scans the driver (comment lines stripped, so the documented manual command doesn't trip it) so the unattended write can't creep back. Hot zone (scheduled live-DB write path); owner-approved under the Waves 2-5 sign-off; decision was remove-not-gate. Branch `fix/17-no-unattended-apply`; PR open for owner review.)

Earlier 2026-11-23 (**#54 — removed the no-op `--include-archive` CLI flags.** After #24, `include_archive` only does real work on the average-deck path, so `analysis/query.py` keeps the flag on the 4 commands that reach `get_average_deck` (`average`/`compare`/`blunder`/`chapin`) and drops it from the 10 that ATTACHed the archive but never read `archive.*` (`top-cards`/`meta`/`trend`/`h2h`/`matchups`/`matrix`/`field-optimizer` + `chart meta`/`trend`/`heatmap`) — argparse now REJECTS the flag on those instead of silently ignoring it (`unrecognized arguments`). Option 1 (flags + dispatch forwarding only): the analysis function signatures keep their harmless `include_archive=False` default, so GUI and internal callers are untouched; `scripts/analyze_duplicates.py` keeps its own genuinely-functional `--include-archive`. `main()` was split into a testable `build_parser()`. README line updated. `tests/test_include_archive_cli.py` (14) pins accept-vs-reject per command through the parser alone (no DB, runs anywhere). Non-hot-zone (CLI/read path, no scraper/parser/live-DB write). Branch `fix/54-remove-include-archive-flags`; PR open for owner review, Tom-vetted (his option B / flags-removal). Closes the #24 "Bug 2" follow-up.)

Earlier 2026-11-22 (**PR for #24 — include_archive deck/card collision.** `analysis/deck_analysis._fetch_archetype_decks` built its archive half by text-replacing "FROM decks"/"FROM events", but the base query joins with "JOIN events" (not "FROM events"), so the rewrite missed it and archive decks joined to ACTIVE events; `_fetch_deck_cards` then ran the active AND archive card queries with the SAME mixed id list, so colliding ids crossed cards between decks — a deck returned another deck's cards, `get_average_deck('Burn','modern',include_archive=True)` was None, and `('Burn','standard')` returned a bogus Standard Burn. Fix: each DB is queried with its OWN parameterized query (no table-name rewriting), every row carries a `db` tag, decks key by `(db, id)`, cards are fetched per-DB with only that DB's ids, and archive queries are skipped unless the archive is actually ATTACHed (`_archive_attached`). Helpers are module-internal (only `get_average_deck` calls them); not a hot zone (read path, no live-DB writes). `tests/test_include_archive_id_collision.py` (active deck 42 Standard vs archive deck 42 Modern). **Bug 2 filed as a follow-up issue:** `get_meta_standings`/`get_archetype_stats`/`get_archetype_trend`/`print_top_cards` + `get_deck_by_id` accept `include_archive` but never query `archive.*` — a silent no-op threaded through 8 files / 14 CLI `--include-archive` flags; Tom's call is to remove the dead flags (B) later, not implement cross-format archive blending. Branch `fix/24-include-archive-id-collision`; PR open for owner review, Tom-vetted approach.)

Earlier 2026-10-17 (**Open PRs #49-#51:** #49 (#30) colour abbreviations looked up by letter SET in `analysis/archetypes.py` -- every order of the 10 pairs + 10 triples, repeated letters and ellipsis-cut tokens left alone; 60 of 7,691 live names change (Bug/Rug/Uwb... -> Sultai/Temur/Esper), stored rows untouched (#32). #50 (#22) Dashboard freshness chip adds "matches behind" / "source stale" and a per-source tooltip from `analysis.source_recency` (computed in the panel worker); README pipeline section rewritten from `run_fill_from_prefs.py`; CURRENT_FOCUS.md removed. #51 (#9) Tournament Prep **GAUNTLET** sub-tab + Qt-free `analysis/gauntlet.py`: field shares (aliases merged), deterministic selection, include/exclude/weight overrides, newest in-window representative list (older only on opt-in), JSON snapshot `gauntlet@1` beside the DB in `gauntlets/` with content hash; `field` = mtg-sim `{archetype: percent}` shape; no mtg-sim loader yet; no DB writes. #49-#51 were pushed with #48's pre-push hook because the installed one reads the working tree. **Also open:** #52 (#32 read side) Matchup Data heatmap + live gauntlet POOL raw pairs that normalize to the same matchup via `heatmap_tab.pool_real_matchups` (summed wins/losses, mirrors dropped); #53 (#32 write side, owner chose the full version) `archetypes.rename_archetype()` renames decks AND matches (both seats + winner_arch) in one transaction; `apply_normalization` reads labels from both tables, follows alias chains, logs deck rows + match seats; matches_excluded untouched. First nightly run after merge = 12 mappings / 400 match rows (scratch-copy measurement); verified backup taken: `E:\mtg-data\mtg_meta.backup-2026-10-18-pre-32.db`. #50 also fixed a test-only segfault (refresh timer outliving the tab) and the test guard now redirects `scrape_state.STATE_PATH`.)

Earlier 2026-10-16 (**Issue sweep, merged:** #15 privacy -- opponent handles scrubbed, pre-push lists moved to an untracked `hooks/pre-push.local` (CI reads the `PRE_PUSH_LOCAL` secret; quiet mode), `sensitive-scan.yml`; #12 query cache keyed by DB path; #23 meta_share over the whole filtered field (`total_field`, `sort_by=`); #26 mirrors out of real WR (seats kept in the fallback, `non_mirror_matches`); #29 exact archetype matching + CLI name resolution (`resolve_archetype_name`); #27 every win_rates format filter through `format_clause` (lint test); #31 backfill worker reuses `force_utf8_stdio()`; #42 `generate_site_data.py` meta.json = last 30 days, ISO range (feeds the Team Resolve Strategies page). **Open PRs:** #43 (#33 validated = non-overlapping Wilson bands), #44 (#28 seat-based trend share + exclusive `until`), #45 (#21 pytest job on Python 3.12, every push/PR), #46 (#20 .bat launchers resolve `%~dp0`). Commits are signed from the owner's PC. Known: the local pre-push hook greps working-tree files, not the pushed content, so a pass does not prove the pushed commits are clean (and it can block a clean push while an older checkout is on disk).)

Earlier 2026-10-02 evening (**Melee historical cleanup APPLIED** -- report `docs/reports/2026-10-02-melee-relabel.md`. Four live transactions, each with its own backup: (1) mtgmelee_391510 format by round (50 rows); (2) trios events are 1v1 seat pairings with per-match Format -> 443 rows re-tagged per pairing, result-checked (159 now `vintage`), 6 unjoined held; (3) **new exclusion mechanism** `db/match_exclusions.py`: rows proven invalid are MOVED unchanged to `matches_excluded` and registered in `excluded_events` (whole event or event+round); `save_matches` refuses registered rows (`LAST_SAVE_SKIPPED`) -- 150 Draft/Sealed-round rows of 10 PT/Worlds/national events quarantined (58 round entries); analytics read `matches` directly in 24 places, so moving is what keeps them out; restore via `scripts/quarantine_matches.py restore`; (4) relabel applied for `fuzzy_fix` + `alias_drift` only: 32,585 rows; held untouched: fuzzy_guess, vague, other, unlabelled, unmatched (51,119). 6 explicit cleanup aliases added. Then: **"All formats" = `db/formats.py::SUPPORTED_FORMATS`** (5 formats; `format_clause()` at every all-formats query, so vintage stays stored but out of combined stats); exclusion tables auto-created with `matches`. Suite 1116 passed, 2 skipped.)

Earlier 2026-10-02 (**Historical Melee relabel tool, dry-run stage** on `fix/melee-relabel-2026-10-02`: `scripts/relabel_melee_history.py` re-scrapes the published deck names of the 320,291 pre-backfill Melee rows (id <= 7812278) into a commit-stamped cache beside the DB, plans per-row buckets (fuzzy_fix / fuzzy_guess / alias_drift / other; held: unlabelled / unmatched / ambiguous / unrecovered) into a manifest whose sha256 binds code, alias table, DB rows and cache, and applies approved buckets in ONE BEGIN IMMEDIATE transaction after an in-lock backup; re-plan must be 0. `normalize(fuzzy=True)` tie-breaks by PYTHONHASHSEED, so bug reproduction uses the full tie set. Later the same day: all 912 events fetched; `vague` bucket (colour-only targets) and `other` made non-applyable; mixed rows take the held/review side; `aliases` command = cross-format published-name review; 5 user-approved explicit aliases added to `ALIASES` (Azorius/Jeskai Control (Kaheera), Temur Living End, W-U-R-G / W-U-B-R-G Domain Zoo). Found: mtgmelee_437430 is a Modern event stored as `format='standard'` (183 rows), mtgmelee_391510 a Standard event with 6 rows tagged pauper -- not fixed. 13 relabel tests. Live apply NOT run.)

Earlier 2026-10-01 late (**Dashboard review fixes:** status-bar event count follows the Dashboard format (was hard-coded 'Standard'); win-rate chart colours are stable per archetype (`chart_canvas.archetype_color`, index in the FULL list -- toggling a deck no longer recolours the rest, selector dots match lines), sample-weighted smoothing (`smooth_win_rate`, windows < 3 appearances not drawn, thin points faded), Dashboard drops the duplicate in-chart legend (`draw_from_data(legend=False)`; ChartCanvas default + GR-3 gate unchanged), hover: guide line + box of every series at the nearest date (nearest point bold, its line highlighted, others dimmed) and selector-row hover highlights a line. **Crash fix:** a cancelled-but-running QThread lost its last reference and Qt 6.10 aborted the app (`QThread: Destroyed while thread is still running`); `gui/worker_utils.cancel_worker` now parks running workers in `_RETIRED` until they end (`stop_retired()` at exit). Export menu: **Copy to clipboard (Arena / MTGO)** via `deck_export.deck_text`/`copy_decklist`. Suite 1077 passed, 2 skipped.)

Earlier 2026-10-01: (**Melee match gap fixed and backfilled.** TournamentSearch offsets are page-aligned; SCG 442749 is a registration shell whose play is in FLIGHT A/B 462365/462366; round parsing uses the pairings selector; redirected log headings flush; archive copies resolve IDs by natural key. Melee archetype mapping no longer enables fuzzy matching accidentally. The targeted live backfill added 1,468 rows after a verified SQLite backup and was idempotent. Historical fuzzy labels remain a separate re-scrape task. Combined integration suite pending on `ui/polish-kit-rebased`.)

Earlier 2026-09-29 evening: (**Cleanup applied** -- live `--apply` after backup `mtg_meta.backup-2026-09-29-pre-apply.db` (79 labels / 3,380 decks; `esper affinity` alias dropped; Pauper Fae/Heroic spellings merged, bare Faeries/Heroic kept apart); 17 gauntlet puzzles imported to the live inbox; Match Log `MATCH_ROW_LIMIT = 5000` (was get_matches' 200 default, 511 rows exist); MTGO parser marks a RESTARTED game `end_reason='void'` (undecided game followed by another, MTGO's final score = decided games) and the importer numbers G1-G3 / per-game rows from counted games only -- 1 of 443 corpus matches (70692a45); its stored row 288 is NOT corrected (DELETE blocked; SQL in harness IMPERFECTIONS). Suite 1043 passed, 2 skipped.)

Earlier 2026-09-29 later: (**Pending-rename audit** -- `scripts/audit_pending_renames.py` (READ-ONLY, live DB mode=ro) lists what `python -m analysis.archetypes --apply` would rename in `decks.archetype` and checks each rename against the target's decks: set cosine of mainboard profiles, then each source deck vs the target's OWN decks (below their 5th percentile = OUTLIER). Report `docs/audits/2026-09-29-pending-renames.md`: 75 labels / 3,231 decks, 56 rows clearly the same deck, 6 flagged -- one real bad alias (pauper `esper affinity` -> Grixis Affinity) and title-casing results that stay split ('Mono U Fae' never joins 'Mono Blue Faeries'); the Death & Taxes alias is right (2 Modern Orzhov Blink lists mislabelled at the source). The 9/28 worries (Rakdos/Jund Affinity, UW Tempo, Gruul Elves, an accented name) are no longer pending in the DB. Also today in mtg-sim (engine, user sign-off): haste only from a printed keyword + Ragavan Dash -- the gauntlet puzzles were re-mined: 17 clean.)

Earlier 2026-09-29: (**Gauntlet lethal puzzles -- real opponent boards** -- spec `../harness/specs/2026-09-29-gauntlet-lethal-puzzles.md`. First tried mining puzzles from real MTGO games: in all 38 games with board frames NOBODY reached 0 life (every game ended by concession), so a real game cannot prove a kill; user picked the sim path. `../mtg-sim/scripts/mine_gauntlet_puzzles.py` plays Boros Energy vs the non-combo Modern field and forks each of our turns; the kill is proven by the engine's own turn (real blocks, opponent responses), and the scene carries the opponent's board and REVEALED hand (the kill is verified against exactly that hand). 3300 games -> 23 engine-proven kills, all with >=1 untapped opposing blocker; then two real-opponent checks the engine can't make: the kill must survive the opponent's BEST blocks (the sim defender blocks by heuristic) and the revealed hand must hold no answer a human would use (instant / flash / evoke / channel -- unless our Voice of Victory stops spells -- or Aether Vial + a creature). **16 clean** (`gauntlet_candidates.jsonl`), 7 flagged (`_flagged.jsonl`: 3 need a weak block, 4 hold Solitude / Dismember / Vial+creature); all 23 replay from an independently re-played game. Engine bug found on the way (not fixed, mtg-sim hot zone): haste is tagged from any text that mentions it -- Ragavan attacks the turn it is cast for {R}; the miner drops those lines (IMPERFECTIONS `haste-tag-from-reminder-text`). Analyzer side: `scripts/import_lethal_puzzles.py` is now **DRY-RUN by default** (`--commit` writes; the goldfish JSONL too) and carries `source` + gauntlet extras (`opp_deck`, `apl_found`, `live_blockers`) into `evidence`; `_prefill_from_evidence` asks "<opp deck> is at N with K untapped creature(s) and their hand revealed" (difficulty 4 when the pilot missed it, else 3); `Scene`: additive `CardInZone.summoning_sick`, `PlayerState.hand_count`, unknown card keys ignored on load; `PuzzleSceneWidget` now draws the opponent's revealed hand, BOTH sides' non-creature permanents (`battlefield_other` was never rendered -- planeswalkers/Jitte/Bombardment vanished), tapped cards turned sideways (placeholder: amber TAPPED), summoning sickness in the tooltip, `hand: N` from the count when cards are hidden, and `lands: N` instead of a misleading `mana: 0` when no pool was recorded. Verified on a live-DB copy: dry run 23 new -> commit 23 -> re-run 0 new; promote renders the real Dimir board offscreen. Live `puzzle_inbox` NOT written yet (needs sign-off). Evidence also carries `robust_vs_best_blocks` / `hand_threats` / `clean`. 10 new tests; suite **1029 passed, 2 skipped**.)

Earlier 2026-09-28 night: (**MTGO replays in the existing replay viewer** -- spec `../harness/specs/2026-09-28-mtgo-replay-viewer.md`. Match Log right-click on a `source='mtgo_log'` row -> **Watch replay** opens `ReplayViewerWindow(..., loader=, notes_enabled=False)`. New `analysis/mtgo_replay.py` builds the SAME stream dict the viewer consumes: text events from `Match_GameLog_<token>.dat` (kinds mapped from the verb; `details.text` = the cleaned log line) and board events from mtgo.log 'Game Play Status Update' frames (frame-to-frame `board_diff`, `life_after`, and a new optional `counts_after` because MTGO lists hidden zones only as counts), merged by time. Frames -> match by player names + time window (MatchCreateInfo links only ~half). Traps pinned by tests: **MTGO reassigns Player Ids between games** -- seats are canonical (you=0, opp=1) and each frame is mapped BY NAME (a fixed Id put your own game-2 hand on the opponent's side); a game starts only at an OPENING line (joined / rolled / chooses) after the previous game ended (stray lines between a win and the score line stay with the ended game); turn/active reset at each new game; the snapshot and the live mtgo.log can hold the SAME session -> frames deduped by (game, time, body); board cards carry `grpid=None` + `mtgo_catalog` (MTGO ids are not Arena grpids -- images resolve by name) and `known=True` so your hand lists; the opponent's hand shows ONLY on MTGO's own one-frame reveals. `replay_board_at` additive: `known` flag + `counts_after` override (Arena unchanged; its 122 replay tests pass). `event_summary` falls back to `details.text`. Cache `<DB dir>/match_replays_mtgo/<token>.json`, versioned by `SCHEMA` (stale caches rebuilt). Notes/marks disabled for MTGO (they key on arena_match_id and `save_replay_notes` would create a stub row). Real data: 393/393 matches build; 16 matches / 38 games have boards; rebuilt board == MTGO's own final frame in 38/38 games; opp hand shown only at the 5 real reveal frames, never lingering; cold build 2.9 s, cached 0.01 s. No board for older sessions (mtgo.log is per-session; auto-save now keeps them). Known: the .dat parser invents a no-result middle game in one 2-0 match (70692a45) -- replay numbering is right. 15 new tests; suite **1019 passed, 2 skipped**.)

Earlier 2026-09-28 evening: (**Dashboard 'your record' KPI strip** (UI kit wave 2, second half): `analysis/personal_spread.py::personal_kpis(con, format, since)` -- your decided matches in the Dashboard's format ('all' = every format) and timeframe (dates via SQL_NORM_DATE): record, win rate, on-the-play / on-the-draw with n, most-played deck. Computed inside `_load_panel_data` (worker; failure -> None so the panels still load), rendered by `_apply_personal` (guarded slot) as a kit `KpiStrip` under the summary bar, hidden when there are no matches. Verified offscreen with `apply_theme` on a live-DB copy: Modern 2 weeks 17-23 (42%), play 57% n=21, draw 29% n=17, most played Izzet Cutter Prowess; Dashboard min height 427 px with the strip visible (gate 900). Costs ~80 px, so the three top panels scroll sooner at 900 px tall. Suite **1004 passed, 2 skipped**.)

Earlier 2026-09-28 later: (**Archetype label splits fixed, with user approval at each step.** (1) **46 spelling-variant aliases** added to `analysis/archetypes.py::ALIASES` (Merfolks->Merfolk, Death & Taxes->Death And Taxes, Urza Tron->Urzatron, Mono U *->Mono Blue *, Weenie White->White Weenie, ...): a pair qualified only if the names are identical after &/and, U/Blue, plural, 4C/Four-Color and word order AND the per-card profiles are >= 0.90 cosine in EVERY format where both appear (365 d); 7 near-misses kept apart (Izzet Lesson/Lessons 0.79 in one format). `tests/test_archetype_spelling_aliases.py` also pins that every ALIASES target normalizes to itself. (2) **Per-format umbrella folds, MTGO classifier ONLY** (`observed_deck_classifier.merge_umbrellas`, never global -- 'Boros' means different decks per format): a label whose words are a strict subset of another's, >= 0.95 cosine, folds into it only if the specific label is at least as common (else 'Boros Energy' folded into the pilot label 'Boros Energy Gingerkush' on the first dry run), ties go to the format's ALL-TIME most common name (else 'Boros' resolved to Ocelot in some months). `ProfileCache.rename()` = alias + that month's fold, never a re-classification. (3) `scripts/import_mtgo_matches.py --relabel` renames STORED MTGO labels through `rename()` only (the first cut re-classified and flipped close calls like 5C Humans -> White Weenie; caught on the dry run). Applied live after backup `mtg_meta.backup-2026-09-28-pre-relabel.db`: 60 renames on 57 rows, re-run 0, the 109 non-MTGO rows byte-identical; Boros Energy 21 -> 30 matches. (4) **Stored `decks` labels:** `python -m analysis.archetypes --apply` would change 119 labels incl. dubious OLD aliases (Rakdos/Jund Affinity -> Grixis Affinity, UW Tempo -> Azorius Control, a player name mangled) -- NOT run. `scripts/migrate_spelling_aliases.py` renames only the 46 approved keys (46 labels / 2,459 decks), backup first; queued by `C:\temp\label-migration-after-backfill.ps1` to run after the backfill -> `logs/label_migration_2026-09-28.log`. Suite **1003 passed, 2 skipped**.)

Earlier 2026-09-28: (**Matchup spread card on Match Log** -- surfaces `matchup_advisor` (zero callers until now) the honest way. A probe on a live-DB copy showed `get_advice` as-is misleads: meta WR missing for most opponents, 'strong' from 2-game samples, the blank-opponent bucket rated like a deck, no casual filter. New pure `analysis/personal_spread.py`: `deck_choices(con)` (every deck with decided results -- text `my_deck` OR saved-deck archetype, since MTGO rows carry names without `my_deck_id`), `matchup_spread(con, deck, format, competitive_only, meta_wrs)` -> KPIs (record, WR, on-play/on-draw WR + n) + per-opponent rows; advice only at `MIN_ADVICE_N=5`+ games using the advisor's thresholds (<=-10% vs meta critical, <=-5% warning, >=60% strong) and `_get_meta_wrs`; with no meta it says 'no meta baseline' (and 'losing' under 40%); unknown opponents are a separate, never-rated bucket; 'All' formats never looks up meta; Competitive excludes `MTGO Casual` + `Direct Game%` (`CASUAL_SQL`). `gui/widgets/matchup_spread_card.py` (kit KpiStrip / WinRateBar fading below LOW_N_THRESHOLD / RecordPill / SegmentedControl Competitive|All + its own deck picker), loaded in a DataLoadWorker with a generation counter, every slot guarded. Match Log's right pane is now a vertical splitter: card above the Variant Timeline; the card follows the tab's format filter and starts on its active deck. Verified offscreen on a live-DB copy (Boros Energy modern 11-10, play 67% / draw 36%). KNOWN: yesterday's Challenge rows are labelled 'Boros' (classifier label) so they sit apart from 'Boros Energy'; 'Merfolk'/'Merfolks' split too -- IMPERFECTIONS archetype-label-typos-split-decks. 11 new tests; suite **978 passed, 2 skipped**.)

Earlier 2026-09-28: (**Backfill: broken event pages no longer abort a format.** The 09-27 re-run (60 s lock wait held: 0 'database is locked', through the 6 AM scrape) added +1,995 events / +16,890 decks overnight -- Modern (+921) and Pioneer complete, Pauper running -- but Standard died after 6 min at the SAME place as 09-21: events 73498-73501 (adjacent, all broken pages) + 52850 hit `MAX_CONSECUTIVE_EVENT_FAILURES=5`, which was read as 'host/network down'; Legacy stopped the same way in 2025. The same broken events (52850, 65014, 66395, 73406, 85376, 89389 ...) fail on every run. `scrapers/backfill.py`: at 5 in a row it now probes the host (`_host_up`: one format-page request) and aborts ONLY if that fails, else logs `host reachable ... not an outage` and continues; a ledger `backfill_bad_events.json` BESIDE THE DB (`_bad_events_path()`, shared by every checkout) counts per-event failures once per run and skips an event after `BAD_EVENT_SKIP_AFTER=3` runs (a later success removes it); summary adds `skipped_bad_events`. 4 new tests in `tests/test_backfill_resilience.py` (the old abort test now makes the host unreachable). Suite **967 passed, 2 skipped**.)

Earlier 2026-09-27 late: (**Backlog pass + UI kit landed on one branch** -- branch `ui/polish-kit-rebased` = the whole unpushed stack (`fix/data-pipeline-2026-09-20` -> `feat/session-assets-2026-09-26` -> `feat/mtgo-match-import`) + the other session's `ui/polish-kit` commit (sidebar nav, UI kit, toasts, real Inter font) cherry-picked on top. **One conflict resolved** in `gui/tabs/event_hub_tab.py::_export_ics`: kept main's `write_ics(path, going)` (RFC-valid, `newline=''`, real VEVENT count) AND the kit's `toast_info`. **`db/database.py::_make_connection` now `timeout=60`**: the 2026-09-21 full backfill lost modern (after 24 h), legacy and pauper to `database is locked` when a scheduled scrape held the write lock past SQLite's 5 s default (standard died on a network outage); `tests/test_db_busy_timeout.py`. Full backfill RE-RUN since 2026-09-27 ~22:30 (`logs/fill_database_2026-09-27_full.log`, baseline `logs/backfill_baseline_2026-09-27.txt`: 15,978 events / 169,882 decks) -- verify by COUNTS. **MTGO auto-save:** `scrapers/mtgo_snapshot.py` copies mtgo.log (named by session id -- MTGO replaces it every launch), new/changed game logs, match history and deck files (never chat) with a sha256 manifest; `gui/mtgo_snapshot_watcher.py` runs it 30 s after launch then every 10 min (file copies only; the 30 s delay keeps test-built windows from copying real files). **Raw MTGO captures live BESIDE THE DB, not in the checkout:** `mtgo_snapshot.raw_root()` = `<dir of DB_PATH>/raw/mtgo` (= `E:\mtg-data\raw\mtgo`, override `MTGO_RAW_DIR`) so every worktree, the importer and the weekly backup agree; today's snapshot moved there. Suite on this branch **963 passed, 3 skipped** (Pinecone x2; the real-corpus MTGO test skips where the captures are absent).)

Earlier 2026-09-27: (**MTGO local match import** on `feat/mtgo-match-import`, spec `../harness/specs/2026-09-27-mtgo-match-import.md`, ideas from github.com/mymtgo re-implemented -- no code copied (their client is source-available, sidecar unlicensed, replay proprietary). MTGO matches were invisible to the analyzer (only mymtgo.com aggregates). Three local sources merged per match: **`mtgo_game_history`** (a .NET BinaryFormatter list of HistoricalTournament/HistoricalMatch -- read by the new dependency-free `scrapers/nrbf.py`, MS-NRBF spec) = authoritative result, game W/L, format (`GameStructureCd`), event name (tournament parent's Description), round; **`Match_GameLog_<token>.dat`** (one per MATCH; header u16/str/u16/str, entries = int64 .NET ticks + str author + str message; old files carry an author, new ones an empty one -- that byte is NOT a flag) = per-game winner, play/draw, hand size, turns, cards seen; **`mtgo.log`** (current session only) = exact 75 per game + `MatchCreateInfo` token/format. `scrapers/mtgo_log_parser.py` is pure (no DB). Traps pinned by tests: `@PTurn N:` is a turn marker; a concede is followed by `wins the game`, sometimes AFTER the score line (confirms the same game, not a new one); games with no opening lines (log starts mid-game, opponent left between games) still count; a match is decided only by `wins the match`, a 2-game lead, or the history file -- logs that stop mid-match are `incomplete`, never draws; **`.dat` card ids are CARDTEXTURE_NUMBERs, `mtgo.log` ids are catalog ids** (`load_card_names` returns both maps from `CardDataSource/*.xml`). `.dat` and history timestamps are both local time; link by numeric game id or opponent + start within 30 min. `analysis/observed_deck_classifier.py` names an archetype from PARTIAL lists: rarity-weighted overlap vs same-format scraped decklists in a window around the match date, labels through `analysis.archetypes.normalize` (non-fuzzy -- fuzzy merged Abzan Amalia into 5C Combo), confidence scaled by distinct cards seen, basics ignored. `scripts/import_mtgo_matches.py` is DRY-RUN by default; `--commit` adds `mtgo_match_id` + partial unique index (mirrors `arena_match_id`), `source='mtgo_log'`, `backfill_status` live (own deck named) / orphan (-> Resolve dialog), per-game rows in `match_log_games`. History links are ONE-TO-ONE (`assign_history`: game-id hits, then smallest time gap -- a nearest-match pass let a rematch inherit an earlier result). Each match gets a `kind` from history flags: tournament / league / casual (PlayIntensity 2/4, player-created rooms) / precon (DeckCreationStyle 1: MTGO's deck, excluded by default `--kinds`). Default sources = live install + every snapshot under `raw_root()` (`E:\mtg-data\raw\mtgo`; mtgo.log is per-session). Real corpus (443 files): parse 100%, score cross-check 378/378, card ids 2359/2359, .dat vs history 0 conflicts, 415 decided (casual 334, league 34, tournament 33, precon 13). Verified on a COPY of the live DB: 402 inserted, re-run 0, the 109 existing rows byte-identical; `get_matches`/`get_matchup_stats`/`get_trend_data`/`matchup_advisor.get_advice` and the Match Log tab (offscreen) read them. Known: Match Log shows the newest 200 rows (existing limit); My Decks > Match History filters by `my_deck_id`, which MTGO rows lack. **Live commit DONE 2026-09-27 21:10 after sign-off** (casual included, labeled `MTGO Casual`): backup `E:\mtg-data\mtg_meta.backup-2026-09-27-pre-mtgo.db`, 402 rows (188-214), 821 per-game rows, re-run 0, 109 existing rows byte-identical. Rollback: delete `match_log_games` rows of `source='mtgo_log'` matches, then those `match_log` rows. Raw MTGO snapshot in gitignored `data/raw/mtgo/2026-09-27/` (chat files never read). 51 new tests (fixtures synthetic -- repo is public); suite **938 passed, 2 skipped** (Pinecone, no key).)

Earlier 2026-09-22: (**Personal match stats were blind to half your own matches** -- fixed on `fix/data-pipeline-2026-09-20`. `match_log` links a row to your deck TWO ways: the legacy free-text `my_deck` and `my_deck_id`, the `saved_decks` FK that the MTGA importer and the Match Log 'Resolve...' dialog write. `get_matchup_stats` / `get_overall_stats` / `get_trend_data` / `get_matches` all filtered on the TEXT column alone, so every id-linked row with a blank `my_deck` was invisible: on the live DB **15 of 109 rows** (plus 73 with neither link -- the Resolve backlog, correctly excluded). Live effect of the fix: Izzet Prowess **4 -> 10 matches / 8 opponents**, Dimir Aggro 7 -> 9, Izzet Looting 1 -> 5. Five consumers silently showed nothing and now have data: Event Optimizer's personal column, the hypotheses tab's evidence, the prep checklist, Simulate's prior, and `analysis/matchup_advisor.get_advice` -- which until today returned 'No match data logged yet. Play some games first.' for every deck. One shared `_my_deck_clause()` + `_my_deck_params()` in `db/match_log.py`. **Binding trap caught by test before it shipped:** the clause first used numbered `?1` placeholders, but `get_matches` appends its format filter BEFORE the deck clause, and SQLite assigns a plain `?` the next free index -- so `?1` would have bound the deck match to the FORMAT string. Plain placeholders + explicit params instead. 8 tests (`tests/test_match_log_deck_linking.py`). Suite **838 passed**. **ROADMAP reality audit** (three stale lines found this week): 'Card-name decklist search' shipped 2026-04-21, 'Event Finder bookmarks + calendar export' shipped 2026-06-04, 'Matchup hypothesis tracker' shipped (db/hypotheses.py + a Tournament Prep sub-tab, 0 rows logged) -- all now checked off. Still genuinely open and now UNBLOCKED by this fix: `matchup_advisor.get_advice` has zero callers -- the analysis exists, nothing surfaces it.)

Earlier 2026-09-22: (**Event Hub `.ics` export made RFC 5545-valid** on `fix/data-pipeline-2026-09-20`. Checking off ROADMAP 'Event Finder bookmarks + calendar export' found the feature already shipped (bookmarks table + Event Hub star/status UI + an 'Export .ics' button), but the hand-rolled generator violated the spec in four ways, each of which bites on real data: (1) TEXT values were NOT escaped -- a store called `Gamer's Haven, LLC` hands the client a second value at the comma and everything after it is dropped (s3.3.11); worse, a personal note containing a real newline ENDED the content line, truncating DESCRIPTION and corrupting the rest of the VEVENT; (2) no `DTSTAMP`, which every VEVENT must carry (s3.6.1) -- Google Calendar and Outlook reject or silently rewrite events without it; (3) content lines ran to 93 octets against the 75-octet limit with no folding (s3.1); (4) the GUI wrote the payload with `open(path, 'w')`, and Windows text mode translated our CRLF's LF again, putting **CR CR LF** on disk. Fixed: `_ics_text()` (backslash first, then `;` `,` then newlines), `_fold()` (75 OCTETS, never mid-character, continuation lines prefixed with a space), `DTSTAMP` stamped once per export, and a new `write_ics(path, bookmarks) -> count` that opens with `newline=''` (the GUI now calls it and reports the VEVENT count it actually wrote, not `len(going)` -- dateless rows are skipped). `tests/test_event_ics_export.py` (12) asserts against a minimal unfold+unescape parser, i.e. what a calendar app reads, not the string we build; 8 of them were RED. Live export of the 4 saved RCQs: longest line 75 octets, 4 DTSTAMPs, no CR CR LF. Suite **830 passed**.)

Earlier 2026-09-21: (**Puzzle Trainer T1.1 -- spaced repetition + daily feed SHIPPED** on `fix/data-pipeline-2026-09-20`, spec `docs/superpowers/specs/2026-09-21-puzzle-spaced-repetition-design.md`, plan `docs/superpowers/plans/2026-09-21-puzzle-spaced-repetition.md`. Decisions with the user: session with a daily target + auto top-up (C), a ladder for EVERY puzzle (B), and a schedule DERIVED from `puzzle_attempts` -- no new table, no dual-write. `analysis/puzzles/spaced_repetition.py` (pure): `INTERVALS=(1,3,7,14,30,90)`, rung = trailing run of `correct` verdicts, any other verdict resets to rung 0 (due tomorrow), six corrects retire the puzzle; `schedule_for` / `build_session` (due first, most overdue first, then new) / `streak` (consecutive days with attempts >= target, ending today or yesterday). `analysis/puzzles/feed.py` (DB-aware, Qt-free): `todays_feed(category, target, today, top_up=)` -> `Feed(puzzles, done_today, due_count, new_count, generated, remaining, next_due)`; never serves a puzzle attempted today (a miss comes back TOMORROW -- the old queue re-served it immediately, right after the answer was revealed); tops up `drill_outs` only, exactly the shortfall, via `drill_generator.generate_drills` with seed `date*1000 + drills_already_minted_today` (a second top-up the same day continues the sequence instead of replaying the first k), persisted like `scripts/seed_drills.py`; silent when no 60-card decklist is sampleable. `db/puzzles.py`: `get_attempt_log()`, `count_puzzles_created_since()`. Timestamps are UTC `Z`; `attempt_date()` maps them to LOCAL calendar days. Solve tab: `Daily target` spinbox (1-50, default 10, persisted `tabs.puzzles.daily_target`), header `Today n/N · k due · m new · streak s🔥`, done state `Done for today ✓ -- next reviews due <date>` with a **Keep going** button that raises the target in memory only. **Found + fixed on the way:** PyQt6 ABORTS the process on an exception inside a slot (a `str` where `gui.state.PREFERENCES_PATH` expects a `Path` killed pytest silently with exit 127) -- EVERY Solve-tab slot path is now guarded: `_load_next_puzzle` degrades to a 'Feed unavailable: ... F5' message and the header to `Today ?/N` when the feed raises (e.g. `database is locked` while a scrape holds the live DB), `_top_up`'s `save_puzzle` loop is inside its try (a partial batch still counts toward the next seed), and `Keep going`'s in-memory override is cleared by a category change; note that opening the Puzzles tab is now a WRITE path to the live DB (top-up mints drill rows at construction -- decision C); and the feed's due-first order exposed that a BOARD puzzle's `PuzzleSceneWidget` declares a ~720px minimum height, pushing MainWindow to 947px past the 900px GR-7 gate (the old newest-first order happened to land on a boardless drill) -> the board is now inside a `QScrollArea` like the other tall tabs. Live check (read-only): 6 due (the six July attempts were on six distinct puzzles), 43 new, 0 generated, remaining 10. Tests: `test_spaced_repetition.py` (13), `test_puzzle_feed.py` (11), `test_puzzles_tab.py` (+2). Suite **816 passed, 0 skipped**. Also this afternoon: ROADMAP 'Card-name decklist search' was shipped 2026-04-21 (checked off, AND/OR pinned by test).)

Earlier 2026-09-21: (**Date-normalization sweep (NEXT_STEPS #6) DONE** on `fix/data-pipeline-2026-09-20`, while the full MTGTop8 backfill runs: every inline `CASE WHEN instr(date,'/')...` copy (14 SQL sites across `analysis/win_rates.py` (`_DATE_KEY`/`_MATCH_DATE_KEY`/`_dt_to_db_str`/`_parse_match_date`), `card_adoption.py` x2, `scout.py` x2, `deck_analysis.py` x2, `cross_source_dedup.py` (+ its Python `_normalize_date` copy), `scrapers/challenges.py`, `gui/tabs/dashboard.py`, `gui/widgets/archetype_detail.py` x2, `gui/tabs/ask_claude.py`, `gui/tabs/set_analysis.py`, `gui/tabs/search.py` (+ its Python `_to_sortable` copy), `scripts/generate_site_data.py`) now uses `db.helpers.SQL_NORM_DATE`, and every `since`/`until`/bucket literal beside them went from `%Y%m%d` to ISO in the SAME edit (a half-migration returns an empty result, not an error -- `card_adoption` compares the SQL key in Python). `analysis/field_optimizer.py`'s two sites lived in `_legacy_unused_compute_deck_ev_moved_to_deck_ev_module` (191 lines, zero callers) -> deleted. `gui/tabs/search.py`'s query builder lifted out of the worker closure as `_deck_search_sql()` so the ISO bounds are testable; the date inputs are no longer compacted. WHY: the census (read-only) showed `events.date` 2,278 ISO + 4,926 dd/mm/yy, `matches.event_date` 320k ISO + 10k dd/mm/yy, and `guides.date` 754/754 **dd/mm/yyyy** -- the inline 2-branch copies read a 4-digit year as `'20'+'20'` = 2020 (the two guides sites already carried a hand-patched 3-branch variant). `tests/test_date_normalization_sweep.py` (19): one tmp-DB fixture with ISO + dd/mm/yy + dd/mm/yyyy rows exercises every site end-to-end (16 were RED on the old code via the dd/mm/yyyy row) plus a multi-line-aware regex guard that no `CASE WHEN instr(..date..,'/')` copy remains (probe-verified) and a pin that `cross_source_dedup._score_confidence` still treats the three shapes of one date as equal. Live-DB equivalence (read-only, one transaction per table): `replace(SQL_NORM_DATE,'-','') <> old` = **0** on 7,244 events / 330,491 matches / 754 guides; positive control: variant A on guides = 752/754 wrong. Suite **783 passed** (+ `test_drill_generator::test_generation_is_deterministic` deselected: it samples the LIVE `decks` table `ORDER BY id DESC` and the backfill inserts between its two calls -- pre-existing, passes when nothing is writing). The 06:00 pipeline's log now reads `[prefs] Active formats: modern, standard, pioneer, legacy, pauper` and `scrape_state.json` has all five per-format entries (07:03) -- Bug 1 + Bug 3 verified in production. **Crash-log litter fixed:** `tests/test_crash_handler.py` set `crash_handler._LOG_DIR` to ITSELF (a no-op stub), so every suite run appended an empty `=== <ts> ===` header to the real `logs/gui_crash_<today>.log` (8 today); now `tmp_path` + an assertion the header lands there. **Live-DB test guard** (`tests/conftest.py::_no_live_db`, the DB analogue of the network guard): every test gets an EMPTY tmp `DB_PATH`/`ARCHIVE_PATH` unless `@pytest.mark.live_db`; because ~25 modules capture `DB_PATH as CENTRAL_DB_PATH` at import, the fixture sweeps `sys.modules` for captured copies on the way in and restores them on the way out (a module first imported inside a guarded test would otherwise keep the tmp path forever). It exposed **15 tests silently reading the live DB** (9 `test_mcp_server`, 3 GR-4 auto-populate, 2 MainWindow min-height, the `is_all_formats` regression) and **3 that were skipping instead of testing** (`test_conversion` reference case, both drill seeds) -- all now explicitly `live_db` (21 tests). `test_generation_is_deterministic` wraps its two calls in one `BEGIN` read snapshot so a concurrent scrape cannot flake it (3/3 green under the running backfill). Suite **789 passed, 0 skipped**. `tests/test_live_db_guard.py` (4).)

Earlier 2026-09-21: (**Two crashes surfaced by the first real `fill_database.py` run, both fixed** on `fix/data-pipeline-2026-09-20`. **(1) `data/preferences.json` was corrupt** -- valid JSON + a stale tail, `formats` gone -- written at 03:50 DURING the test suite. Root cause: `UIState` saves via a `threading.Timer`; `tests/test_ui_state.py` monkeypatches `PREFERENCES_PATH` to a tmp file but a test that sets state without `flush()` leaves a timer that fires AFTER teardown restores the real path (every dashboard test does the same through the format combo -> `UIState.set`); several such timers racing `open('w')` with PER-INSTANCE locks wrote a shorter payload over a longer one. Reproduced. This is the most likely mechanism behind the July `formats` loss too. Fix: process-wide `_FILE_LOCK`, atomic `.tmp` + `os.replace()` (the old 'leftover tail bytes' comment blamed tmp+replace -- it was this race), `UIState.cancel_all_pending()` over a weakref registry, and an AUTOUSE `tests/conftest.py` fixture that cancels pending saves after EVERY test. File restored from the 11:17 backup; corrupt copy kept as `preferences.json.bak-<stamp>-corrupt`; a full suite run now leaves it intact (verified). **(2) `fill_database.py` step 3 raised `ImportError: cannot import name 'HEADERS' from 'scrapers.mtgtop8'`** -- `scrapers/backfill.py` imported a name that `mtgtop8` stopped exporting in `a397da8` (2026-07-01) and never used it; nothing imported `backfill` at test time, so the 3-year backfill has been unrunnable for 11 weeks independently of Scryfall. Fixed + `tests/test_scraper_imports.py` (every real `scrapers/` module imports; the 46 `_*.py` one-off scripts are excluded). That test then hit the stdout double-wrap in `scrapers/mtgmelee_scraper.py` (closed pytest's capture) -> swept for good: `db/helpers.py::force_utf8_stdio()` (in-place `reconfigure`) replaces the six remaining unguarded sites (`main.py`, `mtgmelee_scraper.py`, `scripts/analyze_duplicates.py`, `scripts/backfill_fingerprints.py`, `scripts/sync_archetypes.py`, `analysis/query.py`; scripts call it AFTER their `sys.path` insert) and `fill_database.py` / `run_fill_from_prefs.py` delegate; `tests/test_stdio_hygiene.py` AST-scans main/fill_database/run_gui/scrapers/scripts/analysis/db and rejects any unguarded module-level re-wrap. Suite **740 passed, 0 failed**. `fill_database.py` relaunched 2026-09-21 ~04:20: step 3 confirmed running (modern, standard, pioneer, legacy, pauper; cutoff 2023-09-22) -> `logs/fill_database_2026-09-21.log`. **EV field-share fallback (NEXT_STEPS #8) shipped:** `deck_ev._default_field_shares(format, con=)` -> `(shares, source)`; when the 14d `decks` window is empty it falls back to matches-derived field shares from `conversion_by_archetype`; `compute_deck_ev` reports `field_source` (`explicit` | `decks-14d` | `matches-14d`), shown in the EV widget subtitle; 4 tests. **The 04:20 backfill run then "completed" in 39 min with exit 0 after a DNS blip** -- `_scrape_year_page` treated ANY fetch failure as `hit_cutoff=True`, so every remaining year/format finished in seconds at +0 (Modern got +101 events / +1,116 decks before the blip). Fixed: `BackfillFetchError` + same-page retry (4 attempts, 30/60/120s) then abort the format; `fill_database.main()` prints `*** BACKFILL INCOMPLETE ***` and exits 2 when any format failed. **Bigger finding while adding Pauper's ids: `YEAR_META` was WRONG for Pioneer/Modern/Legacy 2022-2025** (extrapolated from Standard; e.g. Modern 2025 = 310, live = 315). An unknown id makes MTGTop8 serve the format's CURRENT listing, so every historical backfill of those years re-listed the current year and stored nothing -- why Modern has 959 events to Standard's 4,070. No cross-format pollution (probed). Now `fetch_year_metas()` parses the live format page's 'All YYYY Decks' links; the table (rewritten from live, incl. pauper + vintage) is a fallback and a staleness warning. 11 tests in `tests/test_backfill_resilience.py`. **Then:** `db/scrape_state.py` write made locked + atomic (same race class as UIState); `backfill._process_event` now stores an event only if FULLY fetched (event page + every deck page), else rolls it back (`_delete_event`) -- `existing_ids` would otherwise skip a partial event forever; `run_backfill` tolerates isolated event failures but aborts the format after 5 consecutive (outage), summary carries `event_failures`; 25 zero-deck / card-less mtgtop8 events (22 from the blip, 3 older) deleted from the live DB for re-fetch. **Test hygiene:** `tests/conftest.py` blocks real network access at DNS unless `@pytest.mark.network` -- a `test_backfill_resilience` fixture with an unstubbed `_get` had scraped 20 real Vintage events (199 decks, complete) into the live DB; kept. Suite **761 passed, 0 failed** incl. the live Pinecone tests (skip without a key). **Pagination bug (pre-existing):** `_scrape_year_page` returned only NEW events, so a page of already-known events was indistinguishable from an empty page and `run_backfill` ended the year after two such pages -- Modern 2026 Jan-Aug was never fetched (pages 1-2 are always known from the daily scrape). Now the page also reports every id it saw; a year ends only on cutoff, an empty page, a repeated page (MTGTop8 serves the last page past the end) or `MAX_PAGES_PER_YEAR=400`. 2 tests; suite **766 passed**. FULL backfill relaunched ~07:05 with `POLITE_MAX_REQUESTS_PER_RUN=200000` (rate gate unchanged) -> `logs/fill_database_2026-09-21_full.log`; baseline in the session scratchpad: mtgtop8 events per year showed Modern 2026+2023 only, Pioneer/Legacy/Pauper 2026 only.)

Earlier 2026-09-21: (**CHAPIN_METRICS.md Task 2 -- conversion ratio + the Cascade status** on `fix/data-pipeline-2026-09-20`: new `analysis/conversion.py::conversion_by_archetype(format, since, until=, min_players=16, cut=8, con=)` -> `{arch: {field_share, top_share, conversion, match_wr, matches, events, events_total, ci_low, ci_high}}` -- field AND top cut from the `matches` table only (never `decks`: top-cut biased, different scraper's labels); top cut approximated by win count per event, flat top-8, no tiebreakers/drops/byes (a signal, not a standing); Wilson CI via `analysis.wilson.wilson_bounds`; dates via `SQL_NORM_DATE` (the reference filtered `LIKE '____-__-__'` and silently dropped every dd/mm/yy row). Ported from `scripts/data_health_report.py` and verified **digit-for-digit** against it on the same DB; the script now delegates to the module (output byte-identical). `meta_scoring.classify_status(share, wr, conversion=None)` returns **`Cascade` `#e67e22`** when share >= 3%, conversion <= 1.02 and 48% <= WR <= 52% (Chapin IC-02: popular because it is popular); the 4 original statuses and the 2-arg call are unchanged. `score_standings(..., conversions=None)` plumbs it; the dashboard computes conversions in `_load_panel_data` (worker; 0.3s typical, 1.8s All-Time/all-formats) so the Win Rate panel's Status column shows Cascade, with a tooltip explaining the ratio (`_status_tooltip`). **The doc's fixture table is stale by one scrape**: it was computed on the 09-19 DB (106 qualifying events); today's DB has 112 (Boros 9.55/11.94/1.25 vs 9.63/12.50/1.30) -- the live test pins to the doc within scrape-drift tolerance and asserts the flagged set {Jeskai Blink, Izzet Prowess, Goryo's Vengeance, Amulet Titan} exactly. 10 tests in `tests/test_conversion.py`; suite **578 passed, 0 failed**. **Task 3 -- Bo3 match math (MG-12) also shipped:** new pure `analysis/match_math.py` -- `match_winrate(p1, q) = p1(2q-q^2) + (1-p1)q^2`, `implied_q(p1, P)` (closed-form '+' root of the quadratic; `P` at p1=0.5), `required_q(p1, target)` (None when q would exceed 1); Chapin's three worked cases reproduce to 3dp, round-trips + boundaries tested. `deck_ev.compute_deck_ev(..., use_match_math=False)`: default path is the old flat bump (unchanged numbers, one release); `True` applies the sideboard bump to the post-board game WR `q` implied by the observed match WR and recomposes the Bo3. **Game 1 is held at the observed match WR** on every row (scraped rows are match-level only; p1/q are not separately observable); the GLOBAL G1 prior from `match_log` (`_game_one_prior()`, 56.9% n=109) is reported as `g1_prior` for the UI, not used per row. Every row now carries `math` ('flat-bump'|'implied-q'), `p1`, `implied_q`, `required_q_for_even`. EV widget: new **'Q for 50%'** column (only for matchups still under 50% post-board; tooltip = the sentence RC prep wants) + G1 prior in the subtitle. **Honest magnitude on real data** (Esper Blink, matches-derived Modern field): flat vs math differ 0-0.5pp per matchup, field-weighted WR identical at 2dp -- the refinement the doc predicted, not a headline. Note: `_default_field_shares` (decks-derived, 14d) is EMPTY for Modern until the MTGTop8 backfill runs, so `compute_deck_ev` errors on Modern decks without explicit `field_shares`; the matches-derived `conversion_by_archetype` field shares are a working substitute (follow-up: fall back to them). 24 tests in `tests/test_match_math.py`; suite **602 passed, 0 failed**.)

Earlier 2026-09-20: (**Data-pipeline fixes, Bug 2 of `docs/prompts/DATA_PIPELINE_FIXES.md`** on `fix/data-pipeline-2026-09-20`: **Scryfall bulk API changed shape** (~2026-07-26) -- the `/bulk-data` index dropped `download_uri`+`size` for `jsonl_download_uri` (gzipped JSONL, `application/gzip`, no Content-Encoding) + `compressed_size`; `scrapers/scryfall.py::download_bulk_data` raised `KeyError: 'download_uri'`, which was fatal inside `fill_database.py` step 2 so steps 3-6 (incl. the 3-year MTGTop8 backfill) **never ran**, and card data went 8 weeks stale. Fix = `_pick_bulk_download()` (prefers `jsonl_download_uri`, falls back to legacy `download_uri`, raises naming the keys present) + `_stream_to_json_array()` (gunzip -> validate one object per line -> single JSON array; on-disk format UNCHANGED so `_build_bulk_cache`/`enrich_cards` are untouched; writes `BULK_PATH+'.tmp'` then `os.replace()` so a failed download cannot leave a truncated 200 MB file) + `_ProgressReader`; `scryfall_meta.json` now also records `format` + `card_count`. `fill_database.py::main` wraps steps 2 and 5 in `_run_optional()` -- Scryfall is enrichment, a failure warns and continues (KeyboardInterrupt still propagates). **Second, undocumented crash fixed in the same file:** module-level `sys.stdout = io.TextIOWrapper(sys.stdout.buffer, ...)` orphaned the previous wrapper, whose `__del__` closed the shared buffer -- any caller that had already wrapped stdout (the scratch backfill runner, pytest capture) died with `ValueError: I/O operation on closed file` (this morning's `logs/backfill_mtgtop8_2026-09-20.log`). Now `_force_utf8_stdio()` calls `reconfigure()` in place. Verified: real download 24 MB gz -> 204 MB array, **38,906 cards**, no `.tmp`, `_bulk_is_fresh()` True, `_get_bulk_cache()` 40,256 variants; 8 new tests in `tests/test_scryfall_bulk_download.py`; suite **527 passed, 1 failed** -- the failure (`test_is_all_formats.py::test_regression_archetype_trend_all_returns_data`, `fmt='all'` -> 0 rows while `standard` has rows) is PRE-EXISTING (stash-confirmed) and smells like the mixed `dd/mm/yy`/ISO date comparison that Bug 3 targets. **Still open from the same doc:** Bug 1 code work (loud defaulted-vs-configured warning in `load_formats`, dedupe with `fill_database._load_formats` into `db/helpers.py`, GUI `formats` write path, tests) and Bug 3 / `CHAPIN_METRICS.md` Task 1 (per-format freshness guard). Data state today: Modern match rows are flowing again after the `formats` config repair (11,218 in 2026-09); **Pioneer has zero `matches` rows since 2026-05** even after a 20-page melee pass, so melee has nothing for it -- the unblocked MTGTop8 backfill (step 3) is the untested source. `.gitignore` now covers `data/preferences.json.bak-*` + `_claude_probe*.py`. **Bug 1 (same doc) also shipped, same branch:** ONE implementation of the active-format decision -- `db/helpers.py::load_active_formats(prefs_path, log=print)` + `DEFAULT_FORMATS` -- and both drivers (`fill_database._load_formats`, `scripts/run_fill_from_prefs.load_formats`) delegate to it. A fallback never looks like a setting: missing file / malformed JSON / no `formats` key / empty list / non-list all print `[prefs] WARNING: <reason> -- DEFAULTING to standard only. Modern/Pioneer will not be scraped. Fix: ...` before the `[prefs] Active formats:` line. **The GUI write path that lost the key was NOT Settings** (it does write `formats`) -- it was `gui/state.py::UIState._save_now`, which merged its LAUNCH-TIME snapshot (`disk.update(self._prefs)`) over the file, so a freshly saved Settings format selection was reverted by the next debounced UI-state save (reproduced), and an unreadable file at both load and save time produced a `ui_state`-only file. UIState now owns ONLY `ui_state`: disk is the source of truth for every other key, the snapshot is just the fallback when disk is unreadable. `run_fill_from_prefs.py` also carried the stdout double-wrap crash at import; fixed with in-place `reconfigure()`. 11 new tests (`tests/test_active_formats.py` 9 + 2 in `test_ui_state.py`); suite **538 passed, 1 failed** (same pre-existing `test_is_all_formats`). Follow-up, NOT done: 4 more module-level `sys.stdout = TextIOWrapper(...)` sites (`analysis/query.py`, `main.py`, `scripts/analyze_duplicates.py`, `scripts/backfill_fingerprints.py`) have the same import hazard -- sweep them the same way. **Bug 3 / `CHAPIN_METRICS.md` Task 1 (per-format freshness guard) shipped, same branch:** `db/helpers.py::normalize_event_date()` (Python) + `SQL_NORM_DATE` (SQL template, `.format(col=...)`) both yield ISO `YYYY-MM-DD` for `YYYY-MM-DD` / `dd/mm/yy` / `dd/mm/yyyy`; `analysis/deck_ev.py` refactored onto it (output byte-identical). New `analysis/data_health.py::format_freshness(formats=None, con=, today=)` -> `{fmt: {last_match_date, last_event_date, matches_30d, matches_prev_30d, days_stale, status}}` with fresh (<10d) / stale (10-30d) / dead (>30d or 0 rows in 60d), MAX() over normalized dates only, junk rows ignored; live DB 0.7s. Dashboard: freshness chip (`QLabel#freshnessChip`, green/amber/red, tooltip = `describe_freshness`) beside the format combo, computed in `_load_panel_data` (worker thread) and applied by `_apply_freshness`; when the selected format is dead, a red banner (`QLabel#staleBanner`, new `theme.ERR_BG`) appears on ALL THREE panels + the chart area; the 'all' view reports the worst format and lists dead ones. `scrape_state.json` is per-format: Qt-free `db/scrape_state.py` (`read_scrape_state` / `write_scrape_state(status, error, fmt)` / `format_scrape_state(fmt)` -> `scope: format|global`), old flat shape still read + written for the global fields, `gui/tray_icon.py` delegates; **the scheduled driver now records a per-format outcome** (`run_fill_from_prefs.record_format_outcomes`) -- it never wrote scrape state before, which is why the file only ever reflected GUI runs. **Also fixed:** `win_rates._archetype_trend_from_matches` filtered `format='all'` literally (the fallback path the earlier is_all_formats fix missed) -- this was the `test_is_all_formats` failure, NOT a date bug; it surfaced only because Standard's decks table thinned out. 40 new tests (`test_data_health.py` 23, `test_dashboard_freshness.py` 4, +1 driver, +1 fallback); suite **568 passed, 0 failed**. Live freshness 2026-09-20: Modern/Standard/Legacy fresh (last 09-13), Pauper fresh (09-19), **Pioneer dead (134d, last 2026-05-09)**. Follow-ups: ~18 more inline `CASE WHEN instr(date,'/')` copies (win_rates `_DATE_KEY`/`_MATCH_DATE_KEY`, scout, field_optimizer, card_adoption, dashboard recent, archetype_detail, ...) still produce compact `YYYYMMDD` -- migrate to `SQL_NORM_DATE` one call site at a time (each needs its `since` literal switched to ISO); Modern/Standard/Legacy all stopping at 09-13 while Pauper reaches 09-19 is worth a melee check.)

Earlier 2026-07-11: (**GUI polish Wave C — arc COMPLETE, all 9 gripes closed** on `bob/bob-20260710-231652-ed02`: **GR-3** compact 32px icon-only chart toolbar (objectName-scoped QSS `QToolBar#mplNavToolbar`) + shared `_place_legend()` putting every multi-series legend OUTSIDE the axes (entry-per-series, `ncol=ceil(n/10)` so Top-N=20 doesn't collapse the axes) + `constrained_layout` (all sticky `tight_layout()` calls removed); **GR-6** Decklist sub-tab rebuilt as `gui/widgets/decklist_pane.py::DecklistPane` — type groups w/ counts (read-only card_data), mana-curve mini-bar, pips, card-hover; "(auto-imported <date>)" display-stripped, DB rows byte-identical; **GR-7** boardless scenes (drill_outs) render question-card layout via `puzzle_scene.is_boardless()` + splitter collapse, board puzzles unaffected; **min-height** EventWidget/SettingsTab/DeckAnalyzerTab QScrollArea-wrapped — MainWindow minimumSizeHint ~1460→746px. Suite **515 passed, 2 skipped** (+40). Known NEW finding (pre-existing, FIXED 2026-07-12 cc90c75): settings.py "Storage" QGroupBox never added to a layout — wired into the scroll content; renders for the first time. GUI polish handoff `../harness/handoffs/mta-gui-polish-2026-07-10.md` EXECUTED.)

Last updated: 2026-09-22 (**Populated-DB correctness pass, part 5 — the Equilibrium button
failed on every fresh install.** `analysis/equilibrium.py::nash_equilibrium` documents *"Falls
back to replicator dynamics if scipy fails"* and has the machinery for it (a broad
`except Exception: return replicator_dynamics(...)`), but `from scipy.optimize import linprog`
sat **14 lines above the `try`**, so an ImportError escaped rather than falling back — and
**scipy is not in `requirements.txt`**, making "absent" the state of every fresh clone.
`gui/tabs/heatmap_tab.py:1421` calls `analyze_metagame(..., method="nash")` explicitly, so the
Matchup Data tab's Equilibrium button reported an error instead of computing (not a crash: the
GUI shows `theme.friendly_error`). The repo already had the correct pattern at
`gui/tabs/deck_analyzer.py:861` (`try: from scipy.stats import hypergeom / except ImportError:`
with a manual `math.comb` fallback). Fix = move the import inside the existing try; no new
logic. `tests/test_nash_scipy_fallback.py` (5 tests) simulates an absent scipy via `sys.modules`
so it behaves the same with or without scipy installed, and pins the import's placement in
source — without that pin the other four would pass on any machine that has scipy. **Left as a
product decision: whether to add `scipy` to requirements.txt.** The codebase treats scipy as
optional, and the replicator fallback agrees with the LP answer to ~1e-6 on textbook RPS.
Probed CLEAN and left alone: `replicator_dynamics` (exactly 1/3 each on RPS, shares sum to 1),
`detect_rps_cycles`, `simulate_tournament`. Also swept for further defensive-`.get()` bugs of
the `meta_share` class and found **none** — all 90 raw hits read external data (MTGA/Scryfall/
HTML/env), where the default is correct; correcting my own earlier guess that more existed.

Earlier 2026-09-22 (**Populated-DB correctness pass, part 4 — the Prep Checklist could
never flag a sideboard GAP, plus a self-inflicted regression caught pre-release.**
(1) `analysis/win_rates.py::get_meta_standings` has TWO implementations behind one documented
shape — the placement-based path (the default) and `_meta_standings_from_matches` (a sparse-data
fallback) — and **only the fallback emitted a `meta_share` key**. Consumers wrote
`s.get("meta_share", 0)` and silently received 0 forever. `gui/tabs/prep_checklist.py:185` does
this, so its Meta % column read **0.0% for every opponent** and `_readiness()`'s
`if meta_share >= 0.05: return "GAP"` branch was **unreachable** — a missing sideboard plan
against a 25%-of-the-field deck reported "LOW PRIO". Measured: 5 of 6 opponents should be GAP,
all 6 read LOW PRIO. That is the Team Resolve RC-prep workflow reporting that nothing matters.
`analysis/deck_recommender.py:66` shares the bug but its only consumer does not render the
field, so it was latent. Fixed at the root (both paths now agree), computed over the trimmed
list. `tests/test_meta_share_on_standings.py` (6 tests; reverting fails all 6).
(2) **A regression I introduced in `8d9c562`:** making `top8_rate` `None` put a None into
`get_meta_standings`' sort key `(avg_points, top8_rate)`. Python compares the second tuple
element only when the first TIES, and `avg_points` is a rounded average, so this raised
`TypeError` intermittently and would have taken out Dashboard + Charts + CLI together. **The
637-green suite did not catch it** — no fixture produced an avg_points tie with mixed
measurability. Found by auditing all 20 `top8_rate` uses for None-safety, which showed this sort
was the only unguarded one. Unmeasurable now sorts last (`-1.0`). **Lesson: a green suite is not
evidence that a new sentinel is safe — grep every consumer of the changed field, including
comparisons and sort keys, not just formatting sites.**

Earlier 2026-09-22 (**Populated-DB correctness pass, part 3 — a format's most-played deck
was labelled "Fringe".** Invariant-probing the numeric engines (`meta_scoring`, `tournament`,
`equilibrium`, `field_optimizer`, `ratings` — none of which had any test coverage).
`analysis/meta_scoring.py::classify_status` has four labels, and three of its rules require an
EXTREME win rate (Pillar needs >=54%, Trap needs <48%, Underplayed needs <3% share AND >=54%),
so a deck with a large share and an ORDINARY 48-54% win rate — the most common region of any
real metagame — fell through to the catch-all, "Fringe". Measured: **24 of 24** cells in that
region. The format's defining deck at a flat 50% win rate displayed "Fringe" in the Dashboard
Status column. **A bug rather than a taste question**, because the code contradicted its own
contract in two places: `meta_scoring.py:12` and the user-facing legend at `dashboard.py:496`
both define Fringe as *low share*. Fix = a fifth label `_ESTABLISHED` (blue `#4a9edd`) for that
cell, plus the tooltip line so the legend matches what the column can show; the Status column
reads `status_color` from the data with no hardcoded label map, so no rendering change was
needed. **The word is team vocabulary, not logic** — rename `_ESTABLISHED` plus one tooltip line
to change it. `tests/test_meta_status_labels.py` (37 tests; reverting fails 33). Probed CLEAN in
the same pass and left alone: `swiss_rounds` matches the DCI table and is monotonic over
2..1199, `encounter_probability` is a proper hypergeometric PMF (sums to 1 across 630 parameter
combinations), `prep_priority` stays in 0-100. **Cleared, not a bug:** `top_cut_size` is
non-monotonic (8->8, 16->4, 32->8) but that is MTR Appendix E, as its docstring states.

Earlier 2026-09-22 (**Populated-DB correctness pass, part 2 — burn spells were invisible
to every deck-evaluation engine.** Extending the populated-DB method from placement data to
*card* data turned up a defect in three engines at once. `analysis/blunders.py:274` and
`analysis/chapin.py:117` tested for the literal substring `"deals damage to target"`, and
`analysis/deck_roles.py:32` for `"deals damage to"` — none of which can occur in real oracle
text, because the damage amount sits between the two words (*"Lightning Bolt deals 3 damage to
any target."*). Every damage-based removal spell was therefore invisible to all three: a Mono Red
deck with 4 burn spells reported **"Very low interaction: only 0 interactive spells"** (a *major*
issue worth 10 blunder points) and scored **0.0 on Chapin's Answers** principle. This is not a
wording preference — `analysis/sb_advisor.py:48` in this same repo already matches
`deals? \d+ damage to any target`, so one part of the codebase had the template right and three
did not. **All three engines had ZERO test coverage**, which is how it survived. Fix = one shared
predicate `analysis/card_text.py::is_damage_removal`, called by all three; deliberately narrow
(it answers only the damage question — each engine keeps its own destroy/exile/counter/bounce
list, since those legitimately differ), and the target clause is **required** so self-damage
("this land deals 1 damage to you") is not counted as removal. Measured: Mono Red blunder 20.0
*Fair* → 14.0 *Good*, Answers 0.0 → 6.7; **Izzet Prowess** (this project's focus deck) Answers
0.0 → 10.0 with the interaction issue gone. A repo-wide grep for every `"...damage to..."` literal then found a **fourth** copy the
tab-probe could never have reached: `gui/widgets/archetype_detail.py:721`, feeding the Tech
Choices role grouping, so burn spells were grouped as Threat/Utility rather than Removal.
`tests/test_damage_removal_detection.py` (19 tests — 7 real templates, 6 false-positive guards,
the mechanism pinned, one end-to-end per site; neutering the predicate fails 11). Confirmed working in the same drive and left alone:
`deck_roles` classifies all 5 seeded archetypes correctly, `blunders` catches both
deliberately-broken decks (12 lands → major land_count; all-6-drops → major mana_curve), Chapin
principles all within 0-10.

Earlier 2026-09-22 (**Populated-DB correctness pass**: two display-layer bugs that an
empty database renders identically to "no data", so every prior headless check missed them.
(1) **Recent Top Finishes listed a day's results backwards** — see §6 Dashboard. (2) **`top8_rate`
was not a rate.** `analysis/win_rates.py::_aggregate_appearances` took its numerator over ALL
appearances with `placement <= 8` but its denominator only over appearances whose event recorded
a field reaching 8th (`max_placement >= 8`) — `max_placement` being the deepest placement
*recorded*, so MTGO-league 5-0 dumps and partial paper coverage fall out of the denominator while
staying in the numerator. Three falsehoods, all reproduced: **142%** on seeded standings, **92%
where the truth was 50%** on a mixed field, and a confident **0%** for an archetype seen only in
partial events (the `else 0.0` fallback) that had in fact made the cut every time. It is not an
internal number: `gui/widgets/meta_table.py:46` prints it verbatim and `gui/widgets/chart_canvas.py:689`
plots it as a "Top 8 Rate %" series, where one >100% archetype also wrecks the axis for every
other series. Fix = numerator restricted to the same eligible set + `None` when nothing is
measurable. **`None` is not a new contract** — `win_rates.py:503`/`:624` already emit it and 4 of
5 display sites already handle it; the 5th (`analysis/query.py:216`) interpolated unconditionally
and now prints "N/A" like `print_trend` 11 lines below. `tests/test_top8_rate.py` (7 tests, 3 pin
the falsehoods + 4 pin the unchanged cases; reverting fails exactly the 3). **Latent, NOT fixed:**
a NULL `placement` raises `TypeError` in the same function and would take out the Dashboard — but
every shipped scraper fills placement via a `_parse_placement(...) or len(decks)+1` fallback, so
it is unreachable today and fixing it would be speculative. Method note: both bugs were found by
seeding a DB whose properties are known *by construction* (exact appearance counts, deliberate
ties, one archetype confined to the oldest week) and checking displayed VALUES against
independently computed expectations — not by checking that widgets rendered.)

Earlier 2026-09-22 (**Wave C follow-up**: the one open Wave C find is closed — `gui/tabs/settings.py::_build_ui` built the "Storage" QGroupBox (label + Collect More Data / Refresh / Scan Duplicates, all wired) but never called `outer.addWidget(store_box)`, so it was orphaned, GC'd on return, and had **never rendered in any release**; fix = that single line (`_refresh_storage()` was already invoked at settings.py:312). The test pin in `tests/test_settings_deck_analyzer_scroll.py` that *documented* the bug by excluding "Storage" now includes it, +3 tests (tree membership / buttons reachable+wired / label off placeholder); reverting the addWidget fails all 4. Also **`.gitignore` now blocks the private paraphrased strategy corpus** (`data/rules_reference/chapin*`, `*_rules_reference.md`, `data/corpus/`, `data/private_corpus/`, verified via `git check-ignore`) — this repo is **public** and previously had no such rule. Suite in a fresh Linux container: **498 passed, 5 skipped**, +14 failed/3 errors that are environmental only (no `data/mtg_meta.db`; missing `mcp` submodule) — confirmed by a stashed-baseline run showing the identical 14/3 with 495 passed. Linux container setup: apt `libegl1 libgl1 libxkbcommon0 libdbus-1-3`, and `pip install -r requirements.txt` needs `--ignore-installed PyJWT` or the Debian-owned PyJWT aborts the install. Also **fixed in the same session**: `tests/test_heatmap_low_n_tint.py` hardcoded `C:/temp/gr8_lowN_render_check.png` — a *relative* path on Linux, so it created a literal `C:/` dir inside the repo (contradicting its own "NOT into the repo working tree" comment) and would do the same in the ubuntu-latest CI checkout; new `_debug_png_dir()` keeps `C:/temp` on Windows and uses `tempfile.gettempdir()` elsewhere. **LAUNCH-BLOCKING BUG FOUND + FIXED (the important one):** every `untapped_*` table/view is created by `scrapers/untapped_mythic_scraper.py`, **not** by `db.database.init_db` (verified: `init_db()` makes 8 tables, `untapped_entries` absent). `LadderMetaTab.__init__` eagerly calls `refresh()` (ladder_meta.py:38) -> `get_mythic_archetype_rollup()` -> `sqlite3.OperationalError: no such table` -> propagates out of `MainWindow._build_ui` (main_window.py:559) -> **the app never opens.** Any DB without an Untapped pipeline run (fresh clone, new teammate) was locked out; our machine has the table, which is why it went unseen. Fix = `_empty_if_untapped_tables_missing` decorator on all 8 DB functions in `db/untapped_queries.py` returning empty dict/list, **narrow by design — only "no such table" is swallowed, a corrupt DB still raises `DatabaseError`** (test-pinned, so data loss stays loud). `tests/test_untapped_missing_tables.py` (10 tests; 9 fail with the decorator stripped). The intermittent full-suite **segfault was a SYMPTOM of this**: the aborted MainWindow construction orphaned `EventHubTab`'s running MTGO worker (`win = ...` sits outside the `try` in `test_event_optimizer_scroll.py`, so `_quiesce_mainwindow` never ran), and its queued lambda touched `self._refresh_mtgo_btn` on freed memory at the next `processEvents()` (gr3 `_make_canvas`:125). Post-fix: **5 consecutive clean full-suite runs**, 510 passed/5 skipped each (pre-fix crash rate ~30-50%; 5 clean runs is ~8-17% likely by chance at that rate, so the removed root cause carries the claim rather than the count). **Hardening since SHIPPED + audit clean:** all six `_done` worker callbacks in `gui/tabs/event_optimizer.py` now carry `@_skip_if_widgets_deleted` (a result landing after teardown raised `RuntimeError: wrapped C/C++ object ... has been deleted` out of the Qt callback; narrow — only that error is dropped); `_all_workers_idle` scans every `*_worker` attribute (was missing `EventHubTab._mtgo_worker`); `win = ...` moved inside the `try` in both MainWindow tests. **Launch-path audit:** `init_db()` creates only 7 real tables while the app uses ~19, so all 17 tabs were probed in isolated subprocesses against a fresh DB — **all 17 plus MainWindow construct**, i.e. untapped_entries was the ONLY launch-blocker; harness validated against the known bug before trusting the all-clear. The other non-core tables are created on demand via `ensure_table`, whereas the untapped_* ones are scraper-only and hit through raw `sqlite3.connect`. Suite: 515 passed, 5 skipped. **The audit is now permanent**: `tests/test_fresh_db_launch.py` (19 tests) builds a fresh `init_db()` DB and constructs every tab + MainWindow, so this bug class fails in CI rather than on a user's machine — falsifiable (strip the guard -> exactly LadderMetaTab + MainWindow fail) and self-checking. Probe-design traps: one subprocess PER tab (all-in-one gets SIGABRT'd by Qt 6.10 before printing), and the child must KEEP a reference to each widget (a collected tab with a live `DataLoadWorker` aborts with exit 134, which mimics a broken tab). **Classic replay dialog retirement is BLOCKED** — its ROADMAP gate requires "no regressions" but M2/M3 manual smoke was never done, and `analysis/replay_transcript.py` must stay regardless (`mtga_log_watcher.py:78` + the puzzle scene builder use it). **Final verified suite (fresh container, after the modal-hang fix): 557 passed, 5 skipped, 12 failed, 3 errors in 154s — no hang, no segfault.** Reconciles exactly: 534 + 14 (Basic/Pro) + 9 (Dashboard empty states). The 12+3 are the documented environmental set — 11 `test_mcp_server` (missing `mcp` submodule + unpopulated DB), 3 gr4 `*_nonempty_on_first_show`, 1 `test_regression_archetype_trend_all_returns_data` — all of which assert NON-EMPTY results and cannot pass without tournament data.)

Earlier 2026-07-11: (**GUI polish Wave C — arc COMPLETE, all 9 gripes closed** on `bob/bob-20260710-231652-ed02`: **GR-3** compact 32px icon-only chart toolbar (objectName-scoped QSS `QToolBar#mplNavToolbar`) + shared `_place_legend()` putting every multi-series legend OUTSIDE the axes (entry-per-series, `ncol=ceil(n/10)` so Top-N=20 doesn't collapse the axes) + `constrained_layout` (all sticky `tight_layout()` calls removed); **GR-6** Decklist sub-tab rebuilt as `gui/widgets/decklist_pane.py::DecklistPane` — type groups w/ counts (read-only card_data), mana-curve mini-bar, pips, card-hover; "(auto-imported <date>)" display-stripped, DB rows byte-identical; **GR-7** boardless scenes (drill_outs) render question-card layout via `puzzle_scene.is_boardless()` + splitter collapse, board puzzles unaffected; **min-height** EventWidget/SettingsTab/DeckAnalyzerTab QScrollArea-wrapped — MainWindow minimumSizeHint ~1460→746px. Suite **515 passed, 2 skipped** (+40). Known NEW finding (pre-existing, open): settings.py "Storage" QGroupBox never added to a layout — has never rendered. GUI polish handoff `../harness/handoffs/mta-gui-polish-2026-07-10.md` EXECUTED.)

Earlier 2026-07-11: (**GUI polish Wave B** on `bob/bob-20260710-231652-ed02`: **GR-4** CHARTS auto-generates last-used/Meta-Share and MATCHUP DATA auto-loads cache on first show (one-shot `showEvent` guards, async, no double-fire); **GR-2** matchup columns fill the viewport (0 dead gutter, 48px floor + scrollbar) with unique middle-out-elided headers + full-name tooltips via new `gui/widgets/header_elide.py`, legend on FlowLayout (HeatmapTab min-width ~1660→~520px); **GR-8** new additive `theme.winrate_bg_n(wr, n)` alpha-ramps cell tint by sample size (floor 70 at N=0, opaque N>=20; `winrate_bg`/`fg` untouched + test-pinned), N in cell tooltips, low-N legend key. 31 new tests; suite **472 passed, 2 skipped**; independent verifier 9/9 gates + refute-council 0/3. Known: 23 archetype headers hit a geometric ceiling (unique stubs + tooltips by design); app min-height ~1460px root-caused to `event_optimizer.py::EventWidget` (un-scrolled, 3 tab levels deep) — deferred. Test-infra rule: Qt 6.10 kills pytest if a QThread worker is still running at teardown — drain workers before `cleanup()`.)

Earlier 2026-07-11: (**GUI polish Wave A** on `bob/bob-20260710-231652-ed02`, from the 9-gripe handoff `../harness/handoffs/mta-gui-polish-2026-07-10.md`: **GR-1** maximize-on-first-launch + persisted window geometry (`ui_state` WINDOW_GEOMETRY/WINDOW_MAXIMIZED, off-screen rects clamped to connected screens, synchronous flush in `cleanup()`) + dashboard filter row wraps via new `gui/widgets/flow_layout.py::FlowLayout` (1200x700 safe) + Win Rate archetype column un-elided (1:2:1 panel stretch); **GR-9** summary strip relabeled "Top meta share (<window>): ..." and fixed to pick the true meta-share leader (max appearances, not points-sorted `standings[0]`); **GR-5** heatmap toolbar grouped into labeled Sources|Analysis|Export clusters with separators, wrapping between clusters at narrow widths, header button renamed "Reload Tab". Independent verifier + 3-seat refute-council + live 1200x700/maximized screenshots; suite **441 passed, 2 skipped** (+29 tests). Waves B/C pending — see ROADMAP.)

Earlier 2026-06-19: (**5th MCP tool `search_strategy_docs`** on `feat/strategy-doc-search`: semantic search over the `../mtg-sim/docs/` strategy corpus (17 curated archetype audits/oracles/rules refs → 284 chunks) via **Pinecone integrated inference** (Pinecone hosts the embedding model; upsert raw text, query raw text — no separate embedding key). Pure chunking + result-shaping in `mcp_server/strategy_search.py` (heading-split + size/overlap, archetype/doc_type metadata from filename); thin lazy Pinecone adapter in `mcp_server/pinecone_index.py` behind `get_index()`; key from `config.ini [pinecone]` (env override `PINECONE_API_KEY`) via `mcp_server/config.py`; ingest CLI `scripts/ingest_strategy_docs.py`; thin `@mcp.tool` wrapper that returns a structured `index_unavailable` error (server + other 4 tools unaffected) when no key/index. **STATUS: code-complete + offline-verified (382 tests green), but the LIVE gate is UNVERIFIED** — the Pinecone connectivity spike (Task 0) and the live ingest + acceptance query (Task 7, "double strike delirium prowess" → Izzet Prowess audit) were NOT run because no Pinecone API key is available. The actual Pinecone SDK calls (`create_index_for_model`/`upsert_records`/`search`) have never executed. **To finish:** add a key to `config.ini [pinecone]`, run `python scripts/ingest_strategy_docs.py`, then `pytest tests/test_strategy_search_live.py`. Spec: `docs/superpowers/specs/2026-06-19-strategy-doc-search-design.md`; plan: `docs/superpowers/plans/2026-06-19-strategy-doc-search.md`.)

Earlier 2026-06-18: (**Replay zone-tracking fix** on `feat/replay-zone-tracking`: the last open half of the M1 data-quality work. `build_event_stream` treated every MTGA `GameStateMessage`'s `zones[]` as a complete snapshot, but the game sends mostly partial `GameStateType_Diff` messages (measured **1395 Diff : 5 Full**), so any zone a diff omitted got its instances wrongly evicted (~50k spurious evictions/match) — Hand/Lib/GY/Exile read ~0. Fix = new pure `analysis.replay_events.reconcile_zones()` that reconciles membership **per `zoneId`, only for zones present in each message** (membership-then-evict, so a library→hand draw reads as a MOVE). Hidden-zone cards (your library, opp hand/library — absent from `gameObjects`) are attributed to the zone's `ownerSeatId`, so **both seats'** zone counts are accurate. MTGA reuses instanceIds across games, so zone tracking is cleared at each `gameNumber` change to force the new game's opening Full to re-sync (verified: zones conserve ~60/seat in **both** games). `SCHEMA_VERSION` 2→3 + new `zone_counts` capability auto-rebuilds stale caches. Board panel header now shows Hand/Lib/GY/Exile (was Battlefield-only). Real-data verify across both games: library ~49-50 decreasing from 53, all zones populate. **Still deferred** (not in the `events[]`/`board_diff` contract): tap-state, +1/+1 counters, auras, combat highlighting. 11 new tests; full suite **364 green**.)

Earlier 2026-06-18: (**CI hardening**: the two `self-hosted` CI jobs in `.github/workflows/ci.yml` (`gui-imports`, `predictions-gate`) had **never run** — they only triggered on `pull_request` (this repo merges locally, never via PRs) and the runner (`NETWORK SERVICE`, `C:\Program Files\Python313`) was never provisioned: no pip, no PyQt6, `MTG_META_DB` unset. Confirmed via a throwaway `workflow_dispatch` env-dump job on the runner. Fix: **`gui-imports` moved to hosted `ubuntu-latest`**, runs on push/PR, installs `requirements.txt`+`PyQt6`+Qt libs (`libegl1 libgl1 libxkbcommon0 libdbus-1-3`), headless via `QT_QPA_PLATFORM=offscreen`, **pinned to Python 3.12** (lxml 5.3.0 has no cp313 wheel → source build fails on 3.13). **`predictions-gate` removed** (needs the local DB; can't run on a hosted runner). Self-hosted runner dependency dropped; the runner service can be left registered but is now unused. Both CI + tests workflows green on `c9b8dc7`. Also restored the **local dev env** the same day — a 6/16 event had wiped pip + all deps from both Python 3.13 installs; reinstalled into the shared user-site without admin (see §2 *Python interpreter layout*); 355 tests green.)

Earlier: 2026-06-11 (**MCP server** shipped on `feat/mcp-server`: `mcp_server/` exposes the meta DB as four read-only, agent-callable tools over FastMCP/stdio — `list_decks`, `get_matchup`, `get_field_position`, `search_matchups`. Pure, tested logic in `mcp_server/tools.py` wraps the existing `analysis/win_rates.py`; thin `@mcp.tool` registrations + entry point in `mcp_server/server.py`. Key design decision = **explicit provenance**: the data has two different win-rate signals (real melee.gg matches vs a placement-based proxy), so every result carries a `source` field, prefers real data, and preserves the analysis layer's data-quality notes. Unknown deck names return structured `deck_not_found` with fuzzy suggestions via the app's own `analysis.archetypes.normalize`. Registered at project scope (`.mcp.json`, `python -m mcp_server.server`; one-time approval in `claude`). `mcp>=1.27` added to requirements. 9 tests in `tests/test_mcp_server.py`; full suite **347 green**. README at `mcp_server/README.md`. NEXT (deferred): `search_strategy_docs` semantic search over the mtg-sim doc corpus backed by Pinecone.)

Previous: 2026-06-04 — Event Finder UX overhaul on `feat/event-finder-ux` (numeric sort, Time column, "When" filter, 300 mi radius, RCQ row tint, Google Maps right-click, persisted filters; 26 tests). 2026-05-25 — Replay-viewer M4 review annotation. M3: board panel. M2: viewer window. M1: data layer.

> **Cross-project context:** This project is part of a local multi-repo
> ecosystem alongside mtg-sim and My-Website. Sibling clones at
> `../mtg-sim/` and `../My-Website/` if you want the full picture.

---

## NON-NEGOTIABLE RULES

1. **ALWAYS update CLAUDE.md, NEXT_STEPS.md, and ROADMAP.md before every commit**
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
- **Guides** (`scrapers/guides.py`) — Skill Issue Magic Google Sheet → guides table
- **Untapped.gg pipeline** (`scrapers/untapped_*.py`) — mythic ladder, archetype/matchup matrices, replays, sideboard plans. Public endpoints unauthenticated; premium per-archetype data needs `data/untapped/untapped_cookies.txt`. See `scrapers/UNTAPPED_README.md`. Throttled to M/W/F.
- **Player handles** (`scrapers/player_handles.py`) — Twitter/X handle discovery + tweet fetching for top finishers

### MTGMelee Endpoints (verified 2026-03-25)
- Tournament list: `POST https://melee.gg/Tournament/TournamentSearch`
- Pairings: `GET /Tournament/View/{tid}` → parse round buttons → `POST /Match/GetRoundMatches/{roundId}`
- Match JSON: `Competitors[i].Team.Players[0].DisplayName`, `Competitors[i].Decklists[0].DecklistName`, `Competitors[i].GameWins`
- Swagger API (`/swagger/ui/index`) requires staff auth — not usable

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
| `analysis/meta_scoring.py` | Prep priority (0-100), status labels (Pillar/Trap/Underplayed/**Established**/Fringe — `_ESTABLISHED` is the high-share/ordinary-WR cell added 2026-09-22; the word is a one-line rename) |
| `analysis/ratings.py` | Glicko-2 power ratings, weekly periods, 260k+ matches, 120s TTL cache |
| `analysis/equilibrium.py` | Nash LP solver, replicator dynamics, RPS cycle detection, Monte Carlo sim |
| `analysis/card_embeddings.py` | 768-dim ModernBERT vectors for 32k cards (HuggingFace parquet) |
| `analysis/cooccurrence_embeddings.py` | Card2Vec — Word2Vec trained on local decklists |
| `analysis/knn_classifier.py` | KNN archetype classifier using deck embeddings |
| `analysis/ml_status.py` | Which optional ML features can run (`python -m analysis.ml_status`). pyarrow / gensim / scikit-learn live in `requirements-ml.txt`; without them `card_embeddings.is_available()`, `load_knn` and `load_card2vec` report unavailable instead of raising, and the pipeline log prints an `[ml]` line (#72, 2026-11-30) |
| `analysis/label_crosswalk.py` | Read-only measurement of the gap between the `decks` and `matches` archetype vocabularies (`python -m analysis.label_crosswalk --format modern --since 2026-06-01`). Proposal awaiting owner review: `docs/reports/2026-11-30-label-crosswalk.md` (#70 part 2) |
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
- **Tournament Prep:** 6 sub-tabs — Prep Checklist / Event Optimizer / Event Hub / Scout / Breaker Math / Hypotheses.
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
analysis/tournament.py          Event equity, ID recommendation, presets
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
analysis/deck_recommender.py    Meta-based deck recommendation engine
analysis/card_adoption.py       Card inclusion rate tracking over time
analysis/slot_analysis.py       "Why this card?" — role, trend, substitutes, competitors
analysis/cross_source_dedup.py  Cross-source duplicate event detection + confidence scoring
analysis/date_parsing.py        Natural language date range parsing
analysis/field_optimizer.py     Weighted WR vs expected field
analysis/deck_ev.py             Single-deck field-weighted EV (paper + Untapped + SB bumps)
analysis/mulligan_study.py      Monte Carlo mulligan simulator (primer-rule evaluator backend)
analysis/scout.py               Pre-event pilot intel (priority finishers + handle resolution)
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
gui/tabs/tournament_prep.py     Tournament Prep wrapper (composes 6 sub-tabs)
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

### Event types tracked
`mtgo_challenge_32`, `mtgo_challenge_64`, `mtgo_league`, `mtgo_preliminary`, `paper`

---

## 10. END-OF-SESSION PROTOCOL

1. Update CLAUDE.md — current state, new files, design decisions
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
*Last documentation update: 2026-05-15 (1:41 AM after huge 5/14 build day) — MTGA live import +
  Match History + Watch Replay + Rank Progression shipped end-to-end. Concrete additions:
  scrapers/mtga_log_parser migrated to resolve_and_save + auto-classification + auto-create-deck fallback;
  db/match_sb_plans.py (per-match SB plan from SubmitDeckReq, alt-art name-collapsed);
  db/match_games.py (per-game stats, classify_game close/blowout/normal);
  analysis/auto_save_deck.find_or_create_deck (alt-art-safe, Limited-skip, sideboard auto-fill);
  analysis/replay_transcript.build_transcript v0.6 (annotations + ClientToGREMessage + opening hand
  with locked-iid pattern + counter-spell look-ahead attribution + scry top/bottom resolution +
  per-game state reset for Arena's reused instance IDs); gui/widgets/deck_match_history.py
  (Match History sub-tab on My Decks, ranked-filter default, mulligan analysis UI);
  gui/widgets/replay_transcript_dialog.py (popup transcript viewer);
  analysis/sb_plan_diff.compare_match_to_canonical (fuzzy archetype matching);
  db/rank_snapshots.py + analysis/rank_tracker.capture_current_rank (dedup on insert,
  Player-prev.log iterated first so latest wins); gui/widgets/rank_progression_dialog.py
  (matplotlib chart, tier-name Y-axis); Dashboard rank label clickable; 3-layer MTGA freshness
  (↻ Sync button + auto-sync on launch + 30s live-tail gui/mtga_log_watcher.py QThread);
  watcher additionally runs _build_missing_transcripts after each parse + as a one-shot
  startup backfill so completed matches in the current Player.log rotation window get
  data/match_replays/<arena_match_id>.json cached BEFORE MTGA overwrites the raw lines
  (5/22; was the silent "Watch replay missing" failure mode);
  db/untapped_decklists.py (Mythic decklist ingestion from local replay corpus). 143/143 tests green.
  As of M1 (2026-05-22), `_build_missing_transcripts` also invokes `analysis.replay_events.build_event_stream` so every newly-cached transcript also lands with the structured `events[]` data layer populated. Existing caches get auto-upgraded via the capabilities check on next read.
  Tomorrow's chain staged in harness/plan-2026-05-16-execution-chain.md
  (crash logger -> MTGA QA -> thread audit -> responsiveness -> Maps deeplink -> transparent overlay).*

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

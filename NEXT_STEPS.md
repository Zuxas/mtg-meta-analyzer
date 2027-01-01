# NEXT_STEPS.md — Pick up here next session

Last updated: 2026-11-24 (#34 mtgtop8 tied ranks kept; #18 melee discovery fails loud (code); #19 melee date parse + windowed-query norm + bracket_sf dropped; #25 bracket inference league/dup guard; #13 melee paging past 500 + incomplete-event guard; #11 Arena id config-driven; #14 melee per-match format; #16 pipeline fail-loud + #17 nightly `--apply` removed + #54 dead flags removed (all merged); #24 fixed; PRs #43-#53 all merged).

**2027-01-01 -- replay review (GOAL.md use 2) has a working command line.** `python -m scripts.replay_win_curve REPLAY.json --me KEY --opp KEY --sim PATH [--names FILE]`. Next, in order: (1) OWNER DECISION: refresh the Arena card-name table so replays of newer sets name their cards (a download into the data folder = scraper area, ask first; Scryfall's public 'default cards' file resolves them and was checked from a scratch copy); (2) pick the sim deck keys automatically from the match log's archetypes; (3) a Win curve panel in the replay viewer; (4) carry tapped state and token sizes in the replay data.

## Match results are the thin spot (12/31)

Standard: 22 recorded matches since 2026-11-30. The melee job is healthy and finds nothing newer; MTG_decklistcache stops at 2026-11-29 (re-run `scripts/import_decklistcache.py` when it moves).

## Post-rotation Standard and the sims (12/31, the owner's priority)

Rotation 2027-01-29. Done: `analysis/rotation.py` + pool file; My Decks and Deck Analyzer lines. Scratch work outside the repo (C:\\mtg-shots\\postrot): rotation-proof lists for the top 16 Standard decks (mechanical v1; v2 for four decks with a second opinion on the replacements) and a Forge round robin of the top 8. Next: Dashboard "Rotates" column for Standard; bring the round-robin table into the app (Simulate or Prep); a pilot audit per deck (which cards Forge's AI plays less than half the time it draws them) and what can be tuned (AI profile, per-card hints); the owner asked whether piloting can be seen and improved.

## Visual redesign (12/31, owner asked for it)

Done: Dashboard, My Decks (Decklist tab and button rows; check Match History there with a deck picked by clicking, it showed "No matches yet" for a deck with a 17-13 record when set from a script). Matchup Data and Match Log done (row heights, button row, spread card height). Event Optimizer done (pinned buttons, no empty grade). Matchup Data two-line headers and Match Log width done. Scout and Guides done (small). Charts and Breaker Math done; Search needed nothing. Gauntlet and Simulate buttons done. Open data question for the owner: some event and player names are stored with the accent already lost (shows as a replacement character); fixing means touching how the scraper stores names (hot zone). Hypotheses and Event Hub needed nothing; Deck Analyzer text sizes done. Prep Checklist deck table done. Card Browser needed nothing; deck window Average Deck done. Next: the other deck-window tabs and the pop-ups; look for other panes still in small monospace text (grep Consolas); then the deck window (archetype detail) and the pop-ups. Each: picture before, fix alignment / cut-off text / wasted space, picture after at 1700 and 1300 wide.

## Write actions checked (12/31)

Done, read-only on live data or with the database calls replaced: match edit, deck Edit + OK (13 decks and their plans read back unchanged), plan Edit + OK, Import JSON, Share. Also done: bookmark delete, puzzle save, delete deck / plan / match (all ask first; there is no copy-plans action). The replay viewer window has been viewed at the start and mid-game (board, Jump To, zone text fixed). Still unviewed there: Stack tab with something on the stack, Notes tab, Export review output. Not yet: the orphan resolver (do not run on live data without the owner's yes).

## Screens viewed as pictures (12/31)

Done: Dashboard, Event Hub, Event Optimizer, Match Log, My Decks > Sideboard Plans, Prep Checklist, Scout, Breaker Math, Gauntlet, Hypotheses, Simulate, Charts, Matchup Data, Ladder, Predictions, Calibration, Search, My Decks, Guides, Puzzles > Solve. Analyze and the deck window too. Puzzles > Inbox, Search > My Deck vs Field and Match Log at 1300 px too. Settings: labels only (never picture its fields).

## TODAY IN PLAIN WORDS (12/29) -- usability passes 1-19

What a player now sees, screen by screen:
- Dashboard: win rates carry a +/- and are coloured only when they clearly differ from 50%; a "Vs <my deck>" column with a deck picker; a Paper / Online / All switch that the whole app follows; "Your record" says format and window; thin windows fall back to 8 weeks and say so.
- Prep Checklist: "which of my decks" comparison with a rough range and the worst common matchup; practice order by field share, adjusted win rate, missing plan and own matches; the opposing list with its flex slots; matchup numbers are real results unless marked "(MTGDecks)".
- Event Optimizer / Gauntlet / Scout: open filled in from the current field instead of blank; Gauntlet names are no longer cut off.
- Breaker Math: says what it assumes (points threshold, no tiebreakers); "safe to draw" only when a draw really locks the cut.
- Matchup Data: follows the chosen timeframe; drops rows without enough matches; says it is not split by paper/online.
- Head-to-Head: leads with matches actually played between the two decks and their likely range; placings are labelled as placings, not a win rate.
- Card Browser: search results render (the table had never shown more than one row); opens on the cards in the most recent lists.
- Deck Search: opens on the format's latest lists.
- My Decks: opens on a full 60-card list; flags illegal sizes and Arena imports filed under a format Arena does not have.
- Match Log: the header counts all listed matches (was one deck's 99 of 534); opponent names in standard spelling; the matchup spread folds one-off opponents and shows only the record under 5 matches; untagged matches can be attached a whole event-day at a time.
- Settings: plainer wording.

12/29 evening (passes 21-25), what a player now sees:
- My Decks > EV vs Field: "Expected win rate vs this field: 47% +/-6", coloured only when the range clears 50%; the line under it is whole; the column for sideboarded games is "Post-board need".
- My Decks > Match History and the Match Log spread: under 5 matches against a deck, the record only, no percentage.
- Charts: a window under 8 weeks draws 8 weeks of weekly points and says so.
- Predictions: cards read "N of M right"; Overall is the sum; a note says the old scores are not a track record.
- Search > My Deck vs Field opens on the deck the prep screens use; Head-to-Head leads with matches played and says the record covers all dates.
- Puzzles: the lifetime count is labelled "All time". Calibration says what to press when the grid is empty.

Needs the owner (nothing below was changed):
1. Scraper: events scraped since mid-2026 have no event type (4,949 events), so paper/online is guessed from the event name. Fix the scraper + backfill from names, with a database backup and a dry run? (hot zone)
2. Arena import: matches and auto-created decks take their format from whichever screen started the sync, not from the Arena event. Fix it to read the event name + re-tag the 72 Arena rows, with backup and dry run? (hot zone)
3. Standard label candidates to confirm or reject: `docs/reports/2026-12-29-standard-label-gap.md`.
4. The saved deck "Dimir Midrange (auto-imported 2026-12-25)" is a Standard list filed as Modern: change its format in My Decks.
5. 92 Arena matches have no deck: Match Log > Resolve... > "Attach all N from this event".
6. Scraper stores some player names with broken accents; Scout shows no player handles (the handle list is empty).

## 12/29 -- LABEL INTEGRITY (top priority; in progress)
- Finding: stored `archetype` labels are partly wrong (classifier-written, contradict MTGTop8) and ~3,500 decks are empty although the source names them. Report: `docs/reports/2026-12-29-knn-empty-archetype-recovery.md`.
- **Running:** `scripts/backfill_source_labels.py` fills `decks.source_archetype` from MTGTop8 event pages, all formats (log `C:\mtg-shots\_srcfill.log`, resumable via `data/source_label_backfill.done`; restart with `C:\mtg-shots\_run_backfill.cmd`). Backup `mtg_meta.db.bak-20261229-051421`.
- **Relabel policy (measured, see CHANGELOG 12/29):** do NOT blanket-restore source labels; stored labels are often more specific than MTGTop8's. Two narrow steps only: `--fill-empty --commit` and `--fix-colors --commit` (both idempotent; re-run as the fill progresses; the runner runs them when it ends). After the fill: re-run `python -m scripts.audit_label_colors`, then look at what still fails (stored wrong AND source color-less or wrong) -- those need a card-overlap classifier, not KNN-on-embeddings.
- Scale estimate without the source: `python -m scripts.audit_label_colors` (Standard/MTGTop8 16.6% of color-named labels name an unplayed color). Re-run after each relabel; the number should fall.
- Runner now reads the 6,386 suspect/unlabeled events first (`--first C:\mtg-shots\_suspect_events.json`). Interim wins: `python -m scripts.backfill_source_labels --fill-empty --commit` any time (safe: only writes onto empty labels).
- mtgdecks decks (7,291 Standard, 132 empty) have no source label path yet -- check whether mtgdecks pages carry one.
- Unknown: which code wrote the wrong labels (candidates: scraper KNN fallback at 0.6, an old `classify_unknown_decks --apply`). Scraper fallback is now removed.
- KNN is not trusted for writing labels until re-validated on clean labels with a nearest-neighbour distance gate.

## 12/29 -- USABILITY (owner's priority as of 12/29 07:24: "make the app better and useable", less plumbing)

**CAPTURE WROTE TO THE LIVE DB (2026-12-29 evening) -- fixed; rows removed at the owner's word.**
C:\mtg-shots\_capture_ui.py opens the real window on the live DB; its startup jobs imported 8
Brawl matches (match_log 542-549, event MWM_SlowStartBrawl_20261229, filed as standard) plus
one real match (550, Traditional_Ladder) and created saved_decks 28 and 29. The script now
disables the four startup jobs (search it for "CAPTURE MUST NOT WRITE"); run
C:\mtg-shots\_counts.py before and after every capture. Owner, 23:33: "nah fuck brawl" ->
the 8 Brawl matches, their 8 game rows, 2 deck_variants and decks 28 / 29 were deleted
(backup: C:\mtg-shots\brawl_rows_backup_2026-12-29.json). Baseline now: match_log 535/550,
saved_decks 13/27, match_log_games 1029/1037.
OPEN OWNER QUESTION (asked 23:36, unanswered): make the Arena import skip Brawl events, so
the app does not re-import those eight on its next launch (it de-duplicates on
arena_match_id, which is gone). That is `scrapers/mtga_log_parser.py` -- do not touch
without his yes.

**ChatGPT check 13 (2026-12-30, "RC Prep Tool Review" chat), its five, ranked:**
1. False confidence in paper shares: lists are published top finishers, not the field.
   Call them published-list shares and show how widely a deck appears across separate
   events. -> BUILT in pass 69 (events count in the Meta % cell + tooltip).
2. Gauntlet coverage: testing Eldrazi Tron's main build is not enough when 16 of 27
   paper lists fit no build. Cluster PAPER lists on their own when there are enough, and
   add representative outliers when coverage is poor. A 5-card distance is similarity,
   not strategic equivalence. (Agree. Next to build: Gauntlet row says "covers N of P
   paper lists" and offers a second list -- the most central PAPER list -- when under
   half are covered.)
3. Sideboard plans per build: a Domain Zoo plan written against Tribal Flames may not
   fit the Phelia / Riddler build. Let a plan name the build it was written for and flag
   plans to revisit when the builds move. (Agree; needs a column on saved_sb_plans = a
   schema change in db/saved_decks.py -> ASK the owner first, hot zone.)
4. Structured testing: track practice against specific gauntlet builds with the exact
   deck revision, game 1 vs post-board, play/draw, and why games were lost. MTGO Bo3
   counts; Arena results are not Modern testing. (Agree in part: match_log already has
   variant, G1/G2/G3, play/draw; missing = which opposing BUILD and a loss reason. Loss
   reason is new data entry -> ask the owner whether he would fill it in.)
5. Readiness vs performance: plans against 7 decks makes Esper Blink the most PREPARED
   candidate, not the best deck. Show plan coverage, tested coverage, untested major
   matchups and open sideboard decisions separately. (Agree. Buildable without schema:
   a "tested since the ban" count per opponent from match_log beside "plans ready".)
Its closing point: the tool says what to prepare for, not whether the preparation works;
connect scouting, sideboarding, practice results and deck revisions in one loop.
Where I disagree: nothing wrong was claimed about the builds; "Arena is not Modern
testing" is already how the register reads ("Arena only").

**ChatGPT check 14 (2026-12-30, same separate chat), its three, none needing a database
change or new data entry:**
1. Prepared is not tested: three candidates, zero post-ban matches, plans for one.
   Label the decks ("Most prepared, untested" / "Unprepared") and show each candidate's
   three highest-priority UNTESTED matchups right under it. (Agree. Next to build: a
   status word in the register's first or plans column + the three biggest untested
   field decks as a second line / tooltip per deck, from tested_coverage's open list.)
2. Gauntlet coverage can be overstated: two lists covering 6 and 5 paper lists are not 11
   distinct lists; a list covering 0 paper lists is unsuitable for paper testing. Pick
   the second list by NEW coverage, report combined unique coverage, use a real paper
   list when there is no cluster. -> BUILT in pass 74.
3. Archetype-level plan coverage hides build gaps, and "45% of the field" is coverage of
   published paper lists, not of who will be in the room. Show "plan exists -- not
   checked against this build" beside distinct builds with their distinguishing cards
   next to the plan, and rename the metric "published paper-list coverage". (Agree; the
   wording change is cheap: coverage_text / the register header tooltip; the per-build
   note goes in the plan pane when builds_html shows 2+ builds and a plan exists.)

**Forge vs the field shipped 2026-12-31.** Seen while looking at screens: about 25 old MTGDecks events (January-May 2026, paper, 'League' / 'Challenge' in the name) are typed mtgo_*; none in a current window, so left as they are.

**Community data (17) shipped 2026-12-31** as card_matches.db. Later: the daily melee job stores no decklists, so new events still use typed names (naming them by cards needs the lists: ask before adding melee volume); re-run the import if the collection updates; ratings / conversion could read the same file.

**Paper default field (7) shipped 2026-12-31.** (6) 'why I lost' shipped the same day. Table speed sweep, Event Hub calendar and broken styles shipped the same day. (9) games 2-3 estimate shipped. Worth building on: the owner's games 2-3 run 8 points under game 1 (LIVE, 388 complete matches); per-opponent split once decks are linked. (5) shipped: plans name the opposing build, (17) community match data.

**Forge calibration (2026-12-30): not usable as match data yet** (mean miss 19 points with the stronger AI, 29 with the default, four Modern pairs only; see docs/reports). Do NOT blend it. To raise it: (a) run the calibration on pairs with no dead cards on either side; (b) give the AI logic for the few dead cards that matter (Forge reads custom card scripts from its user folder). TopDeck.gg: too few matches with decks to matter now; an import needs a visible credit and link to TopDeck.gg.

**Forge plays (shipped 2026-12-30).** Next for Forge, in order: (1) a Forge field run (one deck vs the current top N, any archetype with a list on file, not only those with an mtg-sim pilot), results kept so they do not have to be re-run; (2) calibration: Forge rate vs recorded rate over 20+ pairs with 100+ recorded matches since the ban, per deck type, BEFORE any blending -- the first two pairs are 22-26 points off; (3) audit cards the AI never casts (full log, no `-q`) for the worst decks; (4) sideboarded games by feeding post-board main decks from saved plans.

**Owner said 'yes to all' (2026-12-30 21:50 local) to the open list.** DONE the same night: (3) was already in the daily job, (4), (8), (11), (15). Approved, still to build: (5) plans can name the opposing build (new column); (6) one-line 'why I lost' on logged matches; (7) paper-since-the-ban as default field for Gauntlet and EV vs Field; (9) optimizer games 2-3 estimate from saved plans; (17) import the community match dataset; the TopDeck.gg key is the owner's to create. Closed with no change: (10) keep the Easy / Hard shift in the EV headline, (13) keep flagged matchups in Simulate's expected field rate.

**Forge driver (shipped 2026-12-30, unverified):** `analysis/forge_runner.py`. NEXT, once the owner approves the two downloads (Forge 2.0.16 tar.bz2 287 MB from the Card-Forge GitHub releases; Temurin JRE 17 zip from the Adoptium GitHub releases; unpack outside the repo, set FORGE_HOME): run 10 games, fix `parse_sim_output` against the real output, measure games per hour, check which of the owner's decks Forge can load (unknown card names), then add a 'Forge AI' line to the Simulate matchup result and a Forge source to Calibration. Caveats to show with every Forge number: AI is poor on control / combo; no sideboarding in sim mode; best public calibration 11-18 points off real results.

**Card legalities refreshed (2026-12-30, owner question 14 closed):** `scripts/refresh_card_legalities.py`. Open: run it from the weekly Scryfall job (run_scryfall_weekly.bat) so legality stays current -- ask first (scheduled job + database write). Until then re-run by hand after a ban announcement: `python -m scripts.refresh_card_legalities --commit`.

**Owner direction 2026-12-30 21:24 (research report on real games):** (a) melee: 'just dont over do it' -- keep the existing scraper as is, do not add volume; the report says Melee's terms ban automated access, permission request to contact@melee.gg is the owner's to send. (b) New real-data sources not yet in the app: fbettega/MTG_decklistcache (GitHub, GPL-3.0; pairings + results + decklists; check freshness, reported stale since 2026-11-29) and the TopDeck.gg API v2 (free key, attribution); the app has a Spicerack scraper but only 3 events from it. (c) Confidence intervals are not shown yet (floors 5 / 20 and optimizer shrinkage exist). (d) FORGE: the owner wants rules-correct AI-vs-AI games; plan = install Java 17+ and Forge (needs his yes to download), drive `java -jar forge...jar sim -d A B -n N -q` from Python, parse results, show them in Simulate / Calibration as a separate 'Forge' source, blend as a prior for aggro / midrange only (Forge AI is weak on combo / control).

**Pass 131 (shipped):** Deck Search limit note. Finding: Card Browser legality (bulk cache) is fresh, Deck Analyzer / blunder legality (`card_data`) is stale -- two answers for one card until the refresh. Next: Resources > Guides / Set Analysis and Puzzles.

**Pass 130 (shipped):** Meta Shift list counts + 'few lists'. Model findings left: 'rising' fires at a 0.5-point share move regardless of sample (Jund Sacrifice 'rising' while its list count fell 79 -> 70, because the period totals differ); WR Now is the placement-based estimate, not match results. Next: Search > Card Browser / Deck Search audit.

**Pass 129 (shipped):** Calibration '!' flag, Match Log filter formats, borrowed-pilot check. Next: Dashboard 'Best Deck' and 'Meta Shift' buttons -- what they claim versus the sample behind it.

**Pass 128 (shipped):** legality age note. OPEN, needs the owner (database write to `card_data`): refresh stored legalities from the Scryfall bulk file (backup + dry run; measured 89 Standard cards wrongly not_legal, 12 banned cards wrongly legal across Standard / Modern / Pioneer) and make the weekly Scryfall job keep them fresh. Model findings for the Chapin scorer: threat classification misses prowess / cheap spell-payoff threats (Izzet Prowess: 'avg threat CMC 4.50, slow clock'); Velocity counts only draw spells (Boros Energy: Poor). Next: Calibration cells show the mtg-sim mismodel flag; Match Log format pickers.

**Pass 127 (shipped):** Simulate text (`margin_pts`, `sim_vs_real_text`, `mismodel_record`). Left: the Field 'Expected field WR' headline still averages flagged rows in at face value (a model choice: ask before excluding or down-weighting them); Calibration cells do not show the flag yet; goldfish win rate has no margin. Next unaudited: Chapin / Deck Analyzer.

**What's new (shipped 2026-12-30):** header button + `docs/WHATS_NEW.md`. RULE from here on: every pass that changes what a player sees adds a bullet under today's `## YYYY-MM-DD` section of that file (new section on a new day), in player words, no file or function names. Next unaudited screens: Simulate, Chapin.

**Match depth (measured 2026-12-30, second half of owner question 2; nothing written):** the melee scraper works; recent weeks are thin at the source (few 32+ events, RCQs without public decklists). Owner choices: (a) lower `--min-players` to 16 for Standard and Modern with a name filter for off-format events (about +9% Standard matches since the ban, 51 for December); (b) show the Untapped Bo3 ladder numbers more prominently for Standard, where paper data is thin; (c) leave as is. Re-measure after the January RC season starts: `python C:\\mtg-shots\\_melee_disc.py standard modern` (scratch) or `python -m scrapers.mtgmelee_scraper --format standard --dry-run`.

**Event types (shipped 2026-12-30, first half of owner question 2):** scraper fix + `scripts/backfill_event_types.py`, 4,976 events typed on LIVE with a backup. Open, needs the owner: re-type events typed BEFORE 2026 with the same rule (181 MTGO qualifier-type events sit in paper; historical paper store leagues sit in online as mtgo_league). Second half of question 2 (deeper recent match results for Standard and Modern) is next: read the match scraper, measure how thin, dry run, then scrape with `--counts` verification.

**Arena format fix (shipped 2026-12-30, owner question 1 closed):** `arena_format` + `scripts/retag_arena_formats.py`; 24 matches and 1 deck re-tagged on LIVE with a backup. Follow-ups, not done: Match Log format pickers list standard / pioneer / modern / legacy / pauper only, so historic and limited rows show under all formats only; three Arena matches are linked to a saved deck of another format (deck links were not changed).

**Pass 126 (shipped):** Calibration cells (`cell_view`). Left: real rates are looked up by the sim registry's deck names, so a deck the match data spells differently reads 'no real' (168 of 406 Standard pairs, 43 of 136 Modern) -- naming work, owner-gated; Predictions 'Pending only' stays off by default (changing it changes what the owner sees first: ask). Next unaudited screens: Simulate, Chapin.

**Pass 125 (shipped):** Predictions tab wording (`actual_text`, `pending_text`, `newest_line`). Findings left for the owner or a model change: 56 of 101 scored rows name a deck with no lists in the target week (old names), so the accuracy cards stay 'untested'; rise / fall calls made from a 0.0% share cannot be judged; the list mixes old and new weeks with no week filter. Next unaudited screens: Calibration, Simulate, Chapin.

**Pass 124 (shipped):** checklist -> optimizer button and the remembered typed archetype. Next: read-only audit of the Predictions tab for inputs or columns that do nothing (never click Generate or Validate).

**Pass 123 (shipped):** Event Optimizer button 'Open in Prep Checklist' (`open_checklist` signal, `open_for`, `saved_deck_index`). The reverse link (checklist -> optimizer with the same archetype) and remembering the last no-saved-deck archetype across restarts are not built.

**Pass 122 (shipped):** Prep Checklist without a saved deck (`pseudo_deck`, `open_archetype`). Next steps here: a button in the Event Optimizer that opens the checklist for its current archetype (the Tournament Prep wrapper holds both tabs); remember the last typed archetype in UI state; the archetype box could complete from the format's current archetypes.

**Pass 121 (shipped):** prep package prints a current list of the archetype when no saved deck matches; note under the optimizer table for the dash Plan column. Not built: a button 'save this list to My Decks' (writes saved_decks: the owner's data, his click on Add Deck / Import instead); the Prep Checklist still needs a saved deck to open at all -- an 'archetype without a saved deck' mode would be the next step if he keeps prepping decks he has not saved.

**Pass 120 (shipped):** `KeepColorDelegate` -- per-cell colours survive selection (closes the item 'per-cell colours lost under a selected row'). To use on another table: `keep_colors(table)`; a table with its own delegate (the heatmap) is not touched. Lesson: under a stylesheet, measure a render (pixel colours) before believing a palette change did anything.

**Pass 119 (shipped):** sweep + capture clean; draft-plan wording; stale G2/G3 sentence. Sweep script now clicks every Prep Checklist row, loads every saved deck in the optimizer and recomputes EV per deck (scratch: _sweep.py, _sweep7.cmd -- about 25 minutes, run in the background). Seen in the capture, left: EV vs Field lets a 10-match pair (Lantern Control, 90%) into the total at its raw rate; per-cell colours under the selected row (delegate) still open.

**Pass 118 (shipped):** practice card header + 'Test next' line on the Prep Checklist; plan card sums copies. Ideas not built: a 'log a test match vs this deck' button on the card (writes match_log = a write path, needs the owner); the card as a printable page per opponent.

**Pass 117 (shipped):** CLAUDE.md section on the prep screens; verdict words 'No clear edge' / 'No clear disadvantage'; since-ban count and encounter assumptions in optimizer tooltips. ChatGPT check 19 in full: 1 remove EV's post-board column -- a 5-point move from an Easy/Hard label is invented precision (OWNER: it is his label and changes his headline; question 10); 2 READY still overstates -- separate plan validity, matchup evidence and personal testing (partly done: PLAN SET; READY appears only with current results; not renamed); 3 one calculation rule -- the optimizer shrinks toward 50%, EV counts 5-9 matches as exactly 50% (open modelling choice, see pass 116 note); 4 show recent post-ban matches as their own thin evidence instead of only inside the history (built as a tooltip count; a column would be better); 5 replace 'Even or behind' (built); 6 most valuable missing: ONE executable practice-session screen -- priority opponent, a representative current 75 of it, the player's plan, the open testing gap (the Prep Checklist row click already shows plan + their list; make it the session view -- next pass); 7 'EV vs Field' is jargon, call it 'Matchup Outlook' (owner's naming, not changed); 8 'chance to face it' overstates (tooltip built).

**Pass 116 (shipped):** `deck_ev` source 'thin' (5-9 matches: shown, counted as 50%). Evidence floors now: shown from 5 on every screen; EV total from 10 raw; optimizer from 5 shrunk by 20 pseudo-matches; optimizer in-window 20. Whether EV vs Field should shrink like the optimizer instead of a hard floor is a modelling question -- not decided, the two screens' numbers for one pair still differ by design.

**Pass 115 (shipped):** EV vs Field cells: dash for a guess, tooltips for the label-driven post-board shift, 'too few'. Open: `analysis/deck_ev.py` floor is 10 matches and unshrunk, the other two screens use `REAL_MIN_MATCHES = 5` (optimizer shrinks). Aligning it changes the EV headline for every deck -- do it only with a before/after table of all 13 saved decks (lesson 7). Probe note: in My Deck vs Field the archetype box fills a few seconds after a format change; set the archetype after that (C:\mtg-shots\_vsf_rows.py).

**Pass 114 (shipped):** dead-input audit: EV vs Field inputs live; Dashboard Rating column hidden under three rated decks; 'too few' on the Vs-my-deck cell. Still to audit the same way: Predictions tab (171 predictions, all validation stamped 2026-12-19 -- does the accuracy line say how old that is?), Meta > Calibration, Simulate, Deck Analyzer Chapin / Blunder scores across the 13 saved decks.

**Pass 113 (shipped):** sideboard data = a guide that lists cards (none of 814 does today); dead G2/G3 columns gone; 'Sideboard heavily' needs a clear disadvantage. For the owner to know: the guide model (`estimate_postboard_wr`) has no input on current data -- the Skill Issue Magic sheet sync stores links, not plans. Feeding it the owner's OWN saved plans (cards in per matchup) is possible but is a modelling choice, not done. Seen: guide lookup matches on the first word ('Mono-Green Aggro' guides count for Mono Green Landfall) -- only affects the link counts shown.

**Pass 112 (shipped):** verdict words ('Too few matches', 'Even or ahead/behind'); dead 'With SB (est.)' column hidden. Seen: the sideboard-guide model moves no number for any pairing of the two decks read (guides exist, 6 from our side, up to 28 from theirs) -- is `estimate_postboard_wr` doing anything on current data? Worth a read-only look before trusting 'FLIP' warnings.

**Pass 111 (shipped):** optimizer table: Plan column, 'too few', 'mirror'; `REAL_MIN_WINDOW = 20` inside a window, `REAL_MIN_MATCHES = 5` for all dates; package uses the screen's window. Lesson 7 (binding): after changing a threshold in analysis code, re-read BOTH screens' live rows for a Standard and a Modern deck before shipping -- pass 110 shipped a regression that only the on-screen table showed. Next candidates: Verdict column says 'Unclear' for most rows (is that word useful?); per-cell colours under a selected row.

**Pass 110 (shipped):** `REAL_MIN_MATCHES = 5` shared by the Prep Checklist and `rcq_equity`. Left: the mirror row in the package reads '50% estimate' (true, but 'mirror' would be the plain word); the on-screen optimizer table has no plan column; sample counts differ by a few between the screens (375 vs 380 for one pair) -- the crosswalk is applied on one side, harmless, not chased.

**Pass 109 (shipped):** `stats_by_archetype` -- own-record lookups by normalised archetype (Prep Checklist, prep package, Simulate, Hypotheses). Open for the owner (alias table is his): '4 Color Control' -> '4-Color Control' vs '4C Control' -> 'Four-Color Control'. Still raw: the Match Log tab's own per-opponent spread (shows labels as typed, by design until aliases are settled). Next candidates: optimizer vs Prep Checklist numbers for a thin matchup; a plan column on the on-screen optimizer table.

**Pass 108 (shipped):** prep package (Event Optimizer): plans matched by normalised name, whole plan printed, match counts on the numbers. Seen and left: the package's 'Your Record' looks up `personal` by the raw opponent label (not normalised) -- check against Match Log labels; the package's number for a thin matchup (Rakdos Delirium: 'estimate', 51%) differs from the Prep Checklist's (29% of 7, 'too few') because the optimizer needs an exact canonical-name match and shrinks toward 50% -- both are labelled, but one screen should not say two numbers; the on-screen optimizer table has no plan column at all.

**Pass 107 (shipped):** `row_status` (top-5-in-every-field-reading deck with no plan = GAP on screen and page); `robustness` skips plans that cannot be done. Dropped: copies-over-4 in `plan_issues` (cannot happen with a legal 75). Next candidates: the summary page from the Event Optimizer; condensing the notes block on the page; per-cell colours under a selected row (delegate, with before/after render).

**Pass 106 (shipped):** PLAN SET status after a ban; summary page = checklist with the plans printed. ChatGPT check 18 in full: 1 READY is wrong, use plan valid / untested (built as PLAN SET); 2 legend contradicts pre-ban rule (built); 3 print the plans (built); 4 top-5-everywhere deck must not be LOW PRIO (built on the page; the SCREEN still shows LOW PRIO for it -- next); 5 broken plans must not count as coverage (built for the deck table; `robustness` still counts them); 6 checklist with checkboxes (built); 7 cut historical percentages (not taken); 8 deck version / fingerprint (not built); 9 caveat to the field heading (built); 10 condense notes (not done). Next: screen status for top-5-everywhere decks, `robustness` skipping broken plans, copies-over-4 in `plan_issues`.

**Pass 105 (shipped):** Prep Checklist > Export summary (Markdown page in exports/, pure `prep_summary_markdown`). Not done: the same page for the Event Optimizer; a print stylesheet. Next candidates: outside review of the summary page (ChatGPT check 18), copies-over-4 in `plan_issues`, per-cell colours under a selected row (delegate).

**Pass 104 (shipped):** crash sweep of every decision screen against live data: nothing crashed. Slot tests for the Prep Checklist's two tables in `tests/test_prep_slots.py`. Sweep script (scratch, not in the repo) builds a tab off-screen, installs `qInstallMessageHandler`, walks formats / decks / rows. Lesson 6 (binding): in a Qt test fixture write `app = QApplication.instance() or QApplication([])`; without the name the app is collected and pytest exits 0xC0000409 with no output. Next: read the Standard Prep Checklist for sense, then the RC prep summary export (Pass 99, idea d).

**Pass 103 (shipped):** crash fix (see CHANGELOG). LESSONS, binding for later passes:
1. After changing a GUI method, RUN it against the live data for BOTH layouts / formats
   it serves (Modern = recent-ban layout, Standard = old-ban layout) before shipping.
   Pass 98 probed only a deck with no broken plan and shipped a crash for the other case.
2. An off-screen probe that exits with -1073740791 (0xC0000409) and prints nothing is a
   Python exception inside a Qt slot. Install `qInstallMessageHandler(lambda t, c, m:
   print("QT:", m, flush=True))` to see the traceback (C:\mtg-shots\_crash1.py).
3. Never reuse a short local name in a long method without grepping it (`bad`).
4. Every new cell / branch in `_on_register`, `_on_data` and similar slots gets a test
   that calls the slot with synthetic rows (pattern: tests/test_prep_register_broken_plan.py).
Scratch: C:\mtg-shots\_std_prep.py <deck name part> selects a deck in the Prep
Checklist combo off-screen and prints the labels, deck table and opponent rows.
Still to do from pass 103's plan: read the Standard Prep Checklist output for sense
(the probe now runs); the "RC prep summary" export (see "Pass 99", idea d).
Next, in order: (1) slot tests for `_on_data` (opponent table) and the non-history deck
table layout with synthetic rows -- these slots have no tests; (2) the Standard Prep
Checklist read; (3) the summary export.

**Pass 102 (shipped):** scope-aware Event Optimizer status; `newest_match_date`.
CORRECTION for anything written before this: Standard match results do NOT stop two
months ago (newest match 2026-12-26). They are thin recently and mostly pre-August.
Owner question 2 should read "bring match results up to date / deepen them", and the
closing reports must not say "stop".  The CLAUDE.md line "Standard match results are
behind" is still fair (6 pairs with 10+ matches in 8 weeks) but reword it to "thin".
Not done: Prep Checklist with a Standard deck selected (pass 101 item c) -- the deck
combo there needs driving in a probe; the pass 99 name line for Standard is still
unprobed.
Scratch: C:\mtg-shots\_eo_paper.py <formats> sets the venue scope to paper IN THE
PROBE PROCESS (`_SCOPE["v"] = "paper"`) and clicks Use Meta Distribution.
Next, in order: (1) reword the CLAUDE.md line and docs/reports/2026-12-30-standard-
label-crosswalk.md ("stop" -> "thin"; keep the table); (2) the Standard Prep Checklist
probe; (3) the "RC prep summary" export (see "Pass 99", idea d).

**Pass 101 (shipped):** `recent_floor` (28 days when the ban is old) for the paper-event
helpers; `pooled_vs_paper_note` on the Event Optimizer. Scratch: C:\mtg-shots\
_eo_field.py <formats> (clicks "Use Meta Distribution" off-screen and prints status +
field), _eo_large.py, _eo_probe.py.
Standard findings recorded, not fixed:
(a) Standard matchup numbers: "Not graded: 640 of 2,475 matches are since the 2026-08-10
    ban" -- true, and the reason is that match results stop about two months ago
    (owner question 2). The note does not say WHY; add "match results on file stop
    around <date of the newest match>" using the newest match date for the format
    (read-only query through an existing helper) so a player does not think the ban
    is recent.
(b) "Jund Sacrifice" x7 in the Standard field: confirm it is a real decklist label
    (python C:\mtg-shots\_std_look.py standard lists top decks) and not an alias gap.
(c) Step 2 and 3 of the read-through (`_std_look.py standard`; Prep Checklist with the
    Standard Izzet Prowess deck selected) were NOT run this pass.
(d) With the Dashboard switch on Paper the Standard field would be ~196 lists over 28
    days: check it does not fall to the match-seats fallback for the 2-week timeframe
    (under 100 lists) -- if it does, SEATS_NOTE shows, but the better answer is the
    28-day paper field.
Next, in order: (1) items (c), (a), (d); (2) the "RC prep summary" export (see "Pass
99", idea d); (3) full suite.

**Pass 100 (shipped):** deck box / `_loaded_deck` kept in step; page says where its
numbers come from. The owner's two follow-ups on the prep package are done. The
"RC prep summary" export planned for pass 100 moves to pass 101 (plan below, under
"Pass 99": idea d).
Owner feedback to keep in mind: he generated a prep package for Standard Mono Green
Landfall on 2026-12-30 -- he is using the Event Optimizer for STANDARD right now, a
format whose match results are two months behind (question 2). Standard screens deserve
the same reading the Modern ones got: next passes should probe Standard (Prep Checklist,
Event Optimizer, EV vs Field, Gauntlet) for Mono Green Landfall and fix what reads wrong.
Next, in order: (1) Standard read-through via off-screen probes (C:\mtg-shots\
_eo_probe.py standard "Mono Green Landfall", _std_look.py standard, _eo_large.py
standard); (2) the summary export (idea d); (3) full suite.

**Fix shipped (owner report, 2026-12-30):** prep package no longer prints another deck's
75 (`deck_matches`). Still open on the same screen: the "Load saved deck" combo goes on
SHOWING the old deck after the format / archetype changes (only the package ignores it);
reset it to "- none -" or mark it "(not this format)" when it stops matching. The owner
has no saved Mono Green Landfall deck, so his package has no list or plans until he
saves one. Page header says "2 weeks data" while matchup numbers use all dates when the
window is thin (the on-screen note says so; the page does not): add that note to the page.

**Pass 99 (shipped):** broken-plan flag in My Decks > Sideboard Plans and on the
Standard-layout deck table. Scratch: C:\mtg-shots\_md_plan_look.py (selects a deck in
MyDecksTab off-screen via `_on_deck_clicked(model.index(row, 0))` -- `selectRow` alone
does not load a deck). The Standard-layout name line was not probed (code path only).
Check 17 status: item 2 built (98-99); item 1 = owner question 7.
Ideas needing no owner decision, not yet built:
(a) copies over 4 across main + side after boarding are not checked by `plan_issues`
    (rarely matters; basic lands exempt);
(b) My Decks "Suggest Plans" drafts ("4 in, none out") could be listed as "drafts to
    finish" on the Prep Checklist (they are already excluded from "complete");
(c) per-cell colours under a selected row (delegate);
(d) a one-page "RC prep summary" export (Markdown) per saved deck: field (paper since
    the ban), plans coverage + robustness, untested top decks, broken / missing plans,
    builds to test -- everything already computed, gathered for printing. This is the
    closest thing to check 17 item 1 that changes no defaults.
Next, in order: (1) item (d): pure `prep_summary_markdown(...)` + test + an "Export
summary" button on the Prep Checklist writing to exports/ (the app already has an
exports/ folder: see "Prep package saved to exports/" in the Event Optimizer; read how
it writes files first); (2) off-screen probe of the Standard deck table line; (3) full
suite.

**Pass 98 (shipped):** `plan_issues` / `plans_issues` on the Prep Checklist.
Scratch: C:\mtg-shots\_issues_look.py lists broken plans per saved deck (read-only).
Found in the owner's data (tell him; do NOT edit his plans): Izzet Prowess -- RC
Cincinnati, plan vs Rhythm takes out "Slight of Hand" (typo for "Sleight of Hand").

**ChatGPT check 17** (top two remaining gaps needing no new data / schema / scraping).
1. "One consistent RC preparation workflow": checklist, gauntlet and EV still use
   different populations and timeframes; labels do not remove contradictory priorities.
   A shared RC preparation context defaulting to paper since the ban, with the same
   matchup priorities, representative builds and coverage on every screen; other fields
   as explicit overrides. -- This is owner question 7 (default change on the Gauntlet
   and EV vs Field; changes what a saved gauntlet means for simulator runs). Third
   outside opinion in a row for paper-since-the-ban as the default. NOT built.
2. "Sideboard plan integrity and variant review": a completed plan is not necessarily
   mechanically valid, current, or right against every opposing build. Show invalid
   quantities, cards no longer in the deck, illegal post-board configurations, and the
   plan beside the opposing build differences; flag variant suitability as UNVERIFIED
   rather than pretending frequencies decide strategy. -- Integrity BUILT (pass 98).
   Variant side: the plan pane already shows the plan above `builds_html` with the
   "your plan is for X as a whole: not checked against these builds" note (pass 76).
   Not built: post-board 60-card legality (60 main after boarding is implied by equal
   in / out; copies over 4 across main + side are not checked).
Still to do from this pass: the broken-plan flag shows on the Prep Checklist only. Put
the same check (a) in My Decks > Sideboard Plans (the "Diff" / "Swaps" table: a warning
mark on the row + tooltip) where the plan gets fixed, and (b) in the deck table's
non-"history" layout (formats without a recent ban, e.g. Standard), where the plans
cell is built differently.
Next, in order: (1) items (a) and (b) with an off-screen probe for the Standard deck;
(2) full suite; (3) CLAUDE.md sentence for plan_issues.

**Pass 97 (shipped):** Match History small-sample rates. Scratch: C:\mtg-shots\_sel2.py
renders the Prep Checklist and Match Log tables with a selected row.
Process lesson (this pass committed a file with a syntax error to the feature branch
before the fix; it never reached main): a patch script that fails half-way has already
changed files -- ALWAYS run `python -m compileall -q gui analysis` and stop on any
output before `git add`, and make the ship command conditional on it.
Known and left: a selected table row shows every cell in the selection text colour, so
coloured cells (GAP red, WIN green) lose their colour while selected. Keeping per-cell
colours under selection needs an item delegate -- try one in
`gui/widgets/table_helpers.py` only if it stays small.
Test Hand: "2 lands, 0 cantrips, 4 threats -- standard keep" on the play for Dimir
Midrange is the primer-rule evaluator's call; not changed.
Next, in order: (1) ChatGPT check 17 in "RC Prep Tool Review": list what the tool now
tells a player preparing for a Modern RC (fields labelled, robustness, builds, gone
decks, insufficient-evidence Best Deck) and ask for the top two remaining gaps that need
no new data and no schema change; (2) build them; (3) full suite.

**Pass 96 (shipped):** real fix for the selected-row bar (theme `QTableWidget`
selection-background-color); EV vs Field names its field. Scratch: C:\mtg-shots\
_sel_look.py <out.png> renders the My Decks table off-screen with row 0 selected --
use this kind of `widget.grab().save()` probe for visual checks instead of a full capture.
Lesson: confirm a visual fix with a render before shipping it (pass 95 shipped a guess).
Open: the app now has FOUR readings of "the field" (Prep Checklist / Event Optimizer:
paper since the ban; Gauntlet: Dashboard scope over N days, or Paper only; EV vs Field:
Dashboard scope over 14 days; Dashboard: scope + timeframe). Each now says which it is.
A single "event field" setting (one place to choose paper-since-ban for everything)
would be cleaner but changes defaults on several screens: owner's call, fold into
question 7 ("use paper since the ban as the default field everywhere it matters for an
RC: Gauntlet and EV vs Field").
Next, in order: (1) render-probe other tables with a selection (Prep Checklist opponent
table, Match Log) to confirm the tint reads well with coloured cells (GAP red, WIN green);
(2) ChatGPT check 17 on what is left for RC prep now that the fields are labelled, or
(3) read Match History (15_) and Test Hand (13_) screens, not read for a long time.

**Pass 95 (shipped):** inactive-selection style; pass 94 confirmed on screen.
Seen and left: (a) My Decks "Legal" column reads "format?" for the auto-imported Dimir
Midrange (an Arena deck filed as modern: owner question 1); (b) EV vs Field uses its own
field ("field from decks-14d", all events: Eldrazi Tron 11.3%), a fourth reading beside
the Prep Checklist's paper-since-the-ban field -- say which field it is in its sub-line,
or let "Recalc" offer the paper field; (c) EV vs Field column "Post-board need" has
orange numbers with no explanation on screen (check its header tooltip).
Next, in order: (1) capture: confirm the selected row on My Decks (12_) is readable;
if the solid bar is still there the cause is elsewhere (a per-table stylesheet in
gui/tabs/my_decks.py or `make_table`): find it; (2) item (b): name the field in the EV
vs Field sub-line (gui/widgets/deck_ev_widget.py; read `analysis.deck_ev` for
`field_source`); (3) item (c) tooltip.

**Pass 94 (shipped):** preparation robustness (check 16 item 2 BUILT). Scratch probe:
C:\mtg-shots\_robust_look.py prints the deck table's plans cell and tooltip.
Not yet seen in the app window (the cell is now up to two lines: check row height on 24_).
Check 16 status: item 1 rename built, default = owner question 7; item 2 built.
Next, in order: (1) ONE capture: 24_ (row heights with the new second line; the
"8+ posted lists" wording), 26_ (renamed button), 30_; fix layout issues; (2) add the
robustness helper to CLAUDE.md's Prep Checklist note (one sentence); (3) look for the
next real gap by reading 14_ EV vs Field and 12_/13_ My Decks screens, not read since
pass 73.

**Pass 93 (shipped):** renames after check 16; Gauntlet "Paper only" confirmed off-screen
(scratch: C:\mtg-shots\_gaunt_paper.py).

**ChatGPT check 16** (two questions).
1. Which field should be the Gauntlet's DEFAULT for a paper Modern RC? Answer: paper
   since the ban (the 399 lists). Reasons: the relevant environment without online
   differences; broader than the 239-list subset; 8+ published lists does not have to
   mean a larger tournament, it can mean fuller reporting. Keep the 239-list subset for
   sensitivity and the pooled recent field as an emerging-metagame indicator. Rename
   "Larger events only" to "Events with 8+ published lists" unless attendance is known.
   -- Rename BUILT (pass 93). The default change is owner question 7 (it changes what a
   saved gauntlet means for simulator runs); this answer is supporting input.
2. Most useful next addition needing no new data: "preparation robustness" -- compare
   each saved deck's preparation coverage across all three field definitions at once
   (pooled recent / paper since the ban / 8+ list events): sideboard-plan and testing
   coverage under each; archetypes whose practice priority changes a lot between
   samples (e.g. Dimir Midrange 5.9% vs 3.1%); major untested matchups that stay
   priorities under every weighting. "Will my preparation still hold up if the RC field
   looks different from the one I am expecting?"
   -- NOT BUILT YET. Plan: pure helper in gui/tabs/prep_checklist.py or
   analysis/tournament.py: `robustness(fields, planned, tested)` where fields =
   {"paper since the ban": [(deck, share)], "8+ list events": [...], "pooled 14 days":
   [...]}, planned / tested = sets of opponent names (lower-case, normalised) ->
   per field {plans_cov, tested_cov}, plus `always_untested` = untested decks in the top
   5 of EVERY field and `moves` = decks whose share differs by 2+ points between fields.
   Existing pieces: `coverage_text`, `tested_coverage`, `top_untested`, `deck_status`
   (prep_checklist.py), `larger_event_standings`, `recent_meta_standings`
   (event_type="paper"), `get_meta_standings(since=14 days)`. Show as a tooltip + one
   short line under "Your decks vs this field" (not three more columns).
Next, in order: (1) build `robustness` + tests + the line on the Prep Checklist;
(2) off-screen probe (C:\mtg-shots\_prep_probe.py Esper) to read it for the deck with
plans (Esper Blink: 7 of 11 decks planned); (3) full suite.

**Pass 92 (shipped):** Gauntlet "Paper only" + summary names its field. Not yet seen in
the app window (the capture builds the default gauntlet only: check the checkbox with an
off-screen probe of GauntletTab, or trust the tests).
Open thought: should "Paper only" be the DEFAULT when the Dashboard switch is on All
events and there are enough paper lists, as the Prep Checklist does (`lead_with_paper`)?
That changes what a saved gauntlet means for mtg-sim runs, so it is the owner's call:
ADD TO THE CLOSING QUESTIONS as (7).
Next, in order: (1) off-screen probe of the Gauntlet tab with the box ticked (summary
text, window, top rows); (2) ChatGPT check 16: show the pooled vs paper gauntlet and the
larger-events numbers, ask what the gauntlet for a Modern RC should be weighted by and
what is still missing; (3) build what needs no owner decision.

**Pass 91 (shipped):** CLAUDE.md update; pass 89/90 changes seen on screen.
Skipped on purpose: marking untested opponents with their larger-event share in the
"untested:" cell (the cell is already two lines).
Seen on the Gauntlet and worth a decision in code, not from the owner: the Gauntlet
weights its entries by the POOLED field of the last 14 days (paper + online, 519 decks:
Eldrazi Tron 10.8%, Boros Energy 9.6%) while the Prep Checklist and Event Optimizer lead
with PAPER since the ban (Izzet Affinity 9.8%, Boros Energy 9.3%, Eldrazi Tron 9.3%).
A player sees two different "fields" on neighbouring tabs. Options: (a) say so in the
Gauntlet summary ("pooled paper + online, last 14 days; the Prep Checklist field is
paper since the ban") -- cheap, do first; (b) a venue choice on the Gauntlet (All /
Paper) passed to `build_gauntlet` -- the saved file already records `field_source` and
`params`, so a new param value is not a schema change, but check mtg-sim's
`gauntlet_snapshot.py` consumer reads `params` loosely before adding one.
Next, in order: (1) option (a); (2) read the consumer and, if safe, option (b) with a
test; (3) ChatGPT check 16 on what the Gauntlet should weight by for an RC.

**Pass 90 (shipped):** "Larger events only" button in the Event Optimizer; Placings
sample column confirmed correct. Scratch probes: C:\mtg-shots\_eo_large.py <formats>
(clicks the new button off-screen), C:\mtg-shots\_vsf_probe.py (My Deck vs Field).
Check 15 is now: item 1 built (87), item 2 built as far as the data allows (88-90),
item 3 waits on the owner (questions 5 and 6).
Ideas not yet built that need no owner decision:
(a) Gauntlet: an explicit "larger events" toggle like the Event Optimizer's -- but the
    saved file's `field_source` / schema must not change; a note-only version exists.
(b) Prep Checklist "Your decks vs this field": a column for how many of the deck's
    untested opponents are in the larger-event top 5 (cheap: reuse larger_event_rows).
(c) CLAUDE.md: add the pass 81-90 helpers (since_after_ban, insufficient_evidence,
    field_by_event_size, larger_event_rows, SEATS_NOTE) -- DO THIS NEXT, the repo rule
    says CLAUDE.md must reflect current state.
Next, in order: (1) item (c) CLAUDE.md update (docs only); (2) one capture: 26_ with the
new button, 30_ Gauntlet note, 39_; (3) ChatGPT check 16 on the Event Optimizer's two
field choices if the capture shows nothing to fix.

**Pass 89 (shipped):** larger-events sentence on Event Optimizer + Gauntlet (notes only).
Open: My Deck vs Field still shows "Placings sample" in the capture with "high" on the
visible rows. Either a lower visible row has another value (then showing it is right) or
the hide in `_vsf_apply_filter` does not run after the last sort. CHECK with an
off-screen probe of SearchTab (run My Deck vs Field for Dimir Midrange / modern, print
the set of column-3 texts over non-hidden rows and isColumnHidden(3)) before touching it.
Idea worth building next (check 15 item 2, no new data): an "RC-weighted" field option
for the Event Optimizer -- counts from the larger paper events only when that bucket has
100+ lists -- as an explicit choice beside the pooled paper field, never silently.
Next, in order: (1) the Placings sample probe + fix; (2) the RC-weighted field option
(pure helper `field_by_event_size` already has the bucket; add a function returning the
larger-event standings rows; test); (3) capture 26_ / 30_ to see the notes.

**Pass 88 (shipped):** event-size split on the Prep Checklist; Standard label report
(no pairs needed). Finding that matters: Standard has almost no match results in the
last 8 weeks (6 matchup pairs with 10+ matches; 164 over 16 weeks) and the Dashboard
chip says "stale - matches behind". The match scraper is off limits without the
owner's yes -- this is the same ask as the event_type / scraper items, so it is folded
into open question 2 in closing reports ("match results are behind: run / fix the match
scraper?").
Not yet seen in the app window: the event-size line (24_), Best Deck dialog, hidden
Placings sample column.
Next, in order: (1) show the event-size sentence in the Event Optimizer field note and
the Gauntlet summary too if it reads well there (same helper); (2) Gauntlet: when the
larger-event field differs, weight the gauntlet by the larger events? -- do NOT change
the saved schema; only a note; (3) one capture: 24_, 26_, 30_.

**Pass 87 (shipped):** Best Deck reports insufficient evidence (see CHANGELOG).

**ChatGPT check 15** (question: what does the tool still not tell a player preparing for
a Modern RC four to eight weeks after a ban, with almost no post-ban results?). Three items:
1. "Which deck should I actually register?" Best Deck is misleading if every matchup
   defaults to 50%; unknown is not even; report insufficient evidence rather than
   manufacture a ranking. Available: saved lists, plan coverage, testing coverage,
   history. Missing: post-ban results, personal testing vs current builds.
   -- BUILT in pass 87 (the "insufficient" path). Not built: a per-deck readiness view
   that replaces the ranking (the Prep Checklist "Your decks vs this field" table is
   that view already: plans ready, matches since the ban, historical benchmark).
2. "What am I likely to face at this RC?" Published top-finisher shares are not entrant
   shares; RC attendance differs from small events. Available: paper lists, dates,
   placings, trends, event spread. Missing: complete fields incl. unsuccessful decks,
   comparable RC-level data. -- PARTLY SAID already ("Shares are of decks that placed:
   posted lists are top finishers" in the Event Optimizer note). Could build without new
   data: split the paper field by event size (large events vs store-level) where player
   counts or list counts per event exist, and say when the two differ. Check what
   `events` holds (players column?) first. Full fields need melee.gg registration data
   = scraper work = owner's yes.
3. "How should I play and sideboard against each current build?" Missing: verified
   matchup guidance, build-specific sideboard plans, post-board testing results.
   -- WAITS ON THE OWNER: open question 5 (plan names the opposing build: schema) and
   question 6 (a one-line "why I lost"). Play/draw split per opponent exists in Match
   History only for matches the owner logged.
Standard note found on the way: 0 of 66 Standard matchups have 10+ matches in 8 weeks --
probably the decks / matches label gap (`CROSSWALK` has Modern pairs only). Measuring it
is read-only (`python -m analysis.label_crosswalk --format standard`); adding pairs needs
the owner.
Next, in order: (1) item 2's event-size split if `events` has the data (read-only look
first, pure helper + test); (2) run the Standard crosswalk measurement and write the
candidate pairs into a report under docs/reports/ for the owner to approve (no pairs
added); (3) one capture to see passes 83-87 on screen.

**Pass 86 (shipped):** My Deck vs Field hides "Placings sample" when it never varies;
Dashboard "Gone" row confirmed (scratch: C:\mtg-shots\_dash_gone.py builds the Dashboard
off-screen and prints rows -- reuse it for Dashboard checks instead of a capture).
The usability backlog from captures is now short. Remaining known items all need the
owner (aliases for raw opponent labels, the six open questions) or are small.
Next, in order: (1) ChatGPT check 15 in the "RC Prep Tool Review" chat: describe the
post-ban honesty work of passes 73-86 (history uncoloured on four screens, gone decks,
Best Deck since the ban, seats notes, small-sample marks) and ask for the three most
valuable things a competitive player preparing for a Modern RC would still miss;
(2) build the items that need no owner decision; (3) record the rest here in full.

**Pass 85 (shipped):** `since_after_ban` + Best Deck since the ban; My Deck vs Field
uncoloured on pre-ban history. Seen in the Match Log capture and left:
(a) banner "93 historical matches need a deck" -- the owner's to Resolve (not run by me);
(b) matchup spread lists 11 opponents at 2-3 matches each, every one "small sample", then
"48 other decks, 1 match each": a long list of non-reads; fold opponents under 5 matches
into one line unless fewer than ~6 rows would remain; (c) raw opponent labels ("Domaine
Zoo", "Eldrazi Ramp - Through The B") -- alias work, ask the owner before bulk aliases;
(d) My Deck vs Field "Placings sample" column reads "high" in green on every row: a
column that never varies is noise -- hide it when all rows are equal.
Other users of a weeks window that could take `since_after_ban`: Dashboard panels
(the owner picks the timeframe there on purpose: leave), Event Optimizer field (already
paper-since-ban), `compare_periods` (by design across the ban).
Next, in order: (1) item (b); (2) item (d); (3) one capture: 21_, 32_, 39_ scrolled is
not possible, so check "Gone" row via an off-screen probe of the Dashboard table.

**Pass 84 (shipped):** gone-since-ban decks: no status / tier / prep, not in Best Deck;
chart subtitle and Change tooltips. Not yet seen in the app window: passes 83 and 84
Dashboard changes (a capture's 39_ screen shows them), pass 76 note, 81/82 seats notes.
Known: `recommend_deck` still scores candidates against a field that includes gone decks
when the window reaches before the ban; Meta Shift ("gone" list) not reviewed for the
same. Popular panel still lists gone decks with their pre-ban share (Change cell says so).
Next, in order: (1) ONE capture, read 39_ Dashboard (passes 83/84), 24_ (too few),
plus the Best Deck and Meta Shift dialogs off-screen via a scratch probe; (2) make
Best Deck / Meta Shift use a since-the-ban window when the ban is inside the chosen
timeframe (pure helper: clamp `since` to the day after the ban; test); (3) Match Log
32_ read for anything a player finds wrong.

**Pass 83 (shipped):** "too few" on small matchup samples; Dashboard Vs column dim when
the deck's results are mostly pre-ban. Seen in the Dashboard / Charts capture and left:
(a) Dashboard Win Rate table lists Broodscale Combo as "Established", tier A over 8 weeks
although its Change cell says "none since ban" (its key card was banned 2026-11-30) -- a
deck with no lists since the ban should not carry a current status / tier; (b) Dashboard
header says 2,305 appearances, the chart under it 1,202 (chart = ticked decks only; say so);
(c) the Popular panel's Change column and the Win Rate panel's Change column are different
things (share vs win rate) under the same header.
Next, in order: (1) item (a): status / tier / prep blank or "banned out" for decks with
no lists since the ban (pure helper + test; `gone_decks` exists in analysis.tournament);
(2) item (b) wording; (3) item (c) header tooltips or names.

**Pass 82 (shipped):** Event Optimizer seats note + no colour on pre-ban history; Pauper
checked. Not yet seen in the app window: pass 76 plan-vs-builds note, pass 78 Standard
venue text, pass 81/82 seats notes (need Pioneer + Paper scope), pass 82 uncoloured cells.
Loose ends: Pauper Gauntlet row "Mono White Aggro" has no centre-of-build note (probably
under 5 complete lists in the window: check `central_deck` returns None honestly);
Prep Checklist "Matchup WR" 40% (5) for Rakdos Delirium is shown like the 400-match rows
(dim it or mark small samples under ~20).
Next, in order: (1) that small-sample marking in the Prep Checklist opponent table;
(2) the Mono White Aggro check; (3) capture-and-read Dashboard 00_ / Charts for Modern
(not read since pass 46) plus 26_ to confirm the uncoloured cells.

**Pass 81 (shipped):** seats audit: only Pioneer paper falls back (scratch:
C:\mtg-shots\_seats_look.py prints lists / SEATS per format and slice); Prep Checklist
says so (`SEATS_NOTE`). Known and left: the seats rows carry raw melee labels ("Izzet",
"Boros", "Mono Green") -- normalising them is archetype / CROSSWALK work (off limits in
bulk). Event Optimizer's auto field under Paper scope on Pioneer is the same fallback
with no note: add SEATS_NOTE to its field status line next.
Next, in order: (1) that Event Optimizer note; (2) Pauper through `_std_look.py pauper`
(1,077 paper lists: paper-first should hold; check builds); (3) a capture-and-read of
Dashboard 39_ / Charts 40_ (Modern 8 weeks) -- not read since pass 46.

**Pass 80 (shipped):** `ban_venue_shares` refuses the matches-table fallback
(`from_matches`). Pioneer / Legacy checked with `python C:\mtg-shots\_std_look.py
<format>` (prints ban, venue, field line, builds, gauntlet; each step guarded). Pass 79
SEEN. Same fallback can still leak elsewhere: any caller that reads "appearances" /
"meta_share" from get_meta_standings as LISTS -- check `ban_week_shift`,
`ban_share_shift`, `recent_meta_standings(event_type="paper")` users (prep_checklist
opponent table when paper_first, event_optimizer `_auto_populate_field`, gauntlet
field_shares) for a `_source == "matches"` guard or a visible label; the Dashboard already
warns on that marker.
Next: that audit (read-only look with `_std_look.py pioneer` plus a grep for
`_source`), fix what presents seats as lists; then Pauper once through `_std_look.py`.

**Pass 79 (shipped):** `format_since` / thin-format sentence in the ban line; "Since
ban" column hidden when blank. Standard item (c) answered: 9 Standard Traditional_Ladder
rows since 2026-08-11 have my_deck '' and my_deck_id NULL (orphans) -- only the owner's
Match Log "Resolve..." can attach them (the resolver is off limits to run); tell him.
Capture ran (counts unchanged) but no screen was read this pass: NOT yet seen in the app
window: passes 76 (plan-vs-builds note), 78, 79.
Next, in order: (1) one capture and READ: 24_/25_ (Modern: the longer ban line must not
push the table off -- it is now 2 sentences longer; consider moving the per-deck sentence
to the tooltip if the line wraps to 4+ rows), 26_ Event Optimizer note; (2) Pioneer and
Legacy once each through `_std_look.py` with the format changed (make it take a format
argument): the owner scrapes both; look for the same class of problem pass 78 found
(a rule tuned on Modern that is wrong elsewhere).

**Pass 78 (shipped):** Standard: venue shares fall back to the last 28 days when the ban
is old (`ban_venue_shares` + `venue_window`); Arena ranked Bo3 counts as testing for
Standard (`ARENA_FORMATS`). Scratch: C:\mtg-shots\_std_look.py prints the Standard
evidence (venue, builds, gauntlet).
Seen for Standard, not fixed: (a) the deck table is in "historical" mode because 108 of
Izzet Prowess's 24,020 recorded matches are since the August ban -- true, but the real
story is that match results have been thin since August (matches table has not grown:
the match scraper), so the header "Historical benchmark (pre-ban results)" is honest but
the Standard player has NO current matchup numbers at all; say in the line above the
table how many matches the whole format has since the ban when that is tiny;
(b) "Since ban" column is blank on every Standard row (ban older than 90 days): hide the
column when every row is blank; (c) the owner's Standard Arena matches: check the
register now shows "tested vs N of M decks" for Izzet Prowess if any Traditional_Ladder
match since 2026-08-11 has an opponent deck recorded
(`python C:\mtg-shots\_prep_probe.py Prowess`, REG lines).
Next, in order: (c) look, (b), (a); then one capture and read 00_ Dashboard (Standard is
its default format) top to bottom.

**Pass 77 (shipped):** full suite green (1938 passed, 2 skipped, 203 s); CLAUDE.md
current-state sections updated for passes 44-76. Full-suite recipe: C:\mtg-shots\_full.cmd
via Start-Process, poll C:\mtg-shots\_full.done, then read the log tail.
Next: STANDARD. Everything since pass 36 was checked on Modern (ban 3 weeks old). The
newest Standard ban is 2026-08-10 (4+ months): `ban_venue_shares` returns {} after 90
days, so paper-first, builds "since the ban", event spread and the register's stale mode
may all be off or reading oddly for a Standard deck. Probe: `python
C:\mtg-shots\_prep_probe.py <part of a Standard deck name>` (saved Standard decks: Boros
Convoke, Golgari Midrange, UW Momo, Esper Pixie, Bant Rhythm, Izzet Looting, Dimir Aggro,
Izzet Prowess), `python C:\mtg-shots\_eo_probe.py standard "Izzet Prowess"`,
`python C:\mtg-shots\_builds_look.py` needs a format argument added first (it is
hard-wired to modern).

**Pass 76 (shipped):** plan-vs-builds note in the plan pane. Pass 75 SEEN (two-line rows
unclipped). Checks 13 and 14 done except the owner-gated items. NOT yet seen in the app
window: the note (needs a deck WITH a plan and a two-build opponent selected -- the
capture picks row 0 of the first deck; use `python C:\mtg-shots\_plan_note_look.py`).
Next: bring the repo's CLAUDE.md "current state" up to date for passes 44-76 (current
state only; history stays in docs/CHANGELOG.md) and run the FULL suite once.

**Pass 75 (shipped):** check 14 item 1 + the rename from item 3: `deck_status`,
`top_untested`, `coverage_text(paper=)`; register rows are two lines. Passes 73 / 74
SEEN. NOT yet seen: this pass (24_ crop 200 170 2560 560 -- check the two-line rows are
not clipped and the table still fits).
Next: check 14 item 3's other half -- in the plan pane, when builds_html shows 2+ builds
and the deck HAS a plan for that opponent, one line above the builds: "Your plan is for
<opponent> as a whole: not checked against these builds" (no line when there is one
build or no plan). Then re-read 24_/25_ on screen.

**Pass 74 (shipped):** check 14 item 2. No capture this pass: NOT yet seen in the app
window (30_, crop 1500 170 2560 700). Next: item 1, then item 3.

**Pass 73 (shipped):** `_varies_html` counts from the day after the ban (agrees with the
builds block); register table fits its rows; intro shortened with a tooltip. Pass 72
SEEN. NOT yet seen: this pass (24_ crop 200 170 2560 520). The owner's 6 AM fill job
(a python process started 06:00 local) keeps adding events / decks for hours: events
and decks counts move during captures on such mornings -- compare match_log,
saved_decks, predictions, match_log_games, puzzle_attempts only.
Next: ChatGPT check 14 (see the scheduled prompt / below when recorded).

**Pass 72 (shipped):** Prep Checklist: empty "Your WR" / "SB plan" columns hidden when
the line above says so; shorter headings under the builds block. Pass 71 Gauntlet SEEN.
NOT yet seen: this pass (24_ 200 440 2560 760 with Dimir Midrange: no Your WR / SB plan
columns; 25_ pane 1700 480 2560 1340).
Left: (a) builds block says 100 lists, the sideboard block 101 (two queries: analysis.
variants.archetype_lists vs deck_analysis.get_average_deck; find which list one drops);
(b) the register table keeps ~60 px of empty space under its 3 rows; (c) the one-line
intro under the title is ~300 characters of small text -- cut to one sentence + tooltip.
Next, in order: (a), (b), (c); then, with check 13 items 3 / 4 still waiting on the
owner, ask ChatGPT (same separate chat) to review the Gauntlet + Prep Checklist flow as
built in passes 69-72 -- check 14 -- and build its top item.

**Pass 71 (shipped):** check 13 item 2: Gauntlet `paper_cover` / `paper_alt`. Pass 69's
events-in-the-cell SEEN. NOT yet seen in the app window: the Gauntlet cover note and
"paper lists differ" warning (30_, crop 200 170 2560 700 -- the Warnings column is at the
right edge), pass 70's tested tooltip.
Check 13 now has only items 3 (plan names its build: schema change) and 4 (loss reason:
new data entry) left, both waiting on the owner.
Next: a capture-and-read round on the Prep Checklist flow as a player would use it (24_
before a row is picked, 25_ with row 0 picked: read the WHOLE plan pane 1700 480 2560
1340 and the three lines above the table) and cut what is too long or said twice; then
30_ Gauntlet for this pass.

**Pass 70 (shipped):** check 13 item 5: `tested_coverage` in the register's "Your matches
since the ban" cell + tooltip. Invisible on the owner's data until he logs a paper or
MTGO Modern match. No capture this pass; pass 69's "9.3% paper, 27 events" cell and this
tooltip are NOT yet seen in the app window (25_: top table 200 270 2560 470, opponent
table 200 440 2560 760).
Next: check 13 item 2 -- Gauntlet: each row says how many PAPER lists its list covers
("covers 9 of 27 paper lists"), and when under half are covered, add the most central
PAPER list as a second row for that deck with the share split by paper lists (read
analysis/gauntlet.py reweight / save_gauntlet / SCHEMA first: a second entry for the same
archetype must not break reweight, the saved file or the sim export; if it would, show
the second list in the row's tooltip / Warnings column instead).

**Pass 69 (shipped):** check 13 item 1 (above). New counts baseline after the owner's
6 AM job: events 22449/52407, decks 217217/527233 (others unchanged).
Next, in order: item 5 (tested-since-the-ban per opponent in the Prep Checklist register
and table, from match_log, paper / MTGO only), then item 2 (Gauntlet paper coverage +
second list). Items 3 and 4 wait for the owner's answers.

**Pass 68 (shipped):** Ladder WR colour by sample (edge_fg); Event Hub hint. Pass 67's
two SEEN. Simulate / Calibration read: fine. NOT yet seen: this pass's two (04_ crop
1300 400 2560 1100; 27_ crop 200 170 2560 400).
Every screen has now been read at least once since pass 44. Next: ChatGPT check 13 (see
below if recorded; else do it first next pass) and build its items one per pass.

**Pass 67 (shipped):** Dashboard "Most played" reason; Scout Handle columns hidden when
no handle is known. Pass 66's two changes SEEN. Ladder and Scout read. Matchup Data
small-sample tint is by design (matchup_cell_neutral): closed.
NOT yet seen: this pass's two (00_ crop 2080 100 2560 190; 28_ crop 200 170 2560 520).
Seen, not fixed: Ladder > Mythic leaderboard colours "100.0%" green for players with 1,
3 or 5 matches (same idea as edge_fg: no colour under a sample floor).
Next, in order: (1) that Ladder colour; (2) read 02_ Charts (cropped this pass, not
read), 05_ Simulate, 07_ Calibration, 27_ Event Hub, 29_ Breaker Math; (3) the usability
list is getting thin -- after (2), go back to NEXT_STEPS' older "Next, in order" lists
and the ChatGPT check notes for anything unbuilt, and consider ChatGPT check 13 in the
separate "RC Prep Tool Review" chat with fresh screenshots of the Prep Checklist builds
block and the Gauntlet.

**Pass 66 (shipped):** EV vs Field boxes uncoloured when stale; chart "last change
before this window" note. Pass 65's two changes SEEN. Dashboard / Matchup Data /
Predictions read. NOT yet seen: this pass's two (14_ crop 990 300 2560 500; 00_ crop
200 680 1100 740).
Seen, not fixed: (a) Dashboard KPI "MOST PLAYED --" beside "5-4, 9 matches, Standard,
2 weeks": the matches have no deck attached, so it shows a dash with no reason -- say
"no deck on these matches" (find the KPI in gui/tabs/dashboard.py / analysis.
personal_spread.personal_kpis); (b) Matchup Data colours "9% (11)" and "91% (11)" full
red / green with greyed text: small samples should not get a full-strength fill (check
the fill rule against theme.edge_fg's sample floor).
Next, in order: (a), (b); then read 02_ Charts, 04_ Ladder, 05_ Simulate, 07_
Calibration, 28_ Scout.

**Pass 65 (shipped):** My Deck vs Field "Confidence" -> "Placings sample"; EV vs Field
per-matchup WR cells uncoloured when stale. Pass 64's three changes SEEN on screen.
Analyze and Test Hand read: fine. NOT yet seen: this pass's two (21_ crop 200 190 2560
520; 14_ crop 990 480 2560 1000).
Next, in order: (1) EV vs Field boxes still colour "58%" green / "33%" red under
"Historically favorable" -- drop the colour when stale; (2) Dashboard 00_ and Charts 02_:
not read for ~20 passes, read both; (3) Meta > Matchup Data 03_ and Predictions 06_:
check for pre-ban numbers presented as current; (4) Gauntlet two-builds-as-two-rows only
if the saved schema can take it; (5) Prep Checklist builds grouping off the UI thread
only if it becomes visible.

**Arena import skips Brawl (shipped, owner's yes 2026-12-30):** `is_brawl` in
`scrapers/mtga_log_parser.py`. That open question is CLOSED -- drop it from the closing
reports. Still open for the owner: Arena format fix + re-tag of 72 rows; scraper
event_type fix + backfill; predictions on the daily job; old March-August prediction rows.

**Pass 64 (shipped):** EV vs Field headline + boxes and My Deck vs Field verdicts say
"historical" when the deck's matches are mostly pre-ban; Match History matchup table fits
its rows. Gauntlet centre note SEEN on screen. NOT yet seen in the app window: all three
of this pass (14_ crop 990 130 2560 1000; 21_ crop 200 100 2560 900 -- the capture picks
Dimir Midrange in both; 15_ crop 200 100 2560 1000).
Still pre-ban without saying so (seen, not fixed): My Deck vs Field "Confidence: high"
column is about placings sample size, reads as confidence in the verdict -- rename to
"Placings sample" or drop it when stale; EV vs Field per-matchup table colours
42.0% / 66.0% red / green on pre-ban data.
Next, in order: (1) look at the three on screen; (2) the two items above; (3) read 09_
Analyze and 13_ Test Hand (cropped this pass, not read); (4) Gauntlet two-builds-as-two-
rows only if the saved schema can take it; (5) Dashboard: check 00_ again after ~20
passes away from it.

**Pass 63 (shipped):** Gauntlet "building" line + faster build; Match Log RD blank for
ladder rows; Guides dates shown as YYYY-MM-DD. Match Log banner SEEN gone. NOT yet seen
in the app window: the Gauntlet "(centre of ...)" note -- the capture shot 30_ fires
while the gauntlet is still building; if it is empty again, check with
`python C:\mtg-shots\_gaunt_look.py` instead and leave the capture alone.
Looked at and left: Matchup spread raw labels ("Domaine Zoo", "Eldrazi Ramp - Through
The B") -- the card already goes through analysis.archetypes.normalize; fixing them means
new ALIASES entries, which also change how scraped names group everywhere: ask the owner
before adding aliases in bulk. Settings reads fine.
Next, in order: (1) My Decks > Match History: shrink the matchup table to its rows;
(2) Gauntlet: two real builds as two rows with the share split, only if the saved
gauntlet schema / sim export can take it (read save_gauntlet first); (3) read screens
09_ Analyze, 13_ Test Hand, 14_ EV vs Field, 21_ My Deck vs Field for stale pre-ban
numbers shown as current; (4) Prep Checklist builds block: 'e' of the pass 59 list.

**Pass 62 (shipped):** Gauntlet representative list = centre of the main build (paper
build first), `analysis.gauntlet.central_deck`; Match Log event banner hidden for ladder
queues. Screens read: Gauntlet, Match Log, Deck Search (fine). NOT yet seen in the app
window: the Gauntlet "(centre of ...)" note (30_, crop 200 170 2560 1100) and the Match
Log without the banner (32_, crop 200 100 2560 900).
Seen on Match Log, not fixed: (a) the RD column is 0 on every Arena row -- show blank;
(b) "93 historical matches need a deck" banner -- the resolver is OFF LIMITS to run, the
banner itself is fine; (c) Matchup spread lists opponents under raw labels ("Domaine
Zoo", "Eldrazi Ramp - Through The B") -- display through analysis.archetypes.normalize
only if that is display-only (do not rewrite stored rows).
Next, in order: (1) look at 30_ and 32_ on screen; (2) Match Log (a) and (c);
(3) Gauntlet: a deck with two real builds (Domain Zoo, Eldrazi Tron) could be offered as
two rows with the share split -- only if the owner's sim export can take it (read
save_gauntlet / schema first); (4) read 38_ Settings and 34_ Guides; (5) Match History:
shrink the matchup table to its rows.

**Pass 61 (shipped):** builds block warns when most PAPER lists fit no build and shows
the most central paper list at the end; heading states incomplete lists left out
(`analysis.variants.complete`, `builds_html(skipped=)`). Items (a), (b) of the pass 60
list done. Read My Decks > Match History: fine (large empty matchup table for a 2-match
deck is the only wart). Next, in order: (1) Gauntlet tab: one deck per build instead of
one per archetype, paper build first (representative_deck still picks the newest list;
group_variants + complete give the centres); (2) read screens not looked at for many
passes -- 16-21 Search, 32 Match Log, 38 Settings, 34 Guides -- and fix what a player
would trip on; (3) Match History: shrink the matchup table to its rows.

**Pass 60 (shipped):** builds block: ordered by paper lists when on "All events"
(`builds_html(paper_first=)`), paper lists outside every build stated, sideboard cards
that set each build apart. Pass 59 block SEEN on screen (reads fine). Items (b) and (d)
of the pass 59 list are done. NOT yet seen in the app window: a two-build pane (the
capture selects row 0 = Izzet Affinity = one build; nothing to crop for it -- use
`python C:\mtg-shots\_builds_look.py "Domain Zoo"` for the text).
Finding to act on: Eldrazi Tron's builds cover 11 of 27 paper lists; 16 paper lists fit
neither. With paper lists that scattered the "builds" are an online picture. Next, in
order: (a) when most PAPER lists fit no build, say so plainly at the top and show the
most central PAPER list as well; (b) the block counts 96 Izzet Affinity lists and the
"Sideboard cards across" block below it 97 (archetype_lists drops lists under 40 main
cards) -- make the two agree or say why; (c) Gauntlet tab one deck per build; (e) of the
pass 59 list still stands.

**Pass 59 (shipped):** ChatGPT check 12 built: the Prep Checklist plan pane shows the
BUILDS of the opposing deck since the ban (`analysis/variants.py`, `builds_html`), each
with share, paper/online counts, distinguishing cards and the real central 75; share that
fits no build stated. Radius 5 gave real builds on live data (Eldrazi Tron 60/11, Domain
Zoo 34/28 with a paper/online split, Azorius Chant 72/14; Boros Energy 80% and Izzet
Affinity 79% are one build) so radius 4 and 7 were not needed. Pass 58 "Arena only" seen.
NOT yet seen in the app window: the builds block (capture shot 25_ selects row 0 = Izzet
Affinity; pane crop 1700 480 2560 1340).
Next, in order: (a) look at the builds block on screen, fix what reads badly (it is long:
two full 75s); (b) the build's sideboard differences are not summarised, only the centre
list's 15 is shown -- add "sideboard cards that differ between builds" with the same
distinguishing_cards on side lists; (c) Gauntlet tab: offer one deck per build, not one
per archetype (representative_deck still picks the newest list); (d) Domain Zoo shows the
paper build differs from the online one -- when lead_with_paper, order builds by PAPER
share and say so; (e) the grouping runs on the UI thread on row click (0.04-0.15 s
measured); move to a worker only if a format with far more lists makes it visible.

**Pass 58 (shipped):** "Your matches since the ban" names the environment when none were
paper (`env_note`: "2 (0-2) Arena only" for Dimir Midrange, tooltip explains the Arena /
Modern mis-filing); "decks that placed" wording. Pass 57 seen on screen. Check 11 items
1, 2, 3, 5 done; item 4 (variants) designed below, not built.
NOT yet seen in the app window: the "Arena only" note (25_ top table crop 200 270 2560 470).
**ChatGPT check 12 (2026-12-30) -- smallest useful "variants" for a testing gauntlet:**
 (a) Grouping: compare MAINDECK card counts; distance between two lists = half the sum of
     absolute count differences (= number of card replacements). Pick the most central
     actual list (lowest total distance to the rest), group the lists within FIVE
     replacements of it, repeat on what is left. Sideboards kept apart.
 (b) Show up to THREE variants, each with at least five lists and 10% of the archetype's
     sample; show one when no second group qualifies; say what share of lists falls outside
     the variants shown.
 (c) Per variant: share of the sample, paper / online counts, the cards that distinguish
     it, characteristic sideboard differences, and the actual central 75, ready to copy.
 (d) Never build an averaged, synthetic list: only lists someone registered.
Next, in order: (1) capture; read the 25_ top table. (2) Build check 12 as a pure module
analysis/variants.py: `list_distance(a, b)` on {card: count} mainboards, `group_variants(
lists, radius=5, min_lists=5, min_share=0.10, max_variants=3)` returning for each variant
the central list's id, member ids, share, and `distinguishing_cards(variant, others)`
(cards whose average count differs most from the rest); tests with made-up lists (two
clear builds + noise). Then feed it: find how decklists are read today
(analysis/gauntlet.py `representative_deck`, analysis/deck_analysis.py get_average_deck:
which query returns per-deck mainboards for an archetype since a date) and print the
result for Boros Energy, Eldrazi Tron and Izzet Affinity since the ban BEFORE wiring any
UI -- check the groups look like real builds (e.g. Eldrazi Tron vs "Eldrazi Ramp" style
splits) and time it (O(n^2) on 150 lists of ~20 distinct cards is fine). (3) Only then
show it: in the Prep Checklist plan pane, under "What X is playing": "Builds: A 62% of 143
lists (paper 40 / online 49) - with 4 Blood Moon, 2 Ranger-Captain; B 21% - ...; 17%
fit neither", each with its central list (pilot, event, date) replacing the single
representative list. Gauntlet tab export can follow later.

**Pass 57 (shipped):** shares in `plan_coverage` / `sideboard_use` are of the whole field
(passes 55-56 divided by the listed decks' total: 74% -> 45%, 61% -> 37%); paper sample
shape on the field line + tooltip (`paper_sample_shape`: 73 events, median 4 lists, top
finishers only); one-sentence overview for a deck without plans; "<- Sideboard overview"
link. Check 11 items 1, 2, 3 done; 4 (variants) and 5 (own results by version /
environment) open.
CAPTURE is now 41 screens: 24_ = Prep Checklist BEFORE a row is picked (pane crop
1700 480 2560 900), 25_ = Prep Checklist with row 0 selected, 26_ = Event Optimizer, last
two 39_X_DASH_modern_8w and 40_X_CHARTS_modern_8w; log ends "DONE 41/41".
LESSON: "N% of the field" must be checked against the field share the same screen shows
(Izzet Affinity 17% in the pane beside 10.0% in the table gave it away).
A fact worth acting on: the paper "field" is top-3/top-4 finishers of 73 small events. The
Event Optimizer's expected field and "Meta %" are therefore shares of decks that PLACED,
which over-weights decks that win. Say so wherever a field share is used to size a field
(Event Optimizer status line / note) -- one clause, not a paragraph.
Next, in order: (1) capture; read 24_ (overview for the default deck: one sentence) and
25_ (three lines above the table incl. "Sample: ...", "<- Sideboard overview" at the top
of the pane). (2) The clause above in the Event Optimizer note. (3) Check 11 item 5: read
gui/tabs/match_log.py + db/match_log.py for what breakdowns exist (deck variant timeline,
format, event_name categories as in the Match History sub-tab) and show, in the Prep
Checklist "Your matches since the ban" tooltip or a small line, the split by environment
(paper / Arena Bo3 / Arena Bo1 / other) for the selected deck -- only if the data is
already there (Arena event_name categories exist; do NOT touch the Arena format bug).
(4) Check 11 item 4 (variants of each opposing archetype) is the big one: look at
analysis/knn_classifier.py / deck_variants / Tech Choices before designing; ask ChatGPT
for the smallest useful version if the design is not obvious.

**Pass 56 (shipped):** plan pane shows "Is the sideboard earning its slots?" before an
opponent is picked (`sideboard_use`). Check 11 items 2 and 3 done. Pass 55 seen on screen.
NOT yet seen in the app window: the new pane -- the capture selects row 0 of the opponent
table for 24_, which replaces it; and its default deck (Dimir Midrange) has no plans. To
see it: C:\mtg-shots\_prep_probe.py Esper (prints PANE and saves _prep_probe.png), or
change the capture to grab the Prep Checklist once BEFORE selecting a row.
Open design point: once a row is picked there is no way back to the deck-wide view except
changing deck. Cheap fix: clicking the already-selected row again, or a small "Sideboard
overview" link/button above the pane, clears the selection and shows it.
Next, in order: (1) capture, with one more shot of the Prep Checklist before the row is
selected (walk(): for label "PREP CHECKLIST" grab "..._before" first, then select and grab
as now -- the log then ends "DONE 41/41"; update the shot numbers in this note: later shots
shift by one). (2) The way back to the overview (above). (3) Check 11 item 1 -- shape of
the paper sample (events, median lists per event, share from the three largest events,
placement range) on the "Field: PAPER events ..." line tooltip; reuse a per-event query if
one exists (look for event_id in analysis/win_rates.py get_meta_standings /
`_fetch_appearances`); new SQL only via `_event_clause("paper")`. (4) Check 11 item 5 --
own results by deck version / pre-post ban / environment: look at what the Match Log tab
and db/match_log.py already break down before building. (5) Check 11 item 4 (variants).

**Pass 55 (shipped):** saved-decks table = preparedness comparison on mostly pre-ban
evidence (`plan_coverage`, ordered by field covered then own post-ban matches); Event
Optimizer bullets reworded (`history_recs`). Check 11 item 2 done. Pass 54's paper field
seen on screen in the Event Optimizer.
NOT yet seen in the app window: the new saved-decks table (24_, crop 200 270 2560 460) --
check the five headers fit and nothing is clipped -- and the reworded bullets (25_, bottom).
Finding to tell the owner: Esper Flicker/Blink is the only Modern deck of his with plans
(7 of 11 paper-field decks, 74% of that field); Dimir Midrange and Boros Energy have none.
Next, in order: (1) capture; read 24_ top table and 25_ bullets. (2) Check 11 item 1 --
shape of the paper sample on the "Field: PAPER events ..." line or its tooltip: number of
events, median lists per event, share of lists from the three largest events, and whether
lists are top finishers only (placement range). Look for an existing per-event query
(analysis/win_rates.py `_field_rows` returns date / placement / event_type per deck; a
per-event count needs event ids -- check `_fetch_appearances` / get_meta_standings for an
event_id column before writing SQL; any new SQL goes through `_event_clause("paper")` and
the same date handling). Pure helper on [(event_id, n_lists, max_placement)] + test.
(3) Check 11 item 3 -- sideboard slots: for the selected deck, each sideboard card with the
share of the shown field its plans bring it in against, and cards no complete plan uses
(pure, from saved plans + field shares; Esper Flicker/Blink has real plans to check with).
(4) Check 11 items 4, 5 later.

**Pass 54 (shipped):** Event Optimizer field from paper events since the ban (same
`lead_with_paper` rule; status line says so; timeframe not applied to it); Prep Checklist
cell / tooltip share from one source, intro wording, "Since ban" header tooltip. Pass 53
seen on screen. NOT yet seen in the app window: 25_ (Event Optimizer: the capture clicks
nothing there, so the status line only shows after "Use Meta Distribution" -- check what
25_ shows and whether the capture should press the button).
LESSON: a thin slice (paper x 2 weeks = ~60 lists) surfaces raw labels ("Dimir", "Izzet")
and one-off decks as a "field". Any new split must state its list count and be checked
against live numbers before shipping.
Still loose: the saved-decks table ("Your decks vs this field": Field with data, Worst
common matchup) uses the pooled field while the opponent table is paper-first; the
representative list in the plan pane can come from an online event ("Daily League").
**ChatGPT check 11 (2026-12-30), what a player would want next, ranked:**
 1. Is the paper sample representative? Event-level breakdown: events, sizes, how
    concentrated the lists are in a few tournaments, full fields or top finishers only.
 2. Choose between saved decks on PREPAREDNESS: per candidate, paper-field sideboard-plan
    coverage, post-ban testing coverage, own record, gaps -- not historical win rates.
 3. Is my sideboard earning its fifteen slots? Cross saved plans with paper shares: cards
    needed often, slots no plan uses, competing demands.
 4. Practise against realistic variants: cluster each opposing archetype's current lists
    into configurations; gauntlet of the common variants and emerging builds.
 5. Are my own results relevant? Own record by saved deck version, opponent, pre / post
    ban, and paper Bo3 against other environments.
Next, in order: (1) capture; read 24_ and 25_. (2) Check 11 item 2 -- the saved-decks
table at the top of the Prep Checklist becomes a preparedness comparison when the evidence
is mostly pre-ban: per saved deck, "Plans: N of 12 paper-field decks (X% of the field
covered)", "Your matches since the ban: N", and the benchmark shown last and dim. Read
`_load_register` / `_on_register` in gui/tabs/prep_checklist.py and analysis/deck_ev.py
first; pure helper for coverage (share-weighted fraction of the paper field with a
complete plan: reuse `_plan_complete`) + test; loader thread. (3) Check 11 item 1 --
a "sample" tooltip or line for the paper field: number of events, median lists per event,
share of lists from the three largest events (pure helper on (event_id, n) pairs; find an
existing query that returns per-event list counts before writing SQL). (4) Check 11 item 3.

**Pass 53 (shipped):** Prep Checklist leads with the paper field when on "All events" and
300+ paper lists since the ban (`lead_with_paper`, `field_line`, `pooled_share`); header
"Historical benchmark (pre-ban results)"; "Why this high" hidden when empty. ChatGPT check
10 fully done. Seen off-screen (C:\mtg-shots\_prep_probe.py prints the table); NOT yet seen
in the app window (24_).
Loose ends seen while doing it:
 - "Since ban" (+3.3) and "(falling: 5.6 last 7 days)" are ALL-EVENTS figures beside a
   paper share: either say "all events" in the header tooltip (done only in the cell
   tooltips) or compute them for the shown field (`ban_share_shift` / `ban_week_shift`
   take no event_type yet; 391 paper lists is thin for a 7-day slice -- probably keep
   pooled and label it).
 - The intro line under the title still says "most worth practising first: common, bad for
   you, no sideboard plan, few of your own matches" -- "bad for you" is no longer true when
   the matchup numbers are mostly pre-ban.
 - The saved-decks table ("Your decks vs this field") uses the pooled field for "Field with
   data" and "Worst common matchup" while the table below it is paper.
 - Event Optimizer "Use Meta Distribution" fills the field from pooled standings: for an
   RC it should offer / default to the paper field too (same `lead_with_paper` rule).
 - Paper share in the cell (9.5%) comes from standings with min_appearances=2; the tooltip
   (9.2%) from all lists: two numbers for one thing, 0.3 apart.
Next, in order: (1) capture; read 24_. (2) The loose ends above, cheapest first (intro
wording; tooltip / cell share from one source; header tooltips "all events"). (3) Event
Optimizer field from the paper standings under the same rule, with the field line shown.
(4) ChatGPT check 11 after that: same six-line format, ask for the next five.

**Pass 52 (shipped):** "Since ban" cell shows last-7-day movers (`ban_week_shift`); Event
Optimizer wording on mostly pre-ban evidence ("Historical matchup benchmark", "Historically
favored", With SB column hidden, "Record that usually makes the cut"); sideboard lines
reworded; "Why" cell empty when nothing is row-specific. ChatGPT check 9 fully done.
NOT yet seen in the app window: 24_ (Since ban cells with "(rising: ...)", column widths,
"Why" column mostly empty -- is the column still worth its width?) and 25_ (benchmark line,
hidden column, verdict words; crop 540 190 2560 700).
**ChatGPT check 10 (2026-12-30), what a player still trips over, ranked:**
 1. "Weighted win rate vs field: 52.7%" contradicts "Not graded" -> DONE (pass 52).
 2. Favored / Unfavored and post-board estimates imply current knowledge -> DONE (pass 52).
 3. Meta % "11.2% (paper 9.2)" makes an RC player reinterpret every row: default to the
    PAPER share, sort by it, and label pooled and online separately. OPEN.
 4. "96% Wrath of the Skies x2": say what the 2 is -> DONE (average, "about 2 each").
 5. "Minimum record: 5-1" reads as a guarantee -> DONE.
Next, in order: (1) capture; read 24_ and 25_. (2) Check 10 item 3. Decide with evidence,
not taste: paper since the ban is 391 lists against 848 online, so a paper-only share is
noisier (a 10% share is +/-3 at 391). Option A: Prep Checklist gets its own small switch
"Field: Paper | Online | All" defaulting to Paper when the format has 300+ paper lists
since the ban, the Meta % column shows the chosen field, the order follows it, and the
tooltip gives the other two. Option B: keep pooled as the number and add a "Paper" column.
A is what check 10 asks for; the app-wide Dashboard scope switch (win_rates.set_event_scope)
already exists -- look at whether the checklist should simply follow it and say so in its
header ("Field: all events (Dashboard switch)") before adding a second switch. Ask ChatGPT
only if the code leaves a real choice. (3) The Prep Checklist top table still shows "Win
rate vs field (pre-ban results) 53% +/-6": rename to "Historical benchmark" in line with the
Event Optimizer wording (grep tests for the header first).

**Pass 51 (shipped):** plan pane "Sideboard cards across N lists" (check 9 item 3); "Why
this high" says shared reasons once above the table. Pass 50's "(paper X)" seen on screen.
NOT yet seen in the app window: both pass-51 changes (24_: amber area above the table now
two lines; "Why" column down to "N% of field"; plan pane, crop 1700 480 2560 1340).
Check 9 status: items 1, 2, 3, 4 done; item 5 (weekly evolution since the ban) open.
Next, in order: (1) capture; read 24_ table and plan pane. With every row reading only
"N% of field" the "Why this high" column may now be mostly empty words: if so consider
dropping the share from it (it is the Meta % column) and leaving the cell blank when there
is nothing row-specific. (2) Check 9 item 5: weekly share since the ban -- for each deck
in the Prep Checklist, this week's share against the since-ban average, shown where it
moved 2+ points ("rising: 12.4 last 7 days") in the "Since ban" tooltip or cell; pure
helper on two standings lists (reuse share_shift) + test; loader thread. (3) Ask ChatGPT
(check 10) to look at the result of checks 8-9 as a whole: paste the six-line state and ask
what a player would still trip over in the first five minutes of using the Prep Checklist
and Event Optimizer -- wording, order of information, anything that reads as a contradiction.

**Pass 50 (shipped):** Prep Checklist Meta % shows "(paper X)" where paper and online differ
by 2+ points since the ban, tooltip with both and list counts (`ban_venue_shares`). The
Paper / Online scope already handles untyped events (`_ONLINE_SQL`, name contains MTGO).
Check 9 item 2 done. Pass 49's two changes seen on screen.
NOT yet seen in the app window: the "(paper X)" text in 24_.
Seen in 24_ and worth fixing: with no plans and no post-ban matches, "Why this high" says
the same thing on all eleven rows ("N% of field · no plan · no matches of yours since the
ban") -- eleven repeats of one fact. Say it once above the table ("No sideboard plans for
this deck and no matches of yours since the ban: ordered by field share") and keep per-row
text only for what differs between rows.
Next, in order: (1) capture; read 24_. (2) The repeated "Why" text above. (3) Check 9 item
3: per opposing archetype, sideboard card frequencies since the ban in the plan pane (what
`_varies_html` covers and what it leaves out; the pane already shows one current list).
(4) Check 9 item 5: weekly share since the ban per deck (rising / falling this week vs the
since-ban average) -- a column or a tooltip on "Since ban". (5) "Daily League - <name>"
untyped events count as paper today (name has no "MTGO"); small, note only.

**Pass 49 (shipped):** Event Optimizer gives no grade / top-cut chance while the evidence is
mostly pre-ban (`pre_ban_headline`); Prep Checklist order ignores pre-ban matchup numbers
(`_priority` / `_why` with row key "pre_ban", `_since_n`). Check 9 items 1 and 4 done.
Seen: Event Optimizer texts via an off-screen probe (C:\mtg-shots\_eo_probe.py <format>
"<archetype>" prints the header labels; reads only). NOT yet seen in the app window: 24_
(Prep Checklist order / dim Matchup WR / new "Why" text) and 25_ (Event Optimizer header).
NOTE for the owner's report: Standard is "not graded" as well -- 41 of 7,358 matches behind
Izzet Prowess are since the 2026-08-10 ban. The real-match feed (Melee) has almost nothing
recent in any format; that is the "matches behind" on the Dashboard chip.
**Check 9 item 2, numbers (read-only, 2026-12-30):** Modern events with an ISO date in
December 2026: 141 events, 1,274 lists, ALL with event_type empty (the scraper bug the owner
has not approved fixing). By event NAME (MTGO / League / Challenge / Preliminary / Showcase):
online 72 events, 894 lists -- Boros Energy 11.3, Eldrazi Tron 8.5, Izzet Affinity 7.2, Dimir
Midrange 6.7, Izzet Prowess 5.4, Ruby Storm 4.9, Amulet Titan 4.7, Azorius Chant 4.6;
everything else (paper, mostly small: "Liga", "Torneo", "Free entry Event") 69 events, 380
lists -- Boros Energy 9.7, Izzet Affinity 8.4, Eldrazi Tron 7.1, Rakdos Delirium 5.0, Domain
Zoo 4.7, Dimir Midrange 4.7, Izzet Prowess 4.5, Living End 4.2. So a paper / online split is
possible TODAY at read time from the event name, with no DB write and no scraper change
(a pure classifier in analysis/, e.g. `event_venue(name, event_type)` -> "online" / "paper",
using event_type when present). 380 paper lists is thin: show counts beside shares.
Also: 5,209 Modern events carry non-ISO dates (DD/MM/YY); a plain `date >= '2026-12-01'`
string filter matches thousands of them wrongly -- always go through the app's date
normalisation (as get_meta_standings does), never raw string compares in ad-hoc SQL.
Next, in order: (1) capture; read 24_ and 25_. (2) Check 9 item 2: build the read-time
paper / online split -- pure `event_venue` + test; then where a player sees it: Prep
Checklist "Meta %" tooltip or two small columns "Paper" / "Online" share since the ban with
list counts (worker thread; reuse get_meta_standings if it can filter by event ids, else a
dedicated query that uses the same date normalisation and archetype crosswalk). Look at how
the Dashboard "All events" scope combo filters (gui/tabs/dashboard.py `_scope`) -- it may
already split by event_type and silently lose every untyped (= every recent) event; if so
that is a real bug to fix with the same classifier. (3) Check 9 item 3: sideboard card
frequencies per opposing archetype in the Prep Checklist plan pane (`_varies_html`).
(4) Check 9 item 5: weekly since-ban share per deck (sparkline or "last week vs since ban").

**Pass 48 (shipped):** Dashboard chart subtitle says "<timeframe> is too short to chart:
showing 8 weeks". Pass 47's two changes seen on screen. Prep Checklist plan pane is fine.
NOT yet seen in the app window: the new subtitle (00_ Dashboard on Standard / 2 weeks).
**ChatGPT check 9 (2026-12-30), what is still missing or misleading, ranked:**
 1. Registration decision: a top-cut estimate resting on pre-ban results misleads whatever
    the disclaimer. Show candidate decks' current share, prep readiness and observed
    post-ban records WITHOUT ranking projected performance.
 2. Paper field: online popularity can differ from an RC field. Show post-ban PAPER shares,
    weekly trend, event counts and list counts apart from online.
 3. Sideboard prep: one representative opposing list hides variation. Show current main /
    side card frequencies, new tech and common configurations per archetype.
 4. Testing queue: historical bad matchups should not drive post-ban practice order.
    Rank by current field exposure, missing plans, too little own post-ban testing.
 5. Evolution: an aggregate since-ban share hides fast risers / fallers. Weekly shares and
    card adoption trends, separating sustained moves from one tournament.
Next, in order: (1) capture; read 00_ for the subtitle. (2) Check 9 item 1 -- Event
Optimizer: when `mostly_pre_ban(ban_evidence(...))`, do not print the top-cut percentage or
the letter grade at all; in their place say "Not estimated: N of M matches are since the
<date> ban" and keep the per-opponent table (already labelled history). Prep Checklist
register: same rule for "Win rate vs field" -- show share-with-data, readiness (plans /
gaps) and the since-ban record instead of a ranked percentage. grep tests for the top-cut
and grade strings first (tests/test_event_optimizer_*.py, test_wwr_range.py). (3) Check 9
item 4 -- Prep Checklist priority (`analysis.meta_scoring` / `_why`): when the matchup
evidence is mostly pre-ban, drop the matchup term from the ORDER (keep it as a dim column)
and add "no matches of your own since the ban" as a reason. (4) Check 9 item 2 -- paper vs
online split of since-ban shares: read-only look at what `events.event_type` / source can
tell apart among post-ban Modern events (the 4,949 untyped events are older; do NOT fix the
scraper) and report the numbers before building anything. (5) Check 9 item 3: the
opponent-list pane already has `_varies_html` (flex slots); check it shows sideboard card
frequencies too.

**Pass 47 (shipped):** legend beside the plot (all `_place_legend` charts); WIN RATE "none
since ban".
NOT yet seen in the app window: either change (39_X_CHARTS_modern_8w for the legend,
38_X_DASH_modern_8w WIN RATE row "Broodscale Combo" for the cell).
Next, in order: (1) capture; read 39_ and 38_, plus 02_/03_ if they are Charts sub-views
with a trend (dual-axis) chart: the legend column must not sit on the right-hand axis labels.
(2) ChatGPT check 9 (not done in pass 47): what a player preparing for a Modern RC five
weeks after a ban would still find missing or misleading; six-line state summary; record
the answer here. (3) Dashboard: timeframe "2 weeks" shows a chart subtitled with an 8-week
range (the short-window history fallback) -- the subtitle or a note should say the chart is
showing 8 weeks because 2 is too short to draw; look at `_short_window_history` in
gui/tabs/dashboard.py. (4) Prep Checklist capture step selects row 0 but the plan pane still
says "Pick a row" (seen in 23_): check whether selectRow fires the handler or the capture
needs a click.

**Pass 46 (shipped):** garbage collection moved to the GUI thread (`gui/main_thread_gc.py`,
installed by MainWindow; conftest does the same) -- the cause of the flaky test crash and the
likely cause of the app's no-traceback crashes. Evidence in the CHANGELOG entry. Pass 45's
screen changes seen.
Seen: a second capture run from the branch before merging -- 40/40 screens, nothing new in
_cap.err, table counts unchanged, screens populated.
Next, in order: (1) counts, capture, counts as usual. If the app ever misbehaves (memory,
stalls), the switch is the one `main_thread_gc.install()` line in MainWindow.__init__. (2) Any code that calls
gc.collect() or gc.enable() from a worker thread would undo the fix: none today (grep before
adding). Threads that are not DataLoadWorker (threading.Thread in scrapers / MTGA watcher /
UIState timers) are covered too, since automatic collection is off process-wide once the
window exists -- but `run_fill_from_prefs.py` and other non-GUI entry points never install
it and keep normal collection, which is correct there. (3) WIN RATE panel "Change" cell:
"none since ban" on a straddling window (carried over). (4) Charts tab: tall empty band
above the title (legend outside the axes), seen in 39_. (5) Scratch diagnostics kept in
C:\mtg-shots: _gcplug.py (logs off-main-thread collections; `-p _gcplug` on the command
line with PYTHONPATH=C:\mtg-shots), _qtflush.py.

**Pass 45 (shipped):** Dashboard POPULAR "none since ban"; ban marker label inside the plot;
pass-44 chart fix seen on screen (Dashboard and Charts tab). Capture now 40 screens
(39_X_CHARTS_modern_8w is the new last one).
NOT yet seen in the app window: "none since ban" cell, the moved marker label (38_ and 39_).
Next, in order: (1) capture; read 38_X_DASH_modern_8w (Broodscale Combo row in POPULAR must
read "none since ban"; marker label vertical inside the plot) and 39_X_CHARTS_modern_8w.
(2) FLAKY CRASH: tests/test_gauntlet.py::test_tab_is_before_hypotheses_in_tournament_prep,
access violation ~1 in 4 after other Qt tests, also on main before pass 45. The test builds
TournamentPrepTab, calls cleanup(), deleteLater(), processEvents(). Suspects, in order:
`worker_utils.stop_worker` calls QThread.terminate() after 2 s (killing a thread inside
sqlite is undefined behaviour -- the same call runs at app exit); Gauntlet's cleanup uses
cancel_worker (parks the thread, widget deleted under it); EventOptimizer's
QTimer.singleShot(300, ...) firing on a deleted tab. Reproduce with
`python -X faulthandler -m pytest -v -k "chart or dashboard or prep or share or field"`
run 6 times; fix the cause, not the test. If terminate() is the cause it is an app-exit
crash risk too. (3) WIN RATE panel on a straddling window: same "none since ban" treatment
for the Change cell (it has prior_map too) -- only if (1) looks right. (4) Charts tab has a
tall empty band above the title (legend sits outside the axes): look at 39_.

**Pass 44 (shipped):** Dashboard chart event markers on the date axis (the chart collapsed
on any window containing a ban, since pass 36 added the dates); Prep Checklist "Your WR"
since-ban tooltip; chip "pre-ban window" seen on screen. LESSON: adding data that switches on
a dormant code path (event markers had never been in range) needs the screen checked in the
same pass.
NOT yet seen: the fixed chart (capture's extra shot 38_X_DASH_modern_8w shows it), the Your
WR tooltip (tooltips do not show in captures).
Next, in order: (1) capture, read 38_X_DASH_modern_8w FIRST (chart must show ~8 weekly points
with a "B&R Nov26" line near the right third) and 00_; also look at the Dashboard's Modern /
8-week panels there: WIN RATE panel "Vs Dimir Midrange" column and "Broodscale Combo 5.5%"
in POPULAR with Change -11.8% -- the 8-week window straddles the ban, the chip says so, but
the POPULAR table could mark decks with no lists since the ban ("gone since ban") using
`ban_share_shift` (decks in `before` only: extend `share_shift` or compute the set in the
dashboard worker). (2) Charts tab (category axis) with a ban in range: check 01_/02_ CHARTS
shots for the marker position after switching Charts to Modern / 8 weeks (extend the capture
the same way, restoring combos). (3) EV vs Field async (needs a test rewrite): low priority.

**Pass 43 (shipped):** Brawl removal recorded; `set_analysis.py` workers no longer deleted on
signals emitted inside run() (`_retire`); Prep Checklist "new: no results yet"; My Deck vs
Field "Since ban" column (seen on screen). The pass-42 capture crash itself is unexplained
(not reproduced in two later captures).
Next, in order: (1) Dashboard POPULAR panel: its "Change" column compares the selected
timeframe with the one before; add the ban-aware reading -- when the format has a ban in the
last 90 days show the Since-ban delta there too (or relabel), and capture the Dashboard on
Modern / 8 weeks to see the "pre-ban window" chip (extend the capture script: set the
dashboard's format combo to modern and timeframe to "8 weeks" before the first grab, restore
nothing -- it is the capture's own preferences file in the worktree, check that
`data/preferences.json` under C:\mtg-ui is what it writes, not the live clone's).
(2) ChatGPT check 8 point 2, "my own post-ban record vs current decks": the Prep Checklist's
"Your WR" column is all-dates; add the since-ban record in its tooltip or as "3-1 since ban".
(3) EV vs Field computes on the UI thread (compute_deck_ev plus the ban lookup): measure it;
if over ~300 ms move it to a worker.

**Pass 41 (shipped):** incident recorded; capture verified write-free; Prep Checklist deck
comparison marked "(pre-ban results)", uncoloured, no auto-pick, "since the ban: W-L" in Your
record. Seen on screen: Event Optimizer amber note + dim top-cut line. NOT yet seen: pass
41's Prep Checklist header and record split; Dashboard "pre-ban window" chip.
Next, in order (ChatGPT check 8 direction, below): (b) post-ban scouting -- per deck in the
current field: share since the ban vs share in the 4 weeks before it (rising / falling / new
since the ban); reuse `analysis.meta_change` with the ban date as the split; put it where a
player preparing looks first (Prep Checklist, a "Since the ban" column beside Meta %, or the
Dashboard Meta Shift button with a "since the ban" preset). (c) Prep Checklist "Flex slots"
block: floor its 8-week window at the ban date. (e) capture PREP_CHEC and 00_.

**Pass 40 (shipped):** `recent_meta_standings` floors its window at the newest ban; Event
Optimizer top-cut line demoted when its evidence is pre-ban. Seen on screen: EV vs Field
amber line. NOT yet seen: the demoted top-cut line, Dashboard "pre-ban window" chip.
**ChatGPT check 8 (12/29 late): post-ban prep, its priorities.** SHOW: 1. current field from
post-ban decklists -- popularity, emerging decks, representative lists, changes in card
choices; 2. my own post-ban record vs current decks, prep gaps, sideboard readiness;
3. historical matchup numbers for ban-unaffected pairings, labelled historical. STOP /
DEMOTE: registration rankings and top-cut estimates (7 post-ban matches cannot support them);
historical verdicts as recommendations; obsolete decks in field calculations. "I'd rather
have an excellent scouting and preparation tool than an unreliable prediction engine."
Next, in order (this is the direction for the next several passes):
 (a) Prep Checklist register ("Your decks vs this field", win rate +/- range): when the
     format's evidence is mostly pre-ban, retitle the column "Win rate vs field (pre-ban
     results)" and dim it; same for the Dashboard "Best Deck" button's output if it ranks.
 (b) A post-ban scouting view on the Prep Checklist right pane or Dashboard: for the current
     field (already floored at the ban) show per deck: share now vs share in the 4 weeks
     before the ban (rising / falling / new since the ban), and "new since the ban" decks.
     `analysis.meta_change` already compares two periods -- reuse it with the ban date as the
     split instead of writing a new comparison.
 (c) Card-choice changes since the ban for the selected opponent: the Prep Checklist's
     "Flex slots" block uses the last 8 weeks -- floor it at the ban date too, and show
     cards whose inclusion moved most since the ban (analysis.card_adoption).
 (d) "Your record" on the Prep Checklist / My Deck vs Field: split the personal match log at
     the ban date ("since the ban: 3-1") -- db.match_log has dates.
 (e) capture: the Event Optimizer (25_) and a Modern / 8-week Dashboard for the chip.
SEEN IN THE CAPTURE: My Decks now lists 15 saved decks (13 earlier tonight): "Dimir Midrange"
(standard) and "Boros Aggro" (standard, 94 cards, flagged) appeared. Auto-import from the
Arena log runs in any running copy of the app, including the capture's; nothing in this
work writes decks. Tell the owner; the 94-card list looks like a mis-read.

**Pass 39 (shipped):** pass 38 seen working (current-field filter: 50 shown, 144 hidden);
grid low-count cells and Overall column seen; Dashboard chip "pre-ban window"; Placed Higher
dim; recommendation text with match count. Everything through pass 38 is now seen on screen.
NOT yet seen: pass 39's Dashboard chip (needs a timeframe that straddles a ban: the capture's
default is Standard / 2 weeks, so drive it with Modern / 8 weeks or check by test), the dim
Placed Higher, EV vs Field amber line.
Next, in order: ChatGPT check 8 ("RC Prep Tool Review" chat only): the ban finding (7 of
7,612 post-ban matches for Boros Energy; 263 Modern matches since 11/07), the amber lines,
the current-field filter -- ask what a Modern RC player preparing in the first weeks after a
ban most needs that the data can still support (ideas to test with it: weight recent
decklists over old results; show which of my deck's cards / the field's cards the ban
touched; "new since the ban" decks in the field with no matchup history; my own match log
vs the post-ban field); then act on its top point. Also: capture 14_, 00_ and a Modern /
8-week Dashboard (extend C:\mtg-shots\_capture_ui.py to set the dashboard format and
timeframe before grabbing, if that is cheap); Dashboard "Vs" column mostly dashes for
Standard; Head-to-Head (Archetype vs Archetype) placings headline colours.

**Pass 38 (shipped):** My Deck vs Field "In field" column + "Current field only" (default on);
2026 ban list confirmed complete (Feb 9 and Oct 12: no changes). Seen on screen: all of pass
37. NOT yet seen: pass 38 (the new column, checkbox, hidden count -- CHECK FIRST that the
table still fills and sorts; it is the riskiest change of the evening), pass 36's low-count
grey grid cells, pass 35's grid Overall column.
Next, in order: capture and read 21_ FIRST, then 03_, 14_, 00_; Dashboard: when the selected
timeframe starts before the format's newest ban, one dim line near the "fresh" chip ("Window
starts before the <date> ban") -- grep tests/test_dashboard*.py for layout pins first; Prep
Checklist rows come from the 4-week field already (good) but its matchup cells are all-dates:
nothing more to do beyond the amber line; `format_events.json` 2026 set releases (chart
markers only, low value); Head-to-Head "Placed Higher" colours (dim them: Match WR and
Verdict now carry the reading); Dashboard "Vs" column mostly dashes for Standard; Event
Optimizer "Don't over-board vs X - already favored" text still says "favored at 54% WR"
without the match count.

**Pass 37 (shipped):** `ban_evidence_text` line (amber) on Prep Checklist and EV vs Field;
Event Optimizer note amber + "field window starts before that ban"; My Deck vs Field "Verdict"
column. Seen on screen: pass 36's Event Optimizer ban line. NOT yet seen: pass 37, pass 36's
low-count grey grid cells, pass 35's grid Overall column and Prep "likely bad matchup".
Broodscale Combo: gone from the 4-week Modern field, still 5th in an 8-week window.
Next, in order: capture and read PREP_CHEC, 14_, 21_, 03_, 00_; the real fix for pre-ban
evidence is a choice the owner should see, not just a warning: offer "since the ban only"
numbers where there are enough (there are not yet: 263 Modern matches since 11/07) -- so for
now (i) My Deck vs Field and the Prep Checklist should mark opponents that are absent from
the last-4-weeks field ("not in the current field") so dead decks like Broodscale Combo stop
taking prep attention; (ii) Dashboard default timeframes that straddle a ban get the same
one-line note; (iii) `format_events.json`: Feb 9 and Oct 12 2026 B&R pages + 2026 set
releases via WebFetch of the official pages; Head-to-Head "Placed Higher" colours; Dashboard
"Vs" column mostly dashes for Standard.
OWNER SHOULD KNOW (also said in chat): Modern match collection has slowed to 73 matches in
December, so post-ban matchup evidence will stay thin until the match scraper (off limits)
is looked at or events resume.

**Pass 36 (shipped):** 2026 ban dates in `format_events.json` (official pages only);
`newest_ban`; Event Optimizer note says how many of the matches behind its numbers were played
since the newest ban; grid grey rule at every count. Seen on screen: My Deck vs Field status
line. NOT yet seen: pass 36 (ban line, low-count grey cells), pass 35 (grid Overall column,
Prep Checklist "likely bad matchup"), EV vs Field 20-match lists.
THE FINDING THAT MATTERS: Modern had a ban on 2026-11-30 (Basking Broodscale, Malevolent
Rumble). Of the 7,612 matches behind Boros Energy's Event Optimizer numbers, 7 were played
since. Every Modern matchup number in the app (Prep Checklist, EV vs Field, My Deck vs Field,
Dashboard "Vs") is pre-ban evidence, and "Broodscale Combo" is still listed as an opponent.
Next, in order: (a) the same ban line on the Prep Checklist and EV vs Field (they pool all
dates through `prep_checklist.matchup_table`): one shared helper that returns "N of M since
<date>" for a deck in a format, shown once per screen; (b) field lists (Event Optimizer
auto-fill, Prep Checklist, Dashboard) come from recent decklists, so check whether Broodscale
Combo still appears in the last-4-weeks field -- if a deck vanished after the ban, say so
rather than list it; (c) My Deck vs Field: with all-dates data "0 close, 177 unclear" is not
useful -- add a Verdict column (word per row) and drop the count of unclear from the status
line; (d) capture and read 25_, 03_, PREP_CHEC, 14_; (e) Feb 9 and Oct 12 2026 B&R pages and
2026 set releases for `format_events.json` (WebFetch the official pages; add only what they
state); Head-to-Head "Placed Higher" colours; Dashboard "Vs" column mostly dashes for Standard.

**Pass 35 (shipped):** grid OVERALL column grey by the same rule; Prep Checklist "bad matchup"
only when established, else "likely bad matchup". Seen on screen: pass 34's grey cells and
legend. NOT yet seen: pass 35, plus pass 34's My Deck vs Field status line and EV vs Field
20-match lists.
FOUND, top of the queue: in the grid, cells under 20 matches keep a colour tint ("80% (10)"
green, "20% (10)" red) while a 35-match cell whose range includes 50% is grey -- the
ten-match cell looks surer. Fix: apply the range rule at every count above 0 (grey unless the
range clears 50%; 91% (11) and 9% (11) still clear it and keep the faded tint). This means
`theme.matchup_cell_neutral` drops its `n >= LOW_N_THRESHOLD` condition, and
tests/test_heatmap_low_n_tint.py must be reworked with care: its fixture pairs the SAME 55%
at N=1 and N=500 to prove the alpha ramp; under the new rule 55% at N=1 is grey. Use a win
rate that clears 50% at a small count for the pair (100% at N=6 has a low end of 61%; 100% at
N=500 is opaque) and update the constants that mention 0.55 in the cell tests only -- the
pure `winrate_bg_n` tests stay as they are. Run the three heatmap test files.
`format_events.json` (repo root, chart markers) is stale: newest entry 2026-02-13; Modern has
one ban entry (2024-08-26). To date the Event Optimizer's "all dates" numbers it needs the
2026 ban and release dates -- look them up from Wizards' announcements (web search, cite the
pages in the commit), add them, then show on the all-dates line how many matches predate the
newest ban for the format. It is repo data for chart markers, not a hot zone.
Then: capture and read 21_, 14_, 24_ (Prep Checklist), 03_; legend percent bands are pinned
verbatim by test_heatmap_header_elide.py and left alone; Head-to-Head "Placed Higher"
colours; Dashboard "Vs" column mostly dashes for Standard.

**Pass 34 (shipped):** Matchup Data grid: grey cell when 20+ matches and the range includes
50% (`theme.matchup_cell_bg`), legend entry; EV vs Field best / worst need 20 matches; My Deck
vs Field status by `matchup_verdict`. Seen on screen: all of pass 33. NOT yet seen: pass 34
(the grey cells, the legend, the new status line).
Next, in order: capture and read 03_ (Matchup Data -- is grey distinguishable from the "even"
slate and from empty cells? is the legend one line?), 21_, 14_; the grid's OVERALL column is
still coloured by the middle number (it has a total match count: use the same rule); the
grid's old legend bands ("55-59% (Favored)", "45-54% (Even)") now disagree with the grey
rule -- reword the legend to "green / red = supported by the matches"; Event Optimizer
"historical read" (ChatGPT check 7 point 2): find whether the app has a ban / set-release
date list (dashboard "Show Events" markers) and, if so, say on the all-dates line how many
of the matches predate the newest such date; Head-to-Head "Placed Higher" colours;
Dashboard "Vs" column mostly dashes for Standard; Prep Checklist "READY" column says GAP
"bad matchup" for 47% (269) -- should use `matchup_verdict` too.

**Pass 33 (shipped):** Event Optimizer: "Match WR" / "With SB (est.)" headers, "Close" vs
"Unclear" (`matchup_verdict`), no letter when the range includes 50%, top-cut assumptions in a
tooltip. Seen on screen: all of pass 32. NOT yet seen: pass 33 itself.
**ChatGPT check 7 (12/29 late), what a Modern RC player would still distrust, its order:**
1. game-one vs match win rate feeding a Bo3 top-8 number -- ANSWERED: the numbers are match
   results; the header was wrong and is renamed. 2. 11 of 12 matchups on all-dates results =
   a historical read, not a current forecast -- OPEN (see below). 3. top-8 range needs stated
   assumptions -- tooltip added; the model itself (no IDs, no pairing by record) is unchanged.
4. "Close" is not the same as "not enough evidence" -- fixed ("Unclear"). 5. the letter B
   contradicts "No clear edge" -- letter hidden in that case.
   Matchup Data grid: go neutral (grey, number still shown) when the range includes 50%; green
   / red only when supported; dash for no data. The paler low-count tint is not enough.
Next, in order: capture and read 25_ (Event Optimizer), 03_ (Matchup Data), 21_, 24_, 00_;
Matchup Data grid: add the neutral state WITHOUT changing `winrate_fg` / `winrate_bg` (pinned
by tests/test_heatmap_low_n_tint.py) -- read gui/tabs/heatmap_tab.py and that test first, the
grid has merged sources (real / scraped / paste) and not every cell has a match count; Event
Optimizer "historical read": show on the all-dates line the date span or share of matches
older than the last ban (needs a ban / release date list -- check gui chart "Show Events"
data for one before inventing it); EV vs Field top lists include 12-match pairings in red
("Azorius Chant: 33% over 12 matches") -- require 20 matches or dim; My Deck vs Field status
wording "close or too few" -> use `matchup_verdict` counts; Head-to-Head "Placed Higher"
colours; Dashboard "Vs" column mostly dashes for Standard.

**Pass 32 (shipped):** `theme.edge_fg(wr, n)` -- one colour rule (range vs 50%) on Dashboard
"Vs mine", Prep Checklist cells and register, EV vs Field win rates, Event Optimizer detail;
mirror verdict "Mirror"; EV vs Field top matchups in plain words. Seen on screen: all of pass
31 (Verdict column, "all dates" line, Calibration hint). Puzzles card art is by design
(background download). NOT yet seen: pass 32 itself (Dashboard "Vs mine" colours, Prep
Checklist colours, EV vs Field plain-words lists and full "Post-board need" header, new My
Deck vs Field status line).
Next, in order: capture and read 00_, 24_ (Prep Checklist), 14_, 21_, 05_ (Matchup Data);
ask ChatGPT ("RC Prep Tool Review") once: describe Event Optimizer + My Deck vs Field + Prep
Checklist as they now read and ask what a Modern RC player would still distrust; Matchup Data
grid still colours by the middle number (`winrate_fg` / `winrate_bg`, pinned by tests) --
decide with ChatGPT whether a low-n tint is enough there; Event Optimizer G2/G3 WR% column is
a model output coloured green at 54% -- dim it or mark it "est."; Head-to-Head placings table
(search.py ~1052) still colours "Placed Higher" by 52/48; Dashboard "Vs" column mostly dashes
for Standard.

**Pass 31 (shipped):** My Deck vs Field 5.6 s -> 0.5 s (one read of the format's appearances,
output identical row for row); `matchup_edge` = "Favored" only when the range clears 50%, used
by Event Optimizer colours / Verdict and My Deck vs Field colours / status line; EV vs Field
last column sized to its header. Seen on screen: My Deck vs Field loaded, EV vs Field
headline, Puzzles "All time:". NOT yet seen: this pass's Verdict column ("Close" / "No data"),
the Event Optimizer "all dates" line, the new My Deck vs Field status line, EV vs Field
"Post-board need" header in full, Calibration hint.
Next, in order: capture and read 25_, 21_, 14_, 07_, 00_; Puzzles: the board shows empty card
frames with names only (no card art in the capture) -- check whether images load for a user
or never do; EV vs Field "Top favorable matchups" lists +7.9pp style numbers with "contrib
2.61pp" -- say it in words (win rate vs them, share of field); Prep Checklist matchup cell
colours should use `matchup_edge` too (one rule on every screen: grep for `>= 0.52` /
`winrate_fg` in gui/); Dashboard "Vs" column mostly dashes for Standard.

**Pass 30 (shipped):** My Deck vs Field 12 s -> 5.6 s (skip opponents that cannot reach the
shared-event floor); Event Optimizer: "Don't over-board" only when clearly ahead, a visible
"all dates" line under the table, deck-strength tooltip. Seen on screen: final pass-29 headline
(+/-7, dim letter, "No clear edge", 12 rows). WITHDRAWN: the DD/MM/YY Standard rows are
inferred bracket rows, excluded by default and normalised by the query -- not an owner
question after all. NOT yet seen: My Deck vs Field loaded (the capture now waits 9 s there),
the "all dates" line, Puzzles "All time:", EV vs Field "Post-board need", Calibration hint.
Next, in order: capture and read 21_, 25_, 35_, 14_, 07_; My Deck vs Field is still 5.6 s --
one query for all opponents' appearances instead of one each (the per-row MAX(placement)
subquery in `_fetch_appearances` is the cost), keep `tests/test_exact_archetype_match.py`
green; Event Optimizer "Favored" verdict / green at 52% from 1,157 matches should follow the
same clearly-ahead rule as the recommendations; Prep Checklist and Event Optimizer: lower the
20-match floor inside a short window, or keep all-dates and say so (now said); Dashboard "Vs"
column mostly dashes for Standard.

**Pass 29 (shipped):** Event Optimizer headline carries a range ("52.7% +/-7"), says "No clear
edge" and dims the letter when the range includes 50%, top-cut chance is a low-high, the table
shows all rows, tooltips on the letter / win-rate line / Guides. Seen on screen: layout of the
new headline (before the field-cover change, so it read +/-2), Predictions old-scores note.
NOT yet seen: the final +/-7 headline with the dim letter, My Deck vs Field (captured while
still loading), Puzzles "All time:", EV vs Field "Post-board need", Calibration hint.
CORRECTION to pass 28's note: Modern is not at zero recent matches -- 263 since 11/07, newest
12/20 -- but no pairing has 20, so the 8-week table is empty. Monthly volume: Sep 12,804,
Oct 11,645, Nov 388, Dec 73. Whether that is the scraper or just few Modern events on Melee
is not known; scrapers are off limits. Standard `matches`: 10,266 rows dated DD/MM/YY sort
after every ISO date in a text comparison (owner question, data write).
Next, in order: capture and read Event Optimizer (25_), My Deck vs Field (21_ -- make the
capture wait for the load), Puzzles (35_), EV vs Field (14_), Calibration (07_); Event
Optimizer: the "Sideboard recommendations" box says "Don't over-board vs X -- already favored
at 54%" for a 54% (+/-4) matchup -- soften or drop under 55%; "deck strength: 48.5% est. MWP"
sits beside a 52.7% headline with no explanation -- tooltip or remove; the Prep Checklist and
the Event Optimizer should lower the 20-match floor inside a short window or say "all dates"
on screen, not only in the tooltip; Dashboard "Vs" column mostly dashes for Standard.
- Method: `python C:\mtg-shots\_capture_ui.py` (real window, 2560px, writes PNGs to `C:\mtg-shots\auto`; offscreen Qt clamps to 800px and is useless), then read each PNG as a player.
- Done 12/29: centered win rates, Dashboard column/width/role fixes, Matchup Data sample sizes + mirrored cells + low-N dimming, Prep Checklist auto-selects a deck.
- Done 12/29 pass 2: My Decks size check, color dots from cards, onboarding banner hidden for existing users, Predictions wording, Head-to-Head autocomplete.
- Done 12/29 pass 5: Dashboard Win% ranges, Matchup Data source line, Prep Checklist practice order, Gauntlet auto-build, Scout targets from the current field. Seen on screen (2nd capture): passes 3-4 look right. NOT yet seen on screen: pass 5.
- Done 12/29 pass 6: items (a) (b) (e) (f), the tooltip half of (c), Scout re-run, Dashboard short-window chart. Seen on screen (3rd capture): pass 5 looks right. NOT yet seen: the pass 6 fixes made after that capture (Event Optimizer boxes, prep order with thin samples, Dashboard 8-week chart, Scout re-run).
- Done 12/29 pass 7: safe-to-draw fix, opposing list on the Prep Checklist, 50% coverage bar, Event Optimizer deck + match counts, Dashboard order, thin matchup rows, Test Hand height. All 38 screens have now been read at least once.
- Done 12/29 pass 8: review item (D) -- breaker assumptions, range on the register table, no auto-jump on overlapping ranges, shrinkage instead of the 20-match cutoff, unfinished plans not READY; Event Optimizer 8-week matchup window (part of B). NOT yet seen on screen: the register range after the last change (unknown share as one block), "plan unfinished".
- Done 12/29 pass 9: "Vs my deck" on the Dashboard, own record and wider range on the deck comparison. NOT yet seen: the widened range (expect about +/-6) and that the checklist then stays on the default deck.
- Done 12/29 pass 10: Paper / Online / All switch (app-wide scope); prior check (10/20/40 same top five, keep 20).
- DATA GAP found, scraper side (hot zone, ask first): events scraped since mid-2026 have event_type NULL (4,949 events). `_estimate_record` keys on event_type (mtgo_league = 5-0 lists), so recent league decks are estimated as ordinary events; and paper/online has to be guessed from the event name. Fix = set event_type at scrape time and backfill from the name, with a DB backup and a dry run.
- Done 12/29 pass 11: scope on deck_ev / Prep / Event Optimizer field, Vs-deck picker, "Varies between lists", header tooltips. All seen on screen (C:\mtg-shots\_capture_paper.py takes the two Paper shots in 40 s and restores the switch).
- Done 12/29 pass 12: Recent Top Finishes scoped, 8-week fallback for the win-rate panel, variations limited to 8 weeks.
- Done 12/29 pass 13: pooled-matchup labels, raw record in Vs tooltips, flex-slot wording, Match Log canonical names, My Decks default. NOT seen on screen.
- Tom's 4th check, still open: (i) untyped events should be Paper / Online / UNKNOWN, with unknown left out of paper-only numbers -- needs the scraper-side event_type fix (DATA GAP below) to be worth doing; (ii) matchup win rates split by paper/online -- the real-results table is Melee (paper) and the MTGDecks table is pooled, so say which source each number is from on the Prep Checklist cell; (iii) the 8-week fallback should key on match counts and must not cross a ban or set release -- there is no ban/release calendar in the app yet (data/ needs one small dated list); (iv) flex slots: show main and side frequency separately for cards that appear in both.
- Done 12/29 pass 14: capture read (passes 12-13 fine; My Decks default fixed properly), Prep Checklist matchup cells marked by source, Card Browser opens on the format's most played cards, Dashboard record card says format and window. Pass 14 NOT seen on screen.
- Seen in that capture, not fixed: Match Log matchup spread lists 59 opponents all tagged 'small sample' in no useful order (sort by matches, fold the 1-match rows); its deck picker reads '5C Humans (99)'; Dashboard says 'Mono Red Aggro' where Matchup Data says 'Mono-Red Aggro' (the decks / matches label gap, crosswalk exists for Modern only).
- Done 12/29 pass 15: Match Log spread folds 1-match opponents; Matchup Data says it is not split by paper/online; Standard label gap measured (docs/reports/2026-12-29-standard-label-gap.md, no crosswalk pairs added -- owner to confirm the named candidates); Card Browser results table fixed (it never showed more than one row). Seen on screen: pass 14 My Decks default and Prep stars. NOT seen: Card Browser list, Match Log fold.
- Seen, not fixed: every Modern matchup cell on the Prep Checklist is starred (all from real results), so the star says little there -- consider marking the MTGDecks ones instead; 'bad matchup' is said of 40% off 5 matches; saved deck 'Dimir Midrange (auto-imported 2026-12-25)' is tagged modern but is a Standard list (Kaito, Floodpits Drowner, Gloomlake Verge) -- the MTGA auto-import picked the wrong format, which puts a Standard deck in the Modern deck comparison.
- Done 12/29 pass 16: Match Log header counts the listed matches (was one deck's 99 of 534); Prep cells mark MTGDecks numbers with 'est.'; Card Browser list and Match Log fold seen on screen. NOT seen: header fix, 'est.'.
- ARENA FORMAT BUG (hot zone, owner decision, nothing changed): `scrapers/mtga_log_parser.save_matches_to_db(matches, format_name)` files every match -- and any deck `analysis/auto_save_deck.find_or_create_deck` creates -- under the format the CALLER passes: the Match Log 'Sync MTGA' button passes the tab's Format filter, `scripts/run_fill_from_prefs.py` loops over the preference formats (the first one wins, later ones are skipped as duplicates), `gui/main_window.py` passes 'standard'. Arena has no Modern, so 'Dimir Midrange (auto-imported 2026-12-25)' tagged modern is a Standard list that now sits in the Modern deck comparison. Fix: derive the format per match from `m['event_name']` (Traditional_Ladder / Ladder / *Standard* -> standard, *Explorer* -> pioneer, *Historic* -> historic, *Alchemy*, *Timeless*; drafts -> limited) inside save_matches_to_db and ignore the caller's value for Arena rows; then re-tag existing mtga_log rows and auto-imported decks (72 rows, backup + dry run). The owner can re-tag that one deck by hand in My Decks meanwhile.
- Done 12/29 pass 17: Deck Search and Head-to-Head open on data; resolver 'Attach all N from this event' (event + format + date); My Decks 'format?' on Arena imports filed as Modern; wording from Tom's 5th check. Seen: Match Log header 534 / 260-274. NOT seen: everything else in pass 17.
- Tom's 5th check, still open: in the Match Log spread a 0% bar from three losses looks like evidence -- under 5 matches show the record only, no bar and no percentage.
- Done 12/29 pass 18: Head-to-Head headline says placings not win rate; Match Log spread shows the record only under 5 matches; Settings wording. Seen: Deck Search and Head-to-Head open on data. NOT seen: pass 18, and from pass 17 My Decks 'format?', Prep '(MTGDecks)', the resolver button.
- Seen in Settings, not changed: the archetype line is all amber warnings (Standard ~1276, Modern ~1003 labels without a definition); Pioneer has 1 named deck. That is the label work in docs/reports, not a player task -- consider moving the line out of Settings or dimming it.
- Done 12/29 pass 19: Head-to-Head leads with the real match record + range; Gauntlet archetype names no longer cut; Event Hub zip hint; Settings archetype line dimmed. NOT seen on screen: pass 19, pass 18's Match Log spread, pass 17's My Decks 'format?' and Prep '(MTGDecks)'.
- Seen, not fixed: Gauntlet 'Representative list' shows a player name with broken characters ('Iv?n ?lvarez') -- stored that way by the scraper (encoding at scrape time, hot zone: report only). Scout says '0 with known handles' -- data/player_handles.json is empty or missing; the handle discovery script exists (scrapers/player_handles.py) but nothing runs it.
- Done 12/29 pass 20 (verify + day note, full suite 1884 green) and pass 21 (EV vs Field headline with range, cut-off line fixed, Meta Share title). Pass 21 NOT seen on screen.
- The owner asked at 19:22 why the loop stopped: it must not stop. Always schedule the next pass; hot zones still need his explicit yes.
- Done 12/29 pass 22: Predictions Overall card is the sum of the others and the cards say 'N of M right'. Simulate / Calibration could not be judged: the capture worktree has no mtg-sim beside it. To see them, start the capture with the MTG_SIM_PATH environment variable pointing at the sim clone next to the live clone (read-only use).
- Seen, not fixed: Puzzles header reads 'Today 0/10' next to 'Session: 6 right' -- check whether the session count carries over from an earlier day; Predictions has two blocks of 'not yet scored' rows for target weeks 2026-12-28 and 2027-01-04 while the newest scored week is 2026-08-24 -- the Validate button exists, check offscreen (read-only, in a copy of the DB) why nothing between August and December was scored.
- Done 12/29 pass 23: Charts widen short windows to 8 weeks; EV vs Field column header in plain words; Calibration empty-grid hint. Seen: Predictions cards, Simulate with the sim present. NOT seen: pass 23, and pass 21's EV vs Field headline + Meta Share title.
- Done 12/29 pass 24: EV column header shortened (it was cut off), Puzzles 'All time' label; Predictions scoring checked and is working as designed (weeks not ended; none generated Aug-Dec). Seen: EV vs Field headline + full subline. NOT seen: pass 24, pass 23's Charts widening and Calibration hint, pass 21's Meta Share title.
- Seen, not fixed: Match History shows '0% WR' in red off one match per opponent (apply the under-5-matches rule: record only); nothing generates predictions on a schedule, so the Predictions screen has a four-month hole -- the Generate button exists; whether the daily job should call generate_predictions is an owner decision (it writes to the DB).
- Done 12/29 pass 25: My Deck vs Field opens on the default deck; Match History record-only under 5 matches; wording from Tom's 6th check. Seen: Charts widening, Meta Share title. NOT seen: pass 25, pass 24 (EV column 'Post-board need', Puzzles 'All time'), pass 23 Calibration hint.
- Tom's 6th check, still open: Head-to-Head should offer a window (since the last ban / last 8 weeks) for the match record once a ban/release date list exists; Predictions needs a baseline ('always say the top 5 stay' would score X); the bulk tagger cannot separate two same-name events on one day (rare; the confirm shows the count).
- Done 12/29 pass 26: Predictions note under the cards; evening block in TODAY IN PLAIN WORDS. Predictions baseline NOT built: the scored rows cannot support one. 14 of the 24 scored 'stays top 5' calls (weeks 2026-03-30, 05-04, 08-24, all scored on 2026-12-19) name a deck with no lists at all in the target week ('4/5C Aggro', 'Sultai', 'Jeskai', 'Landfall', 'Momo-White' ...): they were predicted from the unreliable labels of that time and scored after the label repair, so the 12% / 28% figures measure label churn. Owner decision: clear those old rows (a DB write) or leave them under the new note.
- Done 12/29 pass 27: My Deck vs Field has Match WR + Matches first, sorted by matches, 'Reads As' hidden; seen on screen (before the hide).
- WALK AS A MODERN RC PLAYER (capture of pass 27), not fixed yet:
  1. EVENT OPTIMIZER vs PREP CHECKLIST DISAGREE. Event Optimizer, Boros Energy, Modern RCQ: grade D, 'Weighted win rate vs field 49.2%', every G1 WR shown as '~50%' (the tilde is the strength-ratio estimate). Prep Checklist for the same deck: 53% +/-6 from real results (416 matches vs Dimir Midrange alone). Likely cause: `analysis.tournament.rcq_equity` asks `get_real_matchup_winrates` inside the tab's window (2 weeks, widened to 8) with a minimum match count, finds too little, and falls back to the estimate; the Prep Checklist pools all dates. Fix to try: when the windowed real lookup has nothing for a pair, use the all-dates pooled table (`prep_checklist.matchup_table`) before the estimate, and mark the source per row (window / all dates / estimate). Then the two screens agree.
  2. Event Optimizer grade letter 'D' next to twelve 'Even' verdicts reads as a contradiction; the letter needs its rule on screen.
  3. Event Optimizer 'Guides' column shows arrows and numbers ('up 28 down 8') with no header help.
  4. Event Optimizer 'Estimated top-8 probability: 10.2%' has no range and rests on the 49.2% above.
  5. Dashboard 'Vs Boros Convoke' column is dashes for five of six Standard decks (no matchup data): say 'no data' once in the header tooltip instead of a column of dashes, or hide the column when under half the rows have a number.
  6. Dashboard 'Prep' number (79, 68, 51...) has no unit or tooltip visible; 'Tier A' for every deck says nothing when no deck is separable from 50%.
- Done 12/29 pass 28: item 1 fixed -- Event Optimizer uses all-dates real results when its window has none; it now agrees with the Prep Checklist (52.7 vs 53, 50.5 vs 48, 47.0 vs 47).
- FOUND: Modern has no real match results at all in the last 8 weeks (the Dashboard badge says 'matches behind'). The match scraper (Melee) is either not running or finding nothing; scrapers are a hot zone -- report to the owner, read-only look at the pipeline log allowed.
- Next, in order: Event Optimizer grade letter must respect the range (47.0% is 'F: consider a different deck' by 0.01 while the Prep Checklist says 47 +/-6): show the range beside the weighted win rate (reuse the per-row match counts) and soften the label when the range reaches 50%; tooltips for the grade rule and the 'Guides' column; 'Estimated top-8 probability' gets a low-high from the same range; Dashboard 'Prep' and 'Tier' tooltips; read-only: when was the newest row in `matches` per format, and what does the pipeline log say about the Melee step.
- Tom's 2nd review (same chat), still open, in his order: (A) Dashboard middle panel as one table sorted by popularity: share, share change, win rate with range, matches observed, matchup vs MY selected deck; (B) different default windows per number -- share 2 weeks, trend 4, archetype and matchup win rates 8 -- and never across a ban or set release without marking it; (C) paper vs online separation (events.event_type already tells mtgo_* from paper), then own results folded into the register table, then common main/side variations inside an archetype (Tech Choices tab has the data); (D) cautions: 20 matches is not a reliability threshold -- weight by the range instead of a cutoff; breaker advice must state its assumptions (points threshold, breakers ignored); auto-selecting the top deck implies more certainty than the estimates carry -- show the range in the register table.
- Also open: Matchup Data "Real Match Data (DB)" button label (2 tests pin it); My Decks opens on the last selected deck even when that is a 48-card import; Sideboard Plans tab has no empty-state text; Match Log opponent names as typed.
- Tom consulted 12/29 (new chat "RC Prep Tool Review"), ranked asks: (1) one register-this-weekend comparison -- DONE on Prep Checklist; (2) every win rate carries match count, +/- interval, source and date range, and no silently blended sources or ladder pooled with tournaments -- NEXT, start with Dashboard Win% and Matchup Data cells (`analysis/wilson.py` exists); (3) a ranked practice queue: matchups by field share x how bad x no plan x few own matches -- Prep Checklist rows already hold all four, add a Priority column and sort by it; (4) sideboard workspace showing a representative opposing list beside the plan; (5) normalise Match Log opponent names and compare own results with the field's. It would not open Charts, Predictions, Ladder, Puzzles or Guides for event prep. Its warning to check: an archetype's win rate is not the pilot's, and centring on 50 does not prove the survivorship bias is gone.
- Done 12/29 pass 3: current-field fix (recent_meta_standings) for Prep Checklist, pickers, Matchup Data, Charts; Prep Checklist matchup numbers; Dashboard weekly; Predictions cards; small labels. All tabs have now been looked at once at 2560px.
- Seen, not fixed yet: Matchup Data mixes real results (rare in recent weeks: 0 Standard pairs with 20+ matches in 56 days) with the MTGDecks table and the timeframe only filters the real part -- say so per cell or drop the timeframe; win rates carry no +/- interval; Match Log opponent names are raw ("Azorious Spirits", "Domaine Zoo") and its matchup-spread picker reads "5C Humans (99)"; Guides dates are DD/MM/YYYY and sort as text, last synced 31/10/2025; Puzzles board draws text boxes until images arrive and wastes most of a wide window; Settings Archetype Manager shows "~1276 unclassified" warnings with no next step; Card Browser is blank until searched; the capture script still does not reach third-level tabs (Tournament sub-tabs, My Decks detail tabs) -- its tdepth/isVisibleTo filter is wrong.

## 12/29 -- Label repair + crosswalk by card similarity (shipped; follow-ups)
- Report: `docs/reports/2026-12-29-crosswalk-by-card-similarity.md`. Tools: `python -m scripts.audit_label_colors`, `python -m scripts.repair_labels --format X [--commit]`.
- **Follow-ups, in value order:**
  1. DONE 12/29: `decks.archetype` stores the crosswalk name (upsert + `repair_labels --crosswalk`). Open from it: the Standard pair `Izzet Elementals` -> `Izzet Spellementals` looks wrong on stored decks (median cosine 0.21) -- owner-approved 12/03 from the matches side; check whether Melee's `Izzet Elementals` really is Spellementals and split the pair per source if so. Also decide whether `matches` should be rewritten too.
  2. Wrong label, right colors (27 Oculus lists as `Azorius Omniscience`; `Dimir Aggro` 2,249 in Standard is a mixed bag). Needs a signature-rule or vote that may override a fitting label; measure against source labels first.
  3. The signature rules (`config/archetypes/*.txt`, 60% match in `classify_by_cards`) are loose in EVERY format incl. Standard: on clean Standard decks they propose a different name 11,258 times. Color guard added 12/29. Real fix: raise the match bar (all `minCopies` cards, or score >= 0.8) and re-measure agreement with stored labels per rule; drop rules under ~90% agreement. Until then never let rules override a label that fits its colors.
  4. Crosswalk candidates below the bar, for a human eye: Standard `Simic Rhythm` / `Simic Ouroboroid` (0.964) and `Roaming Elementals` / `4C Elementals` / `Grixis Elementals` (0.964, color names differ in Melee), Modern `Creatures Toolbox` -> `Bant Nadu` (0.949), Pioneer `Dimir Aggro` -> `Dimir Ninjas` (0.967), Pauper `Mono Blue Delver` / `Mono Blue Terror` (0.966), Legacy `Dragon Stompy` / `Mono Red Prison` (0.973). Legacy + Pauper tables DONE 12/29. Re-run the scan (method in `docs/reports/2026-12-29-crosswalk-by-card-similarity.md`) after big scrapes; it is not a committed script yet -- worth committing as `scripts/crosswalk_candidates.py`.
  5. Put card_knn in the scrapers for decks that arrive unlabeled (replacing the removed embedding fallback), once the Index is cached.
  6. DONE 12/29: `hybrid_classify` uses card_knn. The embedding KNN (`classify_deck`, `train_knn`, Settings "Train KNN Classifier" button, `normalize(card_list=...)` layer 4, `classify_unknown_decks`, `untapped_opponent_classifier`) is now nearly unused -- decide: delete it, or keep only for Similar Cards. `untapped_opponent_classifier.py:300` still calls it for opponent decks from partial lists; `observed_deck_classifier` may already cover that.

## 12/29 -- Spelling variants (186 merged; leftovers)
- Report: `docs/reports/2026-12-29-spelling-variant-merge.md`. Leftovers: non-ASCII junk characters in labels (fix in `pre_normalize`: strip zero-width chars, replacement chars, trailing `?`/`!`/dagger), `Mono U/W/B/R/G <name>` singletons (expand the letter in `_fix_mono_prefix`), truncated `...` names.
- After the source-label fill finishes, repeat the variant scan: newly labeled decks will add spellings.

## 12/28 -- matchup estimator defaults to observed pairings
- `get_real_matchup_winrates` now defaults `sources="observed"` (excludes inferred `bracket_finals`); `"inferred"`/`"combined"` opt in. Closes the integrity gap where championship-finals -- and some fabricated Swiss-only "finals" -- biased the general-field matchup numbers; the ~16 callers (incl. deck_ev, rcq_equity) inherit the honest default. Follow-ups: source-filter `ratings.py` Glicko (reads `FROM matches` directly); a Dashboard "championship view" toggle for the inferred slice; positive elimination-bracket validation before inferring a final. PR open for review; reviewed with Tom.
## 12/28 — #95 Pioneer consolidation (phase 1 shipped; phase 2 open)
- Phase 1 (Claude+Tom-agreed safe aliases) is in `analysis/archetypes.py` + `tests/test_pioneer_consolidation.py`. Full review + rulings: `docs/reports/2026-12-28-pioneer-archetype-consolidation.md`.
- **Phase 2, needs the owner + cardlist audit (do NOT auto-merge):**
  - **Greasefang family layer.** Tom rejected a blanket `Greasefang Parhelion`(1086)->Abzan: Orzhov/Mardu builds are genuinely distinct. Needs a *family* rollup (like the Dashboard Mythic rollup), not a hard alias. Resolve the 1086 by mainboard colors where possible; else a `Greasefang (unspecified)` label. Also re-examine the existing esper/orzhov->Abzan mappings.
  - **Creativity family.** Keep `Izzet Creativity` specific; `Creativity`(333) as the family. Recent lists are Izzet but not proof all 333 are — audit the existing jund/rakdos/boros Creativity mappings too.
  - **Cardlist-audit buckets before merging:** `Niv To Light` vs `5 Color Niv-Mizzet` (canonical Niv to Light, keep Omnath/Beanstalk/Enigmatic/Lumra separate); `Waste Not`->`Mono Black Waste Not` (only if mono-black); `Bloodletter Slasher`->`Mono Black Slasher` (NOT Waste Not); plain `Jund` + `Jund Biotech Sacrifice` (classify by engine: Cat-Oven/Ygra=Sacrifice, Biotech=Biotech, else Jund Midrange / Unspecified). Tom's next-target list: Izzet Lessons (`Izzet Tablet Lesson[s]`, `UR Lessons`), Quintorius Combo, Heliod Combo, Mono Green Devotion synonyms (done in phase 1).
  - **Existing bug (separate issue):** `"humans"->"5C Humans"` misclassifies Azorius Humans. Currently matches 0 live decks, so latent. Decide the right target (probably leave `Humans` unmapped).
  - **Architecture (Tom F1):** `ALIASES` is global, not format-scoped — `normalize()` takes `format_name` but exact-match resolution ignores it. Every new global key risks other formats; longer-term add format-scoped aliases. **F3:** `canonical_label()` runs on writes too, so a `--apply` relabel (hot zone, the owner sign-off) is needed to recover original labels behind the existing Greasefang/Sacrifice merges.
## 12/28 — Prediction loop (dedup fix SHIPPED; model question open)
- Diagnosis doc: `docs/reports/2026-12-28-prediction-loop-diagnosis.md`. Real bug: `generate_predictions` has no idempotency guard -> 111/284 rows (39%) are duplicate generations, so the hit-rate metric (29%, not the stale 10%) is computed over inflated rows and isn't a valid model measure. Also: labels not canonicalized at generation; only 6 weeks scored (Aug->now gap = disabled scheduler #76/#77).
- **SHIPPED (owner-signed-off):** `generate_predictions` is idempotent + canonicalized (DELETE still-pending rows for the target_week before re-insert; `canonical_label()` on insert; intra-run dedup). Live DB cleaned (backed up to `mtg_meta.db.bak-20261228-232222`): 284->171 rows, 0 dups. `tests/test_predictions_idempotent.py` (4).
- **Open model question (NOT a bug, needs clean weeks + direction):** even deduped, `top_meta` scores ~12% (4/34) -- predicting the top-5 stay within top-7 should hit far higher, so either the generation-vs-validation window/label join is off or the model is genuinely weak. Don't touch the model yet: let a few post-dedup weeks score, then re-measure `accuracy_report` and decide. The Aug->now scoring gap is the disabled scheduler (#76/#77).
## 12/28 — Source freshness
- **FIXED:** corrupt Pauper event id 50313 date `2027-12-09` -> `09/12/26` (real 9 Dec 2026). Only genuine future date; `21/01/2X` rows are lexical false positives. Backup `mtg_meta.db.bak-20261228-232222`.
- **DIAGNOSED, owner's call (scraper = hot zone):** Standard `mtgmelee` silent since 2026-11-22 is NOT a regression — mtgmelee is healthy for other formats and discovery finds Standard events; recent large Standard events return 0 matches ("no pairings section" = hidden/flight-split) + slower paper cadence. Options: accept + the 12-27 stale banner / add flight-split + hidden-pairings handling to `mtgmelee_scraper.py` (big, uncertain, own spec) / backfill Standard from mtgtop8 or Untapped. Doc: `docs/reports/2026-12-28-source-freshness.md`.
## 12/28 — #95 Pioneer phase 2 (Greasefang color variants) SHIPPED
- Mainboard color scan split the 1086 `Greasefang Parhelion`: Orzhov 561 / Abzan 473 / Esper 32 / Mardu 5 / 15 ambiguous (majority Orzhov, not Abzan). Removed the esper/orzhov->Abzan aliases; relabeled 1071 decks on the live DB (backup `mtg_meta.db.bak-20261228-233724`, durable via #73). `tests/test_greasefang_variants.py` (5). Report: `docs/reports/2026-12-28-pioneer-greasefang-variants.md`.
- **Deferred (owner's call):** (a) periodic pipeline pass to color-resolve NEW generic Greasefang decks (scrape pipeline = hot zone, own spec); (b) optional "Greasefang" family rollup for a combined meta-share view (needs UI-consumer decision — Dashboard toggle or `get_meta_standings` rollup param); (c) same mainboard-scan technique for the other phase-1 audits (Grixis Arclight, Bloodletter Slasher, generic Jund / Jund Biotech).

## 12/29 — Test suite health
- Full suite now COMPLETES (3 failed / 1827 passed / 2 skipped) after a suite-wide `_no_blocking_dialogs` autouse fixture (`tests/conftest.py`) closed the modal-wedge hang. Fixed this session: button_icons (SegmentedControl segments excluded), conversion re-pin (Goryo's drift), heatmap winrate_bg re-pin (intentional brighten).
- FIXED 12/29: the 3 `tests/test_pre_push_scan.py` failures were the test feeding CRLF on stdin (text mode on Windows), not the hook. Suite should be fully green.

## 12/06 — #67 (repo part)
- Scheduled .bats run `scripts/checkout_guard.py` first: log branch+commit, refuse (exit 2) off `main` or when the branch cannot be verified (`MTG_ALLOW_NON_MAIN=1` overrides). `.gitattributes` pins `*.bat` to CRLF. **Owed on the box, in order:** (1) back up `data/mtg_meta.db` + `data/mtg_archive.db`; (2) `git checkout main && git pull` in the scheduled checkout. The first 6 AM run on main only *logs* pending renames (#17 dry run, no writes) -- applying them, incl. the #32 match relabels, is a manual backed-up `python -m analysis.archetypes --apply`; (3) confirm the next log shows `[checkout] branch=main`; (4) #16 Task Scheduler smoke: make a run fail and confirm Last Run Result is non-zero (the cmd-level stub smoke cannot check this); (5) `--date-health` then delete `bracket_sf` rows (#19); (6) `--cleanup-league-brackets --commit-cleanup` (#25). Feature work in worktrees only.
## 12/06 — #69 part 4
- Freshness chip tooltip adds "Untapped premium (newest across formats)": the newest snapshot across all Untapped events. Stale means the premium scrape has produced no recent snapshot (an expired cookie is one possible cause); a fresh date does not mean every format's event is fresh. Unused surfaces (Hypotheses / notes / Puzzles) kept as-is by decision. #69 has no open code items left. The 10% hit rate in the issue predates part 1; recheck Calibration once a few scheduled weeks have been scored.
## 12/06 — #70 EV vs Field
- EV vs Field uses the crosswalk on both sides, uses the saved deck's format, pools Untapped aliases, and shows what share of the whole field has observed matchup data. Open in #70: per-event label instability in `matches` (one label per player per event), bare colour labels (Standard), the remaining Standard pairs.

## 12/03 — #69 part 2
- Dashboard freshness chip tooltip now lists guides, scraped matrix and predictions age (`analysis/input_freshness.py`). Open in #69: guides sync in the weekly job (pipeline, needs sign-off), Untapped cookie age, decision on unused surfaces.

## 11/30 — #69 part 1
- Predictions: validator waits for the week to end + compares canonical labels; pipeline validates daily, generates Mondays. Open in #69: guides sync, freshness chip for guides / scraped matrix / Untapped premium, decision on unused surfaces.

## 12/06 — #68 parts 2+3
- Expression indexes on `(lower(format), SQL_NORM_DATE(...))` for `events`/`matches` + `ANALYZE` in nightly maintenance. ISO date columns are dropped, not deferred: the indexes cover the speedup without a data rewrite. Next: move the ~18 inline `YYYYMMDD` date copies and the ~8 raw `format = ?` window predicates onto `SQL_NORM_DATE` / `format_clause` so they use the index too; the alias pass for the split labels noted in #68 goes with #70.

## 11/30 — #70 part 1 + #68 part 1
- `get_meta_standings` defaults to most-played (`sort_by="appearances"`); `idx_decks_arch` added. Open: label crosswalk between `decks` and `matches` (#70.2), ISO date columns (#68.2, superseded 12/06 by expression indexes), predictions generator (#69).
## 11/30 — #73 part 1
- `upsert_deck` stores the canonical label (`canonical_label()`), so a re-scrape no longer undoes renames. Do this BEFORE moving the scheduled checkout to `main` (#67). Still open in #73: Spicerack fails on every run.

## 11/30 — #74
- Event Optimizer: real head-to-head matchups first (shrunk, labelled `~` when estimated); cut record from the player count for 9+ rounds.

## 12/06 — #72 part 2
- KNN classifier prints one `[ml] KNN classifier unavailable: <reason>` line per run instead of failing silently. `load_knn` refuses a pickle from another scikit-learn major version and warns on a minor mismatch. Settings shows the real reason (missing pyarrow, unreadable parquet, not downloaded) via `card_embeddings.unavailable_reason()`. Open: retrain models (Settings > Train KNN / Card2Vec) once requirements-ml.txt is installed and #70 labels are settled.

## 11/30 — #72 part 1
- ML features report unavailable instead of raising; `requirements-ml.txt` added. On the PC: `python -m pip install --user -r requirements-ml.txt`, then `python -m analysis.ml_status`. Open: retrain the 7-month-old models after the label crosswalk (#70.2). (Version tracking done 12/06 by reading the version scikit-learn stores inside each pickle; no sidecar file.)

## 11/30 — #70 part 2 (proposal)
- Modern: only 47.7% of deck appearances carry a label that exists in `matches`. All 15 Modern pairs approved and applied at the join (standings, real matchups, Event Optimizer). Part 3 (11/30): trends, archetype stats, head-to-head, per-deck real win rates and conversion use it too. Open: Standard pairs (need a measured list and owner approval, like Modern).

## 11/30 — #71 part 2

- Puzzle boards draw cached card images and fetch the rest on the thread pool (`card_image_cache.cached_pixmap` / `request_fetch`).
- Part 3: `replay_board_panel` and the viewer preview use `card_image_cache.image_loader` too. `load_pixmap` has no caller left in `gui/`; delete it with its test when convenient.

## 11/30 — #71 part 1
- Startup: rank capture and the scipy import are off the UI thread's construction path. Open: Puzzles card images still download synchronously at construction -- load cached images only, fetch misses in a worker (use `cancel_worker`), re-render once.

## 11/23 — hot-zone sprint (Tom-vetted 6-wave plan; owner signed off Waves 2-5)
- **#54 SHIPPED** (PR #56 merged): removed the 10 no-op `--include-archive` CLI flags; kept `average`/`compare`/`blunder`/`chapin`.
- **#17 MERGED** (PR #57): the 6 AM `run_fill_from_prefs.py` no longer runs `analysis.archetypes --apply` — it now runs the dry-run (logs pending renames, writes nothing). Applying is manual + backup-first. Decision: remove, not gate. `tests/test_nightly_no_apply.py`.
- **#16 SHIPPED** (`fix/16-pipeline-fail-loud`, PR open): the 6 AM task used to report success no matter what — `background_fill.bat` self-relaunched (`start /min ... & exit`, exit 0 instantly) and ignored the Python exit code. Now the `.bat` drops the self-relaunch + propagates `%ERRORLEVEL%`, and `main()` exits 2 with `*** PIPELINE INCOMPLETE ***` when a core scrape/maintenance step fails (`pipeline_failures()` helper). Run-lock NOT added (`timeout=60` covers DB contention). **Final smoke owed on the Windows Task Scheduler.** `tests/test_pipeline_failure_exit.py` (6).
- **#34 SHIPPED:** the agent shell reaches mtgtop8 through the proxy (the earlier "can't fetch" note was wrong); verified the tie-rank parse on live event e=94182.
- **#16 SHIPPED** (PR #58, merged): `background_fill.bat` no longer self-relaunches + propagates the exit code; `main()` exits 2 with `*** PIPELINE INCOMPLETE ***` on a core failure. Final Windows Task-Scheduler smoke owed.
- **#14 SHIPPED** (`fix/14-melee-multiformat`, PR open): each Melee match tagged with its own format; `_parse_pairing_row` reads the per-match `Format` (row or decklist), `_match_rows` keeps only the requested format, drops Limited + other-format rows, logs counts. Stops a Pro Tour's Draft rounds polluting Modern/Standard. Existing bad rows = separate gated remediation (10/02 quarantine already did the known ones). `tests/test_melee_match_format.py` (6).
- #18 code portion shipped in #64 (discovery failures raise `DiscoveryFailed` -> exit 2). 2026-12-06 follow-up on branch `wip/18-...`, PR pending owner merge, NOT yet on main: unusable, empty or all-malformed pages (rows need a digit id and a readable player count), a failed newest-page re-read, and a shrink confirmed mid-walk (unread pages in the window are refilled, capped) also fail loud or recover; the min_players filtered count is now distinct ids. Pioneer probe DONE (2026-11-24: real sparsity, map correct). Owed: AC1 -- owner runs `scripts/recover_source.py --format {modern,standard,legacy,pioneer} --source mtgmelee` on the live DB and records `last_date` before/after -- issue left OPEN. #34 (mtgtop8 tied ranks) SHIPPED -- the shell reaches mtgtop8 through the proxy, so it was never actually blocked. All non-destructive sprint code (#11/#13/#14/#16/#17/#18/#19/#25/#54) merged; gated live-DB cleanups owed on the owner's box (`--cleanup-league-brackets --commit-cleanup`, a `bracket_sf` delete after `--date-health`, #16 `.bat` smoke).
 Before: 2026-10-17 (PRs #49-#51; see below). Before: 2026-10-16 (issue sweep). Before: 2026-10-02 (historical Melee relabel tool -- dry-run stage, live apply NOT run; before: 2026-10-01 Melee match gap merged into `ui/polish-kit-rebased`; targeted backfill complete; pre-push scrub of personal names / local paths so `main` can land -- sb-matrix fixtures renamed `izzet_prowess_locked_2026-09-25.*`. Older branch history still contains the originals.)

---

## 11/22 — #24 fixed; PRs #43-#53 all merged
- Merged today (squash): the whole #43-#53 stack (#33/#28/#21/#20/#22/#9/#30/#32 + pre-push #47/#48). `main` green.
- **#24 (include_archive deck/card collision) fixed** on `fix/24-include-archive-id-collision` — PR open for review.
  `analysis/deck_analysis.py` now keys decks by `(db, id)` and fetches cards per-DB; archive queries skipped unless
  the archive is ATTACHed. `tests/test_include_archive_id_collision.py`. Read path, not a hot zone.
- **Bug 2 follow-up (new issue filed):** `include_archive` is a silent no-op in `get_meta_standings` /
  `get_archetype_stats` / `get_archetype_trend` / `print_top_cards` + `get_deck_by_id` — accepted but never queries
  `archive.*` (8 files, 14 CLI `--include-archive` flags). Tom's call: remove the dead flags (option B).
  **Shipped as #54** (`fix/54-remove-include-archive-flags`): dropped the flag from the 10 no-op commands
  (`top-cards`/`meta`/`trend`/`h2h`/`matchups`/`matrix`/`field-optimizer` + `chart meta`/`trend`/`heatmap`), kept it on
  the 4 that reach `get_average_deck` (`average`/`compare`/`blunder`/`chapin`); argparse now REJECTS it on the others
  instead of silently ignoring it. Option 1 (flags + dispatch only — analysis signatures keep the harmless
  `include_archive=False` default, GUI/internal callers untouched); `main()` split into a testable `build_parser()`.
  README updated. `tests/test_include_archive_cli.py` (14). Non-hot-zone. PR open for owner review.
- Remaining open issues (scraper/pipeline set, hot zone, need sign-off): #25 (infer_bracket_matches fabricates finals),
  #13/#14 (melee paging past 500 + per-match format tag), #16-#19 (pipeline/scrapers), #11 (MTGA log hardcoded user id),
  #34 (mtgtop8 tied ranks).

---

## 10/17 — Open PRs #49-#51 (#30, #22, #9)
- Merge #49 (colour abbreviations), #50 (freshness tooltip + README), #51 (gauntlet builder). All signed, Tom-reviewed, suite green.
- After #51: add a gauntlet-snapshot loader to mtg-sim (read `field` + decklists from `gauntlets/*.json`, record the sim version with results).
- Merge #52 + #53 (#32). After #53 merges, the 6 AM `--apply` relabels `matches` too (12 labels / 400 rows on first run; more once #49 lands). Backup taken 2026-10-18: `mtg_meta.backup-2026-10-18-pre-32.db`.
- mtg-sim: merge #34 (gauntlet snapshot loader) and #35 (MetaBridge restored).
- (Historical note) the analyzer issue sweep #11/#13/#14/#16-#19/#24/#25/#34/#54 is all merged.

---

## 10/16 — Issue sweep (merged: #12 #15 #23 #26 #27 #29 #31 #42; open PRs #43-#46)
- Merge #43-#46 (#33, #28, #21, #20). #45 adds the pytest CI job; then make `pytest (Python 3.12)` a required check on `main`.
- Owner steps from #15: add the `PRE_PUSH_LOCAL` repo secret; copy `scripts/pre-push` over the installed hook
  (`pre-push.local` is already in place next to it); decide whether to rewrite git history for the old opponent handles.
- Fix the pre-push hook to scan the pushed blobs (`git show <sha>:<path>`), not the working tree -- it blocked the #20 push
  while an older checkout of the .bat files was on disk.
- Next issues: #25 (infer_bracket_matches fabricates finals -- scraper, needs sign-off), #30 (colour-abbreviation map),
  #32 (renames to `matches` + summing cells), #22 (freshness tooltip + README pipeline docs), then the scraper/pipeline set
  (#13 #14 #16 #17 #18 #19 #24 #11), all hot zone.
- Refresh the site's Strategies data with `python scripts/generate_site_data.py --format modern` and commit
  `data/modern-meta.json` in the TeamResolve repo.

---

## 10/2 — Historical Melee relabel (branch `fix/melee-relabel-2026-10-02`) -- IN PROGRESS, NO LIVE WRITE YET
- `scripts/relabel_melee_history.py` fetch -> plan -> apply. Scope `source='mtgmelee' AND id <= 7812278`
  (max id in the pre-backfill backup): 320,291 rows / 912 events, all 5 formats (fuzzy bug since 98dd83c, 2026-03-21).
- Cache of re-scraped pairings: `E:\mtg-data\raw\melee_relabel\<tid>.json` (player names -> never in git), each
  stamped with the code commit. Manifests/reports: `E:\mtg-data\reports\melee_relabel\`.
- Manifest sha256 covers cutoff, code commit, alias-table hash, every in-scope DB row, every cache file, every
  old/new value and the held row ids. Apply: integrity_check -> BEGIN IMMEDIATE -> backup via a 2nd read connection
  (exact pre-image) -> re-plan + hash compare -> guarded UPDATEs -> counts / winner-result checks -> COMMIT ->
  integrity_check -> re-plan must show 0 changes in the applied buckets.
- Held, never applied: unlabelled (Decklist / blank), unmatched, ambiguous, unrecovered. Applyable only by explicit
  `--buckets`: fuzzy_fix, fuzzy_guess, alias_drift, other.
- Found: `normalize(fuzzy=True)` breaks score ties in set order (PYTHONHASHSEED) -- 'Mono-Green Broodscale' ->
  'Mono Red Aggro' OR 'Green Post' run to run. Bug reproduction therefore uses the whole tie set.
- Modern dry run (2026-10-02, manifest 1942f24e...): 113,616 rows, 330/330 events re-scraped; fuzzy_fix 15,742,
  fuzzy_guess 7,369, other 2,855 (almost all 'Boros Aggro'->stored 'Boros Energy' and 'Izzet Aggro'->'Izzet
  Prowess' -- an older alias, probably right in Modern), unlabelled 779, unmatched 3,761 (205 events, cause unknown).
- User policy (2026-10-02): no live apply yet; `other` + all held buckets stay held; fuzzy_fix NOT blanket-approved --
  colour-only results ('Izzet', 'Jeskai', 'Mono Green') are their own `vague` bucket; never add global aliases for
  ambiguous names (Izzet, Jeskai, Boros Aggro). Alias table is GLOBAL -> decide aliases only from the cross-format
  review (`aliases` command), after all five formats are fetched; then regenerate the Modern report + the full
  manifest ONCE. A row takes the first of its slot buckets (held/review side wins); the report tabulates mixed rows.
- Fetch COMPLETE 2026-10-02: 912/912 events, 0 failed rounds. Cross-format review
  `E:\mtg-data\reports\melee_relabel\alias-review-20261002-144519.md` (2,952 names / 615,894 slots) +
  `alias-candidates-20261002.md` (111 names).
- Aliases APPROVED + added 2026-10-02 (explicit keys, no suffix-stripping rule): Azorius Control (Kaheera) ->
  Azorius Control, Jeskai Control (Kaheera) -> Jeskai Control, Temur Living End -> Living End, W-U-R-G Domain Zoo
  and W-U-B-R-G Domain Zoo -> Domain Zoo. Kinds 2 (name means different decks per format) + 3 (distinct deck)
  stay unaliased; colour-only names stay `vague`.
- HELD: `Mono Green Amulet Titan` -> Amulet Titan. Its 21 "Standard" slots are all in mtgmelee_437430, a Modern
  event (Goryo's / Devoted Druid / Broodscale / Belcher / Ruby Storm) whose 183 rows were stored `format='standard'`
  (+6 tagged modern). Reverse case: mtgmelee_391510 = Standard event with 6 rows tagged pauper. Format tags NOT
  fixed (separate DB write, needs sign-off). No format-scoped alias mechanism exists in `normalize` yet.
- Classification fix 4026721: classes judged against the bug-era table (ALIASES minus ALIASES_ADDED_IN_CLEANUP) --
  the new aliases had pushed 2,692 fuzzy-stored Domain Zoo rows into `other`. Pre-fix manifests moved to
  `E:\mtg-data\reports\melee_relabel\superseded\`.
- FOR REVIEW: `dryrun-modern-20261002-150016` (manifest cc899cde...) and `dryrun-all-20261002-150024` (ecc211d7...),
  320,291 rows, 912/912 events. All formats: fuzzy_fix 32,909 / fuzzy_guess 9,828 / vague 15,331 / alias_drift 162 /
  held: other 10,786, unlabelled 2,895, unmatched 12,344.
- Known limit: `other` is over-inclusive -- the bug-era table approximation is "today minus this cleanup's aliases",
  so aliases added between a row's scrape and 2026-10-02 (e.g. the 09-28 batch: 'Mono Green Landfall', 3,700 Standard
  slots) also land rows in `other`. Safe direction (held, never applied); refine later with per-date alias tables
  from git history if those rows matter.
- User approved 2026-10-02: push branch; fix the two format tags; alias Mono Green Amulet Titan -> Amulet Titan
  (DONE, in ALIASES_ADDED_IN_CLEANUP); regenerate manifests; apply ONLY fuzzy_fix + alias_drift.
- STOPPED at the format fix -- event pages (saved `E:\mtg-data\raw\melee_relabel\event_meta\`) conflict:
  437430 = "NRG Series: Magic $10k Team Trios Showdown" (Modern + Standard + Pauper seats; first read as team
  results -- WRONG: pairing-level data shows individual 1v1 seat matches, later format-corrected per pairing,
  not quarantined); 391510 = rounds 1-3 Standard, 4-6 Pauper, top 8 Draft
  (deck names per round confirm) -> correct fix is by round (47 rows standard->pauper, 3 pauper->standard).
  Awaiting user decision; branch not yet pushed (hook blocks `git push` for Claude).
- 2026-10-02 later: branch pushed (360552d). 391510 format fix APPLIED (`scripts/fix_melee_event_format.py`):
  50 rows (47 standard->pauper, 3 pauper->standard), only `format`, backup
  `mtg_meta.backup-2026-10-02-pre-melee-format-fix.db`, integrity ok, re-run 0.
- No central read path for `matches` (24 direct reads in 9 files) -> user approved option A: rows proven invalid
  are MOVED unchanged to `matches_excluded`, registered in `excluded_events` (whole event or event+round),
  and `save_matches` (the only writer) refuses registered rows (counted in `LAST_SAVE_SKIPPED`, warned).
  Code: `db/match_exclusions.py`, `scripts/quarantine_matches.py` (prove / commit / retag / restore).
- Survey (`scripts/survey_melee_event_formats.py`, read-only; report `event-format-survey-20261002-163328.md`,
  CORRECTED banner at top): the 5 "team" events (542 rows) are 1v1 seat pairings with per-match Format, NOT team
  results -> re-tag per pairing (443 rows, 159 -> vintage, 6 unjoined held), not quarantine. Limited rows proven
  per round = 150 (147 + 3 in PT Marvel's Draft top 8) -> quarantine. "All formats" views apply no format filter,
  so vintage rows appear there; the five per-format views exclude them.
- APPLIED 2026-10-02 evening (report `docs/reports/2026-10-02-melee-relabel.md`): trios retag 443 rows
  (backup pre-team-format-fix), Limited quarantine 150 rows / 58 round entries (backup pre-quarantine),
  relabel fuzzy_fix 32,423 + alias_drift 162 = 32,585 rows (backup pre-melee-relabel). All checks green.
- OPEN: review fuzzy_guess (9,828) + vague (15,277) per name; `other` (10,786) is over-inclusive -- per-date alias
  tables from git history would separate post-scrape aliases (e.g. 'Mono Green Landfall' 3,700 Standard slots);
  12,342 unmatched rows (cause unknown); 6 unjoined 437430 rows still tagged standard; decide whether "All
  formats" views should exclude vintage.
- DEPLOY prep 2026-10-02 (user: stop all further historical relabeling): exclusion tables now created on first use
  of `matches` (`matches_queries._ensure_table`), so fresh and pre-cleanup DBs upgrade idempotently
  (tests/test_match_exclusions_schema.py). "All formats" = `db/formats.py::SUPPORTED_FORMATS`
  (standard, pioneer, modern, legacy, pauper); every all-formats query uses `format_clause()` (never 'no filter');
  Dashboard selector + status bar use the same list (Pauper now selectable on the Dashboard); vintage stays
  stored but out of combined stats (tests/test_supported_formats.py). test_conversion reference re-pinned for
  Mono Red Aggro / Domain Ramp / Domain Zoo (relabel moved fuzzy rows; still passes on the pre-relabel backup).

## 10/1 late — Dashboard review fixes (branch `fix/dashboard-status-chart-2026-10-01`)
- Status bar follows the Dashboard format; chart colours stable per archetype; weighted smoothing + thin points faded;
  duplicate legend dropped on the Dashboard; hover box / line highlight / selector-row highlight. `tests/test_dashboard_status_and_chart.py` (8).
- Open: daily granularity still shows real 0%/100% windows at n>=3 -- Weekly is the default and reads cleanly.
- **Crash fixed:** app aborted 10-30 s after launch (`QThread: Destroyed while thread '' is still running`, logs/qt_msgs_*): `cancel_worker` blocked signals and callers dropped the last reference to a RUNNING worker. Running cancelled workers are now parked in `worker_utils._RETIRED` until their thread ends; app exit calls `stop_retired()`; the startup scrape no longer deleteLater()s on its own in-run `finished` signal. `tests/test_worker_cancel_lifetime.py` (3; the first one aborted pytest with exit 127 before the fix).
- **Copy decklist to clipboard** (Arena or MTGO text) added to the shared export menu (Deck Analyzer, My Decks, Search, archetype detail); file exports share the same `deck_export.deck_text` builder. `tests/test_deck_export_clipboard.py` (3).

## 10/1 - Melee match gap

- Tournament discovery now uses aligned offsets, so the newest partial page is no longer skipped.
- SCG 442749 is a registration shell; its actual flights are 462365 and 462366.
- Background-fill headings flush before child output, and archive maintenance maps IDs by natural key.
- Melee labels now use exact canonical names and aliases only; otherwise the published label is kept. Junk labels
  such as `Decklist` are skipped instead of fuzzy-matched.
- Live backfill completed after verified online backup
  `E:\mtg-data\mtg_meta.backup-2026-10-01-pre-melee-backfill.db`: 1,468 rows inserted, repeat inserted 0,
  and database integrity passed. Evidence: `docs/reports/2026-10-01-melee-match-gap.md`.
- Separate follow-up: historically fuzzy-labelled rows require a backed-up re-scrape because raw labels were not
  stored. Monitor future `Decklist` counts and suspicious `Mono Red Aggro` mappings after the next scheduled run.

## 9/29 evening — cleanup applied (user: "ye go")

- Label cleanup DONE live: backup `E:\mtg-data\mtg_meta.backup-2026-09-29-pre-apply.db`, `esper affinity` alias
  dropped, Pauper 'Mono U Fae'/'Mono Blue Fae' -> Mono Blue Faeries and 'Ww Heroics'/'Mono W Heroic' -> Mono White
  Heroic, then `--apply`: 79 labels / 3,380 decks renamed, rerun 0, deck count unchanged (204,799).
- 17 gauntlet puzzles IMPORTED into the live puzzle_inbox (Puzzles > Inbox > Promote). All 17 re-checked after the
  mtg-sim keyword fix (12 replay, 5 by hand).
- Match Log now loads up to 5000 rows (was 200 of 511).
- MTGO restarted game -> "void" in the parser/importer. The one stored row (match_log id 288, 70692a45) still says
  G2 blank / G3 win: the correcting DELETE was blocked by the permission classifier -- SQL in harness IMPERFECTIONS
  `mtgo-restarted-game-row-288`, run it yourself if you want it fixed.

## 9/29 — Pending-rename (old alias) audit DONE -- your decisions

- `docs/audits/2026-09-29-pending-renames.md` (tool: `python -m scripts.audit_pending_renames`, read-only):
  `--apply` would rename 75 labels / 3,231 decks; 56 rows clearly the same deck; 6 flagged.
- Recommend: drop the `esper affinity` alias (merges a different color pair); add proper aliases for
  'Mono-u Fae' / 'Mono-w Heroic' (title-casing leaves them split). Death & Taxes alias is right -- 2 Modern
  Orzhov Blink lists are mislabelled at the source.
- After those two edits, `--apply` is safe to run (backup first).

## 9/29 — Gauntlet lethal puzzles (real opponent boards) BUILT

- 17 clean puzzles (re-mined on the haste-fixed engine) in `../mtg-sim/data/gauntlet_candidates.jsonl` (+7 flagged in `_flagged.jsonl`: weak block or a real answer in the revealed hand) (regenerate: `PYTHONHASHSEED=0 python
  scripts/mine_gauntlet_puzzles.py --games-per-opp 300 --seed 42` in mtg-sim, ~100 s).
- To play them: `python -m scripts.import_lethal_puzzles ../mtg-sim/data/gauntlet_candidates.jsonl --commit`
  (dry-run first; writes 17 rows to the LIVE puzzle_inbox -- back up first), then Puzzles > Inbox > Promote.
- Haste bug FIXED 2026-09-29 (mtg-sim c31f831): haste only from a printed keyword + Ragavan Dash {1}{R};
  Boros goldfish T4.59 -> T4.83, field (run_match) 58.0% -> 57.3%. Other keywords: IMPERFECTIONS keyword-regex-mentions-not-printed.
- MTGO "decisive turn" puzzles (real boards, your line as the reference answer) remain an option.

## 9/28 night — MTGO replay viewer SHIPPED

- Match Log -> right-click an MTGO row -> Watch replay. Boards exist for the 9/27 session (16 matches) and every
  session the GUI auto-saves from now on; older matches replay as play-by-play only.
- Next candidates: puzzle real-opponent slice (sample real opponent boards from these frames -- the T2 gauntlet gap),
  MTGO replay notes (sign-off), .dat parser phantom-game fix (70692a45).

## 9/28 later — archetype labels

- Done: 46 spelling aliases; MTGO rows relabeled (60 renames, backup first); per-format umbrella folds in the MTGO classifier.
- Queued: `scripts/migrate_spelling_aliases.py --commit` after the backfill (waiter `C:\temp\label-migration-after-backfill.ps1`).
  Check `logs/label_migration_2026-09-28.log` shows 46 labels renamed and a backup path.
- DO NOT run `python -m analysis.archetypes --apply`: it applies every old alias too (119 changes), some wrong --
  'Rakdos Affinity'/'Jund Affinity' -> 'Grixis Affinity', 'UW Tempo' -> 'Azorius Control', 'Mono Green Stompy' ->
  'Mono Green Aggro', a player name mangled. Audit those old aliases first (IMPERFECTIONS old-aliases-merge-distinct-decks).

## 9/28 — Standard + Legacy backfill re-run queued

- Standard (2024 and older) and Legacy (2025 and older) never finished: a run of broken event pages was read as an
  outage. Fixed on `ui/polish-kit-rebased` (host probe + bad-event ledger `E:\mtg-data\backfill_bad_events.json`).
  A waiter starts `scrapers.backfill --format standard` then `--format legacy` from `../_worktrees/analyzer-merge`
  once the 09-27 fill_database run (PID 56492, still in Pauper) exits -> `logs/backfill_rerun_2026-09-28.log`.
  Verify by counts vs `logs/backfill_baseline_2026-09-27.txt`.

## 9/27 late — PUSH `ui/polish-kit-rebased` (it contains everything)

- `ui/polish-kit-rebased` (worktree `../_worktrees/analyzer-merge`) = the data-pipeline -> session-assets -> MTGO stack
  + tonight's fixes (60 s lock wait, MTGO auto-save) + the UI kit, conflict resolved; suite 963 passed.
  Push it, then fast-forward `main` to it. `ui/polish-kit` / `feat/mtgo-match-import` become redundant.
- Backfill RE-RUN in progress (see CLAUDE.md top entry). When it exits: compare counts to
  `logs/backfill_baseline_2026-09-27.txt`, grep the log for `BACKFILL INCOMPLETE`, then check melee recency (#7).
- MTGO captures now live in `E:\mtg-data\raw\mtgo` (beside the DB), backed up weekly once the
  DataMoat task is re-pointed (`C:\temp\fix-datamoat-task.ps1`, admin PowerShell).

## 9/27 — Branches waiting to land (superseded by the section above)

- Stack: `fix/data-pipeline-2026-09-20` -> `feat/session-assets-2026-09-26` -> `feat/mtgo-match-import` (40 commits over main;
  merging the top one lands all three).
- `ui/polish-kit` (other session, 1 commit 891a692, worktree `../_worktrees/analyzer-ui`): sidebar nav, UI kit, toasts, real
  Inter font. Branches from current main. Land the stack FIRST, then rebase `ui/polish-kit`: dry-run shows one conflict,
  `gui/tabs/event_hub_tab.py`. Its next step (KPI + matchup-spread cards on Dashboard/Match Log) can now use the MTGO rows.

## 9/27 — MTGO local match import (branch `feat/mtgo-match-import`)

- **LIVE 2026-09-27 21:10:** 402 MTGO rows written after a backup (`E:\mtg-data\mtg_meta.backup-2026-09-27-pre-mtgo.db`).
- **Built + tested.** `python -m scripts.import_mtgo_matches` (dry-run) reads the
  live MTGO install PLUS every `data/raw/mtgo/*` snapshot (gitignored). `--kinds` picks match kinds
  (default: tournament, league, casual, other -- precon excluded: MTGO handed you the deck).
  Verified on a COPY of the live DB: 402 rows, re-run inserts 0, the 109 existing rows byte-identical.
- **Next:** push the branch (hook blocks Claude); re-run `--commit` after new MTGO sessions (idempotent).
  Casual rooms are included (user's call) and labeled `MTGO Casual`. Rows whose own deck can't be named are
  `orphan` -> Match Log 'Resolve...' dialog.
- Known gaps: Match Log lists the newest 200 rows (existing `get_matches` limit); My Decks > Match History
  filters by `my_deck_id`, which MTGO rows don't have.
- **Before the next MTGO launch if possible:** `mtgo.log` is per-session; it's the only source of exact 75s and
  board frames (today's copy is in the snapshot). Follow-ups in ROADMAP "MTGO Local Integration".
- Semantics worth knowing: a match counts only when finished (MTGO's `wins the match` line, a 2-game lead, or
  the history file); logs that stop mid-match are `incomplete`, never draws. `.dat` card ids are MTGO texture
  numbers, `mtgo.log` ids are catalog ids -- two maps from `CardDataSource`.

## 9/22 (while the full backfill runs)

- **match_log deck-linking fix**: personal stats now match `my_deck` OR the `my_deck_id` saved deck
  (archetype/name, case-insensitive). 15 of 109 live rows were invisible; Izzet Prowess 4 -> 10 matches.
  Unblocks `analysis/matchup_advisor.get_advice`, which HAS NO CALLERS -- surfacing it is the next real feature
  (suggested home: a panel in My Decks beside 'EV vs Field' / 'Match History', or the prep checklist).
- **ROADMAP audit**: 3 lines were stale (card-name search, event bookmarks/.ics, hypothesis tracker) -- all
  shipped, now checked off. Worth re-auditing the rest before picking work.

- **Event Hub `.ics` export fixed** (ROADMAP Scope B was already shipped -- second stale line this week):
  escaping, DTSTAMP, 75-octet folding, and `write_ics(newline='')` for the CR CR LF on disk. 12 tests, 830 green.
- Backfill still running: Modern 2026 (936 ev) + 2025 (1,952 ev / 20,043 decks) DONE, 2024 in progress.
  Modern events 1,041 -> 5,197. Standard/Pioneer/Legacy/Pauper still queued behind it.

## 9/21 afternoon (while the full backfill runs)

- ROADMAP 'Card-name decklist search' was shipped 2026-04-21 -- checked off, AND/OR pinned by test.
- **T1.1 spaced repetition + daily feed SHIPPED** (spec + plan under `docs/superpowers/`): ladder derived from
  `puzzle_attempts`, due-first feed, daily target + streak, drill auto top-up (seed advances per day/batch), Solve
  tab header/done state/Keep going. Live: 6 due / 43 new / 0 generated. Fixed on the way: PyQt6 aborts on a raising
  slot (guarded); board puzzles pushed MainWindow past the 900px gate (scene now in a QScrollArea). Suite 816.
  Follow-ups (not started): the 6 overdue July puzzles will be the first thing served -- expected; the GUI's
  top-up mints drills at tab construction when the feed is short (by design, C).

## 9/21 session, part 2 (shipped -- the two crashes the first real backfill run surfaced)

- **`preferences.json` corrupted BY THE TEST SUITE** (03:50, during a full run): UIState's debounced
  `threading.Timer` saves fired after `tmp_prefs` teardown restored the real path; racing writers
  with per-instance locks produced valid JSON + a stale tail and dropped `formats`. Almost certainly
  the July `formats` loss too. Fixed: process-wide lock, atomic tmp+replace, `cancel_all_pending()`,
  autouse conftest guard after every test. Restored from the 11:17 backup. Full suite now leaves the
  file intact (verified).
- **`scrapers/backfill.py` unimportable since 2026-07-01** (unused `HEADERS` import removed in the
  polite-client refactor) -> `fill_database.py` step 3 raised ImportError on every run. Fixed;
  `tests/test_scraper_imports.py` pins every real scraper module's import.
- **Stdio sweep DONE** (was #5): `db/helpers.py::force_utf8_stdio()`; 6 sites replaced (incl.
  `scrapers/mtgmelee_scraper.py`, which was closing pytest's stdout on import);
  `tests/test_stdio_hygiene.py` AST-guards the whole tree. Suite **740 passed, 0 failed**.
- **`fill_database.py` launched ~04:20** -> `logs/fill_database_2026-09-21.log`. Step 3 confirmed
  scraping (5 formats, cutoff 2023-09-22). Baseline before: events standard 4070 / modern 959 /
  legacy 576 / pioneer 398 / pauper 335; matches 330,113. Verify after with
  `python -m scrapers.mtgmelee_scraper --counts` + `python scripts/data_health_report.py --freshness-only`
  and diff against `scratchpad/counts_before.txt` (events/decks per format above).

## 9/21 session (shipped -- CHAPIN_METRICS.md Task 2: conversion ratio + Cascade)

- `analysis/conversion.py::conversion_by_archetype` -- port of the reference in
  `scripts/data_health_report.py`, verified digit-for-digit on the same DB; the script now delegates
  (output byte-identical). Field + top cut from `matches` only; dates normalized (the reference
  dropped dd/mm/yy rows). Adds `events_total` per row.
- `meta_scoring.classify_status(..., conversion=None)` -> `Cascade` (#e67e22) at share>=3%,
  conv<=1.02, WR 48-52%; `score_standings(..., conversions=)`. Old calls unchanged.
- Dashboard: conversions computed in the panel worker; Status column shows Cascade + tooltip.
- Doc fixture table is one scrape stale (106 -> 112 qualifying events); live test uses drift
  tolerance + the exact flagged set. Suite **578 passed, 0 failed**.
- **Task 3 shipped:** `analysis/match_math.py` (`match_winrate` / `implied_q` / `required_q`; Chapin's
  worked cases to 3dp). `compute_deck_ev(use_match_math=False)` keeps the flat bump by default;
  `True` bumps post-board `q` and recomposes. Game 1 held at observed match WR per row; global
  G1 prior (match_log, 56.9% n=109) reported as `g1_prior`. EV widget: 'Q for 50%' column +
  G1 prior in subtitle. Real-data magnitude: 0-0.5pp per matchup, field EV unchanged at 2dp.
  Suite **602 passed, 0 failed**.

## 9/20 session (shipped -- Bug 2 of `docs/prompts/DATA_PIPELINE_FIXES.md` + the undocumented backfill crash)

- **Scryfall bulk download fixed** (`scrapers/scryfall.py`): index now serves `jsonl_download_uri`
  (gzipped JSONL) + `compressed_size`; `download_uri`/`size` are gone. New `_pick_bulk_download`
  (new key -> legacy key -> loud error naming present keys) + `_stream_to_json_array` (gunzip,
  validate per line, emit ONE JSON array so nothing downstream changes; tmp + `os.replace()`).
  Real run: 24 MB -> 204 MB, 38,906 cards, meta stamped 2026-09-20.
- **`fill_database.py` no longer dies on Scryfall** -- steps 2 and 5 run via `_run_optional()`
  (warn + continue). Step 3 (3-year MTGTop8 backfill) is reachable again for the first time since
  ~2026-07-26.
- **Backfill crash root-caused + fixed** (`logs/backfill_mtgtop8_2026-09-20.log`: `ValueError: I/O
  operation on closed file`): module-level `sys.stdout = io.TextIOWrapper(sys.stdout.buffer)` in
  `fill_database.py` orphaned the previous wrapper -> GC closed the shared buffer. Now
  `_force_utf8_stdio()` uses `reconfigure()` in place. Same bug broke pytest collection of any
  test that imports `fill_database`.
- 8 new tests (`tests/test_scryfall_bulk_download.py`); suite **527 passed, 1 failed** -- the 1 is
  pre-existing (see below).
- `.gitignore`: `data/preferences.json.bak-*` (config-repair backups; `data/*.json` did not match
  the `.bak-` suffix and the repo is public) + `_claude_probe*.py`.
- **Bug 1 shipped (second commit):** `db/helpers.py::load_active_formats` is the ONE format
  decision; both drivers delegate; every defaulted case prints a loud
  `[prefs] WARNING: ... DEFAULTING to standard only. Modern/Pioneer will not be scraped.` line.
  **Root cause of the missing key found + fixed:** `gui/state.py::UIState._save_now` merged its
  launch-time snapshot over the disk file (reverting a freshly saved Settings format selection on
  the next UI-state save -- reproduced) and wrote a `ui_state`-only file when the file was
  unreadable at both load and save. UIState now owns only `ui_state`. `run_fill_from_prefs.py`
  stdout double-wrap fixed too. 11 tests; suite **538 passed, 1 failed** (same pre-existing).
- **Bug 3 / CHAPIN Task 1 shipped (third commit):** per-format freshness guard.
  `db/helpers.py::normalize_event_date` + `SQL_NORM_DATE` (ISO out for both stored shapes;
  `deck_ev.py` refactored onto it, byte-identical). `analysis/data_health.py::format_freshness`
  (fresh/stale/dead from the rows that exist, 0.7s on the live DB). Dashboard chip next to the
  format combo + red dead-data banner on every panel and the chart. `scrape_state.json` per-format
  via Qt-free `db/scrape_state.py`; the 6AM driver now records per-format outcomes (it never wrote
  scrape state before). The `test_is_all_formats` failure is FIXED -- it was the matches-fallback
  trend filtering `format='all'` literally, not a date bug. Suite **568 passed, 0 failed**.
  Live: Pioneer dead (134d); Modern/Standard/Legacy fresh but all stop at 09-13 (Pauper 09-19).

### Pick up here (in order, per `docs/prompts/DATA_PIPELINE_FIXES.md` + `CHAPIN_METRICS.md`)

0. **Test-suite hygiene landed 2026-09-21 (all in `tests/conftest.py`):** every test cancels leaked UIState
   timers, and real network access is BLOCKED at DNS unless `@pytest.mark.network` (a backfill test with
   an unstubbed `_get` scraped 20 real Vintage events into the live DB before the guard existed -- kept,
   they are complete and correct). Whole-event rollback in `backfill._process_event`; 25 zero-deck /
   card-less mtgtop8 events (22 from the 04:20 blip, 3 older) deleted so they get re-fetched.
   ~~Minor: empty `logs/gui_crash_<date>.log` headers per suite run~~ FIXED 2026-09-21: `tests/test_crash_handler.py`
   monkeypatched `_LOG_DIR` to itself (no-op); now `tmp_path`, with an assertion that the header lands there.
1. **FULL backfill RUNNING since 2026-09-21 ~07:05** (`logs/fill_database_2026-09-21_full.log`, cap raised to
   200k for that process, 1.5s rate unchanged; expect many hours). Also fixed before launch: year ended
   after 2 pages of known events (Modern 2026 Jan-Aug never fetched) -> now ends only on cutoff / empty /
   repeated page. Baseline 06:55: standard 4071 / modern 1041 / legacy 616 / pioneer 411 / pauper 376
   events; mtgtop8 by year: modern 2026+2023 only, pioneer/legacy/pauper 2026 only.
1b. (history) the 04:20 run ended at 04:58 -- DNS blip, 4 formats at +0, exit 0 (now fixed to
   retry + INCOMPLETE/exit 2). Modern got +101 events before it. RELAUNCH after the 06:00 pipeline.**
   `YEAR_META` was wrong for Pioneer/Modern/Legacy 2022-2025 and lacked pauper/vintage -> the next run is
   the FIRST that can actually fetch 2023-2025 history for those formats (expect large deltas). When it
   finishes, verify with
   `--counts` + `--freshness-only` and the per-format events/decks diff (baseline in 9/21 part 2 above),
   NOT the exit code. Then re-check: Pioneer freshness, Modern `_default_field_shares` (EV tab),
   dashboard Cascade visibility on Modern.
2. ~~Bug 1 code work~~ DONE 2026-09-20 (see above).
3. ~~Bug 3 = CHAPIN_METRICS Task 1~~ DONE 2026-09-20 (see above).
4. ~~CHAPIN_METRICS Tasks 2+3~~ DONE 2026-09-21. **Task 4 -- counts VERIFIED 2026-09-21, ingest BLOCKED on key:**
   `ingest_strategy_docs.py --counts` = **1,495 chunks** (1,137 Chapin + 358 from the rest of the corpus); the 11
   `chapin_*_rules_reference.md` files chunk to **1,137** over 847 `##` rules, metadata
   `doc_type='rules'`, `archetype='chapin_<domain>'` as designed. (`chapin_archetype_` = rules,
   `chapin_archetypes_` = profiles -- distinct, not a duplicate.) The real ingest needs a Pinecone
   key in `config.ini [pinecone] api_key` (empty; never present -- see 2026-06-19 note). No code change.
8. ~~EV field-share fallback~~ DONE 2026-09-21: `_default_field_shares()` -> `(shares, source)`;
   falls back to matches-derived shares (`conversion_by_archetype`, 14d) when the decks window is
   empty; `compute_deck_ev` reports `field_source` (explicit | decks-14d | matches-14d), shown in the
   EV widget subtitle. 4 tests. (Live Modern already resolves via decks-14d again now that the
   backfill is landing events.)
6. ~~Date-normalization sweep~~ DONE 2026-09-21: 14 SQL sites + 2 Python copies -> `SQL_NORM_DATE` /
   `normalize_event_date`, every neighbouring literal to ISO; dead `field_optimizer._legacy_unused_*` (191 lines)
   deleted; `search._deck_search_sql()` extracted. `tests/test_date_normalization_sweep.py` (19) incl. a multi-line-aware guard.
   Live-DB old-vs-new = 0 diffs (events/matches/guides); variant A on guides would be 752/754 wrong.
   Remaining `instr(` hits are a census count (`data_health_report.py:79`), not keys.
   ~~Known: `test_generation_is_deterministic` flaky while a scrape writes~~ FIXED: one `BEGIN` read snapshot; plus the
   live-DB guard in conftest (`@pytest.mark.live_db` opt-in, 21 tests) -- 15 tests were silently reading the live DB.
7. **Melee recency check:** Modern/Standard/Legacy match rows all stop at 2026-09-13 while Pauper
   reaches 09-19 (matches the nightly "meta shifts: 0 since 09-14"). Run
   `python -m scrapers.mtgmelee_scraper --format modern --pages 3` and `--counts`; if 09-14..09-19
   events exist on melee but not here, the scraper's paging/date window is the suspect.
5. ~~Stdio sweep~~ DONE 2026-09-21 (6 sites incl. `mtgmelee_scraper.py` + `sync_archetypes.py`;
   AST hygiene test guards the tree).

**Data state (freshness report, 2026-09-20 12:04):** Modern 11,218 match rows in 2026-09 (config fix
worked); Standard thin (397 Sep / 292 Aug / 0 Jun); **Pioneer zero `matches` since 2026-05** even
after a 20-page melee pass -- melee has nothing for it; MTGTop8 (step 3) untested for Pioneer.
`scrape_state.json` still says `last_status: ok` from 2026-08-29 -- exactly the Bug 3 problem.

---

## 7/12 session (shipped — Storage groupbox fix + first real-launch verification of the GUI arc)

- **Storage groupbox wired in** (`gui/tabs/settings.py`, one line): the "Storage" panel
  (DB stats + Collect More Data / Refresh / Scan Duplicates) had NEVER rendered since
  creation — now sits between Auto-Update and ML Models inside the scroll area. Slots
  audited: all click-only, nothing fires at construction. 5 new tests; suite **520
  passed, 2 skipped**.
- **Live GUI pass (real desktop pixels, first since the arc shipped): 7/7 PASS** —
  maximized launch, labeled Top stat matching Popular #1, auto-rendered Charts/Matchup,
  header tooltips, faded low-N cells, clean deck names + grouped decklist pane w/ curve,
  question-card drills, Storage visible. Two watch items: card-image tooltip shows
  "Image not available" (no image cache in run env — verify once cache is warm);
  decklist-pane color pips not visually distinct (minor GR-6 presentation nit).
- Low-N pasted-cell fading confirmed KEEP (user decision 2026-07-12): pasted data has no
  match count → renders faded by design.

Last updated: 2026-09-22 (Storage-groupbox orphan fixed + private-corpus gitignore guardrail)

---

## 9/22 session (shipped — Wave C follow-up: Storage groupbox + corpus guardrail)

- **Storage groupbox orphan FIXED** (the open find from Wave C). `gui/tabs/settings.py::_build_ui`
  built `store_box` (storage label + Collect More Data / Refresh / Scan Duplicates), gave it a
  layout and wired all three buttons, but never called `outer.addWidget(store_box)` — so it was
  orphaned, garbage-collected when `_build_ui` returned, and had **never rendered in any release**.
  Fix is that one line. `_refresh_storage()` was already being called (settings.py:312), so the
  label populates with no further wiring.
- **Test pin flipped.** `tests/test_settings_deck_analyzer_scroll.py::_SETTINGS_GROUPBOX_TITLES`
  previously *documented* the bug by excluding "Storage" from the expected set; it now includes it,
  so the pin asserts the fix. +3 new tests: tree membership (parented into the scroll content),
  all three buttons reachable + `receivers(clicked) > 0`, and the label off its "Loading…"
  placeholder. **Falsifiability verified**: reverting the single `addWidget` fails all 4.
- **Private-corpus gitignore guardrail.** This repo is public and had *no* rule covering the
  paraphrased strategy corpus — `.gitignore` covered only 3 scryfall/rules files. Added
  `data/rules_reference/chapin*`, `data/rules_reference/*_rules_reference.md`, `data/corpus/`,
  `data/private_corpus/`, verified with `git check-ignore -v` against real probe files. Nothing
  had leaked (the directory is empty); this is preventive, prompted by cross-repo corpus work.
- **Suite in a fresh Linux container: 498 passed, 5 skipped, 14 failed, 3 errors.** The 14+3 are
  **environmental, not regressions** — verified by stashing the change and re-running: baseline is
  identically 14 failed / 3 errors / **495** passed. Causes: no `data/mtg_meta.db` in the container
  (`sqlite3.OperationalError: no such table: untapped_entries` etc.) and a missing `mcp` submodule
  for `fastmcp`. Net effect of this change = +3 passing.
- Container setup needed to run the GUI suite on Linux: `libegl1 libgl1 libxkbcommon0 libdbus-1-3`,
  then `pip install -r requirements.txt` **with `--ignore-installed PyJWT`** (a Debian-owned PyJWT
  aborts the whole install otherwise, silently leaving matplotlib/numpy/thefuzz missing).
- **Test pollution FIXED (same session):** `tests/test_heatmap_low_n_tint.py` wrote its render
  check to a hardcoded `C:/temp/gr8_lowN_render_check.png`. The comment's stated intent is "NOT
  into the repo working tree", which `C:/temp` satisfies on Windows — but on Linux that string is
  a *relative* path, so it created a literal `C:/` dir inside the repo (untracked, and it would
  hit the ubuntu-latest CI checkout too). New `_debug_png_dir()` helper keeps `C:/temp` on Windows
  (preserving the runbook screenshot convention) and uses `tempfile.gettempdir()` elsewhere.
  Verified: 14/14 pass, no `C:/` dir created, PNG still written (11K in /tmp).
- **LAUNCH-BLOCKING BUG FOUND AND FIXED — the app would not start without Untapped data.**
  Chasing the segfault below led to the real defect. Every untapped_* table and view
  (`untapped_entries`, `untapped_snapshots`, `untapped_replays`, `untapped_sideboard_plans`, the
  `v_untapped_*` views) is created by `scrapers/untapped_mythic_scraper.py`, **not** by
  `db.database.init_db` — verified: `init_db()` creates 8 tables and `untapped_entries` is not one.
  `LadderMetaTab.__init__` calls `refresh()` eagerly (ladder_meta.py:38) →
  `get_mythic_archetype_rollup()` → `sqlite3.OperationalError: no such table` → propagates out of
  `MainWindow._build_ui` (main_window.py:559) → **MainWindow raises, the app never opens.** Anyone
  with a DB but no Untapped pipeline run (fresh clone, new teammate) was locked out entirely. Our
  own machine has the table (pipeline running since 2026-05-12), which is why it was never seen.
  Fix = `_empty_if_untapped_tables_missing` decorator on all 8 DB-touching functions in
  `db/untapped_queries.py`, returning an empty dict/list. **Deliberately narrow: only
  "no such table" is swallowed** — a corrupt DB still raises `DatabaseError` (pinned by test), so
  real data loss stays loud. Verified on a purpose-built fresh DB: pre-fix `LadderMetaTab` and
  `MainWindow` both raised; post-fix both construct and the app launches.
  `tests/test_untapped_missing_tables.py` (10 tests) pins all three properties; 9 of 10 fail with
  the decorator stripped.
- **The 12 remaining failures + 3 errors are environmental — verified, not assumed.** Enumerated:
  11 in `tests/test_mcp_server.py` (needs the `mcp` submodule for `fastmcp` plus a populated DB),
  3 in `tests/test_gr4_empty_on_open.py` (`*_nonempty_on_first_show` — asserts rows are present),
  1 `tests/test_is_all_formats.py::test_regression_archetype_trend_all_returns_data` (asserts the
  trend query returns data). All of them assert NON-EMPTY results, which cannot hold in a container
  with no tournament data. The two MainWindow min-height tests that used to sit in this bucket are
  now passing — they were the launch bug, not the environment.
- **The intermittent SEGFAULT was a SYMPTOM of the above, and is resolved.** Under offscreen Qt on
  Linux the full suite hard-crashed in `tests/test_gr3_chart_chrome.py` on ~30-50% of runs while
  passing 12/12 in isolation. Mechanism: the aborted `MainWindow` construction above left
  `EventHubTab`'s MTGO worker running and unreferenced (`win` is assigned OUTSIDE the `try` in
  `test_event_optimizer_scroll.py`, so `_quiesce_mainwindow` never ran), and its queued
  `finished`/`error` lambdas — which capture `self` and touch `self._refresh_mtgo_btn` — fired into
  freed memory on the next `app.processEvents()`, which is `_make_canvas` line 125 in the gr3 test.
  With construction no longer aborting, the leak cannot occur. Post-fix: **5 consecutive clean
  full-suite runs** (510 passed each), against a pre-fix crash rate of ~30-50%. Caveat kept
  deliberately: 5 clean runs is ~8-17% likely by chance at that rate, so the mechanistic argument
  (root cause removed) carries the claim, not the run count alone.
- **Worker-lifecycle hardening SHIPPED + launch-path audit CLEAN (2026-09-22, follow-up).**
  Three gaps of the same family closed:
  (1) all six `_done` worker callbacks in `gui/tabs/event_optimizer.py` now carry
  `@_skip_if_widgets_deleted` — a worker result landing after teardown was raising
  `RuntimeError: wrapped C/C++ object ... has been deleted` straight out of the Qt callback
  (caught empirically at `event_optimizer.py:316`, `self._deck_combo.blockSignals(True)`);
  narrow by design, only the "has been deleted" RuntimeError is dropped, genuine ones still raise.
  (2) `_all_workers_idle` now scans EVERY attribute ending in `_worker`, not just the literal
  `_worker`/`_workers` names — it was reporting "idle" while `EventHubTab._mtgo_worker` ran.
  (3) `win = _build_mainwindow_offscreen()` moved INSIDE the `try` (both MainWindow tests), so a
  construction failure can no longer skip `_quiesce_mainwindow` and leak started workers.
  Verified: the exact in-process harness that died now constructs + tears down 17/17 tabs with no
  unhandled RuntimeError. `tests/test_worker_callback_after_teardown.py` (5 tests) — 4 pin the
  decorator's semantics, 1 pins that every `_done` is actually decorated (that one fails if a
  future callback is added unguarded).
- **Launch audit is now a PERMANENT test, not a one-off.** `tests/test_fresh_db_launch.py` (19
  tests) builds a fresh `init_db()` database and constructs every tab plus the full MainWindow, so
  the untapped_entries class of bug fails in CI instead of on a user's machine. Falsifiability
  verified: strip the untapped guard and exactly `LadderMetaTab` + `MainWindow` fail while the other
  15 tabs still pass. Includes a self-check test that points the probe at a nonexistent class, so a
  broken harness can't read as "every tab is fine". Runs in ~9s.
  Two probe-design traps worth remembering, both hit while writing it:
  (1) one subprocess for ALL tabs gets SIGABRT'd by Qt 6.10 before printing any verdict, so it is
  one subprocess PER tab; (2) the child MUST keep a reference to each widget it builds — dropping it
  lets Python collect the tab while its `DataLoadWorker` is still running, which also aborts (exit
  134) and looks identical to "this tab is broken".
- **Classic replay dialog retirement: BLOCKED, deliberately not done.** ROADMAP gates it on "Full
  has been the default ~1 week with no regressions", but the M2 AND M3 manual smoke checklists are
  still outstanding — the Full viewer has never been human-verified, so deleting Classic would
  remove the fallback for an unverified replacement. Also note the scope is UI-only:
  `analysis/replay_transcript.py::build_transcript` must stay regardless, because
  `gui/mtga_log_watcher.py:78` calls it for every completed match and the puzzle scene builder
  consumes that cache. Do the M2/M3 smoke first, then this is a small change
  (`gui/widgets/replay_transcript_dialog.py` + the split-button branch in `deck_match_history.py`
  ~line 701, plus a migration for anyone whose `tabs.match_history.replay_viewer_mode` is "classic").
- **Launch-path audit: NO other tab has the untapped_entries-class bug.** `init_db()` creates only
  7 real tables (bookmarks, card_data, cards, deck_cards, decks, events, guides), yet the app uses
  ~19 — so the obvious worry was more eager unguarded queries on scraper-created tables. Probed all
  17 tabs, each in an isolated subprocess, against a purpose-built fresh DB: **all 17 construct, and
  so does the full MainWindow.** The harness was validated against the known bug first (guard
  stripped -> `RAISE LadderMetaTab OperationalError @ db/untapped_queries.py:516`), so the all-clear
  is a real negative, not a blind spot. Why untapped was unique: the other non-core tables are
  created on demand via `ensure_table` helpers, while the untapped_* ones are scraper-only and
  queried through raw `sqlite3.connect`.

---

## 7/11 session (shipped — GUI polish Wave C: chart chrome / decklist pane / drill layout / min-height)

- **GR-3:** chart nav toolbar compact icon-only <=32px (objectName-scoped QSS, additive
  theme constants); every multi-series legend placed OUTSIDE the axes via shared
  `_place_legend()` (overlap with plot lines impossible by construction; multi-column at
  Top-N=20 so the axes don't collapse); Figure on `constrained_layout` (all 7 sticky
  `tight_layout()` calls removed — they silently disabled it).
- **GR-6:** Decklist sub-tab is now `gui/widgets/decklist_pane.py::DecklistPane` —
  Creatures/Spells/Lands/Sideboard groups with counts (read-only card_data lookups),
  mana-curve mini-bar, color pips, card-hover images; "(auto-imported <date>)" stripped
  from display (badge/tooltip instead), saved_decks rows byte-identical.
- **GR-7:** boardless scenes (drill_outs, empty queue) render a question-card layout —
  scene hidden, question panel ~97% width; board-having puzzles regression-tested
  (scene + card labels still render).
- **Min-height (added at Wave B gate):** EventWidget 763→321px, then the moved
  constraint chased into SettingsTab (~878→68) + DeckAnalyzerTab (~631→68) with the
  same QScrollArea wrap — **MainWindow minimumSizeHint 1460 → 746px** (fits 1366x768).
  The <=900 gate was a strict xfail while unmet, now a plain green assertion.
- Verification: independent verifier caught the min-height shortfall (pass=false), the
  extension closed it, independent re-verify green. Refute-council: GR-3/6/7 confirmed
  in letter AND spirit (seat re-rendered themed at 1200x700). Suite **515 passed,
  2 skipped, 0 xfailed** (+40 net this wave).
- **Pre-existing bug FOUND, not fixed (track it):** `gui/tabs/settings.py` builds a
  "Storage" QGroupBox (storage label + Collect More Data / Refresh / Scan Duplicates
  buttons) that is never added to any layout — it has NEVER rendered. Small fix; decide
  whether those buttons are still wanted.
- GUI polish arc COMPLETE: all 9 gripes from the 2026-07-10 live review closed with
  falsifiable gates. Handoff: `../harness/handoffs/mta-gui-polish-2026-07-10.md` (EXECUTED).

---

## 7/11 session (shipped — GUI polish Wave B: auto-load on open / heatmap headers / low-N tinting)

- **GR-4:** META>CHARTS auto-generates the last-used chart (fallback Meta Share) and
  MATCHUP DATA auto-loads cache (fallback Real Match Data) on first show — async, one-shot
  guarded, no double-fire on re-show. Source buttons unaffected.
- **GR-2:** matchup columns divide the full viewport width (0px dead gutter, 48px floor +
  scrollbar when cramped); headers middle-out-elided with guaranteed uniqueness
  (`gui/widgets/header_elide.py::elide_headers_unique`) + full-name tooltips. Legend row
  rebuilt on FlowLayout — HeatmapTab min-width ~1660px → ~520px. Known geometric ceiling:
  23 archetype names can't render in full at any window width; unique stubs + tooltips
  are the designed escape hatch.
- **GR-8:** `theme.winrate_bg_n(wr, n)` (additive; `winrate_bg`/`fg` untouched + pinned by
  test) alpha-ramps cell tint from floor 70 at N=0 to opaque at N≥20; "Matches logged: N"
  in every cell tooltip; low-N key added to the legend. Wilson-width approach tried and
  abandoned (~4 luminance units — too subtle).
- Verification: independent Opus verifier (9/9 gates) + 3-seat refute-council (0/3 refuted,
  seat re-drove the real MainWindow at 1200x700). Suite **472 passed, 2 skipped** (+31).
  Live captures via offscreen QWidget.grab (session was on the lock screen).
- Test-infra lesson (from GR-4's worker): Qt 6.10 makes QThread-destroyed-while-running
  fatal to the whole pytest process — tests constructing worker-spawning tabs must drain
  workers to completion before cleanup() (see `_quiesce` in test_gr4_empty_on_open.py).
- **Min-height root cause found (NOT fixed):** `gui/tabs/event_optimizer.py::EventWidget`
  (763px, un-scrolled) forces the app-wide ~1460px min-height through 3 levels of nested
  QTabWidgets. Suggested fix: QScrollArea wrap (pattern used in 8 other files). See
  bob run evidence `wave-b/min-height-diagnosis.md`; decide in Wave C.
- NEXT: Wave C (GR-3 matplotlib chrome, GR-6 My Decks decklist pane, GR-7 drill layout).

---

## 7/10-11 session (shipped — GUI polish Wave A: window sizing / labeled Top metric / grouped heatmap toolbar)

- Source: `../harness/handoffs/mta-gui-polish-2026-07-10.md` (9 screenshot-verified GUI
  gripes, 3 waves), driven by a /bob run on branch `bob/bob-20260710-231652-ed02`.
- **GR-1 (window sizing/truncation):** app opens maximized on first launch; window
  geometry persists via new `ui_state` keys (`WINDOW_GEOMETRY`/`WINDOW_MAXIMIZED`) and is
  clamped to connected screens on restore (off-screen rect -> maximize). Dashboard filter
  row wraps via new `gui/widgets/flow_layout.py::FlowLayout` — all five controls render
  fully at 1200x700. Win Rate panel archetype column no longer elided (stretch fix,
  1:2:1 panel split). `cleanup()` now flushes ui_state synchronously (force-quit path).
- **GR-9 (unlabeled Top metric):** summary strip now reads "Top meta share (<window>):
  <archetype> <pct>%" AND selects the true meta-share leader (max appearances) — the old
  code showed the best-placing archetype (points-sorted `standings[0]`), which was the
  actual source of the strip-vs-Popular contradiction.
- **GR-5 (heatmap toolbar):** 8 flat buttons grouped into labeled Sources | Analysis |
  Export clusters with separators; toolbar wraps between clusters at narrow widths (all
  buttons reachable at 1200px — caught by the refute-council, remediated same wave).
  Header "↻ Refresh" renamed "Reload Tab" so refresh semantics are unambiguous.
- Verification: independent verifier + 3-seat refute-council + live screenshots at
  1200x700 and maximized. Suite **441 passed, 2 skipped** (baseline 412 + 29 new tests).
- Known pre-existing (NOT fixed, folded into Wave B): heatmap legend row forces ~1660px
  min width; app min-height ~1460px exceeds short monitors.
- NEXT: Wave B (GR-4 auto-load-on-open, GR-2 heatmap headers, GR-8 low-N tinting),
  Wave C (GR-3 matplotlib chrome, GR-6 My Decks decklist pane, GR-7 drill layout).

---

## 7/03 session (shipped — Puzzle Trainer v0 Track T3: Glicko-2 puzzle ratings — v0 COMPLETE)

- **Puzzle ratings loop.** Every Solve-tab attempt is now a one-game Glicko-2
  match between the user and the puzzle (correct=win / incorrect=loss /
  partial=draw). New `puzzle_ratings` table + `get_rating`/`upsert_rating`
  (`db/puzzles.py`); `analysis/puzzles/rating_loop.py` **reuses**
  `analysis.ratings._update_rating` (no reimplementation), cold-starts each
  puzzle's mu from difficulty stars (`1500+(d-3)*150`), updates user + puzzle
  simultaneously. Solve tab session line shows `Rating <mu>±<phi> (+/-delta)`.
- **Gates green:** T3-G1 (user AND puzzle updates match a hand-built
  single-game `_update_rating` reference built from LITERAL inputs — proves
  wiring/scale/direction, not just determinism); T3-G2 (bit-exact write-through
  round-trip; next attempt continues from persisted rating). 11 unit tests +
  GUI smoke; full suite **412 passed, 2 skipped**.
- **Known limit (tracked):** rating farmable on re-attempt — IMPERFECTIONS
  `puzzle-rating-farmable-on-reattempt` (LOW; fix = first-attempt-only user
  update, Lichess-style, 1-2h).
- **Follow-on tracks (NOT v0 gates), pick next:** (A) T2 gauntlet real-opponent
  slice + no-untapped-blocker filter — the fuller "win from THIS position vs a
  real opp" ask (must first prove fork+drive of a two-player `TwoPlayerGameState`
  through `engine/match_runner.py::_resolve_combat`); (C) grind/stabilize
  puzzles (needs an evaluator-delta oracle, design first). Spec (now SHIPPED):
  `../harness/specs/2026-07-03-puzzle-trainer-v0.md`.

---

## TOP OF MIND

### 7/03 session (shipped — Puzzle Trainer v0, Track T1: outs-math drills)

- **Outs-math drill trainer.** New `drill_outs` puzzle category: hypergeometric
  "odds to hit an out" drills grounded in REAL decklists sampled from
  `mtg_meta.db` (house rule 8 — every drill stores its source-decklist
  attribution in `notes`). Three templates across all 5 difficulty tiers: raw
  single/multi-look, scry-1 keep-or-bottom, and compound two-out-class.
  `analysis/puzzles/drill_generator.py` + `scripts/seed_drills.py`
  (`python -m scripts.seed_drills --count 40 --replace`). 40 seeded.
- **New exact-number grader** (`analysis/puzzles/graders.py::grade_number`,
  `grading_mode="number"`). Fixes a real latent bug: fuzzy keyword matching
  false-positives on short numbers (`partial_ratio("38.7","...8.7%")→100`).
  The grader accepts the whole [exact, looks×outs-shorthand] band ±3pp, so a
  student who applies the taught shorthand isn't marked wrong. Verified it
  rejects the substring false-positive (1.63 vs 16.3 → incorrect).
- Solve tab gains a **"🎲 Outs math"** category filter. Boardless drill scenes
  render fine in the existing MTGA widget (verified headless).
- **Gates green:** T1-G1 solver vs independent sequential-product oracle AND
  scipy (100 cases, 0 mismatch); T1-G2 30 drills well-formed/grounded/
  deterministic. 29/29 puzzle-suite tests pass. Spec:
  `../harness/specs/2026-07-03-puzzle-trainer-v0.md`.
- **T2 miner shipped (goldfish slice).** Sim-mined "you have lethal this turn —
  find the line" puzzles. `mtg-sim/scripts/mine_lethal_puzzles.py` hooks a deck
  APL in goldfish, searches for a PLAY-DEPENDENT lethal (independent oracle =
  engine `run_combat()`+`has_won` on a fork; skips trivial on-board lethal),
  self-verifies each line replays, exports a `GameState->Scene` dict.
  `scripts/import_lethal_puzzles.py` ingests the JSONL into `puzzle_inbox`.
  Gates: T2-G2 **42 candidates/500 games**, T2-G3 byte-identical 2 runs, T2-G1
  replay-gated. **42 `find_lethal` rows now in puzzle_inbox.**
  - **PLAYABILITY: CLOSED.** Promote->Author now prefers an embedded scene from
    the inbox row's `evidence` (synthetic candidates), falling back to a cached
    replay for real matches (`_prefill_from_evidence` in `gui/tabs/puzzles.py`;
    new optional pre-fill kwargs on `PuzzleAuthorDialog`). Promote a `find_lethal`
    candidate from the Inbox sub-tab: the Author form opens pre-filled with the
    scene, a "you have lethal — find the line" question, the numbered mined line
    as the solution (self-grade), difficulty (4 if greedy misses it, else 2),
    and the line's cards as keywords. Human reviews/edits, Saves -> solvable in
    the Solve tab. Verified headless end-to-end (saved puzzle renders).
  - Caveats (in every candidate): puzzle truth = engine truth; goldfish = open
    board. Gauntlet (real-opponent) slice reuses the same pipeline + a
    no-untapped-blocker filter.
- **Still deferred:** T3 Glicko-2 puzzle ratings.
- **⚠ OPS — MTG_META_DB machine env var points at the dead `D:\mtg-data`.**
  `D:` was a temporary movie drive, now gone; the live DBs are on
  `E:\mtg-data` (config.ini already agrees). Added a **User-scope** override
  (`MTG_META_DB` / `MTG_META_ARCHIVE_DB` → `E:\mtg-data\...`) that wins for
  future launches without admin. **The stale Machine-level vars still exist**
  and need an elevated shell to clear:
  `setx /M MTG_META_DB "E:\mtg-data\mtg_meta.db"` (and `..._ARCHIVE_DB`), or
  delete them so config.ini is the single source of truth.

### 6/18 session (shipped — CI hardening, on `main`)

- The `self-hosted` CI jobs were never functional: they only fired on `pull_request` (this repo merges locally), and the runner's Python was bare (no pip/PyQt6, `MTG_META_DB` unset). `gui-imports` is now a hosted `ubuntu-latest` job that runs on **push**, installs deps + PyQt6 + Qt libs, and imports the GUI modules headless (`QT_QPA_PLATFORM=offscreen`, Python 3.12). `predictions-gate` was removed (needs the local DB).
- **Local dev env: FIXED 2026-06-18.** A 6/16 event (same day as the restart) wiped pip + all project deps from both Python 3.13.14 installs (`C:\Program Files\Python313` all-users + the per-user one), leaving only an unrelated PDF tool's 5 packages. Restored without admin via `python -m ensurepip --user` then `pip install --user -r requirements.txt PyQt6` into the shared 3.13 user-site (`%APPDATA%\Roaming\Python\Python313\site-packages`), which is on the import path of both installs. Verified: GUI modules import + **355 tests green**. Root cause of the wipe itself not identified; no evidence it's a recurring process.
- **Optional cleanup:** the self-hosted GitHub Actions runner service for this repo is now unused and can be unregistered if desired.

### 6/11 session (shipped — `feat/mcp-server`)

- **MCP server over the meta DB** (`mcp_server/`). FastMCP/stdio, four read-only agent-callable tools wrapping `analysis/win_rates.py`:
  - `list_decks(format, limit)` — discovery: ranked decks + meta share + win rate.
  - `get_matchup(deck, opponent, format)` — one pairing's win rate.
  - `get_field_position(deck, format)` — meta rank + best/worst matchups + overall WR.
  - `search_matchups(min_win_rate, max_win_rate, format)` — pairings in a win-rate band.
- **Provenance is the core design decision:** real melee.gg match WR vs a placement-based proxy are different signals; every result carries a `source` field, prefers real data, preserves the data-quality notes. `get_field_position` best/worst use real matchups when available (Boros Energy → Breach decks ~27-32% over real samples).
- **Self-correcting deck names:** unknown name → structured `deck_not_found` with fuzzy suggestions via `analysis.archetypes.normalize` (e.g. `Borós Enrgy → Boros Energy`).
- Pure logic in `mcp_server/tools.py` (tested), thin `@mcp.tool` wrappers in `mcp_server/server.py`. `mcp>=1.27` in requirements. 9 tests; full suite **347 green**. README = `mcp_server/README.md`.
- **Registered** at project scope (`.mcp.json`). **TODO (user):** open `claude` in this project, approve the `mtg-meta` server once, run `claude mcp list` to confirm `✔ Connected`, then ask a real question (live stdio spawn is the one link not yet exercised end-to-end).
- **`search_strategy_docs(query)` — CODE-COMPLETE 2026-06-19 (`feat/strategy-doc-search`), LIVE-UNVERIFIED.** Semantic search over `../mtg-sim/docs/` (17 docs → 284 chunks) via Pinecone integrated inference. Built offline TDD: `mcp_server/strategy_search.py` (chunking + shaping), `pinecone_index.py` (lazy adapter), `config.py` ([pinecone] in config.ini), `scripts/ingest_strategy_docs.py`, `@mcp.tool` wrapper w/ graceful `index_unavailable`. 382 tests green. **BLOCKED on a Pinecone API key** — the connectivity spike + live ingest/query acceptance gate (Task 0 + Task 7) never ran, so the real Pinecone SDK calls are unexercised over the network. (2026-06-19 mitigation: validated SDK method names/signatures by introspecting installed `pinecone 9.1.0` — caught + fixed a real `upsert_records` positional-arg-order bug; calls now keyword-only. The `search(query={inputs,top_k,filter})` form is documented but still live-unconfirmed.) **TO FINISH (anyone with a key):** add key to `config.ini [pinecone]` → `python scripts/ingest_strategy_docs.py` → `pytest tests/test_strategy_search_live.py` (expects "double strike delirium prowess" → Izzet Prowess audit). Plan: `docs/superpowers/plans/2026-06-19-strategy-doc-search.md`.


### 6/4 session (shipped — `feat/event-finder-ux`, awaiting merge)

- **Event Finder UX overhaul** — eight bite-sized commits on `feat/event-finder-ux`:
  1. Pure helpers (`filter_by_date_window`, `time_sort_key`, `google_maps_url`) — module-level in `gui/tabs/event_finder_tab.py`, fully unit-tested.
  2. `scrapers/event_finder.py::_format_event` now exposes `start_iso`, `weekday`, `time_str` (local tz, e.g. "6:00 PM"), `format_id`, `city`, `state`. GraphQL query gains `venue { city state }`.
  3. Radius options grow to include **300 mi**; API `limit` raised from 200 → 500.
  4. Five new `gui/state_keys.py` constants (`EVENT_FINDER_ZIPCODE/RADIUS/EVENT_TYPE/FORMAT/DATE_WINDOW`).
  5. `_populate_table` rewritten to use `DateItem`/`SortItem` with `SORT_ROLE` so Distance/Entry sort numerically (no more "100 mi before 25 mi"); Date displays "Sat Jun 7" but sorts by `YYYYMMDD`; Time column added; RCQ rows get a subtle row-background wash instead of a foreground tint.
  6. New **"When"** combo (`Next 2 wk / 4 wk (default) / 8 wk / 6 mo / All upcoming`); filter applied client-side after the GraphQL fetch; status line includes the When label.
  7. `showEvent`-based UIState hydration with `blockSignals(True)` and per-widget write-back handlers — filters survive across launches.
  8. Right-click on a result row → **Open event page** + **Open in Google Maps** (built from store + `venue.city`).
- **Test count:** 26 new tests in `tests/test_event_finder_ux.py`. Full suite **328/328 green**. Zero regressions on existing tabs.
- **Plan:** `docs/superpowers/plans/2026-06-04-event-finder-ux-fix.md`. **Spec:** `docs/superpowers/specs/2026-06-04-event-finder-ux-fix-design.md`.

### Suite HANG root-caused: a modal dialog in test_crash_handler (2026-09-22)

**Final verified numbers (fresh container, post-fix): 557 passed, 5 skipped, 12 failed, 3 errors
in 154s — completes cleanly, no hang, no segfault.** 534 + 14 (Basic/Pro) + 9 (Dashboard) = 557.
The 12+3 remain the enumerated environmental set and are unchanged from before this session's work.


The full suite began hanging — not failing — partway through. Root cause was **not** the
obvious one, and two earlier theories were wrong (process contention; a leaked
`sys.excepthook` — `MainWindow` never touches `excepthook`).

`gui/crash_handler.py::_exception_hook` finishes with:

    if QApplication.instance() is not None:
        QMessageBox.critical(None, "Unhandled exception", ...)

`QMessageBox.critical` is **modal** — it blocks until a button is clicked, which never happens
headless. `tests/test_crash_handler.py` calls `_exception_hook` directly, so whether it
terminated depended entirely on whether an earlier test file had left a `QApplication` alive.
Nothing alphabetically before `test_crash_handler` ever created one, so it passed **by accident
of ordering**. Adding `tests/test_basic_pro_disclosure.py` ("b" < "c") put a QApplication in
place first and the suite wedged.

Fixed in `tests/test_crash_handler.py` with an autouse fixture that no-ops
`gui.crash_handler.QMessageBox.critical` — patched as imported INTO crash_handler, so it is
independent of Qt initialisation and of test ordering. Verified: the exact pair that hung at
150s now completes in ~30s (17 passed).

**Lessons worth keeping:**
- A hang is much worse than a failure — it looks identical to "still running". Anything that
  calls a GUI code path directly should neutralise modals.
- Cross-file interaction checks must consider **alphabetical neighbours**, not just topically
  related files. The earlier check paired the new tests with heatmap/scroll/dashboard and so
  missed `test_crash_handler.py` entirely.
- `QMessageBox.critical`/`warning`/`information` anywhere reachable from a test is a latent
  wedge; grep for them before adding a file that creates a QApplication early in the alphabet.

### Basic/Pro progressive disclosure — SHIPPED BUT UNVERIFIED + UNTESTED (found 2026-09-22)

`9e6bcda` (2026-07-01) shipped **Basic/Pro progressive disclosure + a META tab reorder** to
`main` — 365 lines across `gui/main_window.py`, `state_keys.py`, `tournament_prep.py`,
`calibration.py`, `event_optimizer.py`, `hypotheses.py`, `predictions.py`. Until 2026-09-22 it
appeared in **none** of CLAUDE.md / NEXT_STEPS.md / ROADMAP.md, so a feature that changes which
tabs users see was invisible to anyone reading the docs. Now described in CLAUDE.md §6.

Two things are still open, and they are independent:

1. **Visual check never done** — its own commit message says "visual check pending".
2. ~~**Zero automated test coverage**~~ — **CLOSED 2026-09-22**:
   `tests/test_basic_pro_disclosure.py` (14 tests) now pins `_PRO_TAB_LABELS` membership,
   `_is_existing_user()` across five cases (no DB file / bare DB / empty tables / a row in
   either table — and that the check never *creates* a DB), Basic hiding and Pro showing every
   Pro tab, `_path_has_pro_part`, toggle + banner-dismissal persistence, and the
   **META order across a full Pro→Basic→Pro round trip**. Falsifiability verified by reversing
   `_meta_pro_tabs`: exactly one test failed (the round-trip order one), the other 13 unaffected.
   Latent fragility this surfaced and now guards: the round trip only preserves order *because*
   all four META Pro tabs sit contiguously at the end — `_add_pro_tabs` re-adds with plain
   `addTab`, so inserting a Basic tab after a Pro one would silently reorder META on every
   toggle. Cost: ~34s (seven MainWindow constructions); cross-file Qt/palette leakage checked by
   running it alongside `test_heatmap_low_n_tint` / `test_event_optimizer_scroll` /
   `test_settings_deck_analyzer_scroll` — 47 passed together.

**Visual-check checklist (do on next GUI launch):**
- [ ] Existing install (has saved decks / match log) opens in **Pro** — no visible change,
      all of LADDER / SIMULATE / PREDICTIONS / CALIBRATION present in META, HYPOTHESES in
      Tournament Prep.
- [ ] META order reads CHARTS · MATCHUP DATA · LADDER · SIMULATE · PREDICTIONS · CALIBRATION
      (LADDER now sits ahead of PREDICTIONS — the reorder half of the commit).
- [ ] Click **Basic** → those five disappear, no crash, the current tab stays valid.
- [ ] Click **Pro** → all five come back **in the order above**, not appended at the end.
- [ ] In Pro, sit on LADDER, switch to Basic, close and relaunch → app lands on a *visible*
      tab, not a hidden one (`_path_has_pro_part` guard).
- [ ] In Basic, Ctrl+K → jump to a Pro tab (e.g. "Ladder") → auto-switches to Pro and lands
      on it.
- [ ] Basic/Pro choice survives a restart (`global.ui_level`).
- [ ] Dashboard "First 3 things to try" banner: all three links navigate; dismiss it; relaunch
      → stays dismissed (`global.dash_banner_dismissed`).
- [ ] **Fresh-install path** (the only one needing a throwaway DB): with no saved decks and no
      match log, first launch opens in **Basic** with the banner showing.

### Manual GUI smoke still pending the user (Event Finder)

Launch app → Tournament → Event Finder. Enter zipcode, try 300 mi RCQ. Confirm: (1) Distance column header click sorts numerically (25 before 100); (2) Time column shows local-tz times; (3) Date column reads "Sat Jun 7" and sorts chronologically; (4) RCQ rows tinted; (5) "When" combo narrows results; (6) right-click row → Google Maps opens to the store; (7) close + relaunch app, filters restored. Plus the *still-outstanding* M2/M3/M4 replay-viewer smoke from the 5/24 + 5/25 sessions.

### 5/22 session (shipped)

- **MTGA watcher auto-caches replay transcripts** — `gui/mtga_log_watcher.py::_build_missing_transcripts` runs after every successful parse and once at startup as a backfill pass. For every completed match (`match_result != ""`) present in the current `Player.log` / `Player-prev.log` rotation window that doesn't already have `data/match_replays/<arena_match_id>.json`, it eagerly calls `analysis.replay_transcript.build_transcript`. Replay JSON becomes durable BEFORE MTGA rotates the raw lines away (the silent failure mode that caused the user to lose a replay they tried to view). Status surface: `cached N replay transcript(s)`. 31/31 mtga+watcher+replay+match_log-related tests green; no API changes; no regression. Cost: O(N · log_size) per tick (~1-2s per match in the warmup; live ticks usually 0-5 matches).

### 5/22 session (shipped, end of day)

- **Replay-viewer M1: event-stream data layer** — `analysis/replay_events.py::build_event_stream` walks Player.log/Player-prev.log and emits a flat events[] list (~30 normalized kinds) plus a match_meta header (event_name, winner, per-game decklists with sideboard diffs, key_events_by_turn). Cache header self-describes via schema_version + capabilities; consumers auto-trigger force_refresh when required capabilities aren't present. Watcher (`gui/mtga_log_watcher.py::_build_missing_transcripts`) invokes both builders so new caches land complete. CLI dump tool at `scripts/replay_event_dump.py`. 25+ new tests covering all M1 acceptance gates: round-trip invariant, phase coverage, priority sequencing, board diff validity, revealed_cards capture (scry tops/bottoms + surveil_top + surveil_gy), shuffle_cause capture, per-game decklist tracking, cache merge preserving classic keys, auto-rebuild on missing capability. Zero GUI changes — classic dialog still ships unchanged. Data contract for the future Odds Engine is locked in.

### 5/24 session (shipped)

- **Replay-viewer M2: full-depth viewer window** — `gui/widgets/replay_viewer_window.py` (QMainWindow) + Qt-free `gui/replay_view_model.py`. Built subagent-driven over 14 TDD tasks on branch `feat/replay-viewer-m2`. Left timeline tree (Game→Turn→Phase→Step→Event, variable depth) + lazy `QAbstractTableModel` event table + kind-filter chips (8 groups; Priority/Raw off by default) + `QSortFilterProxyModel` substring search + right detail tabs (Event Details / Stack / read-only Notes) + card preview (via `card_image_cache`) + Jump-To-key-events menu + nav buttons (◀◀ ◀ ▶ ▶▶). Match History "▶ Watch" is now a split `QToolButton`: **Watch (Full)** opens the new window, **Watch (Classic)** opens the legacy dialog; last-used mode persists in `tabs.match_history.replay_viewer_mode`. Non-modal window with `WA_DeleteOnClose` + reopen guard. Search-vs-filter split locked (chips rebuild source `visible_seqs`; search is proxy-only). Board panel = M3 placeholder; speed/Animate = M5 placeholders; Notes persistence = M4. 35 new tests (16 window offscreen-Qt + 19 view-model headless); **270/270 green**. Plan: `docs/superpowers/plans/2026-05-23-replay-viewer-m2.md`. **Manual GUI smoke still pending the user** (visual click-through — see checklist below).

- **Manual smoke checklist for M2 (do on next GUI launch):** Decks → My Decks → Tokyo Prowess (id 17) → Match History → pick a match with an `arena_match_id` → ▶ button enables. Click main button → Full viewer opens; tree expands to events; clicking a row updates Event Details + Stack + preview; nav buttons move the cursor; kind chips show/hide rows; search narrows; Jump-To lists key events. Dropdown → Watch (Classic) → legacy dialog still opens; reopening the split button defaults to Classic (mode persisted). Close + reopen Full → no crash, no dup window. A rotated-out match → graceful "Match not found" message.

### 5/25 session (shipped)

- **Replay-viewer M3: board state panel** — `analysis.replay_events.replay_board_at(events, seq)` reconstructs per-game zones from `board_diff` (resets on `game_num` change since the M1 extractor doesn't reset instance tracking across games; never stored to disk). `gui/widgets/replay_board_panel.py::ReplayBoardPanel` renders a two-row board (opp top / you bottom): life + mana + Hand/Lib/GY/Exile counts + battlefield thumbnails via `card_image_cache`, accent highlight on the current event's card, **Show Board Changes** highlights the current event's `board_diff` instances, hover shows the full Scryfall image via the new widget-agnostic `card_tooltip.install_card_hover`. Driven from `_select_seq` (seq-memo'd; resets on reload). Built subagent-driven over 5 TDD tasks on branch `feat/replay-viewer-m3`; 14 new tests; **285/285 green**. Plan: `docs/superpowers/plans/2026-05-24-replay-viewer-m3.md`.
- **DEFERRED from M3 (not in the M1 data contract — would need an extractor extension):** tap-state rotation, +1/+1 counters, attached auras, combat highlighting (opp combat absent from `events[]` — only your-side `attack_declared`/`block_declared` exist), lands/creatures split (needs `card_data` type lookup), hand thumbnails. Candidate "M3.5" extractor extension + re-extract, or fold the renderable bits into M4.
- **Manual GUI smoke still pending the user (M2 AND M3):** the M2 checklist above PLUS, in the Full viewer, confirm the board panel renders below the event table (two rows, life/mana/counts + battlefield thumbnails), updates as you scrub, highlights the current card, hover pops the full image, Show Board Changes works, and a game-2 event shows only game-2 permanents.

### M1 data-quality follow-up (surfaced by M3's final review on real data)

- **[2026-06-16 UPDATE: the game_num/no-scoping half is FIXED — `feat/replay-match-scoping`, commit d8963c4. Corrected root cause below was incomplete: `build_event_stream` never scoped to `arena_match_id` at all (every replay held all matches from BOTH logs; two matchIds gave byte-identical 6138-event output), so the oscillation was a symptom. Only the zone-sparseness half remains open.]** **`build_event_stream` game_num oscillation + non-battlefield zone sparseness.** On a real 15,929-event cached replay, `game_num` cycles non-monotonically (1→2→3→1→2→3…) within a single match — consistent with the extractor walking `PLAYER_LOG` + `PLAYER_PREV_LOG` in one pass without resetting per-match state at the file boundary (the same match appears in both rotation files). Separately, `board_diff` tracks hand/library/graveyard/exile too sparsely to give accurate per-seat counts (they read ~0 mid-game). Battlefield reconstruction IS correct (verified). Impact: M3's board panel hides the Hand/Lib/GY/Exile counts (shows only Life/Mana/Battlefield) until this is fixed; `replay_board_at` resets on any `game_num` change (not `>`) to stay correct despite the oscillation. Fixing the extractor (dedupe/segment the two logs per match + fuller zone enumeration) would unlock reliable zone counts AND is the same data-layer work that unlocks the deferred tap/counters/auras. Worth doing before M-future Odds Engine, which depends on accurate zone/library state.

### 5/25 session (shipped) — M4 review annotation

- **Replay-viewer M4** — editable per-replay **notes** persisted to a new `match_log.replay_notes` column (JSON `{text, marks}` keyed by `arena_match_id`; `save_replay_notes` creates a stub `match_log` row when the match isn't in the log so notes never silently drop — deviation from the spec's literal "column only", decided for safety). **★ Mark-important** event toggle (visibility-gated; marks persist immediately; marked events appear as a section in the Jump-To menu). **Markdown export** of a replay review (`gui/replay_view_model.replay_markdown(stream, marked_seqs, notes_text)` → header + notes + marked events; "Export review" button → QFileDialog → .md). The migration lives in `db/match_log.py` (NOT `db/database.py` as the spec said — that's where match_log's schema actually is). Event search / kind chips / Jump-To-key-events were ALREADY shipped in M2 (not redone). Built subagent-driven over 6 TDD tasks on `feat/replay-viewer-m4`; 15 new tests; **300/300 green**. Plan: `docs/superpowers/plans/2026-05-25-replay-viewer-m4.md`.
- **Manual GUI smoke still pending the user (M2 + M3 + M4):** in the Full viewer — Notes tab edits save + reload; ★ Mark toggles + shows in Jump-To; Export writes a readable .md; plus the M2/M3 board+nav checks. (Three viewer milestones now stacked on main unsmoked.)

### Next pickup (pick one)

- **Retire the classic dialog** — remove the "Watch (Classic)" button + `gui/widgets/replay_transcript_dialog.py`. Gated on Full being default ~1 week with no regressions: Full shipped 2026-05-24, so **revisit ~2026-06-01**. Small.
- **M1 data-quality fix** — game_num oscillation **SHIPPED 2026-06-16** (`feat/replay-match-scoping`, commit d8963c4). Real root cause was bigger than documented: `build_event_stream` never scoped to `arena_match_id` (only seat extraction used it), so every replay contained all matches from BOTH rotation logs mashed together — two different matchIds yielded byte-identical 6138-event output. Fix gates event processing to the target match's start/end region (+ `target_done` skips a duplicate copy in the other log); `SCHEMA_VERSION` 1→2 + a stale-schema load check auto-rebuilds the 18 pre-scoping whole-log caches. `build_transcript` (classic) already scoped correctly — no parallel fix. **Zone-tracking half SHIPPED 2026-06-18** (`feat/replay-zone-tracking`): root cause was that `build_event_stream` treated every `GameStateMessage`'s `zones[]` as a full snapshot, but MTGA sends mostly partial `GameStateType_Diff` messages (1395:5 in a real log) — so any zone a diff omitted got its instances evicted (~50k/match). New pure `reconcile_zones()` reconciles **per `zoneId`, only for present zones** (membership-then-evict → draw reads as a MOVE); hidden-zone cards are attributed to the zone `ownerSeatId` so **both seats'** Hand/Lib/GY/Exile counts are accurate. `SCHEMA_VERSION` 2→3 + `zone_counts` cap auto-rebuilds caches; board panel now shows all zone counts. 11 tests; 364 green. Plan: `docs/superpowers/plans/2026-06-18-replay-zone-tracking-fix.md`. **Still deferred** (genuinely absent from the `events[]`/`board_diff` contract): tap-state, +1/+1 counters, auras, combat highlighting — an extractor extension for the M-future Odds Engine.

### 5/17 session wrap (shipped)

- **Single-instance enforcement** — `gui/single_instance.py` + `QLockFile` (30s stale TTL). 2nd-launch attempts show a modal + exit. Crash-test verified end-to-end. 6 unit tests.
- **Crash handler BaseException fix** — wrappers in `gui/crash_handler.py` now catch `BaseException` so KeyboardInterrupt/SystemExit raised inside Python 3.13's traceback formatter don't propagate. 3 regression tests.
- **5 real-data puzzles** — `scripts/seed_real_puzzles.py` seeds puzzles from cached replays (Opponent A + Opponent B), all `grading_mode='keyword'`. `scripts/enrich_puzzle_notes.py` patches GY state + card abilities into notes (until Scene gets a graveyard field).
- **Puzzle Phase 3 graders** — `analysis/puzzles/graders.py` (5 days early vs 5/22 plan). 16 tests. Keyword grader uses rapidfuzz (typo-tolerant). LLM grader uses claude-haiku-4-5 inline (~$0.001). Dispatcher fallback chain: llm → keyword → self. Verdict chip rendered below author's solution.
- **Maps deeplink in Event Hub** — right-click event row → "Open store in Google Maps". URL built from `store + lat,lng` (already in event dict). No API key.
- **Solve mode ordering fix** — newest puzzle first (was oldest first due to `candidates[-1]` instead of `[0]`).
- **210 tests passing** (was 191 at start of 5/17 session).

### Reverted (false start)

- **SB cheat-sheet PDF/PNG export** — 5 commits reverted (`441a088`). Duplicated the existing "Print SB Guide" button at `gui/tabs/my_decks.py:523` (`_export_sb_only` → `_generate_sb_print_html`). Lessons saved to memory (`feedback_check-existing-ui-features-before-pitching` + `feedback_ask-where-before-what`).

### Next session pickup

- Manual GUI smoke for Phase 3 grader chip (correct/incorrect verdict colors on Reveal).
- Manual GUI smoke for Maps deeplink (right-click an Event Hub row).
- Remaining 5/16 chain items: missing matchup SB plans (Simic Rhythm / Boros / Gruul / 4C Allies / generic Azorius), gauntlet re-run + EV refresh, Tokyo SB validation (3 misclass fixes).
- Scene graveyard field + PuzzleSceneWidget render (makes the enrichment script obsolete).

---

### Puzzle tool — Phase 2 shipped (2026-05-16)

- `db/puzzles.py` — inbox CRUD: `save_inbox_candidates`, `get_inbox`,
  `dismiss_inbox`, `promote_inbox`. Dedups on (match, turn, category);
  filters out dismissed + promoted rows.
- `analysis/puzzles/scanner.py` — `Candidate` dataclass + 3 heuristics
  (find_lethal, stabilize, simplified-tempo) + `scan_all()` walker.
  Regex matches the real transcript format (`You life: 20 → 18 (-2)`
  and `<OppName> life: ...`), using the transcript's `opp_name` field
  to disambiguate "who" in life lines.
- `scripts/scan_for_puzzles.py` — CLI: walks `data/match_replays/`,
  saves Candidates to `puzzle_inbox`. Currently flags 0 on the 2-replay
  corpus (legitimate; tune formulas later if needed).
- `gui/widgets/puzzle_author_dialog.py` — `PuzzleAuthorDialog(QDialog)`
  with form + scene preview + save. Reused by Inbox-promote AND by
  Match-History right-click.
- `gui/tabs/puzzles.py` restructured to `Solve | Inbox` sub-tabs.
  Inbox table: id/category/score/match/game/turn/evidence with Promote
  and Dismiss buttons.
- `gui/widgets/deck_match_history.py` — right-click "Create puzzle
  from this turn" on the recent-matches table. Pops a turn-picker
  dialog, builds the scene, opens the Author dialog.
- **185 tests passing** (was 162 at Phase 1 ship). New tests cover
  inbox CRUD, all 3 heuristics including real-transcript-format
  fixtures, scanner orchestrator, dialog save + inbox-promote linkage,
  and PUZZLES tab Inbox sub-mode.
- **Manual smoke remaining:** launch GUI, open PUZZLES → Inbox tab,
  right-click a match in Match History → Create puzzle. Scanner ran
  green CLI but flagged 0 (small corpus).
- **Phase 3 shipped 2026-05-17** (5 days early): `analysis/puzzles/graders.py`
  with keyword + LLM dispatcher + fallback chain. 16 new tests (210 total).
  The 5 real-data puzzles seeded earlier (`grading_mode='keyword'`) auto-grade
  on Reveal via rapidfuzz with typo tolerance. LLM grader uses
  claude-haiku-4-5 (~$0.001/grading) when API key present, falls back to
  keyword (or self if no keywords) otherwise.



**May 29 Standard RC Cincinnati (Day 1 qualified).** Deck lock: **Izzet
Prowess (Worldly Council "Tokyo" list)**. Saved as `saved_decks.id=17`
with 17 SB plans (Nick's primer + Tokyo SB map). Current field-weighted
EV vs 14d Standard meta: **53.6%** (Spellementals worst -10.8pp,
Golgari best +24.5pp Easy SB bump).

**Status (5/15 evening):** RC DC **14 days out**. The 5/16 staged chain
all shipped today instead of tomorrow: crash logger, thread lifecycle
audit, responsiveness profiling, transparent matchup overlay. Tested
against real MTGA in borderless windowed: hotkeys work, click-through
works, foreground watcher auto-shows on MTGA focus and auto-hides on
alt-tab elsewhere. Skipped Maps deeplink (deferred to 5/17).

### What shipped 5/15 evening

- **Crash logger** (`gui/crash_handler.py`) — sys.excepthook +
  qInstallMessageHandler writing to `logs/gui_crash_YYYY-MM-DD.log` and
  `logs/qt_msgs_YYYY-MM-DD.log`. Modal popup on uncaught exception when
  QApplication exists, silent log when not. The Qt log already caught
  one real bug today (compact mode being silently overridden by Qt's
  layout enforcement).
- **Thread audit** — 4 real bugs fixed: dead-coded closeEvent in
  main_window.py:357 (watcher.stop never ran); tournament_prep.cleanup
  walked only 2 of 6 sub-tabs; hypotheses + prep_checklist used the
  pre-Qt-6.10 raw blockSignals pattern. All four can plausibly explain
  the "GUI closes randomly" complaint.
- **Responsiveness** — 3 named hot spots fixed: `_refresh_orphan_banner`
  now caches the COUNT (invalidated on sync/resolve), Watch Replay
  build moved to a DataLoadWorker (UI no longer freezes 1-2s on first
  open), recent-matches table now wraps populate with
  `setUpdatesEnabled(False)+setSortingEnabled(False)` to gate flicker.
- **Transparent matchup overlay** (`gui/widgets/matchup_overlay.py`,
  `gui/global_hotkey.py`, `gui/foreground_watcher.py`) — frameless
  always-on-top + WA_TranslucentBackground + conditional
  WindowTransparentForInput when locked. Win32 `RegisterHotKey` listener
  on a dedicated message-pump thread for true cross-process hotkeys
  (Ctrl+Shift+M show/hide, Ctrl+Shift+L lock/unlock, Ctrl+Shift+Q
  force-quit). Win32 foreground watcher polls
  `GetForegroundWindow` every 500ms and auto-toggles overlay
  visibility based on whether MTGA or the meta-analyzer has focus.
  Compact mode = horizontal 240×44 pip at bottom-right, click anywhere
  on the pip to expand. Auto-unlocks during compact so the click
  registers. Notes panel pulls `saved_sb_plans.notes` (4646 chars of
  primer prose for some matchups). Decklist quick-reference panel
  shows the user's saved 60+15 since MTGA hides own list during a
  match. Recent record vs current archetype with per-game W/L chips.
  Cards-seen-vs-archetype aggregated across past matches. Opacity
  slider. Deck dropdown + matchup dropdown both with "Auto" + manual
  override. 8+ slices of state persisted to `preferences.json`.
- **Force-quit + smart-X-button** — `closeEvent` now checks
  `tray.isVisible()` before hiding to tray; if invisible, the X button
  actually exits. `Ctrl+Shift+Q` is wired both as a Win32 global hotkey
  AND as a local `ApplicationShortcut` (so it works even when another
  app like Discord has the global combo claimed). Sets a
  `_force_closing` flag that bypasses `closeEvent` ignore, runs
  cleanup, calls `QApplication.exit(0)`, and has an `os._exit(0)`
  hard-fallback after 1.5s.
- **UIState atomic-write robustness** — switched from tmp+replace to
  truncate+write+fsync, plus a re-read of disk to merge non-ui_state
  keys (formats, api_key) so concurrent writes from setup_wizard don't
  lose data. The tmp+replace pattern was leaving leftover tail bytes
  on this Windows box, corrupting `preferences.json` after every save.

### Tomorrow's chain (5/16, Saturday) — staged in harness/plan-2026-05-16-execution-chain.md
(consolidates the original 5/15 leftovers + the deferred 5/16 Maps deeplink + the previously-staged 5/17 work)

1. **Real-MTGA endurance test** — play 5-10 actual ranked Bo3s end to
   end. Verify overlay refreshes, hotkeys hold across sessions, no
   memory growth, no crashes. Re-smoke the post-feedback fixes that
   didn't get user-verified yesterday: force-quit fix, horizontal
   compact, click-pip-expand, UIState write fix.
2. **Tokyo Prowess SB plan validation** — close the loop on the data
   pull from 5/15 morning. Decide on Slickshot cut discipline vs
   control, Golgari Slagstorm inclusion. Fix 3 misclassified matches
   (m=59, m=72, m=75). Patch the fuzzy archetype matcher with a guild↔
   color-code dict so Azorius Control finds UW High Noon.
3. ~~**Single-instance enforcement**~~ ✓ shipped (`gui/single_instance.py` + QLockFile, 30s stale TTL, 6 unit tests). Second launch shows clean error dialog. Manual smoke + crash-test both verified end-to-end: first launch / second-launch refusal / close + relaunch / Ctrl+C kill + immediate refusal / wait 31s + stale-lock self-clear all work.
4. **Google Maps deeplink** — deferred from 5/16 original. ~30-45min.
5. **Tokyo SB plans for missing matchups** — Simic Rhythm,
   Boros Tremors, Gruul Aggro, 4-Color Allies, generic Azorius.
   Currently the dropdown lists 17 matchups but the live ranked queue
   is throwing 5 archetypes that have no canonical plan stored.
6. **Gauntlet re-run + EV vs Field refresh** — run
   `parallel_launcher.py --deck izzetprowessstandardtokyo --field rcdc`
   at N=1000. Compare to 5/01 baseline 68.4% canonical / 75.1% variant.
   Capture EV vs Field; compare to 5/01 53.6% baseline.

### Puzzle tool — Phase 1 shipped (2026-05-16)
- `db/puzzles.py` schema + CRUD for puzzles + puzzle_attempts; puzzle_inbox table created idempotently (wired in Phase 2)
- `analysis/puzzles/scene_builder.py` — Scene / PlayerState / CardInZone dataclasses, build_scene() pulls life from cached transcripts
- `gui/widgets/card_image_cache.py` — Scryfall JPEG cache at `data/card_images/<grpid_or_slug>.jpg`
- `gui/widgets/puzzle_scene.py` — MTGA-style render widget (corner avatars, centered life, mirrored zones, fanned hand)
- `gui/tabs/puzzles.py` — PUZZLES top-level tab, Solve mode with self-grade verification
- `scripts/seed_puzzles.py` — 3 hand-authored puzzles (one per category)
- Spec at `docs/superpowers/specs/2026-05-16-puzzle-tool-design.md`; Phase 2 (scanner + Inbox + Author dialog) scheduled by 5/20.

---

## OPEN PRIORITIES

### RC Prep Follow-Ups
- [ ] Side-by-side deck comparison (Chapin radar overlay) — useful if Tokyo
      slot becomes uncertain after another data refresh.
- [ ] RC-realistic field model — replace 14d paper-meta default in
      `analysis/deck_ev.py` with an RCQ-weighted blend (recent RCQ top-8s +
      Untapped Mythic), since RC fields differ from MTGO/online.
- [ ] Sideboard quick-reference printout — 1-page exportable card (PDF
      or PNG) of the 12-matchup SB grid for Tokyo Prowess.

### Sim Integration (cross-repo mtg-sim)
- [ ] Author Standard goldfish APLs for the remaining 6 archetypes
      (Selesnya Landfall, Mono-Green Landfall, Izzet Spellementals,
      Izzet Prowess, Selesnya Ouroboroid, Azorius Tempo).
- [ ] Standard match APLs (not just goldfish) — IMPERFECTION filed
      2026-05-03: goldfish-only Standard APLs are not suitable for
      matchup WR. PT official matrix is the only authoritative source
      until match APLs exist.

### UI/UX
- [x] **GUI ergonomics — Direction A SHIPPED 2026-05-13** —
      Ctrl+K command palette + sticky state across Dashboard / My Decks / Charts / Heatmap / Scout.
      Spec: `docs/superpowers/specs/2026-05-13-gui-palette-sticky-state-design.md`.
      Plan: `docs/superpowers/plans/2026-05-13-gui-palette-sticky-state.md`.
      Branch: `feat/gui-palette-sticky-state`.
- [ ] Direction C arc — design language pass + tab reorganization.
      Drive priorities from one week of palette-recents data + sticky-state usage.
      Spec to be written after 2026-05-20.
- [x] Defer-card-registration polish — `register_card_entries` now scheduled
      via `QTimer.singleShot(0, ...)` in `MainWindow.__init__` so first paint
      isn't blocked by the ~120ms 32k-card iteration. Shipped 2026-05-13.
- [x] Card-slug collision — `_palette_actions._card_slug()` helper extracted;
      `[:60]` truncation dropped so DFC/split/Adventure names with shared
      prefixes no longer collide in palette IDs. New test
      `tests/test_palette_actions.py` (3 cases). Shipped 2026-05-13.
- [x] Sub-tab persistence bug fix — `MainWindow._on_top_tab_changed` only
      wrote the top-level label; sub-tab clicks (DECKS/MY DECKS, META/CHARTS,
      etc.) persisted nothing. Replaced with `_compute_active_tab_path()` +
      `_on_active_tab_changed` wired to every nested QTabWidget. Verified via
      manual smoke (close + relaunch returns to leaf path). Shipped 2026-05-13.
- [ ] Interaction speed — filters update in place (no full refresh)
- [x] **Equilibrium button failed on every fresh install — FOUND + FIXED (2026-09-22).**
      `analysis/equilibrium.py::nash_equilibrium` promises in its own docstring *"Falls back
      to replicator dynamics if scipy fails"*, and the machinery is right there — a broad
      `except Exception: return replicator_dynamics(...)`. But `from scipy.optimize import
      linprog` sat **14 lines ABOVE the `try`**, so an ImportError escaped instead of
      falling back. **scipy is not in `requirements.txt`**, so "absent" is the state of
      every fresh clone. `gui/tabs/heatmap_tab.py:1421` calls
      `analyze_metagame(..., method="nash")` explicitly, so the Matchup Data tab's
      Equilibrium button reported an error rather than computing. Not a crash — the GUI
      wraps the call in try/except and shows `theme.friendly_error` — but the feature was
      unavailable and the message was environmental, not actionable.
      **The repo already had the right pattern:** `gui/tabs/deck_analyzer.py:861` does
      `try: from scipy.stats import hypergeom / except ImportError:` with a manual
      `math.comb` fallback. equilibrium.py just did not follow it.
      Fix = **move the import inside the existing try**. No new fallback logic; the intended
      behaviour merely became reachable. Verified end-to-end on a purpose-seeded `matches`
      table: pre-fix the button's exact call raised `ModuleNotFoundError`, post-fix it
      returns a valid equilibrium (shares summing to 1.0).
      `tests/test_nash_scipy_fallback.py` (5 tests) simulates an absent scipy via
      `sys.modules`, so it behaves identically whether or not the developer has scipy;
      pins that the fallback is *specifically* replicator dynamics, drives the real
      `analyze_metagame(method="nash")` path, and asserts in source that the import stays
      inside the try (without which the other 4 would pass on any machine that has scipy).
      Reverting fails all 5.
      **Deliberately NOT done — your call:** adding `scipy` to `requirements.txt`. The
      codebase's established stance is that scipy is OPTIONAL (deck_analyzer ships a manual
      fallback), and scipy is a heavy dependency, so declaring it is a product decision
      rather than a bug fix. Without it the exact LP solver is never used and you always get
      the replicator answer — which agrees to ~1e-6 on the textbook RPS case, so the
      practical difference is small.
      **Also probed CLEAN in the same pass** and left alone: `replicator_dynamics` converges
      to exactly 1/3 each on a textbook RPS matrix with shares summing to 1.0;
      `detect_rps_cycles` finds the cycle in a literal RPS matrix; `simulate_tournament`
      returns a top-8 distribution summing to 1.0.
- [x] **Defensive-`.get()` sweep — NO further instances found (2026-09-22).** After the two
      `meta_share` bugs I suspected more of the same class and swept for keys read with a
      default that no producer ever writes. 90 raw hits, but **all** are reads of *external*
      data (MTGA log JSON, Scryfall responses, HTML attributes, env vars, config), where a
      defensive default is correct. Narrowing to keys our own producers emit surfaced 30
      candidates, every one a false positive on inspection (`heatmap_tab` builds its own
      `winrate`/`matches` cells; `deck_match_history` builds its dict locally;
      `get_average_deck` really does emit `deck_count`/`avg_qty_in`). **Correcting my own
      earlier speculation:** I said there were "likely more of these" — the evidence says the
      two `meta_share` sites were the only ones, so the broader refactor is not warranted.
- [x] **Prep Checklist called every missing sideboard plan "LOW PRIO" — FOUND + FIXED
      (2026-09-22).** `get_meta_standings` has two implementations behind one documented
      shape: the placement-based path (the default, what nearly every caller gets) and
      `_meta_standings_from_matches` (a sparse-data fallback). **Only the fallback emitted
      a `meta_share` key.** Consumers written against the documented shape used
      `s.get("meta_share", 0)` — the kind of defensive default that hides a missing key —
      and silently got 0 on every call.
      `gui/tabs/prep_checklist.py:185` does exactly that, so the Meta % column showed
      **0.0% for every opponent**; worse, `_readiness()` decides priority with
      `if meta_share >= 0.05: return "GAP"`, a branch that **could never fire**. A missing
      sideboard plan against a 25%-of-the-field deck reported "LOW PRIO". Measured on the
      seeded DB: 5 of 6 opponents should be GAP, all 6 read LOW PRIO. For a checklist whose
      whole job is flagging which plans are missing against decks that matter, it reported
      that nothing mattered — and this is the Team Resolve RC-prep workflow.
      `analysis/deck_recommender.py:66` has the same `.get("meta_share", 0)`, but its only
      consumer (the Dashboard Best Deck dialog) renders 7 columns and **not** that field,
      so that one was latent, not visible. Recorded as such rather than inflated.
      Fixed at the ROOT — `get_meta_standings` now sets `meta_share` on the placement path
      too, computed over the *trimmed* list so it is a fraction of the field the caller was
      actually handed. Verified against SQL truth (exact match, sums to 1.0) and end-to-end
      through `_readiness`. `tests/test_meta_share_on_standings.py` (6 tests); reverting
      fails all 6.
- [x] **Regression I introduced in `8d9c562`, caught before release.** Making `top8_rate`
      `None` put a `None` into `get_meta_standings`' sort key
      `(avg_points, top8_rate)`. Python only compares the second tuple element when the
      first TIES — and `avg_points` is a rounded average, so ties are common — meaning it
      raised `TypeError: '<' not supported between float and NoneType` intermittently,
      escaping `get_meta_standings` and taking out the Dashboard, Charts and CLI together.
      The full suite did **not** catch it (637 green) because no fixture produced an
      avg_points tie with mixed measurability. Found by auditing every `top8_rate` use for
      None-safety after adding the sentinel; that audit showed this sort was the ONLY
      unguarded one of 20 sites. Fix = unmeasurable sorts last (`-1.0`), since an unknown
      rate must not outrank a measured one. +2 tests in `tests/test_top8_rate.py` (now 9),
      one reproducing the exact tie shape and one pinning the guard in source.
      **Lesson:** a green suite is not evidence a new sentinel value is safe — grep every
      consumer of the changed field, including comparisons and sort keys, not just
      formatting sites.
- [x] **A format's most-played deck was labelled "Fringe" — FOUND + FIXED (2026-09-22).**
      Invariant-probing the numeric engines (`meta_scoring`, `tournament`, `equilibrium`,
      `field_optimizer`, `ratings` — **none of which had any test coverage**).
      `classify_status` has four labels, and three of its rules require an EXTREME win
      rate: `share>=5% & wr>=54%` -> Pillar, `share>=5% & wr<48%` -> Trap,
      `share<3% & wr>=54%` -> Underplayed, **everything else -> Fringe**. So a deck with a
      big share and an ORDINARY 48-54% win rate — the most common region of any real
      metagame — fell through to Fringe. Measured: **24 of 24** cells in that region.
      The format's defining deck at a flat 50% WR displayed **"Fringe"** in the Dashboard's
      Status column.
      **A bug, not a taste question:** the code contradicted its own contract in two
      places — `meta_scoring.py:12` ("Fringe — low share, middling win rate") and the
      user-facing legend at `dashboard.py:496` ("Fringe (grey) Low share, middling win
      rate"). Both define Fringe as LOW share; the code returned it for high share. The
      taxonomy simply had no home for high-share/ordinary-WR.
      Fix = a fifth label for that cell, `_ESTABLISHED` (blue `#4a9edd`), plus the
      Dashboard tooltip so the legend matches what the column can actually show. The Status
      column reads `status_color` straight from the data with no hardcoded label map, so
      the new label needed no rendering changes. **The WORD is team vocabulary, not logic**
      — rename `_ESTABLISHED` in `meta_scoring.py` and the one tooltip line to change it
      everywhere.
      `tests/test_meta_status_labels.py` (37 tests) covers the whole 30-cell region, the
      headline case, Fringe matching its documented definition, all three original labels
      unchanged, exact threshold boundaries, and that all five labels carry DISTINCT
      colours. Falsifiability verified — reverting fails 33 of 37.
      **Also probed and found CLEAN** in the same pass, so recorded rather than touched:
      `swiss_rounds` matches the published DCI table at 8/16/32/64/128/226/409 players and
      is monotonic over 2..1199; `encounter_probability` is a proper hypergeometric PMF
      (sums to 1.0 within 1e-6 and stays in [0,1] across 630 parameter combinations);
      `prep_priority` stays in 0-100 across its grid.
      **Cleared, NOT a bug:** `top_cut_size` is non-monotonic (8 players -> 8, 16 -> 4,
      32 -> 8) which looks wrong but is MTR Appendix E — an 8-player event is a single-elim
      bracket where all 8 play, and 9-16 genuinely cuts to top 4. Its docstring says so.
- [x] **Burn spells were invisible to every deck-evaluation engine — FOUND + FIXED
      (2026-09-22).** Extended the populated-DB method to *card* data (seed v2 gives each
      archetype a decklist of a known strategic shape plus two decks built wrong on purpose)
      and drove the card-driven engines, which had **zero test coverage** — no tests existed
      for `blunders.py`, `chapin.py` or `deck_roles.py` at all, which is how this survived.
      A Mono Red deck with 4 burn spells reported **"Very low interaction: only 0 interactive
      spells"** (a *major* issue, 10 blunder points) and scored **0.0 on Chapin's Answers**
      principle.
      **Mechanism.** Three engines each carried their own near-duplicate "is this
      interaction?" keyword list, and all three had the same defect in the same place —
      a LITERAL substring that cannot occur in real oracle text, because the damage amount
      sits between "deals" and "damage":
      `blunders.py:274` and `chapin.py:117` looked for `"deals damage to target"`,
      `deck_roles.py:32` for `"deals damage to"`, while real text reads
      *"Lightning Bolt deals 3 damage to any target."*
      **Not a matter of taste:** `analysis/sb_advisor.py:48` in this same repo already
      matches `deals? \d+ damage to any target` — one part of the codebase had the template
      right and three did not.
      Fix = one shared predicate `analysis/card_text.py::is_damage_removal` (regex over the
      templates Wizards actually prints), called by all three. Deliberately narrow: it
      answers ONLY the damage question and each engine keeps its own destroy/exile/counter/
      bounce list, because those legitimately differ and unifying them would change
      behaviour beyond the bug. The target clause is **required** so self-damage
      ("this land deals 1 damage to you") is not miscounted as removal — a bare "damage to"
      would pick those up.
      **Measured impact** on a seeded Mono Red deck: blunder score 20.0 *Fair* -> 14.0
      *Good*, "0 interactive spells" -> 4, Chapin Answers 0.0 -> 6.7. On Izzet Prowess —
      **the project's own focus deck** — Answers 0.0 -> 10.0 and the interaction issue
      disappears entirely.
      **A repo-wide sweep found a FOURTH copy** the tab-probe never would have:
      `gui/widgets/archetype_detail.py:721`, feeding the Tech Choices role grouping —
      so burn spells were falling through to Threat/Utility instead of Removal in a
      burn deck's flex-slot breakdown. Fixed and pinned alongside the other three.
      `tests/test_damage_removal_detection.py` (19 tests): 7 real burn templates, 6
      false-positive guards incl. self-damage, the mechanism itself pinned (the old
      substrings provably absent from real text), and one end-to-end test per site.
      Falsifiability verified — neutering the predicate fails 11 of 19.
      **Method note:** the probe found three sites; only `grep` over every
      `"...damage to..."` literal in the repo found the fourth. Driving the UI finds what
      the UI exercises, not what shares the bug.
      **Also confirmed working** by the same card-driven drive, so recorded rather than
      touched: `deck_roles` classifies all 5 seeded archetypes correctly (Aggro / Control /
      Midrange as designed), `blunders` catches both deliberately-broken decks (12 lands ->
      *major* land_count; all-6-drops -> *major* mana_curve avg CMC 5.80), and every Chapin
      principle stays inside 0-10.
- [x] **Top-8 rate was not a rate — FOUND + FIXED (2026-09-22).** Continuing the
      populated-DB drive that found the ordering bug: `get_meta_standings` returned
      `top8_rate: 1.422` for Izzet Prowess. `gui/widgets/meta_table.py:46` renders that
      verbatim as **"142.2%"** and `gui/widgets/chart_canvas.py:689` plots it as a
      "Top 8 Rate %" series (so one bad archetype also blows out the axis for every other
      series on that chart).
      **Mechanism.** `_fetch_appearances` defines `max_placement` as the deepest placement
      *recorded* for an event, so a field that stops short of 8th (MTGO leagues publish only
      5-0 decks; partial paper coverage) has `max_placement < 8`. The old code took the
      numerator over ALL rows (`placement <= 8`) and the denominator over ELIGIBLE rows only
      (`max_placement >= 8`) — two different sets, so the ratio was not a rate at all.
      **Three falsehoods, all reproduced:** rate above 100%; a mixed field reporting 92%
      where the truth was 50%; and — worst — an archetype seen only in partial events
      reporting a confident **0%** (the `else 0.0` fallback) despite having made the cut in
      every event it played.
      Fix = numerator restricted to the same eligible set, and `None` (not `0.0`) when
      nothing was measurable. `None` is **not a new contract**: the match-derived paths at
      `win_rates.py:503` and `:624` already emit it and 4 of the 5 display sites already
      handle it. The 5th, `analysis/query.py:216`, interpolated unconditionally and would
      have raised `TypeError`; it now prints "N/A", matching the convention `print_trend`
      already used 11 lines below. `analysis/predictions.py:145` needed no change — its
      `or 0` already treats None like the other nullable signals beside it.
      `tests/test_top8_rate.py` (7 tests): 3 pin the falsehoods, 4 pin the cases that already
      worked (full field unchanged at 25%, the `>= 8` boundary, the denominator's meaning,
      and that the None sentinel survives). Falsifiability verified — reverting fails
      exactly the 3, and the 4 regression pins still pass.
      **Known latent gap, deliberately NOT fixed here:** a NULL `placement` raises
      `TypeError: '<=' not supported between NoneType and int` in the same function, which
      would take out the whole Dashboard. Every shipped scraper fills placement (all use a
      `_parse_placement(...) or len(decks)+1` fallback), so this is unreachable today and
      fixing it would be speculative scope creep on a hot-adjacent path.
- [x] **Recent Top Finishes ordering bug — FOUND + FIXED (2026-09-22).** Seeded a synthetic
      populated DB (48 events / 768 decks / 8 archetypes) and drove the Dashboard against it —
      the first time this session anything was checked with real data rather than an empty DB.
      Everything populated correctly (status "8 archetypes loaded", 15 recent rows, 8 win-rate
      rows, 8 popular rows, 8 chart lines, meta% summing to exactly 100.0%) **except** that
      within a single day the panel listed 4th, 3rd, 2nd, 1st. The SQL was right all along;
      `setSortingEnabled(True)` + `sortByColumn(5, DESC)` re-sorted by date only and Qt's
      unstable sort scrambled the ties. Fixed by folding placement into the date sort key.
      `tests/test_dashboard_recent_order.py` (5 tests) — 4 fail with the tiebreak reverted, and
      one feeds rows in the WRONG order so a fix can't pass just because the query inserts them
      sorted.
      **Also confirmed NOT a bug:** the `constrained_layout ... axes collapsed to zero`
      UserWarning on every chart draw is cosmetic — measured axes occupy 0.775 x 0.770 of the
      figure (918x397 px at 1600x950, 685x255 at 1200x700), so the plot renders correctly at
      every size tested. Noise on stderr, not a collapsed chart.
- [x] **Chart empty states (2026-09-22, follow-up to the panels below).** Checked empirically
      first: neither chart surface was blank — the Dashboard canvas already said "No data to
      display." and CHARTS "No meta data available *for this selection*" — so the table bug did
      NOT extend to them. Two real problems remained: neither named a next action while the
      panels directly above them now do (an inconsistency that reads as an oversight), and "for
      this selection" blames the dropdown when a fresh install has no data for ANY selection.
      `chart_canvas._no_data_hint()` appends a line branched on whether `events` has rows —
      nothing scraped → Settings → Collect More Data; data present → widen the timeframe.
      Best-effort (any failure returns `""`), applied to the 6 terse messages only; loading,
      error, "No archetypes selected" and the already-actionable Untapped/heatmap copy are
      untouched. Overlay gained `setWordWrap(True)`. `tests/test_chart_empty_hints.py` (7 tests).
      Note: the source-scanning tests first matched `_no_data_hint`'s own docstring (which quotes
      the old strings as examples) — they now scan `show_message()` CALL SITES.
- [x] **Dashboard empty-state polish (2026-09-22).** Verified empirically first: on a fresh
      `init_db()` database the three Dashboard panels rendered as 0-row tables with **no**
      per-panel message. (The tab was not silent — a status line already said "No standard data
      in the last 2 weeks…" — but the panels themselves were blank rectangles.) Each panel frame
      now carries a hidden `theme.empty_state_label`, the same helper `heatmap_tab.py` and
      `my_decks.py` already used, swapped in whenever the panel has no rows. Win Rate gets
      **distinct copy** for "standings exist but everything fell under the 15-appearance floor",
      since that is fixed by widening the timeframe, not by scraping — a blank panel made the two
      indistinguishable. Hints point at real affordances (Settings → Collect More Data, which only
      became visible after the orphaned Storage groupbox fix, pinned by a test).
      `tests/test_dashboard_empty_states.py` (9 tests); stripping the wiring fails exactly the 4
      integration tests. **Heatmap needed no work** — it already had hero-sized empty states.
      Test-writing note: assert `isHidden()`, not `isVisible()`; Qt reports `isVisible()` False
      for any widget whose ancestor is hidden, and these tabs are never shown in tests.
- [x] **Icons on the buttons this item named (2026-09-22).** Probed the real widgets first:
      **three of the five were already done** — ask_claude, predictions and card_browser all
      had icons. Outstanding were SearchTab (which owns the "h2h" Show Matchups button plus
      Search/Compare/Detect) and the vs-field `DeckEvWidget` Recalc button. search.py's local
      `_btn()` helper gained an optional `icon=` argument rather than bypassing it.
      `tests/test_button_icons.py` (5 tests) also pins the three already-done tabs so they
      can't regress. Stripping the icons fails the SearchTab test.
- [ ] **Icons elsewhere — NOT done, needs a design decision.** The probe found ~32 more
      icon-free labelled buttons this item never named: **HeatmapTab 8 (all), MyDecksTab 13,
      SettingsTab 11 (all)**. Left alone deliberately — HeatmapTab's toolbar was given a
      deliberate grouped Sources|Analysis|Export design in Wave A (GR-5), so adding icons
      there is a choice rather than a side effect, and icon *selection* cannot be verified
      headlessly.
- [x] **Global "All Formats" option rollout (2026-05-14).** The "all" option
      existed on Dashboard / Charts / Predictions dropdowns but the underlying
      queries filtered `WHERE lower(format) = lower('all')` and returned zero
      rows. Added `analysis.win_rates.is_all_formats()` helper recognizing
      None / "" / "all" / "All Formats" / "(any)" / "any" (case-insensitive).
      Patched 7 analysis sites + 2 GUI inline-SQL sites (Charts archetype
      dropdown, Dashboard top-finishes panel). Card Browser's "(any)" sentinel
      was already a legality filter, out of scope. Regression test confirms
      `get_archetype_trend(arch, format_name='all')` now returns cross-format
      data (was 0). `tests/test_is_all_formats.py` covers the helper + the
      trend regression. 89/89 tests green.

### Match History defaults to Ranked-only (2026-05-15)
- [x] **Filter dropdown default = "Ranked (any)".** Was "All matches",
      which polluted the per-deck record + mulligan analysis with
      casual Bo3 Direct Game, Sealed, and other non-tournament-relevant
      play. Ranked Bo3 (Traditional_Ladder) + Ranked Bo1 (Ladder) +
      Constructed_BestOf3_Ranked + Constructed_BestOf1_Ranked are the
      only included events by default. User can switch via the dropdown
      anytime.
- [x] **Mulligan analysis now respects the filter.** Was using
      `db.match_games.keep_stats_for_deck` which aggregated ALL matches
      regardless of filter selection. Now inlines the keep-bucket
      aggregation in the widget using the filtered match IDs, so
      the dropdown choice flows through.
- [x] **Verified vs Tokyo Prowess:** 11 total matches → 4 ranked
      (Traditional_Ladder + Constructed_BestOf3_Ranked). Casual Bo3
      Direct Games are excluded from the default view.
- [x] **143/143 tests green.**

### Rank progression chart + capture dedup (2026-05-15)
- [x] **Rank label on Dashboard toolbar is now clickable.** Underlined,
      pointing-hand cursor, opens `RankProgressionDialog` popup.
- [x] **`gui/widgets/rank_progression_dialog.RankProgressionDialog`**
      renders a matplotlib line chart of rank_score over time. Y-axis
      labels show tier names (Bronze 1 / Silver 1 / Gold 1 / Plat 1 /
      Diamond 1 / Mythic 1). X-axis = capture date with auto-locator.
      Format dropdown switches between Constructed and Limited.
      Single-snapshot case renders the dot with a "data builds as you
      play" hint.
- [x] **Capture dedup fix.** Each Dashboard open was firing
      `capture_current_rank`, creating duplicate rows even when rank
      hadn't changed (we had 7 identical rows in 50 minutes). Now reads
      the most-recent stored snapshot first and only inserts when class,
      level, wins, or losses actually changed. Cleaned 12 dup rows out;
      idempotency verified.
- [x] **143/143 tests green.**

### Canonical vs Actual SB Plan diff (2026-05-14)
- [x] **`analysis.sb_plan_diff.compare_match_to_canonical`** — for each
      match with a stored SB plan, looks up the canonical SB plan in
      `saved_sb_plans` (deck_id + opponent_archetype) and computes per
      game transition: cards followed (right call), missing (canonical
      said bring, you didn't), unplanned (you brought, canonical
      didn't list).
- [x] **Fuzzy archetype matching** — exact case-insensitive first, then
      normalized (drop parenthetical suffixes like "(Stormchaser)"),
      then first-word match (so "Selesnya Aggro" matches "Selesnya
      Landfall"). Single-color codes (W/U/B/R/G) excluded from
      first-word fallback.
- [x] **Match History detail panel surfaces it.** Under each SB plan
      line, when canonical exists: "vs canonical plan (Izzet Prowess,
      Medium) -- G1→G2 IN match: 75% · missed: -1 Abrade -1 Spell
      Pierce". Percentage colored green/yellow/red by match rate
      (>=80% / >=50% / <50%).
- [x] **Verified vs Tokyo Prowess matches:**
        vs Izzet Elementals → matched Izzet Prowess plan, 75% IN
            match. Missed: 1 Abrade + 1 Spell Pierce.
        vs Golgari Control → matched Golgari Midrange plan, 67%.
            Missed: 2 Disdainful Stroke. Brought 4 unplanned cards
            (Bounce Off, Spell Pierce, 2 Slagstorm).
        vs Gruul Aggro, Simic Rhythm, Azorius Control → no canonical
            plan stored yet (worth adding to saved_sb_plans for
            Tokyo Prowess pre-RC).
- [x] **5 tests in tests/test_sb_plan_diff.py** covering full match,
      partial match, no-canonical-plan, no-my_deck_id, fuzzy
      archetype matching. 143/143 total green.

### MTGA live-import: 3-layer freshness (2026-05-14)
- [x] **↻ Sync MTGA button** on Match Log tab toolbar next to Sync
      Untapped. Worker-threaded re-parse of Player.log + Player-prev.log;
      reloads the match list and variant timeline on completion.
- [x] **Auto-sync on GUI launch.** `MainWindow.__init__` schedules a
      worker-threaded parse via `QTimer.singleShot(500, ...)` so it
      runs after first paint. New matches land before the user opens
      any tab. Prints "[auto-sync] N new MTGA matches imported on
      launch" when something landed.
- [x] **Live tail QThread** `gui/mtga_log_watcher.MtgaLogWatcher`.
      Polls Player.log mtime every 30s; on change, full re-parse
      (dedup by arena_match_id makes incremental tracking
      unnecessary). Signals: `matches_imported(count)` and
      `status_changed(text)`. MainWindow connects both: imports
      trigger active-tab refresh; status flashes on the statusbar
      for 3s.
- [x] **Clean shutdown:** `closeEvent` calls `_mtga_watcher.stop()`
      with 5s join timeout so the thread exits cleanly with the app.
- [x] **Effective latency now:** finish an MTGA match → up to 30s
      until the watcher tick parses → match appears in match_log →
      active Match History tab refreshes automatically. Plus manual
      ↻ Sync MTGA button for instant trigger. Was: next 6 AM auto-run.
- [x] 138/138 tests green.

### Mulligan analysis UI on Match History (2026-05-14)
- [x] **New section between Matchup table + Recent matches.** Surfaces
      `db.match_games.keep_stats_for_deck` empirical data: per-mull-bucket
      W-L + WR% colored by reliability (gray for n<5, green for WR>=55%,
      red for WR<=45%, neutral otherwise).
- [x] **Actionable callout:** when mull-to-6 has n>=3 AND WR<30%, emit
      a yellow warning line: "⚠ Mull-to-6 hands underperforming. Consider
      keeping borderline 7s vs aggro matchups, or tightening which 6s
      you keep."
- [x] **Verified vs Tokyo Prowess id=17:** 22 games tracked. Keep 7
      = 12-6 (67% WR, n=18). Mull → 6 = 0-3 (0% WR, n=3) -- the warning
      callout fires. Mull → 5 = 1-0 (small sample).
- [x] **Dimir Aggro id=18:** 8 games. Keep 7 = 3-3 (50%). Smaller
      sample, no warning fires.
- [x] **138/138 tests green.**

### MTGA Rank Progression Tracking (2026-05-14)
- [x] **New table `rank_snapshots`** captures point-in-time rank rows
      (constructed + limited) keyed on `captured_at_utc`. Schema:
      format / season_ordinal / class / level / wins / losses / notes.
- [x] **`db.rank_snapshots`** helpers: `save_snapshot`, `get_latest`,
      `get_recent`, `delta_today`. Plus `rank_score(class, level)` for
      comparable integer ordering (Bronze 1 = 1, Diamond 4 = 404,
      Mythic 1 = 501).
- [x] **`analysis.rank_tracker.capture_current_rank()`** scans Player.log
      for the most recent rank object (top-level keys
      constructedSeasonOrdinal / constructedClass / etc.), writes one
      snapshot row per format with NOW as timestamp. Time series builds
      across invocations.
- [x] **Wired into M/W/F pipeline** in run_fill_from_prefs.py. Also
      fires on Dashboard refresh (`_refresh_rank_label`) so the GUI
      shows live rank without waiting for the daily run.
- [x] **Dashboard toolbar surface.** Right edge of the Dashboard
      control bar now shows: `⚔ MTGA: Platinum 3 (25-28)` (current
      tier). When 2+ snapshots exist today and rank changed, appends
      `↑ X-Y today` (green) or `↓` (red) for delta.
- [x] **Verified vs your Player.log:** current rank is **Platinum 3
      (25-28)** Standard ranked + Bronze 2 (7-9) Limited.
- [x] **5 tests in tests/test_rank_snapshots.py** -- rank_score
      ordering, save/get-latest, delta-today computation, no-snapshots
      None return, recent-newest-first. 138/138 total green.

### Match Replay v0.6 -- opening hand per game (2026-05-14)
- [x] **Opening hand snapshot per game.** Captures the cards in your
      Hand zone at game start (via gameStateMessage.zones[]). Lands
      at the top of each game's earliest turn entry:
        Opening hand (kept on 7): Annul, Enduring Curiosity, Floodpits
        Drowner, Kaito Bane of Nightmares, Shoot the Sheriff, Watery
        Grave, Watery Grave
- [x] **Two infrastructure bugs surfaced and fixed along the way:**
      - **Instance IDs reused across games.** Arena reuses instance
        IDs 159-165 across games -- the same instance ID can map to
        different cards in G1 vs G2. Now reset `instance_to_grpid`
        and `instance_to_owner` on every game change so we don't
        carry stale G1 mappings into G2.
      - **Turn number carryover.** `current_turn` persisted across
        game transitions, so G2's opening-hand emit was landing in
        turn 18 (G1's last turn) instead of turn 1. Fixed: reset
        `current_turn = 0` on game change; next `turnInfo.turnNumber`
        in the new game sets it correctly. Also resets `prev_life`
        so the +20 life "swing" at game start no longer logs as a
        fake life gain.
- [x] **Locked-iid pattern** for resolution. We snapshot the hand iids
      on first sighting per game, then resolve them on each subsequent
      gameStateMessage as instance->grpid mappings accumulate. Emit
      once all are named. Handles the timing issue where Hand zone is
      known before gameObjects-with-grpid for those instances arrives.
- [x] **Verified vs Kajar Bo3:** all 3 games now show opening hands
      with correct cards (G1 main, G2/G3 post-board).
- [x] 133/133 tests green. Cache cleared.

### Match Replay v0.5 -- look-ahead counterspell targets (2026-05-14)
- [x] **Cast line now carries the countered target.** User pointed out
      that since we're walking the whole log in one pass, we can
      forward-attach the countered card to the original counter-spell
      cast line. Previously v0.4 only suffixed the Countered event;
      the cast line was bare.
- [x] **Implementation: in-place edit of buffered cast line.** When a
      counter spell is cast, we remember `(name, turn_entry, action_idx)`
      in `pending_counters`. When the next Countered event arrives, we
      pop the most-recent entry and mutate the earlier cast line in
      place to append "→ targets: X". Both lines remain (cast + countered)
      so the timeline is intact.
- [x] **Result for vs Kajar G2 T4:**
        You cast Annul → targets: High Noon
        High Noon countered (by Annul)
        Annul resolves
- [x] **133/133 green. Cache cleared.**

### Match Replay v0.4 -- scry top/bottom + counterspell attribution (2026-05-14)
- [x] **Scry top/bottom resolution.** Annotation Scry carries
      details.topIds and details.bottomIds (instance ID lists).
      Resolved to card names: "scry 1 → top: Kaito, Bane of Nightmares".
      Previously just emitted "scry 2" with no detail.
- [x] **Counterspell attribution heuristic.** Arena doesn't emit a
      target annotation when a counter spell is cast (the targeting
      is implicit via UI state). We track recent casts of known
      counter spells (_COUNTER_SPELLS list: Annul, Negate, Spell
      Pierce, Disdainful Stroke, Three Steps Ahead, Tishana's
      Tidebinder, etc.) and tie the next "X countered" event back
      to the most-recent counter spell on the stack: "High Noon
      countered (by Annul)".
- [x] **Target line fallback.** When PlayerSubmittedTargets annotation
      fires but the target instance isn't yet in our grpid map (e.g.
      opp's hidden card just revealed), we emit "→ targets: instance#N"
      instead of silently dropping the line, so the user knows
      targeting happened.
- [x] **133/133 tests green. Cache cleared.**

### Match Replay v0.3 -- draws, mulligans, attackers, bottoming (2026-05-14)
- [x] **ZoneTransfer Draw extraction.** Cards drawn each turn now in
      the transcript: "You draw Bitter Triumph" for your draws (named),
      "Kajar draws a card" for opponent draws (hidden per Arena).
      Fixed "?" attribution issue with default_opp=True fallback on
      _who_for(): for hidden-card events where ownership map is empty,
      assume opponent (always correct since your own cards are in
      gameObjects before they hit any logged event).
- [x] **Surveil + Put + Return + Exile + Sacrifice ZoneTransfer
      categories.** Surveil events ("You surveil → X" when a card you
      see is involved, "Kajar surveils" otherwise). Put (bottoming /
      scry-bottom / hand-to-library): "You bottom/place X". Return,
      Exile, Sacrifice each get their own line.
- [x] **Mulligan keep/mull decisions.** Reads
      ClientToMatchServiceMessageType_ClientToGREMessage messages with
      payload.type=ClientMessageType_MulliganResp -- emits "You KEEP
      hand" or "You MULL". Currently only your decisions (Arena
      doesn't forward opp's mulligan choice to your client).
- [x] **Declare attackers + declare blockers.** Same
      ClientToMatchService walker. SubmitAttackersReq -> "You declare
      attackers: Spyglass Siren, Floodpits Drowner". SubmitBlockersReq
      -> "You declare blockers: Kaito blocks High Noon".
- [x] **RevealedCardCreated annotation.** "Kajar reveal: X" when opp
      reveals a card via mulligan-reveal / Surveil-reveal / etc.
- [x] **Verified vs Kajar Bo3:** Game 1 turn 5 now shows full play
      sequence: "You draw Spyglass Siren, You cast Spyglass Siren,
      Spyglass Siren resolves, token created: Map, 1 counter on
      Floodpits Drowner, You bottom/place Day of Black Sun, You life
      16->14, You play Multiversal Passage, 3 damage -> opponent" --
      complete narrative.
- [x] **Cache cleared** so next Watch Replay click rebuilds with v0.3.
- [x] **133/133 tests green.**

### Match Replay transcript v0.2 -- annotations stream (2026-05-14)
- [x] **Replay transcript now parses `gameStateMessage.annotations[]`.**
      The annotations stream is the authoritative game-event log
      (Arena's own "what happened" log). Built an instance-to-grpId
      map across all gameObjects messages so annotation
      `affectedIds` references can be resolved to card names.
- [x] **Event types extracted** (one human-readable line per event):
      - **ZoneTransfer** with category PlayLand / CastSpell / Resolve /
        Destroy / Countered / Discard / Mill -- "You play Multiversal
        Passage (land)", "You cast Annul", "High Noon countered",
        "Spyglass Siren resolves"
      - **AbilityInstanceCreated** -- "You ability: Kaito, Bane of
        Nightmares" (covers triggered + activated)
      - **PlayerSubmittedTargets** -- "→ targets: <card name(s)>"
      - **DamageDealt** -- "3 damage → opponent"
      - **TokenCreated** -- "token created: Map"
      - **CounterAdded** -- "+1/+1 counter on Floodpits Drowner"
      - **Scry** -- "scry 2"
      - **Shuffle** -- "shuffle library"
      - Life changes (already in v0.1)
- [x] **Verified on Kajar match (id=67):** The Annul-countering-High-
      Noon clutch play is now visible in the transcript, along with
      Floodpits Drowner ETB tokens, Kaito loyalty swings, damage
      exchanges. Real play-by-play.
- [x] **Cache invalidated** (cleared `data/match_replays/*.json`) so
      future Watch Replay clicks rebuild with the v0.2 detail.
- [x] **133/133 tests green** (no test regressions).

### Match Replay transcript popup v0.1 (2026-05-14)
- [x] **`analysis/replay_transcript.build_transcript(arena_match_id)`.**
      On-demand parse of MTGA Player.log + Player-prev.log for one
      match. Captures per-turn active player + life-total changes from
      `gameStateMessage.players[].lifeTotal` diffs. Caches result to
      `data/match_replays/<arena_match_id>.json` so subsequent views
      load instantly (file-per-match, not a new DB table per advisor
      recommendation -- it's slow-path, on-click only).
- [x] **`gui/widgets/replay_transcript_dialog.ReplayTranscriptDialog`.**
      QDialog popup (like the deck-viewer popout) rendered as
      monospace QTextEdit with HTML coloring: red for damage taken
      (life -N), green for healing (life +N), accent for game header.
      Refresh-from-log button forces a re-parse.
- [x] **`Watch replay` button on Match Detail panel.** Enabled when
      a Recent Matches row has `arena_match_id`. Clicking opens the
      transcript dialog for that match.
- [x] **Layout: horizontal splitter on Match History sub-tab.** Recent
      Matches on left, Match Detail (game stats + SB plan + Watch
      Replay button) on right. Splitter is draggable.
- [x] **Scope notes (deferred to v0.2):** Card-cast events (cast which
      spell on which turn) require parsing
      `gameStateMessage.annotations[]` which is a deeper structural
      walk -- v0.1 ships life-trajectory only. Full board reconstruction
      (creatures on each side per turn) requires a state-machine over
      every `gameObject` zone transition, advisor flagged it as 6-10h
      not 3-4h, deferred. Visual board layout view also deferred.
- [x] **Tests:** 4 cases in `tests/test_replay_transcript.py` covering
      cache-path determinism, cached-load, unknown-match-None,
      force-refresh behavior. 133/133 total green.

### Per-game mulligan + life trajectory (2026-05-14)
- [x] **`db/match_games.py` + parser per-game tracking.**
      `mtga_log_parser` now snapshots `lifeTotal`, `mulliganCount`, and
      `turnInfo.turnNumber` from every GameStateMessage per player.
      Captures the min and end-of-game life for both seats plus the
      mull-to (computed `7 - mulliganCount`) and total turn count.
      Stored in `m["per_game_stats"][game_num]` and persisted to
      `match_log_games` (UNIQUE on `match_log_id, game_num`).
- [x] **`classify_game(stat, my_won)` decisive-vs-close-vs-normal.**
      Judged from the WINNER's perspective: `close` = winner ended at
      <=3 life (nailbiter), `blowout` = winner ended at >=15 life
      (never threatened), `normal` = winner ended 4-14. Useful for
      contextualizing matchup data ("I'm 0-3 but all losses were
      close" vs "I'm 0-3 and got blown out three times").
- [x] **`keep_stats_for_deck` mulligan aggregation.** Returns
      keep-7/mull-to-6/mull-to-5/mull-to-4/3-or-less buckets with
      per-bucket WR. Future: compare against
      `analysis/mulligan_study.py` Monte Carlo to validate in-game
      decisions empirically.
- [x] **GUI: extended Match History sub-tab detail panel.** Selecting
      a Recent Matches row now shows per-game W/L + class
      (close/blowout/normal) + T#_turns + mull-to + life endpoints
      alongside the SB plan. Visual example: "Game 1 W &#9679; close
      &middot; T11 &middot; keep 7 &middot; my life 2 / opp life 0".
- [x] **Backfill on existing matches:** 57 per-game stat rows written
      across today's matches. Verified vs Tokyo Prowess matches:
      Rawdogger g1 won at 20 life (blowout), g2 lost at 0 life,
      g3 won at 20 -- mixed outcomes per game now visible.
- [x] **Tests:** 6 cases in `tests/test_match_games.py` covering
      roundtrip, idempotent upsert, classifier (blowout/close/normal),
      and keep-stats aggregation. 129/129 total green.

### Per-game SB plan extraction from Player.log (2026-05-14)
- [x] **`db/match_sb_plans.py` + parser per-game capture.** Each Bo3 Arena
      match emits `GREMessageType_ConnectResp` (game 1 mainboard) followed
      by `GREMessageType_SubmitDeckReq` messages at games 2 and 3 start --
      the SubmitDeckReq carries the player's most-recently-committed
      post-board deck. `mtga_log_parser.parse_log_file` now collects all
      three into `m["per_game_decks"]`. `save_matches_to_db` calls
      `db.match_sb_plans.save_plans_for_match` which diffs consecutive
      games at the CARD-NAME level (alt-art swaps net to zero) and writes
      one row per game transition to the new `match_log_sb_plans` table.
- [x] **GUI surface on Match History sub-tab.** Click a row in Recent
      Matches -> below the table, a "Sideboard plan" detail panel
      renders each game transition with green `+N CardName` (in) and red
      `-N CardName` (out) lists. Falls back to "no SB plan stored" for
      Bo1 / single-game matches / pre-feature imports.
- [x] **Backfill on existing matches:** 14 multi-game matches got 17
      plan rows from today's Player.log. Verified vs Kajar (Azorius
      Aggro): +2 Annul, +2 Deceit, +1 Preacher, +1 Unagi, +1 Tishana,
      +1 Vren in; -1 Cecil, -1 DoBS, -1 Bat, -1 Curiosity, -1 Kaito,
      -3 Hex out. Cleanly matches the user's documented Dimir Aggro SB
      plan vs aggro.
- [x] **Tests:** 7 cases in `tests/test_match_sb_plans.py` covering
      diff correctness, three-game chains, alt-art name collapse,
      idempotent upsert, empty/single-game no-op, unknown-match query,
      per-deck aggregation by opponent. 123/123 total green.

### Auto-create: sideboard capture (2026-05-14, follow-up)
- [x] **find_or_create_deck now accepts sideboard_grp_ids.** Previously it
      wrote `sideboard={}` even though the parser already captured
      `connectResp.deckMessage.sideboardCards` via
      `m["sideboard_card_ids"]`. Now resolves SB grpIds the same way as
      mainboard. On NEW deck creation, SB lands populated. On EXISTING
      matching-archetype deck where SB is empty (typical for an
      auto-imported deck created before this fix), the SB is filled in
      opportunistically. Non-empty SB on existing decks is preserved
      (no stomping of curated lists).
- [x] **Backfilled the 4 pre-fix auto-imported decks:** Dimir Aggro
      (id=18), Izzet Looting (id=19), Bant Rhythm (id=20), Esper Pixie
      (id=21) all got their 15-card sideboards filled from
      sideboard_card_ids of a linked match. Verified Dimir Aggro
      sideboard matches the user's pasted decklist exactly (Annul x2,
      Day of Black Sun x2, Deceit x2, Tishana's Tidebinder x1, etc.).

### Auto-create saved deck on unknown match (2026-05-14)
- [x] **`analysis/auto_save_deck.find_or_create_deck()`.** When
      `mtga_log_parser` writes a match where `classify_my_deck` returns
      None (overlap <70% with every existing saved_deck), the parser now
      falls back to this helper:
      1. Skips Limited events (Sealed / Draft / Cube).
      2. Skips matches with <20 unique observed cards.
      3. Classifies the user's grpIds against meta archetype card lists
         (reusing `classify_opponent_deck`).
      4. If a saved deck with that archetype + format already exists,
         links to it (existing match's my_deck_id gets set).
      5. Otherwise creates a new saved_deck named
         `<archetype> (auto-imported YYYY-MM-DD)` with observed cards as
         mainboard, empty sideboard, "edit My Decks to fill in" note.
      Idempotent on (archetype, format) so re-running the parser doesn't
      duplicate decks. Limited and 'Unknown Archetype' cases are
      intentionally skipped so saved_decks doesn't get polluted.
      `classify_event` moved to `analysis/auto_save_deck.py` (was inline
      in the GUI widget) so headless CLI scrapers don't load Qt.
      Tests: `tests/test_auto_save_deck.py` -- 8 cases. 113/113 green.

### Match History sub-tab on My Decks (2026-05-14)
- [x] **5th sub-tab on My Decks deck-detail panel: "Match History".**
      Shows all match_log rows for the selected deck (filtered by
      `my_deck_id`). Summary header: overall W-L + WR%, plus per-event
      breakdown (Ranked Bo3 / Ranked Bo1 / Unranked / Limited / Other)
      sourced from raw MTGA event_name. Filter dropdown narrows to one
      category. Matchup table aggregates W-L per opponent archetype.
      Recent-matches list shows last 50 with date/event/vs/archetype/
      result/play-draw. Lives at `gui/widgets/deck_match_history.py`.
      Wired into `gui/tabs/my_decks.py` `_on_deck_clicked` so it
      switches with the selected deck.

### MTGA Auto-Import + Match Classification (2026-05-14)
- [x] **MTGA Player.log parser wired into daily background_fill.** Previously
      `scrapers/mtga_log_parser.py` was a manual CLI-only tool; ranked matches
      never showed up in Match Log until the user remembered to run the
      parser. Now it runs every 6 AM (and every other invocation of
      `scripts/run_fill_from_prefs.py`), parsing both Player.log and
      Player-prev.log. Failure path is non-fatal -- if the user doesn't
      have MTGA on this machine, the chain continues.
- [x] **classify_opponent_deck SQL fix.** Query referenced `dc.card_name`
      which doesn't exist on `deck_cards` -- column is `c.name` via JOIN
      to `cards`. The try/except silently returned "Unknown" for every
      opponent, so all 48 historical rows had empty opp_deck despite
      having opp_card_ids. Fixed at `scrapers/mtga_log_parser.py:506-516`.
      Backfill via `--classify-opponents` updated 15 historical rows with
      real archetypes (Gruul Aggro, Izzet Elementals, Golgari Control,
      Simic Rhythm, Azorius Control, Selesnya Aggro, etc.).
- [x] **classify_my_deck schema mismatch + alt-art bug.** The classifier
      queried `card_data.arena_id` which doesn't exist in production --
      the canonical mapping lives in `untapped_card_db.grpid`. Tests
      seeded `card_data.arena_id` directly so the test suite never caught
      this. Also fixed: original `name -> arena_id` dict overwrote on
      duplicate names (basic lands have many printings = many grpids per
      name), causing the deck/observed-set intersection to miss alt-art
      copies. Rewrote to compare by card NAME via reverse `grpid -> name`
      lookup, alt-art-safe. Falls back to `card_data.arena_id` first for
      test compatibility, then `untapped_card_db.grpid` in production.
- [x] **mtga_log_parser migrated from save_match -> resolve_and_save.**
      Now writes with `source='mtga_log'`, auto-classifies `my_deck_id`
      via the fixed classifier, and stores `opp_grp_ids_json` for future
      re-classification. Tokyo Prowess (deck id=17) is auto-linked on
      every match where the user's grpIds overlap >=70% with the saved
      deck.

### Pipeline + Data Freshness (2026-05-14)
- [x] **Spicerack HTTP 400 root-caused + fixed.** Pipeline call passed
      `--format standard` (lowercase) but the Spicerack API requires
      title-case (`Standard`, `Modern`, etc.). `fetch_tournaments()`
      now title-cases at the API boundary so either casing works from
      callers. Probed live with both casings to confirm.
- [x] **Untapped meta_scraper + matchup_scraper + replay_fetcher
      wired into M/W/F pipeline.** Previously only the mythic +
      premium scrapers + match_log writer + decklist populator ran
      automatically; the other three required manual invocation and
      had been stale since 5/10. `scripts/run_fill_from_prefs.py`
      now runs all five Untapped scrapers on M/W/F (replay fetch
      throttled `--top 50` by matches_count to cap network usage
      at ~12.5MB per run).
- [x] **Untapped Premium partial-capture investigated -- not a bug.**
      Of the 5 Bo3 formats targeted, 2-3 return data per run; the
      other 2-3 return HTTP 202 with empty body (insufficient upstream
      sample volume for Alchemy/Historic/Timeless in current meta
      period). Captured behavior in 5/13 6AM run log: Traditional_Ladder
      22 rows (plat=20), Traditional_Explorer 1 row, Alchemy/Historic/
      Timeless all "no data / 202". Behavior is upstream-driven.

### Untapped Tail-Off (low priority)
- [x] **Untapped premium scrape — drop `--last-7-days` from M/W/F cadence.**
      Shipped 2026-05-14: re-pulling without the flag widened Standard Bo3
      from 18 rows → 121 (Platinum 17 → 79, Mythic 0 → 4). The
      `last_7_days` filter was suppressing most upstream data. Pipeline
      change persisted 2026-05-14: `scripts/run_fill_from_prefs.py:96`
      now invokes the premium scraper without `--last-7-days`, so the
      M/W/F automated run inherits the wider window automatically.
- [x] **Untapped mythic decklist ingestion (2026-05-14) — BIG FEATURE
      shipped same day as scoped.** Recon revealed the local replay
      corpus already contains full pre-board mainboard + sideboard as
      `decks[0].deck.mainDeck` / `.sideboard` (lists of grpIds), so
      no new network requests, no cookie-auth, no throttling concern.
      Module: `db/untapped_decklists.py` (extract_decklist_from_replay,
      resolve_grpids, save_decklist, get_decklist, populate_for_short_ids,
      populate_for_all_local_replays). Schema: new `untapped_decklists`
      table with short_id PK + mainboard_json + sideboard_json + archetype
      + fetched_at + source_replay_path. GUI: Ladder tab gained '↻ Fetch
      decklists' button (runs in worker thread); decklist panel below the
      Mythic leaderboard populates from `get_decklist(short_id)` on row
      selection; right-click context menu adds 'Save to My Decks' which
      copies the deck into `saved_decks` for side-by-side EV comparison.
      M/W/F pipeline integration: `scripts/run_fill_from_prefs.py` now
      calls `populate_for_all_local_replays` after the match_log writer.
      Tests: `tests/test_untapped_decklists.py` — 10 cases covering
      grpId aggregation (alt-art collapse), roundtrip, idempotent upsert,
      malformed-replay handling, unresolved-grpId handling, skip-existing.
      First populate against real DB: 98/98 decklists written from local
      replay corpus.
- [x] **Auto-pull replays for current Mythic leaderboard (2026-05-14).**
      The local-only decklist populator only covers historical snapshots.
      Added `scrapers.untapped_replay_fetcher.fetch_for_short_ids()`
      programmatic wrapper (rate-limited 2 req/sec, skips already-cached,
      handles 204 no-content, records errors, optional progress_callback).
      Ladder tab gained "↻ Pull current top 30" button: snapshots the
      currently-displayed leaderboard short_ids → fetches replays from
      Untapped → chains into the decklist populator → status line shows
      combined `fetch + decklists` stats. Network-touching, only fires
      on explicit click. Tests: `tests/test_untapped_replay_fetcher.py`
      — 6 cases with HTTP mocked covering skip-cached, 200-success,
      204-no-content, error path, progress callback, empty input. 105/105
      tests green.
- [ ] Filter SB plans by recency — drop plans older than N days
      (data is timestamped via `replay.match_timestamp`).

### Bug Fixes Applied (2026-05-14)
- [x] **Dashboard "Win Rate Over Time" chart x-axis scrambled.** Cause:
      year was stripped from date labels (`w[5:]`) then matplotlib used
      first-archetype's insertion order as categorical axis, so 2025 data
      appeared after 2026. Fix: parse to real datetime, use
      `matplotlib.dates` formatter, show `YYYY-MM-DD` when data spans years,
      `MM-DD` otherwise. Also relaxed `n>=3` per-bucket filter to `n>=1`
      (short windows were dropping most archetypes). `gui/widgets/chart_canvas.py`.
- [x] **Win Rate Over Time is now the Dashboard default.** One-line change
      in `gui/tabs/dashboard.py:225`. Popularity Over Time still one click away.
- [x] **Mythic leaderboard deck linkout 404.** First URL pattern
      `/profile/<user_id>/decks/<short_id>` returned 404; correct pattern is
      `mtga.untapped.gg/decks/<short_id>` (no profile prefix). Fixed in
      `db/untapped_queries.untapped_deck_url`.
- [x] **Match Log first-launch crash post-schema-upgrade.** Worker thread
      hadn't run the migration when `_refresh_orphan_banner` SQL fired on the
      GUI thread → `no such column: backfill_status`. Defensive
      `_ensure_table()` call at top of `_refresh_orphan_banner`. Shipped
      late 2026-05-13 / early 2026-05-14.
- [x] **"May 11-12 RC" memory hallucination cleanup.** Memory blocks across
      `harness/MEMORY.md`, `mtg-meta-analyzer/NEXT_STEPS.md`, the
      variant-tracking spec, and the pre-authored chain all referenced a
      May 11-12 RC that was never on the calendar. Corrected by referencing
      the canonical Google Sheet calendar where only RC DC 5/29-5/31 has
      Flight+Hotel=yes. Cleaned across all docs 2026-05-14.

### GUI Integrations (2026-05-14)
- [x] **Mythic leaderboard deck linkout.** Ladder tab's Mythic
      leaderboard rows are now interactive: double-click opens that
      player's deck on Untapped.gg in your default browser; right-click
      gives "Open deck on Untapped.gg" + "Copy deck URL".
      `gui/tabs/ladder_meta.py`; URL builder in
      `db/untapped_queries.untapped_deck_url`.

### Bug Fixes Applied (2026-05-13)
- [x] Print SB Guide blew past 1 page after primer-prose backfill — `_summarize_notes()` in `gui/tabs/my_decks.py` strips `---` prior-notes appendage, prefers `PLAN:` markers, caps at 170 chars on word boundary. Tokyo guide: 50KB → 12KB, longest notes block 165 chars

### Bug Fixes Applied (2026-05-12)
- [x] DD/MM/YY date-sort regressions on `ORDER BY date DESC` — `analysis/deck_analysis.py::get_recent_event`, `gui/widgets/archetype_detail.py::_load_archetype_data`, `scrapers/challenges.py::get_latest_challenge` now normalize mixed DD/MM/YY + YYYY-MM-DD ordering via CASE WHEN

### Bug Fixes Applied (2026-05-03)
- [x] Qt 6.10 crash on exit — QThread destroyed while running (all 13 tabs patched, stop_worker() added)
- [x] Best Deck button used all-time data — matches table DD/MM/YY date comparison bug fixed (_MATCH_DATE_KEY)
- [x] Predictions timeframe selector added (was hardcoded 4 weeks)
- [x] Sync Guides now shows count of added/skipped guides + fetches up to 3 sheet tabs

### Data Sources Added (2026-05-12)
- [x] Untapped.gg scraper pipeline — mythic leaderboard, premium archetype WR/matchup matrices, replay fetcher + sideboard plan extractor, MTGA card db loader. Public endpoints free; premium needs cookies. M/W/F throttling.
- [x] Player handle DB — `scrapers/player_handles.py` discovers top finishers' Twitter/X handles + fetches recent MTG tweets
- [x] NBAC archetype classifier wrapper — `analysis/nbac_classifier.py` calls Videre Project's Naive Bayes API (free, no key)

### GUI Integrations (2026-05-12)
- [x] F5 / ↻ Refresh button in the main header — reloads the current tab's data from DB. Walks nested QTabWidget containers to find leaf tab; calls `reload()` / `refresh()` / known load methods. Useful after CLI DB edits (saved decks / SB plans).
- [x] Untapped Bo3 ladder data wired into Matchup Data heatmap as 4th source. Priority: real★ > scraped > untapped•. `db/untapped_queries.py` aggregates premium view across rank tiers, weighted by `observed_match_count`. Standard / Pioneer only (other formats not on MTGA).
- [x] Bo3 SB Plans tab added to Archetype Detail dialog. Surfaces real game-to-game sideboard diffs from Untapped Mythic-level replays, matched to archetype via color identity (`archetype_colors()` resolves "Azorius Control" → WU, "Mono Green Landfall" → G, etc.). Top section aggregates most-common IN/OUT cards; below shows individual plans.
- [x] Ladder sub-tab added to Meta group. Mythic archetype rollup, Bo1 skill curve (Bronze→Plat WR per archetype + climb delta — positive delta = scales with skill), Mythic top-30 leaderboard. Standard / Pioneer / Historic / Timeless / Alchemy supported.

### Packaging
- [ ] PyInstaller .exe packaging + clean machine testing

---

## RECENTLY COMPLETED (2026-05-13)

### Match Log — Variant Tracking
- [x] **Match Log refresh — auto-import + variant tracking + Timeline panel.**
      Schema: `deck_variants` table + 5 additive columns on `match_log`
      (`my_deck_id`, `my_variant_hash`, `opp_grp_ids_json`, `source`, `backfill_status`)
      plus `arena_match_id` for Untapped dedup.
      Ingest: `scrapers/untapped_match_log_writer.py` writes match_log rows
      from local `data/untapped/replays/` (wired into M/W/F via
      `scripts/run_fill_from_prefs.py`). Manual dialog refactored to a saved-deck
      dropdown via `db.match_log.resolve_and_save()`.
      Backfill: `scripts/backfill_match_log_decks.py` auto-resolves unambiguous
      historical rows by archetype + date proximity; ambiguous -> orphan.
      UI: Layout B Option C (right panel replaced by `VariantTimelinePanel`
      -- matchup-stats table + SB Advice + trend chart removed, reversible via
      git history), variant column on table, Sync Untapped button, orphan
      banner + `OrphanResolverDialog`.
      Spec: `docs/superpowers/specs/2026-05-13-match-log-variant-tracking-design.md`.
      Plan: `docs/superpowers/plans/2026-05-13-match-log-variant-tracking.md`.
- [x] **Variant-tracking cosmetic followups (2026-05-14).** Format-filtered
      saved-deck dropdown in `_MatchDialog` (now reloads on format change via
      `_repopulate_my_deck`); inlined trivial `_load_variants` wrapper in
      `VariantTimelinePanel` to call `get_variants_for_deck` directly; removed
      unused `skipped_already_resolved` counter from
      `scripts/backfill_match_log_decks.py` (SELECT already filters resolved
      rows, so counter was always 0).

### RC May 29 Prep Tooling
- [x] Tokyo Prowess saved as `saved_decks.id=17` + 17 SB plans with
      primer prose backfill (`scripts/backfill_prowess_primer_notes.py`)
- [x] **EV vs Field** sub-tab in My Decks (`analysis/deck_ev.py` +
      `gui/widgets/deck_ev_widget.py`) — field-weighted WR with per-matchup
      breakdown, source color-coding, low-N flagging. Lives in own module
      to avoid win_rates ↔ field_optimizer circular import.
- [x] **Test Hand** sub-tab in My Decks (`gui/widgets/mulligan_evaluator.py`)
      — primer-rule mulligan evaluator with KEEP/MARGINAL/MULL verdict by
      play-draw and matchup.
- [x] **1000-hand mulligan study** (`analysis/mulligan_study.py` + dialog) —
      Monte Carlo over primer's 5 matchups × play/draw, ~12k hands per
      run. Tokyo Prowess: 86.2% keep-on-7 overall.
- [x] **SCOUT** sub-tab in Tournament Prep (`analysis/scout.py` +
      `gui/tabs/scout.py`) — top-cut pilots playing target archetypes in
      last K days, repeat-offender ranker, right-click open decklist or
      @handle on x.com. Handles from `data/player_handles.json`.

### Untapped Follow-Ups (closed)
- [x] **Time-series chart of Untapped meta** — "Untapped Ladder Trend"
      chart type with Bo3 Plat/Diamond/Mythic lines per archetype
      (`gui/tabs/charts.py` + `chart_canvas.plot_untapped_trend`).
- [x] **Opponent archetype on SB plans** — `scrapers/untapped_opponent_classifier.py`
      parses MTGA replay log (GREMessageType_GameStateMessage gameObjects),
      writes `opponent_archetype` + `opp_grp_ids_json` columns. 40/44
      classified (91%).
- [x] **Finer SB plan matching via KNN** — `friendly_archetype` column on
      `saved_sb_plans` (47/49 = 96% classified from game-1 deck), surfaced
      via `db/untapped_queries.get_sideboard_plans_for_archetype` opponent
      filter dropdown in Bo3 SB Plans tab.
- [x] **Card-level Untapped Mythic data** — `db.untapped_queries.get_mythic_card_inclusion`
      adds "Mythic % (N=X)" column to Average Deck tab with ↑/↓
      tech-divergence arrows.

### GUI / UX
- [x] F5 / ↻ Refresh button in main header (`gui/main_window.py::_refresh_current_tab`) —
      walks nested QTabWidgets to find leaf, calls reload/refresh
- [x] Master-detail layout for Sideboard Plans tab — compact pilot list +
      detail panel showing G1→G2 / G2→G3 transitions
- [x] Bo3-only data for Ladder rollup + leaderboard (filtered by
      `Traditional_<format>` source), Bronze→Mythic columns retained with
      responsive hide of Br/Si/Go on narrow viewport
- [x] Bo3-only Untapped Ladder Trend chart

### Skills + Tooling
- [x] 4 project-scoped skills installed (`triage-issue`,
      `improve-codebase-architecture`, `grill-me`, `modern-python`)
- [x] Playwright + mcp-builder skills added (optional tier)
- [x] Hardcoded path scrubbing across 54 scraper files (now uses
      `Path(__file__).resolve().parent.parent` pattern)
- [x] Pre-push hook hardened with cookies-file-aware skip-list and
      tightened COOKIES regex word boundaries

---

## RECENTLY COMPLETED (2026-05-01)

### Event Hub (competitive event management)
- [x] Event Hub tab (4-view container: Search, Calendar, My Events, My Stores) — replaces EventFinderTab
- [x] DB tables: `event_bookmarks`, `store_bookmarks` in mtg_meta.db
- [x] Calendar view — monthly grid, colored chips by event type, premier events 2026 hardcoded
- [x] My Events — status/notes/result/deck editable inline, .ics export for Google Calendar
- [x] My Stores — bookmark stores, quick-filter to store's events
- [x] MTGO calendar integration — live ICS feed, colored by event type
- [x] RC prep countdown banner — days to next regional championship, urgency color coding
- [x] Drive time estimation — heuristic tooltip on Dist column (55mph avg + 30min overhead)
- [x] Conflict detection — orange banner when two bookmarked events share a date
- [x] Post-event Spicerack enrichment — right-click past attended events, pull top-8, save to notes

### CI/CD + Infrastructure
- [x] GitHub Actions CI/CD for both repos (lint + tests on ubuntu-latest, sim/GUI gates on self-hosted)
- [x] Failure reporter: auto-creates GitHub issues on CI failure, deduplicates recurrences
- [x] Self-hosted runners registered on Windows box (both repos)

### Scrapers
- [x] Spicerack historical scraper (`scrapers/spicerack_scraper.py`) — tournament + top-8 data
- [x] Event Finder (`scrapers/event_finder.py`) — Wizards GraphQL API, geocode + radius search

### Data Quality
- [x] MTGTop8 date normalization — `scrapers/mtgtop8.py` now converts DD/MM/YY → YYYY-MM-DD at extraction; consistent with mtgdecks + mtgmelee scrapers; PT Strixhaven data lands correctly

### Open
- [x] Update GitHub Actions to Node 24 (checkout@v5, setup-python@v6, github-script@v8) — shipped 2026-05-03
- [ ] Event Hub Session 3 — format health dashboard, team events view, competitive history analysis

---

## RECENTLY COMPLETED (2026-04-08)

### Deck Intelligence System
- [x] Card adoption tracking (analysis/card_adoption.py) — week-by-week inclusion rates
- [x] Baseline vs deviation — Deck Analyzer compares your list vs average deck
- [x] Slot analysis (analysis/slot_analysis.py) — role, trend, substitutes, competitors
- [x] Deck recommendation engine (analysis/deck_recommender.py) — "Best Deck" button on Dashboard
- [x] Deck role classification (analysis/deck_roles.py) — Aggro/Midrange/Control/Combo/Tempo on Dashboard

### Meta & Data
- [x] Meta change detection (analysis/meta_change.py) — Dashboard "Meta Shift" upgraded
- [x] Cross-source duplicate detection (analysis/cross_source_dedup.py) — Settings "Scan Duplicates"
- [x] Personal WR vs meta expected — already implemented in Match Log

### Codebase Consolidation
- [x] Phase 1: scrapers/constants.py, db/helpers.py, gui/worker_utils.py, gui/widgets/table_helpers.py
- [x] Phase 2: tournament_prep.py split (1,626→136+486+1,038), win_rates.py split (1,407→1,116+125+188)
- [x] Docs: CLAUDE.md 680→330 lines, NEXT_STEPS.md 725→53, ROADMAP.md 165→101
- [x] Root scripts moved to scripts/

### UX Improvements
- [x] Tab consolidation: 13→7 (Dashboard, Meta, Decks, Search, Tournament, Resources, Settings)
- [x] Tab tooltips on all tabs
- [x] Empty states with helpful guidance (Match Log, Heatmap)
- [x] friendly_error() — 30+ error sites now show user-friendly messages
- [x] Indeterminate progress bars on Heatmap + Event Optimizer

### UI/UX Overhaul + Branding (2026-04-07)
- [x] Inter font, near-black theme, Team Resolve logo everywhere
- [x] Chart readability subtitles, event peers, flex slots, team notes

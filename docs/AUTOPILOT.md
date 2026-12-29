# AUTOPILOT.md -- standing brief for unattended sessions

Read this first when a session starts with "keep going" or no task. It is the
owner's standing instruction plus everything a new session needs to pick up
without asking. History is in `docs/CHANGELOG.md`; the backlog is `NEXT_STEPS.md`.

## The brief (owner, 2026-12-29)

Make this the best competitive-MTG player tool there is. Work without asking:
full access, merge your own PRs, pull them live. Use every skill available.
Leave notes so the next session has context. Sims (`../mtg-sim`) are a side
facet, not the priority.

What "best" means here, in order: (1) the data is right -- every deck labeled,
every date sane, every source fresh; (2) the numbers a player acts on (meta
share, matchup WR, EV vs field, top-cut odds) are honest about sample size;
(3) the app says what to do next, not just what is; (4) it looks finished.

**Update 12/29 07:24, owner:** stop the plumbing and the PR talk; make the app better and usable. Screens first. Tom (ChatGPT, new chat) is available for a second opinion.

## Where things are

| Thing | Path |
|---|---|
| Edit + test here (worktree) | `C:\mtg-ui` |
| Live app (runs from `main`) | the main clone on E: (`git worktree list` shows it); called LIVE below |
| Live DB (`config.ini [database] path`) | `E:\mtg-data\mtg_meta.db` |
| DB backups | `E:\mtg-data\mtg_meta.db.bak-YYYYMMDD-HHMMSS` |
| ML models + embeddings | LIVE`\data\models`, LIVE`\data\mtg_embeddings.parquet` |
| Scratch scripts / logs | `C:\mtg-shots` |

## Ship loop

```
git fetch origin ; git checkout -b <branch> origin/main      # main is held by the E: worktree
<edit> ; python -m pytest tests/<touched> -q
<docs/CHANGELOG.md entry, NEXT_STEPS.md>                       # repo rule, every commit
git commit -S -am "..." ; git push -u origin <branch>          # push BEFORE creating the PR
gh api repos/OWNER/REPO/pulls -f title=.. -f head=<branch> -f base=main -F body=@_pr_body.md --jq ".number"
gh pr merge <n> --merge --delete-branch                        # check mergeable first; never loop-merge a stack
git -C LIVE pull --ff-only origin main
```

Full suite: `python -m pytest -q` (about 4.5 min). Expected: 0 failed (1,860+ passed, 2 skipped) as of 2026-12-29.

## Rules that bite

- Commits are signed with the owner's key (`commit.gpgsign=true`); always commit on the PC.
- The pre-push scanner rejects the owner's first name in pushed files. Write "the owner".
- Live-DB writes: back up first, dry-run, then apply, then verify counts. Record the backup name in CHANGELOG.
- Labels: write through `canonical_label` / `set_label_if_junk`; never replace a curated label.
- `ALIASES` in `analysis/archetypes.py` is global across formats. A variant (Orzhov vs Abzan Greasefang) is not an alias.
- A wrong label is worse than an empty one. Classifier backfills need a held-out accuracy number AND a spot check on the decks they will actually change (held-out alone was 97% for a classifier that was half wrong there).
- Dry-run and read every format's proposed changes before `--commit`; a step reviewed on Standard is not reviewed on Modern.
- Color variants are different decks. Never alias one color name to another; merge synonyms through `label_crosswalk.CROSSWALK` (read-time, per format).
- Tests must not open modals or touch the live DB (`tests/conftest.py` guards both).

## PowerShell gotchas (Desktop Commander)

- No inline `python -c` with nested quotes: write a script to `C:\mtg-shots` and run it.
- Long jobs: `Start-Process python -ArgumentList "-u",... -RedirectStandardOutput log` then poll the log. Tool calls time out near 4 min.
- SQLite has no `UPDATE ... LIMIT`; `decks` has no `format` (join `events`); `deck_cards` has `card_id` (join `cards`).
- `events.date` is mixed ISO and `DD/MM/YY` (mtgtop8).

## Session log (newest first; one line each, detail goes in CHANGELOG)
- 2026-12-29: KNN recovery of empty Standard labels abandoned after spot check (half wrong at 5/5); root cause = polluted stored labels. Removed scraper KNN fallback; started MTGTop8 source-label backfill (all formats). NEXT: `--report`, then relabel from source. See NEXT_STEPS "LABEL INTEGRITY".
- 2026-12-29: added `scripts/audit_label_colors.py` (16.6% of Standard/MTGTop8 color-named labels fail); applied the 13 pending alias renames to the live DB; backfill runner reads suspect events first.
- 2026-12-29: measured stored-vs-source disagreements; policy = source wins only on empty or wrong-color labels (`--fill-empty`, `--fix-colors`). Fill runs about 3 s/event, about 18 h total; check `C:\mtg-shots\_srcfill.log`.
- 2026-12-29: merged 186 spelling-variant labels (cosine-gated, 1,029 decks; Izzet Lesson -> Izzet Lessons was 530 Standard decks). Method: letters-only key + card-vector cosine >= 0.80.
- 2026-12-29: built `analysis/card_knn.py` + `scripts/repair_labels.py`; relabeled 7,914 unlabeled/color-wrong decks; crosswalk +68 pairs by card cosine (Modern Boros Energy 4,187 -> 7,956); removed 27 color-folding aliases. Color-wrong Standard labels 16.9% -> 3.3%.
- 2026-12-29: `decks.archetype` now stores crosswalk names (26,887 rows rewritten, similarity-guarded; upsert applies it at write). Standings identical before/after. Fixed 2 tests broken by the spelling PR.
- 2026-12-29: root cause of color-wrong labels = `classify_by_cards` 60% signature match (color guard added). 357 Oculus decks named. Third repair pass. Standard/MTGTop8 color-wrong 2.8%.
- 2026-12-29: Deck Analyzer/Simulate auto-classify switched to card_knn (`hybrid_classify`); 5 s first call per format.
- 2026-12-29: pre-push-scan tests fixed (CRLF on stdin in the test, not the hook).
- 2026-12-29: Legacy + Pauper crosswalk tables (105 pairs; 20,296 stored labels unified). 205 Standard evoke-Elementals decks renamed `Roaming Elementals`.
- 2026-12-29: usability pass 1 (centered win rates, matchup grid sample sizes, dashboard widths, prep checklist default deck).

# Source-freshness hot-zone items (#3)

**Date:** 2026-12-28
**Author:** Claude (owner-signed-off to investigate/fix)

## A. Corrupt Pauper event date — FIXED

Event id 50313 ("TCS Wednesday Event", pauper, mtgtop8 `e=95160`) was stored
with date `2027-12-09` (ISO) — the only genuine future date in the table and
the only mtgtop8 row stored in ISO form. The source page shows `09/12/26`;
mtgtop8 uses DD/MM/YY (confirmed by sibling rows like `21/01/24` = 21 Jan
2024), so the true date is **9 Dec 2026**. Corrected the one row to `09/12/26`
(sibling format, what a correct re-scrape would produce). 0 ISO-format future
dates remain. One-off data fix on the live DB; restore point = the full-DB
backup taken minutes earlier (`mtg_meta.db.bak-20261228-232222`).

The `21/01/24`/`25`/`26` rows that also appear "in the future" are **false
positives** of a lexical string compare — they are real old dates in DD/MM/YY
and are handled by `SQL_NORM_DATE` in real queries. Not corrupt.

## B. Standard `mtgmelee` feed silent since 2026-11-22 — DIAGNOSED (not a regression)

**Not a dead scraper.** `mtgmelee` is healthy for every other format (modern /
legacy / pauper newest 2026-12-20, pioneer 12-12, vintage 07-10); only Standard
stopped at 2026-11-22. A read-only discovery dry-run (`--format standard
--pages 3 --dry-run`) found 46 qualifying Standard tournaments and the newest
ones are all "already stored" — so discovery and ingest both work and the
scraper already has the newest Standard events melee lists.

**What's actually happening.** Recent large Standard events return **0
extractable matches**, with:
`WARNING Tournament NNNN: the public page has no pairings section (pairings
hidden, or the event was split into separate flight tournaments)`
— observed directly on multiple recent events (incl. 262- and 414-player
ones). Multi-format events also legitimately drop their non-Standard rows
(e.g. a Nationals event that was 125 Limited rows -> 0 Standard). So the
post-11-22 "drought" is mostly: recent Standard paper events on melee have
**hidden pairings or are flight-split** (the scraper reads a single public
pairings table, not per-flight sub-tournaments), compounded by a genuinely
slower Standard paper cadence late in the year.

This is a long-standing extraction limitation, not a November regression.
The daily-fill stale-source banner (shipped 2026-12-27) already surfaces it.

**Options (owner's call — the scraper is a hot zone):**
1. **Accept + keep the banner.** The gap is real-world; the banner makes it
   visible. Zero code risk.
2. **Flight-split / hidden-pairings handling** in `mtgmelee_scraper.py` —
   detect flight sub-tournaments and fetch each flight's pairings, and/or fall
   back to standings when pairings are hidden. Substantial, uncertain (depends
   on melee's per-flight page shape), and a hot-zone change — needs its own
   spec + sign-off. Not attempted here.
3. **Backfill Standard from another source** (mtgtop8 Standard, Untapped Bo3)
   to cover the paper gap without touching the melee extractor.

Recommendation: option 1 now (already effectively in place); option 2 only if
Standard paper coverage is worth a dedicated scraper project. No speculative
rewrite made.

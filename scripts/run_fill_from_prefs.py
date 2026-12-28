"""
scripts/run_fill_from_prefs.py

Reads data/preferences.json and runs the background scrape pipeline
only for the formats the user has selected.

Called by background_fill.bat instead of hardcoded format lists.
Safe to run directly: python scripts/run_fill_from_prefs.py
"""
import sys
import io
import os
import json
import subprocess
import datetime as _dt

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Repo root on sys.path: the inline imports below (scrapers.*, analysis.*, db.*)
# fail without this when invoked as `python scripts\run_fill_from_prefs.py`,
# because Python puts scripts/ (not the cwd) at sys.path[0]. Fixed 2026-07-01;
# was the cause of the silent "[MTGA log] importer error: No module named
# 'scrapers'" failures in logs/background_fill.log.
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# Force UTF-8 output IN PLACE (see db.helpers.force_utf8_stdio)
from db.helpers import force_utf8_stdio
force_utf8_stdio()

_PREFS = os.path.join(_ROOT, "data", "preferences.json")

# Formats that get MTGMelee scrapes regardless of user preference
# (real match data is format-agnostic and always useful). Defined once in
# db.scrape_sources; kept here as a name for existing importers.
from db.scrape_sources import MELEE_ALWAYS as _MELEE_ALWAYS_T  # noqa: E402
_MELEE_ALWAYS = list(_MELEE_ALWAYS_T)


def load_formats():
    """Selected formats from preferences.json (one shared implementation;
    warns loudly when it has to default -- see db.helpers.load_active_formats).

    History: the copy that lived here returned ["standard"] silently when the
    `formats` key was missing, so Modern/Pioneer went unscraped for ~10 weeks
    (2026-07 -> 2026-09-20) while the log said "Active formats: standard".
    """
    from db.helpers import load_active_formats
    return load_active_formats(_PREFS)


def run(cmd, label) -> int:
    """Run one pipeline step in a subprocess; returns its exit code.

    The heading is flushed BEFORE the child starts: background_fill.bat
    redirects stdout to logs/background_fill.log, where print() is
    block-buffered while the child writes straight to the shared file, so
    every step's output used to land above every heading (2026-10-01).
    Delegates to db.scrape_sources.run_step (also keeps the error class)."""
    from db.scrape_sources import run_step
    return run_step(cmd, label, cwd=_ROOT).rc


def run_source_step(source, fmt, outcomes, *, state_path=None):
    """Run one scheduled source for one format and record its outcome IMMEDIATELY
    (per source, with error class), so a run killed later still leaves evidence."""
    from db.scrape_sources import run_step, step_command, step_label
    from db.scrape_state import mark_run, write_source_outcome
    label = step_label(source, fmt)
    mark_run("step", step=label, path=state_path)
    res = run_step(step_command(source, fmt), label, cwd=_ROOT)
    write_source_outcome(fmt, source, "ok" if res.ok else "error",
                         error=None if res.ok else f"{label}: exit {res.rc}",
                         error_class=res.error_class, path=state_path)
    outcomes.setdefault(fmt, []).append((label, res.rc))
    return res


def record_format_outcomes(outcomes: dict, path=None) -> None:
    """
    Persist a per-format status to data/scrape_state.json.

    `outcomes` = {format: [(step label, exit code), ...]}. A format is "ok"
    only if every step for it exited 0; otherwise "error" naming the failing
    steps. Until 2026-09-20 the scheduled pipeline never wrote scrape state
    at all -- the file only reflected GUI-triggered runs -- so a format whose
    scrape had stalled for weeks still read `last_status: ok`. Per-format
    scrape state is a run-level signal; the DB-derived freshness check
    (analysis/data_health.py) is the ground truth.
    """
    from db.scrape_state import write_scrape_state
    for fmt, steps in outcomes.items():
        failed = [label for label, rc in steps if rc != 0]
        if failed:
            write_scrape_state(status="error", error="; ".join(failed), fmt=fmt, path=path)
        else:
            write_scrape_state(status="ok", fmt=fmt, path=path)


def pipeline_failures(outcomes: dict, maint_rc: int = 0) -> list:
    """Core pipeline steps whose failure should make the scheduled run report
    FAILURE instead of silent success (#16). Core = the per-format scrape steps
    (recorded in ``outcomes`` as ``{fmt: [(label, rc), ...]}``) plus archive
    maintenance. Enrichment / throttled network steps (Scryfall, Untapped,
    Spicerack, the MTGA-log import) stay best-effort and are excluded."""
    failed = [f"{fmt}/{label}"
              for fmt, steps in outcomes.items()
              for (label, rc) in steps if rc]
    if maint_rc:
        failed.append("Archive maintenance")
    return failed


# Spicerack: scheduled pull DISABLED 2026-12-06 (#73). api.spicerack.gg timed
# out on all 70 scheduled attempts (11-11..11-29) and was unreachable over TCP
# from the dev box on 12-06. Manual paths stay: `python -m scrapers.spicerack_scraper
# --format modern` and the Event Hub tab. To re-enable, set this to True once a
# manual run returns events; failures are then counted per format and turn the
# Dashboard chip red after FAILING_RUNS in a row.
SPICERACK_SCHEDULED = False


def run_spicerack(formats, enabled=None, state_path=None):
    """RCQs, Store Championships, large paper events. Best-effort (not in
    `outcomes`), but each format's outcome is recorded (#73)."""
    if not (SPICERACK_SCHEDULED if enabled is None else enabled):
        print("\n-- Spicerack SKIPPED (scheduled pull disabled, #73) --")
        return
    from db.scrape_state import write_source_outcome
    for fmt in formats:
        if fmt.lower() not in ("modern", "standard", "pioneer", "legacy", "pauper"):
            continue
        rc = run(f"-m scrapers.spicerack_scraper --format {fmt} --days 30 --top-n 8",
                 f"Spicerack RCQs -- {fmt}")
        write_source_outcome(fmt, "spicerack", "ok" if rc == 0 else "error",
                             error=None if rc == 0 else f"Spicerack: exit {rc}",
                             path=state_path)


def report_data_health(formats, selected_formats=None, rec=None) -> list[str]:
    """Print per-format, per-source recency at the end of the fill and return
    the formats whose scheduled source(s) have gone stale/dead.

    `selected_formats` is the user's preference set; it is passed straight to
    source_recency so "scheduled" is decided against the same snapshot the
    pipeline used. `formats` should be the set actually scraped (the user's
    formats plus the always-on MELEE extras), so Legacy/Pauper can't rot
    unflagged just because they aren't explicitly selected.

    source_recency already detects a silently frozen feed, but only the
    dashboard and the manual data_health_report surfaced it -- the daily fill
    could print "ok" while a source sat dead for weeks. This puts it in the fill
    output. Read-only, best-effort, and deliberately non-fatal: a real event
    drought looks identical to a broken scraper, so it must never fail the
    pipeline. `rec` is injectable for tests."""
    try:
        from analysis.source_recency import source_recency, describe_recency
        if rec is None:
            rec = source_recency(list(formats), selected_formats=selected_formats)
    except Exception as exc:  # never break the fill over a health report
        print(f"[data-health] skipped: {exc}")
        return []
    print("\n=== DATA HEALTH (per-format source recency) ===")
    flagged = []
    for fmt in formats:
        info = rec.get(fmt)
        if not info:
            continue
        for line in describe_recency(fmt, info):
            print(line)
        if info.get("diagnosis") in ("source_stale", "format_stale"):
            stale = ", ".join(info.get("stale_sources") or []) or "?"
            flagged.append(f"{fmt} ({stale})")
    if flagged:
        print("\n!! STALE SOURCE DATA -- a scheduled source stopped bringing new rows: "
              + "; ".join(flagged))
        print("   A real event drought looks the same; once new events exist, recover with:"
              "  python scripts/recover_source.py --format <fmt> --source <src>")
    return flagged


def main():
    from db.scrape_sources import MELEE_ALWAYS
    from db.scrape_state import mark_run
    formats = load_formats()
    print(f"[prefs] Active formats: {', '.join(formats)}")
    try:  # say so in the log when the ML features are off (#72)
        from analysis.ml_status import summary
        print(f"[ml] {summary()}")
    except Exception as e:
        print(f"[ml] status unavailable: {e}")
    mark_run("started")

    outcomes: dict = {}   # {format: [(label, exit code), ...]} -> scrape_state.json

    # MTGTop8 — selected formats only
    for fmt in formats:
        run_source_step("mtgtop8", fmt, outcomes)

    # MTGDecks — auto-pull DISABLED 2026-06-04 per user request.
    # Manual paths still available: fill_database.bat (full rebuild), Settings
    # tab refresh button, Matchup Data tab "scrape" action.
    # To re-enable: restore the M/W/F gate (was `MTGDECKS_DAYS = (0, 2, 4)`).
    today_dow = _dt.date.today().weekday()   # Mon=0, Sun=6 (still used by Untapped block below)
    print("\n-- MTGDecks SKIPPED (auto-pull disabled) --")

    # MTGMelee — selected formats + always-on extras
    melee_formats = list(dict.fromkeys(formats + list(MELEE_ALWAYS)))
    for fmt in melee_formats:
        run_source_step("mtgmelee", fmt, outcomes)
    record_format_outcomes(outcomes)

    run_spicerack(formats)

    # Scryfall enrichment (always)
    run("-m scrapers.scryfall", "Scryfall enrichment")

    # User's Arena games (always; reads local Player.log). Wired into the
    # daily pipeline 2026-05-14 -- previously manual-CLI-only, which meant
    # ranked matches never showed up in Match Log until the user remembered
    # to run the parser. Failure is non-fatal -- the user may not have MTGA
    # running on this machine.
    try:
        from scrapers.mtga_log_parser import (
            parse_log_file, save_matches_to_db, PLAYER_LOG, PLAYER_PREV_LOG,
        )
        all_matches = []
        for log_path in (PLAYER_LOG, PLAYER_PREV_LOG):
            if not os.path.exists(log_path):
                continue
            try:
                all_matches.extend(parse_log_file(log_path))
            except Exception as e:
                print(f"[MTGA log] parse error on {log_path}: {e}")
        if all_matches:
            for fmt in formats:
                n = save_matches_to_db(all_matches, format_name=fmt)
                if n:
                    print(f"[MTGA log] {fmt}: {n} new matches imported")
        else:
            print("[MTGA log] no Player.log found or no matches parsed")
    except Exception as e:
        print(f"[MTGA log] importer error: {e}")

    # Rank progression snapshot from MTGA Player.log (always; cheap)
    try:
        from analysis.rank_tracker import capture_current_rank
        result = capture_current_rank(notes="background_fill")
        if result:
            c = result.get("constructed") or {}
            print(f"[MTGA rank] constructed: {c.get('class')} {c.get('level')} "
                  f"({c.get('wins')}-{c.get('losses')})")
        else:
            print("[MTGA rank] no rank data found in Player.log")
    except Exception as e:
        print(f"[MTGA rank] capture error: {e}")

    # Untapped.gg — mythic leaderboard + premium per-archetype data
    # Throttled to Mon/Wed/Fri (~3x/week) to match MTGDecks cadence.
    # Mythic is public/unauthenticated; premium needs session credentials (see UNTAPPED_README).
    UNTAPPED_DAYS = (0, 2, 4)                # Mon, Wed, Fri
    if today_dow in UNTAPPED_DAYS:
        run("-m scrapers.untapped_mythic_scraper --notes background_fill",
            "Untapped mythic leaderboard")
        run("-m scrapers.untapped_premium_scraper",
            "Untapped premium")
        # Per-rank archetype WR for ALL formats (free meta endpoint).
        # Added to pipeline 2026-05-14 -- previously only ran manually.
        run("-m scrapers.untapped_meta_scraper",
            "Untapped meta (per-rank archetype WR)")
        # Bo1 showcase matchup matrix (free endpoint).
        # Added to pipeline 2026-05-14 -- previously only ran manually.
        run("-m scrapers.untapped_matchup_scraper",
            "Untapped matchup matrix")
        # Replay corpus refresh -- pulls upload-log JSON for any short_id
        # in untapped_entries that doesn't yet have a local replay.
        # Throttled to top 50 by matches_count to keep network usage
        # bounded (~50 * 250KB gz = 12.5 MB per M/W/F run).
        # Added to pipeline 2026-05-14 -- previously only ran manually.
        run("-m scrapers.untapped_replay_fetcher --top 50",
            "Untapped replay fetch (top 50)")
        try:
            from scrapers.untapped_match_log_writer import run as _utw_run
            print("[Untapped] Writing match_log rows from replay corpus...")
            n_new = _utw_run()
            print(f"[Untapped] match_log: {n_new} new rows")
        except Exception as e:
            print(f"[Untapped] match_log writer error: {e}")
        try:
            from db.untapped_decklists import populate_for_all_local_replays
            print("[Untapped] Extracting decklists from replay corpus...")
            dl_stats = populate_for_all_local_replays(skip_existing=True)
            print(f"[Untapped] decklists: {dl_stats}")
        except Exception as e:
            print(f"[Untapped] decklist populator error: {e}")
    else:
        day_name = _dt.date.today().strftime("%a")
        print(f"\n-- Untapped SKIPPED (throttled to M/W/F, today is {day_name}) --")

    # Archetype normalization -- DRY RUN ONLY (#17): never --apply unattended.
    # A nightly, unbacked mass-rename of the live decks table is an operational risk,
    # so the scheduled job only LOGS the pending renames. Applying them is a manual,
    # backed-up step: `python -m analysis.archetypes --apply` (or
    # `scripts/audit_pending_renames.py` for a read-only report first).
    run("-m analysis.archetypes", "Archetype normalization (dry-run -- no writes)")

    # Predictions (#69): score every week that has ended, and log next week's
    # once a week. Best-effort -- nothing ran these before, so 214 predictions
    # sat unvalidated.
    run("-m analysis.query validate-predictions", "Validate predictions")
    if today_dow == 0:
        for fmt in formats:
            run(f"-m analysis.query predict --format {fmt}", f"Predictions -- {fmt}")
        # Sideboard guides (#69): the Skill Issue Magic sheet was only synced from
        # a GUI button, so the newest guide was a year old. Weekly, best-effort,
        # INSERT OR IGNORE only (never rewrites an existing guide row).
        run("-m scrapers.guides", "Sideboard guides sync")

    # Archive maintenance (always)
    maint_rc = run("-m db.maintenance", "Archive maintenance")

    # Data-health visibility: surface a silently-frozen match source in the fill
    # output itself. source_recency already detects it, but only the dashboard
    # showed it, so the fill could print "ok" while a feed sat dead for weeks.
    # Read-only, best-effort, non-fatal -- a real drought must not fail the run.
    try:
        # Cover every format the pipeline actually scrapes (user formats + the
        # always-on MELEE extras), but keep "scheduled" decided against the
        # user's own preference snapshot -- so Legacy/Pauper are watched without
        # mtgtop8 being miscounted as scheduled for the always-on extras.
        report_data_health(melee_formats, selected_formats=formats)
    except Exception as _exc:  # pragma: no cover - never break the fill
        print(f"[data-health] skipped: {_exc}")

    # Surface real failures (#16): the scheduled task used to report success no
    # matter what. Exit non-zero if any CORE step failed, so Task Scheduler (and
    # background_fill.bat, which now propagates this code) records the failure.
    failed = pipeline_failures(outcomes, maint_rc)
    if failed:
        print(f"\n*** PIPELINE INCOMPLETE -- {len(failed)} core step(s) failed: "
              f"{', '.join(failed)} ***")
        sys.exit(2)

    mark_run("finished")
    print("\n[done] Background fill complete.")


if __name__ == "__main__":
    main()

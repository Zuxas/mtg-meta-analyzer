"""
Win rate and performance tracking for MTG archetypes.

Important note on data limitations:
  MTGTop8 publishes top finishing decklists, not full round-by-round records.
  True match W/L is not available from this source. Where "win %" is shown,
  it is ESTIMATED from placement tiers in known event formats (see _estimate_record).
  All estimates are labeled clearly so you know what's real vs inferred.

Core functions (no UI coupling):
    parse_date_range(text)
    get_archetype_stats(archetype, format_name, event_type, since, until)
    get_meta_standings(format_name, event_type, min_appearances, top, since, until)
    get_archetype_trend(archetype, format_name, weeks, event_type, since, until)
    get_head_to_head(archetype_a, archetype_b, format_name, since, until)
    get_archetype_matchups(archetype, format_name, since, until, min_shared_events)
    get_matchup_matrix(format_name, min_appearances, since, until, top)
    optimize_field_composition(field, format_name, since, until)
"""

import re
from datetime import datetime, timedelta
from db.database import get_connection, get_combined_connection
from db.helpers import SQL_NORM_DATE, normalize_event_date
from core.query_engine.dedup_filters import apply_deck_filters

# Archetype names to exclude from real-match win rate calculations.
# These are melee.gg placeholder labels for decks with no name or unrecognized type.
EXCLUDE_ARCHETYPES = frozenset({
    "Decklist",
    "All Other Decklists",
    "Rogue Decklists",
    "Others",
    "Other",
})

from db.formats import format_clause, is_all_formats as _is_all_formats  # noqa: E402


def is_all_formats(fmt) -> bool:
    """True if `fmt` represents the cross-format sentinel (see db.formats.is_all_formats).
    For SQL filtering use db.formats.format_clause -- "all" means the SUPPORTED formats."""
    return _is_all_formats(fmt)


# Simple TTL cache for expensive queries (60-second expiry)
_query_cache: dict = {}  # key → (timestamp, result)
_CACHE_TTL = 60  # seconds


def _cached(key, fn):
    """Return cached result if <60s old, otherwise call fn() and cache.

    Keyed on the database paths too, so a result computed against one
    database is never served for another (e.g. a test's tmp DB getting the
    real DB's numbers from an earlier call in the same process, #12).
    """
    import time
    import db.database as _dbm
    key = (_dbm.DB_PATH, _dbm.ARCHIVE_PATH, key)
    now = time.time()
    if key in _query_cache:
        ts, result = _query_cache[key]
        if now - ts < _CACHE_TTL:
            return result
    result = fn()
    _query_cache[key] = (now, result)
    return result


# ---------------------------------------------------------------------------
# Natural language date range parsing (extracted to analysis/date_parsing.py)
# ---------------------------------------------------------------------------
from analysis.date_parsing import _MONTH_MAP, _parse_single_date, parse_date_range  # noqa: F401

# ---------------------------------------------------------------------------
# Match record estimation
# ---------------------------------------------------------------------------

_TOTAL_PLAYERS = {
    "mtgo_challenge_32": 32,
    "mtgo_challenge_64": 64,
    "mtgo_league":        5,
    "mtgo_preliminary":  32,
}

_POINTS = {1: 8, 2: 6, 3: 5, 4: 5, 5: 4, 6: 4, 7: 4, 8: 4}


def _swiss_rounds(total_players):
    if total_players <= 8:   return 3
    if total_players <= 16:  return 4
    if total_players <= 32:  return 5
    if total_players <= 64:  return 6
    return 7


def _estimate_record(placement, event_type, max_placement):
    """
    Estimate match wins/losses from placement.
    Returns (wins, losses, is_estimated: bool).
    League 5-0 is the only exact record; all others are estimated.
    """
    if event_type == "mtgo_league":
        return 5, 0, False

    total = _TOTAL_PLAYERS.get(event_type)
    if total is None:
        total = max(max_placement * 2, 8)

    rounds = _swiss_rounds(total)
    top8 = total >= 8

    if top8 and placement <= 8:
        top8_wins   = {1: 3, 2: 2, 3: 1, 4: 1, 5: 0, 6: 0, 7: 0, 8: 0}
        top8_losses = {1: 0, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1, 8: 1}
        swiss_wins   = rounds - 1
        swiss_losses = 1
        w = swiss_wins  + top8_wins.get(placement, 0)
        l = swiss_losses + top8_losses.get(placement, 0)
    else:
        fraction = 1.0 - (placement - 1) / max(max_placement - 1, 1)
        max_wins = rounds - 1
        min_wins = rounds // 2
        w = round(min_wins + fraction * (max_wins - min_wins))
        l = rounds - w

    return max(w, 0), max(l, 0), True


def _performance_score(placement, max_placement):
    if max_placement <= 1:
        return 100.0
    return round(100 * (1 - (placement - 1) / (max_placement - 1)), 1)


def _points_for_placement(placement):
    return _POINTS.get(placement, 1 if placement <= 16 else 0)


def _parse_date(date_str):
    for fmt in ('%d/%m/%y', '%d/%m/%Y', '%Y-%m-%d'):
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except (ValueError, AttributeError):
            continue
    return None


def _dt_to_db_str(dt):
    # ISO, to compare against _DATE_KEY / _MATCH_DATE_KEY (SQL_NORM_DATE output)
    return dt.strftime('%Y-%m-%d') if dt else None


# Normalize stored dates to ISO for correct ordering and filtering.
# MTGTop8 stores DD/MM/YY; MTGDecks stores YYYY-MM-DD; the guides sheet
# DD/MM/YYYY. One expression for every site: db.helpers.SQL_NORM_DATE
# (2026-09-21 sweep -- the inline copies read 4-digit years as 2020).
_DATE_KEY = SQL_NORM_DATE.format(col="e.date")

# Same normalization for the matches table's event_date column.
# The matches scraper may write DD/MM/YY (MTGTop8 origin) or YYYY-MM-DD
# (MTGMelee). Plain string comparison against a YYYY-MM-DD 'since' string
# produces wrong results for any DD/MM/YY date whose day ≥ 20 (e.g.
# '21/03/24' compares as '21...' > '2026...' = True, pulling in old data).
_MATCH_DATE_KEY = SQL_NORM_DATE.format(col="event_date")


def _match_window(since=None, until=None):
    """(sql, params) limiting matches to [since, until) on the normalized date.

    `until` is exclusive so a "prior period" ending at the current period's
    start (Dashboard trend arrows) does not share a day with it (#28)."""
    sql, params = "", []
    if since:
        sql += f" AND ({_MATCH_DATE_KEY}) >= ?"
        params.append(_dt_to_db_str(since))
    if until:
        sql += f" AND ({_MATCH_DATE_KEY}) < ?"
        params.append(_dt_to_db_str(until))
    return sql, params


# ---------------------------------------------------------------------------
# Core DB queries
# ---------------------------------------------------------------------------

# Paper vs online. Events scraped before mid-2026 carry an event_type; newer ones
# do not, so an online event is one typed mtgo_* OR untyped with MTGO in its name.
# Everything else counts as paper (a few untyped online leagues slip through).
_ONLINE_SQL = ("(COALESCE(e.event_type, '') LIKE 'mtgo%' OR (e.event_type IS NULL AND "
               "(lower(e.name) LIKE '%mtgo%' OR lower(e.name) LIKE '%magic online%')))")
# ponytail: one process-wide scope ("paper" / "online" / None) set by the Dashboard
# switch, so every screen shows the same field. Pass event_type explicitly if two
# views ever need different scopes at once.
_SCOPE = {"v": None}


def set_event_scope(scope):
    """'paper', 'online' or None (all events) for every query that names no event_type."""
    _SCOPE["v"] = scope if scope in ("paper", "online") else None


def get_event_scope():
    return _SCOPE["v"]


def _event_clause(event_type):
    """(sql, params) for an event_type argument; None falls back to the app scope."""
    event_type = event_type or _SCOPE["v"]
    if event_type == "online":
        return f" AND {_ONLINE_SQL}", []
    if event_type == "paper":
        return f" AND NOT {_ONLINE_SQL}", []
    if event_type:
        return " AND e.event_type = ?", [event_type]
    return "", []


def _fetch_appearances(conn, archetype, format_name=None, event_type=None,
                       since=None, until=None,
                       dedup_cross_source=True, unique_player_decks=False):
    """
    Return all deck appearances for an archetype with event context.
    since/until: datetime objects or None.

    dedup_cross_source (default True):
        Remove rows where the same 75 cards were scraped from multiple sources
        for the same real event (matched by deck_fingerprint + event_fingerprint).
        Prevents double-counting ~7% of standard decks that appear in both
        mtgtop8 and mtgdecks.

    unique_player_decks (default False):
        Collapse a player's repeated appearances with the same 75 to their
        single best result.  Useful for "unique builds" views; off by default
        so each tournament appearance counts as a separate data point.
    """
    q = """
        SELECT
            d.id              AS deck_id,
            d.archetype,
            d.player,
            d.placement,
            d.deck_fingerprint,
            e.id              AS event_id,
            e.name            AS event_name,
            e.date,
            e.format,
            e.event_type,
            e.source          AS event_source,
            e.event_fingerprint,
            e.event_fingerprint_cs,
            (SELECT MAX(d2.placement) FROM decks d2 WHERE d2.event_id = e.id)
                              AS max_placement
        FROM decks d
        JOIN events e ON e.id = d.event_id
        WHERE lower(d.archetype) IN ({names})
    """
    # Exact (case-insensitive): a substring match folded "Eldrazi Tron" into
    # "Tron" and "Domain Zoo" into "Zoo" (#29). Callers pass canonical names.
    # The format's crosswalk siblings count as the same deck (#70): standings
    # group them under one name, so a lookup by that name must find them all.
    from analysis.label_crosswalk import siblings
    names = siblings(archetype, format_name)
    q = q.format(names=",".join("lower(?)" for _ in names))
    params = list(names)

    _fc, _fp = format_clause(format_name, "e.format")
    q += _fc
    params += _fp
    _ec, _ep = _event_clause(event_type)
    q += _ec
    params += _ep
    if since:
        q += f" AND {_DATE_KEY} >= ?"
        params.append(_dt_to_db_str(since))
    if until:
        q += f" AND {_DATE_KEY} <= ?"
        params.append(_dt_to_db_str(until))

    q += f" ORDER BY {_DATE_KEY} DESC, d.placement ASC"
    rows = conn.execute(q, params).fetchall()
    return apply_deck_filters(rows, dedup_cross_source=dedup_cross_source,
                              unique_player_decks=unique_player_decks)


def _appearances_by_name(conn, format_name, since=None, until=None):
    """Every deck appearance in the format, grouped by lower-cased stored name,
    in the order `_fetch_appearances` returns them (newest first, then placing).
    One table scan in place of one per archetype: `lower(archetype) IN (...)`
    cannot use an index, so 194 opponents were 194 scans (5.6 s). `max_placement`
    is not computed here (NULL): the placement matchup maths never reads it."""
    q = """
        SELECT d.id AS deck_id, d.archetype, d.player, d.placement, d.deck_fingerprint,
               e.id AS event_id, e.name AS event_name, e.date, e.format, e.event_type,
               e.source AS event_source, e.event_fingerprint, e.event_fingerprint_cs,
               NULL AS max_placement
        FROM decks d
        JOIN events e ON e.id = d.event_id
        WHERE d.archetype != ''
    """
    params = []
    _fc, _fp = format_clause(format_name, "e.format")
    q += _fc
    params += _fp
    _ec, _ep = _event_clause(None)
    q += _ec
    params += _ep
    if since:
        q += f" AND {_DATE_KEY} >= ?"
        params.append(_dt_to_db_str(since))
    if until:
        q += f" AND {_DATE_KEY} <= ?"
        params.append(_dt_to_db_str(until))
    q += f" ORDER BY {_DATE_KEY} DESC, d.placement ASC"
    out = {}
    for i, r in enumerate(conn.execute(q, params).fetchall()):
        out.setdefault(r["archetype"].lower(), []).append((i, r))
    return out


def _est_record_totals(rows):
    """(estimated wins, estimated losses) summed over appearance rows."""
    w = l = 0
    for r in rows:
        a, b, _ = _estimate_record(r["placement"], r["event_type"], r["max_placement"])
        w += a
        l += b
    return w, l


def _centered(raw, field_w, field_l):
    """An archetype's estimated win rate, re-based so the field average is 50%.

    The raw estimate is the record of decks that made the published results --
    an MTGO league list is 5-0 by definition -- so every archetype read 60-75%
    and all of them were "Pillar" (Standard dashboard, 2026-12-29). The same
    survivorship lifts every deck about equally, so what carries information is
    the gap to the field's own estimate. 50% + that gap is on the scale a
    player expects and lines up with real match win rates."""
    total = field_w + field_l
    if raw is None or not total:
        return raw
    return round(min(max(0.5 + raw - field_w / total, 0.0), 1.0), 3)


_FIELD_ROWS_CACHE: dict = {}


def _field_rows(format_name, event_type, since, until, include_archive):
    """Every deck's (date, placement, event_type, max_placement) in the window --
    the field an archetype trend is centered against. Cached for 2 minutes: a
    chart asks for a dozen archetype trends over the same window."""
    import time
    key = (format_name, event_type or _SCOPE["v"], _dt_to_db_str(since), _dt_to_db_str(until), include_archive)
    hit = _FIELD_ROWS_CACHE.get(key)
    if hit and time.time() - hit[0] < 120:
        return hit[1]
    q = """
        SELECT e.date, d.placement, e.event_type, e.id AS event_id, d.archetype AS archetype,
               (SELECT MAX(d2.placement) FROM decks d2 WHERE d2.event_id = e.id) AS max_placement
        FROM decks d JOIN events e ON e.id = d.event_id
        WHERE 1=1
    """
    fc, params = format_clause(format_name, "e.format")
    q += fc
    _ec, _ep = _event_clause(event_type)
    q += _ec
    params += _ep
    if since:
        q += f" AND {_DATE_KEY} >= ?"
        params.append(_dt_to_db_str(since))
    if until:
        q += f" AND {_DATE_KEY} <= ?"
        params.append(_dt_to_db_str(until))
    conn = get_combined_connection(include_archive=include_archive)
    try:
        rows = [(_parse_date(r["date"]), r) for r in conn.execute(q, params).fetchall()]
    finally:
        conn.close()
    _FIELD_ROWS_CACHE[key] = (time.time(), rows)
    return rows


def _aggregate_appearances(rows):
    if not rows:
        return None

    appearances   = len(rows)
    event_ids     = {r["event_id"] for r in rows}
    wins          = sum(1 for r in rows if r["placement"] == 1)

    # Top-8 rate is measured only over appearances where making top 8 was
    # observable.  max_placement is the deepest placement RECORDED for the
    # event, so a field that stops short of 8th (MTGO leagues publish only
    # 5-0 decks; partial paper coverage) tells us nothing -- every deck in it
    # is "top 8" by default.  Counting those in the numerator while excluding
    # them from the denominator made the ratio span two different sets and
    # produced rates above 100%.
    top8_rows     = [r for r in rows if r["max_placement"] >= 8]
    top8_eligible = len(top8_rows)
    top8          = sum(1 for r in top8_rows if r["placement"] <= 8)

    total_est_w = total_est_l = 0
    total_score = total_pts   = 0

    for r in rows:
        w, l, _ = _estimate_record(r["placement"], r["event_type"], r["max_placement"])
        total_est_w += w
        total_est_l += l
        total_score += _performance_score(r["placement"], r["max_placement"])
        total_pts   += _points_for_placement(r["placement"])

    est_total  = total_est_w + total_est_l
    est_winpct = total_est_w / est_total if est_total else 0.0

    return {
        "appearances":       appearances,
        "unique_events":     len(event_ids),
        "event_wins":        wins,
        "win_rate":          round(wins / len(event_ids), 3) if event_ids else 0,
        "top8_appearances":  top8,
        "top8_eligible":     top8_eligible,
        # None, not 0.0, when nothing was measurable: 0.0 renders as a
        # confident "0% top-8 rate" for an archetype that may have made every
        # cut it played.  None is the sentinel the match-derived paths below
        # already emit and every display site already handles.
        "top8_rate":         round(top8 / top8_eligible, 3) if top8_eligible else None,
        "avg_performance":   round(total_score / appearances, 1),
        "total_points":      total_pts,
        "avg_points":        round(total_pts / appearances, 2),
        "est_match_wins":    total_est_w,
        "est_match_losses":  total_est_l,
        "est_match_winpct":  round(est_winpct, 3),
        "est_note":          "Match W/L estimated from placement tiers -- not actual records",
    }


def _best_per_event(rows):
    """Reduce appearance rows to {event_id: best_placement}."""
    best = {}
    for r in rows:
        eid = r["event_id"]
        if eid not in best or r["placement"] < best[eid]:
            best[eid] = r["placement"]
    return best


def _matchup_stats(self_best, opp_best):
    """
    Compute placement-based matchup stats given two {event_id: placement} dicts.
    Returns dict with wins/losses/ties/win_rate/shared_events, or None if no shared events.
    """
    shared = set(self_best) & set(opp_best)
    if not shared:
        return None

    wins = losses = ties = 0
    self_pl = []
    opp_pl  = []
    for eid in shared:
        sp = self_best[eid]
        op = opp_best[eid]
        self_pl.append(sp)
        opp_pl.append(op)
        if sp < op:
            wins += 1
        elif op < sp:
            losses += 1
        else:
            ties += 1

    total = len(shared)
    return {
        "wins":             wins,
        "losses":           losses,
        "ties":             ties,
        "win_rate":         round(wins / total, 3),
        "shared_events":    total,
        "avg_placement":    round(sum(self_pl) / total, 1),
        "opp_avg_placement": round(sum(opp_pl) / total, 1),
    }


def _confidence_label(shared_events):
    if shared_events is None or shared_events == 0:
        return "none"
    if shared_events >= 8:
        return "high"
    if shared_events >= 3:
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_archetype_stats(archetype, format_name="standard", event_type=None,
                        include_archive=False, since=None, until=None,
                        dedup_cross_source=True, unique_player_decks=False):
    """
    Full performance stats for one archetype.
    since/until: datetime objects (use parse_date_range() for natural language input).
    """
    conn = get_combined_connection(include_archive=include_archive)
    try:
        rows = _fetch_appearances(conn, archetype, format_name, event_type, since, until,
                                  dedup_cross_source=dedup_cross_source,
                                  unique_player_decks=unique_player_decks)
    finally:
        conn.close()

    if not rows:
        return None

    stats = _aggregate_appearances(rows)
    stats["archetype"]         = archetype
    stats["format"]            = format_name
    stats["event_type_filter"] = event_type
    return stats


def get_meta_standings(format_name="standard", event_type=None,
                       min_appearances=3, top=20, include_archive=False,
                       since=None, until=None,
                       dedup_cross_source=True, unique_player_decks=False,
                       sort_by="appearances"):
    """
    Standings for all archetypes in a format.
    Returns list of stats dicts sorted by ``sort_by`` descending:
    "appearances" (default: the most-played decks, i.e. "the field") or
    "avg_points" (placement performance; opt in, and use a real
    min_appearances floor -- with the default floor of 3 the best average
    finishers are decks almost nobody plays, #70).

    Each dict's ``meta_share`` is the archetype's fraction of the whole
    filtered field (``total_field`` decks, after dedup), so it does not
    change with ``top`` or ``min_appearances`` (#23).

    Uses a single bulk query (instead of one query per archetype) to avoid
    the N+1 performance problem on large databases.

    dedup_cross_source (default True):
        Remove cross-source duplicates before counting.  Without this, decks
        scraped from both mtgtop8 and mtgdecks inflate every archetype's
        appearance count and meta-share by ~7% in standard.

    unique_player_decks (default False):
        Collapse a player's repeated identical 75 to their best result.
    """
    from collections import defaultdict

    conn = get_combined_connection(include_archive=include_archive)
    try:
        # Single query: fetch all deck+event rows for the format at once.
        # max_placement per event is pre-aggregated via a subquery join.
        q = """
            SELECT
                d.id              AS deck_id,
                d.archetype,
                d.player,
                d.placement,
                d.deck_fingerprint,
                e.id              AS event_id,
                e.name            AS event_name,
                e.date,
                e.format,
                e.event_type,
                e.source          AS event_source,
                e.event_fingerprint,
                e.event_fingerprint_cs,
                mp.max_placement
            FROM decks d
            JOIN events e ON e.id = d.event_id
            JOIN (
                SELECT event_id, MAX(placement) AS max_placement
                FROM decks
                GROUP BY event_id
            ) mp ON mp.event_id = e.id
            WHERE d.archetype != ''
        """
        params = []
        _all_fmts = is_all_formats(format_name)
        _fc, _fp = format_clause(format_name, "e.format")
        q += _fc
        params += _fp
        _ec, _ep = _event_clause(event_type)
        q += _ec
        params += _ep
        if since:
            q += f" AND ({_DATE_KEY}) >= ?"
            params.append(_dt_to_db_str(since))
        if until:
            q += f" AND ({_DATE_KEY}) <= ?"
            params.append(_dt_to_db_str(until))

        all_rows = conn.execute(q, params).fetchall()
    finally:
        conn.close()

    # Remove cross-source and/or player duplicates before counting.
    # This must happen before grouping so appearance counts are accurate.
    all_rows = apply_deck_filters(all_rows, dedup_cross_source=dedup_cross_source,
                                  unique_player_decks=unique_player_decks)

    # Group by archetype in Python, then aggregate each group.
    # In cross-format mode, key on (archetype, format) so a collision like
    # 'Dimir Midrange' in both Standard and Modern stays distinguishable.
    arch_rows = defaultdict(list)
    # field_label(): one name per deck where this meets the match results
    # (mtgtop8 "Instant Reanimator" = melee "Goryo's Vengeance"), per format.
    from analysis.label_crosswalk import apply_crosswalk as field_label
    for row in all_rows:
        fmt = (row["format"] or "").lower()
        arch = field_label(row["archetype"], fmt)
        arch_rows[(arch, fmt) if _all_fmts else arch].append(row)

    field_w, field_l = _est_record_totals(all_rows)
    results = []
    for key, rows in arch_rows.items():
        if len(rows) < min_appearances:
            continue
        stats = _aggregate_appearances(rows)
        stats["est_match_winpct_raw"] = stats["est_match_winpct"]
        stats["est_match_winpct"] = _centered(stats["est_match_winpct"], field_w, field_l)
        stats["est_note"] = ("Estimated from placements, re-based so the field average is 50% "
                             "-- not actual match records")
        if _all_fmts:
            arch, fmt = key
            stats["archetype"] = f"{arch} ({fmt.capitalize()})"
            stats["format"] = fmt
        else:
            stats["archetype"] = key
        results.append(stats)

    # top8_rate is None when no event in an archetype's sample recorded a field
    # deep enough to measure top-8 conversion. Python only compares the second
    # tuple element when the first ties, so a bare None here raises TypeError
    # exactly when two archetypes share an avg_points -- common, since it is a
    # rounded average. Unmeasurable sorts last: an unknown rate must not
    # outrank a measured one.
    # Label first, then the stable ranking sort: exact ties land in label
    # order instead of SQL row order, which an index can change (#68).
    results.sort(key=lambda s: s["archetype"])
    if sort_by == "appearances":
        results.sort(key=lambda s: (s["appearances"], s["avg_points"]), reverse=True)
    elif sort_by == "avg_points":
        results.sort(key=lambda s: (s["avg_points"],
                                    s["top8_rate"] if s["top8_rate"] is not None
                                    else -1.0),
                     reverse=True)
    else:
        raise ValueError(f"sort_by must be 'avg_points' or 'appearances', not {sort_by!r}")

    trimmed = results[:top]

    # meta_share: the fraction of the returned field each archetype makes up.
    # _meta_standings_from_matches (below) has always emitted this key, but
    # this placement-based path -- the default, and the one nearly every
    # caller actually gets -- did not. Consumers written against the documented
    # shape therefore did `s.get("meta_share", 0)` and silently received 0
    # every time: the Prep Checklist showed 0.0% for every opponent and, worse,
    # its readiness rule (>= 5% share -> "GAP") could never fire, so a missing
    # sideboard plan against a 25%-of-the-field deck read "LOW PRIO".
    # The denominator is the whole filtered field, not the trimmed list:
    # dividing by the returned rows made the share depend on `top` and on
    # which archetypes placed well, so a popular deck with mediocre finishes
    # could vanish while small high-placing decks were inflated (#23).
    total_field = len(all_rows)
    for _s in trimmed:
        _s["meta_share"] = (round(_s["appearances"] / total_field, 4)
                            if total_field else 0.0)
        _s["total_field"] = total_field

    # Fallback: if decks data is too sparse (most-played archetype < 20
    # appearances, or the whole field < 100 decks), use the matches table.
    # Judged on the field, not the trimmed list, so a small `top` alone
    # doesn't switch data sources.
    top_apps = max((s["appearances"] for s in results), default=0)
    total_apps = total_field
    if top_apps < 20 or total_apps < 100:
        fallback = _meta_standings_from_matches(format_name, since, until, top,
                                                min_appearances)
        if fallback:
            return fallback

    return trimmed


def recent_meta_standings(format_name="standard", top=20, days=28, **kw):
    """The decks being played NOW, most played first.

    Pickers and prep screens called get_meta_standings() with no window, which
    is all-time: on 2026-12-29 the Standard prep checklist led with Izzet Prowess
    (7.5% all-time) while the last month was Azorius Momo 16%. Widens to 90 days,
    then all-time, when the recent window is thin (a format with few events)."""
    kw.setdefault("min_appearances", 2)
    kw.setdefault("sort_by", "appearances")
    # The newest ban is the boundary, not the rolling window: a 28-day window that
    # reaches back past a ban still lists the decks it removed (and their share).
    floor = _ban_floor(format_name)
    rows = []
    for d in (days, 90):
        since = datetime.now() - timedelta(days=d)
        if floor and floor > since:
            since = floor
        rows = get_meta_standings(format_name, top=top, since=since, **kw)
        if len(rows) >= min(top, 8):
            return rows
    return get_meta_standings(format_name, top=top, **kw) or rows


def _ban_floor(format_name):
    """Datetime of the format's newest ban (format_events.json), or None."""
    try:
        from analysis.tournament import newest_ban
        ban = newest_ban(format_name)
        # the day AFTER: events dated on the ban day were played with pre-ban lists
        return datetime.strptime(ban[0], "%Y-%m-%d") + timedelta(days=1) if ban else None
    except Exception:
        return None


def _meta_standings_from_matches(format_name, since=None, until=None,
                                 top=20, min_appearances=3):
    """
    Build meta standings from the matches table (melee.gg data) as a fallback
    when the decks table has stale or missing data for the requested format/timeframe.

    Returns a list of dicts compatible with get_meta_standings() output.
    """
    # `until` was accepted but never applied, so a closed "prior" window ran to today (#28).
    real_wrs = get_real_archetype_winrates(format_name, since=since, min_matches=0, until=until)
    try:
        mirrors = _mirror_counts(format_name, since, until)
    except Exception:
        mirrors = {}

    # Seats: each non-mirror match puts the archetype in one seat, a mirror
    # in two. #26 took mirrors out of the win rate, so they are added back
    # here -- including archetypes that ONLY played mirrors, which have no
    # real-WR row at all. The >= 5 seat cut is the old min_matches=5 (which
    # counted both mirror seats), so the same archetypes qualify as before.
    seats = {a: v["total"] for a, v in real_wrs.items()}
    for a, m in mirrors.items():
        seats[a] = seats.get(a, 0) + 2 * m
    seats = {a: n for a, n in seats.items() if n >= 5}
    if not seats:
        return []
    total = sum(seats.values())

    results = []
    for arch, n in seats.items():
        if arch in EXCLUDE_ARCHETYPES:
            continue
        if n < min_appearances:
            continue
        # Mirror-only: every match it played was a mirror, which is exactly
        # 50% (and what this path reported before #26). That describes the
        # mirrors, not how it does against the field; non_mirror_matches == 0
        # is how a caller tells the two apart.
        wr = real_wrs[arch]["win_rate"] if arch in real_wrs else 0.5
        results.append({
            "archetype":         arch,
            "appearances":       n,
            "meta_share":        round(n / total, 4) if total else 0,
            "est_match_winpct":  wr,
            "non_mirror_matches": real_wrs.get(arch, {}).get("total", 0),
            "avg_points":        0,
            "top8_rate":         None,
            "event_wins":        0,
            "_source":           "matches",  # marker for dashboard warning
        })

    results.sort(key=lambda s: -s["appearances"])
    return results[:top]


def _parse_match_date(raw: str):
    """Parse event_date from matches table (YYYY-MM-DD, DD/MM/YY or DD/MM/YYYY)."""
    iso = normalize_event_date(raw)
    return datetime.strptime(iso, "%Y-%m-%d") if iso else None


def _archetype_trend_from_matches(archetype, format_name, weeks, since, until,
                                   granularity="weekly"):
    """
    Build archetype trend data from the matches table as a fallback when the
    decks table has no data for this archetype.

    Groups matches by time bucket, counts appearances and calculates win rate.
    Returns the same data structure as get_archetype_trend().
    """
    from db.database import get_connection

    window_end   = until or datetime.now()
    window_start = since or (window_end - timedelta(weeks=weeks or 52))

    excl_ph = ",".join("?" * len(EXCLUDE_ARCHETYPES))
    excl_list = list(EXCLUDE_ARCHETYPES)

    # Query ALL matches for this archetype (no date filter in SQL — we filter in Python
    # because dates use mixed formats DD/MM/YY and YYYY-MM-DD)
    # 'all' / None must span every format here too -- this fallback used to
    # filter `format = 'all'` literally, so once the decks table thinned out
    # (Standard, 2026-09) fmt='all' returned nothing while 'standard' worked.
    fmt_clause, fmt_params = format_clause(format_name)   # 'all' = the supported formats
    from analysis.label_crosswalk import siblings
    names = siblings(archetype, format_name)       # the deck's other stored names (#70)
    name_ph = ",".join("?" * len(names))
    q = f"""
        SELECT event_date, result, player1_arch, player2_arch
        FROM matches
        WHERE (player1_arch IN ({name_ph}) OR player2_arch IN ({name_ph}))
          {fmt_clause}
          AND player1_arch NOT IN ({excl_ph})
          AND player2_arch NOT IN ({excl_ph})
          AND result IS NOT NULL
    """
    params = names + names + fmt_params + excl_list + excl_list

    try:
        with get_connection() as conn:
            rows = conn.execute(q, params).fetchall()

            total_q = f"""
                SELECT event_date, COUNT(*) as n
                FROM matches
                WHERE result IS NOT NULL
                  {fmt_clause}
                  AND player1_arch NOT IN ({excl_ph})
                  AND player2_arch NOT IN ({excl_ph})
                GROUP BY event_date
            """
            total_params = fmt_params + excl_list + excl_list
            total_rows = conn.execute(total_q, total_params).fetchall()
    except Exception:
        return []

    if not rows:
        return []

    # Buckets
    is_daily = granularity == "daily"
    if is_daily:
        num_buckets = min(max(1, (window_end - window_start).days + 1), 90)
        bucket_delta = timedelta(days=1)
    else:
        span_weeks = max(1, int((window_end - window_start).days / 7) + 1)
        num_buckets = min(span_weeks, weeks if weeks is not None else span_weeks)
        bucket_delta = timedelta(weeks=1)

    mine = set(names)
    weekly = []
    for w in range(num_buckets):
        bucket_end   = window_end - bucket_delta * w
        bucket_start = window_end - bucket_delta * (w + 1)

        wins = losses = draws = appearances = 0
        total_in_bucket = 0

        for r in rows:
            d = _parse_match_date(r["event_date"])
            if d is None or not (bucket_start <= d < bucket_end):
                continue
            # Seats, not matches (#28): a match seats two decks, a mirror is
            # both of them -- and a mirror says nothing about win rate (#26).
            is_p1, is_p2 = r["player1_arch"] in mine, r["player2_arch"] in mine
            if is_p1 and is_p2:
                appearances += 2
                continue
            appearances += 1
            if r["result"] == "draw":
                draws += 1
            elif (r["result"] == "player1" and is_p1) or (r["result"] == "player2" and not is_p1):
                wins += 1
            else:
                losses += 1

        for r in total_rows:
            d = _parse_match_date(r["event_date"])
            if d is not None and bucket_start <= d < bucket_end:
                total_in_bucket += 2 * r["n"]   # seats

        if appearances == 0 and total_in_bucket == 0:
            continue

        decisive = wins + losses
        wr = wins / decisive if decisive else None
        meta_share = (appearances / total_in_bucket) if total_in_bucket else 0

        weekly.append({
            "week_start":            bucket_start.strftime("%Y-%m-%d"),
            "week_end":              bucket_end.strftime("%Y-%m-%d"),
            "appearances":           appearances,
            "total_decks_in_format": total_in_bucket,
            "meta_share":            round(meta_share, 4),
            "top8_rate":             None,
            "avg_points":            None,
            "event_wins":            0,
            "est_winpct":            round(wr, 4) if wr is not None else None,
        })

    return weekly


def get_archetype_trend(archetype, format_name="standard", weeks=8,
                        event_type=None, include_archive=False,
                        since=None, until=None,
                        dedup_cross_source=True, unique_player_decks=False,
                        granularity="weekly"):
    """
    Time-bucketed performance breakdown for an archetype.
    If since/until are given, buckets the window they define.
    Returns list of stats dicts, most recent first.

    granularity: "weekly" (default, ISO week buckets) or "daily" (calendar day buckets).

    Note: when dedup_cross_source=True, the total_decks_in_format denominator
    uses COUNT(DISTINCT deck_fp + event_fp_cs) to match the numerator's dedup
    logic.  When unique_player_decks=True, the denominator is left as a raw
    per-event count because that filter is a global cross-event dedup that
    cannot be expressed as a per-event GROUP BY; meta_share may be slightly
    underestimated in that case, but the effect is small and trend direction
    is unaffected.
    """
    conn = get_combined_connection(include_archive=include_archive)
    try:
        all_rows = _fetch_appearances(conn, archetype, format_name, event_type, since, until,
                                      dedup_cross_source=dedup_cross_source,
                                      unique_player_decks=unique_player_decks)
    finally:
        conn.close()

    if not all_rows:
        # Fallback: try matches table when decks table has no data for this archetype
        fallback = _archetype_trend_from_matches(
            archetype, format_name, weeks, since, until, granularity)
        return fallback

    conn2 = get_combined_connection(include_archive=include_archive)
    try:
        # When dedup_cross_source is active, count distinct (deck_fp, event_fp_cs)
        # pairs per event so the denominator uses the same dedup logic as the
        # numerator.  NULL fingerprints fall back to d.id (same as the filter:
        # rows with NULL fingerprints pass through and are counted individually).
        # unique_player_decks cannot be expressed as a per-event GROUP BY (it is a
        # global cross-event dedup), so the denominator is left raw in that case.
        if dedup_cross_source:
            count_expr = (
                "COUNT(DISTINCT COALESCE("
                "d.deck_fingerprint || '|' || e.event_fingerprint_cs,"
                "CAST(d.id AS TEXT)"
                ")) as n"
            )
        else:
            count_expr = "COUNT(d.id) as n"

        total_q = f"""
            SELECT e.date, {count_expr}
            FROM decks d JOIN events e ON e.id = d.event_id
            WHERE 1=1
        """
        # format_clause, like the numerator: a literal compare made "all"
        # match nothing, so every bucket's share was 0 (#27).
        _fc, total_params = format_clause(format_name, "e.format")
        total_q += _fc
        if since:
            total_q += f" AND {_DATE_KEY} >= ?"
            total_params.append(_dt_to_db_str(since))
        if until:
            total_q += f" AND {_DATE_KEY} <= ?"
            total_params.append(_dt_to_db_str(until))
        total_q += " GROUP BY e.id"
        total_rows = conn2.execute(total_q, total_params).fetchall()
    finally:
        conn2.close()

    window_end   = until or datetime.now()
    window_start = since or (window_end - timedelta(weeks=weeks or 520))

    is_daily = granularity == "daily"
    if is_daily:
        span_days   = max(1, (window_end - window_start).days + 1)
        num_buckets = min(span_days, 90)  # cap at 90 daily buckets
        bucket_delta = timedelta(days=1)
    else:
        span_weeks   = max(1, int((window_end - window_start).days / 7) + 1)
        num_buckets  = min(span_weeks, weeks if weeks is not None else span_weeks)
        bucket_delta = timedelta(weeks=1)

    field = _field_rows(format_name, event_type, since, until, include_archive)
    weekly = []
    for w in range(num_buckets):
        bucket_end   = window_end - bucket_delta * w
        bucket_start = window_end - bucket_delta * (w + 1)

        bucket_rows = [
            r for r in all_rows
            if _parse_date(r["date"]) and
               bucket_start <= _parse_date(r["date"]) < bucket_end
        ]
        total_in_bucket = sum(
            r["n"] for r in total_rows
            if _parse_date(r["date"]) and
               bucket_start <= _parse_date(r["date"]) < bucket_end
        )

        if not bucket_rows and total_in_bucket == 0:
            continue

        stats = _aggregate_appearances(bucket_rows) if bucket_rows else None
        if stats:
            fw, fl = _est_record_totals(
                r for d, r in field if d and bucket_start <= d < bucket_end)
            stats["est_match_winpct"] = _centered(stats["est_match_winpct"], fw, fl)
        weekly.append({
            "week_start":            bucket_start.strftime("%Y-%m-%d"),
            "week_end":              bucket_end.strftime("%Y-%m-%d"),
            "appearances":           len(bucket_rows),
            "total_decks_in_format": total_in_bucket,
            "meta_share":            round(len(bucket_rows) / total_in_bucket, 3) if total_in_bucket else 0,
            "top8_rate":             stats["top8_rate"]       if stats else None,
            "avg_points":            stats["avg_points"]      if stats else None,
            "event_wins":            stats["event_wins"]      if stats else 0,
            "est_winpct":            stats["est_match_winpct"] if stats else None,
        })

    # Fallback: if decks-based trend produced no meaningful data, try matches table
    total_trend_apps = sum(w["appearances"] for w in weekly)
    if total_trend_apps == 0:
        fallback = _archetype_trend_from_matches(
            archetype, format_name, weeks, since, until, granularity)
        if fallback and sum(w["appearances"] for w in fallback) > 0:
            return fallback

    return weekly


def get_head_to_head(archetype_a, archetype_b, format_name="standard",
                     include_archive=False, since=None, until=None,
                     dedup_cross_source=True, unique_player_decks=False):
    """
    Head-to-head: events where both archetypes appeared.
    A "win" = archetype_a's best placement in the event was better than B's.
    """
    conn = get_combined_connection(include_archive=include_archive)
    try:
        rows_a = _fetch_appearances(conn, archetype_a, format_name, since=since, until=until,
                                    dedup_cross_source=dedup_cross_source,
                                    unique_player_decks=unique_player_decks)
        rows_b = _fetch_appearances(conn, archetype_b, format_name, since=since, until=until,
                                    dedup_cross_source=dedup_cross_source,
                                    unique_player_decks=unique_player_decks)
    finally:
        conn.close()

    best_a = _best_per_event(rows_a)
    best_b = _best_per_event(rows_b)

    shared = set(best_a) & set(best_b)
    if not shared:
        return {"shared_events": 0, "note": "No events where both archetypes appeared"}

    a_wins = b_wins = ties = 0
    a_placements = []
    b_placements = []
    matchups = []

    # Rebuild rows_a/rows_b dicts for event metadata
    meta_a = {r["event_id"]: dict(r) for r in rows_a}
    meta_b = {r["event_id"]: dict(r) for r in rows_b}

    for eid in sorted(shared):
        pa = best_a[eid]
        pb = best_b[eid]
        a_placements.append(pa)
        b_placements.append(pb)

        if pa < pb:
            result = f"{archetype_a} wins"
            a_wins += 1
        elif pb < pa:
            result = f"{archetype_b} wins"
            b_wins += 1
        else:
            result = "Tie"
            ties += 1

        ev = meta_a.get(eid) or meta_b.get(eid)
        matchups.append({
            "event":                      ev["event_name"],
            "date":                       ev["date"],
            f"{archetype_a}_place":       pa,
            f"{archetype_b}_place":       pb,
            "result":                     result,
        })

    total = len(shared)
    return {
        "archetype_a":     archetype_a,
        "archetype_b":     archetype_b,
        "shared_events":   total,
        "a_wins":          a_wins,
        "b_wins":          b_wins,
        "ties":            ties,
        "a_win_rate":      round(a_wins / total, 3),
        "b_win_rate":      round(b_wins / total, 3),
        "a_avg_placement": round(sum(a_placements) / total, 1),
        "b_avg_placement": round(sum(b_placements) / total, 1),
        "confidence":      _confidence_label(total),
        "matchups":        sorted(matchups, key=lambda m: m["date"], reverse=True),
        "note": "H2H based on best placement when both appeared in same event, not actual match results",
    }


def get_archetype_matchups(archetype, format_name="standard",
                           include_archive=False, since=None, until=None,
                           min_shared_events=2,
                           dedup_cross_source=True, unique_player_decks=False):
    """
    One archetype vs every other archetype it shared events with.
    Returns list of matchup dicts sorted by win_rate descending.
    """
    conn = get_combined_connection(include_archive=include_archive)
    try:
        rows_self = _fetch_appearances(conn, archetype, format_name, since=since, until=until,
                                       dedup_cross_source=dedup_cross_source,
                                       unique_player_decks=unique_player_decks)
        if not rows_self:
            return []

        self_event_ids = {r["event_id"] for r in rows_self}
        ph = ",".join("?" * len(self_event_ids))
        _opp_fc, _opp_fp = format_clause(format_name, "e.format")
        # Each opponent costs a query, and most share one event with this deck.
        # An opponent with a single name cannot share more events than this
        # count, so the ones under the floor are skipped before the query (12 s
        # -> a few). Names with crosswalk siblings pool, so they are never skipped.
        from analysis.label_crosswalk import siblings
        opponents = [
            r["archetype"]
            for r in conn.execute(
                f"""SELECT d.archetype, COUNT(DISTINCT d.event_id) AS n
                    FROM decks d JOIN events e ON e.id = d.event_id
                    WHERE d.event_id IN ({ph}){_opp_fc}
                      AND d.archetype != ''
                      AND lower(d.archetype) != lower(?)
                    GROUP BY d.archetype""",
                list(self_event_ids) + _opp_fp + [archetype]
            ).fetchall()
            if r["n"] >= min_shared_events
            or len(siblings(r["archetype"], format_name)) > 1
        ]

        self_best = _best_per_event(rows_self)

        matchups = []
        by_name = _appearances_by_name(conn, format_name, since=since, until=until) if opponents else {}
        for opp in opponents:
            # the rows _fetch_appearances(opp) would return: every sibling name,
            # in the query's order, then the same de-duplication
            picked = sorted((p for n in siblings(opp, format_name)
                             for p in by_name.get(n.lower(), [])), key=lambda p: p[0])
            opp_rows = apply_deck_filters([r for _, r in picked],
                                          dedup_cross_source=dedup_cross_source,
                                          unique_player_decks=unique_player_decks)
            opp_best = _best_per_event(opp_rows)
            stats = _matchup_stats(self_best, opp_best)
            if stats is None or stats["shared_events"] < min_shared_events:
                continue
            matchups.append({
                "opponent":          opp,
                "confidence":        _confidence_label(stats["shared_events"]),
                **stats,
            })
    finally:
        conn.close()

    matchups.sort(key=lambda m: (-m["win_rate"], -m["shared_events"]))
    return matchups


def get_matchup_matrix(format_name="standard", min_appearances=5,
                       include_archive=False, since=None, until=None, top=15,
                       dedup_cross_source=True, unique_player_decks=False):
    """
    Full NxN placement-based matchup matrix for top archetypes.
    Returns:
    {
        "archetypes": [list of archetype names, ranked],
        "matrix": {
            archetype_a: {
                archetype_b: {wins, losses, ties, win_rate, shared_events, confidence}
            }
        },
        "note": str,
    }
    """
    standings = get_meta_standings(
        format_name=format_name, min_appearances=min_appearances,
        include_archive=include_archive, since=since, until=until, top=top,
        dedup_cross_source=dedup_cross_source, unique_player_decks=unique_player_decks,
    )
    if not standings:
        return {"archetypes": [], "matrix": {}, "note": "No data"}

    archetypes = [s["archetype"] for s in standings]

    conn = get_combined_connection(include_archive=include_archive)
    try:
        all_best = {}
        for arch in archetypes:
            rows = _fetch_appearances(conn, arch, format_name, since=since, until=until,
                                      dedup_cross_source=dedup_cross_source,
                                      unique_player_decks=unique_player_decks)
            all_best[arch] = _best_per_event(rows)
    finally:
        conn.close()

    matrix = {a: {} for a in archetypes}
    for arch_a in archetypes:
        for arch_b in archetypes:
            if arch_a == arch_b:
                continue
            stats = _matchup_stats(all_best[arch_a], all_best[arch_b])
            if stats:
                matrix[arch_a][arch_b] = {
                    **stats,
                    "confidence": _confidence_label(stats["shared_events"]),
                }

    return {
        "archetypes": archetypes,
        "matrix":     matrix,
        "note":       "Based on best placement when both archetypes appeared in the same event",
    }


# ---------------------------------------------------------------------------
# Real match win rates (from matches table — MTGMelee + bracket inference)
# ---------------------------------------------------------------------------

_SOURCE_CLAUSES = {
    "observed": " AND source NOT LIKE 'bracket%'",
    "inferred": " AND source LIKE 'bracket%'",
    "combined": "",
}


def _source_clause(sources):
    """SQL fragment selecting match sources for a real-WR query.

    "observed" (the default everywhere): exclude every inferred ``bracket%``
      row (``bracket_finals`` and the legacy ``bracket_sf`` / ``bracket_qf``)
      -- the honest general-field estimator.
    "inferred" / "combined": RAW, UNVERIFIED research modes. ``inferred`` is
      every bracket row, including fabricated Swiss-only "finals" that cleared
      the inference gate without a real elimination bracket, and the deprecated
      ``bracket_sf`` / ``bracket_qf``; ``combined`` is observed + inferred.
      Neither is a trustworthy championship view -- that would need
      positively-validated finals.

    Raises ValueError on an unknown selector, so a typo fails loudly instead of
    silently returning observed numbers.
    """
    try:
        return _SOURCE_CLAUSES[sources]
    except KeyError:
        raise ValueError(
            f"unknown sources={sources!r}; expected one of "
            f"{', '.join(sorted(_SOURCE_CLAUSES))}")


def get_real_matchup_winrates(format_name: str = "standard",
                               since=None, min_matches: int = 20,
                               min_arch_appearances: int = 10,
                               sources: str = "observed") -> dict:
    """
    Return per-pairing win rates calculated from real recorded match results.

    ``sources`` (default "observed") selects the match-source mode -- see
    ``_source_clause``: "observed" uses real pairings only and excludes every
    inferred ``bracket%`` row; "inferred"/"combined" are raw, unverified
    research modes. The filter applies to BOTH this matchup query and the
    archetype-appearance eligibility query below. Unknown selectors raise
    ValueError. Only pairs with at least ``min_matches`` recorded games
    are included.

    Returns:
        {arch_a: {arch_b: {"win_rate": float, "wins": int, "losses": int,
                            "draws": int, "total": int}}}
    where arch_a < arch_b alphabetically (canonical ordering).
    The caller can look up either direction:
        rate_a_vs_b = result[a][b]["win_rate"]       # a's win rate vs b
        rate_b_vs_a = 1.0 - result[a][b]["win_rate"] # b's win rate vs a
    """
    _source_clause(sources)  # validate the selector before the cache lookup (F2)
    since_key = since.isoformat() if hasattr(since, "isoformat") else str(since)
    cache_key = (f"real_mu_wr:{format_name}:{since_key}:{min_matches}:"
                 f"{min_arch_appearances}:{sources}")
    return _cached(cache_key, lambda: _get_real_matchup_winrates_impl(
        format_name, since, min_matches, min_arch_appearances, sources))


def _get_real_matchup_winrates_impl(format_name, since, min_matches, min_arch_appearances,
                                    sources="observed"):
    # Source filtering (integrity): default OBSERVED excludes inferred bracket%
    # rows from the general-field estimator; applied to BOTH the matchup query
    # and the appearance-eligibility query so a bracket-only archetype cannot
    # qualify under observed. _source_clause documents the raw inferred/combined
    # research modes.
    _sc = _source_clause(sources)
    try:
        from db.matches_queries import _ensure_table
        _ensure_table()
    except Exception:
        return {}

    from db.database import get_connection
    q = """
        SELECT
            CASE WHEN player1_arch < player2_arch
                 THEN player1_arch ELSE player2_arch END  AS arch_a,
            CASE WHEN player1_arch < player2_arch
                 THEN player2_arch ELSE player1_arch END  AS arch_b,
            SUM(CASE
                WHEN player1_arch < player2_arch AND result = 'player1' THEN 1
                WHEN player1_arch >= player2_arch AND result = 'player2' THEN 1
                ELSE 0 END)                               AS wins_a,
            SUM(CASE
                WHEN player1_arch < player2_arch AND result = 'player2' THEN 1
                WHEN player1_arch >= player2_arch AND result = 'player1' THEN 1
                ELSE 0 END)                               AS wins_b,
            SUM(CASE WHEN result = 'draw' THEN 1 ELSE 0 END) AS draws,
            COUNT(*)                                      AS total
        FROM matches
        WHERE 1=1{fc}{sc}
          AND player1_arch != ''
          AND player2_arch != ''
          AND player1_arch NOT IN ({excl_ph})
          AND player2_arch NOT IN ({excl_ph})
          AND player1_arch != player2_arch
          AND result IS NOT NULL
    """
    # format_clause, not a literal format compare: "all" means the supported
    # formats, and the literal compare matched nothing (#27).
    _fc, _fp = format_clause(format_name)
    q = q.format(fc=_fc, sc=_sc, excl_ph=",".join("?" * len(EXCLUDE_ARCHETYPES)))
    params = _fp + list(EXCLUDE_ARCHETYPES) + list(EXCLUDE_ARCHETYPES)
    if since:
        # Use _MATCH_DATE_KEY normalization so DD/MM/YY dates compare correctly.
        q += f" AND ({_MATCH_DATE_KEY}) >= ?"
        params.append(_dt_to_db_str(since))   # ISO string
    # Events whose decks are named by their cards (analysis/card_matches.py) replace their
    # typed rows here: same matches, so never both.
    card_events, card_pairs, card_seats = set(), {}, {}
    if sources == "observed":
        try:
            from analysis.card_matches import pairs as _card_pairs
            card_events, card_pairs, card_seats = _card_pairs(format_name, _dt_to_db_str(since) if since else None)
        except Exception:
            pass
    held = sorted(card_events)
    not_held = f" AND event_id NOT IN ({','.join('?' * len(held))})" if held else ""
    q += not_held
    params += held
    # Thresholds are applied in Python AFTER the crosswalk pools the rows, so
    # a deck split across several melee names is not filtered out in pieces.
    q += " GROUP BY arch_a, arch_b"

    result = {}
    try:
        with get_connection() as conn:
            # Pre-compute which archetypes have enough total appearances
            excl_params = list(EXCLUDE_ARCHETYPES)
            freq_q = f"""
                SELECT arch, SUM(n) AS total FROM (
                    SELECT player1_arch AS arch, COUNT(*) AS n
                    FROM matches WHERE 1=1{_fc}{_sc}{not_held} AND player1_arch != ''
                      AND player1_arch NOT IN ({",".join("?" * len(EXCLUDE_ARCHETYPES))})
                    GROUP BY player1_arch
                    UNION ALL
                    SELECT player2_arch, COUNT(*)
                    FROM matches WHERE 1=1{_fc}{_sc}{not_held} AND player2_arch != ''
                      AND player2_arch NOT IN ({",".join("?" * len(EXCLUDE_ARCHETYPES))})
                    GROUP BY player2_arch
                ) GROUP BY arch HAVING total >= ?
            """
            freq_rows = conn.execute(
                freq_q, _fp + held + excl_params + _fp + held + excl_params + [0]
            ).fetchall()
            rows = conn.execute(q, params).fetchall()

        from analysis.label_crosswalk import apply_crosswalk as field_label
        # 'all' has no map of its own, so names pass through unchanged.
        fmt = (format_name or "").lower()
        seats = {}
        for r in freq_rows:
            name = field_label(r["arch"], fmt)
            seats[name] = seats.get(name, 0) + r["total"]
        for name, n in card_seats.items():
            name = field_label(name, fmt)
            seats[name] = seats.get(name, 0) + n
        valid_archs = {a for a, n in seats.items() if n >= min_arch_appearances}

        pooled = {}
        for r in rows:
            a, b = field_label(r["arch_a"], fmt), field_label(r["arch_b"], fmt)
            wa, wb = r["wins_a"] or 0, r["wins_b"] or 0
            if a == b:                       # became a mirror: not a matchup
                continue
            if a > b:                        # keep arch_a < arch_b
                a, b, wa, wb = b, a, wb, wa
            c = pooled.setdefault((a, b), [0, 0, 0, 0])
            c[0] += wa
            c[1] += wb
            c[2] += r["draws"] or 0
            c[3] += r["total"]
        for (a, b), (wa, wb, dr, n) in card_pairs.items():
            a, b = field_label(a, fmt), field_label(b, fmt)
            if a == b or a in EXCLUDE_ARCHETYPES or b in EXCLUDE_ARCHETYPES:
                continue
            if a > b:
                a, b, wa, wb = b, a, wb, wa
            c = pooled.setdefault((a, b), [0, 0, 0, 0])
            for i, x in enumerate((wa, wb, dr, n)):
                c[i] += x
        for (a, b), (wins_a, wins_b, draws, total) in pooled.items():
            if total < min_matches or a not in valid_archs or b not in valid_archs:
                continue
            decisive = wins_a + wins_b
            wr_a     = wins_a / decisive if decisive else 0.5
            result.setdefault(a, {})[b] = {
                "win_rate": round(wr_a, 4),
                "wins":     wins_a,
                "losses":   wins_b,
                "draws":    draws,
                "total":    total,
            }
    except Exception:
        pass
    return result


def get_real_archetype_winrates(format_name: str = "standard",
                                 since=None, min_matches: int = 20,
                                 until=None, sources: str = "observed") -> dict:
    """
    Return per-archetype win rates from real recorded match results.

    Returns:
        {archetype: {"win_rate": float, "wins": int, "losses": int,
                      "draws": int, "total": int, "source": "real"}}
    Only archetypes with at least ``min_matches`` total games are included.
    """
    _source_clause(sources)  # validate before the cache lookup (F2)
    since_key = since.isoformat() if hasattr(since, "isoformat") else str(since)
    until_key = until.isoformat() if hasattr(until, "isoformat") else str(until)
    cache_key = f"real_arch_wr:{format_name}:{since_key}:{until_key}:{min_matches}:{sources}"
    return _cached(cache_key, lambda: _get_real_archetype_winrates_impl(
        format_name, since, min_matches, until, sources))


def _mirror_counts(format_name, since=None, until=None, sources="observed") -> dict:
    """{archetype: number of A-vs-A matches} for the format/window (#26),
    after the format's crosswalk (#70)."""
    return {a: t["mirrors"]
            for a, t in _real_archetype_tally(format_name, since, until, sources).items()
            if t["mirrors"]}


def _real_archetype_tally(format_name, since=None, until=None, sources="observed") -> dict:
    """{archetype: {wins, losses, draws, total, mirrors}}; `total` excludes mirrors.

    ``sources`` (default "observed") applies the same match-source policy as the
    matchup estimator (see ``_source_clause``), so inferred bracket rows do not
    leak into the archetype tally, the mirror counts, or the RCQ-equity /
    meta-standings fallbacks that build on them."""
    try:
        from db.matches_queries import _ensure_table
        _ensure_table()
    except Exception:
        return {}

    from db.database import get_connection

    # format_clause: "all" means the supported formats, not a literal (#27).
    fc, params = format_clause(format_name)
    # Normalized dates, so DD/MM/YY rows compare correctly.
    since_clause, window_params = _match_window(since, until)
    q = f"""
        SELECT player1_arch AS a, player2_arch AS b, result, COUNT(*) AS n
        FROM matches
        WHERE 1=1{fc}{since_clause}{_source_clause(sources)}
          AND result IS NOT NULL
        GROUP BY player1_arch, player2_arch, result
    """
    # Pooled in Python so the format's crosswalk applies first (#70): two
    # stored names for one deck are one row, and a match between them is a
    # mirror. Mirrors (A vs A) are one win and one loss for A, which drags its
    # win rate toward 50% (#26); they are left out and reported separately.
    from analysis.label_crosswalk import apply_crosswalk
    fmt = None if is_all_formats(format_name) else format_name
    tally: dict = {}
    try:
        with get_connection() as conn:
            rows = conn.execute(q, list(params) + window_params).fetchall()
    except Exception:
        return {}
    # An unnamed or excluded label ("Other", "Unknown") gets no row of its own,
    # but its opponent's result still counts, as before.
    skip = set(EXCLUDE_ARCHETYPES) | {"", None}
    for r in rows:
        a, b, n = apply_crosswalk(r["a"], fmt), apply_crosswalk(r["b"], fmt), r["n"]
        blank = lambda: {"wins": 0, "losses": 0, "draws": 0, "total": 0, "mirrors": 0}
        ta = blank() if r["a"] in skip else tally.setdefault(a, blank())
        tb = blank() if r["b"] in skip else tally.setdefault(b, blank())
        if a == b:
            ta["mirrors"] += n
            continue
        ta["total"] += n
        tb["total"] += n
        if r["result"] == "draw":
            ta["draws"] += n
            tb["draws"] += n
        elif r["result"] in ("player1", "player2"):
            won, lost = (ta, tb) if r["result"] == "player1" else (tb, ta)
            won["wins"] += n
            lost["losses"] += n
    return tally


def _get_real_archetype_winrates_impl(format_name, since, min_matches, until=None,
                                      sources="observed"):
    result = {}
    for name, t in _real_archetype_tally(format_name, since, until, sources).items():
        if t["total"] < max(min_matches, 1):
            continue
        decided = t["wins"] + t["losses"]
        result[name] = dict(t, win_rate=round(t["wins"] / decided, 4) if decided else 0.5,
                            source="real")
    return dict(sorted(result.items(), key=lambda kv: -kv[1]["win_rate"]))


# ---------------------------------------------------------------------------
# Field Optimizer (extracted to analysis/field_optimizer.py, re-exported here)
# ---------------------------------------------------------------------------
# lazy: avoids circular import with field_optimizer (fixed 2026-07-01)
def __getattr__(name):
    if name in ("parse_field_string", "optimize_field_composition"):
        from analysis import field_optimizer
        return getattr(field_optimizer, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")



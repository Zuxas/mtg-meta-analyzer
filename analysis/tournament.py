"""
analysis/tournament.py — Tournament structure, RCQ equity, and breaker math.

Official RCQ rules (WPN / MTR Appendix E):
    • Minimum 8 players required to run an RCQ
    • Decklists required at ALL RCQ events (Competitive REL)
    • Round counts per Appendix E:
        8 players  = 3 rounds, single elimination bracket (all 8 play)
        9-16       = 4 rounds Swiss + top 4
        17-32      = 5 rounds Swiss + top 8
        33-64      = 6 rounds Swiss + top 8
        65-128     = 7 rounds Swiss + top 8
        129+       = 8 rounds Swiss + top 8

Public functions:
    tournament_structure(players)              -> dict
    record_pts(wins, draws)                    -> int
    standing_analysis(wins, losses, draws, players) -> dict
    id_recommendation(my_w, my_l, my_d, op_w, op_l, op_d, players) -> dict
    rcq_equity(my_archetype, field, format_name, ...) -> dict
"""
import math
from functools import lru_cache

# ---------------------------------------------------------------------------
# RCQ constants (official WPN rules)
# ---------------------------------------------------------------------------

RCQ_MIN_PLAYERS = 8
RCQ_COMP_REL    = True   # Always Competitive Rules Enforcement Level
RCQ_DECKLISTS   = True   # Decklists required at all RCQ events


# ---------------------------------------------------------------------------
# Tournament structure  (MTR Appendix E)
# ---------------------------------------------------------------------------

def swiss_rounds(players: int) -> int:
    """Round count per MTR Appendix E.  For >256 players, ceil(log2(n))."""
    if players <= 8:   return 3
    if players <= 16:  return 4
    if players <= 32:  return 5
    if players <= 64:  return 6
    if players <= 128: return 7
    if players <= 226: return 8
    return max(8, math.ceil(math.log2(players)))


def top_cut_size(players: int) -> int:
    """Top-cut bracket per MTR Appendix E.
    8 players = single elimination bracket (all 8 play, no separate cut).
    9-16      = top 4.
    17+       = top 8.
    """
    if players == 8:  return 8   # single elimination — all 8 play
    if players <= 16: return 4   # 9-16 → top 4
    return 8                      # 17+ → top 8


def cut_threshold(rounds: int, players: int = None, top_cut: int = 8) -> int:
    """Minimum points that reliably make top cut.

    Up to 8 rounds: the well-known benchmarks (correct up to ~226 players).
    9+ rounds: from the player count, the worst record at which at least half
    of the players holding it still get a seat (the rest miss on breakers). The old
    "X-2 always makes it" rule was one loss too generous for every large
    event: 27 players are 7-2 or better in a 300-player, 9-round Swiss (#74).
    Without a player count the old rule is the fallback.
    """
    known = {3: 6, 4: 9, 5: 12, 6: 15, 7: 18, 8: 21}
    if rounds in known:
        return known[rounds]
    if players:
        seats = top_cut
        for wins in range(rounds, -1, -1):
            here = players * math.comb(rounds, wins) / 2 ** rounds
            if seats < here / 2:          # fewer than half of this record get in
                return min(rounds, wins + 1) * 3
            seats -= here
    return max(known.get(8, 21), rounds * 3 - 6)


# ---------------------------------------------------------------------------
# Hypergeometric encounter probability
# ---------------------------------------------------------------------------

def encounter_probability(total_opponents: int, archetype_count: int,
                          rounds: int) -> list[float]:
    """
    Probability of facing an archetype exactly k times in `rounds` rounds,
    given `archetype_count` copies in a field of `total_opponents`.

    Uses the hypergeometric distribution:
        P(X=k) = C(K,k) * C(N-K, n-k) / C(N, n)

    where N = total_opponents, K = archetype_count, n = rounds.

    Returns list of length (rounds+1): [P(0), P(1), P(2), ..., P(rounds)]
    """
    N = total_opponents
    K = min(archetype_count, N)
    n = min(rounds, N)

    probs = []
    for k in range(n + 1):
        if k > K or (n - k) > (N - K):
            probs.append(0.0)
        else:
            p = (math.comb(K, k) * math.comb(N - K, n - k)
                 / math.comb(N, n))
            probs.append(p)

    return probs


def encounter_summary(total_opponents: int, archetype_count: int,
                      rounds: int) -> dict:
    """
    Summarized encounter probability for display.

    Returns dict with:
        probs:        full probability list [P(0), P(1), ...]
        expected:     expected number of times you face this archetype
        p_zero:       probability of never facing it
        p_at_least_1: probability of facing it at least once
        p_at_least_2: probability of facing it 2+ times
        mode:         most likely encounter count
        mode_pct:     probability of the mode
    """
    probs = encounter_probability(total_opponents, archetype_count, rounds)
    expected = sum(k * p for k, p in enumerate(probs))
    p_zero = probs[0] if probs else 1.0
    p_at_least_1 = 1.0 - p_zero
    p_at_least_2 = 1.0 - p_zero - (probs[1] if len(probs) > 1 else 0.0)

    mode = max(range(len(probs)), key=lambda k: probs[k]) if probs else 0
    mode_pct = probs[mode] if probs else 0.0

    return {
        "probs": probs,
        "expected": round(expected, 2),
        "p_zero": round(p_zero, 3),
        "p_at_least_1": round(p_at_least_1, 3),
        "p_at_least_2": round(max(p_at_least_2, 0.0), 3),
        "mode": mode,
        "mode_pct": round(mode_pct, 3),
    }


def tournament_structure(players: int, top_cut: int | None = None) -> dict:
    """`top_cut` = the event's own cut; None = the usual one for its size."""
    rounds     = swiss_rounds(players)
    top_cut    = top_cut or top_cut_size(players)
    single_elim = (players == 8)
    return {
        "players":     players,
        "rounds":      rounds,
        "top_cut":     top_cut,
        "threshold":   0 if single_elim else cut_threshold(rounds, players, top_cut),
        "single_elim": single_elim,
        "rcq_legal":   players >= RCQ_MIN_PLAYERS,
    }


# ---------------------------------------------------------------------------
# Event presets  (RCQ / RC / PTQ / Custom)
# ---------------------------------------------------------------------------

EVENT_PRESETS = {
    "RCQ": {
        "players_range": (32, 128),
        "default_players": 48,
        "top_cut": 8,
        "rounds": None,      # auto from swiss_rounds()
    },
    "Regional Championship": {
        "players_range": (200, 800),
        "default_players": 400,
        "top_cut": 8,
        "rounds": None,      # auto, typically 9-10
    },
    "Pro Tour Qualifier / Open": {
        "players_range": (500, 2000),
        "default_players": 800,
        "top_cut": 8,
        "rounds": None,      # auto, typically 13-15
    },
    "Custom": {
        "players_range": (4, 5000),
        "default_players": 64,
        "top_cut": 8,
        "rounds": None,
    },
}


# ---------------------------------------------------------------------------
# 2-day event math
# ---------------------------------------------------------------------------

def x_loss_cutoff(players: int, rounds: int, top_cut: int = 8) -> int:
    """Minimum match wins needed to make top cut (max losses you can take).

    Returns the number of losses.  e.g. x_loss_cutoff(800, 10, 8) → 1
    means you need a 9-1 record or better.
    """
    # Well-known DCI heuristic: top_cut / players ≈ fraction that make it
    # In Swiss, X-Y record where X = rounds - Y.  Need points >= threshold.
    thr = cut_threshold(rounds, players, top_cut)
    # Minimum wins = ceil(threshold / 3) assuming no draws
    min_wins = math.ceil(thr / 3)
    return max(0, rounds - min_wins)


def day2_conversion_probability(
    win_rate: float, day1_rounds: int, min_record_wins: int,
) -> float:
    """Probability of achieving at least min_record_wins in day1_rounds.

    Uses binomial distribution.  Assumes no draws for simplicity.
    """
    p = 0.0
    for k in range(min_record_wins, day1_rounds + 1):
        p += math.comb(day1_rounds, k) * win_rate**k * (1 - win_rate)**(day1_rounds - k)
    return round(max(0.0, min(1.0, p)), 4)


# ---------------------------------------------------------------------------
# Points helpers
# ---------------------------------------------------------------------------

def record_pts(wins: int, draws: int = 0) -> int:
    return wins * 3 + draws


# ---------------------------------------------------------------------------
# Breaker math — pure calculations, no DB required
# ---------------------------------------------------------------------------

def standing_analysis(wins: int, losses: int, draws: int, players: int, top_cut: int | None = None) -> dict:
    """
    Analyse current tournament standing and calculate draw/win scenarios.

    Returns a dict with:
      record, played, remaining, cur_pts, max_pts, threshold, top_cut, rounds,
      eliminated, safe_to_draw, must_win, status, status_color,
      draw: {pts, viable, wins_needed, remaining},
      win:  {pts, viable, wins_needed, remaining},
      alive_records: list of {record, points, over}
    """
    struct    = tournament_structure(players, top_cut)
    rounds    = struct["rounds"]
    thr       = struct["threshold"]
    played    = wins + losses + draws
    remaining = max(0, rounds - played)
    cur_pts   = record_pts(wins, draws)
    max_pts   = cur_pts + remaining * 3

    can_make  = max_pts >= thr

    # Draw scenario
    d_pts = cur_pts + 1
    d_rem = max(0, remaining - 1)
    d_max = d_pts + d_rem * 3
    d_ok  = d_max >= thr
    d_wn  = min(d_rem, max(0, math.ceil((thr - d_pts) / 3)))

    # Win scenario
    w_pts = cur_pts + 3
    w_rem = max(0, remaining - 1)
    w_max = w_pts + w_rem * 3
    w_ok  = w_max >= thr
    w_wn  = min(w_rem, max(0, math.ceil((thr - w_pts) / 3)))

    # All alive finish records from current position
    alive = []
    for ew in range(remaining + 1):
        for ed in range(remaining - ew + 1):
            el = remaining - ew - ed
            fp = cur_pts + ew * 3 + ed
            if fp >= thr:
                alive.append({
                    "record": f"{wins+ew}-{losses+el}-{draws+ed}",
                    "points": fp,
                    "over":   fp > thr,
                })
    alive.sort(key=lambda x: (-x["points"], x["record"]))

    # "Safe to draw" = drawing this round and every round after it still reaches
    # the cut. Before 2026-12-29 it meant only "a draw does not eliminate you",
    # so 0-0-0 in round 1 read SAFE TO DRAW and two such players were told
    # "ID is correct".
    safe = can_make and remaining > 0 and d_pts + d_rem >= thr

    # Status
    if not can_make:
        status, sc = "ELIMINATED", "#e6194b"
    elif cur_pts >= thr and remaining == 0:
        status, sc = "LOCKED IN", "#3cb44b"
    elif played == 0:
        status, sc = "BEFORE ROUND 1", "#8a9aaa"
    elif safe:
        status, sc = "SAFE TO DRAW", "#3cb44b"
    elif d_ok and remaining > 0:
        status, sc = "DRAW KEEPS YOU ALIVE", "#f0c040"
    else:
        status, sc = "MUST WIN", "#f58231"

    return {
        "record":       f"{wins}-{losses}-{draws}",
        "played":       played,
        "remaining":    remaining,
        "cur_pts":      cur_pts,
        "max_pts":      max_pts,
        "threshold":    thr,
        "top_cut":      struct["top_cut"],
        "rounds":       rounds,
        "eliminated":   not can_make,
        "safe_to_draw": safe,
        "must_win":     not d_ok and can_make,
        "status":       status,
        "status_color": sc,
        "draw": {"pts": d_pts, "viable": d_ok, "wins_needed": d_wn, "remaining": d_rem},
        "win":  {"pts": w_pts, "viable": w_ok, "wins_needed": w_wn, "remaining": w_rem},
        "alive_records": alive[:20],
    }


def id_recommendation(
    my_w: int, my_l: int, my_d: int,
    op_w: int, op_l: int, op_d: int,
    players: int, top_cut: int | None = None,
) -> dict:
    """Should two players ID? Returns analysis for both + a plain-English recommendation."""
    me  = standing_analysis(my_w, my_l, my_d, players, top_cut)
    opp = standing_analysis(op_w, op_l, op_d, players, top_cut)

    if me["eliminated"] and opp["eliminated"]:
        rec, rc = "Both players are eliminated — play for fun, result doesn't matter.", "#888888"
    elif me["eliminated"]:
        rec, rc = "You are eliminated. Play the round — you have nothing to lose.", "#888888"
    elif opp["eliminated"]:
        rec, rc = "Opponent is eliminated. You can safely draw or win — either is fine.", "#3cb44b"
    elif me["safe_to_draw"] and opp["safe_to_draw"]:
        rec, rc = "Both players are safely drawing into top cut. ID is correct.", "#3cb44b"
    elif me["safe_to_draw"] and not opp["safe_to_draw"]:
        rec, rc = ("You can safely draw, but your opponent needs a win. "
                   "They are unlikely to accept an ID offer."), "#f58231"
    elif not me["safe_to_draw"] and opp["safe_to_draw"]:
        rec, rc = ("Your opponent can safely draw but YOU need a win. "
                   "Do NOT accept any ID offer — play for the win."), "#e6194b"
    else:
        rec, rc = ("Neither player is safely in. Both should play for the win. "
                   "An ID benefits neither player."), "#e6194b"

    return {"me": me, "opponent": opp, "recommendation": rec, "rec_color": rc}


# ---------------------------------------------------------------------------
# RCQ Equity Calculator
# ---------------------------------------------------------------------------

REAL_PRIOR = 20   # pseudo-matches at 50% that real matchup results are shrunk toward
# Fewest matches between two decks for their results to be shown or used at all. One
# floor for the Prep Checklist and the Event Optimizer: with the optimizer at the
# query's default of 20, a pair with 7 matches was "29% (7: too few)" on one screen
# and "51%, estimate" on the other (2026-12-30).
REAL_MIN_MATCHES = 5
SMALL_SAMPLE = 20       # matches; a matchup number on fewer is marked "too few" on every screen
# Inside a chosen time window the floor stays at 20: with 5, six recent matches
# replaced 558 from all dates (Mono Green Landfall vs Dimir Midrange read 46% instead
# of 55%). A thin window falls through to all dates, and the row says so.
REAL_MIN_WINDOW = 20


def _elo_matchup(my_str: float, op_str: float) -> float:
    total = my_str + op_str
    return (my_str / total) if total > 0 else 0.5


def wwr_half_width(matchups, my_archetype: str = "", field_cover: float = 1.0) -> float:
    """Rough 95% half-width (0-1) of the field-weighted win rate: each pairing's
    Wilson half-width from its match count, weighted by field share and combined
    as independent errors. Pairings with no matches (estimates) count as one
    +/-0.20 block, since everything guessed can be wrong the same way. The mirror
    is 50% by definition and adds nothing. ``field_cover`` (0-1) is how much of the
    real field the listed decks are: the rest is unknown and joins the +/-0.20
    block (a top-12 list scaled up to a whole event hides about a third of it).
    Same idea as the Prep Checklist range."""
    from analysis.wilson import wilson_bounds
    mine = (my_archetype or "").strip().lower()
    acc = blind = 0.0
    for m in matchups:
        if mine and str(m["archetype"]).strip().lower() == mine:
            continue
        n = m.get("wr_n") or 0
        if n:
            lo, hi = wilson_bounds(round(m["matchup_wr"] * n), n)
            acc += (m["frac"] * (hi - lo) / 2) ** 2
        else:
            blind += m["frac"]
    c = max(0.0, min(1.0, field_cover))
    return (acc * c * c + (0.20 * (blind * c + 1.0 - c)) ** 2) ** 0.5


def newest_ban(format_name: str):
    """(date "YYYY-MM-DD", name) of the newest banned-and-restricted entry for
    the format in format_events.json (the chart-marker list at the repo root),
    or None. Results from before it describe a format that no longer exists."""
    import json
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "format_events.json")
    try:
        with open(path, encoding="utf-8") as f:
            rows = [e for e in json.load(f).get((format_name or "").lower(), [])
                    if e.get("type") == "banlist"]
    except Exception:
        return None
    if not rows:
        return None
    e = max(rows, key=lambda x: x["date"])
    name = e.get("name", "")
    return e["date"], name[5:] if name.startswith("B&R: ") else name


def share_shift(now_rows, before_rows) -> dict:
    """{lower-case deck name: change in share of decklists, in points, or "new"}
    between two meta-standings lists. "new" = lists now, none before. Decks only
    in `before` are not returned (they are no longer in the field to prepare for)."""
    before = {str(r["archetype"]).strip().lower(): r.get("meta_share") or 0.0
              for r in (before_rows or []) if r.get("archetype")}
    out = {}
    for r in now_rows or []:
        name = str(r.get("archetype") or "").strip().lower()
        if not name:
            continue
        out[name] = ("new" if name not in before
                     else round(((r.get("meta_share") or 0.0) - before[name]) * 100, 1))
    return out


def since_after_ban(format_name: str, since, max_age_days: int = 90, now=None):
    """(since, ban_date): `since` moved up to the day after the format's newest ban
    when that ban is inside the window and at most `max_age_days` old, with the
    ban's date; otherwise (`since`, ""). A "current field" that reaches back
    before a ban still holds the decks the ban removed."""
    from datetime import datetime, timedelta
    ban = newest_ban(format_name)
    if not ban:
        return since, ""
    now = now or datetime.now()
    start = datetime.strptime(ban[0], "%Y-%m-%d") + timedelta(days=1)
    if (now - start).days > max_age_days or start > now or (since is not None and since >= start):
        return since, ""
    return start, ban[0]


def gone_decks(now_rows, before_rows) -> list:
    """Lower-case names of decks with lists in `before_rows` and none in `now_rows`."""
    now = {str(r.get("archetype") or "").strip().lower() for r in now_rows or []}
    return sorted({str(r.get("archetype") or "").strip().lower()
                   for r in before_rows or []} - now - {""})


def ban_share_shift(format_name: str, days_before: int = 28, max_age_days: int = 90) -> dict:
    """How the field moved across the format's newest ban: share_shift() of the
    decklists since the ban against the `days_before` days before it, plus
    "_meta": {"date", "name", "lists_now", "lists_before", "gone"} ("gone" = decks
    with lists before the ban and none since). {} when the format has
    no ban on file, the ban is older than `max_age_days`, or either side is empty."""
    ban = newest_ban(format_name)
    if not ban:
        return {}
    from datetime import datetime, timedelta
    from analysis.win_rates import get_meta_standings
    ban_dt = datetime.strptime(ban[0], "%Y-%m-%d")
    if (datetime.now() - ban_dt).days > max_age_days:
        return {}
    kw = dict(top=300, min_appearances=1, sort_by="appearances")
    now = get_meta_standings(format_name, since=ban_dt + timedelta(days=1), **kw)
    before = get_meta_standings(format_name, since=ban_dt - timedelta(days=days_before),
                                until=ban_dt, **kw)
    if not now or not before:
        return {}
    out = share_shift(now, before)
    out["_meta"] = {"date": ban[0], "name": ban[1], "gone": gone_decks(now, before),
                    "lists_now": sum(r.get("appearances") or 0 for r in now),
                    "lists_before": sum(r.get("appearances") or 0 for r in before)}
    return out


def venue_shares(paper_rows, online_rows) -> dict:
    """{"paper": {lower-case deck: share 0-1}, "online": {...}, "paper_lists": n,
    "online_lists": n} from two meta-standings lists; shares are of the lists in
    each list of rows (so pass every deck, not a top-N)."""
    def side(rows):
        tot = sum(r.get("appearances") or 0 for r in rows or [])
        return ({str(r["archetype"]).strip().lower(): (r.get("appearances") or 0) / tot
                 for r in rows or [] if r.get("archetype")} if tot else {}), tot
    p, pn = side(paper_rows)
    o, on = side(online_rows)
    return {"paper": p, "online": o, "paper_lists": pn, "online_lists": on}


def ban_venue_shares(format_name: str, max_age_days: int = 90) -> dict:
    """venue_shares() of recent decklists, paper events against online ones (see
    analysis.win_rates._ONLINE_SQL for what counts as online): since the format's
    newest ban when that is `max_age_days` old or less, else the last 28 days (the
    window recent_meta_standings uses). {} with no lists on either side. An RC is
    a paper event and the online field is not the same field -- with or without a
    recent ban (Standard, December 2026: Azorius Momo 14% online, not in the paper
    top six). "window" is the wording for a screen; "date" is set only for a ban."""
    from datetime import datetime, timedelta
    from analysis.win_rates import get_meta_standings
    ban = newest_ban(format_name)
    ban_dt = datetime.strptime(ban[0], "%Y-%m-%d") if ban else None
    recent_ban = bool(ban_dt) and (datetime.now() - ban_dt).days <= max_age_days
    since = ban_dt + timedelta(days=1) if recent_ban else datetime.now() - timedelta(days=28)
    kw = dict(top=300, min_appearances=1, sort_by="appearances", since=since)
    paper = get_meta_standings(format_name, event_type="paper", **kw)
    online = get_meta_standings(format_name, event_type="online", **kw)
    if from_matches(paper) or from_matches(online):
        # Under 100 decklists on a side, get_meta_standings answers from the matches
        # table instead: match seats, not lists, and not split by venue. Pioneer on
        # 2026-12-30 read "PAPER events, 464 lists" with 12 paper events on file.
        return {}
    out = venue_shares(paper, online)
    if not out["paper_lists"] or not out["online_lists"]:
        return {}
    if recent_ban:
        out["date"] = ban[0]
    out["window"] = f"since the {ban[0]} ban" if recent_ban else "in the last 28 days"
    return out


def from_matches(rows) -> bool:
    """True when a meta-standings list is get_meta_standings' matches-table fallback
    (rows marked `_source: "matches"`): its "appearances" are match seats."""
    return any(r.get("_source") == "matches" for r in rows or [])


SEATS_NOTE = ("Field: too few decklists in this window, so these shares are match seats from "
              "tournament results (melee.gg), not posted lists, and are not split by paper / online.")


def venue_window(v: dict) -> str:
    """"since the 2026-11-30 ban" / "in the last 28 days" for a venue_shares dict."""
    return v.get("window") or (f"since the {v['date']} ban" if v.get("date") else "recently")


def sample_shape(per_event) -> dict:
    """How a pile of decklists is spread over events. `per_event` = [(lists from the
    event, deepest placing recorded in it)]. {"events", "lists", "median" (lists per
    event), "top3_share" (0-1: lists from the three largest events), "deepest"
    (median deepest placing)}; {} for no events."""
    rows = sorted(((int(n), int(mp or 0)) for n, mp in per_event or [] if n), reverse=True)
    if not rows:
        return {}
    from statistics import median
    total = sum(n for n, _ in rows)
    return {"events": len(rows), "lists": total, "median": median(n for n, _ in rows),
            "top3_share": sum(n for n, _ in rows[:3]) / total,
            "deepest": median(mp for _, mp in rows)}


def sample_shape_text(s: dict) -> tuple:
    """(short, long) wording for a field line and its tooltip; ("", "") for {}."""
    if not s:
        return "", ""
    short = f"{s['events']} events, median {s['median']:g} lists each"
    long = (f"{s['lists']:,} lists from {s['events']} events: median {s['median']:g} lists per event; "
            f"the three largest events are {s['top3_share']:.0%} of the lists.\n"
            f"Lists are top finishers, not whole fields: the median event records placings down to "
            f"{s['deepest']:g}. A share here is a share of the decks that placed.")
    return short, long


def recent_floor(format_name: str, max_age_days: int = 90, now=None):
    """(start, words) of the window "the current field" is read over: the day after
    the format's newest ban when that ban is `max_age_days` old or less ("since the
    2026-11-30 ban"), else the last 28 days ("in the last 28 days") -- the rule
    ban_venue_shares uses. Standard's newest ban (2026-08-10) is months old: a field
    "since the ban" there is four months of lists, not the current one (it put
    Azorius Momo at x2 where the last weeks have it at x6)."""
    from datetime import datetime, timedelta
    now = now or datetime.now()
    ban = newest_ban(format_name)
    if ban:
        start = datetime.strptime(ban[0], "%Y-%m-%d") + timedelta(days=1)
        if 0 <= (now - start).days <= max_age_days:
            return start, f"since the {ban[0]} ban"
    return now - timedelta(days=28), "in the last 28 days"


def paper_field_rows(format_name: str, scope=None, min_lists: int = 300) -> tuple:
    """(rows, lists, words): the default field of a prep screen -- paper decklists over
    recent_floor()'s window -- under the Prep Checklist's own rule (lead_with_paper). `rows`
    are meta standings with every deck in them. rows is [] when paper cannot lead: the app is
    set to Paper / Online, or there are under `min_lists` paper lists (`lists` = how many)."""
    from analysis.win_rates import get_meta_standings
    start, words = recent_floor(format_name)
    if scope:
        return [], 0, words
    rows = get_meta_standings(format_name, top=1000, min_appearances=1, sort_by="appearances",
                              since=start, event_type="paper")
    lists = 0 if from_matches(rows) else sum(r.get("appearances") or 0 for r in rows)
    return (rows if lead_with_paper(None, {"paper_lists": lists}, min_lists) else []), lists, words


def paper_sample_shape(format_name: str) -> dict:
    """sample_shape() of the paper decklists since the format's newest ban."""
    from analysis.win_rates import _field_rows
    floor, _words = recent_floor(format_name)
    ev = {}
    for _d, r in _field_rows(format_name, "paper", floor, None, False):
        n, mp = ev.get(r["event_id"], (0, 0))
        ev[r["event_id"]] = (n + 1, max(mp, r["max_placement"] or 0))
    return sample_shape(ev.values())


def event_spread(pairs) -> dict:
    """`pairs` = (event id, deck name) per decklist. {"events": events in all,
    "by_deck": {deck name lower-cased: events it has a list in}}. A share says how
    many lists; this says whether they come from many events or from one big one."""
    events, by = set(), {}
    for ev, name in pairs or []:
        events.add(ev)
        if name:
            by.setdefault(name.strip().lower(), set()).add(ev)
    return {"events": len(events), "by_deck": {k: len(v) for k, v in by.items()}}


def paper_event_spread(format_name: str) -> dict:
    """event_spread() of the paper decklists since the format's newest ban, deck
    names normalised the way the standings show them; {} with no ban on file."""
    from analysis.win_rates import _field_rows
    from analysis.archetypes import normalize
    floor, _words = recent_floor(format_name)
    sp = event_spread((r["event_id"], normalize(r["archetype"] or "") or r["archetype"])
                      for _d, r in _field_rows(format_name, "paper", floor, None, False))
    sp["window"] = _words
    return sp


def field_by_event_size(pairs, cut: int = 8, top: int = 3, min_lists: int = 100,
                        min_diff: float = 2.0, among: int = 12) -> dict:
    """`pairs` = (event id, deck name) per decklist. Events with `cut` or more posted
    lists (a top 8 or deeper: the larger events) against the rest. Returns
    {"big_events", "big_lists", "small_lists", "diffs": [(deck, big %, small %)]}:
    the decks among the `among` most played whose share differs by `min_diff`+
    points between the two, biggest gap first, at most `top`. {} when either side
    has under `min_lists` lists or nothing differs. An RC is a large event; the
    pooled paper share is mostly small ones."""
    per = {}
    for ev, name in pairs or []:
        if name:
            per.setdefault(ev, []).append(name)
    big = [a for v in per.values() if len(v) >= cut for a in v]
    small = [a for v in per.values() if len(v) < cut for a in v]
    if len(big) < min_lists or len(small) < min_lists:
        return {}
    from collections import Counter
    cb, cs = Counter(big), Counter(small)
    diffs = []
    for deck, _n in Counter(big + small).most_common(among):
        b, s = 100.0 * cb[deck] / len(big), 100.0 * cs[deck] / len(small)
        if abs(b - s) >= min_diff:
            diffs.append((deck, round(b, 1), round(s, 1)))
    diffs.sort(key=lambda d: -abs(d[1] - d[2]))
    if not diffs:
        return {}
    return {"big_events": sum(1 for v in per.values() if len(v) >= cut), "big_lists": len(big),
            "small_lists": len(small), "cut": cut, "diffs": diffs[:top]}


def larger_event_rows(pairs, cut: int = 8, min_lists: int = 100) -> dict:
    """`pairs` = (event id, deck name) per decklist. The field at the larger events
    only (events with `cut`+ posted lists): {"rows": standings-shaped dicts
    (archetype, appearances, meta_share), most played first, "events", "lists",
    "cut"}; {} when those events hold under `min_lists` lists."""
    per = {}
    for ev, name in pairs or []:
        if name:
            per.setdefault(ev, []).append(name)
    big = [v for v in per.values() if len(v) >= cut]
    lists = sum(len(v) for v in big)
    if lists < min_lists:
        return {}
    from collections import Counter
    c = Counter(a for v in big for a in v)
    return {"rows": [{"archetype": a, "appearances": n, "meta_share": n / lists} for a, n in c.most_common()],
            "events": len(big), "lists": lists, "cut": cut}


def larger_event_standings(format_name: str) -> dict:
    """larger_event_rows() of the paper decklists since the format's newest ban;
    {} with no ban on file or too few lists. An explicit choice in the Event
    Optimizer -- never the default field."""
    from analysis.win_rates import _field_rows
    from analysis.archetypes import normalize
    floor, _words = recent_floor(format_name)
    out = larger_event_rows((r["event_id"], normalize(r["archetype"] or "") or r["archetype"])
                            for _d, r in _field_rows(format_name, "paper", floor, None, False))
    if out:
        out["window"] = _words
    return out


def event_size_text(format_name: str) -> str:
    """One line on how the larger paper events since the ban differ from the
    smaller ones (field_by_event_size); "" with no ban on file or nothing to say."""
    from analysis.win_rates import _field_rows
    from analysis.archetypes import normalize
    floor, _words = recent_floor(format_name)
    f = field_by_event_size((r["event_id"], normalize(r["archetype"] or "") or r["archetype"])
                            for _d, r in _field_rows(format_name, "paper", floor, None, False))
    if not f:
        return ""
    # Named for what is measured (posted lists), not "larger events": attendance is not
    # on file, and 8 posted lists can also mean fuller reporting (ChatGPT check 16).
    return (f"Paper events with {f['cut']}+ posted lists {_words} ({f['big_events']} events, "
            f"{f['big_lists']} lists) against the rest: "
            + ", ".join(f"{d} {b:.1f}% vs {s:.1f}%" for d, b, s in f["diffs"])
            + ". Posted lists stand in for event size (attendance is not on file); an RC is a large event.")


def spread_text(name: str, sp: dict) -> str:
    """"In 28 of 73 paper events since the ban." -- "" without data for the deck."""
    n = (sp or {}).get("by_deck", {}).get((name or "").strip().lower())
    return f"In {n} of {sp['events']} paper events {sp.get('window') or 'since the ban'}." if n else ""


def lead_with_paper(scope, v: dict, min_lists: int = 300) -> bool:
    """A prep screen should show the PAPER field first (an RC is a paper event) when
    the app is on "All events" and there are enough paper lists since the ban for a
    share to mean something (a 10% share over 300 lists is about +/-3.5)."""
    return not scope and bool(v) and v.get("paper_lists", 0) >= min_lists


def pooled_share(name: str, v: dict) -> float:
    """A deck's share (0-1) of paper and online lists together, from venue_shares()."""
    key = (name or "").strip().lower()
    tot = v["paper_lists"] + v["online_lists"]
    return ((v["paper"].get(key, 0.0) * v["paper_lists"]
             + v["online"].get(key, 0.0) * v["online_lists"]) / tot) if tot else 0.0


def field_line(scope, v: dict, shape: str = "") -> str:
    """Which field a prep screen is showing, in one line; "" without venue data.
    `shape` = sample_shape_text()[0] for the paper lists, shown when paper leads."""
    if not v:
        return ""
    p, o = v["paper_lists"], v["online_lists"]
    switch = "Dashboard switch: All events / Paper / Online."
    if shape and (scope == "paper" or lead_with_paper(scope, v)):
        switch = f"Sample: {shape} (hover for more). " + switch
    if scope == "paper":
        return f"Field: paper events only, {p:,} lists {venue_window(v)}. {switch}"
    if scope == "online":
        return f"Field: online events only, {o:,} lists {venue_window(v)}. {switch}"
    if lead_with_paper(scope, v):
        return (f"Field: PAPER events {venue_window(v)}, {p:,} lists (an RC is paper); "
                f"all events ({p + o:,} lists) in brackets. {switch}")
    return (f"Field: all events {venue_window(v)}, {p + o:,} lists "
            f"(paper {p:,}: too few to lead with). {switch}")


def venue_gap_text(name: str, v: dict, min_gap: float = 2.0) -> str:
    """"paper 9.7" when a deck's paper share since the ban differs from its online
    share by `min_gap` points or more, else ""."""
    if not v:
        return ""
    key = (name or "").strip().lower()
    p, o = v["paper"].get(key, 0.0) * 100, v["online"].get(key, 0.0) * 100
    return f"paper {p:.1f}" if abs(p - o) >= min_gap else ""


def ban_week_shift(format_name: str, days: int = 7, max_age_days: int = 90) -> dict:
    """The last `days` days against everything since the format's newest ban:
    {"shift": share_shift(week, since ban), "share": {lower-case deck: share 0-1 in
    the week}, "lists": lists in the week, "days": days}. {} with no recent ban, a
    ban under 2 x `days` old (the week is most of the period), or no lists."""
    ban = newest_ban(format_name)
    if not ban:
        return {}
    from datetime import datetime, timedelta
    from analysis.win_rates import get_meta_standings
    ban_dt = datetime.strptime(ban[0], "%Y-%m-%d")
    age = (datetime.now() - ban_dt).days
    if age > max_age_days or age < 2 * days:
        return {}
    kw = dict(top=300, min_appearances=1, sort_by="appearances")
    week = get_meta_standings(format_name, since=datetime.now() - timedelta(days=days), **kw)
    since = get_meta_standings(format_name, since=ban_dt + timedelta(days=1), **kw)
    lists = sum(r.get("appearances") or 0 for r in week or [])
    if not lists or not since:
        return {}
    return {"shift": share_shift(week, since), "lists": lists, "days": days,
            "share": {str(r["archetype"]).strip().lower(): (r.get("appearances") or 0) / lists
                      for r in week if r.get("archetype")}}


def week_move_text(name: str, w: dict, min_gap: float = 3.0) -> str:
    """"rising: 15.8 last 7 days" / "falling: 8.2 last 7 days" when a deck's share
    in the last week is `min_gap` points or more away from its since-ban share, else
    "". Three points, not two: a week is about 200 lists, where a 10% share is
    +/-4 on its own."""
    if not w:
        return ""
    key = (name or "").strip().lower()
    d = w["shift"].get(key)
    if not isinstance(d, (int, float)) or abs(d) < min_gap:
        return ""
    return f"{'rising' if d > 0 else 'falling'}: {w['share'].get(key, 0) * 100:.1f} last {w['days']} days"


def ban_evidence(my_archetype: str, format_name: str):
    """{"date", "name", "since", "total"}: the format's newest ban and how many of
    the deck's recorded tournament matches (all pairings) were played since it /
    in all. None when the format has no ban on file or the deck has no matches.
    (Scraped MTGDecks numbers carry no dates and are not counted.)"""
    ban = newest_ban(format_name)
    if not ban or not my_archetype:
        return None
    from datetime import datetime
    from analysis.win_rates import get_real_matchup_winrates
    mine = my_archetype.strip().lower()

    def _n(table):
        return sum(r.get("total", r["wins"] + r["losses"])
                   for a, row in (table or {}).items() for b, r in row.items()
                   if mine in (str(a).strip().lower(), str(b).strip().lower()))
    try:
        total = _n(get_real_matchup_winrates(format_name))
        after = get_real_matchup_winrates(
            format_name, since=datetime.strptime(ban[0], "%Y-%m-%d"),
            min_matches=1, min_arch_appearances=1)
        since = _n(after)
    except Exception:
        return None
    if not total:
        return None
    return {"date": ban[0], "name": ban[1], "since": min(since, total), "total": total,
            "format_since": pairings_total(after)}


THIN_FORMAT = 500   # under this many recorded matches since a ban, no deck has current matchup numbers


def pairings_total(table) -> int:
    """Matches in a {deck: {opponent: {"wins", "losses"[, "total"]}}} table, each
    pairing counted once (the table holds A-vs-B and B-vs-A)."""
    seen, n = set(), 0
    for a, row in (table or {}).items():
        for b, r in row.items():
            key = frozenset((str(a).strip().lower(), str(b).strip().lower()))
            if key not in seen:
                seen.add(key)
                n += r.get("total", r.get("wins", 0) + r.get("losses", 0))
    return n


def mostly_pre_ban(ev) -> bool:
    """True when under half of the matches behind a deck's numbers are post-ban."""
    return bool(ev) and ev["since"] < ev["total"] / 2


def stats_by_archetype(stats: dict) -> dict:
    """db.match_log.get_matchup_stats() keys its rows by the opponent label as it was
    typed or imported ("Niv-To-Light", "Niv-To Light", "Niv To Light"). A screen that
    looks a field archetype up in it misses those matches. This merges the rows by
    normalised archetype -- the key is `normalize(label).lower()` -- summing the
    counts and recomputing the rates. Read-only; the match log is not changed."""
    from analysis.archetypes import normalize
    out: dict = {}
    for label, s in (stats or {}).items():
        o = out.setdefault(normalize(label or "").strip().lower(), {})
        for f, v in (s or {}).items():
            if isinstance(v, int) and not isinstance(v, bool):
                o[f] = o.get(f, 0) + v
    for o in out.values():
        for rate, w, l in (("wr", "wins", "losses"), ("play_wr", "play_w", "play_l"), ("draw_wr", "draw_w", "draw_l")):
            n = o.get(w, 0) + o.get(l, 0)
            o[rate] = round(o.get(w, 0) / n, 3) if n else (0.0 if rate == "wr" else None)
    return out


def newest_match_date(format_name: str):
    """Date of the newest recorded tournament match for the format (read-only), or
    None. Dates in the matches table come in three shapes, so they are parsed here,
    not compared as text; dates in the future are ignored."""
    try:
        from datetime import datetime
        from db.database import get_connection
        from analysis.win_rates import _parse_match_date
        con = get_connection()
        try:
            raws = [r[0] for r in con.execute(
                "SELECT DISTINCT event_date FROM matches WHERE lower(format) = ?",
                ((format_name or "").lower(),))]
        finally:
            con.close()
        now = datetime.now()
        dates = [d for d in (_parse_match_date(x) for x in raws if x) if d and d <= now]
        return max(dates).date() if dates else None
    except Exception:
        return None


def stale_matches_text(newest, today=None, max_age_days: int = 30) -> str:
    """" Match results on file stop at 2026-10-28 (63 days ago)." when the newest
    recorded match is older than `max_age_days`; "" otherwise. It is why a format
    with an old ban can still be "mostly pre-ban": the results stopped coming."""
    if not newest:
        return ""
    from datetime import date
    age = ((today or date.today()) - newest).days
    return f" Match results on file stop at {newest:%Y-%m-%d} ({age} days ago)." if age > max_age_days else ""


def ban_evidence_text(my_archetype: str, format_name: str) -> str:
    """One line for any screen that shows all-dates matchup numbers for a deck
    (see ban_evidence); "" when there is nothing to say."""
    ev = ban_evidence(my_archetype, format_name)
    if not ev:
        return ""
    tail = (": the matchup numbers here are mostly the format as it was before the ban."
            if mostly_pre_ban(ev) else ".")
    thin = ""
    if ev.get("format_since") is not None and ev["format_since"] < THIN_FORMAT:
        # not this deck's problem: nobody has current numbers (match results have been thin)
        thin = (f" Match results on file for the whole format since then: {ev['format_since']:,}"
                " -- too few for a current matchup number for any deck.")
    return (f"Newest {format_name.capitalize()} ban: {ev['date']} ({ev['name']}). "
            f"{ev['since']:,} of {my_archetype}'s {ev['total']:,} recorded tournament matches "
            f"were played since then{tail}{thin}"
            + stale_matches_text(newest_match_date(format_name)))


def matchup_edge(wr: float, n: int) -> str:
    """"ahead" / "behind" when the 95% Wilson range of a pairing's win rate sits
    wholly on one side of 50%, else "" (52% from 1,157 matches reaches 50%: no
    edge to speak of). No matches -> ""."""
    if not n:
        return ""
    from analysis.wilson import wilson_bounds
    lo, hi = wilson_bounds(round(wr * n), n)
    return "ahead" if lo > 0.50 else ("behind" if hi < 0.50 else "")


def matchup_verdict(wr: float, n: int) -> str:
    """Word for a pairing: "Favored" / "Unfavored" when the 95% range clears 50%;
    "Close" only when the whole range sits inside 44-56% (enough matches to say
    it really is near even); "No data" with no matches. Otherwise the range
    includes 50% but is wider than that, and the word says what the range still
    allows: "Too few matches" under SMALL_SAMPLE; "No clear edge" / "No clear
    disadvantage" when the middle is 52%+ / 48%- (47% from 458 matches: it may be even,
    it may be worse, it is not shown to be better); "Unclear" in between.
    One word, "Unclear", used to cover all of these and most rows of a table."""
    if not n:
        return "No data"
    edge = matchup_edge(wr, n)
    if edge:
        return "Favored" if edge == "ahead" else "Unfavored"
    from analysis.wilson import wilson_bounds
    lo, hi = wilson_bounds(round(wr * n), n)
    if lo >= 0.44 and hi <= 0.56:
        return "Close"
    if n < SMALL_SAMPLE:
        return "Too few matches"
    return "No clear edge" if wr >= 0.52 else "No clear disadvantage" if wr <= 0.48 else "Unclear"


HISTORY_VERDICTS = ("Favored", "Unfavored", "No clear edge", "No clear disadvantage")   # get "Historically ..." after a ban


def rcq_equity(
    my_archetype: str,
    field: dict,
    format_name: str = "standard",
    since=None,
    until=None,
    field_cover: float = 1.0,
) -> dict:
    """
    Calculate RCQ tournament equity for my_archetype against a specified field.

    field: {archetype_name: count}

    Returns weighted win rate, top-8 probability, positioning grade,
    matchup breakdown, and sideboard recommendations.
    """
    from analysis.win_rates import get_meta_standings, get_real_matchup_winrates
    from analysis.label_crosswalk import field_label

    def _key(name: str) -> str:
        return field_label(name, format_name).lower()

    standings = get_meta_standings(format_name, top=60, since=since, until=until)
    wr_map = {_key(s["archetype"]): s["est_match_winpct"] for s in standings}

    def _wr(name: str) -> float:
        # Exact (canonical) name only: the old substring match let "Izzet"
        # pick up any Izzet deck's number (#74).
        return wr_map.get(_key(name), 0.50)

    # Real head-to-head results first (#74). One strength number per deck
    # cannot express a deck being good against one opponent and bad against
    # another; against real Modern results it was no better than answering
    # 50% every time.
    def _pairs(table) -> dict:
        out = {}
        for a, row in (table or {}).items():
            for b, r in row.items():
                out[(_key(a), _key(b))] = (r["wins"], r["losses"])
                out[(_key(b), _key(a))] = (r["losses"], r["wins"])
        return out

    real = _pairs(get_real_matchup_winrates(
        format_name, since=since, min_matches=REAL_MIN_MATCHES if since is None else REAL_MIN_WINDOW))
    # A short window can hold no matches at all (Modern, last 8 weeks, 2026-12-29:
    # none), which sent every pairing to the strength estimate while the Prep
    # Checklist showed real results for the same deck. Real results from all dates
    # come before a guess; the row says which it was.
    real_all = (_pairs(get_real_matchup_winrates(format_name, min_matches=REAL_MIN_MATCHES))
                if since is not None else {})

    # How many of the matches behind each number were played since the newest
    # ban: 11 of 12 Modern numbers came from all dates a month after a ban.
    ban = newest_ban(format_name)
    since_ban = {}
    if ban:
        from datetime import datetime
        try:
            since_ban = _pairs(get_real_matchup_winrates(
                format_name, since=datetime.strptime(ban[0], "%Y-%m-%d"),
                min_matches=1, min_arch_appearances=1))
        except Exception:
            since_ban = {}

    def _matchup(opp: str):
        """(win rate, source, decided matches). Real results are shrunk toward
        50% by REAL_PRIOR pseudo-matches so a small sample cannot swing it."""
        pair = (_key(my_archetype), _key(opp))
        for table, source in ((real, "real"), (real_all, "real_all")):
            w, l = table.get(pair, (0, 0))
            if w + l:
                return (w + REAL_PRIOR / 2) / (w + l + REAL_PRIOR), source, w + l
        return _elo_matchup(my_wr, _wr(opp)), "estimate", 0

    my_wr     = _wr(my_archetype)
    total_opp = sum(field.values())
    if total_opp == 0:
        return {"error": "No field specified"}

    players  = total_opp + 1
    struct   = tournament_structure(players)
    rounds   = struct["rounds"]
    thr      = struct["threshold"]
    min_wins = (thr + 2) // 3   # ceiling wins needed

    from analysis.sideboard_guides import (
        get_matchup_guides, estimate_postboard_wr, flip_analysis,
    )

    matchups     = []
    weighted_sum = 0.0

    for arch, count in field.items():
        mu_wr, source, n = _matchup(arch)
        frac   = count / total_opp
        weighted_sum += mu_wr * frac

        # Guide-based post-board analysis
        guide_data = get_matchup_guides(my_archetype, arch, format_name)
        # "Data" = a guide that carries cards to bring in. A guide on file is usually a
        # link to an article: of 814 guides on 2026-12-30 none parsed to a single card, so
        # counting links as data made every row claim a games-2-3 estimate that was the
        # match number again.
        has_data   = (guide_data["my_sb_plan"]["total_in"] + guide_data["opp_sb_plan"]["total_in"]) > 0
        my_sb_in   = guide_data["my_sb_plan"]["total_in"]
        opp_sb_in  = guide_data["opp_sb_plan"]["total_in"]
        g23_wr     = estimate_postboard_wr(mu_wr, my_sb_in, opp_sb_in) if has_data else mu_wr
        flip       = flip_analysis(mu_wr, g23_wr, has_guide_data=has_data)

        enc = encounter_summary(total_opp, count, rounds)

        matchups.append({
            "archetype":  arch,
            "count":      count,
            "frac":       round(frac, 3),
            "exp_rounds": round(rounds * frac, 2),
            "matchup_wr": round(mu_wr, 3),
            "wr_source":  source,     # "real" (matches in the window), "real_all" (all dates), "estimate"
            "wr_n":       n,
            "edge":       matchup_edge(mu_wr, n),   # "ahead" / "behind" / "" (range reaches 50%)
            "n_since_ban": min(n, sum(since_ban.get((_key(my_archetype), _key(arch)), (0, 0)))),
            "g1_wr":      round(mu_wr, 3),
            "g23_wr":     round(g23_wr, 3),
            "favored":    mu_wr >= 0.52,
            "unfavored":  mu_wr <= 0.48,
            "guide_data": guide_data,
            "flip":       flip,
            "encounter":  enc,
        })

    matchups.sort(key=lambda m: m["exp_rounds"], reverse=True)
    wwr = weighted_sum

    # Binomial P(making top cut)
    def _top(p):
        p = max(0.0, min(1.0, p))
        return max(0.0, min(1.0, sum(
            math.comb(rounds, k) * p**k * (1 - p)**(rounds - k)
            for k in range(min_wins, rounds + 1))))
    top_prob = _top(wwr)
    half = wwr_half_width(matchups, my_archetype, field_cover)

    # Positioning grade
    if wwr >= 0.57:   grade, glabel = "A+", "Excellent positioning"
    elif wwr >= 0.54: grade, glabel = "A",  "Very good positioning"
    elif wwr >= 0.52: grade, glabel = "B",  "Good positioning"
    elif wwr >= 0.50: grade, glabel = "C",  "Average positioning"
    elif wwr >= 0.47: grade, glabel = "D",  "Below average positioning"
    else:             grade, glabel = "F",  "Poor — consider a different deck"

    # Sideboard recommendations — now guide-aware
    recs = []
    # Flipped matchups are the most critical warning
    flipped = [m for m in matchups if m["flip"]["flipped"] and m["favored"] and m["flip"]["delta"] < 0]
    for m in sorted(flipped, key=lambda x: x["flip"]["delta"]):
        recs.append(
            f"\u26a0 FLIP WARNING — {m['archetype']}: "
            f"Favored G1 ({m['g1_wr']*100:.0f}%) but opponent sideboard "
            f"flips this post-board ({m['g23_wr']*100:.0f}% G2/G3). "
            f"Address their {m['guide_data']['opp_sb_plan']['total_in']} hate cards."
        )

    # Significantly worse post-board without full flip
    sig_worse = [
        m for m in matchups
        if m["flip"]["significantly_worse"] and not m["flip"]["flipped"]
        and m["guide_data"]["opp_count"] > 0
    ]
    for m in sorted(sig_worse, key=lambda x: x["flip"]["delta"]):
        recs.append(
            f"Post-board danger — {m['archetype']}: "
            f"{m['g1_wr']*100:.0f}% G1 drops to {m['g23_wr']*100:.0f}% G2/G3. "
            f"Opponent has {m['guide_data']['opp_sb_plan']['total_in']} dedicated cards vs you."
        )

    # Standard unfavored without guide data
    # only where the range is wholly under 50% (as "Don't over-board" below needs
    # "ahead"): 44% from 7 matches is not a reason to sideboard heavily
    bad  = sorted([m for m in matchups if m["edge"] == "behind" and not m["flip"]["has_data"]],
                  key=lambda m: -m["frac"])
    good = sorted([m for m in matchups if m["favored"]],   key=lambda m: -m["frac"])

    for m in bad[:3]:
        recs.append(
            f"Sideboard heavily for {m['archetype']} "
            f"(~{m['exp_rounds']:.1f} expected rounds, {m['matchup_wr']*100:.0f}% WR)"
        )
    # 54% from 740 matches has a range that reaches 50%: not "already favored"
    for m in [g for g in good if g["edge"] == "ahead"][:2]:
        if not m["flip"]["flipped"]:
            recs.append(
                f"Don't over-board vs {m['archetype']} "
                f"— already favored at {m['matchup_wr']*100:.0f}% over {m['wr_n']:,} matches"
            )
    if not recs:
        recs.append("Field looks balanced — focus on clean execution and game-1 win rate.")

    return {
        "my_archetype": my_archetype,
        "my_wr":        round(my_wr, 3),
        "field":        field,
        "players":      players,
        "struct":       struct,
        "weighted_wr":  round(wwr, 3),
        "top_prob":     round(top_prob, 3),
        "wwr_half":     round(half, 3),          # rough 95% half-width of weighted_wr
        "field_cover":  field_cover,
        "ban":          ({"date": ban[0], "name": ban[1]} if ban else None),
        "edge_clear":   abs(wwr - 0.5) > half,   # False = the range includes 50%
        "top_prob_lo":  round(_top(wwr - half), 3),
        "top_prob_hi":  round(_top(wwr + half), 3),
        "grade":        grade,
        "grade_label":  glabel,
        "matchups":     matchups,
        "recs":         recs,
    }

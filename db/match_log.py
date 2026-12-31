"""
DB helpers for personal match logging.

Schema:
    match_log
        id              — auto PK
        event_name      — e.g. "RCQ @ Card Kingdom", "FNM", "MTGO League"
        event_date      — YYYY-MM-DD
        format          — standard/modern/pioneer/legacy/pauper
        round           — round number (1, 2, 3...)
        my_deck         — your archetype (e.g. "Boros Energy")
        opp_deck        — opponent archetype
        opp_name        — opponent name (optional)
        result          — "win" / "loss" / "draw"
        play_draw       — "play" / "draw" / "" (unknown)
        g1_result       — "win" / "loss" / "" (game 1)
        g2_result       — "win" / "loss" / "" (game 2)
        g3_result       — "win" / "loss" / "" (game 3, blank if no g3)
        notes           — free text notes
        created_at      — ISO timestamp
"""
import json
from db.database import get_connection
from db.helpers import ensure_table as _do_ensure, utc_now as _now, json_loads_dict


_CREATE_SQL = """
    CREATE TABLE IF NOT EXISTS match_log (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        event_name  TEXT    NOT NULL DEFAULT '',
        event_date  TEXT    NOT NULL DEFAULT '',
        format      TEXT    NOT NULL DEFAULT 'standard',
        round       INTEGER NOT NULL DEFAULT 0,
        my_deck     TEXT    NOT NULL DEFAULT '',
        opp_deck    TEXT    NOT NULL DEFAULT '',
        opp_name    TEXT    NOT NULL DEFAULT '',
        result      TEXT    NOT NULL DEFAULT '',
        play_draw   TEXT    NOT NULL DEFAULT '',
        g1_result   TEXT    NOT NULL DEFAULT '',
        g2_result   TEXT    NOT NULL DEFAULT '',
        g3_result   TEXT    NOT NULL DEFAULT '',
        notes       TEXT    NOT NULL DEFAULT '',
        created_at  TEXT    NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_match_log_format ON match_log(format);
    CREATE INDEX IF NOT EXISTS idx_match_log_deck ON match_log(my_deck);
    CREATE INDEX IF NOT EXISTS idx_match_log_opp ON match_log(opp_deck);
    CREATE INDEX IF NOT EXISTS idx_match_log_date ON match_log(event_date);
"""


def _ensure_table():
    _do_ensure(_CREATE_SQL)
    # Additive migrations — safe to re-run; OperationalError = column exists
    import sqlite3
    with get_connection() as conn:
        for stmt in [
            "ALTER TABLE match_log ADD COLUMN swap_notes TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE match_log ADD COLUMN swap_verdict TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE match_log ADD COLUMN my_deck_id INTEGER",
            "ALTER TABLE match_log ADD COLUMN my_variant_hash TEXT",
            "ALTER TABLE match_log ADD COLUMN opp_grp_ids_json TEXT NOT NULL DEFAULT '[]'",
            "ALTER TABLE match_log ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'",
            "ALTER TABLE match_log ADD COLUMN backfill_status TEXT NOT NULL DEFAULT 'live'",
            "CREATE INDEX IF NOT EXISTS idx_match_log_deck_id ON match_log(my_deck_id)",
            "CREATE INDEX IF NOT EXISTS idx_match_log_variant ON match_log(my_variant_hash)",
            "CREATE INDEX IF NOT EXISTS idx_match_log_backfill ON match_log(backfill_status)",
            "ALTER TABLE match_log ADD COLUMN arena_match_id TEXT",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_match_log_arena_id ON match_log(arena_match_id) WHERE arena_match_id IS NOT NULL",
            "ALTER TABLE match_log ADD COLUMN replay_notes TEXT NOT NULL DEFAULT ''",
        ]:
            try:
                conn.execute(stmt)
            except sqlite3.OperationalError:
                pass
    # Delegate deck_variants CREATE
    from db.deck_variants import _ensure_table as _ensure_deck_variants
    _ensure_deck_variants()


# ---------------------------------------------------------------------------
# Write
# ---------------------------------------------------------------------------

def save_match(event_name: str, event_date: str, format_name: str,
               round_num: int, my_deck: str, opp_deck: str,
               opp_name: str = "", result: str = "",
               play_draw: str = "",
               g1_result: str = "", g2_result: str = "", g3_result: str = "",
               notes: str = "", swap_notes: str = "", swap_verdict: str = "",
               match_id: int = None) -> int:
    """Insert or update a match log entry. Returns the row id.

    swap_notes: free-text 'what I changed for this match' (e.g.,
        'in: 2 Dismember, out: 2 Lightning Helix')
    swap_verdict: '' (no verdict yet) / 'kept' / 'reverted' — hindsight
        flag set after the match to track whether the swap paid off.
    """
    _ensure_table()
    with get_connection() as conn:
        if match_id is not None:
            conn.execute("""
                UPDATE match_log SET event_name=?, event_date=?, format=?,
                    round=?, my_deck=?, opp_deck=?, opp_name=?, result=?,
                    play_draw=?, g1_result=?, g2_result=?, g3_result=?,
                    notes=?, swap_notes=?, swap_verdict=?
                WHERE id=?
            """, (event_name, event_date, format_name, round_num,
                  my_deck, opp_deck, opp_name, result, play_draw,
                  g1_result, g2_result, g3_result, notes,
                  swap_notes, swap_verdict, match_id))
            return match_id
        else:
            cur = conn.execute("""
                INSERT INTO match_log
                    (event_name, event_date, format, round, my_deck, opp_deck,
                     opp_name, result, play_draw, g1_result, g2_result, g3_result,
                     notes, swap_notes, swap_verdict, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (event_name, event_date, format_name, round_num,
                  my_deck, opp_deck, opp_name, result, play_draw,
                  g1_result, g2_result, g3_result, notes,
                  swap_notes, swap_verdict, _now()))
            return cur.lastrowid


# "Why I lost": one line at the end of `notes`, so it needs no column of its own and the
# importer's text and the player's own notes above it stay as they are.
LOSS_REASONS = ("Mana screw / flood", "Mulligans", "Misplay", "Sideboarding", "Bad matchup",
                "Opponent had the answers", "Ran out of time")
_WHY = "Lost because: "


def loss_reason(notes: str) -> str:
    """The reason on the last line of a match's notes, or ""."""
    last = (notes or "").rsplit("\n", 1)[-1]
    return last[len(_WHY):].strip() if last.startswith(_WHY) else ""


def with_loss_reason(notes: str, reason: str) -> str:
    """`notes` with its reason line set, replaced, or (reason "") removed."""
    notes = notes or ""
    if loss_reason(notes) or notes.rsplit("\n", 1)[-1].startswith(_WHY):
        notes = notes.rsplit("\n", 1)[0] if "\n" in notes else ""
    reason = " ".join((reason or "").split())
    return notes + ("\n" if notes and reason else "") + (_WHY + reason if reason else "")


def set_loss_reason(match_id: int, reason: str) -> str:
    """Save why a match was lost; returns the match's new notes. Touches `notes` only."""
    _ensure_table()
    with get_connection() as conn:
        row = conn.execute("SELECT notes FROM match_log WHERE id=?", (match_id,)).fetchone()
        if row is None:
            raise ValueError(f"no match {match_id}")
        notes = with_loss_reason(row["notes"], reason)
        conn.execute("UPDATE match_log SET notes=? WHERE id=?", (notes, match_id))
    return notes


def loss_reason_tally(matches) -> dict:
    """{"losses", "tagged", "reasons": [(reason, n)], "by_opp": {opp_deck: [(reason, n)]}} of
    the given matches, most common first. "Misplay: missed lethal" counts as Misplay."""
    from collections import Counter, defaultdict
    losses = [m for m in matches if m.get("result") == "loss"]
    total, by_opp = Counter(), defaultdict(Counter)
    for m in losses:
        why = loss_reason(m.get("notes")).split(":")[0].strip()
        if why:
            total[why] += 1
            by_opp[(m.get("opp_deck") or "").strip() or "unknown deck"][why] += 1
    return {"losses": len(losses), "tagged": sum(total.values()), "reasons": total.most_common(),
            "by_opp": {o: c.most_common() for o, c in
                       sorted(by_opp.items(), key=lambda kv: -sum(kv[1].values()))}}


def game_split(matches) -> dict:
    """{"g1": (wins, losses), "late": (wins, losses)} over best-of-three matches whose games
    add up (someone won two); "late" = games 2 and 3 together (after sideboarding). Imported
    MTGO matches can lack a game: a loss on file as just "W" would skew the split."""
    n = {"g1": [0, 0], "late": [0, 0]}
    for m in matches:
        g = [m.get(k) for k in ("g1_result", "g2_result", "g3_result")]
        if g[0] in ("win", "loss") and g[1] in ("win", "loss") and 2 in (g.count("win"), g.count("loss")):
            for i, r in enumerate(g):
                if r in ("win", "loss"):
                    n["late" if i else "g1"][r == "loss"] += 1
    return {k: tuple(v) for k, v in n.items()}


def game_split_text(split: dict, floor: int = 20) -> str:
    """One line for a screen; "" under `floor` game 1s. Says when the gap is larger than
    chance usually makes (two standard errors)."""
    (w1, l1), (w2, l2) = split["g1"], split["late"]
    n1, n2 = w1 + l1, w2 + l2
    if n1 < floor:
        return ""
    a, b = w1 / n1, w2 / n2
    se = (a * (1 - a) / n1 + b * (1 - b) / n2) ** 0.5
    word = ("about the same" if round(a * 100) == round(b * 100) else
            f"{'better' if b > a else 'worse'} after sideboarding"
            + (", more than chance usually makes" if se and abs(a - b) > 2 * se else ", but within normal swings"))
    return f"Game 1: {a:.0%} ({w1}-{l1}).  Games 2-3: {b:.0%} ({w2}-{l2}): {word}."


def delete_match(match_id: int):
    _ensure_table()
    with get_connection() as conn:
        conn.execute("DELETE FROM match_log WHERE id=?", (match_id,))


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------

def _my_deck_clause(alias: str = "") -> str:
    """SQL fragment matching one of YOUR decks by either link.

    `match_log` carries two: the legacy free-text `my_deck` and `my_deck_id`,
    the saved-decks FK that the MTGA importer and the Resolve dialog write.
    Filtering on the text alone silently drops every id-linked row -- 15 of
    109 on the live DB (2026-09-22) -- and with them the personal numbers in
    Event Optimizer, the hypotheses tab, the prep checklist, Simulate and
    analysis/matchup_advisor. Takes ONE parameter, bound three times.
    """
    m = f"{alias}." if alias else ""
    return (f"({m}my_deck = ? OR {m}my_deck_id IN ("
            f"SELECT id FROM saved_decks WHERE lower(archetype) = lower(?) "
            f"OR lower(name) = lower(?)))")


def _my_deck_params(my_deck: str) -> list:
    """The three bindings `_my_deck_clause()` needs, in order."""
    return [my_deck, my_deck, my_deck]


def get_matches(format_name: str = None, my_deck: str = None,
                since: str = None, limit: int = 200,
                my_deck_id: int | None = None) -> list[dict]:
    """Return match log entries, newest first.

    my_deck_id: if provided, filter by the integer saved-deck FK.  Can be
    combined with the legacy my_deck string filter (both applied with AND).
    """
    _ensure_table()
    # Exclude notes-only stub rows (created by save_replay_notes when a replay
    # has no real match_log row) — they are annotation containers, not matches,
    # and must never appear as phantom blank rows in any match listing. Once
    # the Player.log importer enriches a stub (changing its source), it shows.
    q = "SELECT * FROM match_log WHERE source != 'replay_notes_stub'"
    params = []
    if format_name:
        q += " AND lower(format) = lower(?)"
        params.append(format_name)
    if my_deck:
        q += f" AND {_my_deck_clause()}"
        params.extend(_my_deck_params(my_deck))
    if my_deck_id is not None:
        q += " AND my_deck_id = ?"
        params.append(my_deck_id)
    if since:
        q += " AND event_date >= ?"
        params.append(since)
    q += " ORDER BY event_date DESC, round DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        rows = conn.execute(q, params).fetchall()
    return [dict(r) for r in rows]


def get_matchup_stats(my_deck: str, format_name: str = None,
                      since: str = None) -> dict:
    """Aggregate personal W/L/D stats per opponent archetype.

    Returns: {opp_deck: {"wins": int, "losses": int, "draws": int,
                          "total": int, "wr": float, "play_wr": float, "draw_wr": float}}
    """
    _ensure_table()
    q = f"SELECT * FROM match_log WHERE {_my_deck_clause()}"
    params = _my_deck_params(my_deck)
    if format_name:
        q += " AND lower(format) = lower(?)"
        params.append(format_name)
    if since:
        q += " AND event_date >= ?"
        params.append(since)
    with get_connection() as conn:
        rows = conn.execute(q, params).fetchall()

    stats = {}
    for r in rows:
        opp = r["opp_deck"]
        if opp not in stats:
            stats[opp] = {"wins": 0, "losses": 0, "draws": 0, "total": 0,
                          "play_w": 0, "play_l": 0, "draw_w": 0, "draw_l": 0}
        s = stats[opp]
        s["total"] += 1
        if r["result"] == "win":
            s["wins"] += 1
        elif r["result"] == "loss":
            s["losses"] += 1
        elif r["result"] == "draw":
            s["draws"] += 1
        # Play/draw splits
        if r["play_draw"] == "play":
            if r["result"] == "win":
                s["play_w"] += 1
            elif r["result"] == "loss":
                s["play_l"] += 1
        elif r["play_draw"] == "draw":
            if r["result"] == "win":
                s["draw_w"] += 1
            elif r["result"] == "loss":
                s["draw_l"] += 1

    # Compute rates
    for opp, s in stats.items():
        decisive = s["wins"] + s["losses"]
        s["wr"] = round(s["wins"] / decisive, 3) if decisive else 0.0
        play_d = s["play_w"] + s["play_l"]
        s["play_wr"] = round(s["play_w"] / play_d, 3) if play_d else None
        draw_d = s["draw_w"] + s["draw_l"]
        s["draw_wr"] = round(s["draw_w"] / draw_d, 3) if draw_d else None

    return stats


def get_overall_stats(my_deck: str = None, format_name: str = None,
                      since: str = None) -> dict:
    """Overall W/L/D summary."""
    _ensure_table()
    q = "SELECT result, COUNT(*) as n FROM match_log WHERE 1=1"
    params = []
    if my_deck:
        q += f" AND {_my_deck_clause()}"
        params.extend(_my_deck_params(my_deck))
    if format_name:
        q += " AND lower(format) = lower(?)"
        params.append(format_name)
    if since:
        q += " AND event_date >= ?"
        params.append(since)
    q += " GROUP BY result"
    with get_connection() as conn:
        rows = conn.execute(q, params).fetchall()
    totals = {"wins": 0, "losses": 0, "draws": 0, "total": 0}
    for r in rows:
        if r["result"] == "win":
            totals["wins"] = r["n"]
        elif r["result"] == "loss":
            totals["losses"] = r["n"]
        elif r["result"] == "draw":
            totals["draws"] = r["n"]
    totals["total"] = totals["wins"] + totals["losses"] + totals["draws"]
    decisive = totals["wins"] + totals["losses"]
    totals["wr"] = round(totals["wins"] / decisive, 3) if decisive else 0.0
    return totals


def resolve_and_save(event_name: str, event_date: str, format_name: str,
                     round_num: int, my_deck_id: int | None, opp_deck: str,
                     result: str, source: str,
                     play_draw: str = "", opp_name: str = "",
                     g1_result: str = "", g2_result: str = "",
                     g3_result: str = "", notes: str = "",
                     opp_grp_ids: list[int] | None = None,
                     arena_match_id: str | None = None) -> int:
    """Insert a match_log row with full variant linkage.

    If my_deck_id is provided, resolves the current saved_decks snapshot and
    upserts a deck_variants row; the match_log row gets my_variant_hash set
    and backfill_status='live'.

    If my_deck_id is None, the row is inserted with backfill_status='orphan'
    so the Resolve... UI can pick it up later.

    Returns the new match_log.id."""
    _ensure_table()
    from db.deck_variants import upsert_variant
    from db.saved_decks import get_decks

    variant_hash: str | None = None
    backfill_status = "live"
    if my_deck_id is None:
        backfill_status = "orphan"
    else:
        decks = [d for d in get_decks() if d["id"] == my_deck_id]
        if not decks:
            backfill_status = "orphan"
            my_deck_id = None
        else:
            deck = decks[0]
            variant_hash = upsert_variant(
                deck_id=my_deck_id,
                mainboard=deck.get("mainboard", {}) or {},
                sideboard=deck.get("sideboard", {}) or {},
                won=(result == "win"),
            )

    my_deck_string = ""
    if my_deck_id is not None:
        d = next((x for x in get_decks() if x["id"] == my_deck_id), None)
        if d:
            my_deck_string = d.get("archetype", "") or d.get("name", "")

    opp_grp_json = json.dumps(opp_grp_ids or [], separators=(",", ":"))

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO match_log
                (event_name, event_date, format, round, my_deck, opp_deck,
                 opp_name, result, play_draw, g1_result, g2_result, g3_result,
                 notes, swap_notes, swap_verdict, created_at,
                 my_deck_id, my_variant_hash, opp_grp_ids_json, source,
                 backfill_status, arena_match_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?)
            """,
            (event_name, event_date, format_name, round_num, my_deck_string,
             opp_deck, opp_name, result, play_draw, g1_result, g2_result,
             g3_result, notes, "", "", _now(),
             my_deck_id, variant_hash, opp_grp_json, source,
             backfill_status, arena_match_id),
        )
        return cur.lastrowid


def get_trend_data(my_deck: str = None, format_name: str = None) -> list[dict]:
    """Win rate trend grouped by event date.

    Returns list of {"date": str, "wins": int, "losses": int, "draws": int,
                      "total": int, "wr": float, "cumulative_wr": float}
    sorted by date ascending.
    """
    _ensure_table()
    q = """
        SELECT event_date, result, COUNT(*) AS n
        FROM match_log WHERE event_date IS NOT NULL AND event_date != ''
    """
    params = []
    if my_deck:
        q += f" AND {_my_deck_clause()}"
        params.extend(_my_deck_params(my_deck))
    if format_name:
        q += " AND lower(format) = lower(?)"
        params.append(format_name)
    q += " GROUP BY event_date, result ORDER BY event_date ASC"

    with get_connection() as conn:
        rows = conn.execute(q, params).fetchall()

    # Group by date
    from collections import OrderedDict
    dates: OrderedDict = OrderedDict()
    for r in rows:
        d = r["event_date"][:10]
        if d not in dates:
            dates[d] = {"date": d, "wins": 0, "losses": 0, "draws": 0}
        if r["result"] == "win":
            dates[d]["wins"] = r["n"]
        elif r["result"] == "loss":
            dates[d]["losses"] = r["n"]
        elif r["result"] == "draw":
            dates[d]["draws"] = r["n"]

    result = []
    cum_w, cum_l = 0, 0
    for d in dates.values():
        d["total"] = d["wins"] + d["losses"] + d["draws"]
        decisive = d["wins"] + d["losses"]
        d["wr"] = round(d["wins"] / decisive, 3) if decisive else 0.0
        cum_w += d["wins"]
        cum_l += d["losses"]
        cum_decisive = cum_w + cum_l
        d["cumulative_wr"] = round(cum_w / cum_decisive, 3) if cum_decisive else 0.0
        result.append(d)

    return result


# ---------------------------------------------------------------------------
# Replay notes
# ---------------------------------------------------------------------------

def get_replay_notes(arena_match_id: str) -> dict:
    """Per-replay annotations for a match: {"text": str, "marks": [int, ...]}.
    Defaults to empty when the row/column is missing or unparseable."""
    _ensure_table()
    if not arena_match_id:
        return {"text": "", "marks": []}
    with get_connection() as conn:
        row = conn.execute(
            "SELECT replay_notes FROM match_log WHERE arena_match_id=?",
            (arena_match_id,),
        ).fetchone()
    raw = row["replay_notes"] if row and row["replay_notes"] else ""
    data = json_loads_dict(raw)
    text = data.get("text", "") if isinstance(data, dict) else ""
    raw_marks = data.get("marks", []) if isinstance(data, dict) else []
    marks = sorted({int(m) for m in raw_marks if isinstance(m, (int, float))})
    return {"text": str(text or ""), "marks": marks}


def save_replay_notes(arena_match_id: str, text: str = "", marks=None) -> bool:
    """Persist per-replay notes + marked event seqs as a JSON blob in
    match_log.replay_notes. If no match_log row exists for this arena_match_id
    (a cached replay never imported from Player.log), create a minimal stub row
    so notes never silently drop — the importer can enrich the stub later.
    Returns False only when arena_match_id is empty."""
    if not arena_match_id:
        return False
    _ensure_table()
    marks_clean = sorted({int(m) for m in (marks or [])})
    payload = json.dumps({"text": text or "", "marks": marks_clean})
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE match_log SET replay_notes=? WHERE arena_match_id=?",
            (payload, arena_match_id),
        )
        if cur.rowcount == 0:
            conn.execute(
                "INSERT INTO match_log (arena_match_id, created_at, source, "
                "replay_notes) VALUES (?, ?, 'replay_notes_stub', ?)",
                (arena_match_id, _now(), payload),
            )
    return True

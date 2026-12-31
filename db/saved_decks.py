"""
DB helpers for user-saved decks and per-matchup sideboard plans.

Schema:

    saved_decks
        id          — auto PK
        name        — user-given deck name (e.g. "My RCQ Pile")
        format      — lowercase format string (e.g. "standard")
        archetype   — normalised archetype name (e.g. "Izzet Prowess")
        mainboard   — JSON object: {"Card Name": quantity, ...}
        sideboard   — JSON object: {"Card Name": quantity, ...}
        notes       — free-text notes
        created_at  — ISO-8601 timestamp

    saved_sb_plans
        id                  — auto PK
        deck_id             — FK → saved_decks.id (CASCADE DELETE)
        opponent_archetype  — normalised opponent archetype
        play_in             — JSON list of card names to bring in on the play
        play_out            — JSON list of card names to take out on the play
        draw_in             — JSON list of card names to bring in on the draw
        draw_out            — JSON list of card names to take out on the draw
        notes               — free-text notes for this matchup
        difficulty          — "Easy" | "Medium" | "Hard" (sideboarding difficulty)
        opp_build           — which version of the opposing deck the plan is for, in the
                              player's words; NULL = never said
        updated_at          — ISO-8601 timestamp
"""

import json
import sqlite3

from db.database import get_connection
from db.helpers import ensure_table as _do_ensure, utc_now as _now, json_loads_dict, json_loads_list


_CREATE_SQL = """
    CREATE TABLE IF NOT EXISTS saved_decks (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT    NOT NULL,
        format      TEXT    NOT NULL DEFAULT '',
        archetype   TEXT    NOT NULL DEFAULT '',
        mainboard   TEXT    NOT NULL DEFAULT '{}',
        sideboard   TEXT    NOT NULL DEFAULT '{}',
        notes       TEXT    NOT NULL DEFAULT '',
        created_at  TEXT    NOT NULL
    );

    CREATE TABLE IF NOT EXISTS saved_sb_plans (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        deck_id             INTEGER NOT NULL REFERENCES saved_decks(id) ON DELETE CASCADE,
        opponent_archetype  TEXT    NOT NULL DEFAULT '',
        play_in             TEXT    NOT NULL DEFAULT '[]',
        play_out            TEXT    NOT NULL DEFAULT '[]',
        draw_in             TEXT    NOT NULL DEFAULT '[]',
        draw_out            TEXT    NOT NULL DEFAULT '[]',
        notes               TEXT    NOT NULL DEFAULT '',
        difficulty          TEXT    NOT NULL DEFAULT 'Medium',
        updated_at          TEXT    NOT NULL,
        opp_build           TEXT,
        UNIQUE(deck_id, opponent_archetype)
    );

    CREATE INDEX IF NOT EXISTS idx_saved_decks_format
        ON saved_decks(format);
    CREATE INDEX IF NOT EXISTS idx_sb_plans_deck
        ON saved_sb_plans(deck_id);
"""


def _ensure_tables():
    _do_ensure(_CREATE_SQL)
    with get_connection() as conn:          # databases from before 2026-12-31
        if "opp_build" not in {r[1] for r in conn.execute("PRAGMA table_info(saved_sb_plans)")}:
            try:
                conn.execute("ALTER TABLE saved_sb_plans ADD COLUMN opp_build TEXT")
            except sqlite3.OperationalError as e:
                if "duplicate column" not in str(e):        # another process added it first
                    raise


# ---------------------------------------------------------------------------
# Saved decks — write
# ---------------------------------------------------------------------------

def save_deck(name: str, format_name: str, archetype: str,
              mainboard: dict, sideboard: dict,
              notes: str = "", deck_id: int = None) -> int:
    """
    Insert a new saved deck or update an existing one.

    Pass deck_id to update an existing row; omit (or pass None) to insert new.
    Returns the row id.

    mainboard / sideboard: {"Card Name": quantity, ...}
    """
    _ensure_tables()
    mb = json.dumps(mainboard or {})
    sb = json.dumps(sideboard or {})
    fmt = (format_name or "").lower()

    with get_connection() as conn:
        if deck_id is not None:
            conn.execute(
                """
                UPDATE saved_decks
                SET name=?, format=?, archetype=?, mainboard=?, sideboard=?, notes=?
                WHERE id=?
                """,
                (name, fmt, archetype, mb, sb, notes, deck_id),
            )
            return deck_id
        else:
            cur = conn.execute(
                """
                INSERT INTO saved_decks (name, format, archetype, mainboard, sideboard, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (name, fmt, archetype, mb, sb, notes, _now()),
            )
            return cur.lastrowid


def delete_deck(deck_id: int) -> None:
    """Delete a saved deck and all its SB plans (CASCADE)."""
    _ensure_tables()
    with get_connection() as conn:
        conn.execute("DELETE FROM saved_decks WHERE id=?", (deck_id,))


# ---------------------------------------------------------------------------
# Saved decks — read
# ---------------------------------------------------------------------------

def get_decks(format_name: str = None) -> list[dict]:
    """
    Return all saved decks, optionally filtered by format.
    mainboard and sideboard are returned as dicts (deserialized from JSON).
    """
    _ensure_tables()
    q = "SELECT * FROM saved_decks"
    params = []
    if format_name:
        q += " WHERE lower(format) = lower(?)"
        params.append(format_name)
    q += " ORDER BY created_at DESC"
    with get_connection() as conn:
        rows = conn.execute(q, params).fetchall()
    return [_deserialize_deck(dict(r)) for r in rows]


def get_deck(deck_id: int) -> dict | None:
    """Return a single saved deck by id, or None if not found."""
    _ensure_tables()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM saved_decks WHERE id=?", (deck_id,)
        ).fetchone()
    return _deserialize_deck(dict(row)) if row else None


def _deserialize_deck(row: dict) -> dict:
    """Parse JSON fields back to dicts."""
    row["mainboard"] = json_loads_dict(row.get("mainboard"))
    row["sideboard"] = json_loads_dict(row.get("sideboard"))
    return row


# ---------------------------------------------------------------------------
# Sideboard plans — write
# ---------------------------------------------------------------------------

def save_sb_plan(deck_id: int, opponent_archetype: str,
                 play_in: list = None, play_out: list = None,
                 draw_in: list = None, draw_out: list = None,
                 notes: str = "", difficulty: str = "Medium", opp_build: str | None = None) -> int:
    """
    Upsert a sideboard plan for a (deck, opponent) pair.
    opp_build: which version of their deck it is for. None keeps what is stored, "" clears it.
    play_in/out and draw_in/out are lists of card name strings.
    Returns the row id.
    """
    _ensure_tables()
    with get_connection() as conn:
        cur = conn.execute(
            _UPSERT_PLAN_SQL,
            (
                deck_id,
                opponent_archetype,
                json.dumps(play_in  or []),
                json.dumps(play_out or []),
                json.dumps(draw_in  or []),
                json.dumps(draw_out or []),
                notes,
                difficulty,
                _now(),
                opp_build,
            ),
        )
        return cur.lastrowid


_UPSERT_PLAN_SQL = """
    INSERT INTO saved_sb_plans
        (deck_id, opponent_archetype, play_in, play_out,
         draw_in, draw_out, notes, difficulty, updated_at, opp_build)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(deck_id, opponent_archetype) DO UPDATE SET
        play_in    = excluded.play_in,
        play_out   = excluded.play_out,
        draw_in    = excluded.draw_in,
        draw_out   = excluded.draw_out,
        notes      = excluded.notes,
        difficulty = excluded.difficulty,
        updated_at = excluded.updated_at,
        opp_build  = COALESCE(excluded.opp_build, opp_build)
"""


def save_sb_plans_atomic(deck_id: int, plans: list[dict]) -> int:
    """Upsert several SB plans for one deck in ONE transaction.

    Each plan is a dict with ``opponent_archetype`` and optionally
    play_in/play_out/draw_in/draw_out (lists of repeated card names),
    notes and difficulty (the same fields as save_sb_plan). Either every
    plan is written or none is: any error rolls the whole batch back.
    Raises ValueError if the deck does not exist. Returns the number of
    plans written. Plans for opponents not in ``plans`` are left untouched.
    Used by scripts/import_sb_matrix.py (analysis/sb_matrix.py).
    """
    _ensure_tables()
    stamp = _now()
    with get_connection() as conn:
        if conn.execute("SELECT 1 FROM saved_decks WHERE id=?", (deck_id,)).fetchone() is None:
            raise ValueError(f"saved deck id {deck_id} does not exist")
        for p in plans:
            opp = (p.get("opponent_archetype") or "").strip()
            if not opp:
                raise ValueError("plan without opponent_archetype")
            conn.execute(
                _UPSERT_PLAN_SQL,
                (
                    deck_id,
                    opp,
                    json.dumps(p.get("play_in")  or []),
                    json.dumps(p.get("play_out") or []),
                    json.dumps(p.get("draw_in")  or []),
                    json.dumps(p.get("draw_out") or []),
                    p.get("notes", ""),
                    p.get("difficulty", "Medium"),
                    stamp,
                    p.get("opp_build"),
                ),
            )
    return len(plans)


def delete_sb_plan(deck_id: int, opponent_archetype: str) -> None:
    """Remove a single SB plan for a (deck, opponent) pair."""
    _ensure_tables()
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM saved_sb_plans WHERE deck_id=? AND opponent_archetype=?",
            (deck_id, opponent_archetype),
        )


# ---------------------------------------------------------------------------
# Sideboard plans — read
# ---------------------------------------------------------------------------

def get_sb_plans(deck_id: int) -> list[dict]:
    """
    Return all SB plans for a saved deck.
    play_in/out and draw_in/out are returned as lists.
    """
    _ensure_tables()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM saved_sb_plans WHERE deck_id=? ORDER BY opponent_archetype",
            (deck_id,),
        ).fetchall()
    return [_deserialize_plan(dict(r)) for r in rows]


def get_sb_plan(deck_id: int, opponent_archetype: str) -> dict | None:
    """Return a single SB plan for a (deck, opponent) pair, or None."""
    _ensure_tables()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM saved_sb_plans WHERE deck_id=? AND opponent_archetype=?",
            (deck_id, opponent_archetype),
        ).fetchone()
    return _deserialize_plan(dict(row)) if row else None


def _deserialize_plan(row: dict) -> dict:
    """Parse JSON list fields back to Python lists."""
    for field in ("play_in", "play_out", "draw_in", "draw_out"):
        row[field] = json_loads_list(row.get(field))
    return row

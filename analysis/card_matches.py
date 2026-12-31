"""Match results whose decks are named by their CARDS, kept in a file of their own.

The `matches` table names a deck by what its pilot typed on melee.gg: in Standard one deck is
"Dimir Midrange", "Dimir Uldaros", "Dimir Deceit" and "Dimir", so its matchups are split and
most pieces are too small to show. scripts/import_decklistcache.py reads events whose decklists
are public, names every list after the closest lists in our own `decks` table (the vocabulary
the field shares use) and writes the results to card_matches.db beside the main database.

`pairs()` feeds analysis.win_rates.get_real_matchup_winrates, which leaves an event's typed
rows out when the event is here. Nothing is written to the main database; deleting the file
undoes the import.
"""
import os
import sqlite3
from collections import Counter, defaultdict

BASICS = {"plains", "island", "swamp", "mountain", "forest"}
MIN_COVER = 0.70        # share of the nonbasic cards the closest known list has too
MIN_AGREE = 0.60        # share of the closest lists carrying the winning name
SCHEMA = """CREATE TABLE IF NOT EXISTS card_matches (
    event_id TEXT NOT NULL, round TEXT NOT NULL, player1 TEXT NOT NULL, player2 TEXT NOT NULL,
    arch1 TEXT NOT NULL, arch2 TEXT NOT NULL, result TEXT NOT NULL, format TEXT NOT NULL,
    event_date TEXT NOT NULL, PRIMARY KEY (event_id, round, player1, player2))"""


def path() -> str:
    from db import database
    return os.path.join(os.path.dirname(os.path.abspath(database.DB_PATH)), "card_matches.db")


def front(card: str) -> str:
    """Front face, lower case: sources differ on "A // B", "A/B" and "A"."""
    return card.split("/")[0].strip().lower()


class Namer:
    """Names a maindeck after the closest known lists."""

    def __init__(self, known: dict):
        """known = {list id: (archetype, {card: copies})}"""
        self._label, self._index, self._memo = {}, defaultdict(list), {}
        for i, (arch, main) in known.items():
            self._label[i] = arch
            for card, n in self._clean(main).items():
                self._index[card].append((i, n))

    @staticmethod
    def _clean(main: dict) -> dict:
        out = {}
        for card, n in main.items():
            card = front(card)
            if card not in BASICS:
                out[card] = out.get(card, 0) + n
        return out

    def name(self, main: dict, skip=()):
        """The archetype, or None when no known list is close or the closest ones disagree."""
        cards = self._clean(main)
        key = (tuple(sorted(cards.items())), tuple(skip))
        if key not in self._memo:
            self._memo[key] = self._name(cards, set(skip))
        return self._memo[key]

    def _name(self, cards, skip):
        shared = Counter()
        for card, n in cards.items():
            for i, k in self._index.get(card, ()):
                if i not in skip:
                    shared[i] += min(n, k)
        top = shared.most_common(7)
        if not top or top[0][1] < MIN_COVER * sum(cards.values()):
            return None
        votes = Counter(self._label[i] for i, n in top if n >= top[0][1] - 4)
        arch, n = votes.most_common(1)[0]
        return arch if n >= MIN_AGREE * sum(votes.values()) else None


def pairs(format_name: str, since: str | None = None) -> tuple:
    """(event ids held here, {(a, b): [wins a, wins b, draws, total]} with a < b and no mirrors,
    {archetype: seats}). `since` = ISO date; it limits the pairs only. Empty without the file."""
    empty = set(), {}, {}
    if not os.path.exists(path()):
        return empty
    fmt = (format_name or "").lower()
    where, args = ("", []) if fmt in ("", "all") else (" WHERE format = ?", [fmt])
    con = sqlite3.connect(f"file:{path().replace(os.sep, '/')}?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT event_id, arch1, arch2, result, event_date FROM card_matches" + where, args).fetchall()
    except sqlite3.Error:
        return empty
    finally:
        con.close()
    events, out, seats = set(), {}, Counter()
    for ev, a, b, result, day in rows:
        events.add(ev)
        seats[a] += 1
        seats[b] += 1
        if a == b or (since and day < since[:10]):
            continue
        w = {"player1": 0, "player2": 1, "draw": 2}[result]
        if a > b:
            a, b, w = b, a, {0: 1, 1: 0, 2: 2}[w]
        c = out.setdefault((a, b), [0, 0, 0, 0])
        c[w] += 1
        c[3] += 1
    return events, out, dict(seats)

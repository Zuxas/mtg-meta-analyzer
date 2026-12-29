import sqlite3
from datetime import date

from analysis.card_adoption import most_played_cards


def test_most_played_counts_decks_and_drops_basics():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE events (id INTEGER PRIMARY KEY, name TEXT, format TEXT, date TEXT, event_type TEXT);
        CREATE TABLE decks (id INTEGER PRIMARY KEY, event_id INTEGER);
        CREATE TABLE cards (id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE deck_cards (deck_id INTEGER, card_id INTEGER, quantity INTEGER, is_sideboard INTEGER);
        INSERT INTO cards VALUES (1, 'Mountain'), (2, 'Lightning Bolt'), (3, 'Consign to Memory');
    """)
    today = date.today().isoformat()
    con.execute("INSERT INTO events VALUES (1, 'RCQ', 'Modern', ?, 'paper')", (today,))
    con.execute("INSERT INTO events VALUES (2, 'Old', 'Modern', '2020-01-01', 'paper')")
    con.executemany("INSERT INTO decks VALUES (?, ?)", [(1, 1), (2, 1), (3, 2)])
    con.executemany("INSERT INTO deck_cards VALUES (?, ?, ?, ?)", [
        (1, 1, 4, 0), (2, 1, 4, 0),
        (1, 2, 4, 0), (1, 2, 1, 1), (2, 2, 4, 0),      # main + side in one deck counts once
        (2, 3, 2, 1),
        (3, 3, 4, 0),                                  # old event: outside the window
    ])
    assert most_played_cards("modern", con=con) == [("Lightning Bolt", 1.0), ("Consign to Memory", 0.5)]
    assert most_played_cards("legacy", con=con) == []

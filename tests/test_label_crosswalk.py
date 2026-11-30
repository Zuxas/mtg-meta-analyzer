"""#70 part 2: the label-gap measurement is right on a hand-built case."""
import sqlite3

from analysis import label_crosswalk as X


def test_coverage_on_a_hand_built_field():
    import db.database as dbm
    from db.matches_queries import _ensure_table
    dbm.init_db()
    _ensure_table()
    con = sqlite3.connect(dbm.DB_PATH)
    eid = con.execute("INSERT INTO events (source_id, source, name, date, format) "
                      "VALUES ('e', 't', 'E', '15/09/26', 'modern')").lastrowid   # dd/mm/yy on purpose
    old = con.execute("INSERT INTO events (source_id, source, name, date, format) "
                      "VALUES ('o', 't', 'O', '2025-01-01', 'modern')").lastrowid
    decks = [("Boros Energy", 6), ("Boros Ponza", 3), ("Merfolks", 1)]            # Merfolks -> Merfolk
    i = 0
    for arch, n in decks:
        for _ in range(n):
            i += 1
            con.execute("INSERT INTO decks (event_id, source_id, player, archetype, placement, url) "
                        "VALUES (?,?,?,?,?,?)", (eid, f"d{i}", "p", arch, i, "u"))
    con.execute("INSERT INTO decks (event_id, source_id, player, archetype, placement, url) "
                "VALUES (?, 'old', 'p', 'Ancient Deck', 1, 'u')", (old,))          # before the window
    seats = [("Boros Energy", "Boros Land Destruction")] * 3 + [("Merfolk", "Boros Energy")]
    for n, (a, b) in enumerate(seats):
        con.execute("INSERT INTO matches (event_id, round, player1, player2, player1_arch, player2_arch, "
                    "winner_arch, result, format, event_date) VALUES ('m', ?, 'a', 'b', ?, ?, ?, 'player1', "
                    "'modern', '2026-09-15')", (n, a, b, a))
    con.commit()
    d, m = X.vocabularies(con, "modern", "2026-06-01")
    con.close()
    assert d == {"Boros Energy": 6, "Boros Ponza": 3, "Merfolk": 1}               # canonical, in window
    assert m == {"Boros Energy": 4, "Boros Land Destruction": 3, "Merfolk": 1}
    c = X.coverage(d, m)
    assert c["shared_labels"] == 2
    assert c["decks_covered"] == 0.7 and c["matches_covered"] == 0.625
    assert c["decks_only"] == [("Boros Ponza", 3)]
    assert c["matches_only"] == [("Boros Land Destruction", 3)]

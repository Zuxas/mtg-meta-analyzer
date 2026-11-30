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


def _seed(decks, seats, fmt="modern"):
    import db.database as dbm
    from db.matches_queries import _ensure_table
    import analysis.win_rates as wr
    dbm.init_db()
    _ensure_table()
    wr._query_cache.clear()
    con = sqlite3.connect(dbm.DB_PATH)
    eid = con.execute("INSERT INTO events (source_id, source, name, date, format, event_type) "
                      "VALUES (?, 't', 'E', '2026-09-15', ?, 'paper')", (f"e{fmt}", fmt)).lastrowid
    i = 0
    for arch, n in decks:
        for _ in range(n):
            i += 1
            con.execute("INSERT INTO decks (event_id, source_id, player, archetype, placement, url) "
                        "VALUES (?,?,?,?,?,?)", (eid, f"d{fmt}{i}", f"p{i}", arch, i, "u"))
    r = 0
    for a, b, a_wins, b_wins in seats:
        for res, count in (("player1", a_wins), ("player2", b_wins)):
            for _ in range(count):
                r += 1
                con.execute("INSERT INTO matches (event_id, round, player1, player2, player1_arch, "
                            "player2_arch, winner_arch, result, format, event_date) "
                            "VALUES ('m', ?, ?, ?, ?, ?, ?, ?, ?, '2026-09-15')",
                            (r, f"a{r}", f"b{r}", a, b, a if res == "player1" else b, res, fmt))
    con.commit()
    con.close()


def test_field_label_is_per_format():
    assert X.field_label("Instant Reanimator", "modern") == "Goryo's Vengeance"
    assert X.field_label("Instant Reanimator", "legacy") == "Instant Reanimator"
    assert X.field_label("Boros Energy", "modern") == "Boros Energy"
    assert X.field_label(None, "modern") == ""
    # every target is a fixed point, so applying the map twice changes nothing
    for fmt, pairs in X.CROSSWALK.items():
        for src, dst in pairs.items():
            assert X.field_label(dst, fmt) == dst, (src, dst)


def test_standings_merge_the_two_names_of_one_deck():
    from analysis.win_rates import get_meta_standings
    _seed([("Instant Reanimator", 6), ("Goryo's Vengeance", 2), ("Boros Energy", 4)], [])
    rows = {r["archetype"]: r["appearances"] for r in get_meta_standings("modern", top=10, min_appearances=1)}
    assert rows == {"Goryo's Vengeance": 8, "Boros Energy": 4}


def test_real_matchups_are_pooled_across_names_before_thresholds():
    from analysis.win_rates import get_real_matchup_winrates
    # 12 + 12 matches under two melee names: each alone is under min_matches=20.
    _seed([], [("W-U-B-G Goryo's", "Boros Energy", 9, 3), ("Boros Energy", "Goryo's Vengeance", 4, 8),
               ("W-U-B-G Goryo's", "Goryo's Vengeance", 5, 5)])            # becomes a mirror: dropped
    out = get_real_matchup_winrates("modern", min_matches=20, min_arch_appearances=10)
    assert list(out) == ["Boros Energy"] and list(out["Boros Energy"]) == ["Goryo's Vengeance"]
    cell = out["Boros Energy"]["Goryo's Vengeance"]
    assert (cell["wins"], cell["losses"], cell["total"]) == (7, 17, 24)   # Energy 3+4, Goryo's 9+8


def test_other_formats_are_untouched():
    from analysis.win_rates import get_meta_standings
    _seed([("Instant Reanimator", 5), ("Urzatron", 3)], [], fmt="legacy")
    rows = {r["archetype"] for r in get_meta_standings("legacy", top=10, min_appearances=1)}
    assert rows == {"Instant Reanimator", "Urzatron"}

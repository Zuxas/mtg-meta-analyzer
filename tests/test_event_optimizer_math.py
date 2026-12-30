"""#74: the Event Optimizer uses real head-to-head results, and the top-cut
record depends on how many players there are."""
import sqlite3
from datetime import datetime, timedelta

from analysis import tournament as T


def test_small_event_benchmarks_are_unchanged():
    assert [T.cut_threshold(r, p) for r, p in ((5, 32), (6, 64), (7, 128), (8, 226))] == [12, 15, 18, 21]
    assert T.cut_threshold(9) == 21                      # no player count: old rule


def test_large_events_need_one_more_win():
    # (players, rounds) -> losses you can take and still fit in a top 8
    assert T.x_loss_cutoff(300, 9, 8) == 1               # 27 players are 7-2 or better
    assert T.x_loss_cutoff(500, 9, 8) == 1
    assert T.x_loss_cutoff(800, 10, 8) == 1
    assert T.x_loss_cutoff(1200, 11, 8) == 1
    # a bigger cut is easier to make
    assert T.x_loss_cutoff(800, 10, 64) > T.x_loss_cutoff(800, 10, 8)


def _seed_matches(rows):
    import db.database as dbm
    from db.matches_queries import _ensure_table
    import analysis.win_rates as wr
    dbm.init_db()
    _ensure_table()
    wr._query_cache.clear()
    con = sqlite3.connect(dbm.DB_PATH)
    day = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")
    n = 0
    for a, b, a_wins, b_wins in rows:
        for winner, count in (("player1", a_wins), ("player2", b_wins)):
            for _ in range(count):
                n += 1
                con.execute(
                    "INSERT INTO matches (event_id, round, player1, player2, player1_arch, "
                    "player2_arch, winner_arch, result, format, event_date) "
                    "VALUES ('m', ?, ?, ?, ?, ?, ?, ?, 'modern', ?)",
                    (n, f"p{n}", f"q{n}", a, b, a if winner == "player1" else b, winner, day))
    con.commit()
    con.close()


def test_real_matchups_beat_the_strength_estimate():
    # Rock beats Scissors 70-30 and loses to Paper 30-70: one strength number
    # per deck cannot say both.
    _seed_matches([("Rock", "Scissors", 70, 30), ("Paper", "Rock", 70, 30)])
    out = T.rcq_equity("Rock", {"Scissors": 10, "Paper": 10, "Unknown Brew": 10}, "modern")
    by = {m["archetype"]: m for m in out["matchups"]}
    assert by["Scissors"]["wr_source"] == "real" and by["Scissors"]["wr_n"] == 100
    assert 0.62 < by["Scissors"]["matchup_wr"] < 0.70          # 70%, shrunk toward 50%
    assert 0.30 < by["Paper"]["matchup_wr"] < 0.38
    assert by["Unknown Brew"]["wr_source"] == "estimate" and by["Unknown Brew"]["matchup_wr"] == 0.5


def test_small_samples_are_shrunk_hard():
    _seed_matches([("Rock", "Scissors", 20, 0)])               # 20-0 is not a 100% matchup
    out = T.rcq_equity("Rock", {"Scissors": 10}, "modern")
    assert out["matchups"][0]["matchup_wr"] == 0.75


def test_all_dates_results_come_before_the_estimate():
    """A window with no matches sent every pairing to the estimate while the Prep
    Checklist showed real results for the same deck (2026-12-29)."""
    _seed_matches([("Rock", "Scissors", 70, 30)])              # played 3 days ago
    tomorrow = datetime.now() + timedelta(days=1)              # a window that holds none of them
    out = T.rcq_equity("Rock", {"Scissors": 10, "Unknown Brew": 10}, "modern", since=tomorrow)
    by = {m["archetype"]: m for m in out["matchups"]}
    assert by["Scissors"]["wr_source"] == "real_all" and by["Scissors"]["wr_n"] == 100
    assert 0.62 < by["Scissors"]["matchup_wr"] < 0.70
    assert by["Unknown Brew"]["wr_source"] == "estimate"


def test_a_thin_pair_is_real_results_not_an_estimate():
    """Seven matches between two decks: the Prep Checklist shows them ("too few"); the
    optimizer used the query's default floor of 20 and called the pair an estimate."""
    _seed_matches([("Rock", "Scissors", 2, 5), ("Rock", "Paper", 30, 30), ("Scissors", "Paper", 30, 30)])
    out = T.rcq_equity("Rock", {"Scissors": 10}, "modern")
    m = out["matchups"][0]
    assert m["wr_source"] == "real" and m["wr_n"] == 7
    assert m["matchup_wr"] == round((2 + T.REAL_PRIOR / 2) / (7 + T.REAL_PRIOR), 3)     # 0.444, not 2/7
    assert T.REAL_MIN_MATCHES == 5


def test_a_thin_window_does_not_replace_all_dates():
    """Seven matches inside the window must not stand in for the pair's full record:
    the window floor is 20, so the row falls through to all dates and says so."""
    _seed_matches([("Rock", "Scissors", 2, 5), ("Rock", "Paper", 30, 30), ("Scissors", "Paper", 30, 30)])
    out = T.rcq_equity("Rock", {"Scissors": 10}, "modern", since=datetime.now() - timedelta(days=30))
    m = out["matchups"][0]
    assert m["wr_source"] == "real_all" and m["wr_n"] == 7
    assert T.REAL_MIN_WINDOW == 20


def test_a_guide_that_is_only_a_link_is_not_sideboard_data(monkeypatch):
    """Guides on file are mostly links. Counting them as data made every row claim a
    games-2-3 estimate equal to the match number."""
    import analysis.sideboard_guides as sg

    def guides(total_in):
        return lambda *a, **k: {"my_guides": [], "opp_guides": [], "my_count": 6, "opp_count": 10,
                                "my_sb_plan": {"in": [], "out": [], "total_in": 0},
                                "opp_sb_plan": {"in": [], "out": [], "total_in": total_in}}
    _seed_matches([("Rock", "Scissors", 70, 30)])
    monkeypatch.setattr(sg, "get_matchup_guides", guides(0))
    m = T.rcq_equity("Rock", {"Scissors": 10}, "modern")["matchups"][0]
    assert m["flip"]["has_data"] is False and m["g23_wr"] == m["g1_wr"]
    assert "No card-by-card sideboard plan" in m["flip"]["verdict"]
    monkeypatch.setattr(sg, "get_matchup_guides", guides(5))
    m = T.rcq_equity("Rock", {"Scissors": 10}, "modern")["matchups"][0]
    assert m["flip"]["has_data"] is True and m["g23_wr"] < m["g1_wr"]


def test_sideboard_heavily_needs_a_clear_disadvantage():
    _seed_matches([("Rock", "Scissors", 2, 5), ("Rock", "Paper", 60, 140), ("Scissors", "Paper", 30, 30)])
    recs = " ".join(T.rcq_equity("Rock", {"Scissors": 10, "Paper": 10}, "modern")["recs"])
    assert "Sideboard heavily for Paper" in recs           # 30% of 200: clearly behind
    assert "Sideboard heavily for Scissors" not in recs    # 2-5: too few to say

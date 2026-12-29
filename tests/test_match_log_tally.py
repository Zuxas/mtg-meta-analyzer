from gui.tabs.match_log import tally


def test_tally_counts_listed_matches():
    ms = [{"result": "win"}] * 3 + [{"result": "loss"}] + [{"result": "draw"}, {"result": None}]
    assert tally(ms) == {"wins": 3, "losses": 1, "draws": 1, "total": 5, "wr": 0.75}
    assert tally([])["total"] == 0

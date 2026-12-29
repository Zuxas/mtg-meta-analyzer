"""Paper / online scope: aliases, exact types, and the app-wide default."""
import analysis.win_rates as wr


def test_event_clause_aliases_and_scope():
    wr.set_event_scope(None)
    assert wr._event_clause(None) == ("", [])
    assert wr._event_clause("mtgo_league") == (" AND e.event_type = ?", ["mtgo_league"])
    on, off = wr._event_clause("online")[0], wr._event_clause("paper")[0]
    assert "LIKE 'mtgo%'" in on and off == on.replace(" AND (", " AND NOT (", 1)
    try:
        wr.set_event_scope("paper")
        assert wr._event_clause(None)[0] == off          # nothing named -> the app scope
        assert wr._event_clause("online")[0] == on       # an explicit argument still wins
        wr.set_event_scope("bogus")
        assert wr.get_event_scope() is None
    finally:
        wr.set_event_scope(None)

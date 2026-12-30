"""Larger paper events against smaller ones (an RC is a large event)."""
from analysis.tournament import field_by_event_size


def _pairs(events):
    return [(ev, deck) for ev, decks in events.items() for deck in decks]


def test_split_reports_decks_that_differ():
    events = {f"big{i}": ["A"] * 4 + ["B"] * 2 + ["C"] * 2 for i in range(13)}       # 104 lists, A 50%
    events.update({f"small{i}": ["A", "B", "C", "C"] for i in range(25)})           # 100 lists, A 25%
    f = field_by_event_size(_pairs(events))
    assert (f["big_events"], f["big_lists"], f["small_lists"]) == (13, 104, 100)
    assert f["diffs"][0] == ("A", 50.0, 25.0)            # biggest gap first
    assert ("B", 25.0, 25.0) not in f["diffs"]           # equal share: not reported


def test_nothing_said_when_a_side_is_thin_or_equal():
    thin = {"big": ["A"] * 8, **{f"s{i}": ["A", "B"] for i in range(60)}}
    assert field_by_event_size(_pairs(thin)) == {}
    same = {f"big{i}": ["A", "B"] * 4 for i in range(13)}
    same.update({f"s{i}": ["A", "B"] * 2 for i in range(25)})
    assert field_by_event_size(_pairs(same)) == {}
    assert field_by_event_size([]) == {}


def test_larger_event_rows_field_from_big_events_only():
    from analysis.tournament import larger_event_rows
    events = {f"big{i}": ["A"] * 5 + ["B"] * 3 for i in range(13)}          # 104 lists
    events.update({f"s{i}": ["C", "C"] for i in range(50)})                 # small: ignored
    f = larger_event_rows(_pairs(events))
    assert (f["events"], f["lists"]) == (13, 104)
    assert [(r["archetype"], r["appearances"]) for r in f["rows"]] == [("A", 65), ("B", 39)]
    assert abs(sum(r["meta_share"] for r in f["rows"]) - 1.0) < 1e-9
    assert larger_event_rows(_pairs({"big": ["A"] * 8})) == {}              # too few lists

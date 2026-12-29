"""Prep screens open on a full list, not a partial ladder import."""
from gui.tabs import prep_checklist as pc


def _d(i, main):
    return {"id": i, "mainboard": {"Island": main}}


def test_selected_deck_wins_when_it_is_a_full_list(monkeypatch):
    import gui.state as st
    monkeypatch.setattr(st.UIState, "get", lambda self, key, default=None: 2)
    decks = [_d(1, 60), _d(2, 60)]
    assert pc.default_deck(decks)["id"] == 2


def test_partial_selection_falls_back_to_first_full_list(monkeypatch):
    import gui.state as st
    monkeypatch.setattr(st.UIState, "get", lambda self, key, default=None: 1)
    assert pc.default_deck([_d(1, 48), _d(2, 60)])["id"] == 2
    assert pc.default_deck([_d(1, 48)])["id"] == 1
    assert pc.default_deck([]) is None

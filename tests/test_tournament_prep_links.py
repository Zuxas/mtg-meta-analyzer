"""Tournament Prep wrapper: the checklist's "Open in Event Optimizer" hand-off."""
from types import SimpleNamespace

from gui.tabs.tournament_prep import TournamentPrepTab


class _Box:
    def __init__(self):
        self.text = None

    def setCurrentText(self, t):
        self.text = t

    setEditText = setCurrentText


def _wrapper():
    loaded, shown = [], []
    rcq = SimpleNamespace(_fmt=_Box(), _my_arch=_Box(), load_deck=loaded.append)
    w = SimpleNamespace(_rcq=rcq, _inner=SimpleNamespace(setCurrentWidget=shown.append))
    return w, loaded, shown


def test_no_saved_deck_sets_format_and_archetype_only():
    w, loaded, shown = _wrapper()
    TournamentPrepTab._open_optimizer(w, {"id": None, "archetype": "Mono Green Landfall", "format": "standard"})
    assert (w._rcq._fmt.text, w._rcq._my_arch.text) == ("standard", "Mono Green Landfall")
    assert loaded == [] and shown == [w._rcq]


def test_saved_deck_goes_through_load_deck():
    w, loaded, shown = _wrapper()
    deck = {"id": 7, "archetype": "Esper Blink", "format": "modern"}
    TournamentPrepTab._open_optimizer(w, deck)
    assert loaded == [deck] and w._rcq._fmt.text is None and shown == [w._rcq]

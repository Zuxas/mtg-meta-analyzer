"""Import and Edit in My Decks must refuse to write something broken (no database is touched here)."""
import json
import types

import pytest


@pytest.fixture
def rig(monkeypatch, tmp_path):
    import PyQt6.QtWidgets as QW
    import db.saved_decks as SD
    from gui.tabs import my_decks as MD
    saved, plans, warned = [], [], []
    monkeypatch.setattr(SD, "save_deck", lambda **k: saved.append(k) or 7)
    monkeypatch.setattr(SD, "save_sb_plan", lambda **k: plans.append(k))
    monkeypatch.setattr(SD, "get_decks", lambda *a: [{"name": "Old", "mainboard": {"A": 4}, "sideboard": {}}])
    monkeypatch.setattr(MD, "QMessageBox", types.SimpleNamespace(warning=lambda *a: warned.append(a[1])))
    monkeypatch.setattr(MD, "toast_info", lambda *a: None)
    f = tmp_path / "d.json"
    monkeypatch.setattr(QW.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(f), "")))
    tab = types.SimpleNamespace(_load_decks=lambda: None)

    def run(data):
        f.write_text(json.dumps(data), encoding="utf-8")
        MD.MyDecksTab._import_json(tab)
    return run, saved, plans, warned


def test_import_without_a_list_writes_nothing(rig):
    run, saved, plans, warned = rig
    run({"name": "x", "sb_plans": [{"opponent": "Y"}]})
    run([1, 2])
    assert saved == [] and plans == [] and warned == ["Import Error"] * 2


def test_import_of_a_deck_already_saved_writes_nothing(rig):
    run, saved, plans, warned = rig
    run({"name": "Old", "mainboard": {"A": 4}, "sideboard": {}})
    assert saved == [] and warned == ["Already saved"]


def test_import_skips_plans_with_no_opponent(rig):
    run, saved, plans, warned = rig
    run({"name": "New", "mainboard": {"A": 4}, "sideboard": None,
         "sb_plans": [{"opponent": " "}, {"opponent": " Boros Energy ", "play_in": ["B"]}, "junk"]})
    assert len(saved) == 1 and saved[0]["sideboard"] == {} and warned == []
    assert [p["opponent_archetype"] for p in plans] == ["Boros Energy"]

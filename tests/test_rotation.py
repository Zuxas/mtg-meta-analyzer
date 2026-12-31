"""What a Standard list loses at rotation (a tiny fake pool: the real file is not read)."""
from datetime import date

import pytest

from analysis import rotation as R


@pytest.fixture(autouse=True)
def pool(monkeypatch):
    monkeypatch.setattr(R, "_pool", lambda: frozenset({"Stock Up", "Hallowed Fountain", "Fire", "Fire // Ice"}))


def test_what_rotates():
    assert R.rotates("Floodfarm Verge") and not R.rotates("Stock Up")
    assert not R.rotates("Island")                        # basics never rotate
    assert not R.rotates("Fire // Ice") and not R.rotates("Fire")


def test_deck_loss_and_line():
    main, side = {"Stock Up": 4, "Floodfarm Verge": 4, "Get Lost": 1, "Island": 10}, {"No More Lies": 2}
    d = R.deck_loss(main, side)
    assert d["main"] == [("Floodfarm Verge", 4), ("Get Lost", 1)] and d["main_copies"] == 5 and d["side_copies"] == 2
    day = date(2026, 12, 31)
    assert R.loss_line(main, side, "standard", day) == "After the Jan 29 rotation: loses 5 main / 2 sideboard cards"
    assert R.loss_line({"Stock Up": 4}, {}, "Standard", day) == "After the Jan 29 rotation: loses nothing"
    assert "4 Floodfarm Verge" in R.loss_tooltip(main, side)


def test_only_standard_and_only_before_the_date():
    main = {"Floodfarm Verge": 4}
    assert R.loss_line(main, {}, "modern", date(2026, 12, 31)) == ""
    assert R.loss_line(main, {}, "standard", date(2027, 1, 29)) == ""


def test_no_pool_file_means_no_claim(monkeypatch):
    monkeypatch.setattr(R, "_pool", lambda: frozenset())
    assert not R.rotates("Floodfarm Verge") and R.loss_line({"Floodfarm Verge": 4}, {}, "standard", date(2026, 12, 31)) == ""


def test_staying_sets_picks_core_and_expansion_from_the_right_years():
    from scripts.build_rotation_pool import staying_sets
    sets = [{"code": "fdn", "set_type": "core", "released_at": "2024-11-15"},
            {"code": "dsk", "set_type": "expansion", "released_at": "2024-09-27"},
            {"code": "tdm", "set_type": "expansion", "released_at": "2025-04-11"},
            {"code": "om1", "set_type": "expansion", "released_at": "2025-09-23", "digital": True},
            {"code": "tdc", "set_type": "commander", "released_at": "2025-04-11"},
            {"code": "nau", "set_type": "expansion", "released_at": "2027-02-05"}]
    assert staying_sets(sets) == ["fdn", "tdm"]


def test_hashed_names_stay(monkeypatch):
    from analysis import rotation
    monkeypatch.setattr(rotation, "_pool", lambda: frozenset({"Shock", rotation.name_key("Hidden Card")}))
    assert not rotation.rotates("Hidden Card") and not rotation.rotates("Shock")
    assert rotation.rotates("Other Card")

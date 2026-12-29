"""Pioneer archetype consolidation (#95, Claude+Tom reviewed 2026-12-28).

Pins the agreed read-time alias merges in analysis/archetypes.py:
each new key resolves to its canonical, the mapping is idempotent, and no
alias cycles are introduced. Rejected/pending-audit merges (blanket
Greasefang->Abzan, Grixis->Izzet Phoenix, Bloodletter->Waste Not, generic
Jund->Sacrifice) are asserted to NOT fire, so a future over-eager edit trips
this test.
"""
import pytest
from analysis.archetypes import normalize, ALIASES

AGREED = {
    "Enigmatic Incarnatio...": "Enigmatic Incarnation",
    "Lotus Field Combo": "Lotus Combo",
    "Amalia Combo": "Amalia Life",
    "Izzet Phoenix": "Arclight Phoenix",
    "Izzet Arclight": "Arclight Phoenix",
    "The Rock": "Golgari Midrange",
    "The Rock (Golgari Control)": "Golgari Midrange",
    "Jund Sac": "Jund Sacrifice",
    "Devotion To Green": "Mono Green Devotion",
    "Green Devotion": "Mono Green Devotion",
    "Mono W Humans": "Mono White Humans",
    "Rainbow Humans": "5C Humans",
    "Lumra Scapeshift": "Lumra Scapeshift",
    "Lumra's Scapeshift": "Lumra Scapeshift",
}

# Merges Tom rejected / held — must NOT collapse into the listed canonical.
REJECTED = {
    "Greasefang Parhelion": "Abzan Greasefang",   # blanket color-fold rejected
    "Mardu Greasefang": "Abzan Greasefang",        # distinct build
    "Grixis Arclight": "Arclight Phoenix",         # real black component
    "Bloodletter Slasher Black Control": "Mono Black Waste Not",
    "Jund": "Jund Sacrifice",                      # color != strategy
}


@pytest.mark.parametrize("raw,canon", AGREED.items())
def test_agreed_merges(raw, canon):
    assert normalize(raw) == canon


@pytest.mark.parametrize("raw,canon", AGREED.items())
def test_idempotent(raw, canon):
    assert normalize(normalize(raw)) == normalize(raw)


@pytest.mark.parametrize("canon", set(AGREED.values()))
def test_no_alias_cycles(canon):
    # a canonical target must not itself be an alias pointing elsewhere
    assert ALIASES.get(canon.lower(), canon) == canon


@pytest.mark.parametrize("raw,wrong", REJECTED.items())
def test_rejected_merges_do_not_fire(raw, wrong):
    assert normalize(raw) != wrong

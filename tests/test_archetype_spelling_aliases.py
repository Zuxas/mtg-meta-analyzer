"""Spelling variants of one deck read as one deck (2026-09-28 merge)."""
import pytest

from analysis.archetypes import ALIASES, normalize


@pytest.mark.parametrize("raw,canon", [
    ("Merfolks", "Merfolk"), ("Death & Taxes", "Death And Taxes"), ("Urza Tron", "Urzatron"),
    ("Mono U Delver", "Mono Blue Delver"), ("Esper Goryos", "Esper Goryo"),
    ("Weenie White", "White Weenie"), ("4C Control", "Four-Color Control"),
])
def test_spelling_variants_merge(raw, canon):
    assert normalize(raw) == canon


def test_alias_targets_are_canonical():
    for target in set(ALIASES.values()):
        assert normalize(target) == target, target


@pytest.mark.parametrize("name", ["Izzet Lessons", "Boros Energy", "Boros Aggro",
                                  "Mono Black Aggro", "Mono Black Midrange"])
def test_borderline_and_distinct_decks_stay_apart(name):
    assert normalize(name) == name


@pytest.mark.parametrize("raw,canon", [
    ("Mono-u Fae", "Mono Blue Faeries"), ("Mono U Fae", "Mono Blue Faeries"),
    ("Mono Blue Fae", "Mono Blue Faeries"), ("WW Heroics", "Mono White Heroic"),
    ("Ww Heroics", "Mono White Heroic"), ("Mono-w Heroic", "Mono White Heroic"),
])
def test_pauper_spellings_2026_09_29(raw, canon):
    assert normalize(raw) == canon


@pytest.mark.parametrize("name", ["Esper Affinity", "Faeries", "Heroic"])
def test_distinct_or_ambiguous_names_stay_apart_2026_09_29(name):
    # Esper Affinity is a different deck from Grixis Affinity (cosine 0.45);
    # bare Faeries / Heroic mean different decks in different formats.
    assert normalize(name) == name


@pytest.mark.parametrize("raw,canon", [
    # 2026-12-29: 530 Standard decks sat under the singular; mainboard cosine with
    # the plural is 0.97, so it is one deck (it was listed as borderline before).
    ("Izzet Lesson", "Izzet Lessons"), ("Rubystorm", "Ruby Storm"), ("Hammertime", "Hammer Time"),
    ("White Weenies", "White Weenie"), ("Omnitell", "Omni-Tell"), ("Eldrazi-Tron", "Eldrazi Tron"),
    ("Jund Wildfires", "Jund Wildfire"), ("Rakdos Vampire", "Rakdos Vampires"),
])
def test_spelling_variants_2026_12_29(raw, canon):
    assert normalize(raw) == canon


@pytest.mark.parametrize("name", ["Izzet Elemental", "Deaths Shadow", "Dimir Ninja", "8+ Racks"])
def test_low_overlap_lookalikes_stay_apart_2026_12_29(name):
    # same letters as another label, but mainboard cosine < 0.80 in a shared format
    assert normalize(name) == name

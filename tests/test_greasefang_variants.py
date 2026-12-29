"""Pioneer Greasefang color variants stay distinct (phase 2).

Tom's phase-2 review + a mainboard color scan showed the 1086 generic
"Greasefang Parhelion" decks are majority Orzhov (561) not Abzan (473), so the
old esper/orzhov->Abzan aliases were removed and the decks relabeled by color.
This guards against anyone re-adding a blanket color fold.
"""
import pytest
from analysis.archetypes import normalize

VARIANTS = ["Abzan Greasefang", "Orzhov Greasefang", "Esper Greasefang", "Mardu Greasefang"]


@pytest.mark.parametrize("label", VARIANTS)
def test_variant_not_folded(label):
    # each color variant must normalize to itself, not collapse into Abzan
    assert normalize(label) == label


def test_orzhov_and_esper_are_not_abzan():
    assert normalize("Orzhov Greasefang") != "Abzan Greasefang"
    assert normalize("Esper Greasefang") != "Abzan Greasefang"

"""En paragraf med bokstav, "2 a §", är en annan paragraf än "2 §"."""

from __future__ import annotations

import pytest

from utils.lagrum import (
    STATUS_OKAND_PARAGRAF,
    STATUS_VERIFIERAD,
    extrahera_lagrum,
    lagen_nu_url,
    lagrum_register,
    validera_lagrum,
)
from utils.lagtext import hamta_paragraftext, ladda_lagtext
from utils.lagtext_extrahering import dela_nyckel, omfattar
from utils.quiz import Lagrumsjakt, ratta_lagrumsjakt


@pytest.mark.parametrize(
    ("text", "nyckel", "beteckning"),
    [
        ("6 kap. 2 a § FB", "6:2a", "6 kap. 2 a § FB"),
        ("6 kap. 2a § FB", "6:2a", "6 kap. 2 a § FB"),
        ("LAS 5 a §", "5a", "5 a § LAS"),
        ("28 till 30 §§ AvtL", "28", "28 § AvtL"),
        ("36 § AvtL", "36", "36 § AvtL"),
    ],
)
def test_bokstaven_foljer_med(text: str, nyckel: str, beteckning: str):
    (ref,) = extrahera_lagrum(text)
    assert (ref.nyckel, ref.beteckning) == (nyckel, beteckning)


@pytest.mark.parametrize("ref", ["32 a § AvtL", "4 kap. 3 a § JB", "5 z § LAS"])
def test_pahittad_bokstav_stoppas(ref: str):
    assert validera_lagrum(ref) == STATUS_OKAND_PARAGRAF
    assert hamta_paragraftext(ref) is None


@pytest.mark.parametrize("ref", ["6 kap. 2 a § FB", "5 a § LAS", "4 kap. 19 d § JB"])
def test_riktig_bokstavsparagraf_har_egen_text(ref: str):
    assert validera_lagrum(ref) == STATUS_VERIFIERAD
    text = hamta_paragraftext(ref)
    bokstav = extrahera_lagrum(ref)[0].bokstav
    assert text and text != hamta_paragraftext(ref.replace(f" {bokstav} §", " §"))


def test_lanken_gar_till_bokstavsparagrafen():
    assert lagen_nu_url("6 kap. 2 a § FB") == "https://lagen.nu/1949:381#K6P2a"


def test_registret_och_lagtexten_har_samma_bokstavsparagrafer():
    for forkortning, lag in lagrum_register().items():
        lagrade = ladda_lagtext()[forkortning].paragrafer
        assert lag.bokstavsparagrafer == {n for n in lagrade if dela_nyckel(n)[2]}


def test_grundparagrafen_racker_inte_i_lagrumsjakten():
    jakt = Lagrumsjakt("x", "x", ("6 kap. 2 a § FB",), "x")
    assert not ratta_lagrumsjakt(jakt, "6 kap. 2 § FB").korrekt
    assert ratta_lagrumsjakt(jakt, "6 kap. 2 a § FB").korrekt


@pytest.mark.parametrize(
    ("omfattning", "svar"),
    [
        ("ändr. 6 kap 2 §", False),
        ("ändr. 6 kap 2 a §", True),
        ("ändr. 6 kap 2 b §", False),
        ("ny 6 kap 2 a-2 c §§", True),
    ],
)
def test_andringsregistret_skiljer_pa_bokstaver(omfattning: str, svar: bool):
    assert omfattar(omfattning, "6:2a") is svar

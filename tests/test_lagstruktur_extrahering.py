"""Tester för strukturparsern (utils.lagstruktur_extrahering).

Fixturerna är sparad HTML från Riksdagens öppna data, en per källform:
KKöpL har både kapitelrubriker och momentrubriker, AvtL har bara kapitelrubriker
(med löpande paragrafnumrering), PreskL har bara momentrubriker. Parsern
får aldrig anta en form; den läser de nivåer som finns.

Testerna går aldrig mot nätet. Källan ändras när lagarna ändras, och ett
test som beror på det är inte ett test utan en väderleksrapport.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from utils.lagstruktur_extrahering import (
    extrahera_struktur,
    gallande_dokument,
    paragrafnyckel,
    rensa_html,
)

FIXTURER = Path(__file__).parent / "fixtures"


def _las(namn: str) -> str:
    return (FIXTURER / namn).read_text(encoding="utf-8")


# kapitelindelad-flaggan speglar lagrumsregistret: KKöpL är kapitelindelad,
# AvtL och PreskL har löpande paragrafnumrering.
@pytest.fixture(scope="module")
def kkopl():
    return extrahera_struktur(_las("kkopl-2022-260.html"), kapitelindelad=True)


@pytest.fixture(scope="module")
def avtl():
    return extrahera_struktur(_las("avtl-1915-218.html"), kapitelindelad=False)


@pytest.fixture(scope="module")
def preskl():
    return extrahera_struktur(_las("preskl-1981-130.html"), kapitelindelad=False)


def test_rensa_html_tar_bort_taggar_och_normaliserar():
    assert rensa_html("<em>3 kap.</em>  Om\n fullmakt") == "3 kap. Om fullmakt"


def test_paragrafnyckel_kapitelindelad():
    assert paragrafnyckel("K3P2") == "3:2"


def test_paragrafnyckel_oindelad():
    assert paragrafnyckel("P12") == "12"


def test_paragrafnyckel_avvisar_bokstavsparagraf():
    """Lagavsnitten refererar bara hela paragrafnummer, aldrig "1 a §"."""
    assert paragrafnyckel("K4P1a") is None


def test_paragrafnyckel_slapper_kapitlet_for_lopande_numrering():
    """Källan märker AvtL:s paragrafer K2P10 fast numreringen löper 1-41.

    Registret säger kapitelindelad: false och korpusen nycklar dem platt.
    Läser vi kapitlet ur ankaret ändå går strukturen inte att foga ihop med
    dem, och varje AvtL-avsnitt skulle se överskjutande ut i kontrollen.
    """
    assert paragrafnyckel("K2P10", kapitelindelad=False) == "10"
    assert paragrafnyckel("K2P10", kapitelindelad=True) == "2:10"


def test_kkopl_ger_bade_kapitel_och_moment(kkopl):
    kapitel, moment = kkopl
    assert kapitel, "KKöpL ska ge kapitel"
    assert moment, "KKöpL ska ge moment"


def test_kkopl_kapitelrubrik_ar_uppdelad_i_nummer_och_text(kkopl):
    kapitel, _ = kkopl
    tredje = next(k for k in kapitel if k["nummer"] == "3")
    assert tredje["rubrik"] == "Näringsidkarens dröjsmål"


def test_kkopl_moment_arver_sitt_kapitel(kkopl):
    _, moment = kkopl
    pafoljder = next(m for m in moment if m["rubrik"] == "Påföljder vid dröjsmål")
    assert pafoljder["kapitel"] == "3"
    assert all(p.startswith("3:") for p in pafoljder["paragrafer"])


def test_kkopl_kapitel_bar_sina_paragrafer_i_ordning(kkopl):
    kapitel, _ = kkopl
    forsta = next(k for k in kapitel if k["nummer"] == "1")
    assert forsta["paragrafer"][:3] == ["1:1", "1:2", "1:3"]


def test_avtl_ger_kapitel_utan_moment(avtl):
    kapitel, moment = avtl
    assert [k["rubrik"] for k in kapitel] == [
        "Om slutande av avtal",
        "Om fullmakt",
        "Om rättshandlingars ogiltighet",
        "Allmänna bestämmelser",
    ]
    assert moment == []


def test_avtl_har_platta_paragrafnycklar(avtl):
    """AvtL har kapitelrubriker men löpande numrering: "10", inte "2:10"."""
    kapitel, _ = avtl
    fullmakt = next(k for k in kapitel if k["rubrik"] == "Om fullmakt")
    assert "10" in fullmakt["paragrafer"]
    assert not any(":" in p for p in fullmakt["paragrafer"])


def test_avtl_grupperar_fortfarande_under_sina_kapitel(avtl):
    """Platta nycklar får inte kosta kapitelindelningen i kartan."""
    kapitel, _ = avtl
    fullmakt = next(k for k in kapitel if k["rubrik"] == "Om fullmakt")
    assert fullmakt["nummer"] == "2"
    assert fullmakt["paragrafer"][0] == "10"


def test_preskl_ger_moment_utan_kapitel(preskl):
    kapitel, moment = preskl
    assert kapitel == []
    assert "Preskriptionstid" in [m["rubrik"] for m in moment]
    assert all(m["kapitel"] is None for m in moment)


def test_innehallsforteckning_blir_inte_ett_kapitel(kkopl):
    """h3-bruset "Innehåll:" och "Övergångsbestämmelser" ska filtreras bort."""
    kapitel, _ = kkopl
    rubriker = [k["rubrik"] for k in kapitel]
    assert "Innehåll:" not in rubriker
    assert "Övergångsbestämmelser" not in rubriker


def test_rubriker_utan_paragrafer_utelamnas(preskl):
    """En rubrik som inte äger någon paragraf är en mellanrubrik, inte ett moment."""
    _, moment = preskl
    assert all(m["paragrafer"] for m in moment)


def test_paragrafer_forekommer_bara_en_gang_per_rubrik(kkopl):
    kapitel, moment = kkopl
    for post in [*kapitel, *moment]:
        assert len(post["paragrafer"]) == len(set(post["paragrafer"]))


# --- Bara den gällande versionen --------------------------------------------

IDAG = date(2026, 12, 25)


def _del(kapitel: int, rubrik: str) -> str:
    return (
        f'<h3 name="K{kapitel}">{kapitel} kap. {rubrik}</h3>'
        f'<a class="paragraf" name="K{kapitel}P1"><b>1 §</b></a> Text.'
    )


def _rubriker(html: str, idag: date = IDAG) -> list[str]:
    kapitel, _moment = extrahera_struktur(
        gallande_dokument(html, idag), kapitelindelad=True
    )
    return [k["rubrik"] for k in kapitel]


def test_omtryckt_lag_lases_bara_i_den_gallande_versionen():
    """Regeringsformen låg två gånger i samma dokument i december 2026."""
    html = (
        _del(1, "Gammal") + "/Omtryck träder i kraft I:2027-01-01/" + _del(1, "Ny")
    )
    assert _rubriker(html) == ["Gammal"]
    assert _rubriker(html, date(2027, 1, 1)) == ["Ny"]


@pytest.mark.parametrize("ord_", ["Kapitlet", "Kaptlet"])
def test_kapitel_som_inte_tratt_i_kraft_faller_bort(ord_: str):
    html = (
        _del(1, "Ett")
        + f"/{ord_} träder i kraft I:2027-07-01/"
        + _del(2, "Kommande")
        + _del(3, "Tre")
    )
    assert _rubriker(html) == ["Ett", "Tre"]
    assert _rubriker(html, date(2027, 7, 1)) == ["Ett", "Kommande", "Tre"]


def test_kapitel_som_upphort_faller_bort():
    html = _del(1, "Ett") + "/Kapitlet upphör att gälla U:2026-01-01/" + _del(2, "Två")
    assert _rubriker(html) == ["Ett"]
    assert _rubriker(html, date(2025, 12, 31)) == ["Ett", "Två"]


def test_markning_utan_datum_galler_inte_an():
    html = (
        _del(1, "Ett")
        + "/Kapitlet träder i kraft I:den dag som regeringen bestämmer/"
        + _del(2, "Kommande")
    )
    assert _rubriker(html) == ["Ett"]


def test_kommande_rubrik_faller_bort_men_paragraferna_blir_kvar():
    html = (
        "/Rubriken upphör att gälla U:2027-01-01/<h4>Gammal rubrik</h4>"
        "/Rubriken träder i kraft I:2027-01-01/<h4>Ny rubrik</h4>"
        '<a class="paragraf" name="K1P1"><b>1 §</b></a> Text.'
    )
    fore = gallande_dokument(html, IDAG)
    assert "Gammal rubrik" in fore and "Ny rubrik" not in fore
    assert "K1P1" in fore
    efter = gallande_dokument(html, date(2027, 1, 1))
    assert "Ny rubrik" in efter and "Gammal rubrik" not in efter

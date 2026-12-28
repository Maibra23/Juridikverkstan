"""Tester för läsningen av lagtext ur lagen.nu:s och Riksdagens HTML.

Utdragen är nedkortade efter källornas verkliga sidor i december 2026. De
fall som testas är sådana som har gett fel lagtext i korpusen: försvunna
listnummer, rubriker som klistrats på paragrafen före, upphävda paragrafer
sparade som lagtext och en kommande lydelse som tagits för gällande.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROT / "scripts"))

import hamta_lagtext as hamtare  # noqa: E402

from utils.lagtext_extrahering import (  # noqa: E402
    andrade_paragrafen,
    las_andringar,
    las_lagen_nu,
    las_riksdagen,
    las_versioner,
    omfattar,
    samma_lydelse,
    senast_andrad_genom,
)

IDAG = date(2026, 12, 25)


def _ln(nr: str, kropp: str, klass: str = "paragraf") -> str:
    return (
        f'<section class="{klass}" data-rail="x"><div class="paragraf-gutter">'
        f'<span class="n">{nr} §</span><a class="pilcrow" href="#x">¶</a></div>'
        f'<div class="paragraf-body">{kropp}</div></section>'
    )


def _kap(nr: int) -> str:
    return f'<section class="kapitel"><h2 id="K{nr}" class="kaprubrik">{nr} kap.</h2>'


# --- lagen.nu ---------------------------------------------------------------


def test_lagen_nu_behaller_stycken_och_listnummer():
    html = _kap(3) + _ln(
        "7",
        '<p id="a">Vid bedömningen ska beaktas om</p><ol class="punkter">'
        '<li id="b"><span class="num">1.</span>gärningen är\n allvarlig, eller</li>'
        '<li><span class="num">2.</span>den är <a href="/x">farlig</a>.</li></ol>'
        '<p>Andra stycket. <a href="#L">Lag (2026:1318).</a></p>',
    )
    version = las_lagen_nu(html, kapitelindelad=True, idag=IDAG)
    assert version.gallande == {
        "3:7": "Vid bedömningen ska beaktas om\n1. gärningen är allvarlig, eller\n"
        "2. den är farlig.\n\nAndra stycket. Lag (2026:1318)."
    }


def test_avstavning_lagas_men_inte_forkortade_sammansattningar():
    html = _ln("5", "<p>ränte- eller miss- förhållande, vil- ken post- och</p>")
    version = las_lagen_nu(html, kapitelindelad=False, idag=IDAG)
    assert version.gallande == {"5": "ränte- eller missförhållande, vilken post- och"}


def test_paragrafer_fore_forsta_kapitelrubriken_hor_till_kapitel_ett():
    """Grundlagarnas första kapitel har ingen kapitelrubrik hos lagen.nu."""
    html = "<p>1 kap.</p>" + _ln("1", "<p>Ett.</p>") + _kap(2) + _ln("1", "<p>Två.</p>")
    version = las_lagen_nu(html, kapitelindelad=True, idag=IDAG)
    assert version.gallande == {"1:1": "Ett.", "2:1": "Två."}


def test_lopande_numrering_far_inget_kapitel():
    """AvtL har kapitel, men 36 § heter 36 § oavsett kapitel."""
    html = _kap(3) + _ln("36", "<p>Avtalsvillkor får jämkas.</p>")
    version = las_lagen_nu(html, kapitelindelad=False, idag=IDAG)
    assert list(version.gallande) == ["36"]


def test_text_utanfor_paragrafen_foljer_aldrig_med():
    """lagen.nu:s kommentarer är upphovsrättsligt skyddade."""
    html = (
        _ln("1", "<p>Lagtext.</p>")
        + "<aside><p>Kommentar av en namngiven författare.</p></aside>"
        + '<section class="andringar" id="L">'
        + _ln("1", "<p>Övergångsbestämmelse.</p>")
    )
    version = las_lagen_nu(html, kapitelindelad=False, idag=IDAG)
    assert version.gallande == {"1": "Lagtext."}


def _tva_lydelser(datum: str) -> str:
    return _ln(
        "3",
        f'<p class="temporal-status">/Upphör att gälla: {datum}/</p><p>Gammal.</p>',
    ) + _ln(
        "3",
        f'<p class="temporal-status">/Träder i kraft: {datum}/</p><p>Ny.</p>',
        klass="paragraf temporal-pending",
    )


def test_kommande_lydelse_ar_inte_gallande():
    version = las_lagen_nu(
        _tva_lydelser("2027-01-01"), kapitelindelad=False, idag=IDAG
    )
    assert version.gallande == {"3": "Gammal."}
    assert version.kommande == {"3": ("2027-01-01", "Ny.")}


def test_lydelsen_byts_pa_ikrafttradandedagen():
    html = _tva_lydelser("2026-12-25")
    assert las_lagen_nu(html, kapitelindelad=False, idag=IDAG).gallande == {"3": "Ny."}
    dagen_fore = las_lagen_nu(html, kapitelindelad=False, idag=date(2026, 12, 24))
    assert dagen_fore.gallande == {"3": "Gammal."}


def test_andring_utan_datum_har_inte_tratt_i_kraft():
    html = _tva_lydelser("den dag som regeringen bestämmer")
    version = las_lagen_nu(html, kapitelindelad=False, idag=IDAG)
    assert version.gallande == {"3": "Gammal."}
    assert version.kommande == {"3": (None, "Ny.")}


def test_upphavd_paragraf_ar_ingen_lagtext():
    html = _kap(3) + _ln("4", "<p>Har upphört att gälla genom lag (1974:596).</p>")
    assert las_lagen_nu(html, kapitelindelad=True, idag=IDAG).gallande == {}


# --- Riksdagen --------------------------------------------------------------


def _rd(nr: int, text: str) -> str:
    return f'<a class="paragraf" name="P{nr}"><b>{nr} §</b></a>   {text}'


def test_riksdagen_slapper_rubriken_till_nasta_paragraf():
    html = (
        _rd(1, 'Första. <i>Lag (2020:1)</i>.<p></p><h4 name="r">Fel i varan</h4>')
        + _rd(2, "Andra. <i>Lag (2020:1)</i>.<p></p>Köparens medverkan m. m.<p></p>")
        + _rd(3, "Tredje.<p></p>2022:976<br />1. Denna lag träder i kraft.")
    )
    version = las_riksdagen(html, kapitelindelad=False, idag=IDAG)
    assert version.gallande == {
        "1": "Första. Lag (2020:1).",
        "2": "Andra. Lag (2020:1).",
        "3": "Tredje.",
    }


def test_riksdagen_behaller_stycke_som_ar_felmarkt_som_rubrik():
    """39 § LAS: andra stycket är märkt <h4> hos Riksdagen."""
    html = _rd(39, "Ett.<p></p><h4>Skadeståndet bestäms till</h4><p></p>16 löner.")
    version = las_riksdagen(html, kapitelindelad=False, idag=IDAG)
    assert version.gallande == {"39": "Ett.\n\nSkadeståndet bestäms till\n\n16 löner."}


# --- Jämförelse och historik ------------------------------------------------


def test_formatering_ar_ingen_andring_men_ett_ord_ar_det():
    assert samma_lydelse("a) om x, 1. y", "om x,\ny")
    assert not samma_lydelse("lägst sex månader", "lägst ett år")


def test_senaste_andringsnoten_vinner():
    assert senast_andrad_genom("X. Lag (2010:1). Y. Lag (2026:1318).") == "2026:1318"
    assert senast_andrad_genom("Enligt lagen (1994:1009) gäller") is None


@pytest.mark.parametrize(
    ("omfattning", "nyckel", "svar"),
    [
        ("ändr. 4 kap 1 a, 10 §§", "4:10", True),
        ("ändr. 4 kap 1 a, 10 §§", "4:1", False),
        ("ändr. 2 kap 5 §, 33 kap 7 §", "2:7", False),
        ("ändr. 2 kap 5 §, 33 kap 7 §", "33:7", True),
        ("ändr. 3 kap. 5-9 §§", "3:7", True),
        ("ändr. 36 §", "36", True),
    ],
)
def test_omfattning(omfattning, nyckel, svar):
    assert omfattar(omfattning, nyckel) is svar


LAG = {
    "forkortning": "X",
    "sfs": "2000:1",
    "kapitelindelad": False,
    "lagen_nu_bas_url": "https://lagen.nu/2000:1",
}


def _sida(register: str) -> str:
    return (
        '<option value="2010:5">SFS 2010:5</option>'
        '<option value="2020:9">SFS 2020:9</option>'
        f'<section class="andringar" id="L"><h2>Ändringar</h2>{register}</section>'
    )


def _post(sfs: str, omfattning: str, datum: str) -> str:
    return (
        f'<div class="andring" id="L{sfs}"><h2>Ändring, SFS {sfs}</h2><dl>'
        f"<dt>Omfattning</dt><dd>{omfattning}</dd>"
        f"<dt>Ikraftträder</dt><dd>{datum}</dd></dl></div>"
    )


def test_andringsregister_och_versioner_lases():
    sida = _sida(_post("2020:9", "ändr. 3 §", "2021-01-01"))
    assert las_andringar(sida)["2020:9"].i_kraft == "2021-01-01"
    assert las_versioner(sida) == ("2020:9", "2010:5")


def test_tidigare_lydelse_lases_ur_narmast_aldre_version():
    sida = _sida(_post("2020:9", "ändr. 3 §", "2021-01-01"))
    hamtade: list[str] = []

    def las(version: str) -> str:
        hamtade.append(version)
        return _ln("3", "<p>Sex månader. Lag (2010:5).</p>")

    ut = hamtare.tidigare_lydelser(LAG, {"3": "Ett år. Lag (2020:9)."}, sida, las)
    assert hamtade == ["2010:5"]
    assert ut == {
        "3": {
            "text": "Sex månader. Lag (2010:5).",
            "andrad_genom": "2020:9",
            "gallde_fore": "2021-01-01",
            "kalla": "https://lagen.nu/2000:1/konsolidering/2010:5",
        }
    }


def test_tidigare_lydelse_utelamnas_nar_en_andring_ligger_emellan():
    """Då är den äldre versionen inte den lydelse som gällde närmast före."""
    sida = _sida(
        _post("2020:9", "ändr. 3 §", "2021-01-01")
        + _post("2015:7", "ändr. 3 §", "2016-01-01")
    )
    ut = hamtare.tidigare_lydelser(
        LAG,
        {"3": "Ett år. Lag (2020:9)."},
        sida,
        lambda _v: _ln("3", "<p>Sex månader. Lag (2010:5).</p>"),
    )
    assert ut == {}


def test_oforandrad_paragraf_behaller_sin_historik_utan_hamtning():
    kand = {"text": "Gammal.", "andrad_genom": "2020:9", "gallde_fore": "", "kalla": ""}
    lagrad = {
        "kalla": "https://x",
        "paragrafer": {"3": "Ny. Lag (2020:9)."},
        "tidigare": {"3": kand},
    }

    def las(_version: str) -> str:
        raise AssertionError("ingen äldre version ska hämtas")

    sida = _sida(_post("2020:9", "ändr. 3 §", "2021-01-01"))
    ut = hamtare.uppdatera_tidigare(
        LAG, lagrad["paragrafer"], sida, "lagen.nu", lagrad, las
    )
    assert ut == {"3": kand}


def test_riksdagen_som_kalla_sparar_den_egna_texten_som_tidigare():
    lagrad = {
        "kalla": "https://x",
        "paragrafer": {"3": "Sex månader. Lag (2010:5)."},
        "tidigare": {},
    }
    ut = hamtare.uppdatera_tidigare(
        LAG, {"3": "Ett år. Lag (2020:9)."}, "", "riksdagen", lagrad, lambda v: v
    )
    assert ut["3"]["text"] == "Sex månader. Lag (2010:5)."
    assert ut["3"]["gallde_fore"] == ""


# --- Hämtaren ---------------------------------------------------------------


@pytest.fixture
def lagmapp(tmp_path, monkeypatch):
    monkeypatch.setattr(hamtare, "LAGTEXT_DIR", tmp_path)
    monkeypatch.setattr(hamtare, "PAUS_SEKUNDER", 0)
    return tmp_path


LAG_HEL = LAG | {
    "namn": "Testlag",
    "lagavsnitt": [{"paragraf_fran": 1, "paragraf_till": 4}],
}


# Registertexterna följer lagen.nu:s ändringsregister, nedkortade.
RF_2010 = (
    "upph. 2, 3, 8, 9, 10, 11 kap., 12 kap. 8 §; nuvarande 12, 13 kap. betecknas "
    "13, 15 kap.; ändr. 1 kap. 2, 4, 5, 7, 9 §§; nya 1 kap. 10 §, "
    "nya kap. 2, 3, 8, 9, 10, 11, 12, 14"
)
TF_2018 = (
    "nuvarande 2 kap. 4 § betecknas 2 kap. 8 §, nuvarande 2 kap. 6, 7 §§ betecknas "
    "2 kap. 9, 10 §§; ändr. 2 kap. 1, 2, 3, 5 §§, 3 kap. 1, 2, 3 §§"
)


@pytest.mark.parametrize(
    ("omfattning", "nyckel", "svar"),
    [
        (RF_2010, "1:9", True),
        # Kapitlet är nytt: gamla 2 kap. 10 § handlade om något annat.
        (RF_2010, "2:10", False),
        (RF_2010, "1:10", False),
        (RF_2010, "13:1", False),
        (TF_2018, "2:3", True),
        (TF_2018, "2:9", False),
        ("nuvarande 4 a § betecknas 4 b §; ändr. 4 a, 5 §§", "5", True),
        ("nuvarande 4 a § betecknas 4 b §; ändr. 4 b §", "4b", False),
        ("ändr. 3, 7 §§; ny 8 §", "7", True),
        ("ändr. 3, 7 §§; ny 8 §", "8", False),
    ],
)
def test_bara_en_andrad_paragraf_har_en_tidigare_lydelse(
    omfattning: str, nyckel: str, svar: bool
):
    assert andrade_paragrafen(omfattning, nyckel) is svar


def test_riksdagen_tar_vid_nar_lagen_nu_inte_svarar(lagmapp, monkeypatch):
    def sida(url: str) -> str:
        if "lagen.nu" in url:
            raise OSError("nere")
        return (
            '{"dokumentstatus": {"dokument": {"subtitel": "t.o.m. SFS 2020:9", '
            '"html": "<a class=\\"paragraf\\" name=\\"P1\\"><b>1 §</b></a> Ett.'
            '<a class=\\"paragraf\\" name=\\"P2\\"><b>2 §</b></a> Två.'
            '<a class=\\"paragraf\\" name=\\"P3\\"><b>3 §</b></a> Tre."}}}'
        )

    monkeypatch.setattr(hamtare, "hamta_sida", sida)
    assert hamtare.hamta_lag(LAG_HEL) == (3, 4)
    fil = hamtare.las_lagfil(LAG_HEL)
    assert fil["kallnamn"] == "riksdagen"
    assert fil["andrad_tom"] == "2020:9"
    assert fil["paragrafer"] == {"1": "Ett.", "2": "Två.", "3": "Tre."}


def test_en_hamtning_som_tappar_paragrafer_skriver_inte_over(lagmapp, monkeypatch):
    fil = lagmapp / "2000-1.json"
    fil.write_text(
        '{"paragrafer": {"1": "a", "2": "b", "3": "c", "4": "d"}}', encoding="utf-8"
    )
    fore = fil.read_text(encoding="utf-8")
    monkeypatch.setattr(hamtare, "hamta_sida", lambda _u: _ln("1", "<p>Ett.</p>"))
    with pytest.raises(RuntimeError, match="orörd"):
        hamtare.hamta_lag(LAG_HEL, "lagen.nu")
    assert fil.read_text(encoding="utf-8") == fore

"""Vakter för bokens register, färger och uppslagna lagtext (utils/bok.py)."""

from __future__ import annotations

import re

import pytest

from utils import css, modulvy, ui
from utils.bok import BOK_CSS, REGISTER, oppen_flik, register_css
from utils.lagtext import TidigareLydelse
from utils.navigation import övningsmoduler


def _luminans(farg: str) -> float:
    r, g, b = (
        d / 12.92 if d <= 0.04045 else ((d + 0.055) / 1.055) ** 2.4
        for d in (int(farg[i : i + 2], 16) / 255 for i in (1, 3, 5))
    )
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _kontrast(a: str, b: str) -> float:
    ljus, mork = sorted((_luminans(a), _luminans(b)), reverse=True)
    return (ljus + 0.05) / (mork + 0.05)


def _token(namn: str) -> str:
    traff = re.search(rf"--{namn}:\s*(#[0-9A-Fa-f]{{6}})", css.CSS_MALL)
    assert traff, f"Token --{namn} saknas i :root"
    return traff.group(1)


# --- Registret ----------------------------------------------------------------


def test_varje_ovningsmodul_har_en_flik():
    assert set(REGISTER) == {m.namn for m in övningsmoduler()}


@pytest.mark.parametrize("falt", [0, 1], ids=["namn", "farg"])
def test_flikarnas_namn_och_farger_ar_unika(falt):
    """Två moduler med samma färg ser ut att höra ihop fast de inte gör det."""
    varden = [post[falt] for post in REGISTER.values()]
    assert len(varden) == len(set(varden))


def test_vit_text_syns_pa_alla_flikar():
    for namn, (_kort, farg) in REGISTER.items():
        assert _kontrast("#FFFFFF", farg) >= 4.5, namn


def test_register_css_har_en_regel_per_modul():
    regler = re.findall(r"\.st-key-flik_\d+ a", register_css())
    assert len(regler) == len(övningsmoduler())
    assert BOK_CSS.count("/*REGISTER*/") == 1


def test_den_oppna_fliken_ar_ingen_lank():
    flik = oppen_flik("Avtal")
    assert "<a" not in flik
    assert 'aria-current="page"' in flik
    assert "öppen modul" in flik


# --- Färger och mått ----------------------------------------------------------


@pytest.mark.parametrize("text", ["pa-lader", "pa-lader-2"])
@pytest.mark.parametrize("bakgrund", ["lader-djup", "lader-ljus"])
def test_sidopanelens_text_syns_pa_ladret(text, bakgrund):
    assert _kontrast(_token(text), _token(bakgrund)) >= 4.5


def test_rubrikrott_syns_pa_sidan_och_under_vit_text():
    assert _kontrast(_token("rubrik"), ui.PARCHMENT) >= 4.5
    assert _kontrast("#FFFFFF", _token("rubrik")) >= 4.5


def test_skrivfaltens_ram_syns_mot_sidan():
    """WCAG 1.4.11: kanten på ett fält ska nå 3:1."""
    assert _kontrast(_token("ram-falt"), ui.PARCHMENT) >= 3
    assert _kontrast(_token("ram-falt"), ui.PANEL) >= 3


def test_boken_anvander_bara_deklarerade_tokens():
    """En var() utan deklaration faller tyst bort i webbläsaren."""
    deklarerade = set(re.findall(r"(--[\w-]+):", css.CSS_MALL + BOK_CSS))
    assert set(re.findall(r"var\((--[\w-]+)\)", BOK_CSS)) <= deklarerade


def test_boken_har_inga_egna_farger_eller_typstorlekar():
    """Palett och typskala bor i :root. Vitt på färg är enda undantaget."""
    assert set(re.findall(r"#[0-9A-Fa-f]{6}\b", BOK_CSS)) <= {"#FFFFFF"}
    assert not re.findall(r"font-size:\s*\d", BOK_CSS)


def test_vagen_till_oppen_sida_markeras_med_mer_an_farg():
    traff = re.search(r"\.aktiv \{([^}]*)\}", BOK_CSS)
    assert traff
    assert "font-weight: 700" in traff.group(1)
    assert "border-left" in traff.group(1)


def test_lagtexten_visas_pa_exakt_en_av_sina_tva_platser():
    """Bred bok: bredvid fallet. Staplad: under Normfältet, som då inte flyttas."""
    grund, _, staplad = BOK_CSS.partition("@container bok (max-width: 940px)")
    plats = '[data-testid="stLayoutWrapper"]:has(> .st-key-lagtext_{}) {{ display: {}; }}'
    assert plats.format("smal", "none") in grund
    assert "st-key-lagtext_bred" not in grund
    assert plats.format("bred", "none") in staplad
    assert plats.format("smal", "block") in staplad


# --- Uppslagen lagtext --------------------------------------------------------


def test_lagtext_visas_bara_for_verifierade_lagrum():
    """Ett påhittat eller tomt lagrum får aldrig ge lagtext."""
    assert modulvy.verifierade_paragrafer("") == []
    assert modulvy.verifierade_paragrafer("999 § AvtL") == []
    ((ra, text),) = modulvy.verifierade_paragrafer("999 § AvtL och 36 § AvtL")
    assert "36" in ra
    assert text


def test_samma_lagrum_visas_en_gang():
    assert len(modulvy.verifierade_paragrafer("36 § AvtL, sedan 36 § AvtL")) == 1


def test_overifierade_lagrum_tranger_inte_undan_verifierade():
    """Kontrollen sker före taket på antal, inte efter."""
    norm = "997 § AvtL, 998 § AvtL, 999 § AvtL och 36 § AvtL"
    assert len(modulvy.verifierade_paragrafer(norm)) == 1


def test_kort_lagtext_visas_hel_och_escapas():
    ut = ui.render_paragraf("1 § X", "a < b")
    assert "a &lt; b" in ut
    assert "<details" not in ut


def test_lang_lagtext_falls_ihop_vid_ett_ordslut():
    text = "ordet " * 200
    ut = ui.render_paragraf("1 § X", text)
    assert "<summary>Visa hela paragrafen</summary>" in ut
    inledning = re.search(r"<p>(.*?) …</p>", ut)
    assert inledning and inledning.group(1).endswith("ordet")
    assert text in ut


def test_tidigare_lydelse_ar_hopfalld_och_markt_som_inaktuell():
    forut = TidigareLydelse("sex < månader", "2026:1", "2026-08-01", "https://x.se/a")
    ut = ui.render_paragraf("1 § X", "ett år", forut)
    assert '<details class="tidigare">' in ut
    assert "Gäller inte längre" in ut
    assert "SFS 2026:1, som trädde i kraft 2026-08-01" in ut
    assert "sex &lt; månader" in ut
    assert "Visa tidigare lydelse" not in ui.render_paragraf("1 § X", "ett år")

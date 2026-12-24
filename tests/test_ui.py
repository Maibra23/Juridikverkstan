"""Tester för designsystemets rena HTML-komponenter i utils/ui.py.

Testar de komponenter som returnerar HTML-strängar utan Streamlit-anrop:
RNTS-steppern (render_rnts_steg), scenariokortet (render_case) och
lagrumschipen. Rendering till skärm (st.html) testas inte här utan i
röktesterna som importerar sidorna i bare mode, med två undantag:
render_sidopanel testas genom att st.html/st.page_link/st.session_state
monkeypatchas, se avsnittet om aktiv rubrikkedja nedan för varför AppTest
inte kan användas där, och samma mönster används för
utils.modulvy._rendera_rattsfall i avsnittet om TRÄNAR-raden längst ner.
"""

from __future__ import annotations

import contextlib
import re

import pytest

import utils.css
from utils import modulvy
from utils.scenarier import (
    Alternativ,
    Case,
    CaseFacit,
    Flervalsfraga,
    Lagrumsjakt,
    Modulscenarier,
)
from utils.ui import (
    RNTS_STATUS_BEHOVER_MER,
    RNTS_STATUS_EJ_PABORJAD,
    RNTS_STATUS_GODKAND,
    RNTS_STATUS_PAGAR,
    render_case,
    render_lagrum_chip,
    render_rnts_steg,
    render_sidopanel,
    statusrad,
)

# --- render_rnts_steg ---------------------------------------------------------

def test_rnts_steg_innehaller_alla_etiketter():
    html_ut = render_rnts_steg(
        (
            ("Rättsfrågan", RNTS_STATUS_GODKAND),
            ("Norm", RNTS_STATUS_PAGAR),
            ("Tillämpning", RNTS_STATUS_EJ_PABORJAD),
            ("Slutsats", RNTS_STATUS_EJ_PABORJAD),
        )
    )
    for etikett in ("Rättsfrågan", "Norm", "Tillämpning", "Slutsats"):
        assert etikett in html_ut


def test_rnts_steg_statusklasser_syns_i_html():
    html_ut = render_rnts_steg(
        (
            ("Rättsfrågan", RNTS_STATUS_GODKAND),
            ("Norm", RNTS_STATUS_BEHOVER_MER),
            ("Tillämpning", RNTS_STATUS_PAGAR),
            ("Slutsats", RNTS_STATUS_EJ_PABORJAD),
        )
    )
    assert RNTS_STATUS_GODKAND in html_ut
    assert RNTS_STATUS_BEHOVER_MER in html_ut
    assert RNTS_STATUS_PAGAR in html_ut
    assert RNTS_STATUS_EJ_PABORJAD in html_ut


def test_rnts_steg_okand_status_ger_fel():
    with pytest.raises(ValueError):
        render_rnts_steg((("Norm", "felaktig-status"),))


def test_rnts_steg_escapar_html():
    html_ut = render_rnts_steg((("<script>", RNTS_STATUS_PAGAR),))
    assert "<script>" not in html_ut
    assert "&lt;script&gt;" in html_ut


# --- render_case --------------------------------------------------------------

def test_render_case_innehaller_rubrik_meta_och_text():
    html_ut = render_case(
        rubrik="Målaren och rutan",
        metadata="Svårighetsgrad: grund: ca 12 min",
        scenariotext="Erik ställer en färgburk på en stege.",
    )
    assert "Målaren och rutan" in html_ut
    assert "ca 12 min" in html_ut
    assert "färgburk" in html_ut
    assert "jok-case" in html_ut


def test_render_case_escapar_html():
    html_ut = render_case(rubrik="<b>x</b>", metadata="", scenariotext="<i>y</i>")
    assert "<b>" not in html_ut
    assert "<i>" not in html_ut


# --- Befintliga komponenter (regression) ---------------------------------------

def test_render_lagrum_chip_verifierad_med_url():
    html_ut = render_lagrum_chip("36 § AvtL", url="https://lagen.nu/1915:218#P36")
    assert "jok-chip" in html_ut
    assert "ovarifierad" not in html_ut
    assert "lagen.nu" in html_ut


def test_render_lagrum_chip_ovarifierad():
    html_ut = render_lagrum_chip("99 § PåhittL", verifierad=False)
    assert "ovarifierad" in html_ut
    assert "Ej verifierad" in html_ut


# --- Tutortext: markdown från modellen renderas, aldrig råa asterisker ---------

def test_tutortext_fetstil_blir_strong_utan_asterisker():
    from utils.ui import _tutortext_html

    html_ut, _ = _tutortext_html("Detta är **viktigt** att förstå.")
    assert "<strong>viktigt</strong>" in html_ut
    assert "**" not in html_ut


def test_tutortext_kursiv_blir_em():
    from utils.ui import _tutortext_html

    html_ut, _ = _tutortext_html("Frågan är *om avtal slutits* här.")
    assert "<em>om avtal slutits</em>" in html_ut
    assert "*om avtal slutits*" not in html_ut


def test_tutortext_rnts_rubrik_far_stilklass():
    from utils.ui import _tutortext_html

    svar = "**1. Rättsfrågan**\nHar ett bindande avtal slutits?"
    html_ut, _ = _tutortext_html(svar)
    assert "rnts-rubrik" in html_ut
    assert "**" not in html_ut


def test_tutortext_hashtag_rubrik_renderas_som_rubrik():
    from utils.ui import _tutortext_html

    html_ut, _ = _tutortext_html("### Norm\nRätt lagrum är 1 § AvtL.")
    assert "###" not in html_ut
    assert "rnts-rubrik" in html_ut


def test_tutortext_lagrum_i_fetstil_blir_chip():
    from utils.ui import _tutortext_html

    html_ut, _ = _tutortext_html("Se **36 § AvtL** om oskälighet.")
    assert "jok-chip" in html_ut
    assert "lagen.nu" in html_ut
    assert "**" not in html_ut


def test_tutortext_escapar_html_fran_modellen():
    from utils.ui import _tutortext_html

    html_ut, _ = _tutortext_html("Farligt <script>alert(1)</script> svar.")
    assert "<script>" not in html_ut


# --- Lagkortets lagavsnitt --------------------------------------------------


def _grupp(kapitel, rubrik, spann, avsnittsrubrik, url="https://lagen.nu/1:1"):
    from utils.lagkort_avsnitt import Avsnittsrad, Kapitelgrupp

    return Kapitelgrupp(kapitel, rubrik, (Avsnittsrad(spann, avsnittsrubrik, url),))


def test_lagkortet_renderar_lagavsnitt_med_kapitelrubrik():
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="KKöpL",
        namn="Konsumentköplag",
        sfs="2022:260",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/2022:260",
        lagavsnitt=(
            _grupp(
                "3",
                "Näringsidkarens dröjsmål",
                "1 till 6 §§",
                "Påföljder vid säljarens dröjsmål",
                "https://lagen.nu/2022:260#K3P1",
            ),
        ),
        tackning="appen behandlar 6 av lagens 9 kapitel",
    )
    assert "3 kap. Näringsidkarens dröjsmål" in html
    assert "1 till 6 §§" in html
    assert "Påföljder vid säljarens dröjsmål" in html
    assert "appen behandlar 6 av lagens 9 kapitel" in html


def test_lagkortet_utan_lagavsnitt_ser_ut_som_forr():
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="X",
        namn="X",
        sfs="1:1",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/1:1",
    )
    assert "AVSNITT" not in html


def test_lagkortet_escapar_avsnittsrubriker():
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="X",
        namn="X",
        sfs="1:1",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/1:1",
        lagavsnitt=(_grupp(None, "", "1 §", "<script>alert(1)</script>"),),
    )
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_kapitellos_grupp_renderar_ingen_kapitelrubrik():
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="KöpL",
        namn="Köplag",
        sfs="1990:931",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/1990:931",
        lagavsnitt=(
            _grupp(
                None,
                "",
                "22 till 29 §§",
                "Påföljder vid säljarens dröjsmål",
                "https://lagen.nu/1990:931#P22",
            ),
        ),
    )
    assert "kap." not in html
    assert "22 till 29 §§" in html


def test_avsnittsspannet_lankar_till_lagen_nu():
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="AvtL",
        namn="Avtalslagen",
        sfs="1915:218",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/1915:218",
        lagavsnitt=(
            _grupp(None, "", "10 till 27 §§", "Fullmakt", "https://lagen.nu/1915:218#P10"),
        ),
    )
    assert 'href="https://lagen.nu/1915:218#P10"' in html
    assert 'target="_blank"' in html


def test_lagkortet_sager_att_urvalet_foljer_appen():
    """Utan noten läses listan som om lagen tog slut där."""
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="X",
        namn="X",
        sfs="1:1",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/1:1",
        lagavsnitt=(_grupp(None, "", "1 §", "Något"),),
    )
    assert "Urvalet följer appen, inte hela lagen." in html


def test_avsnittsrubrik_som_upprepar_kapitelrubriken_utelamnas():
    """BrB 3 kap. heter "Om brott mot liv och hälsa" och avsnittet likaså.

    Att skriva ut båda ger en synlig dubblering i kortet; spannet räcker.
    """
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="BrB",
        namn="Brottsbalk",
        sfs="1962:700",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/1962:700",
        lagavsnitt=(
            _grupp(
                "3",
                "Om brott mot liv och hälsa",
                "1 till 12 §§",
                "Om brott mot liv och hälsa",
            ),
        ),
    )
    assert html.count("Om brott mot liv och hälsa") == 1
    assert "1 till 12 §§" in html


def test_avsnittsrubrik_som_skiljer_sig_star_kvar():
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="BrB",
        namn="Brottsbalk",
        sfs="1962:700",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/1962:700",
        lagavsnitt=(
            _grupp(
                "24",
                "Om allmänna grunder för ansvarsfrihet",
                "1 till 9 §§",
                "Ansvarsfrihetsgrunder (nöd, nödvärn, samtycke)",
            ),
        ),
    )
    assert "Om allmänna grunder för ansvarsfrihet" in html
    assert "Ansvarsfrihetsgrunder (nöd, nödvärn, samtycke)" in html


# --- Design-tokens: typskala och spacingskala (design_system.md 2.1, 2.2) ------

def _css() -> str:
    """Plocka ut CSS-mallen ur utils.css utan att köra Streamlit.

    CSS_MALL flyttades ut ur inject_css() till en egen modul (se
    utils/css.py) för att hålla utils/ui.py under radtaket, så källan läses
    härifrån i stället för från inject_css.
    """
    import inspect
    return inspect.getsource(utils.css)


def test_alla_tokens_ar_deklarerade():
    css = _css()
    for token in ("--t-hero", "--t-h2", "--t-h3", "--t-brod", "--t-ui",
                  "--t-etikett", "--s1", "--s2", "--s3", "--s4", "--s5",
                  "--s6", "--s7"):
        assert f"{token}:" in css, f"token {token} saknas i :root"


def test_inga_hardkodade_typstorlekar():
    """font-size ska referera en token, aldrig ett px-tal.

    Tokendeklarationerna i :root skrivs som `--t-hero: 28px`, inte som
    `font-size:`, så de matchas inte av mönstret och behöver inget undantag.
    """
    hardkodade = re.findall(r"font-size:\s*(\d+)px", _css())
    assert not hardkodade, f"hårdkodade typstorlekar kvar: {sorted(set(hardkodade))}"


# --- statusrad ------------------------------------------------------------

def test_statusrad_normalfall_ar_kort_och_inte_expanderad():
    text, expandera = statusrad(True, 40, 40, 300, 300)
    assert text == "Tutorn: tillgänglig"
    assert expandera is False


def test_statusrad_expanderar_nar_sessionen_narmar_sig_taket():
    _text, expandera = statusrad(True, 9, 40, 300, 300)
    assert expandera is True


def test_statusrad_expanderar_nar_dagsbudgeten_narmar_sig_taket():
    _text, expandera = statusrad(True, 40, 40, 70, 300)
    assert expandera is True


def test_statusrad_otillganglig_sager_vad_som_anda_fungerar():
    text, expandera = statusrad(False, 40, 40, 300, 300)
    assert "inte tillgänglig" in text
    assert expandera is True


def test_statusrad_tal_noll_tak_utan_division_med_noll():
    text, expandera = statusrad(True, 0, 0, 0, 0)
    assert text
    assert expandera is True


# --- render_sidopanel: aktiv rubrikkedja (design_system.md 4.1) ---------------
#
# Testar kopplingen hela vägen: st.session_state["_jok_aktiv_sida"] ->
# rubrikkedja -> klassen "aktiv" i den HTML render_sidopanel ritar. Utan de
# här testerna kan kopplingen tystna (t.ex. om nyckeln av misstag bar en
# sökväg i stället för ett modulnamn) utan att någon test i sviten märker
# det: rubrikkedja är väl testad i tests/test_navigation.py, men ingenting
# body-testade själva anropskedjan i render_sidopanel förrän nu.


def _sidopanel_html(monkeypatch: pytest.MonkeyPatch, session_state: dict) -> list[str]:
    """Kör render_sidopanel utanför AppTest och samla den ritade HTML:en.

    AppTest kan inte köra den här funktionen: render_sidopanel anropar
    st.page_link för varje modullöv i trädet, och st.page_link kastar
    KeyError: 'url_pathname' under AppTest eftersom testverktyget saknar den
    sidkontext ett riktigt multipage-appbygge ger (samma begränsning som
    tests/test_rattskartan_sida.py dokumenterar för sidor/16_Rattskartan.py,
    som har samma problem med samma anrop). Testet kör i stället funktionen
    direkt och monkeypatchar tre saker på streamlit-modulen: st.html samlar
    varje sträng i en lista i stället för att rita den, st.page_link blir en
    no-op så att modullöven inte kraschar, och st.session_state blir en
    vanlig dict med det värde testet vill undersöka.
    """
    import streamlit as st

    html_rader: list[str] = []
    monkeypatch.setattr(st, "html", lambda s: html_rader.append(s))
    monkeypatch.setattr(st, "page_link", lambda *a, **k: None)
    monkeypatch.setattr(st, "session_state", session_state)

    render_sidopanel()
    return html_rader


def _klass_for(html_rader: list[str], namn: str) -> str:
    """Klassattributet för den rad vars textinnehåll är exakt ``namn``."""
    for rad in html_rader:
        match = re.search(rf'<div class="([^"]*)">{re.escape(namn)}</div>', rad)
        if match:
            return match.group(1)
    raise AssertionError(f"Ingen rad för {namn!r} hittades i {html_rader}")


def test_render_sidopanel_markerar_hela_rubrikkedjan_som_aktiv(monkeypatch):
    """Avtalsrätt öppen: dess tre förfäder (i var sitt <div>) ska bära aktiv."""
    html_rader = _sidopanel_html(monkeypatch, {"_jok_aktiv_sida": "Avtalsrätt"})

    for namn in ("CIVILRÄTT", "Förmögenhetsrätt", "Kontraktsrätt"):
        klass = _klass_for(html_rader, namn)
        assert "aktiv" in klass.split(), f"{namn!r} fick inte klassen aktiv: {klass!r}"


def test_render_sidopanel_grupp_utanfor_kedjan_ar_inte_aktiv(monkeypatch):
    """Grupper som inte omsluter den öppna sidan ska aldrig bära aktiv.

    Utan den här kontrollen skulle testet ovan även godkänna en
    implementation som (felaktigt) sätter aktiv på varje grupp i trädet.
    Näringsrätt är det viktiga negativa fallet: den ligger som syskon till en
    aktiv gren (Kontraktsrätt) under samma förälder och skulle avslöja en
    implementation som markerar en hel förälder-nivå i stället för bara de
    faktiska förfäderna.

    Ersättningsrätt och Personrätt användes tidigare som syskonfall, men båda
    har numera bara ett barn och ritar därför ingen egen rubrik alls
    (design_system.md 4.1). Näringsrätt har två barn och finns kvar.
    """
    html_rader = _sidopanel_html(monkeypatch, {"_jok_aktiv_sida": "Avtalsrätt"})

    for namn in ("STRAFF- OCH PROCESSRÄTT", "TRÄNING", "Näringsrätt"):
        klass = _klass_for(html_rader, namn)
        assert "aktiv" not in klass.split(), f"{namn!r} fick oväntat klassen aktiv: {klass!r}"


def test_render_sidopanel_utan_aktiv_sida_har_ingen_aktiv_klass(monkeypatch):
    """Tom session_state (ny session, eller en sida utanför trädet): inget aktiv alls."""
    html_rader = _sidopanel_html(monkeypatch, {})

    assert not any("aktiv" in rad for rad in html_rader), (
        "Ordet 'aktiv' förekom i utdatan trots att ingen sida är öppen."
    )


# --- _rendera_rattsfall: TRÄNAR-raden ligger efter tomhetskontrollen ----------
#
# En modul utan rättsfall ska inte annonsera vad fliken skulle ha tränat: raden
# ska ligga efter `if not modul.case: ... return`, inte före. Alla åtta
# scenariofiler i data/scenarier har rättsfall i dag, så utan det här testet
# kunde asymmetrin ligga vilande utan att något annat i sviten märkte den.

_DUMMY_ALTERNATIV = Alternativ(text="Ja", korrekt=True, forklaring="För att.", lagrum=None)
_DUMMY_FRAGA = Flervalsfraga(id="f1", fraga="Fråga?", alternativ=(_DUMMY_ALTERNATIV,))
_DUMMY_JAKT = Lagrumsjakt(id="j1", situation="En situation.", facit_lagrum=("1 § AvtL",))
_DUMMY_FACIT = CaseFacit(
    rattsfraga="Fråga?",
    lagrum=("1 § AvtL",),
    tillampningspunkter=("Punkt.",),
    slutsats="Svar.",
)
_DUMMY_CASE = Case(
    id="c1",
    rubrik="Rubrik",
    svarighetsgrad="grund",
    uppskattad_tid_min=5,
    scenariotext="Text.",
    facit=_DUMMY_FACIT,
)


def _rattsfall_html(monkeypatch: pytest.MonkeyPatch, modul: Modulscenarier) -> list[str]:
    """Kör _rendera_rattsfall utanför AppTest och samla den ritade HTML:en.

    Samma skäl som _sidopanel_html ovan: AppTest saknar sidkontext för
    st.button/st.selectbox/st.columns. Fliken monkeypatchas i stället direkt
    på streamlit-modulen (st.html samlar HTML-strängarna, st.session_state
    blir en vanlig dict, resten blir no-ops som inte tar någon gren), och
    rendera_case_ovning stubbas ut eftersom testet gäller TRÄNAR-radens
    placering i _rendera_rattsfall, inte hela case-flödet den funktionen
    i sin tur ritar.
    """
    import streamlit as st

    html_rader: list[str] = []
    monkeypatch.setattr(st, "html", lambda s: html_rader.append(s))
    monkeypatch.setattr(st, "info", lambda *a, **k: None)
    monkeypatch.setattr(st, "session_state", {})
    monkeypatch.setattr(st, "segmented_control", lambda *a, **k: None)
    monkeypatch.setattr(
        st,
        "columns",
        lambda spec: tuple(
            contextlib.nullcontext()
            for _ in range(spec if isinstance(spec, int) else len(spec))
        ),
    )
    monkeypatch.setattr(st, "button", lambda *a, **k: False)
    monkeypatch.setattr(st, "selectbox", lambda label, options, **k: options[0])
    monkeypatch.setattr(modulvy, "rendera_case_ovning", lambda *a, **k: None)

    modulvy._rendera_rattsfall("test", modul)
    return html_rader


def test_rattsfall_utan_case_ritar_ingen_tranar_rad(monkeypatch):
    """Tom case-tupel: ingen TRÄNAR-rad, trots innehåll i de andra två flikarna."""
    modul = Modulscenarier(
        modul="test", case=(), flervalsfragor=(_DUMMY_FRAGA,), lagrumsjakt=(_DUMMY_JAKT,)
    )
    html_rader = _rattsfall_html(monkeypatch, modul)

    assert not any("jok-tranar" in rad for rad in html_rader), (
        "TRÄNAR-raden ritades trots att modulen saknar rättsfall att träna på."
    )


def test_rattsfall_med_case_ritar_tranar_rad(monkeypatch):
    """Motsatsen till testet ovan: med ett rättsfall ska raden faktiskt ritas.

    Utan den här kontrollen skulle testet ovan även godkänna en
    implementation som aldrig ritar TRÄNAR-raden alls.
    """
    modul = Modulscenarier(modul="test", case=(_DUMMY_CASE,), flervalsfragor=(), lagrumsjakt=())
    html_rader = _rattsfall_html(monkeypatch, modul)

    assert any("jok-tranar" in rad for rad in html_rader), (
        "TRÄNAR-raden ritades inte trots att modulen har ett rättsfall."
    )


# --- Modulsidans felväg (rendera_modulsida) -----------------------------------

def _brusten_ladda_modul(namn: str) -> Modulscenarier:
    raise ValueError("trasig fil")


def _modulsida_html_vid_lasfel(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Kör rendera_modulsida med en ladda_modul som kastar och samla HTML:en.

    Samma monkeypatch-mönster som _rattsfall_html ovan: AppTest saknar
    sidkontext för st.tabs, så felvägen körs direkt mot streamlit-modulen
    (st.html samlar HTML-strängarna) i stället.
    """
    import streamlit as st

    html_rader: list[str] = []
    monkeypatch.setattr(st, "html", lambda s: html_rader.append(s))
    monkeypatch.setattr(modulvy, "ladda_modul", _brusten_ladda_modul)

    modulvy.rendera_modulsida("trasig", "Avtalsrätt", "Modul")
    return html_rader


def test_modulsida_ritar_hero_aven_om_inlasningen_misslyckas(monkeypatch):
    """Felvägen vid trasig scenariofil ska ändå rita hero, inte bara varningen.

    Hero ritades tidigare före ladda_modul, men flyttades efter den för att
    ingressen ska kunna komma ur modulens data (_ingress). Utan ett eget
    hero-anrop på felvägen skulle en trasig modulsida tappa sin rubrik helt.
    """
    html_rader = _modulsida_html_vid_lasfel(monkeypatch)

    assert any("jok-hero" in rad and "Avtalsrätt" in rad for rad in html_rader), (
        "Hero med sidans rubrik ritades inte på felvägen när scenariofilen "
        "inte gick att läsa."
    )
    assert any("jok-varning" in rad for rad in html_rader), (
        "Varningen om att övningsinnehållet inte gick att läsa saknas."
    )


# --- Sidopanelens kondensering (design_system.md 4.1) --------------------------


def _sidopanel_rader(
    monkeypatch: pytest.MonkeyPatch, session_state: dict | None = None
) -> tuple[list[str], list[str]]:
    """Kör render_sidopanel och samla både HTML-raderna och modullänkarnas namn.

    _sidopanel_html ovan kastar bort modullänkarna, eftersom Task 7 bara behövde
    grupprubrikerna. Kondenseringen måste kunna se båda: en fälld enbarnsgrupp
    känns igen på att rubriken är borta MEN modulen finns kvar, och ett test som
    bara ser rubrikerna kan inte skilja det från att hela grenen försvann.
    """
    import streamlit as st

    html_rader: list[str] = []
    lanknamn: list[str] = []
    monkeypatch.setattr(st, "html", lambda s: html_rader.append(s))
    monkeypatch.setattr(
        st, "page_link", lambda sida, label="", **k: lanknamn.append(label)
    )
    monkeypatch.setattr(st, "session_state", session_state or {})

    render_sidopanel()
    return html_rader, lanknamn


def _har_rubrik(html_rader: list[str], namn: str) -> bool:
    """Sant om ``namn`` ritats som en egen grupprubrik."""
    return any(
        re.search(rf'<div class="[^"]*">{re.escape(namn)}</div>', rad)
        for rad in html_rader
    )


def test_namndubblett_ritar_ingen_egen_rubrik(monkeypatch):
    """Gruppen "Personrätt" omsluter en modul med exakt samma namn.

    Panelen skrev alltså ut ordet två gånger i rad. Rubriken ska utebli, men
    modulen ska finnas kvar som länk.
    """
    html_rader, lanknamn = _sidopanel_rader(monkeypatch)

    assert not _har_rubrik(html_rader, "Personrätt"), (
        "Gruppen Personrätt upprepar sin enda modul och ska inte ha en rubrikrad"
    )
    assert "Personrätt" in lanknamn, "Modulen Personrätt försvann när gruppen fälldes"


def test_doktrinbarande_rubrik_behalls_aven_med_ett_barn(monkeypatch):
    """Enbarnsgrupper med ett EGET namn måste behålla sin rubrik.

    Modullänkar ritas av st.page_link och saknar indrag, så rubriken är det
    enda som knyter en modul till sin gren. Fälls Ersättningsrätt hamnar
    Skadeståndsrätt visuellt under Kontraktsrätt, och panelen påstår då att
    skadeståndsrätten är kontraktsrätt, juridiskt fel, och värre än den rad
    som sparades. Samma sak för Fordringsrätt under Näringsrätt.
    """
    html_rader, _lanknamn = _sidopanel_rader(monkeypatch)

    for grupp in ("Ersättningsrätt", "Krediträtt och obeståndsrätt", "Familjerätt"):
        assert _har_rubrik(html_rader, grupp), (
            f"{grupp!r} bär doktrin och måste behålla sin rubrik även med ett barn"
        )


def test_flerbarnsgrupp_behaller_sin_rubrik(monkeypatch):
    """Vakt mot att fälla allt: grupper med flera barn bär fortfarande struktur."""
    html_rader, _lanknamn = _sidopanel_rader(monkeypatch)

    for grupp in ("Förmögenhetsrätt", "Kontraktsrätt", "Näringsrätt"):
        assert _har_rubrik(html_rader, grupp), (
            f"{grupp!r} har flera barn och måste behålla sin rubrik"
        )


def test_planerade_moduler_slas_ihop_till_en_rad(monkeypatch):
    """Statsrätt och förvaltningsrätt delar en enda dämpad rad.

    Appens omfattning ska synas (design_system.md 4.1), men två obyggda
    moduler behöver inte två rader. OFFENTLIG RÄTT måste finnas kvar, utan
    sina barn skulle hela kategorin annars falla ur systematiken.
    """
    html_rader, lanknamn = _sidopanel_rader(monkeypatch)

    kommer = [rad for rad in html_rader if "(kommer)" in rad]
    assert len(kommer) == 1, f"Förväntade en enda (kommer)-rad, fick {kommer}"
    assert "Statsrätt" in kommer[0] and "örvaltningsrätt" in kommer[0], (
        f"Båda de planerade modulerna ska stå på raden: {kommer[0]!r}"
    )
    assert _har_rubrik(html_rader, "OFFENTLIG RÄTT"), (
        "OFFENTLIG RÄTT försvann när dess planerade moduler slogs ihop"
    )
    assert "Statsrätt" not in lanknamn, "En planerad modul får aldrig bli en länk"


def test_kondenseringen_ritar_farre_rader_an_tradet_har_noder(monkeypatch):
    """Sammanlagt: panelen ritar färre rader än trädet har noder.

    Jämförelsetalet härleds ur NAV_TRAD i stället för att skrivas som en
    magisk konstant, så att testet följer med när appen växer. De fem raderna
    som sparas är de fyra fällda enbarnsgrupperna plus den hopslagna
    (kommer)-raden; skulle en av dem sluta fungera faller testet.
    """
    from utils.navigation import NAV_TRAD, Grupp

    def rakna(noder: tuple) -> int:
        antal = 0
        for nod in noder:
            antal += 1
            if isinstance(nod, Grupp):
                antal += rakna(nod.barn)
        return antal

    okondenserat = rakna(NAV_TRAD)
    html_rader, lanknamn = _sidopanel_rader(monkeypatch)
    ritade = len(html_rader) + len(lanknamn)

    assert ritade < okondenserat, (
        f"Panelen ritar {ritade} rader av {okondenserat} noder, inget kortades"
    )
    assert okondenserat - ritade >= 2, (
        f"Bara {okondenserat - ritade} rader sparades; väntade minst 2 "
        f"(namndubbletten Personrätt och den hopslagna kommer-raden)"
    )


# --- Innehållskolumnens bredd (design_system.md 4) ----------------------------


def test_ingen_global_breddgrans_pa_huvudkolumnen():
    """Appen kör layout="wide" och behållaren ska INTE begränsas i CSS.

    En centrerad, maxbreddad kolumn prövades och valdes bort: den gjorde varje
    sida smal, inte bara löptexten. 46rem-regeln i avsnitt 2 gäller därför
    appens egna innehållsblock (.jok-*), inte hela sidan.
    """
    css = _css()
    assert "stMainBlockContainer" not in css, (
        "En global breddgräns på huvudkolumnen är medvetet bortvald"
    )


# --- Temat i .streamlit/config.toml (design_system.md 1 och 2) -----------------


def _tema() -> dict:
    import pathlib

    import tomllib

    rot = pathlib.Path(__file__).resolve().parent.parent
    with open(rot / ".streamlit" / "config.toml", "rb") as fil:
        return tomllib.load(fil)


def test_temat_satter_sans_for_ui_och_serif_for_rubriker():
    """UI i sans, rubriker i serif, kod och lagrum i monospace.

    Temat satte tidigare font = "serif", så varje knapp, flik och etikett
    renderades i serif i strid med design_system.md avsnitt 2. Testet ser
    till att det felet inte kan komma tillbaka obemärkt.
    """
    tema = _tema()["theme"]
    for nyckel, forst, reserv in (
        ("font", "Fira Sans", "sans-serif"),
        ("headingFont", "Spectral", "serif"),
        ("codeFont", "Fira Mono", "monospace"),
    ):
        stack = [namn.strip() for namn in tema[nyckel].split(",")]
        assert (stack[0], stack[-1]) == (forst, reserv)


def test_temat_och_css_mallen_har_samma_typsnittsstackar():
    """Streamlits egna ytor och appens kort ska aldrig glida isär."""
    tema = _tema()["theme"]
    for nyckel, token in (
        ("font", "sans"),
        ("headingFont", "serif"),
        ("codeFont", "mono"),
    ):
        traff = re.search(rf"--font-{token}:([^;]*);", utils.css.CSS_MALL)
        assert traff
        stack = [namn.strip(' "') for namn in traff.group(1).split(",")]
        assert stack == [namn.strip() for namn in tema[nyckel].split(",")]


def test_typsnittsfilerna_finns_och_serveras():
    """En saknad fil ger ett tyst byte till reservtypsnittet."""
    import pathlib

    rot = pathlib.Path(__file__).resolve().parent.parent
    konfig = _tema()
    assert konfig["server"]["enableStaticServing"] is True
    deklarerade = set()
    for typsnitt in konfig["theme"]["fontFaces"]:
        fil = rot / typsnitt["url"].removeprefix("app/")
        assert fil.is_file(), fil
        deklarerade.add(fil.name)
    mapp = rot / "static" / "fonts"
    assert deklarerade == {fil.name for fil in mapp.glob("*.woff2")}
    assert (mapp / "OFL.txt").is_file()


def test_temats_grundfarger_foljer_paletten():
    from utils import ui

    tema = _tema()["theme"]
    assert tema["backgroundColor"] == ui.PARCHMENT
    assert tema["textColor"] == ui.BLACK
    assert tema["borderColor"] == ui.BORDER


def test_temats_semantiska_farger_foljer_paletten():
    """st.success, st.error och st.info ska använda appens färger."""
    from utils import ui

    tema = _tema()["theme"]
    assert tema["greenColor"] == ui.GREEN
    assert tema["redColor"] == ui.ERROR
    assert tema["blueColor"] == ui.BLUE
    assert tema["primaryColor"] == ui.BLUE


def test_utvecklarverktygen_doljs():
    """Deploy-knappen och liknande utvecklarverktyg hör inte hemma i appen."""
    assert _tema()["client"]["toolbarMode"] == "minimal"


# --- Tokens och kontrast (design_system.md 1 och 2) ---------------------------


def _relativ_luminans(hex_farg: str) -> float:
    """Relativ luminans enligt WCAG 2.1."""
    kanaler = [int(hex_farg.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linjara = [
        k / 12.92 if k <= 0.04045 else ((k + 0.055) / 1.055) ** 2.4 for k in kanaler
    ]
    return 0.2126 * linjara[0] + 0.7152 * linjara[1] + 0.0722 * linjara[2]


def _kontrast(forgrund: str, bakgrund: str) -> float:
    ljus, mork = sorted(
        (_relativ_luminans(forgrund), _relativ_luminans(bakgrund)), reverse=True
    )
    return (ljus + 0.05) / (mork + 0.05)


def _token(namn: str) -> str:
    traff = re.search(rf"--{namn}:\s*(#[0-9A-Fa-f]{{6}})", utils.css.CSS_MALL)
    assert traff, f"Token --{namn} saknas i :root"
    return traff.group(1)


@pytest.mark.parametrize("token", ["guld-text", "gra", "gra-dampad"])
@pytest.mark.parametrize("bakgrund", ["#FFFFFF", "#FBF8F1"])
def test_texttokens_klarar_wcag_aa(token, bakgrund):
    """Text i 13px ska nå minst 4.5:1 mot både kort och pergament."""
    assert _kontrast(_token(token), bakgrund) >= 4.5


def test_guld_som_text_anvander_textguld():
    """Paragrafspannen i lagkorten är text, så de ska använda --guld-text."""
    traff = re.search(r"\.avsnittsrad \.spann \{\{([^}]*)\}\}", utils.css.CSS_MALL)
    assert traff and "var(--guld-text)" in traff.group(1)


def test_kommer_raderna_anvander_dampad_token():
    traff = re.search(r"\.jok-nav-kommer \{\{([^}]*)\}\}", utils.css.CSS_MALL)
    assert traff and "var(--gra-dampad)" in traff.group(1)


def test_typsnittsstackar_finns_bara_i_root():
    """Stackarna deklareras en gång i :root och används via tokens."""
    _, efter_root = utils.css.CSS_MALL.split("--skugga:", 1)
    for literal in ("Georgia", "ui-monospace", "#6B6459", "#9A9384"):
        assert literal not in efter_root, f"{literal} ska ersättas av en token"


# --- Fetstil i notiser (render_info och render_varning) ------------------------


def test_notis_omvandlar_fetstil_utan_asterisker():
    from utils.ui import _notis_html

    ut = _notis_html("Tryck på **Jag har försökt, visa facit** nedan så länge.")
    assert "<strong>Jag har försökt, visa facit</strong>" in ut
    assert "*" not in ut


def test_notis_omvandlar_kursiv():
    from utils.ui import _notis_html

    assert _notis_html("ett *ord* här") == "ett <em>ord</em> här"


def test_notis_escapar_html_i_indata():
    from utils.ui import _notis_html

    ut = _notis_html("<script>alert(1)</script> **fet**")
    assert "<script>" not in ut
    assert "&lt;script&gt;" in ut
    assert "<strong>fet</strong>" in ut


def test_notis_lamnar_vanlig_text_orord():
    from utils.ui import _notis_html

    assert _notis_html("Inga rättsfall i den här modulen ännu.") == (
        "Inga rättsfall i den här modulen ännu."
    )


@pytest.mark.parametrize("namn", ["render_info", "render_varning"])
def test_notiskorten_renderar_fetstil(monkeypatch, namn):
    from utils import ui

    ritat: list[str] = []
    monkeypatch.setattr(ui.st, "html", ritat.append)
    getattr(ui, namn)("Klicka **Generera**.")
    assert "<strong>Generera</strong>" in ritat[0]
    assert "**" not in ritat[0]


# --- Tillgänglighet: stepperns tillstånd och externa länkar --------------------


@pytest.mark.parametrize(
    ("status", "text"),
    [
        (RNTS_STATUS_EJ_PABORJAD, "ej påbörjad"),
        (RNTS_STATUS_PAGAR, "pågår"),
        (RNTS_STATUS_GODKAND, "godkänd"),
        (RNTS_STATUS_BEHOVER_MER, "behöver mer"),
    ],
)
def test_steppern_sager_tillstandet_i_ord(status, text):
    """Tillståndet får inte bäras av färg och form ensamma."""
    html = render_rnts_steg((("Norm", status),))
    assert f'<span class="sr-only">, {text}</span>' in html


def test_steppern_ar_en_lista_for_skarmlasare():
    html = render_rnts_steg((("Norm", RNTS_STATUS_PAGAR),))
    assert 'role="list"' in html and 'aria-label="RNTS-steg"' in html
    assert 'role="listitem"' in html
    assert 'aria-hidden="true"' in html


def _anker(html: str) -> list[str]:
    return re.findall(r"<a [^>]*>", html)


def test_lagrumschip_med_lank_har_rel_och_dold_flikinfo():
    html = render_lagrum_chip("36 § AvtL", url="https://lagen.nu/1915:218#P36")
    for a in _anker(html):
        assert 'rel="noopener noreferrer"' in a
    assert "öppnas på lagen.nu i ny flik" in html
    assert 'class="sr-only"' in html


def test_lagkortets_alla_lankar_har_rel():
    from utils.ui import render_lagkort

    html = render_lagkort(
        forkortning="KKöpL",
        namn="Konsumentköplag",
        sfs="2022:260",
        beskrivning="B",
        nar="N",
        url="https://lagen.nu/2022:260",
        lagavsnitt=(
            _grupp("3", "Dröjsmål", "1 till 6 §§", "Påföljder",
                   "https://lagen.nu/2022:260#K3P1"),
        ),
    )
    ankare = _anker(html)
    assert len(ankare) >= 2
    for a in ankare:
        assert 'target="_blank"' in a and 'rel="noopener noreferrer"' in a


def test_css_har_sr_only_och_fokusring():
    css = utils.css.CSS_MALL
    assert ".sr-only {{" in css
    assert ":focus-visible" in css


# --- T09: rättsfallsfliken (fallet först, en primär handling, källrad) ----------


def _rattsfall_knappar(
    monkeypatch: pytest.MonkeyPatch,
    session: dict,
    klickad: str | None = None,
) -> tuple[list[dict], list[tuple], list[str]]:
    """Kör _rendera_rattsfall och samla knappar, case-anrop och generatoranrop.

    Samma teknik som _rattsfall_html ovan. Varje knapp sparas med sin etikett
    och sina nyckelordsargument, så att typen (primär eller sekundär) kan
    kontrolleras. ``klickad`` är etiketten på den knapp som ska returnera True.
    """
    import streamlit as st

    knappar: list[dict] = []
    ovningar: list[tuple] = []
    genereringar: list[str] = []

    def _knapp(etikett, **k):
        knappar.append({"etikett": etikett, **k})
        return etikett == klickad

    monkeypatch.setattr(st, "html", lambda s: None)
    monkeypatch.setattr(st, "session_state", session)
    monkeypatch.setattr(st, "segmented_control", lambda *a, **k: None)
    monkeypatch.setattr(st, "container", lambda *a, **k: contextlib.nullcontext())
    monkeypatch.setattr(st, "caption", lambda *a, **k: None)
    monkeypatch.setattr(st, "success", lambda *a, **k: None)
    monkeypatch.setattr(st, "spinner", lambda *a, **k: contextlib.nullcontext())
    monkeypatch.setattr(st, "button", _knapp)
    monkeypatch.setattr(st, "rerun", lambda: None)
    monkeypatch.setattr(st, "selectbox", lambda label, options, **k: options[0])
    monkeypatch.setattr(
        modulvy, "rendera_case_ovning", lambda *a, **k: ovningar.append((a, k))
    )

    def _generera(filnamn, svarighetsgrad):
        genereringar.append(filnamn)
        from types import SimpleNamespace

        return SimpleNamespace(case=_DUMMY_CASE, kalla="genererad", notis="")

    monkeypatch.setattr(modulvy, "generera_case", _generera)
    modul = Modulscenarier(modul="test", case=(_DUMMY_CASE,), flervalsfragor=(), lagrumsjakt=())
    modulvy._rendera_rattsfall("test", modul)
    return knappar, ovningar, genereringar


def test_visa_appens_rattsfall_doljs_utan_genererat_fall(monkeypatch):
    knappar, _, _ = _rattsfall_knappar(monkeypatch, {})
    assert "Visa appens rättsfall" not in [k["etikett"] for k in knappar]


def test_visa_appens_rattsfall_visas_med_genererat_fall(monkeypatch):
    knappar, _, _ = _rattsfall_knappar(monkeypatch, {"gen_case_test": _DUMMY_CASE})
    assert "Visa appens rättsfall" in [k["etikett"] for k in knappar]


def test_generera_ar_sekundar_i_modulfliken(monkeypatch):
    """Tutorns granskning är fliken enda primära handling."""
    knappar, _, _ = _rattsfall_knappar(monkeypatch, {"gen_case_test": _DUMMY_CASE})
    assert knappar
    for knapp in knappar:
        assert knapp.get("type", "secondary") != "primary", knapp["etikett"]


def test_ingen_generering_utan_klick(monkeypatch):
    """En rerun (tangenttryck i RNTS-fälten) får aldrig byta ut fallet."""
    _, ovningar, genereringar = _rattsfall_knappar(monkeypatch, {})
    assert genereringar == []
    assert ovningar[0][1]["kalla"] == modulvy.KALLA_KURATERAD


def test_klick_genererar_och_marker_fallet_som_genererat(monkeypatch):
    session: dict = {}
    _, ovningar, genereringar = _rattsfall_knappar(
        monkeypatch, session, klickad="Generera nytt rättsfall"
    )
    assert genereringar == ["test"]
    assert session["gen_case_test"].id == "test-gen-1"
    assert ovningar[-1][1]["kalla"] == "genererad"


def test_tillbaka_visar_appens_fall_direkt(monkeypatch):
    session = {"gen_case_test": _DUMMY_CASE, "gen_kalla_test": "genererad"}
    _, ovningar, _ = _rattsfall_knappar(
        monkeypatch, session, klickad="Visa appens rättsfall"
    )
    assert "gen_case_test" not in session
    assert ovningar[-1][1]["kalla"] == modulvy.KALLA_KURATERAD


@pytest.mark.parametrize(
    ("kalla", "text"),
    [
        ("genererad", "Genererat rättsfall, lagrum kontrollerade mot registret"),
        ("fallback", "Appens rättsfall"),
        ("kuraterad", "Appens rättsfall"),
        ("", ""),
    ],
)
def test_kalla_text(kalla, text):
    assert modulvy.kalla_text(kalla) == text


def test_scenariokortet_visar_kallan_sist_pa_metaraden():
    html_ut = render_case(
        rubrik="R", metadata="Svårighetsgrad Grund, cirka 10 minuter",
        scenariotext="T", kalla="Appens rättsfall",
    )
    assert "Svårighetsgrad Grund, cirka 10 minuter. Appens rättsfall" in html_ut


def test_vagrat_stepper_har_egen_klass():
    assert 'class="jok-rnts vagrat"' in render_rnts_steg(
        (("Norm", RNTS_STATUS_PAGAR),), vagrat=True
    )


# --- T10: quizfliken -----------------------------------------------------------


def _quiz_ritat(
    monkeypatch: pytest.MonkeyPatch, resultat: tuple[int, int], klar: bool = False
) -> dict[str, list]:
    """Kör _rendera_quiz med en fråga och samla markdown, success och tutoranrop."""
    import streamlit as st

    ritat: dict[str, list] = {"markdown": [], "success": [], "tutor": [], "ramar": []}
    session = {f"quiz_klart_test_{_DUMMY_FRAGA.id}": True} if klar else {}
    monkeypatch.setattr(st, "html", lambda s: None)
    monkeypatch.setattr(st, "session_state", session)
    monkeypatch.setattr(st, "markdown", lambda s, **k: ritat["markdown"].append(s))
    monkeypatch.setattr(st, "success", lambda s, **k: ritat["success"].append(s))
    monkeypatch.setattr(st, "error", lambda *a, **k: None)
    monkeypatch.setattr(st, "caption", lambda *a, **k: None)
    monkeypatch.setattr(st, "divider", lambda: ritat["ramar"].append("avdelare"))
    monkeypatch.setattr(
        st, "container", lambda *a, **k: ritat["ramar"].append(k) or contextlib.nullcontext()
    )
    monkeypatch.setattr(st, "radio", lambda *a, **k: 0 if klar else None)
    monkeypatch.setattr(st, "button", lambda *a, **k: False)
    monkeypatch.setattr(modulvy, "modulresultat", lambda modul: resultat)
    monkeypatch.setattr(modulvy, "_lagrum_chip_rad", lambda *a: None)
    monkeypatch.setattr(modulvy, "tutorknapp", lambda **k: ritat["tutor"].append(k))
    modul = Modulscenarier(modul="test", case=(), flervalsfragor=(_DUMMY_FRAGA,), lagrumsjakt=())
    modulvy._rendera_quiz(modul)
    return ritat


def test_quiz_utan_svar_visar_ingen_resultatrad(monkeypatch):
    ritat = _quiz_ritat(monkeypatch, (0, 0))
    assert not any("besvarade" in m for m in ritat["markdown"])


def test_quiz_efter_svar_visar_framsteg(monkeypatch):
    ritat = _quiz_ritat(monkeypatch, (1, 1))
    assert "1 av 1 besvarade, 1 rätt" in ritat["markdown"]


def test_quizfragor_ligger_i_ramar_utan_avdelare(monkeypatch):
    ritat = _quiz_ritat(monkeypatch, (0, 0))
    assert "avdelare" not in ritat["ramar"]
    assert {"border": True} in ritat["ramar"]


def test_ratt_svar_utan_utropstecken_och_sekundar_tutor(monkeypatch):
    ritat = _quiz_ritat(monkeypatch, (1, 1), klar=True)
    assert ritat["success"] and ritat["success"][0].startswith("Rätt svar.")
    assert "!" not in ritat["success"][0]
    assert ritat["tutor"][0]["primar"] is False


def test_quizframsteg():
    assert modulvy.quizframsteg(2, 3, 8) == "3 av 8 besvarade, 2 rätt"


# --- T12: startsidans stat-rad och metodrad ------------------------------------


def test_stat_rad_ritar_ett_block_per_post():
    from utils.ui import stat_rad

    html_ut = stat_rad((("3", "moduler påbörjade"), ("5 av 7", "rätt på quiz")))
    assert html_ut.count('class="jok-stat"') == 2
    assert '<div class="tal">5 av 7</div>' in html_ut


def test_stat_rad_escapar():
    from utils.ui import stat_rad

    html_ut = stat_rad((("<b>1</b>", "<script>x</script>"),))
    assert "<script>" not in html_ut and "<b>" not in html_ut


def test_metodraden_ar_text_och_inte_lankar():
    from utils.rnts import RNTS_STEG
    from utils.ui import pipeline_steps

    html_ut = pipeline_steps(list(RNTS_STEG))
    assert "<a " not in html_ut and "<button" not in html_ut
    for steg in RNTS_STEG:
        assert steg in html_ut


# --- T14: Rättskartans texter ----------------------------------------------------


def test_kartans_texter_saknar_kursord_och_et_tecken():
    """Appen undviker kursord och "&" i löptext; kartans etiketter följer det."""
    import pathlib

    import utils.kraftgraf_ui
    import utils.taxonomi_ui

    kallor = [
        pathlib.Path(utils.taxonomi_ui.__file__).read_text(encoding="utf-8"),
        pathlib.Path(utils.kraftgraf_ui.__file__).read_text(encoding="utf-8"),
        (pathlib.Path(utils.taxonomi_ui.__file__).parent / "static" / "kraftgraf.js")
        .read_text(encoding="utf-8"),
    ]
    for kalla in kallor:
        assert '"Kurslag' not in kalla
        assert "rätt & EU-rätt" not in kalla
    assert "Internationell rätt och EU-rätt" in kallor[0]
    assert "Lag i appens register" in kallor[0]


# --- T15: Kunskapskartans legend -------------------------------------------------


def test_kunskapskartans_legend_ar_fargrutor_i_grafens_farger():
    from utils.graf_ui import _FARGER, legend_html

    html_ut = legend_html()
    assert html_ut.count('class="jok-swatch"') == len(_FARGER)
    for f in _FARGER.values():
        assert f["bg"] in html_ut
    for etikett in ("Lagrum", "Rättsfall", "Modul"):
        assert etikett in html_ut

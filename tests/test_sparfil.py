"""Tester för att spara framstegen som en fil och öppna dem igen."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from utils.bevara import minns
from utils.export import CASE_NYCKEL
from utils.navigation import SENAST_BESOKT_NYCKEL
from utils.obsidian import ANALYS_NYCKEL
from utils.prompts import MAX_TECKEN_PER_FALT
from utils.quiz import RESULTAT_NYCKEL
from utils.sparfil import (
    FEL_FORMAT,
    FEL_SKADAD,
    FEL_STORLEK,
    FEL_VERSION,
    MAX_BYTE,
    RNTS_NYCKLAR,
    Filfel,
    Framsteg,
    Jaktpost,
    Quizpost,
    Rattsfallspost,
    innehallstext,
    las_fil,
    modulerna,
    oppna,
    samla,
    till_fil,
)

APP = str(Path(__file__).resolve().parent.parent / "streamlit_app.py")
IDAG = date(2026, 12, 25)
MODUL = next(m for m in modulerna() if m.modul == "Avtalsrätt")
CASE = MODUL.case[0]
FRAGA = MODUL.flervalsfragor[0]
JAKT = MODUL.lagrumsjakt[0]


def _session() -> dict:
    """En session med ett färdigt fall, ett quizsvar och en jaktuppgift."""
    session: dict = {f"rnts_{CASE.id}_{k}": f"mitt svar om {k}" for k in RNTS_NYCKLAR}
    session |= {
        f"facit_upplast_case_Avtalsrätt_{CASE.id}": True,
        f"quiz_val_Avtalsrätt_{FRAGA.id}": 0,
        f"quiz_klart_Avtalsrätt_{FRAGA.id}": True,
        RESULTAT_NYCKEL: {"Avtalsrätt": {FRAGA.id: False}},
        f"jakt_svar_Avtalsrätt_{JAKT.id}": "4 § AvtL",
        f"jakt_rattad_Avtalsrätt_{JAKT.id}": True,
        CASE_NYCKEL: {"Avtalsrätt": {CASE.id: True}},
        SENAST_BESOKT_NYCKEL: "Avtalsrätt",
    }
    minns(session)
    return session


def _fil(**andrat) -> bytes:
    innehall = json.loads(till_fil(samla(_session(), IDAG)))
    return json.dumps(innehall | andrat).encode("utf-8")


# --- Spara och öppna ------------------------------------------------------------


def test_falten_ar_desamma_som_i_ovningen():
    from utils.modulvy import RNTS_FALT

    assert RNTS_NYCKLAR == tuple(nyckel for nyckel, _e, _h in RNTS_FALT)


def test_det_som_sparas_kommer_tillbaka():
    framsteg = samla(_session(), IDAG)
    assert (len(framsteg.rattsfall), len(framsteg.quiz), len(framsteg.jakt)) == (1, 1, 1)

    ny: dict = {}
    oppna(ny, las_fil(till_fil(framsteg)))
    minns(ny)

    assert samla(ny, IDAG) == framsteg
    assert ny[CASE_NYCKEL] == {"Avtalsrätt": {CASE.id: True}}
    assert ny[RESULTAT_NYCKEL] == {"Avtalsrätt": {FRAGA.id: False}}
    assert ny[ANALYS_NYCKEL][("Avtalsrätt", CASE.id)].case == CASE
    assert ny[SENAST_BESOKT_NYCKEL] == "Avtalsrätt"


def test_paborjat_fall_sparas_men_blir_inte_genomfort():
    session: dict = {f"rnts_{CASE.id}_norm": "4 § AvtL"}
    minns(session)
    ny: dict = {}
    oppna(ny, las_fil(till_fil(samla(session, IDAG))))
    assert ny[CASE_NYCKEL] == {}
    assert ny[ANALYS_NYCKEL] == {}
    assert samla(ny, IDAG).rattsfall[0].svar["norm"] == "4 § AvtL"


def test_tom_session_har_inget_att_spara():
    assert not samla({}, IDAG)


def test_filen_innehaller_inget_facit():
    text = till_fil(samla(_session(), IDAG)).decode("utf-8")
    assert CASE.facit.slutsats not in text
    assert "facit_lagrum" not in text


def test_genererat_fall_sparas_inte_och_lamnas_i_sessionen():
    session = _session()
    session["rnts_avtalsratt-gen-1_norm"] = "36 § AvtL"
    session[CASE_NYCKEL]["Avtalsrätt"]["avtalsratt-gen-1"] = True
    minns(session)
    assert b"gen-1" not in till_fil(samla(session, IDAG))

    oppna(session, Framsteg(IDAG))
    assert session["rnts_avtalsratt-gen-1_norm"] == "36 § AvtL"
    assert session[CASE_NYCKEL] == {"Avtalsrätt": {"avtalsratt-gen-1": True}}


def test_oppna_ersatter_det_som_fanns():
    session = _session()
    fil = Framsteg(IDAG, jakt=(Jaktpost("Avtalsrätt", JAKT.id, "36 § AvtL"),))
    oppna(session, fil)
    minns(session)
    assert samla(session, IDAG).jakt == fil.jakt
    assert not samla(session, IDAG).rattsfall
    assert not samla(session, IDAG).quiz


# --- Kontrollen av filen --------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "fel"),
    [
        (b"", FEL_FORMAT),
        (b"\xff\xfe\x00", FEL_FORMAT),
        (b"PK\x03\x04", FEL_FORMAT),
        (b"[]", FEL_FORMAT),
        (b"{}", FEL_FORMAT),
        (b"[" * 200_000, FEL_FORMAT),
        (b'{"format": ' + b"9" * 10_000 + b"}", FEL_FORMAT),
        (b" " * (MAX_BYTE + 1), FEL_STORLEK),
        (_fil(version=2), FEL_VERSION),
        (_fil(version=True), FEL_SKADAD),
        (_fil(version="1"), FEL_SKADAD),
        (_fil(sparad="i går"), FEL_SKADAD),
        (_fil(sparad=None), FEL_SKADAD),
        (_fil(senast_besokt=1), FEL_SKADAD),
        (_fil(rattsfall={}), FEL_SKADAD),
        (_fil(quiz=None), FEL_SKADAD),
        (_fil(lagrumsjakt=["x"]), FEL_SKADAD),
        (_fil(rattsfall=[{"modul": "Avtalsrätt", "id": CASE.id}]), FEL_SKADAD),
    ],
    # Utan egna namn blir hela filinnehållet testets namn.
    ids=range(18),
)
def test_felaktig_fil_stoppas(data: bytes, fel: str):
    with pytest.raises(Filfel) as info:
        las_fil(data)
    assert str(info.value) == fel


@pytest.mark.parametrize(
    ("lista", "falt", "varde"),
    [
        ("rattsfall", "svar", {"norm": "bara ett fält"}),
        ("rattsfall", "facit_visat", "ja"),
        ("quiz", "ratt", 1),
        ("quiz", "svar", ["a"]),
        ("quiz", "id", 5),
        ("lagrumsjakt", "rattad", None),
        ("lagrumsjakt", "svar", "x" * (MAX_TECKEN_PER_FALT + 1)),
        ("lagrumsjakt", "svar", "\ud800"),
        # En okänd övning ursäktar inte ett skadat fält.
        ("lagrumsjakt", "modul", {"namn": "Avtalsrätt"}),
    ],
    ids=range(9),
)
def test_skadat_falt_stoppar_hela_filen(lista: str, falt: str, varde: object):
    innehall = json.loads(_fil())
    innehall[lista][0][falt] = varde
    with pytest.raises(Filfel, match="skadad"):
        las_fil(json.dumps(innehall).encode("utf-8"))


def test_samma_ovning_tva_ganger_ar_ett_fel():
    post = json.loads(_fil())["quiz"][0]
    with pytest.raises(Filfel):
        las_fil(_fil(quiz=[post, post]))


def test_okanda_ovningar_hoppas_over_och_raknas():
    innehall = json.loads(_fil())
    innehall["rattsfall"][0]["id"] = "borttaget"
    innehall["quiz"][0]["svar"] = "ett alternativ som har skrivits om"
    innehall["lagrumsjakt"][0]["modul"] = "Rymdrätt"
    innehall["senast_besokt"] = "Rymdrätt"
    framsteg = las_fil(json.dumps(innehall).encode("utf-8"))
    assert not framsteg
    assert framsteg.okanda == 3
    assert framsteg.senast == ""


def test_styrtecken_tas_bort_men_radbrytningar_finns_kvar():
    innehall = json.loads(_fil())
    innehall["lagrumsjakt"][0]["svar"] = "4 §\x00\x1b\nAvtL"
    framsteg = las_fil(json.dumps(innehall).encode("utf-8"))
    assert framsteg.jakt[0].svar == "4 §\nAvtL"


def test_en_full_fil_ryms_i_storleksgransen():
    """Allt ifyllt till bristningsgränsen, med tecken som tar fyra byte."""
    full = "\U00020000" * MAX_TECKEN_PER_FALT
    framsteg = Framsteg(
        IDAG,
        rattsfall=tuple(
            Rattsfallspost(m.modul, c.id, dict.fromkeys(RNTS_NYCKLAR, full))
            for m in modulerna()
            for c in m.case
        ),
        quiz=tuple(
            Quizpost(m.modul, f.id, f.alternativ[0].text, True)
            for m in modulerna()
            for f in m.flervalsfragor
        ),
        jakt=tuple(
            Jaktpost(m.modul, j.id, full) for m in modulerna() for j in m.lagrumsjakt
        ),
    )
    assert las_fil(till_fil(framsteg)) == framsteg


def test_innehallstext():
    framsteg = samla(_session(), IDAG)
    assert innehallstext(framsteg) == (
        "1 rättsfall, 1 quizsvar och 1 svar i lagrumsjakten"
    )
    assert innehallstext(Framsteg(IDAG, quiz=framsteg.quiz)) == "1 quizsvar"


# --- Genom appen ----------------------------------------------------------------


def test_filen_oppnas_i_appen_och_syns_i_ovningen():
    """Hela vägen: fil på startsidan, sedan samma svar i modulens fält."""
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.file_uploader[0].upload("framsteg.json", _fil(), "application/json").run()
    assert not at.exception
    knapp = next(b for b in at.button if b.label == "Öppna framstegen")
    knapp.click().run()
    assert not at.exception
    assert any("Öppnat: 1 rättsfall" in s.value for s in at.success)

    at.switch_page("sidor/2_Avtalsratt.py").run()
    assert not at.exception
    assert at.text_area(key=f"rnts_{CASE.id}_norm").value == "mitt svar om norm"
    assert at.radio(key=f"quiz_val_Avtalsrätt_{FRAGA.id}").value == 0
    assert at.text_input(key=f"jakt_svar_Avtalsrätt_{JAKT.id}").value == "4 § AvtL"


def test_trasig_fil_andrar_inget_i_appen():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.file_uploader[0].upload("annat.json", b"{}", "application/json").run()
    assert not at.exception
    assert [e.value for e in at.error] == [f"{FEL_FORMAT} Inget har ändrats."]
    assert "Öppna framstegen" not in [b.label for b in at.button]

"""Tester för minnet som låter övningsfälten överleva ett sidbyte."""

from __future__ import annotations

from utils.bevara import MINNE_NYCKEL, aterstall, minns


def test_text_overlever_att_streamlit_glommer_faltet():
    session: dict = {"rnts_a1_norm": "4 § AvtL"}
    minns(session)
    del session["rnts_a1_norm"]  # det Streamlit gör när sidan inte ritar fältet
    minns(session)
    aterstall(session, "rnts_a1_norm")
    assert session["rnts_a1_norm"] == "4 § AvtL"


def test_ett_tomt_falt_forblir_tomt():
    """Den som har raderat sin text ska inte få tillbaka den."""
    session: dict = {"rnts_a1_norm": "utkast"}
    minns(session)
    session["rnts_a1_norm"] = ""
    minns(session)
    del session["rnts_a1_norm"]
    aterstall(session, "rnts_a1_norm")
    assert session["rnts_a1_norm"] == ""


def test_nyare_text_skrivs_aldrig_over():
    session: dict = {"rnts_a1_norm": "gammal"}
    minns(session)
    session["rnts_a1_norm"] = "ny"
    aterstall(session, "rnts_a1_norm")
    assert session["rnts_a1_norm"] == "ny"


def test_forsta_quizalternativet_bevaras():
    """Alternativ 0 är ett svar, inte ett tomt värde."""
    session: dict = {"quiz_val_Avtalsrätt_q1": 0, "quiz_val_Avtalsrätt_q2": None}
    minns(session)
    assert session[MINNE_NYCKEL] == {"quiz_val_Avtalsrätt_q1": 0}


def test_bara_ovningsfalten_kopieras():
    session: dict = {"gen_niva_avtalsratt": "Grund", "facit_upplast_x": True}
    minns(session)
    assert session[MINNE_NYCKEL] == {}
    aterstall(session, "gen_niva_koprätt")
    assert "gen_niva_koprätt" not in session

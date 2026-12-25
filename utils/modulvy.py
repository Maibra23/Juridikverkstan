"""Delad modulsidevy: Rättsfall, Quiz och Lagrumsjakt.

Varje modulsida i sidor/ är ett tunt skal som bara anropar
rendera_modulsida(...). Själva innehållet (tre flikar med RNTS-
formulär, deterministiskt rättad quiz och lagrumsjakt) bor här så att alla
moduler delar exakt samma flöde.

Rättsfallsfliken kan visa antingen appens kuraterade fall eller ett
nygenererat fall från utils.generator, på studentens knapptryck.

Verifieringsprincip: Normfältet och lagrumsjakten rättas deterministiskt med
utils.lagrum INNAN någon LLM alls anropas. Tutorn (utils.tutor) körs endast
på uttryckligt knapptryck och dess svar renderas med verifierade lagrumschips.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Mapping

import streamlit as st

from utils.bevara import aterstall
from utils.export import registrera_case_genomford
from utils.generator import generera_case
from utils.lagrum import (
    STATUS_OKAND_LAG,
    STATUS_VERIFIERAD,
    extrahera_lagrum,
    lagen_nu_url,
    validera_lagrum,
)
from utils.lagtext import hamta_paragraftext, hamta_tidigare_lydelse
from utils.navigation import rubrikkedja
from utils.obsidian import registrera_case_analys
from utils.prompts import MAX_TECKEN_PER_FALT, build_case_prompt, build_quiz_prompt
from utils.quiz import (
    modulresultat,
    ratta_flervalsfraga,
    ratta_lagrumsjakt,
    registrera_mc_svar,
)
from utils.rnts import RNTS_STEG, tranar_etikett
from utils.scenarier import (
    Case,
    Flervalsfraga,
    Lagrumsjakt,
    Modulscenarier,
    granskningstext,
    ladda_modul,
)
from utils.svarighetsgrad import STANDARDNIVA, SVARIGHETSNIVAER, etikett_for
from utils.texter import kedja_etikett
from utils.tutor import tutorknapp
from utils.ui import (
    RNTS_STATUS_BEHOVER_MER,
    RNTS_STATUS_EJ_PABORJAD,
    RNTS_STATUS_GODKAND,
    RNTS_STATUS_PAGAR,
    footer_note,
    hero,
    render_case,
    render_info,
    render_lagrum_chip,
    render_paragraf,
    render_rnts_steg,
    render_tranar,
    render_varning,
)

# Etiketterna kommer ur utils.rnts.RNTS_STEG så att stegens namn står på exakt
# ett ställe i projektet. Normfältet bär ett tillägg eftersom formen ("4 § AvtL")
# är det studenten oftast fastnar på.
RNTS_FALT = (
    ("rattsfragan", RNTS_STEG[0], "Vilken rättslig fråga ska besvaras?"),
    ("norm", f"{RNTS_STEG[1]} (ange lagrum)", "T.ex. 4 § AvtL eller 2 kap. 1 § SkL"),
    ("tillampning", RNTS_STEG[2], "Hur tillämpas normen på omständigheterna?"),
    ("slutsats", RNTS_STEG[3], "Vad blir svaret på rättsfrågan?"),
)

# Etikett -> nyckel för svårighetsväljaren. Nycklarna ägs av utils.svarighetsgrad.
_SVARIGHET_NYCKEL_FOR = {etikett: nyckel for nyckel, etikett in SVARIGHETSNIVAER}


def svarighetsvaljare(key: str) -> str:
    """Rendera svårighetsväljaren och returnera vald nivås nyckel.

    Delas av modulsidorna och Kunskapsutmaningen så att väljaren ser likadan ut
    överallt och alltid ger en kanonisk nyckel (grund/medel/avancerad). Sätts
    före genereringsknappen: nivån ska vara vald innan fallet skapas.
    """
    val = st.segmented_control(
        "Svårighetsgrad",
        options=[etikett for _, etikett in SVARIGHETSNIVAER],
        default=etikett_for(STANDARDNIVA),
        key=key,
        help="Styr hur svårt det genererade fallet blir. Väljs innan du "
        "genererar.",
    )
    # segmented_control returnerar None om studenten avmarkerar valet.
    if val is None:
        return STANDARDNIVA
    return _SVARIGHET_NYCKEL_FOR.get(val, STANDARDNIVA)


# --- Publik ingång ----------------------------------------------------------


def rendera_modulsida(filnamn: str, titel: str, undertitel: str = "") -> None:
    """Rendera en komplett modulsida från en scenariofil.

    ``filnamn`` är scenariofilens namn utan suffix, t.ex. "avtalsratt".
    ``titel``/``undertitel`` visas i sidhuvudet. CSS och sidopanel injiceras
    centralt av streamlit_app.py och upprepas inte här.
    """
    eyebrow = _modul_eyebrow(titel, undertitel)
    try:
        modul = ladda_modul(filnamn)
    except Exception as exc:  # noqa: BLE001 (vi vill visa ett vänligt fel i UI:t)
        st.html(hero(eyebrow=eyebrow, title=titel, lead=""))
        render_varning(
            f"Kunde inte läsa övningsinnehållet för modulen ({exc}). "
            "Kontrollera scenariofilen."
        )
        st.html(footer_note())
        return

    st.html(hero(eyebrow=eyebrow, title=titel, lead=_ingress(modul)))

    if not (modul.case or modul.flervalsfragor or modul.lagrumsjakt):
        render_varning(
            "Den här modulen har inget övningsinnehåll ännu. Kom tillbaka senare."
        )
        st.html(footer_note())
        return

    flik_case, flik_quiz, flik_jakt = st.tabs(["Rättsfall", "Quiz", "Lagrumsjakt"])
    with flik_case:
        _rendera_rattsfall(filnamn, modul)
    with flik_quiz:
        _rendera_quiz(modul)
    with flik_jakt:
        _rendera_lagrumsjakt(modul)

    st.html(footer_note())


def _modul_eyebrow(titel: str, undertitel: str = "") -> str:
    """Rubrikraden ovanför modulens titel: var modulen sitter i rättssystemet.

    "CIVILRÄTT / FÖRMÖGENHETSRÄTT / KONTRAKTSRÄTT" ovanför "Avtalsrätt" säger
    mer än "AVTALSRÄTT" ovanför "Avtalsrätt". Kedjan härleds ur
    navigeringsträdet. Ett sista led som bara upprepar titeln (Personrätt är
    både grupp och modul) tas bort. Okänd titel ger undertiteln som förut.
    """
    kedja = list(rubrikkedja(titel))
    if kedja and kedja[-1].casefold() == titel.casefold():
        kedja.pop()
    if not kedja:
        return undertitel or "MODUL"
    return kedja_etikett([d.upper() for d in kedja])


def _ingress(modul: Modulscenarier) -> str:
    """Modulsidans ingress: modulens egen mening, annars en generell.

    Fallbacken är avsiktligt generell men säger något som gäller: att varje
    lagrum verifieras. Har modulen en egen ingress i data/scenarier väger den
    tyngre, eftersom en mening som är sann för alla moduler inte informerar om
    någon av dem.
    """
    if modul.ingress:
        return modul.ingress
    return (
        "Läs scenariot, skriv din egen RNTS-analys och be tutorn granska den. "
        "Varje lagrum du och tutorn anger kontrolleras mot appens lagrumsregister."
    )


# --- Flik 1: Rättsfall (RNTS-formulär) --------------------------------------


def _rendera_rattsfall(filnamn: str, modul: Modulscenarier) -> None:
    """Rättsfallsfliken: ett nygenererat fall, eller appens kuraterade.

    Studenten kan begära ett helt nytt, fiktivt rättsfall inom modulens
    rättsområde. Varje lagrum i facit verifieras mot lagrumsregistret innan
    fallet visas; misslyckas det faller vi tillbaka på ett kuraterat fall
    (utils.generator). Generering sker endast på knapptryck, aldrig
    automatiskt vid rerun (PRD 5.3): Streamlit kör om skriptet vid varje
    tangenttryck i RNTS-fälten, och ett fall som bytts ut mitt i skrivandet
    vore obrukbart.
    """
    if not modul.case:
        render_info("Inga rättsfall i den här modulen ännu.")
        return

    st.html(render_tranar(tranar_etikett("rattsfall")))

    n_case = f"gen_case_{filnamn}"
    n_notis = f"gen_notis_{filnamn}"
    n_kalla = f"gen_kalla_{filnamn}"
    n_raknare = f"gen_raknare_{filnamn}"

    # Valet av rättsfall och generatorn delar en rad ovanför uppslaget
    # (design_system.md 4, Case-vyn): fallet, beskedet om hur det kom till och
    # analysen följer sedan i läsordning. Platsen för väljaren reserveras här men
    # fylls först när knapparna har hanterats, så att ett klick på "Visa appens
    # rättsfall" syns direkt.
    hade_genererat = n_case in st.session_state
    with st.container(
        key="fallval", horizontal=True, vertical_alignment="bottom", gap="medium"
    ):
        valjarplats = st.container(key="fallval_egna")
        with st.container(
            key="fallval_nytt", horizontal=True, vertical_alignment="bottom"
        ):
            niva = svarighetsvaljare(f"gen_niva_{filnamn}")
            generera = st.button(
                "Generera nytt rättsfall",
                key=f"gen_knapp_{filnamn}",
                help="Skapar ett nytt, fiktivt fall inom modulens rättsområde. "
                "Varje lagrum i facit kontrolleras mot appens lagrumsregister.",
            )
            # Knappen visas bara när det finns något att gå tillbaka från,
            # i stället för att stå inaktiv i normalfallet.
            tillbaka = hade_genererat and st.button(
                "Visa appens rättsfall",
                key=f"kur_knapp_{filnamn}",
            )

    if tillbaka:
        for nyckel in (n_case, n_notis, n_kalla):
            st.session_state.pop(nyckel, None)

    if generera:
        with st.spinner("Genererar ett nytt rättsfall och kontrollerar lagrummen …"):
            resultat = generera_case(filnamn, svarighetsgrad=niva)
        # Unikt id per generering så att RNTS-formuläret börjar tomt.
        raknare = st.session_state.get(n_raknare, 0) + 1
        st.session_state[n_raknare] = raknare
        st.session_state[n_case] = dataclasses.replace(
            resultat.case, id=f"{filnamn}-gen-{raknare}"
        )
        st.session_state[n_kalla] = resultat.kalla
        st.session_state[n_notis] = resultat.notis
        # Kontrollerna ovan ritades innan fallet fanns. En omkörning ritar
        # om dem med "Visa appens rättsfall" på plats. Fallet ligger i
        # sessionen, så omkörningen genererar inget nytt.
        st.rerun()

    genererat = st.session_state.get(n_case)
    if genererat is not None:
        notis = st.session_state.get(n_notis)
        if notis:
            render_varning(notis)
        elif st.session_state.get(n_kalla) == "genererad":
            st.success(
                "Nytt rättsfall genererat och grundat mot appens lagrum. "
                "Skriv din RNTS-analys och be tutorn granska den."
            )
        rendera_case_ovning(
            modul.modul, genererat, kalla=st.session_state.get(n_kalla, "")
        )
        return

    rubriker = [c.rubrik for c in modul.case]
    valnyckel = f"case_val_{modul.modul}"
    aterstall(st.session_state, valnyckel)
    with valjarplats:
        val = st.selectbox("Välj rättsfall", options=rubriker, key=valnyckel)
    case = next(c for c in modul.case if c.rubrik == val)

    rendera_case_ovning(modul.modul, case, kalla=KALLA_KURATERAD)


KALLA_KURATERAD = "kuraterad"
KALLA_GENERERAD = "genererad"  # samma värde som utils.generator sätter


def kalla_text(kalla: str) -> str:
    """Källraden på scenariokortet för ett fall med källan ``kalla``.

    Bara ett fall som generatorn faktiskt skapat och grundat kallas genererat.
    Generatorns reservfall ("fallback") är ett av appens egna fall och märks
    som ett sådant. Tom källa ger ingen rad.
    """
    if not kalla:
        return ""
    if kalla == KALLA_GENERERAD:
        return "Genererat rättsfall, lagrum kontrollerade mot registret"
    return "Appens rättsfall"


def rendera_case_ovning(modul: str, case: Case, kalla: str = "") -> None:
    """Rendera ett rättsfall som RNTS-övning: kort, formulär, tutor och facit.

    Delas av modulsidorna och Kunskapsutmaningen (utils.generator) så att både
    kuraterade och genererade fall får exakt samma flöde och verifiering.
    ``modul`` är modulens visningsnamn (används för framsteg och Obsidianexport).
    ``kalla`` är fallets källa (se kalla_text) och visas på scenariokortet.
    """
    # Ett uppslag på bred skärm: fallet på vänster sida, steppern och fälten på
    # höger, så att studenten ser faktan medan hen skriver. När boken blir för
    # smal för två läsbara sidor staplas de i samma ordning (utils/bok.py).
    with st.container(key="uppslag"):
        kol_fall, kol_analys = st.columns(2, gap=None)
    with kol_fall, st.container(key="vanstersida"):
        st.html(
            render_case(
                rubrik=case.rubrik,
                # etikett_for, inte det råa fältet: kuraterad data bär den äldre
                # stavningen "svar", och den ska inte visas för studenten.
                metadata=(
                    f"Svårighetsgrad {etikett_for(case.svarighetsgrad)}, "
                    f"cirka {case.uppskattad_tid_min} minuter"
                ),
                scenariotext=case.scenariotext,
                kalla=kalla_text(kalla),
            )
        )
        # Lagtexten fylls när Normfältet är ritat. Den visar bara paragrafer som
        # studenten själv har angett: annars vore uppslaget ett facit.
        lagplats = st.container(key="lagtext_bred")
    with kol_analys, st.container(key="hogersida"):
        # Steppern står ovanför fälten men beror på deras innehåll, så platsen
        # reserveras först och fylls när fälten är ritade.
        stegplats = st.container()
        svar = _rnts_formular(case)
        with stegplats:
            st.html(render_rnts_steg(_rnts_statusar(svar), vagrat=True))
        with lagplats:
            _uppslagna_paragrafer(svar.get("norm", ""))
        _tutor_och_facit(modul, case, svar)


# Så många paragrafer får plats bredvid fallet utan att tränga undan det.
MAX_PARAGRAFER = 3


def verifierade_paragrafer(norm_text: str) -> list[tuple[str, str]]:
    """(lagrum, lagtext) för varje verifierat lagrum i Normfältet, en gång var."""
    paragrafer: dict[str, str] = {}
    for ref in extrahera_lagrum(norm_text or ""):
        if validera_lagrum(ref) != STATUS_VERIFIERAD:
            continue
        text = hamta_paragraftext(ref)
        # Samma paragraf kan skrivas på flera sätt ("36 § AvtL", "36 § avtalslagen").
        if text and text not in paragrafer.values():
            paragrafer[ref.ra] = text
    return list(paragrafer.items())


def _uppslagna_paragrafer(norm_text: str) -> None:
    """Lagtexten för de verifierade lagrum studenten har skrivit i Normfältet."""
    paragrafer = verifierade_paragrafer(norm_text)
    for ra, text in paragrafer[:MAX_PARAGRAFER]:
        st.html(render_paragraf(ra, text, hamta_tidigare_lydelse(ra)))
    if len(paragrafer) > MAX_PARAGRAFER:
        st.caption(
            f"Lagtexten visas för de {MAX_PARAGRAFER} första av dina "
            f"{len(paragrafer)} lagrum. Övriga läser du via länkarna vid Norm."
        )


def _tutor_och_facit(modul: str, case: Case, svar: dict[str, str]) -> None:
    """Registrera fallet, och rita tutorknappen och facit under analysen."""
    # Ett rättsfall räknas som genomfört när hela RNTS-analysen är ifylld
    # (deterministiskt, ingen LLM krävs). Läses av framstegsvyn och exporten.
    if all((svar.get(nyckel) or "").strip() for nyckel, _e, _h in RNTS_FALT):
        registrera_case_genomford(modul, case.id)
        # Fånga hela analysen för Obsidianexporten (studentens RNTS-svar + facit).
        registrera_case_analys(modul, case, svar)

    st.caption(
        "Tutorn granskar din analys steg för steg. Den skriver inte lösningen åt dig."
    )
    system_prompt, user_prompt = build_case_prompt(case, svar)
    tutorknapp(
        nyckel=f"case_{modul}_{case.id}",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        etikett="Be tutorn granska min analys",
        underlag=tuple(case.facit.lagrum),
        reservhanvisning="Tryck på **Jag har försökt, visa facit** nedan så länge.",
        rubriker=RNTS_STEG,
    )

    # Facit efter försök, inte före: en jämförelse är bara lärorik om studenten
    # har något eget att jämföra med.
    if _rendera_facitgrind(f"case_{modul}_{case.id}"):
        with st.expander("Facit (utan tutor)", expanded=True):
            _rendera_facit(case)


def _rnts_formular(case: Case) -> dict[str, str]:
    """Rita RNTS-fälten och returnera studentens svar som en dict."""
    svar: dict[str, str] = {}
    for nyckel, etikett, hjalp in RNTS_FALT:
        faltnyckel = f"rnts_{case.id}_{nyckel}"
        aterstall(st.session_state, faltnyckel)
        varde = st.text_area(
            etikett,
            key=faltnyckel,
            placeholder=hjalp,
            height=90,
            max_chars=MAX_TECKEN_PER_FALT,
        )
        svar[nyckel] = varde
        if nyckel == "norm":
            _norm_feedback(varde)
            # När sidorna staplas ligger vänstersidan ovanför fälten. Lagtext där
            # skulle knuffa bort fältet studenten skriver i, så då visas den här i
            # stället. utils/bok.py visar alltid exakt en av de två platserna.
            with st.container(key="lagtext_smal"):
                _uppslagna_paragrafer(varde)
    return svar


def _rnts_statusar(svar: dict[str, str]) -> tuple[tuple[str, str], ...]:
    """Deterministisk status per RNTS-steg utifrån studentens ifyllda fält.

    Tomt fält = ej påbörjad, ifyllt = under arbete. Normfältet bedöms
    hårdare: alla lagrum verifierade = godkänd, annars behöver mer.
    """
    statusar = []
    for nyckel, etikett, _hjalp in RNTS_FALT:
        text = (svar.get(nyckel) or "").strip()
        if not text:
            status = RNTS_STATUS_EJ_PABORJAD
        elif nyckel == "norm":
            refs = extrahera_lagrum(text)
            alla_ok = bool(refs) and all(
                validera_lagrum(r) == STATUS_VERIFIERAD for r in refs
            )
            status = RNTS_STATUS_GODKAND if alla_ok else RNTS_STATUS_BEHOVER_MER
        else:
            status = RNTS_STATUS_PAGAR
        statusar.append((etikett, status))
    return tuple(statusar)


def _norm_feedback(norm_text: str) -> None:
    """Validera Normfältets lagrum direkt (grönt/gult) innan LLM anropas."""
    refs = extrahera_lagrum(norm_text or "")
    if not refs:
        if (norm_text or "").strip():
            render_varning(
                "Inget giltigt lagrum hittades i Normfältet. Skriv på formen "
                "\"4 § AvtL\" eller \"2 kap. 1 § SkL\"."
            )
        return

    chips = []
    ovarifierade = 0
    for ref in refs:
        status = validera_lagrum(ref)
        verifierad = status == STATUS_VERIFIERAD
        if not verifierad:
            ovarifierade += 1
        chips.append(
            render_lagrum_chip(
                ref=ref.ra,
                url=lagen_nu_url(ref) if verifierad else None,
                verifierad=verifierad,
            )
        )
    st.html('<div class="jok-pipeline">' + "".join(chips) + "</div>")
    if ovarifierade:
        render_varning(
            "Minst ett lagrum i Normfältet kunde inte verifieras mot appens "
            "lagrumslista. Kontrollera det mot lagen.nu innan du bygger vidare."
        )


def _rendera_facit(case: Case) -> None:
    """Deterministisk RNTS-facit, helt utan LLM."""
    st.markdown(f"**Rättsfrågan.** {case.facit.rattsfraga}")

    st.markdown("**Norm.**")
    chips = []
    for ref in case.facit.lagrum:
        status = validera_lagrum(ref)
        verifierad = status == STATUS_VERIFIERAD
        chips.append(
            render_lagrum_chip(
                ref=ref,
                url=lagen_nu_url(ref) if verifierad else None,
                verifierad=verifierad,
            )
        )
    if chips:
        st.html('<div class="jok-pipeline">' + "".join(chips) + "</div>")

    st.markdown("**Tillämpning.**")
    for punkt in case.facit.tillampningspunkter:
        st.markdown(f"- {punkt}")

    st.markdown(f"**Slutsats.** {case.facit.slutsats}")
    st.caption(granskningstext(case))


# --- Flik 2: Quiz -----------------------------------------------------------


def _rendera_quiz(modul: Modulscenarier) -> None:
    if not modul.flervalsfragor:
        render_info("Inga quizfrågor i den här modulen ännu.")
        return

    st.html(render_tranar(tranar_etikett("quiz")))

    # Framstegsraden står överst men räknas först efter frågorna, så att ett
    # svar som registreras i den här körningen syns direkt. Den visas först
    # när något är besvarat: "0 rätt av 0" före första svaret säger ingenting.
    framstegsplats = st.container()

    # Varje fråga i en egen ram i stället för avdelare mellan frågorna.
    for i, fraga in enumerate(modul.flervalsfragor, 1):
        with st.container(border=True):
            _rendera_quizfraga(modul.modul, i, fraga)

    ratt, besvarade = modulresultat(modul.modul)
    if besvarade:
        with framstegsplats:
            st.markdown(quizframsteg(ratt, besvarade, len(modul.flervalsfragor)))


def quizframsteg(ratt: int, besvarade: int, antal: int) -> str:
    """Quizflikens framstegsrad: "3 av 8 besvarade, 2 rätt"."""
    return f"{besvarade} av {antal} besvarade, {ratt} rätt"


def _rendera_quizfraga(modul: str, nr: int, fraga: Flervalsfraga) -> None:
    st.markdown(f"**Fråga {nr}.** {fraga.fraga}")
    alternativtexter = [a.text for a in fraga.alternativ]
    valnyckel = f"quiz_val_{modul}_{fraga.id}"
    aterstall(st.session_state, valnyckel)
    valt = st.radio(
        "Välj ett svar",
        options=list(range(len(fraga.alternativ))),
        format_func=lambda idx: alternativtexter[idx],
        index=None,
        key=valnyckel,
        label_visibility="collapsed",
    )

    svara = st.button("Svara", key=f"quiz_svara_{modul}_{fraga.id}")
    if svara:
        if valt is None:
            st.warning("Välj ett alternativ först.")
        else:
            res = ratta_flervalsfraga(fraga, valt)
            registrera_mc_svar(modul, fraga.id, res.korrekt)
            st.session_state[f"quiz_klart_{modul}_{fraga.id}"] = True

    if st.session_state.get(f"quiz_klart_{modul}_{fraga.id}") and valt is not None:
        res = ratta_flervalsfraga(fraga, valt)
        alt = fraga.alternativ[valt]
        if res.korrekt:
            st.success(f"Rätt svar. {res.forklaring}")
        else:
            ratt_text = fraga.alternativ[res.ratt_index].text
            st.error(f"Inte riktigt. {res.forklaring}")
            st.caption(f"Rätt svar: {ratt_text}")
        if alt.lagrum:
            _lagrum_chip_rad(alt.lagrum)

        system_prompt, user_prompt = build_quiz_prompt(fraga, alt)
        # Underlaget är alternativens egna lagrum: de är appens facit för
        # frågan och det enda tutorn ska röra sig inom.
        underlag = tuple(
            str(a.lagrum) for a in fraga.alternativ if getattr(a, "lagrum", None)
        )
        tutorknapp(
            nyckel=f"quiz_{modul}_{fraga.id}",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            etikett="Förklara med tutorn",
            knappnyckel=f"quiz_forklara_{modul}_{fraga.id}",
            underlag=underlag,
            reservhanvisning="Förklaringen till rätt svar står ovan.",
            primar=False,
        )


# --- Flik 3: Lagrumsjakt ----------------------------------------------------


def _rendera_lagrumsjakt(modul: Modulscenarier) -> None:
    if not modul.lagrumsjakt:
        render_info("Ingen lagrumsjakt i den här modulen ännu.")
        return

    st.html(render_tranar(tranar_etikett("lagrumsjakt")))

    st.caption(
        "Skriv vilket lagrum situationen handlar om. Rättningen kräver ingen tutor."
    )
    st.caption(
        "Paragraftecknet behövs inte: \"3 paragrafen skuldebrevslagen\" fungerar "
        "lika bra som \"3 § SkbrL\"."
    )
    # Varje uppgift i en egen ram, så att situation, svar och rättning läses
    # som en enhet.
    for i, jakt in enumerate(modul.lagrumsjakt, 1):
        with st.container(border=True):
            _rendera_jaktfraga(modul.modul, i, jakt)


def _jakt_ratta_nyckel(modul: str, jakt_id: str) -> str:
    """Sessionsnyckel som minns att studenten har rättat en jaktfråga."""
    return f"jakt_rattad_{modul}_{jakt_id}"


def facit_upplast(nyckel: str, session_state: Mapping[str, object] | Any) -> bool:
    """Har studenten uttryckligen valt att se facit för den här uppgiften?

    En grind, inte ett lås: ett klick räcker. Poängen är att facit inte ska vara
    gratis *innan* studenten försökt, eftersom generationseffekten är hela skälet
    att appen låter dem skriva själva först. Låset är per uppgift, så att ett
    öppnat facit inte avslöjar alla andra.
    """
    return bool(session_state.get(f"facit_upplast_{nyckel}"))


def _rendera_facitgrind(nyckel: str, rubrik: str = "Jag har försökt, visa facit") -> bool:
    """Rita upplåsningsknappen och returnera True när facit får visas."""
    if facit_upplast(nyckel, st.session_state):
        return True
    if st.button(rubrik, key=f"facit_knapp_{nyckel}"):
        st.session_state[f"facit_upplast_{nyckel}"] = True
        return True
    return False


def _rendera_jaktfraga(modul: str, nr: int, jakt: Lagrumsjakt) -> None:
    st.markdown(f"**{nr}.** {jakt.situation}")
    svarsnyckel = f"jakt_svar_{modul}_{jakt.id}"
    aterstall(st.session_state, svarsnyckel)
    svar = st.text_input(
        "Ditt lagrum",
        key=svarsnyckel,
        placeholder="T.ex. 4 § AvtL, 4 paragrafen avtalslagen eller 2 kap. 1 § SkL",
        max_chars=MAX_TECKEN_PER_FALT,
    )
    rattad_nyckel = _jakt_ratta_nyckel(modul, jakt.id)
    if st.button("Rätta", key=f"jakt_ratta_{modul}_{jakt.id}"):
        st.session_state[rattad_nyckel] = True

    # Rättningen renderas utanför knappblocket: den ska överleva att studenten
    # klickar någon annanstans på sidan. Streamlit kör om hela skriptet vid
    # varje interaktion, och det som bara ritas i knappens egen rerun försvinner.
    # Avsiktlig bieffekt: så länge rattad_nyckel är satt körs ratta_lagrumsjakt
    # om vid *varje* efterföljande rerun, inklusive de studenten utlöser genom
    # att fortsätta skriva i textfältet. Omdömet uppdateras alltså live utan
    # ett nytt klick på Rätta. Det var hela poängen med att lägga rättningen
    # här i stället för i knappens egen rerun.
    if st.session_state.get(rattad_nyckel):
        res = ratta_lagrumsjakt(jakt, svar)
        if res.korrekt:
            st.success("Rätt lagrum.")
            for ref in res.traffade:
                _lagrum_chip_rad(ref)
        else:
            if res.status == STATUS_OKAND_LAG:
                st.error("Den lagen finns inte i appens lagrumsregister. Försök igen.")
            elif not svar.strip():
                st.warning("Skriv ett lagrum först.")
            else:
                st.error("Inte rätt lagrum ännu.")
            if jakt.ledtrad:
                st.caption(f"Ledtråd: {jakt.ledtrad}")
        if _rendera_facitgrind(
            f"jakt_{modul}_{jakt.id}", "Jag har försökt, visa facit"
        ):
            with st.expander("Facit", expanded=True):
                for ref in jakt.facit_lagrum:
                    _lagrum_chip_rad(ref)


# --- Hjälpare ---------------------------------------------------------------


def _lagrum_chip_rad(ref: str) -> None:
    """Rendera ett enskilt lagrum som en (klickbar om verifierad) chip."""
    status = validera_lagrum(ref)
    verifierad = status == STATUS_VERIFIERAD
    st.html(
        render_lagrum_chip(
            ref=ref,
            url=lagen_nu_url(ref) if verifierad else None,
            verifierad=verifierad,
        )
    )

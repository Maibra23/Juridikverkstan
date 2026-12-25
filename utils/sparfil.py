"""Spara framstegen i en fil och öppna den nästa gång.

Appen har varken inloggning eller databas. Studenten laddar därför ner sina
framsteg som en JSON-fil och öppnar den vid nästa besök. Filen innehåller bara
det studenten själv har skrivit och valt, aldrig något facit.

En fil som öppnas kan vara trasig, ändrad eller något helt annat. ``las_fil``
godkänner därför hela filen eller ingenting: storlek, format, version och varje
fält kontrolleras innan sessionen rörs. Övningar som inte längre finns i appen
är inget fel, men de hoppas över och räknas så att studenten får veta det.

Genererade rättsfall följer inte med. Deras facit finns bara i sessionen, och
ett facit som kommer från en fil går inte att lita på.

Modulen har inget Streamlit-beroende: sessionen skickas in som argument.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from typing import Any, Mapping, MutableMapping

from utils.bevara import MINNE_NYCKEL
from utils.export import CASE_NYCKEL
from utils.navigation import SENAST_BESOKT_NYCKEL, byggda_namn
from utils.obsidian import ANALYS_NYCKEL, CaseAnalys
from utils.prompts import MAX_TECKEN_PER_FALT
from utils.quiz import RESULTAT_NYCKEL
from utils.scenarier import Modulscenarier, ladda_modul, lista_moduler

FORMAT = "juridikverkstan-framsteg"
VERSION = 1
# Rymmer alla övningar med fulla fält (tests/test_sparfil.py räknar på det).
MAX_BYTE = 5_000_000

# Samma fält som utils.modulvy.RNTS_FALT.
RNTS_NYCKLAR = ("rattsfragan", "norm", "tillampning", "slutsats")

FEL_STORLEK = "Filen är för stor för att vara sparade framsteg."
FEL_FORMAT = "Det här är ingen fil med framsteg från Juridikverkstan."
FEL_VERSION = "Filen är sparad i en nyare version av appen."
FEL_SKADAD = "Filen är skadad eller ändrad och går inte att öppna."


class Filfel(ValueError):
    """Filen kan inte öppnas. Meddelandet är skrivet för studenten."""


@dataclass(frozen=True)
class Rattsfallspost:
    """Studentens RNTS-analys av ett rättsfall, färdig eller påbörjad."""

    modul: str
    id: str
    svar: Mapping[str, str]
    facit_visat: bool = False


@dataclass(frozen=True)
class Quizpost:
    """En besvarad quizfråga. ``svar`` är alternativets text, inte dess plats."""

    modul: str
    id: str
    svar: str
    ratt: bool


@dataclass(frozen=True)
class Jaktpost:
    """Studentens svar på en uppgift i lagrumsjakten."""

    modul: str
    id: str
    svar: str
    rattad: bool = False
    facit_visat: bool = False


@dataclass(frozen=True)
class Framsteg:
    """Allt som sparas i filen. ``okanda`` räknar det som hoppades över."""

    sparad: date
    senast: str = ""
    rattsfall: tuple[Rattsfallspost, ...] = ()
    quiz: tuple[Quizpost, ...] = ()
    jakt: tuple[Jaktpost, ...] = ()
    okanda: int = field(default=0, compare=False)

    def __bool__(self) -> bool:
        return bool(self.rattsfall or self.quiz or self.jakt)


@lru_cache(maxsize=1)
def modulerna() -> tuple[Modulscenarier, ...]:
    """Appens egna övningar, som filen jämförs med."""
    return tuple(ladda_modul(namn) for namn in lista_moduler())


# --- Sessionens nycklar (samma som utils.modulvy ritar fälten med) ------------


def _rnts(case_id: str, falt: str) -> str:
    return f"rnts_{case_id}_{falt}"


def _facit_case(modul: str, case_id: str) -> str:
    return f"facit_upplast_case_{modul}_{case_id}"


def _facit_jakt(modul: str, jakt_id: str) -> str:
    return f"facit_upplast_jakt_{modul}_{jakt_id}"


# --- Från sessionen till filen ------------------------------------------------


def samla(state: Mapping[Any, Any], idag: date) -> Framsteg:
    """Plocka ut det studenten har gjort i appens egna övningar."""
    # Minnet har även de fält som Streamlit har glömt efter ett sidbyte. Det
    # hålls uppdaterat av minns(), som körs först i varje körning.
    minne = state.get(MINNE_NYCKEL) or {}
    resultat = state.get(RESULTAT_NYCKEL) or {}
    rattsfall, quiz, jakter = [], [], []
    for modul in modulerna():
        namn = modul.modul
        for case in modul.case:
            svar = {k: str(minne.get(_rnts(case.id, k)) or "") for k in RNTS_NYCKLAR}
            if any(text.strip() for text in svar.values()):
                visat = bool(state.get(_facit_case(namn, case.id)))
                rattsfall.append(Rattsfallspost(namn, case.id, svar, visat))
        for fraga in modul.flervalsfragor:
            ratt = resultat.get(namn, {}).get(fraga.id)
            valt = minne.get(f"quiz_val_{namn}_{fraga.id}")
            if ratt is not None and valt is not None:
                text = fraga.alternativ[valt].text
                quiz.append(Quizpost(namn, fraga.id, text, bool(ratt)))
        for jakt in modul.lagrumsjakt:
            text = str(minne.get(f"jakt_svar_{namn}_{jakt.id}") or "")
            if text.strip():
                jakter.append(
                    Jaktpost(
                        namn,
                        jakt.id,
                        text,
                        bool(state.get(f"jakt_rattad_{namn}_{jakt.id}")),
                        bool(state.get(_facit_jakt(namn, jakt.id))),
                    )
                )
    senast = str(state.get(SENAST_BESOKT_NYCKEL) or "")
    return Framsteg(idag, senast, tuple(rattsfall), tuple(quiz), tuple(jakter))


def till_fil(framsteg: Framsteg) -> bytes:
    """Framstegen som en läsbar JSON-fil."""
    innehall = {
        "format": FORMAT,
        "version": VERSION,
        "sparad": framsteg.sparad.isoformat(),
        "senast_besokt": framsteg.senast,
        "rattsfall": [
            {
                "modul": p.modul,
                "id": p.id,
                "svar": dict(p.svar),
                "facit_visat": p.facit_visat,
            }
            for p in framsteg.rattsfall
        ],
        "quiz": [
            {"modul": p.modul, "id": p.id, "svar": p.svar, "ratt": p.ratt}
            for p in framsteg.quiz
        ],
        "lagrumsjakt": [
            {
                "modul": p.modul,
                "id": p.id,
                "svar": p.svar,
                "rattad": p.rattad,
                "facit_visat": p.facit_visat,
            }
            for p in framsteg.jakt
        ],
    }
    return json.dumps(innehall, ensure_ascii=False, indent=1).encode("utf-8")


# --- Från filen till sessionen ------------------------------------------------


def _text(varde: object) -> str:
    """En text ur filen utan styrtecken, eller Filfel."""
    if not isinstance(varde, str) or len(varde) > MAX_TECKEN_PER_FALT:
        raise Filfel(FEL_SKADAD)
    # Halva teckenpar går att skriva i JSON men inte att visa eller spara igen.
    if any(0xD800 <= ord(tecken) <= 0xDFFF for tecken in varde):
        raise Filfel(FEL_SKADAD)
    return "".join(t for t in varde if t in "\n\t" or (t >= " " and ord(t) != 127))


def _ja_nej(varde: object) -> bool:
    if not isinstance(varde, bool):
        raise Filfel(FEL_SKADAD)
    return varde


def _poster(innehall: dict, nyckel: str) -> list[tuple[str, str, dict]]:
    """Listan under ``nyckel`` som (modul, id, post). Dubbletter är ett fel."""
    lista = innehall.get(nyckel)
    if not isinstance(lista, list):
        raise Filfel(FEL_SKADAD)
    poster = []
    sedda = set()
    for post in lista:
        if not isinstance(post, dict):
            raise Filfel(FEL_SKADAD)
        par = (_text(post.get("modul")), _text(post.get("id")))
        if par in sedda:
            raise Filfel(FEL_SKADAD)
        sedda.add(par)
        poster.append((*par, post))
    return poster


def _las_huvud(data: bytes) -> tuple[dict, date]:
    """Kontrollera storlek, format, version och datum."""
    if len(data) > MAX_BYTE:
        raise Filfel(FEL_STORLEK)
    try:
        innehall = json.loads(data.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise Filfel(FEL_FORMAT) from None
    if not isinstance(innehall, dict) or innehall.get("format") != FORMAT:
        raise Filfel(FEL_FORMAT)
    version = innehall.get("version")
    if type(version) is not int or version < 1:
        raise Filfel(FEL_SKADAD)
    if version > VERSION:
        raise Filfel(FEL_VERSION)
    try:
        return innehall, date.fromisoformat(_text(innehall.get("sparad")))
    except ValueError:
        raise Filfel(FEL_SKADAD) from None


def las_fil(data: bytes) -> Framsteg:
    """Kontrollera filen och returnera framstegen. Filfel om något är fel."""
    innehall, sparad = _las_huvud(data)
    senast = _text(innehall.get("senast_besokt"))

    moduler = modulerna()
    case_id = {(m.modul, c.id) for m in moduler for c in m.case}
    fragor = {(m.modul, f.id): f for m in moduler for f in m.flervalsfragor}
    jakt_id = {(m.modul, j.id) for m in moduler for j in m.lagrumsjakt}

    # Varje post kontrolleras även om övningen är okänd: en skadad fil ska
    # aldrig öppnas till hälften.
    okanda = 0
    rattsfall, quiz, jakter = [], [], []
    for modul, pid, post in _poster(innehall, "rattsfall"):
        svar = post.get("svar")
        if not isinstance(svar, dict):
            raise Filfel(FEL_SKADAD)
        fall = Rattsfallspost(
            modul,
            pid,
            {k: _text(svar.get(k)) for k in RNTS_NYCKLAR},
            _ja_nej(post.get("facit_visat")),
        )
        if (modul, pid) in case_id:
            rattsfall.append(fall)
        else:
            okanda += 1
    for modul, pid, post in _poster(innehall, "quiz"):
        val = Quizpost(modul, pid, _text(post.get("svar")), _ja_nej(post.get("ratt")))
        fraga = fragor.get((modul, pid))
        if fraga and val.svar in [a.text for a in fraga.alternativ]:
            quiz.append(val)
        else:
            okanda += 1
    for modul, pid, post in _poster(innehall, "lagrumsjakt"):
        jakt = Jaktpost(
            modul,
            pid,
            _text(post.get("svar")),
            _ja_nej(post.get("rattad")),
            _ja_nej(post.get("facit_visat")),
        )
        if (modul, pid) in jakt_id:
            jakter.append(jakt)
        else:
            okanda += 1
    return Framsteg(
        sparad,
        senast if senast in byggda_namn() else "",
        tuple(rattsfall),
        tuple(quiz),
        tuple(jakter),
        okanda,
    )


def _nycklar(modul: Modulscenarier) -> list[str]:
    """Alla sessionsnycklar som hör till modulens egna övningar."""
    namn = modul.modul
    nycklar = []
    for case in modul.case:
        nycklar += [_rnts(case.id, k) for k in RNTS_NYCKLAR]
        nycklar.append(_facit_case(namn, case.id))
    for fraga in modul.flervalsfragor:
        nycklar.append(f"quiz_val_{namn}_{fraga.id}")
        nycklar.append(f"quiz_klart_{namn}_{fraga.id}")
    for jakt in modul.lagrumsjakt:
        nycklar.append(f"jakt_svar_{namn}_{jakt.id}")
        nycklar.append(f"jakt_rattad_{namn}_{jakt.id}")
        nycklar.append(_facit_jakt(namn, jakt.id))
    return nycklar


def oppna(state: MutableMapping[Any, Any], framsteg: Framsteg) -> None:
    """Ersätt sessionens framsteg i appens egna övningar med filens.

    Fälten läggs i minnet (utils.bevara), inte i Streamlits egna nycklar, och
    ritas därifrån när studenten går till övningen. Genererade rättsfall i
    sessionen lämnas orörda, eftersom filen inte kan innehålla dem.
    """
    minne = dict(state.get(MINNE_NYCKEL) or {})
    case_bok = {m: dict(b) for m, b in (state.get(CASE_NYCKEL) or {}).items()}
    analyser = dict(state.get(ANALYS_NYCKEL) or {})
    cases = {(m.modul, c.id): c for m in modulerna() for c in m.case}
    fragor = {(m.modul, f.id): f for m in modulerna() for f in m.flervalsfragor}

    for modul in modulerna():
        for nyckel in _nycklar(modul):
            minne.pop(nyckel, None)
            if nyckel in state:
                del state[nyckel]
    for modulnamn, case_id in cases:
        case_bok.get(modulnamn, {}).pop(case_id, None)
        analyser.pop((modulnamn, case_id), None)

    for fall in framsteg.rattsfall:
        for k, text in fall.svar.items():
            minne[_rnts(fall.id, k)] = text
        if fall.facit_visat:
            state[_facit_case(fall.modul, fall.id)] = True
        # Samma regel som i utils.modulvy: genomfört när alla fält är ifyllda.
        if all(text.strip() for text in fall.svar.values()):
            case_bok.setdefault(fall.modul, {})[fall.id] = True
            analyser[(fall.modul, fall.id)] = CaseAnalys(
                fall.modul, cases[(fall.modul, fall.id)], dict(fall.svar)
            )
    resultat: dict[str, dict[str, bool]] = {}
    for val in framsteg.quiz:
        texter = [a.text for a in fragor[(val.modul, val.id)].alternativ]
        minne[f"quiz_val_{val.modul}_{val.id}"] = texter.index(val.svar)
        state[f"quiz_klart_{val.modul}_{val.id}"] = True
        resultat.setdefault(val.modul, {})[val.id] = val.ratt
    for jakt in framsteg.jakt:
        minne[f"jakt_svar_{jakt.modul}_{jakt.id}"] = jakt.svar
        if jakt.rattad:
            state[f"jakt_rattad_{jakt.modul}_{jakt.id}"] = True
        if jakt.facit_visat:
            state[_facit_jakt(jakt.modul, jakt.id)] = True

    state[MINNE_NYCKEL] = minne
    state[CASE_NYCKEL] = {m: bok for m, bok in case_bok.items() if bok}
    state[ANALYS_NYCKEL] = analyser
    state[RESULTAT_NYCKEL] = resultat
    if framsteg.senast:
        state[SENAST_BESOKT_NYCKEL] = framsteg.senast


def innehallstext(framsteg: Framsteg) -> str:
    """Vad framstegen omfattar, till exempel "2 rättsfall och 1 quizsvar"."""
    delar = [
        f"{antal} {namn}"
        for antal, namn in (
            (len(framsteg.rattsfall), "rättsfall"),
            (len(framsteg.quiz), "quizsvar"),
            (len(framsteg.jakt), "svar i lagrumsjakten"),
        )
        if antal
    ]
    if len(delar) < 2:
        return "".join(delar)
    return f"{', '.join(delar[:-1])} och {delar[-1]}"

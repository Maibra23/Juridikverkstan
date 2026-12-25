"""Bevarar det studenten har skrivit och valt när hen byter sida.

Streamlit glömmer ett fält så snart en körning inte ritar det. Utan den här
modulen försvinner därför en halvskriven RNTS-analys när studenten går till en
annan modul för att slå upp något. Registret i bokens kant gör sådana sidbyten
till ett enda klick, så texten måste överleva dem.

Lösningen rör inte fältens nycklar. ``minns`` körs först i varje körning och
kopierar fälten till en egen post i sessionen. ``aterstall`` körs precis före
ett fält och lägger tillbaka kopian om Streamlit har glömt värdet. Kopian lever
bara i sessionen: inget sparas på servern. Vill studenten fortsätta en annan dag
sparar hen framstegen som en fil (utils.sparfil).
"""

from __future__ import annotations

from typing import Any, MutableMapping

MINNE_NYCKEL = "_jok_minne"

# Fälten som ska överleva ett sidbyte: RNTS-fälten, valt rättsfall, valda
# quizsvar och svaren i lagrumsjakten.
PREFIX = ("rnts_", "case_val_", "quiz_val_", "jakt_svar_")


def minns(state: MutableMapping[Any, Any]) -> None:
    """Kopiera alla ifyllda övningsfält till minnet.

    Körs först i varje körning, före sidan. Då hinner även det som skrevs strax
    före klicket på en sidlänk med, eftersom fältet skickar sitt värde när det
    lämnas. En pekskärm kan skicka fältets värde och sidbytet i samma ögonblick.
    Då kan Streamlit slå ihop dem och tappa värdet innan appen ser det.
    """
    minne = dict(state.get(MINNE_NYCKEL) or {})
    for nyckel in list(state):
        if str(nyckel).startswith(PREFIX) and state[nyckel] is not None:
            minne[nyckel] = state[nyckel]
    state[MINNE_NYCKEL] = minne


def aterstall(state: MutableMapping[Any, Any], nyckel: str) -> None:
    """Lägg tillbaka fältets kopia om sessionen saknar fältet. Anropas före det."""
    minne = state.get(MINNE_NYCKEL) or {}
    if nyckel not in state and nyckel in minne:
        state[nyckel] = minne[nyckel]

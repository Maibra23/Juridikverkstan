#!/usr/bin/env python3
"""Jämför den lagrade lagtexten med gällande lydelse och skriv ut skillnader.

Skriptet rapporterar bara. Det skriver aldrig till någon fil. Uppdatera sedan
med ``python scripts/hamta_lagtext.py --uppdatera --lag <förkortning>``.

    python scripts/kontrollera_lagtext.py              # alla lagar
    python scripts/kontrollera_lagtext.py --lag BrB    # bara en lag
    python scripts/kontrollera_lagtext.py --kalla riksdagen

Rapporten tar upp ny lydelse, tillkomna och försvunna paragrafer och beslutade
ändringar som inte har trätt i kraft. För ändrade och försvunna paragrafer
listas de övningar som hänvisar dit, eftersom deras facit kan behöva läsas om.

Slutkod 0: allt är aktuellt. 1: skillnader finns. 2: någon lag gick inte att
kontrollera. En kommande ändring räknas inte som en skillnad.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROT), str(ROT / "scripts")]

import hamta_lagtext as hamtare  # noqa: E402

from utils.lagrum import extrahera_lagrum  # noqa: E402
from utils.lagtext_extrahering import samma_lydelse  # noqa: E402
from utils.scenarier import alla_lagrum, ladda_modul, lista_moduler  # noqa: E402

# Så mycket av en ändring skrivs ut. Hela lydelsen läses hos källan.
MAX_TECKEN = 160


@dataclass(frozen=True)
class Rapport:
    """Skillnaderna mellan en lagrad lag och källan."""

    andrade: dict[str, tuple[str, str]]
    tillkomna: tuple[str, ...]
    borta: tuple[str, ...]
    kommande: dict[str, str | None]

    @property
    def aktuell(self) -> bool:
        return not (self.andrade or self.tillkomna or self.borta)


def jamfor(
    lagrade: dict[str, str],
    gallande: dict[str, str],
    kommande: dict[str, tuple[str | None, str]],
    onskade: set[str],
) -> Rapport:
    """Jämför paragraf för paragraf. Ren funktion, ingen nätverkskod."""
    return Rapport(
        andrade={
            n: (lagrade[n], text)
            for n, text in gallande.items()
            if n in lagrade and not samma_lydelse(lagrade[n], text)
        },
        tillkomna=tuple(n for n in gallande if n not in lagrade),
        borta=tuple(n for n in lagrade if n not in gallande),
        kommande={
            n: dag
            for n, (dag, _t) in kommande.items()
            if hamtare.i_avsnitten(n, onskade)
        },
    )


def skillnad(forut: str, nu: str) -> str:
    """De ord som skiljer, som "[sex månader -> ett år]"."""
    a, b = forut.split(), nu.split()
    delar = [
        f"[{' '.join(a[i1:i2])} -> {' '.join(b[j1:j2])}]"
        for typ, i1, i2, j1, j2 in difflib.SequenceMatcher(
            None, a, b, autojunk=False
        ).get_opcodes()
        if typ != "equal"
    ]
    text = " ".join(delar)
    return text if len(text) <= MAX_TECKEN else text[:MAX_TECKEN] + "…"


def beteckning(nyckel: str, forkortning: str) -> str:
    kapitel, nummer, bokstav = hamtare.dela_nyckel(nyckel)
    paragraf = f"{nummer} {bokstav}".strip()
    return f"{f'{kapitel} kap. ' if kapitel else ''}{paragraf} § {forkortning}"


def moduler_som_anvander(nyckel: str, forkortning: str) -> list[str]:
    """Övningsmoduler vars facit, frågor eller lagrumsjakt pekar på paragrafen."""
    sokt = {
        (r.forkortning, r.nyckel)
        for r in extrahera_lagrum(beteckning(nyckel, forkortning))
    }
    return [
        namn
        for namn in lista_moduler()
        if any(
            (r.forkortning, r.nyckel) in sokt
            for ref in alla_lagrum(ladda_modul(namn))
            for r in extrahera_lagrum(ref)
        )
    ]


def skriv_rapport(lag: dict, lagrad: dict, rapport: Rapport, kalla: str) -> None:
    fk = lag["forkortning"]
    status = "aktuell" if rapport.aktuell else "SKILLNADER"
    print(f"{fk:8s} {status}  [{kalla}]  lagrad {lagrad.get('hamtad', 'aldrig')}")

    def rad(nyckel: str, text: str) -> None:
        print(f"{'':8s} {beteckning(nyckel, fk)}: {text}")

    def berorda(nyckel: str) -> None:
        if moduler := moduler_som_anvander(nyckel, fk):
            print(f"{'':10s} används i: {', '.join(moduler)}")

    for nyckel, (forut, nu) in rapport.andrade.items():
        rad(nyckel, f"ny lydelse {skillnad(forut, nu)}")
        berorda(nyckel)
    for nyckel in rapport.tillkomna:
        rad(nyckel, "finns hos källan men är inte lagrad")
    for nyckel in rapport.borta:
        rad(nyckel, "är lagrad men finns inte längre hos källan")
        berorda(nyckel)
    for nyckel, dag in rapport.kommande.items():
        rad(nyckel, f"beslutad ändring, träder i kraft {dag or 'vid okänt datum'}")


def kontrollera(lag: dict, kalla: str | None) -> bool:
    """Kontrollera en lag och skriv rapporten. True om den är aktuell."""
    lagrad = hamtare.las_lagfil(lag)
    gallande, version, anvand, _html = hamtare.hamta_gallande(lag, kalla, date.today())
    rapport = jamfor(
        lagrad.get("paragrafer", {}),
        gallande,
        version.kommande,
        hamtare.avsnittsnycklar(lag),
    )
    skriv_rapport(lag, lagrad, rapport, anvand)
    return rapport.aktuell


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--lag", help="bara denna förkortning, t.ex. AvtL")
    parser.add_argument(
        "--kalla", choices=(hamtare.KALLA_LAGEN_NU, hamtare.KALLA_RIKSDAGEN)
    )
    args = parser.parse_args()

    lagar = json.loads(hamtare.LAGRUM_PATH.read_text(encoding="utf-8"))["lagar"]
    if args.lag:
        lagar = [x for x in lagar if x["forkortning"] == args.lag]
        if not lagar:
            print(f"Ingen lag med förkortningen {args.lag!r} i registret.")
            return 2

    aktuella, okontrollerade = 0, []
    for i, lag in enumerate(lagar):
        if i:
            time.sleep(hamtare.PAUS_SEKUNDER)
        try:
            aktuella += kontrollera(lag, args.kalla)
        except Exception as exc:  # noqa: BLE001 (en trasig lag stoppar inte resten)
            okontrollerade.append(lag["forkortning"])
            print(f"{lag['forkortning']:8s} KUNDE INTE KONTROLLERAS: {exc}")

    print(f"\n{aktuella} av {len(lagar)} lagar är aktuella. Inget har ändrats.")
    if okontrollerade:
        print(f"Kunde inte kontrolleras: {', '.join(okontrollerade)}")
        return 2
    return 0 if aktuella == len(lagar) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

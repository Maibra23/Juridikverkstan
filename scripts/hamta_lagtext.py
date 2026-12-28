#!/usr/bin/env python3
"""Hämta författningstext för appens lagar till data/lagtext/.

Körs manuellt, aldrig av appen. Korpusen ligger i git så att appen fungerar
offline, deterministiskt och utan att belasta källorna vid varje tutorsvar.

    python3 scripts/hamta_lagtext.py              # hämta allt som saknas
    python3 scripts/hamta_lagtext.py --uppdatera  # hämta om allt, visa ändringar
    python3 scripts/hamta_lagtext.py --lag AvtL   # bara en lag
    python3 scripts/hamta_lagtext.py --uppdatera --kalla riksdagen

TVÅ KÄLLOR
==========

lagen.nu är huvudkälla och Riksdagens öppna data är andra källa. Svarar inte
lagen.nu, eller saknas för många paragrafer där, hämtas lagen från Riksdagen.
Med ``--kalla`` går det att välja en av dem. Filen anger alltid vilken källa
texten kommer från och när den hämtades.

En fil skrivs aldrig över av en hämtning som tappar paragrafer, se
STORSTA_BORTFALL. Källornas HTML ändras ibland, och då ska hämtningen
misslyckas synligt i stället för att tömma korpusen.

VAD SOM HÄMTAS, OCH VAD SOM INTE GÖR DET
========================================

Endast **författningstexten**. Den är undantagen upphovsrätt enligt 9 §
upphovsrättslagen och fri att lagra och sprida.

lagen.nu:s **egna kommentarer** är författade verk med namngivna upphovsmän
och hämtas ALDRIG. Extraheraren i utils/lagtext_extrahering.py läser bara
``<section class="paragraf">``, och kommentarerna ligger utanför dem.

Utöka aldrig den här hämtaren till att ta med kommentarerna. Det vore både
ett upphovsrättsintrång och en pedagogisk försämring: appen ska lära
studenten läsa lagtext, inte andras sammanfattningar av den.

TIDIGARE LYDELSE
================

Varje paragraf slutar med numret på den lag som senast ändrade den. Den
tidigare lydelsen läses ur lagen.nu:s närmast äldre version av lagen, så som
den gällde dagen före ändringen. Den sparas bara när ändringsregistret visar
att ingen annan ändring av paragrafen ligger emellan. Annars utelämnas den.

BARA APPENS PARAGRAFER
=======================

Endast paragrafer inom ``lagavsnitt`` i data/lagrum.json sparas. Det håller
korpusen liten och speglar exakt det garden redan släpper igenom.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

ROT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROT))

from utils.lagtext_extrahering import (  # noqa: E402
    Lagversion,
    andrade_paragrafen,
    dela_nyckel,
    las_andringar,
    las_lagen_nu,
    las_riksdagen,
    las_versioner,
    omfattar,
    samma_lydelse,
    senast_andrad_genom,
    sfs_ordning,
    utan_andringsnot,
)

LAGRUM_PATH = ROT / "data" / "lagrum.json"
LAGTEXT_DIR = ROT / "data" / "lagtext"

ANVANDARAGENT = (
    "juridik-oversiktskurs/0.1 (utbildningsprojekt; hämtar författningstext)"
)
PAUS_SEKUNDER = 1.0

# Under den här täckningsgraden litar vi inte på lagen.nu för lagen, utan
# hämtar från Riksdagen. Lagavsnitten är intervall, och alla nummer i ett
# intervall finns inte som paragrafer, så full täckning går inte att kräva.
MINSTA_TACKNING = 0.6

# Så stor andel av de lagrade paragraferna får försvinna vid en uppdatering.
# Enstaka paragrafer upphävs, men ett större bortfall betyder att källans HTML
# har ändrats och att extraheraren inte längre hittar rätt.
STORSTA_BORTFALL = 0.1

# Så många äldre versioner prövas när den närmaste redan innehåller ändringen.
MAX_VERSIONSSTEG = 3

KALLA_LAGEN_NU = "lagen.nu"
KALLA_RIKSDAGEN = "riksdagen"

_LICENS_BAS = (
    "Författningstext, undantagen upphovsrätt enligt 9 § upphovsrättslagen."
)
LICENSNOT = {
    KALLA_LAGEN_NU: (
        f"{_LICENS_BAS} Hämtad från lagen.nu. Innehåller ingen av lagen.nu:s "
        "egna kommentarer."
    ),
    KALLA_RIKSDAGEN: (
        f"{_LICENS_BAS} Hämtad från Riksdagens öppna data. "
        "Källa: Sveriges riksdag."
    ),
}


# --- Hämtning ---------------------------------------------------------------


def hamta_sida(url: str) -> str:
    """Hämta en lagsida som text."""
    req = urllib.request.Request(url, headers={"User-Agent": ANVANDARAGENT})
    with urllib.request.urlopen(req, timeout=60) as svar:  # noqa: S310
        return svar.read().decode("utf-8", "replace")


def riksdagen_url(sfs: str) -> str:
    """JSON-dokumentet för en SFS hos Riksdagens öppna data."""
    return f"https://data.riksdagen.se/dokument/sfs-{sfs.replace(':', '-')}.json"


def hamta_riksdagen_dokument(sfs: str) -> dict:
    """Hämta lagens dokument ur Riksdagens öppna data."""
    return json.loads(hamta_sida(riksdagen_url(sfs)))["dokumentstatus"]["dokument"]


def hamta_riksdagen_html(sfs: str) -> str:
    """Hämta lagens HTML-fält ur Riksdagens öppna data."""
    return hamta_riksdagen_dokument(sfs).get("html") or ""


def version_url(lag: dict, version: str) -> str:
    """Adressen till en äldre lydelse av lagen hos lagen.nu."""
    return f"{lag['lagen_nu_bas_url']}/konsolidering/{version}"


def las_lag(lag: dict, kalla: str, idag: date) -> tuple[Lagversion, str]:
    """Läs lagens gällande lydelse från en av källorna. Ger även källans HTML."""
    if kalla == KALLA_LAGEN_NU:
        html = hamta_sida(lag["lagen_nu_bas_url"])
        return (
            las_lagen_nu(html, kapitelindelad=lag["kapitelindelad"], idag=idag),
            html,
        )
    dokument = hamta_riksdagen_dokument(lag["sfs"])
    html = dokument.get("html") or ""
    tom = re.search(r"\d{4}:\d+", str(dokument.get("subtitel") or ""))
    version = las_riksdagen(
        html,
        kapitelindelad=lag["kapitelindelad"],
        idag=idag,
        andrad_tom=tom.group() if tom else None,
    )
    return version, html


# --- Urval mot lagavsnitten ------------------------------------------------


def avsnittsnycklar(lag: dict) -> set[str]:
    """Alla paragrafnycklar som ligger inom lagens lagavsnitt."""
    nycklar: set[str] = set()
    for avsnitt in lag.get("lagavsnitt", ()):
        fran = int(avsnitt["paragraf_fran"])
        till = int(avsnitt["paragraf_till"])
        kapitel = avsnitt.get("kapitel")
        for nr in range(fran, till + 1):
            nycklar.add(f"{kapitel}:{nr}" if kapitel else str(nr))
    return nycklar


def i_avsnitten(nyckel: str, onskade: set[str]) -> bool:
    """Sant om paragrafen, med eller utan bokstav, hör till lagavsnitten."""
    kapitel, nummer, _bokstav = dela_nyckel(nyckel)
    return (f"{kapitel}:{nummer}" if kapitel else str(nummer)) in onskade


def hamta_gallande(
    lag: dict, kalla: str | None, idag: date
) -> tuple[dict[str, str], Lagversion, str, str]:
    """Paragraferna i lagavsnitten: (paragrafer, version, källa, html).

    Utan vald källa prövas lagen.nu först och Riksdagen om den inte räcker.
    """
    onskade = avsnittsnycklar(lag)
    basta: tuple[dict[str, str], Lagversion, str, str] | None = None
    fel: list[str] = []
    for namn in (kalla,) if kalla else (KALLA_LAGEN_NU, KALLA_RIKSDAGEN):
        try:
            version, html = las_lag(lag, namn, idag)
        except Exception as exc:  # noqa: BLE001 (nästa källa får försöka)
            fel.append(f"{namn}: {exc}")
            print(f"{lag['forkortning']:8s} {namn} svarade inte: {exc}")
            continue
        valda = {
            n: t for n, t in version.gallande.items() if i_avsnitten(n, onskade)
        }
        if basta is None or len(valda) > len(basta[0]):
            basta = (valda, version, namn, html)
        # Bokstavsparagraferna räknas inte: de skulle dölja ett bortfall.
        if len(onskade & set(valda)) >= MINSTA_TACKNING * len(onskade):
            break
        print(
            f"{lag['forkortning']:8s} {namn} gav {len(valda)}/{len(onskade)} paragrafer"
        )
    if basta is None or not basta[0]:
        raise RuntimeError("; ".join(fel) or "inga paragrafer hittades")
    return basta


# --- Tidigare lydelse -------------------------------------------------------


def tidigare_lydelser(
    lag: dict,
    paragrafer: dict[str, str],
    html: str,
    las_version: Callable[[str], str],
) -> dict[str, dict[str, str]]:
    """Närmast tidigare lydelse för varje paragraf där den går att belägga.

    ``las_version`` ger HTML för en äldre version, med SFS-numret som nyckel.
    """
    register = las_andringar(html)
    versioner = las_versioner(html)
    ut: dict[str, dict[str, str]] = {}
    for nyckel, text in paragrafer.items():
        andrad = senast_andrad_genom(text)
        post = register.get(andrad) if andrad else None
        if andrad is None or post is None or post.i_kraft is None:
            continue
        if not andrade_paragrafen(post.omfattning, nyckel):
            continue
        aldre = [v for v in versioner if sfs_ordning(v) < sfs_ordning(andrad)]
        dagen_fore = date.fromisoformat(post.i_kraft) - timedelta(days=1)
        for version in aldre[:MAX_VERSIONSSTEG]:
            forut = las_lagen_nu(
                las_version(version),
                kapitelindelad=lag["kapitelindelad"],
                idag=dagen_fore,
            ).gallande.get(nyckel)
            if forut is None:
                break
            if senast_andrad_genom(forut) == andrad:
                continue
            emellan = any(
                sfs_ordning(version) < sfs_ordning(a.sfs) < sfs_ordning(andrad)
                and omfattar(a.omfattning, nyckel)
                for a in register.values()
            )
            if not emellan and not samma_lydelse(
                utan_andringsnot(forut), utan_andringsnot(text)
            ):
                ut[nyckel] = {
                    "text": forut,
                    "andrad_genom": andrad,
                    "gallde_fore": post.i_kraft,
                    "kalla": version_url(lag, version),
                }
            break
    return ut


def _versionslasare(lag: dict) -> Callable[[str], str]:
    """Hämta äldre versioner en gång var, med paus mellan anropen."""
    sidor: dict[str, str] = {}

    def las(version: str) -> str:
        if version not in sidor:
            time.sleep(PAUS_SEKUNDER)
            sidor[version] = hamta_sida(version_url(lag, version))
        return sidor[version]

    return las


def uppdatera_tidigare(
    lag: dict,
    paragrafer: dict[str, str],
    html: str,
    kalla: str,
    lagrad: dict,
    las_version: Callable[[str], str],
) -> dict[str, dict[str, str]]:
    """Behåll känd historik och hämta den som saknas.

    En paragraf som inte har ändrats sedan förra hämtningen behåller sin post.
    Därför hämtas bara äldre versioner av lagar som faktiskt har ändrats.
    """
    gamla = lagrad.get("paragrafer", {})
    kand = lagrad.get("tidigare", {})
    oforandrade = {
        n
        for n, text in paragrafer.items()
        if n in gamla and senast_andrad_genom(gamla[n]) == senast_andrad_genom(text)
    }
    ut = {n: post for n, post in kand.items() if n in oforandrade}

    # En fil utan fältet "tidigare" har aldrig fått sin historik undersökt.
    sok = {
        n: text
        for n, text in paragrafer.items()
        if "tidigare" not in lagrad or n not in oforandrade
    }
    if kalla == KALLA_LAGEN_NU:
        ut |= tidigare_lydelser(lag, sok, html, las_version)

    # Riksdagen har inga äldre versioner. Då är den egna, lagrade texten den
    # senast kända lydelsen, men dagen den slutade gälla är inte belagd.
    for nyckel in set(sok) - set(ut) - oforandrade:
        forut = gamla.get(nyckel)
        andrad = senast_andrad_genom(paragrafer[nyckel])
        if forut and andrad and not samma_lydelse(forut, paragrafer[nyckel]):
            ut[nyckel] = {
                "text": forut,
                "andrad_genom": andrad,
                "gallde_fore": "",
                "kalla": str(lagrad["kalla"]),
            }
    return ut


# --- Skrivning --------------------------------------------------------------


def filnamn_for(sfs: str) -> Path:
    return LAGTEXT_DIR / f"{sfs.replace(':', '-')}.json"


def _sorteringsnyckel(nyckel: str) -> tuple[int, int, str]:
    kapitel, nummer, bokstav = dela_nyckel(nyckel)
    return (int(kapitel or 0), nummer, bokstav)


def _sorterad(poster: dict) -> dict:
    return {n: poster[n] for n in sorted(poster, key=_sorteringsnyckel)}


def bygg_lagfil(
    lag: dict,
    paragrafer: dict[str, str],
    kalla: str,
    andrad_tom: str | None = None,
    tidigare: dict[str, dict[str, str]] | None = None,
) -> dict:
    url = (
        lag["lagen_nu_bas_url"]
        if kalla == KALLA_LAGEN_NU
        else riksdagen_url(lag["sfs"])
    )
    return {
        "forkortning": lag["forkortning"],
        "namn": lag["namn"],
        "sfs": lag["sfs"],
        "kalla": url,
        "kallnamn": kalla,
        "hamtad": date.today().isoformat(),
        # Den senaste ändringen av lagen som källan hade fört in.
        "andrad_tom": andrad_tom,
        "licens": LICENSNOT[kalla],
        # Studenten läser alltid lagen på lagen.nu, oavsett var texten hämtats.
        "lagen_nu_url": lag["lagen_nu_bas_url"],
        "paragrafer": _sorterad(paragrafer),
        "tidigare": _sorterad(tidigare or {}),
    }


def las_lagfil(lag: dict) -> dict:
    fil = filnamn_for(lag["sfs"])
    return json.loads(fil.read_text(encoding="utf-8")) if fil.exists() else {}


def _kort(nycklar: list[str], antal: int = 6) -> str:
    return ", ".join(nycklar[:antal]) + ("…" if len(nycklar) > antal else "")


def hamta_lag(lag: dict, kalla: str | None = None) -> tuple[int, int]:
    """Hämta och spara en lag. Returnerar (sparade, förväntade)."""
    onskade = avsnittsnycklar(lag)
    lagrad = las_lagfil(lag)
    gamla = lagrad.get("paragrafer", {})
    valda, version, anvand, html = hamta_gallande(lag, kalla, date.today())

    borta = sorted(set(gamla) - set(valda), key=_sorteringsnyckel)
    if len(borta) > max(1, STORSTA_BORTFALL * len(gamla)):
        raise RuntimeError(
            f"{len(borta)} av {len(gamla)} lagrade paragrafer saknas hos {anvand} "
            f"({_kort(borta)}). Filen är orörd. Kontrollera extraheraren."
        )

    tidigare = uppdatera_tidigare(
        lag, valda, html, anvand, lagrad, _versionslasare(lag)
    )
    LAGTEXT_DIR.mkdir(parents=True, exist_ok=True)
    filnamn_for(lag["sfs"]).write_text(
        json.dumps(
            bygg_lagfil(lag, valda, anvand, version.andrad_tom, tidigare),
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )

    # Vanligt och oproblematiskt: lagavsnitt anges som intervall och alla
    # nummer i intervallet finns inte alltid som egna paragrafer.
    saknade = sorted(onskade - set(valda), key=_sorteringsnyckel)
    rad = f"{lag['forkortning']:8s} {len(valda):4d}/{len(onskade):4d} paragrafer"
    rad += f"  [{anvand}]  {len(tidigare)} med tidigare lydelse"
    print(rad + (f"  (ej funna: {_kort(saknade)})" if saknade else ""))

    andrade = [n for n in valda if n in gamla and not samma_lydelse(gamla[n], valda[n])]
    if andrade:
        print(f"{'':8s} ny lydelse: {', '.join(andrade)}")
    if borta:
        print(f"{'':8s} finns inte längre: {', '.join(borta)}")

    # Registret ändras för hand. Utan raden där godkänns inte paragrafen.
    med_bokstav = {n for n in valda if dela_nyckel(n)[2]}
    if skiljer := med_bokstav ^ set(lag.get("bokstavsparagrafer", ())):
        print(
            f"{'':8s} bokstavsparagrafer skiljer mot lagrum.json: "
            + ", ".join(sorted(skiljer, key=_sorteringsnyckel))
        )
    return len(valda), len(onskade)


# --- CLI --------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--uppdatera",
        action="store_true",
        help="hämta om även lagar som redan finns i data/lagtext/",
    )
    parser.add_argument("--lag", help="hämta endast denna förkortning, t.ex. AvtL")
    parser.add_argument(
        "--kalla",
        choices=(KALLA_LAGEN_NU, KALLA_RIKSDAGEN),
        help="använd bara den här källan (annars lagen.nu med Riksdagen som reserv)",
    )
    args = parser.parse_args(argv)

    lagar = json.loads(LAGRUM_PATH.read_text(encoding="utf-8"))["lagar"]
    if args.lag:
        lagar = [lag for lag in lagar if lag["forkortning"] == args.lag]
        if not lagar:
            print(f"Okänd lag: {args.lag}", file=sys.stderr)
            return 1

    totalt = 0
    hoppade = 0
    misslyckade = 0
    for i, lag in enumerate(lagar):
        if not args.uppdatera and filnamn_for(lag["sfs"]).exists():
            hoppade += 1
            continue
        try:
            sparade, _onskade = hamta_lag(lag, args.kalla)
            totalt += sparade
        except Exception as exc:  # noqa: BLE001 (ett fel får inte stoppa resten)
            misslyckade += 1
            print(f"{lag['forkortning']:8s} MISSLYCKADES: {exc}", file=sys.stderr)
        if i < len(lagar) - 1:
            time.sleep(PAUS_SEKUNDER)

    print(f"\n{totalt} paragrafer sparade i {LAGTEXT_DIR.relative_to(ROT)}/")
    if hoppade:
        print(f"{hoppade} lagar hoppades över (fanns redan). --uppdatera hämtar om.")
    return 1 if misslyckade else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

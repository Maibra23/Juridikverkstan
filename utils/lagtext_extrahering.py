"""Läs paragraftext ur lagen.nu:s och Riksdagens HTML.

Ren modul: ingen nätverkskod, inget filsystem, inget Streamlit-beroende.
scripts/hamta_lagtext.py hämtar och sparar, scripts/kontrollera_lagtext.py
jämför. Båda läser källorna genom den här modulen, så att de aldrig kan ha
olika uppfattning om vad en paragraf säger.

Nycklarna har samma form som data/lagtext/: "8:4" för kapitelindelade lagar
och "36" för lagar med löpande numrering. ``kapitelindelad`` kommer från
lagrumsregistret och gissas aldrig ur källans ankare. AvtL har kapitel men
numreringen löper obruten genom dem.

GÄLLANDE, KOMMANDE OCH UPPHÄVD LYDELSE
======================================

En paragraf kan stå två gånger hos källan, märkt "Upphör att gälla" och
"Träder i kraft". Lydelsen som gäller på den angivna dagen väljs. Saknar
märkningen datum ("den dag som regeringen bestämmer") har ändringen inte
trätt i kraft, och den nuvarande lydelsen gäller fortfarande.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from html import unescape

from utils.lagstruktur_extrahering import gallande_dokument, paragrafnyckel


@dataclass
class Lagversion:
    """Paragraferna i en lag så som källan visar dem en viss dag."""

    # SFS-numret för den senaste ändring källan har fört in.
    andrad_tom: str | None = None
    gallande: dict[str, str] = field(default_factory=dict)
    # Beslutade lydelser som inte gäller än: nyckel -> (datum eller None, text).
    kommande: dict[str, tuple[str | None, str]] = field(default_factory=dict)


@dataclass(frozen=True)
class Andring:
    """En post i lagen.nu:s ändringsregister."""

    sfs: str
    omfattning: str
    i_kraft: str | None


# --- Gemensam textrensning ----------------------------------------------------

_TAGG = re.compile(r"<[^>]+>")
# En upphävd paragraf har bara en notis kvar: "Har upphävts genom lag (...)".
_UPPHAVD = re.compile(r"har (?:upphävts|upphört att gälla) genom\b", re.IGNORECASE)
# Notisen om en upphävd granne kan stå kvar sist i paragrafen före.
_UPPHAVD_GRANNE = re.compile(
    r"\n\n\d+(?: [a-z])? (?:§|kap\.) har (?:upphävts|upphört att gälla)[^\n]*\Z"
)
_BLANK = re.compile(r"[^\S\n]+")
# Radbrytningar i den tryckta lagen som båda källorna har skrivit av: "vil- ken".
# "ränte- eller hyresfordran" är däremot en riktig förkortad sammansättning.
_AVSTAVNING = re.compile(
    r"(?<=[a-zåäö])- (?!(?:och|eller|samt|respektive|till)\b)(?=[a-zåäö])"
)


def _till_text(html: str) -> str:
    """Taggar bort. Stycken skiljs av en tomrad och listpunkter av en radbrytning.

    Anroparen har redan bytt blocktaggar mot radbrytningar.
    """
    ren = _BLANK.sub(" ", unescape(_TAGG.sub("", html)))
    ren = _AVSTAVNING.sub("", ren)
    ren = re.sub(r" ?\n ?", "\n", ren)
    return re.sub(r"\n{3,}", "\n\n", ren).strip()


_STATUS = re.compile(
    r"/(?P<vad>Upphör att gälla|Träder i kraft)\s*[UI]?:\s*(?P<nar>[^/]*)/",
    re.IGNORECASE,
)
_DATUM = re.compile(r"\d{4}-\d{2}-\d{2}")


def _placera(version: Lagversion, nyckel: str, text: str, idag: date) -> None:
    """Lägg lydelsen som gällande eller kommande, eller hoppa över den."""
    markning = _STATUS.search(text)
    text = _STATUS.sub("", text, count=1).strip()
    if not text:
        return
    if markning is None:
        version.gallande.setdefault(nyckel, text)
        return

    datum = _DATUM.search(markning.group("nar"))
    passerat = datum is not None and date.fromisoformat(datum.group()) <= idag
    if markning.group("vad").lower().startswith("upphör"):
        if not passerat:
            version.gallande[nyckel] = text
    elif passerat:
        version.gallande[nyckel] = text
    else:
        version.kommande[nyckel] = (datum.group() if datum else None, text)


# --- lagen.nu -----------------------------------------------------------------

# Kapitelrubriken ger kapitlet åt paragraferna under den. Kommande lydelser har
# inget eget id, så kapitlet går inte att läsa ur paragrafen själv.
_LAGEN_NU = re.compile(
    r'<h2[^>]*\bid="K(?P<kapitel>\d+[a-z]?)"'
    r'|<section class="paragraf[^"]*"[^>]*>(?P<paragraf>.*?)</section>',
    re.DOTALL,
)
_NUMMER = re.compile(r'<span class="n">\s*(?P<nr>\d+(?:\s*[a-z])?)\s*§')
_KROPP = re.compile(r'<div class="paragraf-body">(?P<kropp>.*)</div>', re.DOTALL)
_ANDRAD_TOM = re.compile(r"Ändring införd t\.o\.m\.</dt>\s*<dd>\s*SFS\s*(\d{4}:\d+)")


def _lagen_nu_text(kropp: str) -> str:
    html = re.sub(r"\s+", " ", kropp)
    html = re.sub(r'<span class="num">([^<]*)</span>', r"\1 ", html)
    html = re.sub(r"<(?:li|tr)\b[^>]*>", "\n", html)
    html = re.sub(r"<(?:p|table)\b[^>]*>", "\n\n", html)
    html = re.sub(r"</t[dh]>", " ", html)
    return _till_text(html)


def las_lagen_nu(html: str, *, kapitelindelad: bool, idag: date) -> Lagversion:
    """Paragraferna ur en lagsida, eller en äldre lydelse, hos lagen.nu.

    Bara ``<section class="paragraf">`` läses. Kommentarer, rättsfall och
    förarbeten ligger utanför dem och kan därför aldrig följa med.

    Grundlagarnas första kapitel har ingen kapitelrubrik hos lagen.nu, bara ett
    stycke med texten "1 kap.". Paragraferna före den första rubriken i en
    kapitelindelad lag hör därför till 1 kap.
    """
    # Under ändringsregistret står övergångsbestämmelser, inte lagens paragrafer.
    lag = html.split('<section class="andringar"', 1)[0]
    tom = _ANDRAD_TOM.search(html)
    version = Lagversion(andrad_tom=tom.group(1) if tom else None)

    kapitel = "1"
    for traff in _LAGEN_NU.finditer(lag):
        if traff.group("kapitel"):
            kapitel = traff.group("kapitel")
            continue
        nummer = _NUMMER.search(traff.group("paragraf"))
        kropp = _KROPP.search(traff.group("paragraf"))
        if nummer is None or kropp is None:
            continue
        nr = re.sub(r"\s", "", nummer.group("nr"))
        nyckel = f"{kapitel}:{nr}" if kapitelindelad else nr
        text = _UPPHAVD_GRANNE.sub("", _lagen_nu_text(kropp.group("kropp")))
        if not _UPPHAVD.match(text):
            _placera(version, nyckel, text, idag)
    return version


_ANDRING = re.compile(
    r'<div class="andring"[^>]*>\s*<h2>[^<]*?SFS (?P<sfs>\d{4}:\d+)</h2>'
    r'(?P<kropp>.*?)(?=<div class="andring"|\Z)',
    re.DOTALL,
)
_FALT = r"<dt>{}</dt>\s*<dd>(?P<v>[^<]*)</dd>"


def las_andringar(html: str) -> dict[str, Andring]:
    """Ändringsregistret längst ned på lagsidan, nycklat på SFS-nummer."""
    ut: dict[str, Andring] = {}
    for traff in _ANDRING.finditer(html):
        kropp = traff.group("kropp")
        omfattning = re.search(_FALT.format("Omfattning"), kropp)
        kraft = re.search(_FALT.format("Ikraftträder"), kropp)
        datum = _DATUM.search(kraft.group("v")) if kraft else None
        ut[traff.group("sfs")] = Andring(
            sfs=traff.group("sfs"),
            omfattning=unescape(omfattning.group("v")) if omfattning else "",
            i_kraft=datum.group() if datum else None,
        )
    return ut


def las_versioner(html: str) -> tuple[str, ...]:
    """SFS-numren för de äldre lydelser lagen.nu har, nyast först."""
    nummer = set(re.findall(r'<option value="(\d{4}:\d+)"', html))
    return tuple(sorted(nummer, key=sfs_ordning, reverse=True))


# --- Riksdagen ----------------------------------------------------------------

_RIKSDAGEN = re.compile(
    r'<a[^>]*class="paragraf"[^>]*name="(?P<id>K?\d*[a-z]?P\d+[a-z]?)"[^>]*>.*?</a>',
    re.DOTALL,
)
# Övergångsbestämmelserna till senaste ändringen följer direkt på sista paragrafen.
_OVERGANG = re.compile(r"\n\n(?:Övergångsbestämmelser\b|\d{4}:\d+\n).*\Z", re.DOTALL)
# En rubrik med "m. m." blir hos Riksdagen ett vanligt stycke. Den känns igen på
# att den är en kort sista rad som inte avslutas som en mening.
_OMARKT_RUBRIK = re.compile(r"\n\n[^\n]{1,120}(?:m\. ?m\.|[^.:,;)\n])\Z")
_RUBRIK = re.compile(r"<h[1-6]\b[^>]*>.*?</h[1-6]>", re.DOTALL)


def _utan_nasta_rubrik(block: str) -> str:
    """Klipp blocket vid rubriken till nästa paragraf.

    En rubrik som följs av mer text är i själva verket ett stycke som
    Riksdagen har märkt fel, som andra stycket i 39 § LAS. Den behålls.
    """
    for rubrik in _RUBRIK.finditer(block):
        rest = _RUBRIK.sub("", block[rubrik.end() :])
        if not _till_text(rest):
            return block[: rubrik.start()]
    return re.sub(r"<h[1-6]\b[^>]*>", "<p>", block)


def las_riksdagen(
    html: str,
    *,
    kapitelindelad: bool,
    idag: date,
    andrad_tom: str | None = None,
) -> Lagversion:
    """Paragraferna ur Riksdagens HTML-fält."""
    version = Lagversion(andrad_tom=andrad_tom)
    html = gallande_dokument(html, idag)
    traffar = list(_RIKSDAGEN.finditer(html))
    for i, traff in enumerate(traffar):
        nyckel = paragrafnyckel(traff.group("id"), kapitelindelad=kapitelindelad)
        if nyckel is None:
            continue
        slut = traffar[i + 1].start() if i + 1 < len(traffar) else len(html)
        block = _utan_nasta_rubrik(html[traff.end() : slut])
        block = re.sub(r"\s+", " ", block)
        block = re.sub(r"<br\s*/?>", "\n", block)
        block = re.sub(r"<p\b[^>]*>", "\n\n", block)
        text = _OVERGANG.sub("", _till_text(block))
        while _OMARKT_RUBRIK.search(text):
            text = _OMARKT_RUBRIK.sub("", text)
        if not _UPPHAVD.match(text):
            _placera(version, nyckel, text, idag)
    return version


# --- Jämförelse och ändringshistorik ------------------------------------------


def sfs_ordning(sfs: str) -> tuple[int, int]:
    ar, nr = sfs.split(":", 1)
    return int(ar), int(nr)


def _karna(text: str) -> str:
    utan_nummer = re.sub(r"(?<!\S)(?:\d{1,2}\.|[a-z]\))\s", "", text)
    return re.sub(r"[\W_]+", "", utan_nummer).casefold()


def samma_lydelse(a: str, b: str) -> bool:
    """Sant om texterna har samma ord, oavsett radbrytning och listnumrering.

    Källorna och äldre hämtningar skriver listor olika: med eller utan nummer
    och ibland med ihopskrivna ord. Det är formatering och ingen lagändring.
    """
    return _karna(a) == _karna(b)


_ANDRINGSNOT = re.compile(r"\b(?:Lag|Förordning) \((\d{4}:\d+)\)\.?")


def senast_andrad_genom(text: str) -> str | None:
    """SFS-numret i paragrafens avslutande ändringsnot, "Lag (2026:1318)."."""
    noter = _ANDRINGSNOT.findall(text)
    return noter[-1] if noter else None


def utan_andringsnot(text: str) -> str:
    """Lydelsen utan ändringsnot, för jämförelse mellan två versioner."""
    return _ANDRINGSNOT.sub("", text).strip()


_OMFATTNINGSDEL = re.compile(
    r"(?P<kap>\d+)(?:\s*[a-z])?\s*kap\b"
    r"|(?P<fran>\d+)(?P<bokstav>\s*[a-z]\b)?(?:\s*[-\u2013]\s*(?P<till>\d+))?"
)


def dela_nyckel(nyckel: str) -> tuple[str, int, str]:
    """Dela "6:2a" i ("6", 2, "a") och "36" i ("", 36, "")."""
    kapitel, _, nummer = nyckel.rpartition(":")
    siffror = nummer.rstrip("abcdefghijklmnopqrstuvwxyz")
    return kapitel, int(siffror), nummer[len(siffror) :]


def omfattar(omfattning: str, nyckel: str) -> bool:
    """Sant om en registerpost, "ändr. 4 kap 1 a, 10 §§", rör paragrafen."""
    kapitel, grund, bokstav = dela_nyckel(nyckel)
    aktuellt = ""
    for del_ in _OMFATTNINGSDEL.finditer(omfattning):
        if del_.group("kap"):
            aktuellt = del_.group("kap")
            continue
        if kapitel and aktuellt != kapitel:
            continue
        fran = int(del_.group("fran"))
        till = int(del_.group("till") or fran)
        inom = fran <= grund <= till
        if bokstav:
            # Ett intervall, "1 a-1 d" eller "5-8", kan rymma bokstaven.
            traff = inom and (
                bool(del_.group("till"))
                or (del_.group("bokstav") or "").strip() == bokstav
            )
        else:
            traff = inom and not (del_.group("bokstav") and fran == till)
        if traff:
            return True
    return False


_ANDRADE = re.compile(r"ändr\.(?P<del>[^;]*)")
_BETECKNAS = re.compile(r"betecknas(?P<del>.*?)(?=,?\s*nuvarande\b|;|\Z)", re.DOTALL)


def andrade_paragrafen(omfattning: str, nyckel: str) -> bool:
    """Sant om ändringen gav paragrafen ny lydelse under samma nummer.

    En ny paragraf har ingen äldre lydelse. En paragraf som "betecknas" om får
    ett nummer som tidigare hörde till en annan regel, som när 2 kap.
    regeringsformen skrevs om 2011. Då vore den gamla texten under numret inte
    en tidigare lydelse utan en annan bestämmelse.
    """
    kapitel = nyckel.rpartition(":")[0]
    for traff in _BETECKNAS.finditer(omfattning):
        mal = traff.group("del")
        if "§" in mal:
            if omfattar(mal, nyckel):
                return False
        elif kapitel and kapitel in re.findall(r"\d+", mal):
            # Hela kapitlet fick nytt nummer: "betecknas 13, 15 kap."
            return False
    return any(
        omfattar(traff.group("del").split("rubr.", 1)[0], nyckel)
        for traff in _ANDRADE.finditer(omfattning)
    )

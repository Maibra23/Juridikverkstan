"""Boken: sidan som ett uppslag på ett skrivbord av läder, med register i kanten.

Allt innehåll är vanliga Streamlit-element. Boken är bara bakgrunder och placering:

- hela huvudytan är en boksida, lädret syns runt om (stApp),
- rättsfallet är ett uppslag: två kolumner i behållaren ``uppslag``,
- registret i högerkanten är sidlänkar till övningsmodulerna, i trädets ordning.

Sidopanelens träd finns kvar och är den fullständiga navigeringen. Registret är en
genväg mellan rättsområden, som tumregistret i en tryckt lagbok.

Färger, typstorlekar och avstånd kommer ur :root i utils/css.py. Undantaget är
flikarnas färger, som hör till registret nedan.
"""

from __future__ import annotations

import html

import streamlit as st

from utils.navigation import övningsmoduler

# Kort registernamn och färg per övningsmodul. Varje färg är sin egen och vit text
# klarar 4,5:1 på alla. tests/test_bok.py vaktar båda, och att ingen flik saknas.
REGISTER: dict[str, tuple[str, str]] = {
    "Juridisk metod": ("Metod", "#5B4A3A"),
    "Statsrätt": ("Stat", "#2F4F8F"),
    "Förvaltningsrätt": ("Förvaltning", "#8A2C6B"),
    "Personrätt": ("Person", "#4A4E6B"),
    "Allmän förmögenhetsrätt": ("Förmögenhet", "#7A5C14"),
    "Avtalsrätt": ("Avtal", "#8E1B1B"),
    "Köprätt och konsumenträtt": ("Köp", "#3F5B4A"),
    "Fastighetsrätt": ("Fastighet", "#6B3F57"),
    "Skadeståndsrätt": ("Skadestånd", "#9A4A12"),
    "Arbetsrätt": ("Arbete", "#1F4A73"),
    "Associationsrätt": ("Bolag", "#3A3A3A"),
    "Fordringsrätt": ("Fordran", "#1F5F63"),
    "Familjerätt och successionsrätt": ("Familj", "#5A3F86"),
    "Straffrätt och processrätt": ("Straff", "#4F5A1E"),
}


def register_css() -> str:
    """En regel per flik. Färgen hör till fliken, även när den är öppen."""
    regler = []
    for nr, modul in enumerate(övningsmoduler()):
        _kort, farg = REGISTER[modul.namn]
        regler.append(
            f".st-key-flik_{nr} a, .st-key-flik_{nr} .bok-flik "
            f"{{ background: {farg} !important; }}"
        )
    return "\n".join(regler)


BOK_CSS = """
<style>
.stApp {
    background: var(--lader)
        radial-gradient(ellipse at 50% 30%, var(--lader-ljus), var(--lader-djup))
        fixed;
}
[data-testid="stHeader"] { background: transparent; }
/* Behållaren mäter huvudytan, inte fönstret: sidopanelen kan vara öppen eller
   stängd, och det är bokens bredd som avgör om två sidor får plats. */
[data-testid="stMain"] {
    background: transparent; container: bok / inline-size;
}

/* Boksidan. Ingen maxbredd sätts här (design_system.md 4). */
[data-testid="stMainBlockContainer"] {
    --sidmarginal: 48px;
    position: relative; width: calc(100% - 156px);
    margin: 28px 128px 48px 28px; padding: 40px var(--sidmarginal) 56px;
    background: var(--perg); border-radius: 4px;
    box-shadow: 0 30px 60px rgba(0, 0, 0, .55),
        6px 0 0 -2px var(--sidskugga), 9px 0 0 -2px var(--sidkant);
}

/* Svårighetsgraden hör till det genererade fallet, inte till väljaren bredvid. */
.st-key-fallval:has([data-testid="stSelectbox"]) .st-key-fallval_nytt {
    border-left: 1px solid var(--sidkant); padding-left: var(--s5);
}

/* Uppslaget: två sidor med skugga i falsen, ut till boksidans kanter. */
[data-testid="stLayoutWrapper"]:has(> .st-key-uppslag) {
    width: calc(100% + 2 * var(--sidmarginal)) !important;
    max-width: none !important; margin: 0 calc(-1 * var(--sidmarginal)) !important;
}
.st-key-uppslag { width: 100% !important; max-width: none !important; }
.st-key-uppslag [data-testid="stHorizontalBlock"]:has(.st-key-hogersida) {
    background: linear-gradient(90deg, var(--perg) 45%, var(--sidskugga) 49.7%,
        var(--fals) 50%, var(--sidskugga) 50.3%, var(--perg) 55%);
}
.st-key-vanstersida, .st-key-hogersida {
    padding: var(--s2) var(--sidmarginal) var(--s5);
}

/* Rubrikrött för primärknappen och sidans rubrikrader. */
/* Popovrar ritas utanför huvudytan men ska se ut som resten av sidan. */
:is([data-testid="stMain"], [data-testid="stPopoverBody"])
    [data-testid="stBaseButton-primary"] {
    background: var(--rubrik); border-color: var(--rubrik);
}
:is([data-testid="stMain"], [data-testid="stPopoverBody"])
    [data-testid="stBaseButton-primary"]:hover {
    background: var(--rubrik-mork); border-color: var(--rubrik-mork);
}
.jok-hero .eyebrow, .jok-section .eyebrow { color: var(--rubrik); }

/* Rättsfallet är sidans text, inte ett kort på sidan. */
.st-key-vanstersida .jok-case {
    background: none; border: 0; box-shadow: none; padding: 0; margin: 0;
}
.st-key-vanstersida .jok-case h3 {
    font-size: var(--t-fall); line-height: 1.15; font-weight: 600;
    margin-bottom: var(--s2);
}
.st-key-vanstersida .jok-case p { font-size: var(--t-h3); line-height: 1.7; }

/* Det steg du skriver i lyfts fram, övriga ligger kvar synliga. */
.st-key-hogersida [data-testid="stTextArea"] label p {
    font-family: var(--font-serif); font-size: var(--t-h3); font-weight: 600;
}
.st-key-hogersida [data-testid="stTextArea"]:focus-within label p {
    color: var(--rubrik);
}

/* Skrivfälten ska synas mot sidan. Fältet i fokus behåller Streamlits ram. */
[data-testid="stMain"] [data-testid="stTextAreaRootElement"]:not(:focus-within),
[data-testid="stMain"] [data-testid="stTextInputRootElement"]:not(:focus-within),
[data-testid="stMain"] [data-testid="stSelectbox"] [role="group"]:not(:focus-within),
[data-testid="stMain"] [data-baseweb="select"]:not(:focus-within) > div:first-child {
    border-color: var(--ram-falt) !important;
}
/* Samma sak för svarsalternativens ringar och för en framstegsrad på noll. */
:is([data-testid="stMain"], [data-testid="stPopoverBody"])
    [data-testid="stRadioOption"]:not(:has(input:checked))
    > div > div:first-child { border-color: var(--ram-falt); }
[data-testid="stMain"] [data-testid="stProgressBarTrack"] { background: var(--ram); }

/* Uppslagen lagtext: paragrafen som studenten själv har angett. */
.bok-paragraf {
    border-top: 1px solid var(--guld); border-bottom: 1px solid var(--guld);
    padding: var(--s3) 0; margin-top: var(--s4);
}
.bok-paragraf .ref {
    font-family: var(--font-mono); font-size: var(--t-etikett);
    color: var(--guld-text);
}
.bok-paragraf p {
    font-family: var(--font-serif); font-size: var(--t-brod); line-height: 1.55;
    font-variant-numeric: lining-nums; color: var(--bl); margin: var(--s1) 0 0;
    /* Lagtextens stycken och numrerade punkter är radbrytningar i texten. */
    white-space: pre-line;
}
.bok-paragraf .not {
    font-size: var(--t-etikett); color: var(--gra); margin-top: var(--s1);
}
.bok-paragraf .tidigare p {
    color: var(--gra); border-left: 2px solid var(--ram);
    padding-left: var(--s3);
}
.bok-paragraf summary {
    cursor: pointer; font-size: var(--t-ui); color: var(--bla);
    margin-top: var(--s2);
}
.bok-paragraf summary:focus-visible {
    outline: 2px solid var(--bla); outline-offset: 2px;
}
/* Lagtexten står bredvid fallet i uppslaget, och under Normfältet när sidorna
   staplas (se @container nedan). */
[data-testid="stLayoutWrapper"]:has(> .st-key-lagtext_smal) { display: none; }
/* När hela paragrafen är öppen vore inledningen en upprepning. */
.bok-paragraf:has(.hela[open]) > p { display: none; }

/* Registret i högerkanten. Det ligger sist i dokumentet och placeras här. */
[data-testid="stLayoutWrapper"]:has(> .st-key-register) {
    position: absolute; right: 0; top: 40px; width: 0 !important; height: 0;
    z-index: 3; overflow: visible;
}
.st-key-register {
    position: absolute; left: 6px; top: 0; width: 120px !important; gap: 5px;
}
.st-key-register > div, .st-key-register [class*="st-key-flik"],
.st-key-register [data-testid="stElementContainer"],
.st-key-register [data-testid="stPageLink"] {
    height: auto !important; min-height: 40px !important; margin: 0 !important;
    flex-shrink: 0 !important;
}
.st-key-register [data-testid="stPageLink"] a, .st-key-register .bok-flik {
    box-sizing: border-box; display: flex; align-items: center;
    width: 104px; height: 40px; margin: 0; padding: 0 10px;
    border-radius: 0 5px 5px 0; box-shadow: 2px 2px 4px rgba(0, 0, 0, .3);
}
.st-key-register [data-testid="stPageLink"] a p, .st-key-register .bok-flik {
    color: #FFFFFF; font-size: var(--t-etikett); font-weight: 600;
}
.st-key-register [data-testid="stPageLink"] a:hover { width: 110px; }
.st-key-register [data-testid="stPageLink"] a:hover p { text-decoration: underline; }
.st-key-register [data-testid="stPageLink"] a:focus-visible {
    outline: 3px solid var(--pa-lader); outline-offset: 2px;
}
/* Den öppna fliken är bredare och har en ljus kant mot sidan. */
.st-key-register .bok-flik { width: 116px; border-left: 4px solid var(--perg); }

/* Sidopanelen: innehållsförteckningen, ljus text på läder. */
[data-testid="stSidebar"] {
    background: var(--lader-djup); border-right: 1px solid var(--lader-kant);
}
[data-testid="stSidebar"] .jok-varumarke .namn,
[data-testid="stSidebar"] .jok-nav-under,
[data-testid="stSidebar"] [data-testid="stPageLink"] p { color: var(--pa-lader); }
[data-testid="stSidebar"] .jok-varumarke .tagline,
[data-testid="stSidebar"] .jok-nav-kategori,
[data-testid="stSidebar"] .jok-nav-gren,
[data-testid="stSidebar"] .jok-nav-kommer,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
    color: var(--pa-lader-2);
}
/* Streamlit tonar ned bildtexter med genomskinlighet, vilket sänker kontrasten. */
[data-testid="stCaptionContainer"] { opacity: 1; color: var(--gra); }
/* Vägen till den öppna sidan: vit, fet och med en linje i kanten, så att den
   syns även för den som inte skiljer de ljusa tonerna åt. */
[data-testid="stSidebar"] .aktiv {
    color: #FFFFFF; font-weight: 700; border-left: 3px solid var(--pa-lader);
    padding-left: var(--s2);
}
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover,
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] {
    background: var(--lader-ljus);
}
[data-testid="stSidebar"] a:focus-visible,
[data-testid="stSidebar"] button:focus-visible,
[data-testid="stExpandSidebarButton"]:focus-visible {
    outline: 2px solid var(--pa-lader); outline-offset: 2px; box-shadow: none;
}
[data-testid="stSidebar"] hr { border-color: var(--lader-kant); }
[data-testid="stSidebarCollapseButton"] *,
[data-testid="stExpandSidebarButton"] * { color: var(--pa-lader) !important; }

/* Knappen som öppnar sidopanelen hamnar ovanpå boksidan när man rullar. */
[data-testid="stExpandSidebarButton"] { background: var(--lader-djup) !important; }

/* Mellanbredd: två sidor får plats, men med smalare marginaler. */
@container bok (max-width: 1080px) {
    [data-testid="stMainBlockContainer"] { --sidmarginal: 32px; }
}
/* Smalare än så blir raderna för korta. Då läses boken en sida i taget. */
@container bok (max-width: 940px) {
    .st-key-uppslag [data-testid="stHorizontalBlock"]:has(.st-key-hogersida) {
        background: none; flex-direction: column;
    }
    .st-key-uppslag [data-testid="stHorizontalBlock"]:has(.st-key-hogersida)
        > [data-testid="stColumn"] {
        width: 100% !important; min-width: 100%; flex: 1 1 auto;
    }
    [data-testid="stLayoutWrapper"]:has(> .st-key-lagtext_bred) { display: none; }
    [data-testid="stLayoutWrapper"]:has(> .st-key-lagtext_smal) { display: block; }
    .st-key-fallval_nytt { border-left: 0 !important; padding-left: 0 !important; }
    .st-key-hogersida {
        border-top: 1px solid var(--ram); padding-top: var(--s5);
    }
}
/* Valen ovanför fallet radbryts, så att hela svårighetsskalan syns. */
@container bok (max-width: 760px) {
    .st-key-fallval, .st-key-fallval_nytt { flex-wrap: wrap; }
    .st-key-fallval > *, .st-key-fallval_nytt > * { flex: 1 1 100%; }
}
/* Telefon och liten platta: ingen kant för registret, sidopanelen räcker. */
@media (max-width: 1000px) {
    /* Marginalen är smalare än knappen som öppnar sidopanelen, så listen den
       sitter i måste täcka texten som rullar förbi. */
    [data-testid="stHeader"] { background: var(--lader-djup); }
    [data-testid="stMainBlockContainer"] {
        --sidmarginal: 18px; width: calc(100% - 16px);
        margin: 68px 8px 24px; padding: 24px var(--sidmarginal) 40px;
    }
    [data-testid="stLayoutWrapper"]:has(> .st-key-register) { display: none; }
    .st-key-vanstersida .jok-case h3 { font-size: var(--t-h2); }
}
/*REGISTER*/
</style>
"""


def inject_bok() -> None:
    """Injicera bokens CSS. Anropas efter utils.ui.inject_css()."""
    st.html(BOK_CSS.replace("/*REGISTER*/", register_css()))


def oppen_flik(kort: str) -> str:
    """Fliken för den öppna modulen: en markering, inte en länk till sig själv."""
    return (
        f'<span class="bok-flik" aria-current="page">{html.escape(kort)}'
        '<span class="sr-only">, öppen modul</span></span>'
    )


def rendera_register(aktiv_titel: str) -> None:
    """Tumregistret: en sidlänk per övningsmodul, i sidopanelens ordning.

    Kunskapstest listar redan samma moduler som länkar på själva sidan, så där
    skulle registret bara vara en andra kopia av sidans innehåll.
    """
    if aktiv_titel == "Kunskapstest":
        return
    with st.container(key="register"):
        for nr, modul in enumerate(övningsmoduler()):
            if modul.sida is None:
                continue
            kort, _farg = REGISTER[modul.namn]
            with st.container(key=f"flik_{nr}"):
                if modul.namn == aktiv_titel:
                    st.html(oppen_flik(kort))
                else:
                    st.page_link(modul.sida, label=kort, help=modul.namn)

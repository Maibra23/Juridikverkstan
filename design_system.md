# design_system.md: UI riktlinjer för juridikappen

Målbild: lugnt, förtroendeingivande och läsbart, som en lagbok uppslagen på ett skrivbord snarare än en dashboard. Designen ska bära långa textstycken (scenarier, analyser) utan trötthet.

## 1. Färgpalett

Definieras i .streamlit/config.toml och i en central CSS sträng i utils/css.py.

* **Bläck** `#1C1A17` : primär text och rubriker. Varmt svart, som tryckfärg på papper.
* **Pergament** `#FBF8F1` : boksidan. Varm off white som signalerar dokument och bok.
* **Panel** `#FFFFFF` : kortbakgrund, med tunn ram `#E2DACB`. Samma ramfärg i korten, i temat och runt graferna.
* **Myndighetsblå** `#2C5F8A` : länkar, aktiva flikar, valda kontroller, pågående steg. Temats `primaryColor`.
* **Rubrikrött** `#8E1B1B` : raden ovanför en rubrik, startsidans underrubrik och vyns enda primära knapp. Aldrig felmeddelanden; de har sin egen röda och alltid ord.
* **Läder** `#3B1A17` med ljusare och mörkare ton: ytan runt boken och sidopanelen.
* **Paragrafguld** `#B8860B` : sekundär accent, används uteslutande för lagrumschips och paragrafsymboler. Att guld alltid betyder lagrum ger snabb visuell igenkänning.
* **Godkänd** `#2E7D4F` : korrekt svar, verifierade referenser.
* **Varning** accent `#C9971C`, bakgrund `#FFF8E1`, ram och text `#8A6914` : overifierade lagrum, stale förklaringar. Ramar och text på varningsbakgrund använder den mörka nyansen så att kontrasten klarar WCAG (ram ≥ 3:1, text ≥ 4.5:1).
* **Fel** `#B3402A` : felaktiga svar. Röd med varm ton, inte alarmröd.

Kontrastkrav: all brödtext minst 7:1 mot bakgrund, accentfärger minst 4.5:1 (WCAG AA).

Härledda tokens i `:root` (utils/css.py), för färger som annars skulle
hårdkodas:

| Token | Värde | Användning | Kontrast |
|---|---|---|---|
| `--gra` | `#6B6459` | Metadata, dämpade etiketter | 5.5:1 mot vitt |
| `--gra-dampad` | `#736C5E` | "(kommer)"-rader i sidopanelen | minst 4.5:1 mot vitt och pergament |
| `--guld-text` | `#8A6608` | Guld som **text**, t.ex. paragrafspann i lagkorten | minst 4.5:1 mot vitt och pergament |
| `--rubrik` | `#8E1B1B` | Rubrikrött, även under vit text | minst 4.5:1 åt båda hållen |
| `--pa-lader`, `--pa-lader-2` | `#F1E6D6`, `#D9C9B4` | Text på läder, stark och dämpad | minst 4.5:1 mot lädrets toner |
| `--ram-falt` | `#8F8778` | Skrivfältens ram och svarsalternativens ringar | minst 3:1 mot pergament och vitt |

`--guld` (`#B8860B`) når bara cirka 3.2:1 och används därför endast för ramar,
linjer och grafnoder, aldrig för text. `tests/test_ui.py` räknar ut kontrasten
för de grå och guldfärgade texttokens och vaktar att typsnittsstackar och
gråtoner bara deklareras i `:root`. `tests/test_bok.py` räknar på resten.

config.toml bär paletten även för Streamlits egna komponenter, så att
st.success, st.error, st.warning och st.info, ramar och länkar följer appens
färger utan CSS-överskrivningar:
```toml
[theme]
primaryColor = "#2C5F8A"
backgroundColor = "#FBF8F1"
secondaryBackgroundColor = "#FFFFFF"
textColor = "#1C1A17"
linkColor = "#2C5F8A"
borderColor = "#E2DACB"
baseRadius = "0.5rem"
font = "Fira Sans, system-ui, ..."       # hela stacken står i config.toml
headingFont = "Spectral, Georgia, ..."
codeFont = "Fira Mono, ui-monospace, ..."
greenColor = "#2E7D4F"          # samt greenBackgroundColor = "#EAF4EE"
redColor = "#B3402A"            # samt redBackgroundColor = "#FBEDEA"
yellowColor = "#8A6914"         # samt yellowBackgroundColor = "#FFF8E1"
blueColor = "#2C5F8A"           # samt blueBackgroundColor = "#EAF1F7"

[client]
toolbarMode = "minimal"         # ingen Deploy-knapp i sidhuvudet
```

`tests/test_ui.py` läser filen och vaktar typsnitten och de semantiska färgerna.

## 2. Typografi

* **Rubriker**: Spectral. Serif för rubriker ger den juridiska, bokliga karaktären.
* **UI**: knappar, etiketter, fält, flikar, tabeller och bildtexter i Fira Sans. Kontroller ska se ut som kontroller, inte som brödtext.
* **Lång lästext**: scenarier, lagtext, tutorsvar och begreppsfält sätts i Spectral direkt i CSS-mallen, eftersom de läses som en text och inte som ett gränssnitt.
* **Lagrum och kod**: Fira Mono. Monospace för lagrum gör dem lätta att skanna och kopiera.
* **Filerna följer med appen.** Elva woff2-filer och licensen (SIL OFL) ligger i `static/fonts` och deklareras under `[[theme.fontFaces]]` i config.toml. Inget hämtas från en CDN eller från Google när appen körs. Reservstackarna i `:root` och i config.toml är samma, och `tests/test_ui.py` vaktar det.
* Filerna täcker latinska tecken. Pilar och matematiska tecken saknas i dem och ska därför inte användas i gränssnittstext.
* Graferna ritas i egna `components.html`-ramar dit appens typsnitt inte når. De använder systemets sans.
* Storlekar: brödtext 17px med radavstånd 1.65 (långläsning), rubriknivåer 34/28/22/18px, chips och metadata 13px.
* Maxbredd för löptext: 46rem. Scenariotext får aldrig löpa över hela skärmbredden.

### 2.1 Typskala

Åtta steg, en roll var, deklarerade som CSS-variabler i `:root` i CSS-mallen
`utils/css.py` (injiceras av `inject_css()` i `utils/ui.py`). Inga px-värden
för `font-size` får förekomma utanför den deklarationen, med ett dokumenterat
undantag för `utils/taxonomi_ui.py`s vis-network-iframe: den ritas i en egen
`components.html`-sandlåda dit appens `:root`-tokens inte når, så grafens
egna px-värden ligger utanför regelns räckvidd. `tests/test_ui.py` vaktar
det.

| Token | px | Roll |
|---|---|---|
| `--t-titel` | 48 | Appens namn på startsidan, bara där |
| `--t-hero` | 34 | Sidrubrik, en per sida |
| `--t-fall` | 28 | Rättsfallets rubrik i boken, sidrubrik på telefon |
| `--t-h2` | 22 | Avsnittsrubrik |
| `--t-h3` | 18 | Kortrubrik |
| `--t-brod` | 17 | Brödtext, scenarier |
| `--t-ui` | 15 | Kontroller, kortmetadata |
| `--t-etikett` | 13 | Kapitäler, chips, metadata |

### 2.2 Spacingskala

4px-bas: `--s1` 4, `--s2` 8, `--s3` 12, `--s4` 16, `--s5` 24, `--s6` 32,
`--s7` 48. Regeln som gör skalan meningsfull: **avstånd inom en grupp är alltid
mindre än avstånd mellan grupper.** Närhet är den starkaste grupperingssignal
som finns, och den bär struktur utan att kräva ramar.

Hörnradier: `--r1` 6, `--r2` 10, `--r3` 12 (pills behåller 999px). Kort
delar en enda skugga, `--skugga`. Typsnittsstackarna ligger i `--font-serif`,
`--font-mono` och `--font-sans`.

Skalan styr sidopanelens vertikala rytm (4.1), där den gör mest nytta: ett träd
fyra nivåer djupt blir läsbart av avstånden ensamma. Övriga marginaler är ännu
handsatta och konverteras när respektive komponent ändå ändras.

## 3. Komponentbibliotek (utils/ui.py)

Alla komponenter är Pythonfunktioner som ger HTML med klasser ur den centrala CSS strängen, ritad med `st.html`. Bokens egen form (sidan, uppslaget, registret, lädret) ligger för sig i `utils/bok.py`, se avsnitt 4.

* **render_lagrum_chip(ref)**: guldkantad pill med paragrafsymbol, lagrummet i monospace och lagens fulla namn som tooltip. Klick öppnar lagen.nu i ny flik. Verifierad chip har guldram, overifierad chip har varningsbakgrund och prefixet "Ej verifierad:".
* **render_rnts_steg(steg, vagrat)**: stepper i fyra steg (Rättsfrågan, Norm, Tillämpning, Slutsats) med statusikoner: tom cirkel (ej påbörjad), blå (under arbete), grön bock (godkänd), gul (behöver mer). I rättsfallsvyn är den vågrät och står ovanför fälten i alla bredder.
* **render_paragraf(ref, text, tidigare)**: uppslagen lagtext mellan två tunna guldlinjer. Lång text visas med sin inledning och resten bakom "Visa hela paragrafen". Finns en äldre lydelse ligger den hopfälld under "Visa tidigare lydelse", i dämpad ton och märkt "Gäller inte längre". Används bara för lagrum som studenten själv har skrivit och som registret har verifierat.
* **titelsida(namn, devis, ingress)**: startsidans titelsida, vänsterställd som resten av boken. Appens namn är sidans enda `h1`.
* **render_case(rubrik, metadata, scenariotext)**: scenariokort med rubrik,
  faktatext, diskret metadatarad (svårighetsgrad, uppskattad tid) och en tunn
  guldlinje överst. Basen för alla innehållsblock. `render_kort` och
  `summary_box` är borttagna: de användes inte, och `render_kort` bar en
  ikonparameter som stred mot ikonförbudet i 4.1.
* **render_tutortext(text, rapport)**: tutorsvar där verifierade lagrum ersatts av chips och overifierade avsnitt fått gul markering. RNTS rubrikerna i svaret renderas som små kapitäler i myndighetsblått.
* **render_varning(text)** och **render_info(text)**: gula respektive blå informationskort, används för budgettak, stale förklaringar och disclaimer. Båda tillåter **fet** och *kursiv*; resten av texten escapas.

**Knappar.** Exakt en primär knapp per vy, för vyns huvudsakliga nästa steg: CTA:n på Hem, "Be tutorn granska min analys" i rättsfallsfliken, "Generera nytt rättsfall" på Kunskapsutmaning (sidans enda handling). Den primära knappen är rubrikröd med vit text. Blått är länkar, fokus och val, så rött och blått säger alltid olika saker. Valfria eller upprepade handlingar är sekundära: generering i modulfliken, tutorn i quizet, "Svara", "Rätta", facitgrinden, rensknappar. Navigering görs med `st.page_link`, och sidlänkar i innehållsytan har länkfärg.

**Upprepade övningsobjekt** (quizfråga, lagrumsjaktsuppgift, Kunskapstests modulrader) ligger i `st.container(border=True)` i stället för mellan avdelare; ramen ärver temats `borderColor` och `baseRadius`.

**Återkoppling och notiser.** En sorts komponent per behov, så att samma sak alltid ser likadan ut:

| Behov | Komponent |
|---|---|
| Omedelbart rättningsresultat | `st.success` eller `st.error` (temafärgade via config.toml), alltid med ord, aldrig enbart färg |
| Saknad inmatning | `st.warning` |
| Förklarande eller bestående notis, tomlägen | `render_info` |
| Risk, overifierade lagrum, tak | `render_varning` |
* **render_statuspanel()**: sidopanelens LLM status som en rad. I normalläget står det bara att tutorn är tillgänglig. Raden utökas först när något faktiskt är begränsat, och säger då olika saker: är tutorn otillgänglig namnger den vad som ändå fungerar utan den, och återstår mindre än en fjärdedel av något tak visar den anrop kvar i sessionen och i dag. Modellnamnet visas bara i det utökade läget.
* **render_quizfraga(fraga)**: ännu inte byggd. Quizfrågan ritas i dag direkt i
  `utils/modulvy.py` med fet markdown och en radio. Komponenten ligger i etapp 2.

## 4. Layout och navigering

* **Boken** (`utils/bok.py`): huvudytan är en papperssida som ligger på läder, och sidopanelen är av samma läder. Formen bär en funktion: rättsfallet och analysen ligger på var sin sida av ett uppslag, precis som en student arbetar med lagboken öppen bredvid sina anteckningar.
* **Registret**: tolv färgade flikar i sidans högerkant, en per övningsmodul, som tumregistret i en lagbok. Det är en genväg och aldrig den enda vägen: sidopanelens träd är appens fullständiga navigering. Namnen är kortformer (Avtal, Köp, Straff) och ligger tillsammans med färgerna i `REGISTER`. Den öppna modulens flik är ingen länk, är bredare än de andra och har `aria-current`. Registret ligger sist i dokumentet, så att tangentbordet når sidans innehåll före de tolv genvägarna. Det visas inte på Kunskapstest, som redan listar alla moduler, och inte när fönstret är 1000 px eller smalare.
* **Brytpunkter**: boken mäter sin egen bredd med en container query, eftersom sidopanelen kan vara öppen eller stängd i samma fönster. Under 940 px staplas uppslagets två sidor, under 760 px även raden för fallval. Vid fönsterbredd 1000 px och smalare försvinner lädret runt sidan och listen med menyknappen blir ogenomskinlig.
* **Text som överlever ett sidbyte**: `utils/bevara.py` kopierar det studenten skrivit innan en sida byts och lägger tillbaka det efteråt. Registret gör det lätt att hoppa mellan moduler, och då får ett hopp aldrig kosta en halvskriven analys.

* **Innehållskolumnen**: appen kör `layout="wide"` och innehållet följer boksidans bredd, utan en egen smalare spalt. En centrerad kolumn på 46 rem prövades 2026-08-07 och valdes bort: den gjorde varje sida smal, inte bara löptexten, och Rättskartan och Kunskapskartan behövde undantag för att deras grafer inte skulle klämmas ihop. 46 rem-regeln i avsnitt 2 gäller därför appens egna innehållsblock (`.jok-*`), som sätter sin egen maxbredd. Följden att Streamlits egna widgets (captions, knappar, flikar) saknar breddtak är accepterad.
* **Startsidan**: titelsida med appens namn, en rad om vad den tränar och en mening om metoden, disclaimer, en enda call-to-action-knapp (pekar på nästa ej påbörjade ovningsmodul i kursordning, med en rad som säger varför; först när alla övningsmoduler är påbörjade faller den tillbaka på senast besökta modul) och en framstegssektion (påbörjade moduler, genomförda rättsfall och quizresultat som tre tal med etikett via `stat_rad`, en rad om att sessionen är flyktig, exportknappar). Under disclaimern RNTS-metodens fyra steg som en numrerad lista (`pipeline_steps`), ren text utan ram så att den inte misstas för navigering. Ingen modullista: sidopanelen är appens enda navigering, så startsidan visar var du är i appen i stället för att upprepa vad som redan finns i den. Disclaimer i sidfoten.
* **Modulsida**: tre flikar i fast ordning: Rättsfall, Quiz, Lagrumsjakt. Samma struktur i alla moduler så att navigationen blir automatisk.
* **Case vyn**: fallet först. Ordningen i rättsfallsfliken är: TRÄNAR-raden, "Välj rättsfall", en ram "Nytt fiktivt rättsfall" med svårighetsgrad och en sekundär genereringsknapp ("Visa appens rättsfall" visas där bara när ett genererat fall är aktivt), sedan uppslaget: rättsfallet på vänster sida, och på höger sida en vågrät stepper ovanför RNTS-fälten. Alla fyra fälten syns samtidigt. Sidorna staplas i samma ordning när boken blir smal. Scenariokortets metadatarad säger alltid källan: "Appens rättsfall" eller "Genererat rättsfall, lagrum kontrollerade mot registret". Knappordning: primär "Be tutorn granska min analys" (flikens enda primära knapp), sekundär "Jag har försökt, visa facit" bakom en upplåsningsgrind; facit visas först efter klick, inte i en alltid synlig expander. Fallsidan följer inte med när man rullar: lagtexten under fallet gör sidan för hög för det.
* **Granskningsstatus**: sist i facit står en rad i bildtextstorlek som säger om en jurist har granskat det, vem och när. Den är aldrig en varning eller en ikon.
* **Uppslagen lagtext**: när studenten har skrivit ett lagrum som registret verifierar visas paragrafens text. I uppslaget står den under rättsfallet, och när sidorna staplas under Normfältet, så att fältet inte flyttar sig medan man skriver. Högst tre paragrafer visas. Appen visar aldrig en paragraf som studenten inte själv har angett, för då vore uppslaget ett facit.
* **Modulsidans rubrikrad**: raden ovanför titeln visar modulens plats i rättssystemet ("CIVILRÄTT / FÖRMÖGENHETSRÄTT / KONTRAKTSRÄTT"), härledd ur navigeringsträdet, i stället för att upprepa titeln.
* **Kunskapstest**: ett nav, inte en lista. En ram per modul med quizfrågor i appens ordning: länk till modulen, "x av y besvarade", andel rätt och en framstegsstapel. Listan visas även i tomläget, så att sidan aldrig är en återvändsgränd.
* **Sidopanel**: modulnavigering överst, en rad LLM-status nederst. Statusraden
  utökas med detaljer först när något faktiskt är begränsat (under en fjärdedel
  av ett tak återstår, eller tutorn är otillgänglig): driftinformation ska inte
  konkurrera med navigeringen i normalläget. Ingen modellväljare, den var
  utvecklaryta i en app som vem som helst kan öppna.

## 4.1 Navigeringshierarki

Sidopanelen speglar svensk rätts systematik i stället för filordningen i sidor/. Trädet är data i `utils/navigation.py` och ritas av `render_sidopanel` i `utils/ui.py`. Fyra nivåer, som skiljs åt med indrag, storlek och färgstyrka, aldrig med ikoner:

| Nivå | Exempel | Komponent | Typografi och färg |
|---|---|---|---|
| Huvudkategori | CIVILRÄTT | `.jok-nav-kategori` | `--t-etikett`, monospace, versaler, teckenmellanrum 0.1 em, dämpad (`--pa-lader-2`), fet. |
| Underkategori | Förmögenhetsrätt | `.jok-nav-under` | `--t-etikett`, halvfet, ljus (`--pa-lader`). Marginal ovanför för att gruppera. |
| Undergren | Kontraktsrätt | `.jok-nav-gren` | `--t-etikett`, halvfet, dämpad (`--pa-lader-2`), indrag `--s3`. |
| Modul (byggd) | Avtalsrätt | `st.page_link` | Ljus text (`--pa-lader`), ljusare läder bakom den öppna sidan. |
| Modul (planerad) | Statsrätt och förvaltningsrätt (kommer) | `.jok-nav-kommer` | `--t-etikett`, dämpad (`--pa-lader-2`), indrag `--s3`. Aldrig klickbar. En rad per grupp, inte en rad per modul. |

Regler:

* Endast moduler med en faktisk sida är länkar. Planerade moduler visas gråtonade med suffixet "(kommer)" så att appens omfattning syns utan att ge trasiga länkar. **Flera planerade moduler i samma grupp delar en rad** ("Statsrätt och förvaltningsrätt (kommer)"): de går ändå inte att öppna, så de behöver inte var sin rad för att visa att de finns. Omfattningen syns, raderna kostar mindre.
* **En grupp vars enda barn är en modul med samma namn ritar ingen egen rubrik.** Raden skulle bara upprepa ordet direkt under sig självt, vilket Personrätt gjorde bokstavligen. Gruppen finns kvar i `NAV_TRAD`, så systematiken och `rubrikkedja()` är oförändrade, det är bara raden som utgår. Villkoret är namnidentitet, **inte** "har bara ett barn": modullänkar ritas av `st.page_link` och saknar indrag, så grupprubriken är det enda som knyter en modul till sin gren. Fäller man Ersättningsrätt hamnar Skadeståndsrätt visuellt under Kontraktsrätt, och panelen påstår då något juridiskt falskt. Rubriker som bär doktrin står kvar även med ett enda barn.
* Hela trädet visas samtidigt. Panelen har inga hopfällbara sektioner: en navigering som måste öppnas döljer appens struktur i stället för att visa den, och studenten ska kunna se hela rättssystemet på en gång. Panelen kortas därför genom att ta bort upprepning, aldrig genom att gömma innehåll bakom ett klick.
* Den vertikala rytmen följer spacingskalan i 2.2: avståndet mellan huvudkategorier (`--s5`) är större än mellan undergrenar (`--s2`), som i sin tur är större än mellan raderna inom en gren (`--s1`). Närheten bär grupperingen, så panelen klarar sig utan ramar och avdelare.
* **Vägen till den öppna sidan** markeras på varje rubrik ovanför den: vit text, fet stil och en linje till vänster. Linjen betyder alltid "här är du" och används inte till något annat i panelen.
* Paragrafguld (`--guld`) används aldrig i navigeringen. Guld är reserverat för lagrum enligt avsnitt 1.
* Nivåerna får inte skiljas åt med emoji eller ikoner. Hierarkin bärs av indrag
  och färgstyrka. **Förbudet gäller hela appen**, inte bara navigeringen: inga
  emoji, inga dekorativa glyfer (tärningar, rundpilar, statusprickar) och inga
  teckenbaserade ikoner i komponenter. Tillstånd ritas med CSS-form, som
  RNTS-steppern gör. Enda dokumenterade undantaget är `page_icon` i
  `streamlit_app.py`: webbläsarflikens identitet är inte appkrom, och där gör en
  ikon något ett ord inte kan. `tests/test_sprak.py` vaktar regeln.

## 4.2 Rättskartan: appens orienteringssida

Rättskartan (`sidor/16_Rattskartan.py`) är appens karta över rättssystemet och är fullständig på dag noll: den kräver varken tutor eller genomförda övningar. Den ska inte förväxlas med **Kunskapskartan**, som är studentens personliga graf och växer med de egna rättsfallen.

Sidan har tre flikar i fast ordning:

| Flik | Innehåll | Datakälla |
|---|---|---|
| Systemet | Taxonomigraf + områdesträd med ett kort per lag | `utils/rattssystem_graf.py` ur `data/rattssystem.json` + lagrumsregistret |
| Falltypsguide | Sökbar tabell "vilken lag gäller för mitt fall?" | `utils.rattskarta.falltypsguide()` |
| Nyckelbegrepp | Begreppsbank grupperad per delområde | `data/nyckelbegrepp.json` |

**Taxonomigrafens visuella kanaler.** Hierarkin bärs av tre oberoende kanaler, aldrig av ikoner:

* **Färg = huvudgren.** Rättens två huvudgrenar har var sin färg: offentlig rätt (`#6B6459`) och civilrätt (`#2C5F8A`). Färgen ärvs nedåt genom hela grenen, så en nods färg alltid svarar på frågan "offentlig rätt eller civilrätt?". Källan är trädets toppgren i `data/rattssystem.json`; färgerna definieras som `GRENFARGER` i `utils/taxonomi_ui.py`.
* **Storlek = nivå.** Roten störst (26 px), lagarna minst (13 px). Trädet är ojämnt djupt (upp till sex nivåer på civilrättssidan), så storleken följer djupet, inte en fast nivålista.
* **Form = grupp.** Lagar är cirklar, strukturnoder rutor.

**Lagkortets lagavsnitt.** Paragrafspannet bär paragrafguld eftersom det är ett lagrum; kapitelrubriken bär bläck eftersom den är struktur. Det är samma regel som i avsnitt 1: guld betyder alltid lagrum, och kopplingen får inte brytas av navigeringsfärger. Täckningsraden ("appen behandlar 6 av lagens 38 kapitel") sätts i kapitälhöjd till höger om AVSNITT-etiketten och är avsiktligt lågmäld, den ska kunna läsas, inte dominera kortet.

Paragrafguld används **enbart** för lagnoder, aldrig för någon strukturnivå. Det är samma regel som i avsnitt 1: guld betyder alltid lagrum eller lag, och den kopplingen får inte brytas av navigeringsfärger. Färglegenden ritas som riktiga färgrutor (`.jok-swatch`), aldrig som prosa i en caption.

**Klickbarhet.** Endast noder med `url` är klickbara, och `url` sätts bara på lagnoder. Klick öppnar lagen.nu i ny flik; strukturnoder är inerta genom konstruktion, inte genom ett villkor i klickhanteraren.

**Begreppskort.** Varje begrepp visas med fyra fasta fält i denna ordning: Definition, Varför det spelar roll, Exempel, och Så känner du igen det i ett scenario. Det sista fältet får guldstreckad ram eftersom det kopplar begreppet till RNTS-steget Rättsfrågan: det är signalorden i scenariot som ska få studenten att välja rätt norm. Kontrastpar (behörighet vs befogenhet och liknande) får dessutom en framhävd `skillnaden`-rad direkt under definitionen.

**Deterministiskt först.** Flikarnas grunddata är verifierad mot lagrumsregistret och fungerar utan LLM. Endast knappen "Förklara djupare med tutorn" anropar modellen, och den ligger i en popover (inte en expander, eftersom korten redan ligger i områdesexpanders och Streamlit inte tillåter nästlade expanders). LLM-svaret läggs alltid **under** grunddatan och ersätter den aldrig.

## 4.3 Sidhjälp

Varje sida inleds med en hopfälld `render_sidhjalp(...)`, en `st.expander("Så använder du den här sidan")` med 3 till 5 korta, handlingsorienterade punkter. Stängd som standard så att den inte konkurrerar med innehållet för den som redan vet. Kompletteras av `help=` på de kontroller vars beteende inte framgår av etiketten.

## 5. Presentationsriktlinjer för juridiskt innehåll

* Lagrum skrivs alltid i standardform ("36 § AvtL", "3 kap. 1 § ÄB") och alltid som chip, aldrig som ren text, så att varje norm är ett klick från källan.
* Skilj visuellt på **norm** (guldchip), **fakta** (brödtext i scenariokort) och **bedömning** (tutortext med blå RNTS rubriker). Blanda aldrig dessa i samma visuella stil.
* Rekvisit listas som avbockningsbara punkter i facit, ett rekvisit per rad, så att subsumtionen blir synlig.
* Alternativa utfall i slutsatser markeras med prefixet "Alternativt:" i kursiv, aldrig gömda i löptext.
* Tomma tillstånd: innan studenten skrivit något visar tutorpanelen en kort instruktion om RNTS i stället för en tom yta.
* Fel och varningar formuleras alltid handlingsorienterat ("Kontrollera paragrafen på lagen.nu") och aldrig skuldbeläggande.
* Varje övningsaktivitet inleds med en dämpad kapitälrad som säger vilket
  RNTS-steg den tränar ("TRÄNAR: NORM"). Avbildningen aktivitet -> steg ägs av
  `utils/rnts.py`, som också är den enda platsen i koden där stegens namn
  definieras. Skälet är pedagogiskt: utan etiketten ser studenten fyra separata
  övningstyper i stället för fyra ingångar till samma förmåga.
* TRÄNAR-raden ritas alltid efter flikens tomhetskontroll, aldrig före: en flik
  utan övningsinnehåll ska inte annonsera vad den skulle ha tränat.

## 6. Ton och mikrocopy

Saklig, varm och kortfattad svenska. Du tilltal. Inga utropstecken i bedömningar. Exempel: "Din norm stämmer. Tillämpningen behöver koppla ond tro till att köparen kände till felet." Systemmeddelanden om budget förklarar alltid vad som fortfarande fungerar.

## 7. Framsteg och kontinuitet

Framstegen är sessionsbundna: allt ligger i `st.session_state` och försvinner när
fliken stängs. Målgruppen är publik och anonym, så det finns ingen inloggning och
därmed ingen ärlig serverlagring per student. Studenten sparar därför själv en fil
och öppnar den nästa gång.

Regeln: **säg det rent ut, och peka på lösningen i samma andetag.** "Framstegen
gäller den här sessionen. Stänger du fliken är de borta, ladda ner dem nedan för
att behålla dem." Aldrig bara antytt i en rubrik. En student som förlorat en
timmes arbete utan varning kommer inte tillbaka, och tillit är en förutsättning
för ansträngning.

Obsidianvalvet är därför inte en teknisk detalj utan appens repetitionsmekanism,
och framställs som det ("Läs om det du gjort i morgon"). Tomma tillstånd visar
aldrig nedladdningsknappar för innehåll som inte finns.

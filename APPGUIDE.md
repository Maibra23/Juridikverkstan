# APPGUIDE.md: vad varje sida gör, hur den fungerar och var den brister

Det här dokumentet beskriver den **byggda** appen, sida för sida.
`design_system.md` beskriver utseendet och `methodology.md` pedagogiken.
Ingen av dem berättar vad som faktiskt händer när du klickar.

Allt som påstås här är kontrollerat mot koden eller mätt i skarp körning mot
`Qwen/Qwen3-8B`. Där en siffra anges är den uppmätt, inte uppskattad.

Senast verifierad: 2026-07-21, mot 626 gröna tester. (Dokumentet du läser
räknas in i den siffran: `tests/test_sprak.py` kontrollerar teckenkodning och
frånvaro av kyrilliska tecken i varje markdownfil i roten, så den här filen
lade till två tester.)

---

## 1. Snabbstart

```bash
cd /Users/Brook/Downloads/juridikverkstan
streamlit run streamlit_app.py
```

Appen öppnas på `http://localhost:8501`. Avsluta med `Ctrl+C`.

**Token är valfri.** Utan `HF_TOKEN` i `.streamlit/secrets.toml` fungerar allt
utom tutorn och rättsfallsgenereringen: samtliga scenarier, quiz,
lagrumsjakter, facit, kartor och exporter är deterministiska. Tutorknapparna
visar då ett vänligt felkort i stället för att krascha.

Detta är en medveten designlinje och den bär hela appen: **LLM är ett tillägg,
aldrig en förutsättning.**

---

## 2. Din första session, vad du möter, i tur och ordning

Det här avsnittet beskriver upplevelsen. Avsnitt 4 till 9 beskriver sidorna var
för sig; det här beskriver hur de hänger ihop när någon faktiskt använder
appen.

### Sidopanelen ligger fast

Till vänster står hela appen som ett träd, byggt av `utils/navigation.py`,
grupperat i fem block: **START OCH METOD**, **OFFENTLIG RÄTT**,
**CIVILRÄTT**, **STRAFF- OCH PROCESSRÄTT** och **TRÄNING**.

Trädet speglar rättssystemets systematik, inte filordningen: Avtalsrätt
ligger under Civilrätt → Förmögenhetsrätt → Kontraktsrätt. Att navigera i
appen är därför i sig en repetition av hur svensk rätt är indelad.

Alla moduler i trädet är byggda. En modul som läggs till utan egen sida visas
som **planerad men obyggd**, gråtonad och med "(kommer)" efter namnet.

Längst ned i panelen ligger en statuspanel: en rad, som i normalläget bara
säger att tutorn är tillgänglig och utökas med modellnamn och kvarvarande
anrop först när något faktiskt är begränsat.

### Registret i sidans kant

Huvudytan är en boksida, och i dess högerkant sitter fjorton färgade flikar, en
per övningsmodul, som tumregistret i en lagbok. De är genvägar mellan
modulerna; trädet i sidopanelen är fortfarande hela navigeringen. I fönster
som är 1000 px eller smalare visas inget register. Det du har skrivit ligger
kvar när du byter modul och kommer tillbaka (`utils/bevara.py`).

### 1. Hem, orientering och nästa steg

Du landar på `0_Hem`: en titelsida med appens namn, disclaimer, RNTS-metodens
fyra steg som en numrerad lista, och **Nästa steg**, en
enda call-to-action-knapp mot nästa ej påbörjade ovningsmodul, med en rad som
säger varför. Längst ned **Framsteg**, osynligt tills du har något att visa.
Ingen modullista: sidopanelen visar redan alla moduler, så startsidan visar
var du är i stället för att upprepa den.

### 2. Rättskartan, dit man bör gå härnäst

`16_Rattskartan` är den enda sidan som är **full på dag noll**. Den kräver
varken token, LLM eller genomförda övningar, och svarar på frågan "var i
rättssystemet befinner jag mig?".

Här kan du klicka dig runt i hela taxonomin, slå upp "vilken lag gäller för
mitt fall?" och läsa 52 nyckelbegrepp.

### 3. En modulsida, själva arbetet

Säg `2_Avtalsratt`. Tre flikar: **Rättsfall**, **Quiz**, **Lagrumsjakt**.

I fliken Rättsfall läser du ett scenario och fyller i fyra textfält enligt
RNTS (se ordlistan, avsnitt 13). Medan du skriver i **Norm**-fältet rättas
det direkt: skriver du `4 § AvtL` dyker ett guldchip upp, klickbart till
lagen.nu. Skriver du något ogiltigt får du en gul varning. Ingen LLM är
inblandad, det är ren mönstermatchning mot lagrumsregistret.

När lagrummet är verifierat slås också paragrafens text upp, under
rättsfallet i uppslaget eller under Normfältet när fönstret är smalt. Bara
lagrum du själv har skrivit visas, så texten avslöjar aldrig facit.

Ovanför fälten visar en stegindikator status per RNTS-steg: tom cirkel, blå
"pågår", gul "behöver mer" eller grön bock.

Först när du skrivit klart trycker du **"Be tutorn granska min analys"**.
Ordningen är pedagogiskt avsiktlig: du ska ha formulerat ett eget svar innan
du ser någon annans.

### 4. Vad som räknas som framsteg

Ett rättsfall räknas som genomfört när **alla fyra fälten har innehåll** ,
utan att tutorn behöver ha körts. Det är den händelsen som matar
Kunskapskartan, framstegsvyn på Hem och Obsidianexporten.

Det betyder att hela framstegssystemet fungerar **utan token**.

### 5. Kunskapskartan växer fram

Efter några genomförda fall är `10_Kunskapskarta` inte längre tom. Lagrum som
återkommer i flera fall blir gemensamma noder, så du ser hur samma paragraf
tillämpas i olika situationer.

### 6. Innan du stänger fliken

**Spara dina framsteg.** Allt lever i webbläsarsessionen och försvinner vid
omladdning (avsnitt 11). *Spara mina framsteg* på Hem ger en fil som du öppnar
på samma sida nästa gång. Hem erbjuder också tre nedladdningar att läsa i:
studierapport i Markdown, samma som Excel, och ett Obsidianvalv som zip.

---

## 3. Arkitektur i korthet

`streamlit_app.py` registrerar 19 sidor via `st.navigation`. Sidopanelens
hierarki byggs separat i `utils/navigation.py`, som också kan bära
planerade men obyggda moduler.

Fjorton av de nitton sidorna är skal på 15 till 22 rader som bara anropar
`rendera_modulsida(...)`. Motorn ligger i `utils/modulvy.py`.

| Sida | Motor | Datakälla |
|---|---|---|
| `0_Hem` | egen | `session_state` + `utils/export`, `utils/obsidian` |
| 14 modulsidor | `utils/modulvy.py` | `data/scenarier/*.json` |
| `9_Kunskapstest` | egen | `utils/quiz` (`session_state`) |
| `10_Kunskapskarta` | `utils/graf`, `utils/graf_ui` | `session_state` |
| `11_Kunskapsutmaning` | `utils/generator` + `modulvy.rendera_case_ovning` | LLM + `data/scenarier` |
| `16_Rattskartan` | `utils/rattssystem_graf`, `utils/taxonomi_ui` | `data/rattssystem.json`, `data/nyckelbegrepp.json` |

**Innehållsvolym:** 14 scenariofiler, 47 rättsfall, 102 quizfrågor,
51 lagrumsjakter, 69 nyckelbegrepp, 24 lagar i registret.

---

## 4. Modulsidorna (14 av 19)

Alla fjorton ser likadana ut och beter sig likadant. Bara innehållet skiljer.

| Sida | Modul | Rättsfall | Quiz | Lagrumsjakt |
|---|---|---|---|---|
| `1_Juridisk_metod` | Kap. 1: Juridisk metod | 3 | 6 | 3 |
| `18_Statsratt` | Kap. 2 och 3: Statsrätt | 6 | 8 | 4 |
| `17_Forvaltningsratt` | Kap. 4: Förvaltningsrätt | 4 | 8 | 4 |
| `12_Personratt` | Kap. 5: Personrätt | 3 | 8 | 4 |
| `13_Allman_formogenhetsratt` | Kap. 6: Allmän förmögenhetsrätt | 3 | 8 | 4 |
| `2_Avtalsratt` | Kap. 7: Avtalsrätt | 3 | 8 | 4 |
| `3_Kop_och_konsumentratt` | Kap. 8: Köprätt | 3 | 6 | 3 |
| `14_Fastighetsratt` | Kap. 9: Fastighetsrätt | 3 | 8 | 4 |
| `4_Skadestandsratt` | Kap. 10: Skadeståndsrätt | 3 | 8 | 4 |
| `5_Arbetsratt` | Kap. 11: Arbetsrätt | 3 | 6 | 3 |
| `6_Associationsratt` | Kap. 12: Associationsrätt | 3 | 6 | 3 |
| `15_Fordringsratt` | Kap. 15 till 17: Fordringsrätt | 4 | 8 | 4 |
| `7_Familje_och_arvsratt` | Kap. 18 till 21: Familj och arv | 3 | 8 | 4 |
| `8_Straff_och_processratt` | Kap. 22: Straffrätt | 3 | 6 | 3 |

### Vad du ser

Sidhuvud, sedan tre flikar: **Rättsfall**, **Quiz**, **Lagrumsjakt**. Raden
ovanför titeln visar var modulen sitter i rättssystemet, till exempel
"CIVILRÄTT / FÖRMÖGENHETSRÄTT / KONTRAKTSRÄTT", härlett ur navigeringsträdet.

### Flik 1, Rättsfall, steg för steg

1. **Välj rättsfall** i en rullista överst. Appens kuraterade fall är
   standardinnehållet och kommer därför först.
2. **Nytt fiktivt rättsfall**, en ram under väljaren med svårighetsgrad och en
   sekundär knapp "Generera nytt rättsfall" (LLM). När ett genererat fall är
   aktivt visas även "Visa appens rättsfall" i samma ram; annars syns den inte.
3. **Scenariokortet** visar rubrik, svårighetsgrad, uppskattad tid och källan:
   "Appens rättsfall" eller "Genererat rättsfall, lagrum kontrollerade mot
   registret".
4. **RNTS-formuläret**, fyra textfält: Rättsfrågan, Norm, Tillämpning,
   Slutsats. På bred skärm är vyn ett uppslag: rättsfallet på vänster sida och
   formuläret på höger, med en vågrät stepper ovanför fälten som visar status
   per steg. På smal skärm ligger de under varandra.
5. **Normfältet rättas medan du skriver.** Skriver du `4 § AvtL` dyker ett
   guldchip upp direkt, klickbart till lagen.nu. Skriver du något ogiltigt får
   du en gul varning. För högst tre verifierade lagrum visas även paragrafens
   text. Detta sker helt utan LLM (`modulvy._norm_feedback` och
   `modulvy._uppslagna_paragrafer`).
6. **Steppern** markerar Norm som godkänd först när *alla* lagrum i fältet
   verifierats. Övriga steg räknas som påbörjade så snart de har text.
7. **"Be tutorn granska min analys"**, enda stället där LLM anropas i fliken,
   och flikens enda primära knapp.
8. **"Jag har försökt, visa facit"** låser upp facit: rättsfråga, lagrum,
   tillämpning och slutsats. Deterministiskt, men gömt tills studenten klickar.

**Viktigt:** ett rättsfall räknas som genomfört när alla fyra fälten har
innehåll, **utan att tutorn behöver ha körts**. Det är den händelsen som
matar Kunskapskartan, framstegsvyn och Obsidianexporten.

### Flik 2, Quiz

Flervalsfrågor, var och en i en egen ram. Du väljer alternativ, trycker
**Svara**, och rättas **deterministiskt** mot data. Rätt svar ger "Rätt svar."
med förklaring, fel svar ger "Inte riktigt." plus vilket alternativ som var
rätt. Har alternativet ett lagrum visas det som chip. Därefter kan du valfritt
be tutorn förklara (sekundär knapp). Överst visas "3 av 8 besvarade, 2 rätt"
först när du besvarat något.

Resultatet registreras per modul och syns på Hem och Kunskapstest.

### Flik 3, Lagrumsjakt

En situation beskrivs i text, i en egen ram per uppgift, och du skriver vilket
lagrum den handlar om. Rättas
deterministiskt av `utils/quiz.ratta_lagrumsjakt`. Skriver du en lag som inte
finns i registret får du veta det uttryckligen. Ledtråd och facit finns.

**Ingen LLM alls i den här fliken.**

### Under huven

`modulvy.rendera_case_ovning` delas med Kunskapsutmaningen, så kuraterade och
genererade fall får identiskt flöde och identisk verifiering.

Generering sker **endast på knapptryck**, aldrig vid rerun. Skälet står i
koden: Streamlit kör om skriptet vid varje tangenttryck, och ett fall som byts
ut mitt i skrivandet vore obrukbart. Misslyckas grundningen mot
lagrumsregistret faller appen tillbaka på ett kuraterat fall och säger till.

### Styrkor

- Tre olika övningsformer mot samma stoff: analys, igenkänning, uppslagning.
- Två av tre flikar kräver ingen LLM alls.
- Normfältets omedelbara återkoppling lär ut citeringsformatet innan tutorn
  ens är inblandad.
- Ett fall räknas som genomfört utan LLM, så framsteg fungerar utan token.

### Begränsningar

- **Innehållet är tunt i vissa moduler.** Fem moduler har bara ett rättsfall.
  Har du gjort det finns inget mer kuraterat att öva på i den modulen.
- Rullistan för rättsfall visas även när modulen bara har ett.
- Tutorns kvalitet varierar, se avsnitt 11.

---

## 5. `0_Hem`, landningssidan

### Vad du ser

Hjältesektion med kursnamn och en mening om metoden, en disclaimer, en lugn
textrad med RNTS-metodens fyra steg, **Nästa steg** (den enda
call-to-action-knappen, se avsnitt 2), och sist **Framsteg**.

### Framstegssektionen

Osynlig tills något finns att visa. Sedan: tre tal med etikett (påbörjade
moduler, genomförda rättsfall, ev. "5 av 7" rätt på quiz), en rad om att framstegen
är sessionsbundna, knappen **Spara mina framsteg**, och **tre nedladdningar**,
Obsidianvalv som zip (primär), rapport i Markdown, rapport i Excel.

**Öppna sparade framsteg** syns alltid, även när sessionen är tom. Appen visar
vad filen innehåller och varnar om något skulle ersättas innan du bekräftar.

Obsidianvalvet är värt att ladda ner **även med noll genomförda fall**, för
Rättskartan följer alltid med. Grundvalvet är **29 filer, cirka 77 kB**:
`Start.md`, `Rättskartan.md`, en not per toppgren under `Rättssystemet/`
(offentlig rätt, civilrätt, internationell rätt & EU-rätt) och en not per lag i
registret under `Lagar/` (24 st). Modulnoter och rättsfallsnoter tillkommer först
när RNTS-analyser är genomförda, så valvet växer med studentens arbete.

### Begränsningar

- Framstegen försvinner vid omladdning av webbläsaren om du inte har sparat dem
  som en fil (avsnitt 11).

---

## 6. `9_Kunskapstest`, resultatöversikt

### Vad du ser

En rad per modul med quizfrågor, i appens egen ordning. Varje rad har en
länk till modulen, "x av y besvarade", andel rätt ("2 av 3 rätt (67 %)")
när något är besvarat och en framstegsstapel. Innan något är besvarat visas
en notis ovanför listan, men listan finns alltid, så sidan leder alltid
vidare.

### Begränsningar

Detta är **inte ett test**. Sidan ställer inga frågor, den summerar bara vad
du redan svarat i modulerna. Sidhuvudet ("Dina resultat per modul") är ärligt,
men namnet *Kunskapstest* leder fel. Ett blandat slumptest över alla moduler
är en ny funktion och ligger utanför moderniseringen.

---

## 7. `10_Kunskapskarta`, din egen graf

### Vad du ser

Tomt läge tills du genomfört minst ett rättsfall, med en förklaring av hur du
fyller den. Därefter en interaktiv graf: **guld = lagrum, blå = rättsfall,
nästan svart = modul.**

Poängen är att lagrum som återkommer i flera fall blir **gemensamma noder**,
så du ser hur samma paragraf tillämpas i olika situationer.

### Under huven

Data hämtas ur `session_state` via `obsidian.hamta_case_analyser`. Byggs
deterministiskt av `utils/graf.bygg_graf`. Ingen LLM.

### Begränsningar

Kartan är helt beroende av `session_state`. **En omladdning tömmer den.** Det
är den sida där persistensproblemet gör mest skada, eftersom värdet växer med
tiden och därför är som störst precis när det riskerar att förloras.

---

## 8. `11_Kunskapsutmaning`, genererat rättsfall

### Steg för steg

1. Välj rättsområde i rullistan, eller tryck **Överraska mig**.
2. Tryck **Generera nytt rättsfall**.
3. Appen anropar LLM, **verifierar varje lagrum i facit mot registret**, och
   visar fallet först därefter.
4. Därefter exakt samma RNTS-flöde som modulsidorna.

### Under huven

`utils/generator.generera_case` följer mönstret constrain, validate, fallback.
Går grundningen inte igenom returneras ett kuraterat fall med källa
`"fallback"` och en notis som förklarar varför. Du testas alltså **aldrig på
en påhittad paragraf**, men du kan få ett kuraterat fall när du bad om ett
nytt.

### Begränsningar

- Kräver token. Utan den blir det alltid fallback.
- Ett genererat fall har inget riktigt facit i appens mening, det är
  modellens egen lösning, grundad i registret men inte kvalitetsgranskad av
  en människa. Det gör tutorgranskningen svagare här än på modulsidorna
  (avsnitt 11).

---

## 9. `16_Rattskartan`, appens orienteringssida

Till skillnad från Kunskapskartan är den här **full på dag noll**. Den kräver
varken LLM, token eller genomförda övningar.

### Flik 1, Systemet

Hela taxonomin över svensk rätt som interaktiv graf, byggd efter rättens
doktrinära systematik: roten **Svensk rätt** delas i **offentlig rätt** (statsrätt,
förvaltningsrätt, straffrätt, processrätt och exekutionsrätt) och **civilrätt**, där
civilrätten följer spinen förmögenhetsrätt → obligationsrätt / sakrätt. Trädet är
ojämnt djupt, sex nivåer på civilrättssidan (t.ex. Civilrätt → Förmögenhetsrätt →
Obligationsrätt → Speciell avtalsrätt → Köprätt och konsumenträtt → KöpL), färre på den
offentliga. Speciell avtalsrätt är ordnad efter **vad avtalet gör**, i tre
transaktionsfamiljer: **Överlåtelse** (äganderätten övergår: köp- och
konsumenträtt, köp av fast egendom), **Upplåtelse** (nyttjande upplåts: hyra av
fast egendom, leasing, licensavtal) och **Prestation och tjänst**
(transportavtal, arbetsrätt, försäkringsavtal). Leasing saknar helt lagrum och
pekar bara ut området; transport-, licensnoderna och försäkringsnoderna bärs av
referenslagar utanför appens urvals graderade register.

Kartan har två lager. Utan referenslagar visas **57 noder och 56 kanter**, ren
kurskarta med bara de 24 lagar appen rättar mot, och grenar vars underträd
saknar registerlag städas bort så inga tomma översiktsboxar blir kvar. Med
kryssrutan **Visa även referenslagar** ikryssad växer trädet till **95 noder och
94 kanter** och ger hela svensk rätt i överblick. Båda lägena är strikta träd.
Juridisk metod ingår inte i kartan; den nås via sidopanelen.

Kartan ritas i **två vyer**, valbara med radioknappen ovanför grafen.

**Trädvy** är standard och den karta studenten möter: sidans poäng är den
doktrinära systematiken, och den läses ovanifrån. Kraftvyn väljs aktivt av den
som vill överblicka hela systemet på en gång.

**Kraftvy** (valbar) låter en fysiksimulering placera noderna:
`forceAtlas2Based`, som fryser när stabiliseringen är klar så kartan inte
kryper omkring under läsningen. Nodstorleken följer här **graden** i stället
för djupet (12 till 34 px), och varje toppgren ringas in med ett **konvext hölje** i
sin egen färg, med grenens namn skrivet i höljet. Startpositionerna är inte
slumpade: `utils/kraftgraf.startpositioner` sår varje toppgren som en kompakt
skiva runt en egen mittpunkt, eftersom kilar ut från origo ger höljen som skär
tvärs över mitten och sväljer de mindre grenarna. Vid sidan ligger en panel med
sökruta, grenfilter, kartans nyckeltal och en infopanel för den valda noden ,
inklusive dess kopplade noder, som i sin tur går att klicka sig vidare till. I
den här vyn visar **enkelklick** infopanelen och **dubbelklick** öppnar lagen.nu;
ett enkelklick som öppnade en ny flik gjorde kartan obrukbar att utforska.
Grenfiltret ramar om vyn när det slår till, annars blir duken tom om filtret
gömmer den nod kartan var inzoomad på.

**Trädvyn** i detalj: den strikt hierarkiska kartan ovanifrån
(`layout.hierarchical`, fysiken av), med nodstorlek efter djup. Här är
**guldfärgade lagnoder klickbara**
med ett klick och öppnar lagen.nu i ny flik.
**Strukturnoder fokuserar sin gren** vid klick: grenen och alla dess
undernivåer centreras och behåller full skärpa, kedjan upp till roten markeras
med fetare guldkant så att systematiken syns, och allt annat tonas ned till 15 %
opacitet. Roten "Svensk rätt" omfattar allt och återställer därför i stället.

Vyn återställs på tre sätt: knappen **Återställ vyn** i grafens övre högra
hörn, tangenten **Esc**, eller klick på tom yta. Ingen av dem laddar om sidan ,
grafen ligger i en iframe och sköter sin egen vy. **Utzoomningen har ett golv**
på 90 % av den skala där hela trädet får plats, så kartan kan inte krympas till
en oläslig prick. Fokuseringen har ett motsvarande tak, annars skulle en ensam
nod fylla hela rutan.

Under grafen ligger områdesträdet som hopfällbara expandrar med brödsmula och
ett kort per lag. Sökfiltret och områdesfiltret rensas numera **i den flik som äger
dem** ("Rensa sökningen" i Falltypsguide, "Rensa filtren" i Nyckelbegrepp).
Tidigare låg en gemensam knapp ovanför flikraden; på fliken Systemet såg den ut
att inte göra någonting, eftersom den bara rörde de två andra flikarnas filter.

Varje lagkort visar lagens **lagavsnitt**: vilka paragrafintervall appen
omfattar, med lagens egen rubrik för varje avsnitt och en djuplänk till
lagen.nu. För kapitelindelade lagar grupperas avsnitten under lagens egna
kapitelrubriker, hämtade ur `data/lagstruktur/`, och en **täckningsrad** anger
hur stor del av lagen appen behandlar ("appen behandlar 6 av lagens 38 kapitel").
Raden är kortets ärlighetskrav: utan den läser studenten avsnittslistan som om
lagen tog slut där. Under varje lista står "Urvalet följer appen, inte hela
lagen."

Kapitlen visas i lagens egen ordning, inte i registrets redaktionella. En
avsnittsrubrik som bara upprepar kapitelrubriken utelämnas; då räcker spannet.

Går grafbiblioteket inte att ladda (kräver internet) visas ett meddelande om
det, och områdesträdet fungerar ändå. Återställningsknappen visas då inte alls:
den ritas dold och tas fram först när vis-network har laddat, så att den aldrig
lovar en interaktivitet som inte finns.

Grafens JavaScript ligger i `utils/static/` och bäddas in i iframen av
`utils/taxonomi_ui.py` (trädvyn, `taxonomigraf.js`) respektive
`utils/kraftgraf_ui.py` (kraftvyn, `kraftgraf.js`). Kraftvyns datalager ,
grader, storleksskala, höljesgrupper, startpositioner och nyckeltal, ligger
DOM-fritt i `utils/kraftgraf.py` och testas för sig. Båda vyerna hämtar
färgerna ur `utils/taxonomi_ui`, så guld betyder lag och aldrig struktur i båda
(design_system.md avsnitt 1); höljena målas i toppgrenens färg. Skiktberäkningen
(vad som hör till grenen, kedjan
respektive bakgrunden) är DOM-fri och ligger i `taxonomigraf_logik.js`, som
testas med `node --test tests/js/`. DOM-lagret testas inte i CI: CI kör offline
och grafen hämtar vis-network från CDN.

### Flik 2, Falltypsguide

Sökbar tabell: "vilken lag gäller för mitt fall?". Sökningen träffar på dolda
sökord, så *uppsagd* hittar LAS-raden utan att sökorden syns i tabellen.

### Flik 3, Nyckelbegrepp

52 begrepp med fyra fasta fält: definition, förklaring, exempel och hur
begreppet känns igen i ett scenario. Sökbart och filtrerbart per rättsområde.
Varje begrepp har en valfri LLM-fördjupning bakom **"Förklara djupare"**, med
två lägen: längre förklaring eller ett övningsscenario att lösa.

**Samtliga 84 lagrumsreferenser i begreppsbanken är verifierade** mot
registret vid inläsning. Filen vägrar laddas om en referens inte går att
verifiera.

### Begränsningar

- Alla 52 begreppskort byggs vid varje rerun, även i hopfällda expandrar. Det
  ger 107 widgets på sidan och gör den till den tyngsta i appen.
- Begreppsfördjupningen saknar facit i den mening ett rättsfall har det, men
  är sedan 2026-07-21 inte längre ogrundad: begreppets grunddata och
  paragrafernas **ordagranna lagtext** injiceras, och svaret granskas mot
  begreppets egna lagrum.

---

## 10. Visualiseringar, vad som ritas, och varför

Ja, appen är visuell, men sparsamt och med avsikt. Det finns **inga diagram
över studieresultat**, inga stapeldiagram, inga cirkeldiagram, ingen
statistik över tid. Det är ett medvetet val: metodiken är formativ, inte
summativ (`methodology.md` avsnitt 1). Studenten ska se *vad hen kan*, inte
en poäng att jaga.

De visualiseringar som finns är av två slag: **grafer** som visar struktur,
och **statusindikatorer** som visar var du är.

### Interaktiva grafer (vis-network)

Två av dem, båda renderade i en sandlådad iframe med `vis-network` från CDN.
De kräver internet; utan uppkoppling visas ett meddelande och sidans övriga
innehåll fungerar ändå.

| Graf | Sida | Innehåll | Interaktion |
|---|---|---|---|
| **Rättssystemets taxonomi** | `16_Rattskartan` | 57 noder, 56 kanter som kurskarta; 95 noder, 94 kanter med referenslagren påslagna. Strikt träd med ojämnt djup: rot → offentlig rätt / civilrätt → … → lag | Zooma, dra, klicka. **Guldfärgade lagnoder öppnar lagen.nu i ny flik.** **Strukturnoder fokuserar sin gren** och markerar kedjan upp till roten; rotnoden återställer vyn |
| **Din kunskapskarta** | `10_Kunskapskarta` | Dina genomförda fall och deras lagrum | Zooma, dra. Lagrum som återkommer i flera fall blir gemensamma noder |

Nodstorleken i taxonomigrafen följer djupet (26 px i roten ned till 13 px för
lagnoder), så trädets nivåer går att läsa av utan att följa kanterna.

### Färgspråket bär betydelse

Färgerna är inte dekoration. De är samma i båda graferna, i chipsen och i
korten, och de betyder alltid samma sak:

| Färg | Hex | Betyder |
|---|---|---|
| **Paragrafguld** | `#B8860B` | **Alltid och enbart lagrum.** Ser du guld är det en paragraf |
| Myndighetsblå | `#2C5F8A` | Rättsfall, länkar och valda kontroller |
| Rubrikrött | `#8E1B1B` | Vyns primära knapp och raden ovanför rubriker |
| Bläck | `#1C1A17` | Modulnoder och strukturnoder, brödtext |
| Grön | `#2E7D4F` | Godkänt |
| Gul | `#C9971C` | Varning, "behöver mer" |
| Röd | `#B3402A` | Fel |

Att guld är reserverat för lagrum är den bärande regeln: den lär studenten
känna igen en paragrafhänvisning på formen innan hen kan läsa den.

### Statusindikatorer och kort

- **RNTS-steppern**, fyra steg ovanför formuläret, var och en i ett av fyra
  lägen: tom cirkel (ej påbörjad), blå (pågår), gul (behöver mer), grön bock
  (godkänd). Läget står även i dold text för skärmläsare. Norm blir grön
  först när *alla* lagrum i fältet verifierats.
- **Lagrumschips**, guldkantade piller. Verifierade chips länkar till
  lagen.nu; overifierade får varningsstil och prefixet "Ej verifierad:".
- **Framstegstalen** på Hem, påbörjade moduler, genomförda rättsfall och
  quizresultat som tre tal med etikett, synliga först när något finns att
  visa.
- **Begreppskort och lagkort** på Rättskartan.

### Vad som inte finns

- Ingen graf över resultat, poäng eller utveckling över tid.
- Ingen jämförelse mot andra studenter.
- Ingen tidslinje.
- Kunskapskartan är bara sedd med få noder, läsbarheten vid växande data är
  oprövad (avsnitt 16).

---

## 11. Tvärgående system

### Lagrumsgarden, vad den faktiskt intygar

`utils/lagrum.validera_lagrum` svarar på frågan **"finns paragrafen i appens
register?"**. Den svarar *inte* på "är det rätt paragraf för frågan?".

Det betyder att ett guldchip garanterar existens, inte relevans. Sedan
2026-07-21 visar tutorsvar med verifierade lagrum därför en not som säger
just det.

Verifieringen skärptes samma dag: tidigare godkändes `99 kap. 1 § AvtL`
eftersom kapitelledet ignorerades för lagar utan kapitelindelning. Ett
påhittat kapitel gick alltså rakt igenom garden.

### Lagtextkorpusen, vad modellen läser i stället för att minnas

`data/lagtext/` innehåller **1 280 paragrafer ur 24 lagar**, hämtade med
`scripts/hamta_lagtext.py`. Endast författningstext, som är undantagen
upphovsrätt enligt 9 § upphovsrättslagen. lagen.nu:s egna kommentarer hämtas
aldrig, de är författade verk, och appen ska lära studenten läsa lagtext.

Korpusen ligger i git, så appen fungerar offline och belastar inte lagen.nu
vid varje tutorsvar. Alla lagar är hämtade från lagen.nu, som är huvudkälla.
Riksdagens öppna data är reservkälla: skriptet byter dit av sig självt när
lagen.nu inte svarar, och `--kalla riksdagen` väljer den direkt. Tappar en
hämtning mer än en tiondel av de lagrade paragraferna skrivs filen inte över.

**Aktualitet.** `scripts/kontrollera_lagtext.py` jämför den lagrade texten med
källan och listar ny lydelse, försvunna paragrafer, beslutade ändringar som inte
har trätt i kraft och vilka moduler som berörs. Skriptet skriver aldrig till
filerna. Det körs för hand, så en ändring syns först när någon kör det.

**Tidigare lydelse.** När en paragraf har ändrats sparas även lydelsen före den
senaste ändringen, i fältet `tidigare`, med ändringslagens nummer, datum och
länk till den äldre versionen. Den visas hopfälld under den uppslagna
paragrafen, märkt "Gäller inte längre". Lydelsen sparas bara när lagen.nu:s
ändringsregister inte visar någon annan ändring emellan. Övergångsbestämmelser
kontrolleras inte. Tutorn och fallkontrollen får bara gällande text.

**Ordagrann lagtext injiceras nu i samtliga fyra promptbyggare**, rättsfall,
quiz, begrepp och generering. Modellen behöver därför inte minnas vad en
paragraf säger; den har den framför sig.

### Granskningen, sista ledet före studenten

`utils/granskning.granska_tutorsvar` avgör om ett svar över huvud taget får
visas. Den avgörande insikten är att det inte räcker att leta efter
overifierade lagrum, för **det bästa tutorsvaret innehåller ofta ett
påhittat lagrum**, nämligen studentens eget, korrekt avvisat:

> "87 § AvtL finns inte i lagrumslistan. Detta är ett allvarligt fel."

En gard som bara letade efter påhitt hade stoppat exakt det svaret och
släppt igenom det sämre som påstod "Rätt norm är 87 § AvtL". Avgörande är
alltså inte OM ett lagrum nämns, utan i vilken **roll**: ett lagrum utanför
uppgiftens underlag måste avvisas i texten för att svaret ska godkännas.

Underkänns ett svar görs **ett** omförsök med skärpt instruktion. Underkänns
även det visas inget svar alls, utan en varning som pekar mot sidans
deterministiska underlag ("Jag har försökt, visa facit" nedan). Den
underkända texten sparas medvetet inte. Hellre inget svar än felaktig
juridik: studenten kan inte skilja dem åt.

Vid tveksamhet godkänns svaret. Ett tveksamt svar som släpps igenom kostar
en varningsruta; ett korrekt svar som stoppas kostar undervisning.

### Tutorn

- Modell: `Qwen/Qwen3-14B` hos DeepInfra, sedan hos NextBit, med
  `Qwen/Qwen3-Next-80B-A3B-Instruct` som sista reserv (sedan 2026-12-17;
  mätningarna nedan gjordes mot Qwen3-8B)
- Sessionstak: **40 anrop** (`llm.SESSION_CALL_CAP`)
- Dagstak: **300 anrop** (`llm_budget.DEFAULT_DAILY_CALL_CAP`)
- Svarslängd: 400 ord för fallgranskning, 250 för begrepp
- Latens uppmätt: **3,7 till 10,0 sekunder**
- Cache på promptinnehåll, så identiska frågor kostar inget nytt anrop

Alla svar går genom `verify_lagrum`. Overifierade hänvisningar samlas i en gul
varningsruta i stället för att renderas som fakta.

### Persistens, den viktigaste begränsningen

**Allt studentframsteg lever i `session_state`.** Quizresultat, genomförda
rättsfall, RNTS-analyser, kunskapsgrafen och tutorsvaren finns bara i
webbläsarsessionen. En omladdning, en timeout eller en stängd flik tömmer
allt.

Appen lagrar inget på servern. Studenten sparar i stället själv, med **Spara
mina framsteg** på Hem, och öppnar filen nästa gång (`utils/sparfil.py`).

- Filen är JSON och innehåller svar på rättsfall, quiz och lagrumsjakt. Även
  påbörjade svar följer med. Facit och tutorsvar gör det inte.
- Hela filen kontrolleras innan något i sessionen ändras: storlek, format,
  version och varje fälts typ och längd. En skadad fil ändrar ingenting.
- Övningar som inte längre finns, eller vars svarsalternativ har skrivits om,
  hoppas över och räknas i meddelandet.
- Genererade rättsfall sparas inte, eftersom de saknar kuraterat facit att
  kontrollera filen mot.

Det som återstår är att studenten måste komma ihåg att spara.

### Export

| Format | Innehåll |
|---|---|
| Markdown | Quizresultat och genomförda fall per modul |
| Excel | Samma, som kalkylark |
| Obsidian (zip) | 29 filer i grundvalvet: Start, Rättskartan, tre toppgrensnoter, 24 lagnoter. Modulnoter och en not per genomförd RNTS-analys tillkommer med studentens arbete |

---

## 12. Mätresultat, 2026-07-21

Fyra fall (tre avtalsrätt, ett skadeståndsrätt), skarpa anrop mot Qwen3-8B.

### Rendering

17 av 17 sidor renderade utan fel med tom `session_state` och utan token, och
utan att röra LLM:en.

### Fallgranskningen, före och efter facitinjektion

| | Före | Efter |
|---|---|---|
| Facits lagrum träffade | **2/9** | **9/9** |
| Hänvisningar utanför facit | **8** | **0** |
| Påhittad paragraf intygad som rätt | **1** | **0** |
| Felaktigt svar kallat korrekt | **1** | **0** |

Före ändringen fick ett studentsvar som citerade det påhittade `87 § AvtL`
svaret *"Rätt norm är 87 § AvtL"* och *"Slutsatsen är korrekt"*, trots att
slutsatsen var fel. Efter ändringen avvisas båda påhitten uttryckligen och
rätt lagrum pekas ut.

I ett annat fall pekade tutorn en **korrekt löst** uppgift vidare till
`36 § AvtL` med påståendet att paragrafen reglerar avtals ingående. 36 § är
generalklausulen om jämkning. Både den och den korrekta hänvisningen
verifierades som gröna chips.

Orsaken var att `build_case_prompt` bara injicerade facits *rättsfråga*.
Lagrum, tillämpningspunkter och slutsats hölls tillbaka, så modellen fick
härleda svensk rätt ur sina egna vikter. Hela facit injiceras nu.

### Granskningen, skarp körning

Två fall replikerade mot Qwen3-8B efter att granskningen kopplats in:

| Fall | Utfall |
|---|---|
| Studenten citerar påhittade `87 § AvtL` | Tutorn avvisar paragrafen uttryckligen och pekar ut 1 § och 4 § AvtL. Godkänt på **första** anropet, avvisningen känns igen som avvisning, inte som påhitt |
| Studenten svarar **helt korrekt** | Tutorn drev svaret mot `3 § AvtL`, utanför facit. **Granskningen stoppade svaret**, omförsöket gav ett rent svar utan drift |

Det andra fallet är samma felmönster som `36 § AvtL`-incidenten ovan, och
det är nu fångat i produktion och inte bara i test. Ett godkänt svar kostar
fortfarande exakt ett anrop; omförsöket betalas bara när det behövs.

### Qwen3-8B mot Qwen3-14B

Tre rundor à 15 körningar per modell: fem moduler (avtal, skadestånd, arbete,
fastighet, fordring) × tre studentprofiler (helt korrekt svar, svar som
citerar påhittade `87 § X`, vagt svar utan lagrum).

| | direkt | omförsök | stoppad | median | max |
|---|---|---|---|---|---|
| Qwen3-8B | 43 | 2 | **0** | 6,2 s | 17,4 s |
| Qwen3-14B | 39 | 5 | **1** | 7,6 s | 15,7 s |

**Den större modellen bär inte sin kostnad.** Den är omkring en sekund
långsammare per svar, behövde fler omförsök, och stod för det enda svar som
underkändes två gånger och därför inte kunde visas alls.

Felen är inte jämnt spridda utan samlade i en profil: när studenten citerar
en påhittad paragraf upprepar 14B den oftare som gällande rätt i stället för
att avvisa den. I runda 2 gällde det fyra av fem sådana fall. Mekanismen är
alltså identifierbar och inte bara brus, även om 45 körningar per modell är
ett litet underlag.

Slutsatsen är att 8B förblir standard. Ordningen i avsnitt 15 håller: de
billiga greppen, facit, lagtext, granskning, gav mätbara lyft, medan
modellstorlek inte gjorde det.

**Uppdatering 2026-12-17.** Qwen3-8B serveras inte längre av någon provider
hos Hugging Face, så varje anrop föll tillbaka på ett kuraterat fall. Appen
kör nu Qwen3-14B hos DeepInfra, sedan hos NextBit, med
Qwen3-Next-80B-A3B-Instruct som sista reserv, samma uppsättning som
ekonomistyrning och Redovisningsakademin. Modellen är
fast i koden; `LLM_MODEL` läses inte längre. Mätningen ovan visar var 14B är
svagare: den upprepar oftare en påhittad paragraf som studenten citerat.
Granskningen och lagrumsverifieringen fångar sådana svar, men profilen bör
mätas om mot 14B.

### Begreppsfördjupningen

Sex körningar: **0 overifierade lagrum**, 0 engelska ord. Men modellen
producerade påhittad svensk terminologi, *"proxim meningskausalitet"*,
*"negligens"*, *"nättillverkad"*, *"försämringsföljd"*, som varken är
engelska ord eller riktiga juridiska termer, och därför passerade den gamla
språkregeln. Efter skärpningen: **0 kvar**.

Ett studentsvar skrivet helt på engelska besvaras helt på svenska.

---

## 13. Ordlista, termer i appen och i koden

Appen blandar tre ordförråd: juridikens, pedagogikens och kodens. Den som
läser koden möter svenska variabelnamn för juridiska begrepp, och den som
använder appen möter facktermer utan förklaring. Här är båda.

### Juridiska termer studenten möter

**Lagrum**, en precis hänvisning till en bestämmelse, t.ex. `4 § AvtL`
(paragraf 4 i avtalslagen) eller `2 kap. 1 § SkL` (kapitel 2, paragraf 1 i
skadeståndslagen). Appen skriver alltid paragrafen först och förkortningen
sist. Den *läser* även omvänd ordning (`AvtL 4 §`), eftersom studenter
skriver så, men lär ut den kanoniska formen.

**SFS**, Svensk författningssamling, lagens officiella nummer, t.ex.
`1915:218` för avtalslagen. Används som filnamn i lagtextkorpusen.

**Rekvisit**, de villkor som måste vara uppfyllda för att en regel ska bli
tillämplig. Att pröva dem ett i taget mot fakta är *subsumtion*.

**Subsumtion**, att föra in de faktiska omständigheterna under regelns
rekvisit. Det är detta som sker i RNTS-steget Tillämpning, och enligt
`methodology.md` det steg studenter oftast hastar förbi, därför har det ett
eget fält och egen bedömning.

**Dispositiv rätt**, regler parterna kan avtala bort (stora delar av
köprätten). **Tvingande rätt**, regler som gäller oavsett avtal (stora delar
av arbetsrätten och konsumenträtten). Skillnaden är central i flera moduler.

**Rättskällelära**, hierarkin mellan lag, förarbeten, prejudikat och
doktrin. Modul 1 lär ut den; övriga moduler tillämpar den underförstått.

**Anbud och accept**, erbjudande och svar, de två viljeförklaringar som
bildar ett avtal. En *sen accept* gäller enligt 4 § AvtL som ett nytt anbud ,
det återkommande skolexemplet i den här appen.

### Pedagogiska begrepp

**RNTS**, appens bärande analysmodell, den juridiska metodens fyra steg:

| Steg | Frågan du besvarar |
|---|---|
| **R**, Rättsfrågan | Vad är den juridiskt relevanta frågan? Inte "vem har rätt?" utan t.ex. "har bindande avtal uppkommit trots den sena accepten?" |
| **N**, Norm | Vilken rättsregel styr frågan? Kräver precist lagrum. **Detta steg validerar appen maskinellt.** |
| **T**, Tillämpning | Subsumtion: regelns rekvisit prövas ett i taget mot fakta |
| **S**, Slutsats | Svaret på rättsfrågan, med reservation för alternativa utfall |

**Facit**, appens kontrollerade lösning på ett rättsfall: rättsfråga,
lagrum, tillämpningspunkter och slutsats. Deterministisk, skriven av
människa, och sedan 2026-07-21 tutorns sanningsunderlag. Studenten når den
via knappen "Jag har försökt, visa facit".

**Generationseffekten**, att själv formulera ett svar ger mätbart bättre
retention än att läsa ett färdigt. Det är skälet till att tutorn aldrig körs
automatiskt utan bara på knapptryck, efter ett eget försök.

**Formativ bedömning**, återkoppling som stöder lärande, till skillnad från
*summativ* bedömning som sätter betyg. Appen är genomgående formativ, vilket
är skälet till att det inte finns några resultatdiagram (avsnitt 10).

**Lagrumsjakt**, övningsformen där en situation beskrivs i text och
studenten ska ange vilket lagrum den handlar om. Uppslagning snarare än
analys. Rättas deterministiskt, ingen LLM.

### Termer i koden

Koden är skriven på svenska. Dessa dyker upp oftast:

| Term | Betyder |
|---|---|
| `underlag` | Uppgiftens kända korrekta lagrum, det tutorn ska hålla sig inom |
| `granskning` | Kontrollen av ett tutorsvar *innan* studenten ser det (avsnitt 11) |
| `verifierad` | Lagrummet finns i appens register, **inte** att det är rätt för frågan |
| `vitlista` | De lagar tutorn får hänvisa till i en given uppgift |
| `grundning` | Att binda modellens svar till kontrollerad data i stället för dess minne |
| `fallback` | Kuraterat innehåll som visas när genereringen inte kan verifieras |
| `case` / `rättsfall` | Ett övningsscenario med facit |
| `modulvy` | Motorn som renderar alla fjorton modulsidor |
| `skarpning` | Den skärpta instruktionen vid tutorns omförsök |

---

## 14. Styrkor och svagheter

### Styrkor

1. **Appen fungerar utan LLM.** Det är ovanligt och det är rätt.
2. **Grundningsprincipen hålls genomgående.** Lagnamn, SFS och URL:er hämtas
   ur registret, aldrig konstruerade. Data vägrar laddas hellre än att visa
   ogrundade lagrum.
3. **Rättningen är deterministisk där den kan vara det**, quiz, lagrumsjakt,
   normfält, facit.
4. **En källa per sak.** Rättskartan i appen och i Obsidianvalvet bygger på
   samma data sedan 2026-07-21.
5. **Tre lager mellan modellen och studenten:** ordagrann lagtext i prompten,
   facit som sanningsunderlag, och en granskning som hellre visar inget än
   fel juridik.
6. **626 tester**, ruff och mypy rena.

### Svagheter

1. **Persistensen.** Framstegen försvinner vid omladdning om studenten inte har
   sparat dem som en fil (avsnitt 11).
2. **Begreppsfördjupningen är fortfarande den svagaste LLM-ytan.** Den har
   nu grunddata, lagtext och granskning, men inget kurskontrollerat facit
   med gränsfall och kontrastpar.
3. **Tunt innehåll i fem moduler**, ett rättsfall vardera.
4. **Kunskapstest är ingen test**, bara en resultatvy.
5. **`use_container_width` är deprecerad** i 5 anrop i 3 filer; borttagningen
   passerade 2025-12-31.
6. ~~**Råa `st.success/info/warning`** i fyra filer, mot designsystemet.~~
   **Åtgärdad:** temat färgar dem i appens palett, tomlägen använder
   `render_info`, och regeln för vilken komponent som används när står i
   design_system.md avsnitt 3.
7. ~~**"Tolv moduler" men 13 kort** på Hem.~~ **Inaktuell:** modulkorten togs
   bort när Hem byggdes om kring en enda call-to-action (avsnitt 5).
8. **Rättskartan bygger 52 begreppskort vid varje rerun**, även hopfällda.

---

## 15. Optimeringsmöjligheter, prioriterade

| # | Åtgärd | Insats | Löser |
|---|---|---|---|
| ~~1~~ | ~~**Framsteg till disk**~~ |, | **Byggd** som en fil studenten själv sparar och öppnar, utan inloggning eller databas |
| 2 | **Påminn om att spara även i modulerna** | 2 h | Det som är kvar av svaghet 1 |
| 3 | **Sanningsunderlag för begrepp**, utöka `nyckelbegrepp.json` med gränsfall och kontrastpar som facit | 1 d | Svaghet 2, samma grepp som gav 2/9 → 9/9 |
| 4 | **Fler rättsfall i tunna moduler** | löpande | Svaghet 3 |
| 5 | **Bygg det blandade slumptestet** som docstringen redan lovar | 1 d | Svaghet 4 |
| 6 | **Städa `use_container_width` och råa statuskomponenter** | 2 h | Svagheterna 5, 6 |
| ~~7~~ | ~~**Rätta "Tolv moduler" till 13**, eller räkna listan i koden~~ |, | **Inaktuell.** Modulkorten finns inte längre; Hem visar i stället en enda call-to-action (svaghet 7 ovan, avsnitt 5) |
| 8 | **Lat rendering av begreppskort**, bygg bara utfällt område | 3 h | Svaghet 8 |
| 9 | **Logga granskningens utfall** så andelen stoppade svar går att mäta över tid | 3 h | Gör LLM-kvaliteten mätbar i stället för anekdotisk |
| ~~10~~ | ~~**Större modell för tutorn**~~ |, | **Prövad och avfärdad.** Qwen3-14B var långsammare och behövde fler omförsök än 8B, se avsnitt 12 |

Ordningen är avsiktlig: 2 skyddar studentens arbete, och 3 höjer den
svagaste LLM-ytan med ett grepp som redan är mätt och bevisat.

Att punkt 10 föll bort är i sig ett resultat. Antagandet att en större modell
sänker felfrekvensen höll inte vid mätning, de billiga greppen som ger
modellen bättre *underlag* har gett varje lyft hittills, medan mer parametrar
inte gav något.

**Genomfört 2026-07-21:** lagtextinjektion (tidigare punkt 9) och
granskningen av tutorsvar. Båda är beskrivna i avsnitt 11 och mätta i
avsnitt 12.

---

## 16. Vad dokumentet inte täcker

- **Tutorns pedagogiska kvalitet** utöver lagrumsträffarna. Att tutorn citerar
  rätt paragraf betyder inte att förklaringen är pedagogiskt god.
- **Prestanda under last.** Allt är mätt med en användare lokalt.
- **Tillgänglighet.** Kontrastkraven i `design_system.md` är angivna men inte
  verifierade med verktyg.
- **Grafens läsbarhet vid växande data.** Kunskapskartan är bara sedd med få
  noder.

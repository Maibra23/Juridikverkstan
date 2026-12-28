# Ändringar

Här står vad som är nytt i varje version av Juridikverkstan, med den senaste
versionen först.

## Kommande

### Nytt

- Ny modul, Statsrätt, med sex rättsfall, åtta flervalsfrågor och fyra uppgifter
  i lagrumsjakten. Regeringsformen och tryckfrihetsförordningen finns i registret
  med lagtext, i Rättskartan och med sex nyckelbegrepp.
- Ny modul, Förvaltningsrätt, med fyra rättsfall, åtta flervalsfrågor och fyra
  uppgifter i lagrumsjakten. Förvaltningslagen finns i registret med hela
  lagtexten, i Rättskartan och med fem nyckelbegrepp.
- Arton nya rättsfall. Varje modul har nu minst tre. Med Statsrätt har appen fyrtiosju.
- Lagtexten rymmer även paragrafer med bokstav, till exempel 6 kap. 2 a § FB.
- Du kan spara dina framsteg som en fil på startsidan och öppna den nästa gång.
- När en paragraf har ändrats kan du läsa den tidigare lydelsen under den
  gällande.
- Under varje facit står om en jurist har granskat det.
- `scripts/kontrollera_lagtext.py` jämför den lagrade lagtexten med den
  gällande och rapporterar ändringar utan att skriva något.

### Ändrat

- Lagtexten är hämtad på nytt från lagen.nu. Tjugo paragrafer har fått en ny
  lydelse. Riksdagens öppna data är reservkälla.

### Rättat

- Tre paragrafer visade en annan regel som sin tidigare lydelse: 4 a § LAS,
  2 kap. 2 § KonkL och 8 kap. 52 § ABL. De hade bytt nummer när lagen ändrades.
- Facit i fastighetsrättens första rättsfall sade att en muntlig
  överenskommelse aldrig kan ge köparen någon rätt. Det skiljer nu mellan
  villkoren som måste stå i köpehandlingen och övriga villkor.
- En paragraf med bokstav lästes som paragrafen utan bokstav. Då godkändes till
  exempel den påhittade 32 a § AvtL, och 6 kap. 2 a § FB visade fel lagtext.
- Språktesterna läser inte längre den lokala filen med hemligheter.
- Siffrorna i lagtextens numrerade listor är tillbaka, och paragrafer som har
  upphävts visas inte längre som gällande.

## 1.0.0, 2026-12-24

Första numrerade utgåvan. Appen har fått en ny form, en lagbok uppslagen på ett
skrivbord. Moduler, rättsfall, frågor, lagrum och tutorns instruktioner är
desamma som tidigare.

### Nytt

- Rättsfallet och analysen ligger på var sin sida av ett uppslag. Alla fyra
  RNTS-fälten syns samtidigt som fallet. På smala skärmar ligger sidorna under
  varandra.
- När du skriver ett lagrum som finns i registret visas paragrafens text. Bara
  lagrum du själv har angett slås upp, så texten avslöjar aldrig facit.
- Tolv färgade flikar i sidans högerkant går direkt till varje övningsmodul.
  Sidopanelens träd är kvar och är fortfarande hela navigeringen.
- Det du har skrivit ligger kvar när du byter sida och kommer tillbaka under
  samma session.
- Startsidan har fått en titelsida med metodens fyra steg som en numrerad lista.

### Ändrat

- Ny palett med varmt papper, bläck och läder. Guld betyder fortfarande alltid
  lagrum. Vyns primära knapp är rubrikröd, och blått är länkar och val.
- Typsnitten Spectral, Fira Sans och Fira Mono följer med appen. Inget hämtas
  från en annan server när sidan visas.
- Vägen till den öppna sidan markeras i sidopanelen med linje och fet stil, inte
  bara med färg.
- Skrivfältens ramar, svarsalternativens ringar och tomma framstegsstaplar syns
  tydligare mot sidan.
- Startsidan säger varför nästa modul föreslås, med en egen mening för den som
  är helt ny.

### Rättat

- Kraftvyns informationsruta ligger under kartan på telefon i stället för bredvid
  den, så att kartan får hela bredden.

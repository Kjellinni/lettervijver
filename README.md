# Lettervijver Party

Nederlandstalig woordspel voor een groep. Spelers doen mee in hun browser, zonder account.

## Online zetten met Render
1. Zet deze bestanden in een GitHub-repository.
2. Render: New > Web Service, en kies de repository.
3. Language: Python 3. Build command: `pip install -r requirements.txt`. Start command: `python server.py`
4. Instance type: Free. Klik op Deploy.

## Database (niet verplicht)
Zonder database bewaart de server alles in `scores.json`. Op een gratis webhost verdwijnt dat bestand bij elke herstart. Met deze omgevingsvariabelen bewaart hij alles in Postgres, bijvoorbeeld bij Neon:

- `DATABASE_URL`: de verbindingssleutel. Zet die nooit in deze repository.
- `LV_BEHEER`: een zelfgekozen wachtwoord van minstens 12 tekens. Daarmee download je op `/beheer` een reservekopie.
- `LV_SLEUTEL`: enkel nodig buiten Render. Hiermee zijn de profielcodes versleuteld. Op Render dient het nummer van de service als sleutel. Verhuis je, geef dan dat nummer mee, anders zijn de accounts niet meer te openen.

De tabellen maakt de server zelf.

## Tekenvijver
Een tweede spel op `/tekenvijver`, voor dezelfde boot en dezelfde spelers. Opent de host die pagina, dan verhuist iedereen aan boord mee.
De server staat in `tekenvijver.py`, de pagina in `tekenvijver.html` en `tekenvijver.js`, de woorden in `tekenwoorden.py`. De host kiest of iedereen 1, 2 of 3 keer tekent. Op het einde toont het grote scherm alle tekeningen één voor één (`Show` in `tekenvijver.js`), en daarna het Gouden Penseel. Dat wordt uitgereikt zodra iedereen stemde, of als de stemtijd om is. Met de keuze Onze eigen woorden schrijft iedereen voor het tekenen zelf woorden, die in een pot gaan. Resultaten komen in een eigen tabel `tekenvijver_resultaten`. Die zit nog niet in de reservekopie van `/beheer`.

## Van spel wisselen
In Tekenvijver staat naast die knop ook een menu: uitnodigen, naam en dier, spelers beheren, uitleg, terug naar de lobby en verlaten.
In de lobby zit iedereen op een boot met banken (`boot.js`), in Lettervijver en Tekenvijver dezelfde tekening.
Op het grote scherm staat de QR-code altijd in een hoek (`hoekqr.js`), behalve als de lobby hem al groot toont.
De knop Spellen opent de Spelletjeskast (`wissel.js`). Kiest de host een ander spel, dan vaart de hele boot mee: zelfde code, namen en host.
Stille Waters draait op een eigen server. `overstap.py` regelt de overgang: de twee servers spreken af via `POST /api/overstap`, en elke gsm krijgt een eigen link. `STILLE_WATERS_URL` is enkel nodig om te testen met een ander adres.

## Avondstand
`avond.py` telt punten over de drie spellen samen voor één avond, `avond.js` toont ze. Elk uitgespeeld spel geeft 2 tot 10 punten volgens je plaats, en per spel tellen je beste 3 keren. De host sluit de avond af, en dan ziet iedereen de winnaar.
De stand geeft geen xp, stappen of beloningen, en wordt niet bewaard: ze leeft zo lang als de boot. Ze reist mee via `POST /api/overstap`, met dezelfde vorm als in `lib/avond.js` van Stille Waters.
Tijdens de onthulling in Lettervijver blijft de nieuwe stand verborgen.

## Avondverslag en tekeningen van de avond
Elke tekening uit Tekenvijver blijft de hele avond in de galerij (`galerij.js`). Je bewaart er een op je eigen toestel, en tikt op Grappig bij de gekste. Ze staan enkel in het geheugen van de server, zo lang als de boot, en verdwijnen bij een nieuwe avond.
Sluit de host de avond af, dan maakt elk toestel zelf een foto om te delen (`verslag.js`): de winnaar, de gekste tekening (meest om gelachen, en anders het minst geraden) en de beste Snoek (meeste kikkers opgehapt in één spel, dan winnen, dan nooit gepakt worden).
De tekeningen reizen mee naar Stille Waters en terug via `POST /api/tekeningen`, na de overstap. `verslag.js` staat daar ook, in `public/`: hou de twee gelijk.

## Level van Stille Waters
`level.py` bewaart het level van Stille Waters bij een account, zodat een speler het op een andere gsm terugvindt. De spellen delen verder niets: geen xp, stappen of beloningen.

## Levels van Tekenvijver
In Tekenvijver verdien je xp met goed raden en goed tekenen (`tekenlevels.py`). Om de 5 levels is er een hoed of tekengerief (`tekenlevels.js`), enkel te zien in Tekenvijver. Het staat in het vakje `tv` van je account, los van de levels en beloningen van de andere spellen.

## Testen
- `python test_tekenlevels.py`: xp, levels en beloningen van Tekenvijver, met `TEST_DB` ook het bewaren.
- `python test_level.py`: het level van Stille Waters bewaren.
- `python test_avond.py`: de avondstand over de drie spellen.
- `python test_overstap.py`: van spel wisselen, ook naar een nagebootste andere server.
- `python test_tekenvijver.py`: Tekenvijver, met `TEST_DB` ook het bewaren.
- `python test_spelvormen.py`: alle spelvormen met nagebootste spelers.
- `python test_dieptes.py`: diepere wateren en gouden poppetjes.
- `TEST_DB=postgresql://... python test_opslag.py`: de database. Alles in die testdatabase wordt gewist.

## Bronnen
Woordenlijst: Stichting OpenTaal (https://www.opentaal.org), CC BY 3.0, gefilterd en zonder accenten.
Aangevuld met werkwoorden en hun vervoegingen: de werkwoorden komen uit spacy-lookups-data (https://github.com/explosion/spacy-lookups-data, MIT), de ontbrekende vormen zijn volgens de gewone regels gemaakt. Aanvoegende wijs (kome, werke) en eerder geschrapte verouderde woorden horen er niet bij.
Opgekuist op 28 december 2026: 22.651 woorden geschrapt die weinig Vlamingen kennen of die Engels zijn en niet in het Nederlands gebruikt worden. Beoordeeld met de woordkennis van Keuleers e.a. (2015, UGent), woordfrequenties en met de hand.
QR-code: qrcode-generator, Copyright (c) 2009 Kazuhiko Arase, MIT-licentie.

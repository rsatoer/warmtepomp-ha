# Integratie Warmtepomp: de pagina in de zijbalk (P1)

Vanaf versie **0.5.0** staat er in de zijbalk van Home Assistant een eigen pagina **Warmtepomp**, in de stijl van de controllerwebsite. Twee tabbladen: **Overzicht** en **Instellingen**.

![Overzicht](../docs/afbeeldingen/paneel-overzicht.png)

*(Schermafdruk met nepgegevens uit de test.)*

## Overzicht

| Blok | Wat je ziet | Wat je kunt doen |
| --- | --- | --- |
| **Nu** | Buiten (S5), aanvoer (S4), retour (S3), boiler (S6), van en naar de bron (S2, S1), of de compressor draait (verwarmen of boiler) en de stand van de RAS. De kleur links van een getal is de kleur van die leiding op de controllerwebsite. | |
| **Woonkamer** | Wie de woonkamer regelt (lampje, zie hieronder), gemeten, doel nu, wat naar de UVR gaat en de stand van de thermostaat | **Thermostaat** opent het gewone venster van Home Assistant. **Weekschema** opent het weekschema van de woonkamer om te wijzigen |
| **Kamers** | Per kamer de temperatuur, het doel, het vocht en de klep (open of dicht) | Tik op een kamer: het venster van zijn thermostaat |
| **Standen** | Kamers, Woonkamer, Meldingen en Boiler: Uit, Meekijken of Regelen, met per stand één zin wat er nu gebeurt | Tik op een stand om te wisselen (zelfde als de keuzelijsten bij het apparaat Warmtepomp) |
| **Boiler** | Wie de boiler regelt (lampje), het plan voor vannacht met uitleg, de boiler, het gemeten laadvermogen, de minuten per graad, de leerpunten en wat hij in het weekend deed | **Boiler één keer laden** (twee keer tikken, zodat het niet per ongeluk gebeurt) en **Plan in detail** |
| **Controller** | C.M.I. en P1-meter bereikbaar, hoe lang hij draait, wifi, **Regelt op** en de verdeler; filter of onderhoud als dat speelt | **Controller-website openen** |

Bovenaan staan lampjes voor de controller, de C.M.I. en de P1-meter. Een melding van de controller verschijnt als balk bovenaan het overzicht, met **Bevestigen**. De laatste melding, **Testmelding** en **Bevestigen** staan sinds 0.6.0 bij **Instellingen**, boven de onderdelen van Meldingen.

### De lampjes

| Kleur | Betekenis |
| --- | --- |
| Groen | Werkt zoals bedoeld |
| Oranje | Terugval of let op |
| Rood | Weg of niet bereikbaar, of de warmtepomp regelt zelf |

### Wie regelt

| Blok | Groen | Oranje | Rood |
| --- | --- | --- | --- |
| Woonkamer | Home Assistant regelt | – | Warmtepomp regelt (RAS): Woonkamer staat op Uit of Meekijken, of de controller is niet bereikbaar |
| Boiler | Home Assistant regelt | Controller regelt: Boiler staat op Uit of Meekijken; de controller laadt met zijn laatste instellingen | Warmtepomp regelt (tijdprogramma): *Boiler regelen door ESP* staat uit, of de controller is niet bereikbaar |

Daaronder staat in één zin waarom. Dezelfde tekst staat in de sensoren **Woonkamer: wie regelt** en **Boiler: wie regelt** (attribuut *uitleg*) en bij Reparaties.

### Regelt op (controller)

| Wat de controller meldt | Op de pagina | Lampje |
| --- | --- | --- |
| Woonkamer | woning | Groen |
| Per kamer, alleen tonen (geen stelmotoren) | woning (per kamer alleen tonen) | Groen |
| Per kamer, UVR volgt *kamer* | kamer (grootste vraag: *kamer*) | Groen |
| Per kamer gekozen, maar geen kamergegevens of HA weg | woning (terugval: geen kamergegevens) | Oranje |
| Controller weg | onbekend | Rood |

## Instellingen

Alle onderdelen van **Configureren** op één plek, in groepen: Algemeen, Kamers, Meldingen en Boiler en energie. Tik op een onderdeel, wijzig wat je wilt en kies **Opslaan**.

- Het zijn **dezelfde stappen en controles** als bij Instellingen > Apparaten en diensten > Warmtepomp > Configureren. Wat je op de ene plek wijzigt, zie je op de andere.
- Na opslaan start de integratie opnieuw; het overzicht heeft na een paar seconden weer alle waarden.
- Een fout (bijvoorbeeld een wachtgrens boven de normale grens) staat in het rood bij het veld; er is dan niets opgeslagen.
- **Annuleren** of **Alle instellingen** gooit de wijzigingen weg.
- Naast het veld **Weekschema** (bij een groep) staat de knop **Weekschema**: die opent het gekozen schema, meteen bij de instellingen, waar je de blokken wijzigt.
- Alleen een **beheerder** van Home Assistant kan instellingen wijzigen. Andere gebruikers zien wel het overzicht.

## Op de telefoon

De pagina past zich aan. Linksboven staat dan een menuknop voor de zijbalk van Home Assistant. Het overzicht staat onder elkaar.

## Als de pagina er niet is

1. Werk de integratie bij naar 0.5.0 of nieuwer (Instellingen > Marketplace > Warmtepomp > Update informatie, dan Update) en **herstart Home Assistant**.
2. Ververs de browser of de app (op een computer Ctrl+F5).
3. Staat **Warmtepomp** dan nog niet in de zijbalk: kijk bij Instellingen > Systeem > Logboeken naar een regel met "Warmtepomp: de pagina in de zijbalk lukt niet". De rest van de integratie werkt dan gewoon door.

## Techniek (voor later)

- `custom_components/warmtepomp/paneel.py` zet de pagina in de zijbalk (`panel_custom`, element `warmtepomp-paneel`), serveert de map `paneel/` op `/warmtepomp_paneel/` en geeft met het websocket-commando `warmtepomp/overzicht` welke entiteiten erbij horen (eigen entiteiten op sleutel, alle entiteiten van het apparaat van de controller, de kamers en het adres van de controllerwebsite).
- `custom_components/warmtepomp/paneel/warmtepomp-paneel.js` is de pagina: één bestand zonder bouwstap. Leest de toestanden uit Home Assistant; de instellingen lopen via de REST-API van de opties-flow (`/api/config/config_entries/options/flow`) en de vertalingen via `frontend/get_translations`.
- Het script heeft een vingerafdruk in het adres (`?v=...`), zodat de browser na een update de nieuwe versie laadt.
- Test: `python3 tests_paneel/test_paneel.py` (Playwright met Chromium) klikt de pagina door met een nagemaakte Home Assistant en de echte formulieren uit de integratietest; schermafdrukken in `tests_paneel/afdrukken/`.

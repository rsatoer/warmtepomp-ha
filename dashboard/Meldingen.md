# Integratie Warmtepomp: meldingen (I3a)

Vanaf versie 0.3.0 verstuurt de integratie de meldingen. Vroeger deden de automatisering **Warmtepomp meldingen** en het script **Melding warmtepomp** dat (blueprints, nu verouderd). De integratie doet hetzelfde, en meer:

- kamermeldingen: sensor weg, batterij bijna leeg, vocht te hoog;
- speakers die pas iets zeggen als er iemand is;
- vanaf 0.6.0 naar **personen** in plaats van telefoons: krijg je een nieuwe telefoon, dan gaan de meldingen vanzelf mee.

## Welke meldingen

| Soort | Wanneer | Persoon (app) | Home Assistant | Speakers |
| --- | --- | --- | --- | --- |
| Storing (controller) | Hoge druk, Lage druk en de andere storingen, met wat je kunt doen | ✓ met voorrang | ✓ | ✓ |
| C.M.I. onbereikbaar | De controller hoort de C.M.I. niet | ✓ | ✓ | ✓ |
| Controller offline | Home Assistant hoort de controller 5 minuten niet (instelbaar) | ✓ | ✓ | ✓ |
| Onderhoud, filter 1 en 2 | Onderhoud te laat, filter schoonmaken | ✓ | ✓ | – |
| P1-meter onbereikbaar | | – | ✓ | – |
| Opgelost / weer online | De melding is weg | ✓ | melding verdwijnt | – |
| Sensor weg | Een klimaatsensor 15 minuten onbereikbaar, of 6 uur niets gemeld | ✓ | ✓ | – |
| Batterij bijna leeg | De batterij van een klimaatsensor onder 15 % (instelbaar); weer goed boven 25 % | ✓ | ✓ | – |
| Klep reageert niet | Van de controller, pas met stelmotoren | ✓ | ✓ | – |
| Vocht te hoog | Een half uur boven de vochtgrens van de kamer; weer normaal 5 % eronder | ✓ | ✓ | – |
| Te koud | 3 uur lang 1,5 graad onder het doel. **Staat standaard uit** | ✓ | ✓ | – |
| Vakantie | Vakantie aan of uit | ✓ | ✓ | – |

- Elke soort kun je aan- of uitzetten bij **Configureren > Meldingen: welke**. Per persoon kies je daarnaast wat erheen gaat (zie *Instellen*).
- Woonkamer en keuken hebben dezelfde sensor, en krijgen dus samen één melding ("sensor Woonkamer en Keuken weg").
- De batterij zoekt de integratie zelf: de batterijsensor van hetzelfde apparaat als de klimaatsensor.

## Speakers: pas als er iemand is

Een speaker spreekt een storing alleen uit als er iemand bij is, en nooit in de stille uren (standaard 22:00 tot 07:30).

| Situatie | Wat de speaker doet |
| --- | --- |
| Overdag, beweging in de kamer van de speaker | Meteen uitspreken |
| Overdag, geen beweging (ook 's avonds als jullie thuis zijn) | Wachten tot de bewegingssensor van die kamer iets ziet |
| Speaker zonder eigen bewegingssensor | Wachten op beweging ergens in huis |
| Storing in de nacht | Wachten tot na 07:30 én beweging (als jullie opstaan) |
| Opgelost of bevestigd voordat iemand er is | Niets zeggen |
| Onderhoudsklus bezig op de controller | Stil |
| Home Assistant herstart | Wat nog wacht, blijft wachten |

Elke speaker zegt een melding één keer. De knop **Meldingen: bevestigen** laat alles wat nog wacht vervallen, en drukt ook *Melding bevestigen* van de controller in (buzzer stil). Bevestig je op de controllerwebsite of met de knop op de controller zelf, dan ziet Home Assistant dat niet. Druk dan ook even op Meldingen: bevestigen.

## Instellen

**Instellingen > Apparaten en diensten > Warmtepomp > tandwieltje.**

Een melding gaat **altijd** naar Home Assistant (de bel). Personen en speakers komen erbij als je ze instelt; je hoeft niet te kiezen.

Alles kan ook op de pagina **Warmtepomp** in de zijbalk, bij **Instellingen**. Daar staan boven de onderdelen van Meldingen ook de laatste melding, **Testmelding** en **Bevestigen**.

| Onderdeel | Wat je kiest |
| --- | --- |
| **Meldingen: welke** | Welke meldingen er zijn (wat je uitzet, komt nergens). De batterijgrens. Na hoeveel minuten de controller offline is. |
| **Meldingen: naar wie** | Persoon 1 en (optioneel) persoon 2 (de personen van Home Assistant), elk met een eigen lijst *Wat naar persoon ...*. De melding gaat naar elk apparaat van die persoon met de Home Assistant-app. Bij **Niet naar deze apparaten** vink je apparaten aan die nooit iets krijgen, bijvoorbeeld een tablet aan de muur. |
| **Meldingen: speakers en stille uren** | Spraakdienst (bijv. `tts.google_translate_en_com`) en taal `nl`. Stil vanaf en tot. Tot vier speakers, elk met de bewegingssensor van die kamer. |
| **Controller** | Onderaan de vier entiteiten van de controller voor de meldingen (Melding, Melding actief, Onderhoud bezig, Melding bevestigen). Die worden zelf gevonden. |

Hoe de lijsten samenwerken:

| Lijst | Wat hij bepaalt |
| --- | --- |
| Meldingen: welke | Of een soort bestaat. Uit: nergens, ook niet in Home Assistant of op de speakers |
| Wat naar persoon 1 / 2 | Welke van die soorten ook naar die persoon gaan. Standaard alles. "Opgelost" gaat naar dezelfde apparaten als de melding |

Voorbeeld: persoon 1 krijgt alles, persoon 2 alleen *Storingen en onderhoud* en *Vakantie*.

De speakers (bijvoorbeeld niet die in de kinderkamer):

| Speaker | Bewegingssensor |
| --- | --- |
| Woonkamer | Beweging woonkamer |
| Slaapkamer | Beweging slaapkamer |
| Hobbykamer | Beweging hobbykamer |

Een speaker zonder bewegingssensor wacht op beweging ergens in huis.

Nieuwe telefoon? Log in de app in met je eigen account. Home Assistant koppelt de telefoon dan aan je persoon, en de meldingen gaan vanzelf mee. Heeft een persoon geen apparaat met de app meer (of staan ze allemaal bij *Niet naar deze apparaten*), dan zie je een waarschuwing bij Reparaties.

### Van telefoons naar personen (0.6.0)

Bij het bijwerken naar 0.6.0 zoekt de integratie bij elke gekozen telefoon de persoon van wie hij is, en kiest die persoon. Hoort een telefoon bij niemand, dan blijft hij gewoon staan (*telefoon 1* of *telefoon 2*); kies dan zelf een persoon bij *Meldingen: naar wie*.

## Stand Meldingen

Keuzelijst **Meldingen: stand** bij het apparaat *Warmtepomp*.

| Stand | Meldingen van de controller | Kamers en vakantie |
| --- | --- | --- |
| Uit | Niets | Niets |
| **Meekijken** | Alleen in Home Assistant (de sensor *Meldingen: laatste*), niet naar personen of speakers | Wel versturen |
| Regelen | Versturen, met de speakers | Versturen |

## Entiteiten (bij het apparaat Warmtepomp)

| Entiteit | Wat |
| --- | --- |
| **Meldingen: stand** | Uit, Meekijken, Regelen |
| **Meldingen: laatste** | De titel van de laatste melding. Attributen: tekst, soort, tijd, *verstuurd* (dashboard, de namen van de personen, speakers of "alleen getoond"), *wachtend* (wat de speakers nog moeten zeggen) en *stille uren nu* |
| **Meldingen: test** | Meteen een testmelding naar Home Assistant, beide personen en alle speakers (ook in de stille uren, je drukt er zelf op) |
| **Meldingen: bevestigen** | Wat nog wacht vervalt; de buzzer van de controller gaat uit |

Het dashboardbestand (`Kamers.md`) krijgt een kaart **Meldingen** met deze vier.

## Waarschuwingen (Reparaties)

| Waarschuwing | Wanneer |
| --- | --- |
| Oude meldingen staan nog aan | Meldingen op Regelen, en een automatisering van de oude blueprint *Warmtepomp meldingen* staat nog aan (dan krijg je alles dubbel) |
| Niemand verstuurt de meldingen | Meldingen op Uit of Meekijken: storingen van de controller gaan dan niet naar personen of speakers |
| Persoon 1 of 2 heeft geen apparaat met de app | De persoon heeft geen apparaat met de Home Assistant-app (meer), of alle apparaten staan bij *Niet naar deze apparaten* |
| Telefoon 1 of 2 niet gevonden | Alleen bij een oude telefoon zonder persoon: die telefoon bestaat niet meer |

## Overstappen van de blueprint

Alleen als je de oude blueprint gebruikte. Begin je nieuw: stel *naar wie* en de speakers in, druk op **Meldingen: test** en zet Meldingen op **Regelen**.

### 1. Bijwerken en instellen

1. Werk de integratie bij naar **0.3.0** (Marketplace) en herstart Home Assistant. De integratie zoekt zelf de entiteiten van de controller. Meldingen gaat op **Meekijken**. Je telefoon blijft.
2. **Configureren > Meldingen: speakers en stille uren**: kies de spraakdienst, de speakers en hun bewegingssensoren (zie hierboven).
3. **Configureren > Meldingen: naar wie**: kies jezelf (en eventueel een tweede persoon).
4. Druk op **Meldingen: test**. Je hoort de speakers, je krijgt een bericht op je telefoon en een melding in Home Assistant.

Let op: in Meekijken gaan kamer- en vakantiemeldingen al naar je telefoon. Is er nu al een batterij bijna leeg, dan krijg je dat meteen.

### 2. Een paar dagen meekijken

Komt er een melding van de controller, dan verstuurt de oude automatisering hem zoals altijd. In **Meldingen: laatste** zie je dezelfde melding met *alleen getoond (Meekijken)*.

### 3. Overschakelen

1. Verwijder de automatisering **Warmtepomp meldingen** (of zet hem uit): Instellingen > Automatiseringen en scènes.
2. Zet **Meldingen: stand** op **Regelen**.

Het script *Melding warmtepomp* wordt dan niet meer gebruikt en kan weg.

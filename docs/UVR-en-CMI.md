# De C.M.I. en de UVR610 instellen

Voor wie deze integratie en controller wil gebruiken met een eigen installatie van Technische Alternative (TA). Hier staat wat er op de **C.M.I.** en in het **UVR-programma** (TAPPS2) moet gebeuren.

Het voorbeeld is de installatie waarvoor dit gemaakt is: een bodem-water-warmtepomp met een UVR610, een C.M.I., een touchscreen CAN-MTx2, vloerverwarming in zes groepen en een boiler. Jouw programma is anders; het principe blijft hetzelfde.

> Twijfel je over het UVR-programma, laat de wijziging dan door je installateur doen. Bewaar altijd het vorige programma (.tdw en .dat), zodat je terug kunt.

## Het principe

![De keten](architectuur.svg)

- **De UVR blijft de baas.** Home Assistant en de controller geven alleen wensen door. Alle beveiligingen (drukken, temperaturen, looptijden) blijven in de UVR.
- **Alles valt vanzelf terug.** Elke CAN-ingang van de controller heeft een timeout van 10 minuten. Valt de controller of de C.M.I. weg, dan gaan de ingangen uit en werkt de UVR weer met zijn eigen programma: de ruimtevoeler (RAS) en het tijdprogramma van de boiler.
- **HA verbonden.** CAN digitaal 1 is aan zolang Home Assistant meedoet. Daarop kan het programma kiezen tussen de waarden van Home Assistant en de eigen regeling, zoals de installateur hem maakte.

| Valt weg | Wat er gebeurt |
| --- | --- |
| Home Assistant | De controller zet *HA verbonden* uit. De UVR regelt op de RAS. De controller laadt de boiler verder met zijn laatste instellingen (zon, avondcheck). |
| Controller of C.M.I. | Na 10 minuten timeout zijn alle CAN-ingangen uit. De UVR regelt helemaal zelf: RAS en tijdprogramma van de boiler. |
| De gemeten temperatuur | Stuurt Home Assistant 15 minuten geen gemeten temperatuur, dan stopt de controller CAN analoog 5. De UVR neemt de RAS. |

## Nodig

| Wat | Opmerking |
| --- | --- |
| UVR610 | Getest met de UVR610. Een UVR16x2 werkt waarschijnlijk hetzelfde (niet getest). |
| C.M.I. | Met CoE (Can over Ethernet), versie 1, poort 5441. |
| TAPPS2 | Om het UVR-programma te wijzigen. |
| ESP32 | De controller, zie `controller/README.md`. Vast IP-adres in je netwerk. |

## CAN- en CoE-nummers

| Apparaat | Knoop | Waar instellen |
| --- | --- | --- |
| C.M.I. | 1 | Op de C.M.I. |
| UVR610 | 5 | In de UVR |
| Touchscreen CAN-MTx2 | 50 | Op het touchscreen |
| Controller | 32 | Op de controllerwebsite: Geavanceerd, Netwerk en CoE (vrij te kiezen, 0 = niets versturen) |

Kies je andere nummers, gebruik die dan overal in plaats van 1, 5 en 32.

## Stap 1. Op de C.M.I.: CoE-uitgangen naar de controller

Op de webpagina van de C.M.I., bij de **CoE-uitgangen** (Instellingen, Uitgangen, CoE). Elke uitgang:

- **Doel**: het IP-adres van de controller.
- **Knoop**: 1. **Netwerkuitgang**: hetzelfde nummer als de uitgang.
- **Analoog**: versturen bij een wijziging van 0,2, blokkeertijd 10 seconden, interval 5 minuten.

| CoE-uitgang | Bron in de UVR | Wat de controller ermee doet |
| --- | --- | --- |
| Digitaal 1 tot en met 9 | De storingen: Hoge druk, Lage druk, Temperatuurverschil secundair te hoog, Aanvoer secundair te hoog, Retour secundair te hoog, Temperatuurverschil primair te groot, Primaire uitgang te laag, Temperatuurverschil bij koelen te hoog, Secundaire uitgang bij koelen te laag | Melding met advies, buzzer, led en Home Assistant |
| Digitaal 10 tot en met 15 | Uitgangen A1 tot en met A6 (in het voorbeeld: A1 bronpomp, A2 cv-pomp, A3 compressor, A6 driewegklep boiler) | Of de compressor draait, of de boiler laadt, doorstroming bewaken |
| Analoog 1 tot en met 6 | Voelers S1 tot en met S6 (naar de bron, van de bron, retour, aanvoer, buiten, boiler) | Website, Home Assistant, bewaking |
| Analoog 7 | Stand van de RAS (0 auto, 1 normaal, 2 verlaagd, 3 standby) | Website en Home Assistant |
| Analoog 8 | Boiler laadt tot | Website |
| Analoog 9 | Gewenste kamertemperatuur (zoals de UVR hem gebruikt) | Website |
| Analoog 10 | Gewenste aanvoertemperatuur | Website |
| Analoog 11 | Gemeten kamertemperatuur (zoals de UVR hem gebruikt) | Website |

Staan de storingen of uitgangen bij jou op andere plekken, pas dan de bron aan, niet het nummer van de CoE-uitgang: de controller verwacht deze nummers.

## Stap 2. In de UVR: CAN-ingangen van de controller

In TAPPS2, bij de **CAN-ingangen** van de UVR. Voor elke ingang:

- **Knoop**: 32 (de controller). **Netwerkuitgang**: het nummer uit de tabel.
- **Timeout**: 10 minuten. **Bij timeout**: Uit.

| CAN-ingang | Naam (voorstel) | Wat de controller stuurt |
| --- | --- | --- |
| Digitaal 1 | HA verbonden | Aan zolang Home Assistant verbonden is. De schakelaar tussen *de waarden van HA* en *de eigen regeling*. |
| Digitaal 2 | Verwarmen toegestaan | Aan, behalve als Home Assistant koelt of verwarmen uit zet |
| Digitaal 3 | Boiler laden nu | Aan zolang de controller de boiler wil laden (zon, nacht, één keer laden) |
| Digitaal 4 | Controller regelt boiler | Aan: de controller beslist over de boiler. Uit: het tijdprogramma van de UVR. |
| Digitaal 5 | Koelvraag HA | Koelen gevraagd (voorbereid, zie *Koelen*) |
| Digitaal 6 | Vrij | Wordt niet gebruikt (altijd uit) |
| Digitaal 7 | Eenmalig laden | Puls van 30 seconden: één keer de boiler laden |
| Digitaal 8 | Klus: compressor uit | Tijdens een onderhoudsklus op de controller |
| Digitaal 9 | Klus: bronpomp uit | Tijdens filter 1 schoonmaken |
| Digitaal 10 | Klus: cv-pomp uit | Tijdens filter 2 schoonmaken |
| Analoog 1 | Gewenste ruimtetemp. HA | De gewenste temperatuur van de woonkamer (of de kamer met de grootste vraag), 15 tot 25 °C |
| Analoog 2 | T.koel min HA | Laagste aanvoer bij koelen (standaard 18 °C; voorbereid) |
| Analoog 5 | Gemeten ruimtetemp. HA | De gemeten temperatuur; stopt als Home Assistant 15 minuten niets stuurt |

## Stap 3. Het programma (TAPPS2)

Zo is het in het voorbeeld opgelost. Gebruik het als idee voor je eigen programma.

| Functie in het voorbeeld | Wat | Met de controller |
| --- | --- | --- |
| Cv-groep woonkamer (functie 21) | De stooklijn en de ruimteregeling | Gewenste ruimtetemperatuur: CAN analoog 1; zonder geldige waarde de RAS. Vrijgave verwarmen met CAN digitaal 2. |
| Keuze gemeten temperatuur (functie 42) | Welke kamertemperatuur de UVR gebruikt | CAN analoog 5 als die geldig is, anders de RAS |
| Maximale temperatuur opwekker (functie 24) | Grens van de aanvoer (43 °C) | Ongewijzigd |
| Boiler laden (functie 28) | Laden tot de boilertemperatuur | Aanvraag met CAN digitaal 3, *Eenmalig laden* met CAN digitaal 7 |
| Tijdprogramma boiler (functie 30) | De terugval | Alleen actief als CAN digitaal 4 uit is |
| Dominant uit (blokken 49, 50, 51) | Compressor (A3), bronpomp (A1) en cv-pomp (A2) stil | Met CAN digitaal 8, 9 en 10 tijdens een klus |
| Koelvraag (functie 32) | De koelregeling van de installateur | Nog ongewijzigd; CAN digitaal 5 en analoog 2 zijn voorbereid |

Een nieuw programma uploaden:

1. Open in TAPPS2 het programma dat nu in de UVR staat en sla het op onder een nieuwe naam.
2. Wijzig, exporteer de .dat en vergelijk hem met de vorige.
3. Op de C.M.I., **Databeheer**: sleep de .dat naar de UVR610. Zet alle keuzes op **Behouden** (ook het CAN-knoopnummer).
4. Bewaar de .tdw en de .dat, zodat je terug kunt.

## Stap 4. Controleren

| Waar | Wat je hoort te zien |
| --- | --- |
| Controllerwebsite, kopbalk | De lampjes Home Assistant, C.M.I. en P1-meter zijn groen |
| Controllerwebsite, Status | S1 tot en met S6 hebben een waarde; de stand van de RAS klopt met de RAS in de kamer |
| C.M.I., de UVR, CAN-ingangen | Knoop 32, geen timeout; analoog 1 toont de gewenste temperatuur |
| Home Assistant, **Warmtepomp** in de zijbalk, Overzicht | Het blok **Nu** heeft alle temperaturen |
| Home Assistant, Overzicht, Woonkamer | Met Woonkamer op **Regelen**: het lampje is groen (*Home Assistant regelt*) en *Naar de UVR* is gelijk aan analoog 1 op de C.M.I. |

Test de terugval één keer: zet de controller uit (stroom eraf) en kijk na 10 minuten op de C.M.I. of de CAN-ingangen op timeout staan en de UVR op de RAS regelt.

## Koelen

Koelen gaat nu nog zoals de installateur het maakte (functie 32: schakelklok, ruimte boven 25 °C, buiten boven 26 °C, niet tijdens boilerladen, aanvoer boven het dauwpunt van de RAS + 3 K). De CAN-ingangen *Koelvraag HA* (digitaal 5) en *T.koel min HA* (analoog 2) bestaan al maar worden nog niet gebruikt. Een volgende versie laat Home Assistant koelen met het dauwpunt van alle kamers; zonder Home Assistant koelt de UVR dan weer op de oude manier.

# Integratie Warmtepomp: boiler en energie (I3b, I3c)

Vanaf versie 0.4.0 maakt de integratie het boilerplan. Vroeger deed de automatisering **Warmtepomp boiler** (blueprint *boiler slim laden*, nu verouderd) dat.

**Home Assistant adviseert, de controller laadt.** De integratie kijkt naar de tarieven, de zonverwachting en wat er gebeurt, en zet het plan op de controller. De controller doet het werk: zonneladen op de P1-meter (met de buffer van C11), de avondcheck en het nachtladen. De UVR blijft het vangnet.

## Wat er elke dag gebeurt

| Wanneer | Wat |
| --- | --- |
| Een kwartier voor de avondcheck (de instelling *Avondcheck om* van de controller, meestal 17:00) | Het plan voor de nacht: het venster (daltarief, of bij Dynamisch het goedkoopste blok) en de grens (45 °C, of 40 °C als er morgen genoeg zon komt of het weekend is). Het venster is zo lang als nodig om tot ongeveer **48 °C** te komen (zie Leren); de UVR laadt door tot 52 °C als er tijd over is. Bij een negatieve prijs: laden tot 50 °C, venster tot 52 °C. Uit de prijzen ook de startgrens van het zonneladen voor morgen. |
| 5 minuten na de avondcheck | Melding **boilerplan** (soort *Boiler: het plan*) |
| 20 minuten na het nachtvenster | Controle: is er geladen? |
| 06:00 | Grens terug naar normaal (45 °C) en de startgrens van het zonneladen op de controller |
| Ochtendplan (09:30) | Alleen bij een negatieve stroomprijs overdag (Dynamisch): één keer laden plannen, want stroom van het net levert dan geld op |
| Zaterdag en zondag om 12:20 (*Weekend: één keer laden om*) | Alleen met *In het weekend overdag laden* aan en bij Regelen: is de boiler onder de normale grens (45 °C) en laadt hij niet, dan één keer laden. Zo blijft de boiler niet lauw als de zon het niet deed. Bij Meekijken laat het plan alleen zien wat hij zou doen. |
| Overdag: klaar voor (16:30) | Controle: viel de zon tegen terwijl hij erop wachtte? |

Overdag laadt de controller op zon. Valt de zon een tijd tegen, dan breekt hij de laadbeurt af en wacht hij tot er weer genoeg zon is (C11; de UVR is daarop ingericht). De integratie forceert overdag niets, met twee uitzonderingen: een negatieve prijs (Dynamisch) en het weekend. *In het weekend overdag laden* betekent: is morgen weekend, dan laadt hij 's nachts alleen onder de wachtgrens, en om 12:20 laadt hij één keer als de zon het niet deed (zoals de oude automatisering).

## Wat het goedkoopst is

Een kWh laden overdag met een deel *s* eigen zon kost *s* × terugleververgoeding + (1 − *s*) × dagprijs. 's Nachts kost hij de nachtprijs. Laden op zon wint als:

> *s* > (dagprijs − nachtprijs) / (dagprijs − terugleververgoeding)

De integratie rekent dat elke avond uit en zet de **startgrens van het zonneladen** op de controller: *s* × het gemeten laadvermogen, maar nooit lager dan **Zonneladen start nooit onder** (standaard 1,5 kW). Zo start hij nooit op een beetje zon.

| Voorbeeld | Startgrens (3 kW laden) |
| --- | --- |
| Dag 0,30, nacht 0,15, terug 0,05 | 1,8 kW |
| Dag 0,28, nacht 0,26, terug 0,05 | 0,6 kW, dus de ondergrens: 1,5 kW |
| Prijzen niet ingevuld | blijft zoals op de controller (nu 2,5 kW) |

## Leren

| Wat | Hoe |
| --- | --- |
| Laadduur | 29 minuten (opstarten) plus de **minuten per graad** maal de graden tot *Nachtvenster plannen tot* (48 °C). Hij rekent met de boiler bij het plan min 2 graden (zakt nog tot het laden). Minuten per graad: de middelste van de laatste 7 laadbeurten die minstens 5 graden opwarmden; tot er 3 zijn 3,1 (gemeten in december 2026). Voorbeeld: boiler 41 °C om 16:45, dan 29 + 3,1 × 9 = 57 minuten. |
| Bewaking | De boiler hoeft niet elke nacht 52 °C te halen, maar mag niet stelselmatig afkoelen. Eindigen **twee nachtladingen op rij** meer dan 2 °C onder het doel (onder 46 °C), dan krijg je een melding en plant hij de volgende tot 52 °C. Eén te korte lading is niet erg: de volgende trekt hem bij. |
| Zon viel tegen | Gewacht op de zon, maar om 16:30 is de boiler niet geladen: *Genoeg zon vanaf* gaat 10 % omhoog (maximaal +50 %); na een week zonder misser terug |
| Niet geladen | Gepland, maar niet geladen: melding |
| Twee keer te kort | Zie Bewaking: melding en leerpunt |
| Plan niet aangenomen | De controller heeft het plan na 10 seconden (en een tweede poging) niet: melding |
| Patroon | 3 keer dezelfde misser in 7 dagen: een extra melding met advies |

Elke melding zegt wat er misging, wat hij nu doet en wat hij leert. De leerpunten staan 30 dagen in **Boiler: leerpunten**. De knop **Boiler: leerpunten wissen** zet alles terug.

## Instellen

**Instellingen > Apparaten en diensten > Warmtepomp > tandwieltje.**

| Onderdeel | Wat je kiest |
| --- | --- |
| **Energiecontract** | Vast, Variabel of Dynamisch. Prijs normaal en dal (alles inbegrepen), daltijden, weekend dal, terugleververgoeding. Bij Dynamisch: Nord Pool, gebied, opslag. Prijzen mogen leeg. Wissel je van contract: hier aanpassen. |
| **Boiler: plan** | Forecast.Solar, genoeg zon vanaf, weekend overdag en *Weekend: één keer laden om* (12:20), *Nachtvenster plannen tot* (48 °C), normale grens en wachtgrens, zonneladen start nooit onder, de tijden, en de opties boilerkaart, laadlogboek en opruimhulp (standaard uit) |
| **Boiler: controller** | De 11 entiteiten van de controller (worden zelf gevonden) |

## Entiteiten (bij het apparaat Warmtepomp)

| Entiteit | Wat |
| --- | --- |
| **Boiler: stand** | Uit, Meekijken, Regelen |
| **Boiler: plan** | Kort het plan. Attributen: de hele tekst, grens, nachtladen van en tot, startgrens zon, laadduur, doel, bewaking, minuten per graad, genoeg zon vanaf, weekend (wat hij om 12:20 deed), *nu op de controller* en *gelijk* |
| **Boiler: leerpunten** | Aantal; de laatste tien; minuten per graad en of de bewaking aan staat |
| **Boiler: laadlogboek** | Optie: de laatste 20 laadbeurten |
| **Boiler: leerpunten wissen** | Knop |
| **Boiler: wie regelt** | *Home Assistant regelt* (groen op de pagina), *Controller regelt* (oranje: Boiler op Uit of Meekijken, de controller laadt met zijn laatste instellingen) of *Warmtepomp regelt (tijdprogramma)* (rood: *Boiler regelen door ESP* staat uit op de controller, of de controller is niet bereikbaar). De reden staat in het attribuut *uitleg* |

Bij Reparaties staat een waarschuwing zolang Home Assistant de boiler niet regelt, met wie het dan wel doet. Wil je dat zo, dan kun je hem negeren.

## Overstappen van de blueprint

Alleen als je de oude blueprint gebruikte. Begin je nieuw: vul **Energiecontract** in en zet Boiler op **Regelen**.

1. Werk bij naar **0.4.0** en herstart. Boiler gaat op **Meekijken**; je instellingen van de oude helpers zijn overgenomen. Bij *Meldingen: naar wie* staat *Boiler* en *Boilerplan* aan voor persoon 1.
2. Vul bij **Energiecontract** in wat je weet. Leeg mag.
3. Een paar dagen meekijken: elke avond krijg je *Warmtepomp: boilerplan (meekijken)*, met of de controller hetzelfde heeft als het plan (*gelijk*). Verschillen in het eind van het venster zijn normaal: de integratie rekent de laadduur uit de boilertemperatuur, de oude automatisering zet een vast venster.
4. Overschakelen: verwijder de automatisering **Warmtepomp boiler** (of zet hem uit) en zet **Boiler: stand** op **Regelen**.

## Opruimhulp (optie)

Staat een onderdeel op Regelen, dan meldt Reparaties welke oude automatiseringen en packages weg kunnen (`warmtepomp_thermostaat.yaml`, `warmtepomp_boiler.yaml`, `energiecontract.yaml`). Pas weggooien als alles goed werkt.

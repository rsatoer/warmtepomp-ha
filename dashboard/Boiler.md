# Integratie Warmtepomp: boiler en energie (I3b)

Vanaf versie 0.4.0 maakt de integratie het boilerplan. Nu doet de automatisering **Warmtepomp boiler** (blueprint *boiler slim laden*) dat.

**Home Assistant adviseert, de controller laadt.** De integratie kijkt naar de tarieven, de zonverwachting en wat er gebeurt, en zet het plan op de controller. De controller doet het werk: zonneladen op de P1-meter (met de buffer van C11), de avondcheck en het nachtladen. De UVR blijft het vangnet.

## Wat er elke dag gebeurt

| Wanneer | Wat |
| --- | --- |
| Een kwartier voor de avondcheck (de instelling *Avondcheck om* van de controller, meestal 17:00) | Het plan voor de nacht: het venster (daltarief, of bij Dynamisch het goedkoopste blok) en de grens (45 °C, of 40 °C als er morgen genoeg zon komt). Bij een negatieve prijs: laden tot 50 °C. Uit de prijzen ook de startgrens van het zonneladen voor morgen. |
| 5 minuten na de avondcheck | Melding **boilerplan** (soort *Boiler: het plan*) |
| 20 minuten na het nachtvenster | Controle: is er geladen? |
| 06:00 | Grens terug naar normaal (45 °C) en de startgrens van het zonneladen op de controller |
| Ochtendplan (09:30) | Alleen bij een negatieve stroomprijs overdag (Dynamisch): één keer laden plannen, want stroom van het net levert dan geld op |
| Overdag: klaar voor (16:30) | Controle: viel de zon tegen terwijl hij erop wachtte? |

Overdag forceert de integratie niets, ook niet in het weekend. De controller laadt op zon. Valt de zon een tijd tegen, dan breekt hij de laadbeurt af en wacht hij tot er weer genoeg zon is (C11; de UVR is daarop ingericht). *In het weekend overdag laden* betekent: is morgen weekend, dan laadt hij 's nachts alleen onder de wachtgrens.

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
| Laadduur | De middelste van de laatste 7 laadbeurten (van minstens 15 minuten); tot die er zijn 70 minuten |
| Zon viel tegen | Gewacht op de zon, maar om 16:30 is de boiler niet geladen: *Genoeg zon vanaf* gaat 10 % omhoog (maximaal +50 %); na een week zonder misser terug |
| Niet geladen | Gepland, maar niet geladen: melding |
| Niet warm genoeg | Geladen, maar 3 °C onder de grens: melding |
| Plan niet aangenomen | De controller heeft het plan na 10 seconden (en een tweede poging) niet: melding |
| Patroon | 3 keer dezelfde misser in 7 dagen: een extra melding met advies |

Elke melding zegt wat er misging, wat hij nu doet en wat hij leert. De leerpunten staan 30 dagen in **Boiler: leerpunten**. De knop **Boiler: leerpunten wissen** zet alles terug.

## Instellen

**Instellingen > Apparaten en diensten > Warmtepomp > tandwieltje.**

| Onderdeel | Wat je kiest |
| --- | --- |
| **Energiecontract** | Vast, Variabel of Dynamisch. Prijs normaal en dal (alles inbegrepen), daltijden, weekend dal, terugleververgoeding. Bij Dynamisch: Nord Pool, gebied, opslag. Prijzen mogen leeg. Wissel je van contract: hier aanpassen. |
| **Boiler: plan** | Forecast.Solar, genoeg zon vanaf, weekend overdag, normale grens en wachtgrens, zonneladen start nooit onder, de tijden, en de opties boilerkaart, laadlogboek en opruimhulp (standaard uit) |
| **Boiler: controller** | De 11 entiteiten van de controller (worden zelf gevonden) |

## Entiteiten (bij het apparaat Warmtepomp)

| Entiteit | Wat |
| --- | --- |
| **Boiler: stand** | Uit, Meekijken, Regelen |
| **Boiler: plan** | Kort het plan. Attributen: de hele tekst, grens, nachtladen van en tot, startgrens zon, laadduur, genoeg zon vanaf, *nu op de controller* en *gelijk* |
| **Boiler: leerpunten** | Aantal; de laatste tien |
| **Boiler: laadlogboek** | Optie: de laatste 20 laadbeurten |
| **Boiler: leerpunten wissen** | Knop |

## Overstappen

1. Werk bij naar **0.4.0** en herstart. Boiler gaat op **Meekijken**; je instellingen van de oude helpers zijn overgenomen. Bij Meldingen: telefoon staat *Boiler* en *Boilerplan* aan voor telefoon 1.
2. Vul bij **Energiecontract** in wat je weet. Leeg mag.
3. Een paar dagen meekijken: elke avond krijg je *Warmtepomp: boilerplan (meekijken)*, met of de controller hetzelfde heeft als het plan (*gelijk*). Verschillen in het eind van het venster zijn normaal: de integratie leert de laadduur.
4. Overschakelen: zet de automatisering **Warmtepomp boiler** uit (niet verwijderen) en **Boiler: stand** op **Regelen**.
5. Terug: de automatisering weer aan, Boiler op Meekijken.

## Opruimhulp (optie)

Staat een onderdeel op Regelen, dan meldt Reparaties welke oude automatiseringen en packages weg kunnen (`warmtepomp_thermostaat.yaml`, `warmtepomp_boiler.yaml`, `energiecontract.yaml`). Pas weggooien als alles goed werkt.

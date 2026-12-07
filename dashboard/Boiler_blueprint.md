# Boiler slim laden met de blueprint (H7c)

> Vanaf integratie 0.4.0 maakt de integratie het boilerplan: zie `Boiler.md`. Deze uitleg geldt voor de oude automatisering, zolang Boiler op Meekijken staat.

De controller laadt de boiler al zelf: op zon via de P1-meter, met de avondcheck om 17:00 en 's nachts in een venster. Dat blijft zo, ook als Home Assistant wegvalt.

De automation **Warmtepomp boiler slim laden** zet elke dag alleen een paar instellingen op de controller, zodat hij op het beste moment laadt.

## Wat hij doet

| Wanneer | Wat |
| --- | --- |
| **16:45** (voor de avondcheck) | Zet het nachtvenster. **Dynamisch:** het goedkoopste blok uit Nord Pool tussen 23:00 en 04:00. **Vast of variabel:** 23:00, het begin van het daltarief. |
| **16:45** | Verwacht Forecast.Solar morgen genoeg zon, of is morgen weekend en staat **Weekend overdag laden** aan? Dan laadt hij vannacht alleen als de boiler onder **40 °C** zit. Anders onder 45 °C, zoals altijd. |
| **09:30** | Is er vandaag genoeg zon, of is het weekend met Weekend overdag laden aan, en zit de boiler onder 45 °C? Dan plant hij één laadbeurt overdag, rond de piek van de zon. **Dynamisch** zonder genoeg zon: het goedkoopste blok overdag. |
| **Op die tijd** | Drukt op **Boiler één keer laden**, als het dan nog nodig is. |
| **06:00** | Zet de avondcheck-grens terug naar 45 °C. Valt Home Assistant uit, dan blijft er geen 40 hangen. |

Op het dashboard staat bij **Boiler** steeds wat hij van plan is en waarom.

**Contract wisselen:** kies Vast, Variabel of Dynamisch bij **Energiecontract** en zet **Dag/nacht-tarief** goed. Meer hoeft niet. Vast en variabel werken hetzelfde: de prijs hangt dan niet af van het uur. Bij **Dynamisch** kijkt hij naar Nord Pool.

## Installeren

Nodig: controller-versie met de knop **Boiler één keer laden** (H7b of nieuwer), de officiële integratie **Nord Pool** en **Forecast.Solar**.

### 1. Twee packages plaatsen

1. Open **Studio Code Server**.
2. Zet in `/config/packages` de bestanden `energiecontract.yaml` en `warmtepomp_boiler.yaml` uit de map `packages` van GitHub.
3. **Ontwikkelaarshulpmiddelen > YAML > Configuratie controleren.** Bij "Configuratie in orde": **Opnieuw opstarten**.

Daarna bestaan er zeven nieuwe entiteiten:

| Entiteit | Wat | Eerste keer instellen |
| --- | --- | --- |
| `input_select.energiecontract` | Vast, Variabel of Dynamisch | **Variabel** |
| `input_boolean.energie_dag_nacht_tarief` | Dag/nacht-tarief | **Aan** |
| `input_boolean.boiler_weekend_overdag` | In het weekend overdag laden | Aan of uit, wat je wilt |
| `input_number.boiler_zon_drempel` | Wacht op zon vanaf (kWh per dag). 0 = nooit | Begin met **10** |
| `input_datetime.boiler_overdag_start` | Overdag laden om | Niets, zet hij zelf |
| `input_text.boiler_plan` | Wat hij van plan is | Niets, zet hij zelf |
| `input_boolean.boiler_instellingen_tonen` | Instellingen tonen op het dashboard | Niets |

### 2. Blueprint importeren

**Instellingen > Automatiseringen en scènes > Blueprints > Blueprint importeren.** Plak de link naar `blueprints/automation/warmtepomp/warmtepomp_boiler.yaml` op GitHub.

### 3. Automation maken

Open de blueprint **Warmtepomp: boiler slim laden**:

1. **Contract:** kies bij **Nord Pool** je Nord Pool-integratie. Gebied **NL**. De rest staat goed.
2. **Zon:** controleer de drie sensoren van Forecast.Solar: opbrengst vandaag, opbrengst morgen, piektijd vandaag.
3. **Tijden en grenzen:** de standaardwaarden zijn goed. De **Normale grens** moet gelijk zijn aan de avondcheck-grens op de controller (45).
4. **Controller:** controleer de acht entiteiten van de controller.
5. Opslaan als **Warmtepomp boiler slim laden**.

### 4. Dashboard

Plak het nieuwe `warmtepomp_dashboard.yaml` (of `warmtepomp_tabblad.yaml`) zoals eerder. Er staat een sectie **Boiler** bij. Tik op het icoon naast de kop voor de instellingen.

## Testen

1. **Ontwikkelaarshulpmiddelen > Acties > Automatisering: activeren** werkt hier niet goed, want de automation kijkt naar de tijd. Zet daarom bij **Tijden en grenzen** het **Avondplan** tijdelijk 2 minuten vooruit.
2. Kijk na die tijd op de controller-pagina bij Instellingen: **Nachtladen van** en **tot** horen 23:00 en 00:15 te zijn.
3. Lees bij **Boiler** op het dashboard het plan.
4. Zet het Avondplan terug op 16:45.

## Goed om te weten

- **Wachten op zon kost niets:** zit de boiler onder 40 °C, dan laadt hij 's nachts toch. Lukt het overdag niet, dan laadt hij de volgende nacht. De UVR houdt ook zijn eigen ondergrens.
- **Tot 1 januari 2027** levert het weinig op, want met salderen maakt het niet uit wanneer je stroom gebruikt. Daarna telt elke kWh zon die je zelf gebruikt.
- **Nord Pool** telt alleen bij een dynamisch contract.
- **Buienradar** gebruikt hij (nog) niet. Forecast.Solar rekent al met een weersverwachting.

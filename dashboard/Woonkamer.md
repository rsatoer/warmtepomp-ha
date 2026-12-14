# Integratie Warmtepomp: woonkamer (I2)

Vanaf versie 0.2.0 stuurt de integratie de woonkamer naar de UVR. Vroeger deden de automatiseringen **Warmtepomp woonkamer** en **Warmtepomp thermostaat** dat (blueprints, nu verouderd). De thermostaat **Warmtepomp Woonkamer** van de integratie is de huisthermostaat.

| Wat de integratie doet | Zoals de oude blueprint |
| --- | --- |
| Gewenste temperatuur naar de controller: het doel van de woonkamer, tussen 15 en 25 °C, alleen als hij verandert | Ja |
| Gemeten temperatuur naar de controller: bij elke verandering en minstens elke 5 minuten | Ja |
| Verwarmen toegestaan aan, behalve bij Koelen | Ja |
| Koelvraag aan bij Koelen. Zet iemand hem op de controllerpagina aan of uit, dan volgt de woonkamer | Ja |
| Vakantie: de vakantietemperatuur. Draai je op vakantie aan de knop, dan verschuift de vakantietemperatuur | Ja |
| Draai je aan de knop, dan gaat de stand naar Handmatig (Heat), tot je zelf weer Auto kiest | Ja |
| Controller onbereikbaar: niets sturen | Ja |

## De thermostaat Warmtepomp Woonkamer

| Stand | In de oude thermostaat | Wat er gebeurt |
| --- | --- | --- |
| **Auto** | Automatisch | Weekschema: comfort, laag en de toeslag als er iemand thuis is |
| **Heat** | Handmatig | De temperatuur van de knop, dag en nacht |
| **Cool** | Koelen | Koelvraag aan, verwarmen uit. De UVR koelt nog niet: kies dit nog niet in de winter. |
| **Off** | (bestond niet) | De UVR krijgt 15 °C (de bodemtemperatuur, minstens 15) |
| Voorinstelling **Vakantie** | Vakantie | Zet de schakelaar Vakantie van de controller aan; alle kamers krijgen de vakantietemperatuur. Vanaf 0.2.1 op elke thermostaat, zie *Vakantie* in `Kamers.md` |

Comfort, laag en toeslag staan per kamer als getallen bij het apparaat van de kamer (*Comfort*, *Laag*, *Toeslag*). De vakantietemperatuur staat bij het apparaat *Warmtepomp*. Een wijziging wordt meteen bewaard; ze vervangen de helpers `input_number.woonkamer_...`.

## Stand Woonkamer

Keuzelijst **Woonkamer: stand** bij het apparaat *Warmtepomp*.

| Stand | Wat de integratie doet |
| --- | --- |
| Uit | Niets met de woonkamer. Na een kwartier regelt de UVR op de RAS (de ruimtevoeler). |
| **Meekijken** | Rekent uit wat hij zou sturen. De sensor **Woonkamer naar de UVR** toont dat getal, met *nu op de controller* en *gelijk* ja of nee. De UVR regelt op de RAS. |
| Regelen | Stuurt de woonkamer echt naar de controller |

De sensor **Woonkamer: wie regelt** zegt wie de woonkamer nu echt regelt: *Home Assistant regelt* (groen op de pagina) of *Warmtepomp regelt (RAS)* (rood), met de reden in het attribuut *uitleg*.

Waarschuwingen bij **Instellingen > Reparaties**:

| Waarschuwing | Wanneer |
| --- | --- |
| Oude automatisering staat nog aan | Woonkamer op Regelen, en een automatisering van de oude blueprints *Warmtepomp woonkamer* of *Warmtepomp thermostaat* staat nog aan |
| De warmtepomp regelt de woonkamer (RAS) | Woonkamer op Uit of Meekijken, of de controller is niet bereikbaar. Wil je dat zo, dan kun je hem negeren |
| Woonkamer kan niet naar de controller | Woonkamer op Regelen, maar een entiteit van de controller ontbreekt |

## Overstappen van de blueprints

Alleen als je de oude blueprints gebruikte. Begin je nieuw, zet Woonkamer dan meteen op **Regelen**.

### 1. Bijwerken en vergelijken (een paar dagen)

1. Werk de integratie bij naar **0.2.0** (Marketplace) en herstart Home Assistant. De integratie zoekt zelf de entiteiten van de controller erbij en zet Woonkamer op **Meekijken**.
2. Zet de waarden van de integratie gelijk aan de helpers van de oude thermostaat. Kijk bij het apparaat *Warmtepomp Woonkamer* naar *Comfort*, *Laag* en *Toeslag*, en bij *Warmtepomp* naar *Vakantietemperatuur*.
3. Staat de oude thermostaat op Handmatig? Zet *Warmtepomp Woonkamer* dan ook op Heat met dezelfde temperatuur.
4. Kijk een paar keer per dag naar de sensor **Woonkamer naar de UVR**. Bij *gelijk* hoort **ja** te staan. Een kort verschil vlak na een wissel van het weekschema is normaal.

### 2. Overstappen

1. Ga naar **Instellingen > Automatiseringen en scènes** en verwijder **Warmtepomp woonkamer** en **Warmtepomp thermostaat** (of zet ze uit).
2. Zet **Woonkamer: stand** op **Regelen**.
3. Controleer na een minuut op de controllerwebsite, bij Bediening: *Gewenst* is gelijk aan *Woonkamer naar de UVR*.
4. Zet op je dashboard de woonkamerkaart om naar de nieuwe entiteiten (zie hieronder).

## Dashboard

Het dashboard **Kamers** van de integratie heeft alles al: bovenaan de standen, *Woonkamer naar de UVR* en de schakelaars, daarna de woonkamer met Auto, Heat, Cool, Off en de voorinstelling Vakantie.

Voor je eigen dashboard of tablet: vervang in de woonkamerkaart de oude entiteiten door de nieuwe. Home Assistant zet de ruimte voor in de ID; controleer de ID's bij het apparaat.

| Oud | Nieuw (bij jou waarschijnlijk) |
| --- | --- |
| `climate.woonkamer` | `climate.woonkamer_warmtepomp_woonkamer` |
| `sensor.woonkamer_ha_vraagt_nu` | `sensor.schuur_ketelruimte_warmtepomp_woonkamer_naar_de_uvr` (met de reden als attribuut) |
| `input_select.woonkamer_stand` | De standen op de thermostaatkaart (zie hieronder) |
| `input_number.woonkamer_comfort`, `_laag`, `_toeslag_thuis` | `number.woonkamer_warmtepomp_woonkamer_comfort`, `_laag`, `_toeslag` |
| `input_number.woonkamer_vakantie` | `number.schuur_ketelruimte_warmtepomp_vakantietemperatuur` |
| `input_number.woonkamer_handmatig` | Niet meer nodig: draai aan de knop |

De thermostaatkaart met de standen erop:

```yaml
type: thermostat
entity: climate.woonkamer_warmtepomp_woonkamer
name: Woonkamer
features:
  - type: climate-hvac-modes
    hvac_modes: [auto, heat, cool, off]
  - type: climate-preset-modes
    style: dropdown
    preset_modes: [geen, vakantie]
```

## Opruimen (later)

Werkt het een paar weken goed, dan kunnen weg: de twee automatiseringen, hun blueprints, het package `warmtepomp_thermostaat.yaml` en de helpers `input_number.woonkamer_...` en `input_select.woonkamer_stand`. Het weekschema `schedule.warmtepomp_comfort` blijft: dat gebruikt de integratie zelf.

"""Vaste waarden van de integratie Warmtepomp."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "warmtepomp"

# Zes groepen op de verdeler, dezelfde nummers als op de controller.
GROEPEN = 6

# Hoe vaak de kamers naar de controller gaan. De controller vindt de gegevens
# na 15 minuten te oud (instelbaar op de controller).
STUUR_INTERVAL = timedelta(seconds=60)
# Na een wijziging even wachten, zodat meerdere wijzigingen samen gaan.
STUUR_WACHT = 3.0
# Een klimaatsensor waarvan temperatuur en vocht zo lang niet veranderd zijn,
# telt als weg (Zigbee2MQTT meldt alleen veranderingen aan Home Assistant).
SENSOR_OUD = timedelta(hours=6)

# Grenzen, gelijk aan de controller (hoogste ruimtetemperatuur 25 graden).
TEMP_MIN = 5.0
TEMP_MAX = 25.0

# Sleutels in de instellingen
K_DIENST = "dienst"
K_KAMERREGELING = "kamerregeling"
K_VAKANTIE = "vakantie"
K_GROEPEN = "groepen"
K_PERSONEN = "personen"
K_BEWEGINGEN = "bewegingen"
K_BEWEGING_MIN = "beweging_minuten"
K_VAKANTIE_TEMP = "vakantie_temp"
K_MELDING = "melding"  # meldingsdienst van de telefoon, bijvoorbeeld mobile_app_pixel
K_STAND = "stand"

# Per groep
G_REGELEN = "regelen"
G_NAAM = "naam"
G_TEMP = "temp"
G_VOCHT = "vocht"
G_COMFORT = "comfort"
G_LAAG = "laag"
G_SCHEMA = "schema"
G_TOESLAG = "toeslag"
G_BODEM = "bodem"
G_VOCHTGRENS = "vochtgrens"

# Woonkamer naar de UVR (fase I2): entiteiten van de controller
K_GEMETEN = "gemeten"
K_GEWENST = "gewenst"
K_VERWARMEN = "verwarmen"
K_KOELVRAAG = "koelvraag"
K_WOONKAMER_GROEP = "woonkamer_groep"
K_STAND_WOONKAMER = "stand_woonkamer"
STANDAARD_WOONKAMER_GROEP = 5
# Wat de UVR als gewenste temperatuur krijgt, net als de oude blueprint
UVR_MIN = 15.0
UVR_MAX = 25.0
# De gemeten temperatuur minstens zo vaak sturen; de controller laat hem na
# 15 minuten zonder nieuwe waarde vallen.
GEMETEN_ELKE = timedelta(minutes=5)
# De automatiseringen die I2 vervangt (bestandsnaam van de blueprint)
OUDE_BLUEPRINTS = ("warmtepomp_woonkamer.yaml", "warmtepomp_thermostaat.yaml")
PRESET_GEEN = "geen"
PRESET_VAKANTIE = "vakantie"

# Stand van het onderdeel Kamers
STAND_UIT = "uit"
STAND_MEEKIJKEN = "meekijken"
STAND_REGELEN = "regelen"
STANDEN = [STAND_UIT, STAND_MEEKIJKEN, STAND_REGELEN]

# Wie regelt de woonkamer en de boiler nu echt (sensoren "… wie regelt", reparaties, pagina)
WIE_HA = "home_assistant"        # groen
WIE_CONTROLLER = "controller"    # oranje: de controller laadt met zijn laatste instellingen (alleen boiler)
WIE_WARMTEPOMP = "warmtepomp"    # rood: de UVR op zijn eigen (RAS of tijdprogramma)
WIE_WOONKAMER = [WIE_HA, WIE_WARMTEPOMP]
WIE_BOILER = [WIE_HA, WIE_CONTROLLER, WIE_WARMTEPOMP]

# Modus van een kamer (de thermostaat)
MODUS_AUTO = "auto"
MODUS_HANDMATIG = "handmatig"
MODUS_UIT = "uit"
MODUS_KOELEN = "koelen"  # alleen de woonkamer: koelvraag aan, verwarmen uit

STANDAARD_DIENST = "warmtepomp_esp_kamers"
STANDAARD_BEWEGING_MIN = 30
STANDAARD_VAKANTIE_TEMP = 15.0

# Standaard per groep: naam, comfort, laag, toeslag, bodem, vochtgrens.
# Groep 6 (keuken) deelt de sensor van de woonkamer.
STANDAARD_GROEPEN: list[dict] = [
    {G_NAAM: "Badkamer", G_COMFORT: 19.0, G_LAAG: 17.0, G_TOESLAG: 0.0, G_BODEM: 15.0, G_VOCHTGRENS: 85},
    {G_NAAM: "Slaapkamer", G_COMFORT: 18.0, G_LAAG: 16.0, G_TOESLAG: 0.0, G_BODEM: 15.0, G_VOCHTGRENS: 75},
    {G_NAAM: "Hobbykamer", G_COMFORT: 16.0, G_LAAG: 15.0, G_TOESLAG: 0.0, G_BODEM: 15.0, G_VOCHTGRENS: 75},
    {G_NAAM: "Kinderkamer", G_COMFORT: 19.0, G_LAAG: 17.0, G_TOESLAG: 0.0, G_BODEM: 15.0, G_VOCHTGRENS: 75},
    {G_NAAM: "Woonkamer", G_COMFORT: 19.5, G_LAAG: 18.5, G_TOESLAG: 1.0, G_BODEM: 15.0, G_VOCHTGRENS: 75},
    {G_NAAM: "Keuken", G_COMFORT: 19.5, G_LAAG: 18.5, G_TOESLAG: 1.0, G_BODEM: 15.0, G_VOCHTGRENS: 75},
]

# Woorden om bij de eerste keer de sensoren van een groep te vinden
ZOEKWOORDEN: list[list[str]] = [
    ["badkamer", "bad"],
    ["slaapkamer"],
    ["hobby"],
    ["kinderkamer", "kind"],
    ["woonkamer"],
    ["woonkamer", "keuken"],
]

# Het dashboardbestand in de map /config
DASHBOARD_BESTAND = "warmtepomp_kamers.yaml"

# Meldingen (fase I3a)
K_STAND_MELDINGEN = "stand_meldingen"
K_SOORTEN = "melding_soorten"
K_BATTERIJ_GRENS = "batterij_grens"
K_OFFLINE_MIN = "offline_minuten"
# Telefoons (0.3.1): telefoon 1 is K_MELDING (bestond al), telefoon 2 is optioneel.
# Per telefoon welke soorten erheen gaan; ontbreekt de lijst, dan alles.
K_MELDING_2 = "melding_2"
K_TELEFOON_SOORTEN = "melding_soorten_1"
K_TELEFOON_2_SOORTEN = "melding_soorten_2"
# Personen (0.6.0): een melding gaat naar elk apparaat met de Home Assistant-app van
# de persoon, behalve de apparaten in K_NIET_NAAR. Een nieuwe telefoon gaat zo vanzelf
# mee. Zonder persoon geldt nog de oude telefoon (K_MELDING, K_MELDING_2).
K_PERSOON_1 = "persoon_1"
K_PERSOON_2 = "persoon_2"
K_NIET_NAAR = "niet_naar"
# Entiteiten van de controller
K_CONTROLLER_MELDING = "controller_melding"  # tekstsensor Melding
K_MELDING_ACTIEF = "melding_actief"  # binaire sensor, ook om offline te zien
K_ONDERHOUD_BEZIG = "onderhoud_bezig"  # tijdens een onderhoudsklus geen speakers
K_BEVESTIGEN = "bevestigen"  # knop Melding bevestigen
# Speakers
K_TTS = "tts"
K_TAAL = "taal"
K_STIL_VAN = "stil_van"
K_STIL_TOT = "stil_tot"
SPEAKERS = 4


def k_speaker(n: int) -> str:
    return f"speaker_{n}"


def k_speaker_beweging(n: int) -> str:
    return f"speaker_{n}_beweging"


SOORT_CONTROLLER = "controller"  # storingen, C.M.I., onderhoud, filters, offline
SOORT_KAMER_SENSOR = "kamer_sensor"  # sensor weg, batterij leeg, klep reageert niet
SOORT_KAMER_VOCHT = "kamer_vocht"
SOORT_KAMER_KOUD = "kamer_koud"
SOORT_VAKANTIE = "vakantie"
SOORT_TEST = "test"
SOORT_BOILER = "boiler"  # controle achteraf en patronen (I3b)
SOORT_BOILERPLAN = "boilerplan"  # elke dag het plan, na de avondcheck (I3b)
SOORTEN = [SOORT_CONTROLLER, SOORT_KAMER_SENSOR, SOORT_KAMER_VOCHT, SOORT_KAMER_KOUD, SOORT_VAKANTIE,
           SOORT_BOILER, SOORT_BOILERPLAN]
STANDAARD_SOORTEN = [SOORT_CONTROLLER, SOORT_KAMER_SENSOR, SOORT_KAMER_VOCHT, SOORT_VAKANTIE,
                     SOORT_BOILER, SOORT_BOILERPLAN]

STANDAARD_BATTERIJ_GRENS = 15
STANDAARD_OFFLINE_MIN = 5
STANDAARD_TAAL = "nl"
STANDAARD_STIL_VAN = "22:00:00"
STANDAARD_STIL_TOT = "07:30:00"
# Pas melden als het zo lang duurt (een Zigbee-sensor kan even haperen)
SENSOR_WEG_NA = timedelta(minutes=15)
VOCHT_DUUR = timedelta(minutes=30)  # gelijk aan de controller (vocht_duur)
VOCHT_TERUG = 5.0  # procent onder de grens is het weer goed
BATTERIJ_TERUG = 10  # procent boven de grens is de batterij weer goed
TE_KOUD_MARGE = 1.5  # graden onder het doel
TE_KOUD_TERUG = 0.5
TE_KOUD_DUUR = timedelta(hours=3)  # de vloer warmt traag op na de nacht
# De automatisering die I3a vervangt (bestandsnaam van de blueprint)
OUDE_MELDINGEN = ("warmtepomp_meldingen.yaml",)

# Energiecontract (fase I3b). Prijzen mogen leeg zijn: dan geen kostenadvies.
K_CONTRACT = "contract"
CONTRACT_VAST = "vast"
CONTRACT_VARIABEL = "variabel"
CONTRACT_DYNAMISCH = "dynamisch"
CONTRACTEN = [CONTRACT_VAST, CONTRACT_VARIABEL, CONTRACT_DYNAMISCH]
K_PRIJS_NORMAAL = "prijs_normaal"
K_PRIJS_DAL = "prijs_dal"
K_DAL_VAN = "dal_van"
K_DAL_TOT = "dal_tot"
K_DAL_WEEKEND = "dal_weekend"
K_TERUGLEVER = "terugleververgoeding"
K_NORDPOOL = "nordpool_entry"
K_NORDPOOL_GEBIED = "nordpool_gebied"
K_OPSLAG = "nordpool_opslag"

# Boiler (fase I3b): Home Assistant adviseert, de controller laadt.
K_STAND_BOILER = "stand_boiler"
K_ZON_VANDAAG = "zon_vandaag"
K_ZON_MORGEN = "zon_morgen"
K_ZON_DREMPEL = "zon_drempel"
K_WEEKEND_OVERDAG = "weekend_overdag"
K_GRENS_NORMAAL = "grens_normaal"
K_GRENS_WACHT = "grens_wacht"
K_NACHT_VAN = "nacht_van"
K_NACHT_TOT = "nacht_tot"
K_DAG_VAN = "dag_van"
K_DAG_TOT = "dag_tot"
K_OCHTEND_OM = "ochtend_om"
K_MIN_STARTGRENS = "min_startgrens"  # nooit op een beetje zon starten
K_WEEKEND_OM = "weekend_om"  # I3c: weekend, één keer laden om (als de zon het niet deed)
K_DOEL_PLAN = "doel_plan"  # I3c: het nachtvenster plannen tot (de UVR laadt tot 52 als er tijd is)
K_OPT_KAART = "optie_boilerkaart"
K_OPT_LOGBOEK = "optie_laadlogboek"
K_OPT_OPRUIM = "optie_opruimhulp"
# Entiteiten van de controller voor de boiler
K_B_S6 = "boiler_s6"
K_B_REGIE = "boiler_regie"
K_B_WORDT_GELADEN = "boiler_wordt_geladen"
K_B_NACHT_VAN = "boiler_nacht_van"
K_B_NACHT_TOT = "boiler_nacht_tot"
K_B_AVOND_TIJD = "boiler_avond_tijd"
K_B_AVOND_GRENS = "boiler_avond_grens"
K_B_ZON_START = "boiler_zon_start"
K_B_EEN_KEER = "boiler_een_keer"
K_B_REDEN = "boiler_reden"
K_B_LAADVERMOGEN = "boiler_laadvermogen"
BOILER_ENTITEITEN = (K_B_S6, K_B_REGIE, K_B_WORDT_GELADEN, K_B_NACHT_VAN, K_B_NACHT_TOT, K_B_AVOND_TIJD,
                     K_B_AVOND_GRENS, K_B_ZON_START, K_B_EEN_KEER, K_B_REDEN, K_B_LAADVERMOGEN)
BOILER_NODIG = (K_B_S6, K_B_NACHT_VAN, K_B_NACHT_TOT, K_B_AVOND_TIJD, K_B_AVOND_GRENS)

STANDAARD_ZON_DREMPEL = 10.0  # kWh per dag
STANDAARD_GRENS_NORMAAL = 45.0
STANDAARD_GRENS_WACHT = 40.0
STANDAARD_NACHT_VAN = "23:00:00"
STANDAARD_NACHT_TOT = "04:00:00"
STANDAARD_DAG_VAN = "11:00:00"
STANDAARD_DAG_TOT = "16:30:00"
STANDAARD_OCHTEND_OM = "09:30:00"
STANDAARD_DAL_VAN = "23:00:00"
STANDAARD_DAL_TOT = "07:00:00"
STANDAARD_LAADDUUR = 70  # minuten, als de boiler onbekend is
STANDAARD_WEEKEND_OM = "12:20:00"
STANDAARD_DOEL_PLAN = 48.0  # °C
BOILER_VOL = 52.0  # °C, tot hier laadt de UVR
LAAD_BASIS_MIN = 29  # minuten: opstart en de eerste graden (gemeten in december 2026)
STANDAARD_MIN_PER_GRAAD = 3.1  # minuten per graad erbij, tot hij het zelf geleerd heeft
DALING_TOT_START = 2.0  # K: zoveel zakt de boiler gemiddeld tussen het plan en het laden
BEWAKING_MARGE = 2.0  # K onder het doel: dan telt een nachtlading als te kort
BEWAKING_AANTAL = 2  # zoveel te korte nachtladingen op rij: de volgende tot 52 °C
STANDAARD_LAAD_KW = 3.0  # tot de controller het gemeten heeft
STANDAARD_MIN_STARTGRENS = 1.5  # kW
LAADBEURTEN_LEREN = 7
LAADLOGBOEK = 20
ZON_FACTOR_STAP = 0.1
ZON_FACTOR_MAX = 0.5
PATROON_AANTAL = 3  # zo vaak dezelfde misser ...
PATROON_DAGEN = 7  # ... in zoveel dagen
LEERPUNTEN_DAGEN = 30
OUDE_BOILER = ("warmtepomp_boiler.yaml",)

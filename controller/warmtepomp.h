#pragma once
// ---------------------------------------------------------------------------
// Warmtepomp-ESP: logica achter de website, de buzzer, de led en het logboek.
// Stap C2: netwerk, website, instellingen en verbindingschecks.
// Stap C3: CoE naar de C.M.I. Alleen een testwaarde; de UVR doet er nog
//          niets mee (de CAN-ingangen komen in C4).
// Stap C5a: CoE van de C.M.I. ontvangen: de negen storingen van de UVR.
// Stap C5b: begeleide onderhoudsklussen (filter 1 en 2), "Onderhoud gedaan",
//          C.M.I.-check via CoE in plaats van via zijn webpagina.
// Stap C5c: onderhoudslogboek dat bewaard blijft, drukken vastleggen,
//          CoE-test stoppen, en de vaste kanalen D0-D5 en A1-A2 naar de UVR
//          (voorbereiding op C4; de UVR gebruikt ze nog niet).
//          Blauwe led: heartbeat als alles goed is, knippercode bij een storing.
// Stap C5b: de stand van de RAS (CoE analoog 7: 0 auto, 1 normaal, 2 verlaagd,
//          3 standby) naar de website en Home Assistant. Valse melding
//          "C.M.I. onbereikbaar" opgelost: een tijdstempel die net na het
//          begin van de ronde was gezet, gaf een negatief verschil dat als
//          heel groot werd gelezen. De melding komt nu bovendien pas als de
//          ESP de webpagina van de C.M.I. heeft geprobeerd en die niet
//          antwoordde.
// Stap C5d: tabblad Analyse op de website. De browser leest de C.M.I.-logs
//          en de CSV-exports van Home Assistant en rekent zelf; de ESP
//          bewaart alleen de inregelrondes van de vloergroepen en de
//          doeltemperaturen per kamer (/api/inregel, acties "inregel...").
// Stap C5e: logboek van de compressorruns (/api/runs): per run de start, de
//          duur, de hoogste aanvoer, de retour bij de stop en of hij stopte
//          op zijn doel, op de grens van de aanvoer, of na een boilerrun.
// Stap C5f: verwarmen toegestaan blijft bewaard (ook als HA wegvalt en na
//          een herstart, "WPV1"); logboek 300 regels; website: vensters met
//          schuifbalk, logboek en runs als CSV, grens bij Geavanceerd.
// Stap H7a: de ESP regelt de boiler: zonneladen via de P1-meter, avondcheck
//          (boiler onder de grens: 's nachts laden in een venster) en HA kan
//          extra laden. D3 = de ESP regelt de boiler (terugval: functie 30).
// Stap H7b: knop "Boiler één keer laden" (in plaats van de schakelaar), puls
//          Eenmalig laden op D6, doorladen na bewolking, sensoren voor HA.
// Stap C8:  gebruiker en admin (wachtwoord in secrets.yaml); klussen zetten
//          zelf de compressor (D7) en de pomp (D8 bron, D9 afgifte) stil;
//          van de UVR komen analoog 8-11 (boiler laadt tot, gewenste kamer, gewenste
//          aanvoer, gemeten kamer).
// Stap C4b:de C.M.I. stuurt S1-S6 (analoge CoE-uitgangen 1-6) en A1-A6
//          (digitale CoE-uitgangen 10-15) naar de ESP. Daarmee bewaakt de ESP
//          de doorstroming: blijft het temperatuurverschil over bron of
//          afgifte na 20 minuten draaien 15 minuten boven de grens, dan volgt
//          de onderhoudstaak "Filter 1/2 schoonmaken" (melding 14/15, led:
//          dubbele heartbeat). Afgerond met de klus op de ESP.
// Stap H4: bediening door Home Assistant: verwarmen toegestaan, boiler laden
//          (met minimale aan- en uittijd), koelvraag, vakantie, gewenste en
//          gemeten ruimtetemperatuur. Valt HA weg, dan vervallen de verzoeken
//          (sinds C5f niet meer verwarmen toegestaan: die blijft bewaard).
//          De C.M.I. geldt ook als bereikbaar zolang zijn CoE binnenkomt.
// H4b:     geen valse melding "C.M.I. onbereikbaar" meer: blijft CoE 6 minuten
//          weg, dan probeert de ESP eerst zelf de webpagina van de C.M.I.
// Stap C9: verdeler met zes stelmotoren (GPIO16, 17, 18, 19, 21, 22 = groep
//          1-6). Staat uit tot "Stelmotoren" op 1 (NO) of 2 (NC) staat. HA
//          vraagt per groep open of dicht; de controller bewaakt: groepen die
//          altijd open blijven (standaard 5 en 6, de woonkamer), een minimum
//          aantal open groepen (geen bypass), een minimale tijd per stand
//          (openen mag altijd meteen), alles open als HA wegvalt, en een
//          testrun op gekozen dagen (elke groep 10 minuten de andere kant op).
//          Ook: de buzzer 's nachts stil (stil_van tot stil_tot, gelijk = nooit
//          stil).
// Stap C9b: website: Stelmotoren als keuzelijst, groepen altijd open en de
//          dagen van de testrun als vinkjes. testrun_dagen: bit 0 = maandag
//          ... bit 6 = zondag (1 = alleen maandag). Pinnen instelbaar op de
//          website (venster Bord en pinnen): buzzer, led, knop en groep 1-6.
//          De controller stuurt die GPIO's zelf aan (niet meer via ESPHome),
//          met alleen veilige pinnen per chip en nooit een pin dubbel.
//          Relaisbord: aan bij hoog of laag. Voorbereid voor de ESP32-S3:
//          de kleur voor een RGB-led (led_rgb()).
// Stap C11: boiler als buffer. Het overschot is de teruglevering plus het
// laadvermogen: de zonnestroom die er voor de boiler is. Starten bij
// zon_start_kw (een beetje van het net bijhalen mag). Zakt het overschot
// buffer_stop_min minuten onder zon_start_kw min buffer_stop_kw (de marge),
// dan stopt hij, maar pas na buffer_min_loop minuten laden. Het laadvermogen
// meet de controller zelf met de P1-meter (start 3,5 kW).
// Stap C12: het laadvermogen meten over de hele lading (P1-gemiddelde vanaf
// minuut 5 tot het eind, tegen 2 minuten vóór de start) in plaats van één
// meting na 5 minuten; niet als de compressor net voor het verwarmen draaide
// of als de controller het zonneladen stopte. Blijft bewaard na een herstart.
// Stap C10: regelen per kamer. De integratie (of een test vanuit HA) stuurt
//          met de actie "kamers" per groep: temperatuur, vocht, doel, stand
//          (0 = geen kamer, 1 = regelen, 2 = uit), bodem, vochtgrens en naam.
//          Instelling regeling: 0 = woonkamer (zoals C9b), 1 = per kamer.
//          Per kamer: klep open onder doel - marge, dicht boven doel + marge;
//          uit = dicht, maar bodem en vocht blijven bewaakt; sensor weg =
//          open en melding 16; vocht te lang te hoog = open en melding 17;
//          klep reageert niet = melding 18. Buffer: de koudste groep gaat
//          eerst open. Te veel starts per uur: een extra groep open. Met
//          stelmotoren krijgt de UVR (A1, A5) de kamer met de grootste vraag;
//          zonder stelmotoren blijft de woonkamer leidend en toont de
//          controller alleen wat hij zou doen. Komen er 15 min geen
//          kamergegevens, of is HA weg, dan regelt weer de woonkamer.
//          Koelen per kamer voorbereid: een kamer met een dauwpunt vlak onder
//          de laagste aanvoer gaat dicht.
//
// Adressen op de ESP:
//   /                 de website (7 pagina's, wisselen via het menu)
//   /?esphome         de standaardpagina van ESPHome (met het live logboek)
//   /api/status       actuele toestand (JSON)
//   /api/log          logboek (JSON)
//   /api/historie     grafiekgegevens van de laatste 48 uur (JSON)
//   /api/kamerhist    per groep (?g=1..6): temperatuur, doel en klep, 48 uur
//   /api/set          instelling wijzigen (POST k=..., v=...)
//   /api/actie        actie uitvoeren (POST a=...)
// ---------------------------------------------------------------------------
#include <cerrno>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cctype>
#include <cstring>
#include <string>
#include <vector>
#include <cstdint>

#include "esphome/core/application.h"
#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"
#include "esphome/core/preferences.h"
#include "esphome/components/number/number.h"
#include "esphome/components/text/text.h"
#include "esphome/components/output/binary_output.h"
#include "esphome/components/web_server_base/web_server_base.h"
#include "esphome/components/api/api_server.h"
#include "esphome/components/wifi/wifi_component.h"
#include <lwip/sockets.h>
#ifdef ESP_PLATFORM
#include "esp_ota_ops.h"
#include "driver/gpio.h"
#endif
#include "warmtepomp_web.h"

namespace wpesp {

using esphome::millis;
static const char *const TAG = "wp";

// ------------------------------------------------------------ C9b: GPIO
// De controller zet de pinnen van buzzer, led, knop en de verdeler zelf, zodat
// je ze op de website kunt kiezen. Loslaten = ingang zonder pull (een relaisbord
// of MOSFET-module houdt zijn ingang dan zelf in rust).
#ifdef ESP_PLATFORM
// Pinnen 34-39 van de ESP32 hebben geen interne pull-weerstanden.
static inline bool gpio_heeft_pull_(int p) {
#if defined(CONFIG_IDF_TARGET_ESP32)
  return p < 34;
#else
  return true;
#endif
}
static inline void gpio_uitgang_(int p, bool hoog) {
  gpio_reset_pin((gpio_num_t) p);  // zeker de GPIO-functie (12-15 zijn ook JTAG)
  if (gpio_heeft_pull_(p))
    gpio_set_pull_mode((gpio_num_t) p, GPIO_FLOATING);
  gpio_set_level((gpio_num_t) p, hoog ? 1 : 0);  // eerst het niveau, dan pas uitgang
  gpio_set_direction((gpio_num_t) p, GPIO_MODE_OUTPUT);
}
static inline void gpio_niveau_(int p, bool hoog) { gpio_set_level((gpio_num_t) p, hoog ? 1 : 0); }
static inline void gpio_ingang_(int p, bool pulldown) {
  gpio_reset_pin((gpio_num_t) p);
  gpio_set_direction((gpio_num_t) p, GPIO_MODE_INPUT);
  if (gpio_heeft_pull_(p))
    gpio_set_pull_mode((gpio_num_t) p, pulldown ? GPIO_PULLDOWN_ONLY : GPIO_FLOATING);
}
static inline bool gpio_lees_(int p) { return gpio_get_level((gpio_num_t) p) != 0; }
#else
// Host-test: nep-pinnen. modus 0 = los, 1 = uitgang, 2 = ingang.
struct NepGpio {
  int modus[64]{};
  bool niveau[64]{};
  bool pulldown[64]{};
};
inline NepGpio nep_gpio;
static inline void gpio_uitgang_(int p, bool hoog) {
  nep_gpio.modus[p] = 1;
  nep_gpio.niveau[p] = hoog;
}
static inline void gpio_niveau_(int p, bool hoog) { nep_gpio.niveau[p] = hoog; }
static inline void gpio_ingang_(int p, bool pulldown) {
  nep_gpio.modus[p] = 2;
  nep_gpio.pulldown[p] = pulldown;
}
static inline bool gpio_lees_(int p) { return nep_gpio.niveau[p]; }
#endif
// Veilige pinnen per chip. Uitgang: buzzer en groepen. Led: ook de bordled.
// Knop: ook de pinnen die alleen kunnen lezen.
#if defined(CONFIG_IDF_TARGET_ESP32S3)
static const char *const CHIP = "esp32s3";
static const uint8_t PIN_UIT[] = {1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 21, 38, 39, 40, 41, 42, 47, 48};
static const uint8_t PIN_LED_EXTRA[] = {0};
static const uint8_t PIN_KNOP_EXTRA[] = {0};
#else
static const char *const CHIP = "esp32";
static const uint8_t PIN_UIT[] = {4, 13, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33};
static const uint8_t PIN_LED_EXTRA[] = {2};
static const uint8_t PIN_KNOP_EXTRA[] = {34, 35, 36, 39};
#endif
// Rollen: buzzer, led, knop, groep 1-6
static const uint8_t PIN_ROLLEN = 9;
static const char *const PIN_KEY[PIN_ROLLEN] = {"pin_buzzer", "pin_led", "pin_knop", "pin_g1", "pin_g2",
                                                "pin_g3",     "pin_g4",  "pin_g5",   "pin_g6"};
static const char *const PIN_ROL[PIN_ROLLEN] = {"buzzer",  "led",     "knop",    "groep 1", "groep 2",
                                                "groep 3", "groep 4", "groep 5", "groep 6"};
static const uint8_t PIN_STANDAARD[PIN_ROLLEN] = {23, 2, 27, 16, 17, 18, 19, 21, 22};
static inline bool pin_in_(const uint8_t *l, size_t n, int p) {
  for (size_t i = 0; i < n; i++)
    if (l[i] == p && p != 0)
      return true;
  return false;
}
// Mag pin p voor rol r? (0 = niet gebruikt mag altijd)
static inline bool pin_mag_(int r, int p) {
  if (p == 0)
    return true;
  if (pin_in_(PIN_UIT, sizeof(PIN_UIT), p))
    return true;
  if (r == 1)
    return pin_in_(PIN_LED_EXTRA, sizeof(PIN_LED_EXTRA), p);
  if (r == 2)
    return pin_in_(PIN_KNOP_EXTRA, sizeof(PIN_KNOP_EXTRA), p);
  return false;
}

// --- meldingen --------------------------------------------------------------
// Code = het getal dat de led knippert (4 bits, kort = 0, lang = 1).
//  1-9  storingen uit de UVR (vanaf stap C5)
//  10   C.M.I. onbereikbaar
//  11   Home Assistant weggevallen
//  12   P1-meter onbereikbaar (geen buzzer)
//  13   Onderhoud te laat (geen buzzer)
//  14   Filter 1 schoonmaken: doorstroming bron te laag (onderhoudstaak)
//  15   Filter 2 schoonmaken: doorstroming afgifte te laag (onderhoudstaak)
//  16   Kamersensor weg (C10, regelen per kamer; geen buzzer)
//  17   Luchtvochtigheid te hoog (C10; geen buzzer)
//  18   Klep reageert niet (C10; geen buzzer)
//  Vanaf 14 knippert de led geen code maar een dubbele heartbeat (de
//  knippercode kan maar tot 15).
struct Melding {
  uint8_t code;
  const char *naam;
  bool buzz;
  bool actief{false};
  bool ack{false};
  uint32_t sinds_ms{0};
  uint32_t buzz_start_ms{0};
  bool buzz_ooit{false};
};

enum : uint8_t { M_CMI = 10, M_HA = 11, M_P1 = 12, M_OND = 13, M_F1 = 14, M_F2 = 15, M_KS = 16, M_KV = 17, M_KK = 18 };

// --- logboek ----------------------------------------------------------------
// Soorten: v = verbinding, s = storing/melding, r = regie, b = boiler/vat,
//          g = begrenzing, y = systeem, i = instelling, o = onderhoud
struct LogRegel {
  uint32_t epoch;
  uint32_t up_s;
  char soort;
  char tekst[80];
};

struct Instelling {
  const char *key;
  esphome::number::Number *num;
  esphome::text::Text *txt;
  float def_num;
  const char *def_txt;
};

// --- onderhoudslogboek (blijft bewaard in het flashgeheugen) ----------------
// soort:   1 = filter 1, 2 = filter 2, 3 = drukken gecontroleerd,
//          4 = onderhoud gedaan
// uitslag: 0 = n.v.t., 1 = geslaagd / in orde, 2 = niet geslaagd / te laag,
//          3 = afgebroken, 4 = klaar zonder storingsstatus van de UVR
// druk:    bron, warmtepomp, afgifte, boiler in 0,01 bar; -1 = niet ingevuld
struct OndRegel {
  uint32_t epoch;
  uint8_t soort;
  uint8_t uitslag;
  int16_t druk[4];
  char tekst[50];
};
static const uint8_t OND_MAX = 30;
struct OndLog {
  uint16_t versie;
  uint8_t aantal;
  uint8_t volgende;
  OndRegel r[OND_MAX];
};

// --- inregelrondes van de vloergroepen (C5d, blijft bewaard) ----------------
// flow in 0,1 l/min (0..250), doel in 0,1 °C. Groepen: 1 bad, 2 slaapkamer,
// 3 hobby, 4 kinderkamer, 5 woonkamer, 6 keuken.
static const uint8_t INR_GROEPEN = 6;
// C9: namen van de groepen op de verdeler (1-6, van links naar rechts)
static const char *const GROEP_NAAM[6] = {"bad", "slaapkamer", "hobby", "kinderkamer", "woonkamer", "keuken"};
// C10: wat de integratie per groep over de kamer stuurt, en wat de
// controller ervan bijhoudt.
struct Kamer {
  float t{NAN}, h{NAN}, d{NAN}, bodem{NAN}, vmax{NAN}, dp{NAN};
  uint8_t stand{0};  // 0 = geen kamer (de HA-schakelaar telt), 1 = regelen, 2 = uit
  std::string naam;
  bool wens{true};   // hysterese: wil de kamer warmte
  bool bodem_aan{false}, vocht_hoog{false}, klep_fout{false}, check_aan{false};
  uint32_t vocht_ms{0}, check_ms{0}, check_comp{0};
  float check_t0{NAN};
};
// Dauwpunt (Magnus), NAN als temperatuur of vocht onbekend is
static float dauwpunt(float t, float rh) {
  if (std::isnan(t) || std::isnan(rh) || rh <= 0.0f)
    return NAN;
  const float a = 17.62f, b = 243.12f;
  float g = std::log(rh / 100.0f) + a * t / (b + t);
  return b * g / (a - g);
}
static const uint32_t KLEP_CHECK_MS = 3UL * 3600UL * 1000UL;  // 3 uur open zonder resultaat
static const uint32_t KLEP_COMP_MS = 30UL * 60UL * 1000UL;    // waarvan minstens 30 min compressor
static const uint8_t INR_MAX = 8;
struct InrRonde {
  uint32_t epoch;
  uint8_t oud[INR_GROEPEN];
  uint8_t nieuw[INR_GROEPEN];
};
struct InrLog {
  uint16_t versie;
  uint8_t aantal;
  uint8_t volgende;
  int16_t doel[INR_GROEPEN];
  InrRonde r[INR_MAX];
};

static const size_t LOG_MAX = 300;
// H7: vermogen van de warmtepomp tijdens boiler laden (gemeten 1-14 nov: 3,5 kW)
static const float BOILER_LAAD_W = 3500.0f;
// H7b: boven deze temperatuur geldt de boiler als vol (UVR laadt tot 52 °C)
static const float BOILER_VOL = 51.5f;
// C8: wachttijden bij een klus: de pomp gaat 2 min na de compressor uit; bij
// het vrijgeven mag de compressor 1 min na de pomp weer
static const uint32_t KLUS_POMP_NA_MS = 2UL * 60000UL;
static const uint32_t KLUS_COMP_NA_MS = 1UL * 60000UL;
// --- compressorruns (C5e, alleen in het geheugen) ----------------------------
// soort: 0 = vloer, stop voor de grens (doel gehaald); 1 = vloer, stop op de grens; 2 = boiler
struct RunRegel {
  uint32_t epoch;
  uint32_t duur_s;
  int16_t s4max;   // tienden °C
  int16_t s3eind;  // tienden °C
  int16_t s4eind;  // tienden °C
  uint8_t soort;
};
static const size_t RUN_MAX = 150;
static const size_t HIST_N = 576;          // 48 uur bij 5 minuten
static const uint32_t HIST_STAP_S = 300;
static const int16_t HIST_LEEG = INT16_MIN;

// Reeksen in de grafiek. Alleen P1 heeft in C2 gegevens; S1-S6 en de
// compressor volgen in C5 via CoE.
enum Reeks : uint8_t { R_P1 = 0, R_S1, R_S2, R_S3, R_S4, R_S5, R_S6, R_COMP, R_BOIL, R_AANTAL };
static const char *const REEKS_NAAM[R_AANTAL] = {"p1", "s1", "s2", "s3", "s4", "s5", "s6", "comp", "boil"};

static bool geldig_ip(const std::string &s) {
  int a, b, c, d;
  char rest;
  if (std::sscanf(s.c_str(), "%d.%d.%d.%d%c", &a, &b, &c, &d, &rest) != 4)
    return false;
  return a >= 0 && a <= 255 && b >= 0 && b <= 255 && c >= 0 && c <= 255 && d >= 0 && d <= 255;
}

static bool lees_ip(const std::string &s, uint8_t out[4]) {
  if (!geldig_ip(s))
    return false;
  int a, b, c, d;
  std::sscanf(s.c_str(), "%d.%d.%d.%d", &a, &b, &c, &d);
  out[0] = a;
  out[1] = b;
  out[2] = c;
  out[3] = d;
  return true;
}

// --- CoE (CAN over Ethernet, versie 1) -------------------------------------
// De ESP stuurt pakketten van 14 bytes naar UDP-poort 5441 van de C.M.I.
// De C.M.I. zet de waarden op de CAN-bus als netwerkuitgangen van een
// virtuele node (bij ons 32). Een UVR leest ze met een CAN-ingang:
// node 32 + uitgangsnummer.
//   byte 0      nodenummer van de ESP
//   byte 1      blok: 0 = digitaal 1-16; 1..8 = analoog 1-4, 5-8, ..., 29-32
//   digitaal    byte 2-3: 16 bits, laagste bit = uitgang 1; byte 4-13: 0
//   analoog     byte 2-9: 4 waarden, int16 little-endian, zonder komma;
//               byte 10-13: 4 eenheden (1 = °C met 1 decimaal)
// Een blok gaat altijd in zijn geheel. Elk blok dat in gebruik is, gaat bij
// een wijziging meteen en daarnaast elke minuut opnieuw de deur uit.
static const uint8_t COE_EENHEID_C = 1;
static const uint32_t COE_HERHAAL_MS = 60000;
// Testkanalen (stap C3), buiten de vaste indeling:
//   analoog 32 = testwaarde in °C, digitaal 16 = wisselt bij elke klik.
static const uint8_t COE_TEST_ANALOOG = 32;
static const uint8_t COE_TEST_DIGITAAL = 16;

// Gemeten ruimtetemperatuur (H4): eigen blok (analoog 5-8), zodat hij los
// kan wegvallen zonder de andere waarden mee te nemen.
static const uint8_t GEMETEN_ANALOOG = 5;
static const uint32_t GEMETEN_VERS_MS = 15UL * 60UL * 1000UL;

// De ESP luistert op deze poort naar de CoE-uitgangen van de C.M.I.
static const int COE_LUISTER_POORT = 5441;
// Zo lang na het laatste pakket gelden de storingen als "onbekend".
static const uint32_t COE_IN_OUD_MS = 20UL * 60UL * 1000UL;
// Doorstroming (C4b): pas meten na 20 min draaien; 15 min boven de grens = taak
static const uint32_t DOOR_INLOOP_MS = 20UL * 60UL * 1000UL;
static const uint32_t DOOR_BOVEN_MS = 15UL * 60UL * 1000UL;

static void json_tekst(std::string &j, const char *s) {
  j += '"';
  for (const char *p = s; *p; p++) {
    char c = *p;
    if (c == '"' || c == '\\') {
      j += '\\';
      j += c;
    } else if (static_cast<unsigned char>(c) < 0x20) {
      j += ' ';
    } else {
      j += c;
    }
  }
  j += '"';
}

class Core {
 public:
  Core() {
    meldingen_ = {
        {1, "Hoge druk", true},
        {2, "Lage druk", true},
        {3, "Temperatuurverschil secundair te hoog", true},
        {4, "Aanvoer secundair te hoog", true},
        {5, "Retour secundair te hoog", true},
        {6, "Temperatuurverschil primair te groot", true},
        {7, "Primaire uitgang te laag", true},
        {8, "Temperatuurverschil bij koelen te hoog", true},
        {9, "Secundaire uitgang bij koelen te laag", true},
        {M_CMI, "C.M.I. onbereikbaar", true},
        {M_HA, "Home Assistant weggevallen", true},
        {M_P1, "P1-meter onbereikbaar", false},
        {M_OND, "Onderhoud te laat", false},
        {M_F1, "Filter 1 schoonmaken", false},
        {M_F2, "Filter 2 schoonmaken", false},
        {M_KS, "Kamersensor weg", false},
        {M_KV, "Luchtvochtigheid te hoog", false},
        {M_KK, "Klep reageert niet", false},
    };
    for (auto &k : kh_t_)
      for (auto &v : k)
        v = HIST_LEEG;
    for (auto &k : kh_d_)
      for (auto &v : k)
        v = HIST_LEEG;
    for (auto &r : hist_)
      for (auto &v : r)
        v = HIST_LEEG;
  }

  // ---------------------------------------------------------------- registratie
  void add_number(const char *key, esphome::number::Number *n, float def) {
    inst_.push_back({key, n, nullptr, def, nullptr});
  }
  void add_text(const char *key, esphome::text::Text *t, const char *def) {
    inst_.push_back({key, nullptr, t, NAN, def});
  }
  void set_outputs(esphome::output::BinaryOutput *buzzer, esphome::output::BinaryOutput *led,
                   esphome::output::BinaryOutput *led2) {
    buzzer_ = buzzer;
    led_ = led;
    led2_ = led2;
  }
  void set_versie(const char *v) { versie_ = v; }

  float num(const char *key, float fallback) const {
    for (auto &i : inst_)
      if (i.num != nullptr && std::strcmp(i.key, key) == 0 && i.num->has_state())
        return i.num->state;
    return fallback;
  }
  std::string txt(const char *key) const {
    for (auto &i : inst_)
      if (i.txt != nullptr && std::strcmp(i.key, key) == 0)
        return i.txt->state;
    return "";
  }

  // --------------------------------------------------------------------- logboek
  void log(char soort, const char *fmt, ...) __attribute__((format(printf, 3, 4))) {
    LogRegel r{};
    r.epoch = epoch_;
    r.up_s = millis() / 1000;
    r.soort = soort;
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(r.tekst, sizeof(r.tekst), fmt, ap);
    va_end(ap);
    ESP_LOGI(TAG, "[%c] %s", soort, r.tekst);
    esphome::LockGuard g(mutex_);
    if (log_.size() < LOG_MAX) {
      log_.push_back(r);
    } else {
      log_[log_kop_] = r;
      log_kop_ = (log_kop_ + 1) % LOG_MAX;
    }
  }

  // ------------------------------------------------------------- verbindingen
  void p1_ok(float w) {
    if (!p1_ooit_ || millis() - p1_ok_ms_ > 60000)
      log('v', "P1-meter bereikbaar (%.0f W)", w);
    p1_ok_ms_ = millis();
    p1_ooit_ = true;
    p1_getest_ = true;
    p1_w_ = w;
  }
  void p1_fout() {
    p1_fout_ms_ = millis();
    p1_getest_ = true;
  }
  // Een verzoek blokkeert de ESP even (tot de time-out). Als de P1-meter niet
  // antwoordt, vragen we daarom maar eens per minuut in plaats van elke 10 s.
  bool p1_nu_vragen() {
    uint32_t nu = millis();
    bool storing = !p1_bereikbaar();
    if (storing && p1_poging_ms_ != 0 && nu - p1_poging_ms_ < 60000)
      return false;
    p1_poging_ms_ = nu;
    return true;
  }
  void cmi_ok() {
    if (!cmi_gemeld_ok_)
      log('v', "C.M.I. bereikbaar");
    cmi_gemeld_ok_ = true;
    cmi_ok_ms_ = millis();
    cmi_ooit_ = true;
    cmi_getest_ = true;
  }
  void cmi_fout() {
    cmi_fout_ms_ = millis();
    cmi_fout_ooit_ = true;
    cmi_getest_ = true;
  }
  float p1_w() const { return p1_w_; }
  bool p1_bereikbaar() const { return p1_ooit_ && millis() - p1_ok_ms_ < 60000; }
  // Bereikbaar: zijn webpagina antwoordde in de laatste 3 minuten, of zijn
  // CoE (elke 5 minuten) kwam in de laatste 11 minuten binnen.
  bool cmi_bereikbaar() const { return cmi_ooit_ && (!cmi_weg_() || cmi_via_coe()); }

  // De C.M.I. stuurt elke 5 minuten de storingen. Zolang dat binnenkomt, is
  // de controle via zijn webpagina niet nodig.
  bool cmi_via_coe() const { return coe_in_ooit_ && millis() - coe_in_ms_ < 11UL * 60UL * 1000UL; }
  // Moet de ESP nu zelf de webpagina van de C.M.I. proberen? Ja als er 6
  // minuten geen CoE binnenkwam (een bericht gemist of een langer interval)
  // en de laatste geslaagde controle ouder is dan 100 seconden. Zo komt de
  // melding "C.M.I. onbereikbaar" pas als ook de webpagina niet antwoordt.
  bool cmi_web_nodig() const {
    if (!cmi_ooit_)
      return true;
    bool coe_vers = coe_in_ooit_ && millis() - coe_in_ms_ < 6UL * 60UL * 1000UL;
    return !coe_vers && millis() - cmi_ok_ms_ > 100000UL;
  }
  bool klus_bezig() const { return klus_fase_ == 1 || klus_fase_ == 2; }

  // ------------------------------------------------- H4: bediening door HA
  // HA zet deze verzoeken via schakelaars en getallen op de ESP. De ESP
  // begrenst ze en stuurt ze via CoE naar de UVR (zie coe_tick_).
  // C5f: "verwarmen toegestaan" blijft bewaard, ook als HA wegvalt en na een
  // herstart van de ESP. Zolang HA weg is, telt het niet (D0 is dan uit); komt
  // HA terug, dan geldt meteen weer de laatste stand. Zo staat de vloer niet
  // uit in de tijd tot HA het opnieuw stuurt.
  void vraag_verwarmen(bool a) {
    ver_laad_();
    if (a != vr_verwarmen_) {
      log('r', "HA: verwarmen %s", a ? "toegestaan" : "niet toegestaan");
      vr_verwarmen_ = a;
      ver_bewaar_();
    }
  }
  void vraag_boiler(bool a) {
    if (a != vr_boiler_)
      log('r', "HA: boiler laden %s", a ? "aan" : "uit");
    vr_boiler_ = a;
  }
  void vraag_koelen(bool a) {
    if (a != vr_koelen_)
      log('r', "HA: koelvraag %s", a ? "aan" : "uit");
    vr_koelen_ = a;
  }
  bool vraagt_verwarmen() const { return vr_verwarmen_; }
  bool vraagt_boiler() const { return vr_boiler_; }
  bool vraagt_koelen() const { return vr_koelen_; }
  // C9: verdeler. HA vraagt per groep open (true) of dicht (false).
  void set_groep_outputs(esphome::output::BinaryOutput *g1, esphome::output::BinaryOutput *g2,
                         esphome::output::BinaryOutput *g3, esphome::output::BinaryOutput *g4,
                         esphome::output::BinaryOutput *g5, esphome::output::BinaryOutput *g6) {
    grp_out_[0] = g1;
    grp_out_[1] = g2;
    grp_out_[2] = g3;
    grp_out_[3] = g4;
    grp_out_[4] = g5;
    grp_out_[5] = g6;
  }
  void vraag_groep(int i, bool open) {
    if (i < 0 || i >= 6)
      return;
    if (open != vr_groep_[i])
      log('r', "HA: groep %d (%s) %s", i + 1, GROEP_NAAM[i], open ? "open" : "dicht");
    vr_groep_[i] = open;
  }
  bool vraagt_groep(int i) const { return i >= 0 && i < 6 ? vr_groep_[i] : true; }
  // C9b: kleur voor een RGB-led (0xRRGGBB, 0 = uit), voor de ESP32-S3.
  uint32_t led_rgb() const { return led_rgb_; }
  bool groep_open(int i) const { return i >= 0 && i < 6 ? groep_open_[i] : true; }
  // ESPHome: 1 = zondag ... 7 = zaterdag. Wij: 1 = maandag ... 7 = zondag.
  void zet_weekdag_esphome(int dow) { weekdag_ = dow >= 1 && dow <= 7 ? (dow + 5) % 7 + 1 : 0; }
  std::string verdeler_tekst() const {
    if (soort_vorig_ <= 0)
      return "Geen stelmotoren: alle groepen open";
    std::string open, dicht;
    for (int i = 0; i < 6; i++) {
      std::string &d = groep_open_[i] ? open : dicht;
      if (!d.empty())
        d += ", ";
      d += char('1' + i);
    }
    std::string t = "Open: " + (open.empty() ? std::string("geen") : open);
    if (!dicht.empty())
      t += ". Dicht: " + dicht;
    if (oefen_groep_ >= 0)
      t += ". Testrun: groep " + std::string(1, char('1' + oefen_groep_));
    return t + ".";
  }
  // ------------------------------------------------ C10: regelen per kamer
  // De ESPHome-actie "kamers" roept dit aan met zes waarden per lijst
  // (groep 1 tot en met 6). Onbekend: temperatuur onder -50, vocht onder 0,
  // doel, bodem of vochtgrens 0.
  template <class F, class I, class S>
  void zet_kamers(const F &t, const F &h, const F &d, const I &stand, const F &bodem, const F &vmax, const S &naam) {
    uint32_t nu = millis();
    int n = 0;
    for (int i = 0; i < 6; i++) {
      Kamer &k = kamer_[i];
      auto get = [&](const F &v) -> float { return i < (int) v.size() ? (float) v[i] : NAN; };
      int s = i < (int) stand.size() ? (int) stand[i] : 0;
      if (s < 0 || s > 2)
        s = 0;
      float ti = get(t), hi = get(h), di = get(d), bi = get(bodem), vi = get(vmax);
      if (!(ti > -50.0f && ti < 60.0f))
        ti = NAN;
      if (!(hi > 0.0f && hi <= 100.0f))
        hi = NAN;
      if (!(di >= 5.0f && di <= 35.0f))
        di = NAN;
      if (!(bi >= 5.0f && bi <= 30.0f))
        bi = NAN;
      if (!(vi > 0.0f && vi <= 100.0f))
        vi = NAN;
      std::string nm = i < (int) naam.size() ? std::string(naam[i]) : std::string();
      if (nm.size() > 20) {
        // niet midden in een letter als é afknippen
        nm.resize(20);
        while (!nm.empty() && ((uint8_t) nm.back() & 0xC0) == 0x80)
          nm.pop_back();
        if (!nm.empty() && (uint8_t) nm.back() >= 0xC0)
          nm.pop_back();
      }
      k.naam = nm;
      if (kamers_ooit_ && s != k.stand)
        log('r', "Kamer %s: %s", kamer_naam_(i), s == 0 ? "geen regeling" : s == 1 ? "regelen" : "uit");
      else if (kamers_ooit_ && s == 1 && !std::isnan(di) && !std::isnan(k.d) && std::fabs(di - k.d) >= 0.05f)
        log('r', "Kamer %s: doel %.1f -> %.1f °C", kamer_naam_(i), k.d, di);
      if (s != 1 && k.stand == 1)
        k.wens = false;
      k.stand = s;
      k.t = ti;
      k.h = hi;
      k.d = di;
      k.bodem = bi;
      k.vmax = vi;
      k.dp = dauwpunt(ti, hi);
      n += s ? 1 : 0;
    }
    if (!kamers_ooit_)
      log('r', "Kamers: eerste gegevens ontvangen (%d groepen met een kamer)", n);
    kamers_ooit_ = true;
    kamers_ms_ = nu;
  }
  bool per_kamer() const { return per_kamer_; }
  // Voor Home Assistant: welke regeling er nu werkt
  std::string kamerregeling_tekst() const {
    int reg = (int) std::lround(num("regeling", 0));
    if (reg != 1)
      return "Woonkamer";
    if (!per_kamer_)
      return "Per kamer gekozen, maar geen kamergegevens of HA weg: de woonkamer regelt";
    if (soort_vorig_ <= 0)
      return "Per kamer, alleen tonen (geen stelmotoren)";
    std::string t = "Per kamer";
    if (leidend_ >= 0)
      t += std::string(", UVR volgt ") + kamer_naam_(leidend_);
    if (extra_open_ > 0)
      t += ", " + std::to_string(extra_open_) + " extra open (starts)";
    return t;
  }
  // Voor de tests: wat er in analoog nr naar de UVR gaat (NAN = niets)
  float coe_ana(uint8_t nr) const {
    if (nr < 1 || nr > 16)
      return NAN;
    uint8_t m = 1u << ((nr - 1) / 4);
    return (coe_ana_actief_ & m) ? coe_ana_[nr - 1] / 10.0f : NAN;
  }
  std::string kamer_hist_json(int g) {
    esphome::LockGuard lk(mutex_);
    std::string j;
    if (g < 1 || g > 6)
      return "{\"fout\":\"groep 1-6\"}";
    j.reserve(3 * HIST_N * 5 + 128);
    char b[96];
    std::snprintf(b, sizeof(b), "{\"stap\":%u,\"aantal\":%u,\"laatste\":%u,\"g\":%d", (unsigned) HIST_STAP_S,
                  (unsigned) hist_aantal_, (unsigned) hist_epoch_, g);
    j += b;
    for (int r = 0; r < 3; r++) {
      j += r == 0 ? ",\"t\":[" : r == 1 ? ",\"d\":[" : ",\"k\":[";
      for (size_t k = 0; k < hist_aantal_; k++) {
        size_t idx = (hist_kop_ + HIST_N - (hist_aantal_ - 1 - k)) % HIST_N;
        if (k)
          j += ',';
        if (r == 2) {
          j += ((kh_k_[idx] >> (g - 1)) & 1) ? '1' : '0';
          continue;
        }
        int16_t v = r == 0 ? kh_t_[g - 1][idx] : kh_d_[g - 1][idx];
        if (v == HIST_LEEG) {
          j += "null";
        } else {
          std::snprintf(b, sizeof(b), "%d", v);
          j += b;
        }
      }
      j += ']';
    }
    j += '}';
    return j;
  }
  bool boiler_laadt() const { return boiler_aan_; }
  // H7: plaatselijke tijd in minuten na middernacht (-1 = onbekend) en de
  // schakelaar "Boiler regelen door ESP".
  // H7b: "Boiler één keer laden" (knop in HA en op de website). De ESP vraagt
  // laden via D2 (tijdvoorwaarde) en geeft een puls op D6 (Eenmalig laden van
  // functie 28, laadt tot 52 °C, ook boven 48 °C). Klaar zodra de laadbeurt
  // klaar is, of na 15 min als de UVR niet start.
  void boiler_een() {
    if (hand_aan_) {
      log('b', "Boiler één keer laden: loopt al");
      return;
    }
    hand_aan_ = true;
    laad_start_(millis());
    puls_(millis());
    log('b', "Boiler één keer laden: met de hand (boiler %.1f °C)", uvr_s(6));
  }
  bool boiler_een_bezig() const { return hand_aan_; }
  // Laadt de UVR de boiler nu echt (compressor en 3-wegklep A6 aan)?
  bool boiler_laadt_echt() const { return uvr_a(3) && uvr_a(6); }
  float laad_w() const { return laad_w_; }
  const char *boiler_reden() const {
    switch (boiler_reden_) {
      case 'm': return "met de hand";
      case 'h': return "Home Assistant";
      case 'z': return "zon";
      case 'n': return "nacht";
      default: return boiler_aan_ ? "minimale looptijd" : "geen";
    }
  }
  // ---------------------------------------------------------------- C8: admin
  // Het wachtwoord komt uit secrets.yaml. Inloggen geeft een sleutel die de
  // browser bewaart; die geldt tot de controller herstart. Dit beschermt tegen
  // per ongeluk wijzigen in het eigen netwerk, niet tegen een aanvaller (http).
  void set_admin_wachtwoord(const std::string &w) { admin_ww_ = w; }
  std::string login(const std::string &w) {
    uint32_t nu = millis();
    std::string t;
    bool fout = false, blok = false;
    {
      esphome::LockGuard g(sleutel_mutex_);
      if (login_fout_ >= 5 && nu - login_fout_ms_ >= 60000UL)
        login_fout_ = 0;  // de minuut is om: opnieuw 5 pogingen
      if (login_fout_ >= 5) {
        blok = true;
      } else if (admin_ww_.size() < 4 || w != admin_ww_) {
        login_fout_++;
        login_fout_ms_ = nu;
        fout = true;
      } else {
        login_fout_ = 0;
        char b[33];
        std::snprintf(b, sizeof(b), "%08x%08x%08x%08x", (unsigned) esphome::random_uint32(),
                      (unsigned) esphome::random_uint32(), (unsigned) esphome::random_uint32(), (unsigned) nu);
        t = b;
        if (sleutels_.size() >= 4)
          sleutels_.erase(sleutels_.begin());
        sleutels_.push_back(t);
      }
    }
    if (blok)
      return "";
    log('i', fout ? "Inloggen als admin mislukt" : "Ingelogd als admin");
    return t;
  }
  bool is_admin(const std::string &t) {
    esphome::LockGuard g(sleutel_mutex_);
    if (t.size() != 32)
      return false;
    for (auto &k : sleutels_)
      if (k == t)
        return true;
    return false;
  }
  void uitloggen(const std::string &t) {
    esphome::LockGuard g(sleutel_mutex_);
    for (size_t i = 0; i < sleutels_.size(); i++)
      if (sleutels_[i] == t) {
        sleutels_.erase(sleutels_.begin() + i);
        break;
      }
  }
  bool admin_ingesteld() const { return admin_ww_.size() >= 4; }
  // Acties die alleen de admin mag
  static bool actie_admin(const std::string &a) {
    return a == "log_wissen" || a == "standaard" || a == "herstart" || a.rfind("coe_test", 0) == 0 || a == "coe_stop" ||
           a == "inregel_wis" || a == "adm_check";
  }
  void zet_klok(int minuut) { klok_min_ = minuut >= 0 && minuut < 1440 ? minuut : -1; }
  void zet_boiler_regie(bool a) {
    if (boiler_regie_bekend_ && a != boiler_regie_)
      log('b', "Boiler regelen door de controller: %s", a ? "aan" : "uit (de UVR laadt op zijn tijdprogramma)");
    boiler_regie_ = a;
    boiler_regie_bekend_ = true;
  }
  // Vakantie: de schakelaar bewaart zijn stand zelf; de ESP onthoudt hem hier.
  void zet_vakantie(bool a) {
    if (vakantie_bekend_ && a != vakantie_)
      log('r', "Vakantie %s", a ? "aan" : "uit");
    vakantie_ = a;
    vakantie_bekend_ = true;
  }
  bool vakantie() const { return vakantie_; }
  // Gemeten ruimtetemperatuur van HA. Komt er 15 minuten niets nieuws, dan
  // stopt de ESP met versturen en valt de UVR terug op zijn eigen voeler.
  void zet_gemeten(float c) {
    if (std::isnan(c) || c < 5.0f || c > 35.0f)
      return;
    if (!gemeten_vers_(millis()))
      log('r', "HA: gemeten temperatuur %.1f °C, gaat naar analoog %u", c, GEMETEN_ANALOOG);
    gemeten_ = c;
    gemeten_ms_ = millis();
    gemeten_ooit_ = true;
  }
  float gemeten_toon() const { return gemeten_vers_(millis()) ? gemeten_ : NAN; }

  // ---------------------------------------- C4b: gegevens van de UVR en filters
  bool uvr_live() const { return uvr_vers_(millis()); }
  float uvr_s(uint8_t nr) const { return uvr_live() && nr >= 1 && nr <= 6 ? uvr_s_[nr - 1] : NAN; }
  bool uvr_a(uint8_t nr) const { return uvr_live() && nr >= 1 && nr <= 6 && ((coe_in_dig_ >> (8 + nr)) & 1); }
  // Laatste geldige meting (na 20 min draaien), anders NAN
  float dt_bron() const { return dt_bron_; }
  float dt_afgifte() const { return dt_afg_; }
  bool taak_filter(uint8_t nr) const { return nr == 1 ? taak_f1_ : nr == 2 ? taak_f2_ : false; }
  // Stand van de RAS in de woonkamer; -1 = (nog) niet ontvangen
  int ras() const { return ras_vers_(millis()) ? ras_ : -1; }
  std::string ras_tekst() const { return ras_vers_(millis()) ? ras_naam_(ras_) : "Onbekend"; }

  // ----------------------------------------------------------------------- CoE
  // nr = uitgangsnummer zoals de UVR het ziet: digitaal 1-16, analoog 1-32.
  void coe_digitaal(uint8_t nr, bool aan) {
    if (nr < 1 || nr > 16)
      return;
    uint16_t bit = 1u << (nr - 1);
    uint16_t nieuw = aan ? (coe_dig_ | bit) : (coe_dig_ & ~bit);
    if (!coe_dig_actief_ || nieuw != coe_dig_)
      coe_dig_nieuw_ = true;
    coe_dig_ = nieuw;
    coe_dig_actief_ = true;
  }
  void coe_analoog(uint8_t nr, float waarde, uint8_t eenheid) {
    if (nr < 1 || nr > 32 || std::isnan(waarde))
      return;
    float schaal = eenheid == COE_EENHEID_C ? 10.0f : 1.0f;
    long v = std::lround(waarde * schaal);
    if (v > 32767)
      v = 32767;
    if (v < -32768)
      v = -32768;
    uint8_t i = nr - 1, blok = i / 4;
    uint8_t m = 1u << blok;
    if (!(coe_ana_actief_ & m) || coe_ana_[i] != v || coe_eenh_[i] != eenheid)
      coe_ana_nieuw_ |= m;
    coe_ana_[i] = static_cast<int16_t>(v);
    coe_eenh_[i] = eenheid;
    coe_ana_actief_ |= m;
  }
  // Knop "Testwaarde naar de C.M.I." (website of Home Assistant).
  // waarde = NAN: de vorige testwaarde opnieuw.
  void coe_test(float waarde) {
    if (!std::isnan(waarde))
      coe_test_w_ = std::round(std::fmax(-50.0f, std::fmin(150.0f, waarde)) * 10.0f) / 10.0f;
    coe_test_aan_ = !coe_test_aan_;
    coe_analoog(COE_TEST_ANALOOG, coe_test_w_, COE_EENHEID_C);
    coe_digitaal(COE_TEST_DIGITAAL, coe_test_aan_);
    // Ook bij dezelfde waarde meteen versturen.
    coe_ana_nieuw_ |= 1u << ((COE_TEST_ANALOOG - 1) / 4);
    coe_dig_nieuw_ = true;
    coe_fout_ms_ = 0;
    uint32_t voor = coe_pakketten_;
    const char *reden = coe_verstuur_(millis());
    coe_reden_ = reden;
    char w[12];
    std::snprintf(w, sizeof(w), "%.1f", coe_test_w_);
    for (char *p = w; *p; p++)
      if (*p == '.')
        *p = ',';
    if (reden == nullptr && coe_pakketten_ > voor) {
      coe_test_ms_ = millis();
      coe_test_ooit_ = true;
      log('v', "CoE-test: %s °C op analoog %u, digitaal %u %s (node %d)", w, COE_TEST_ANALOOG, COE_TEST_DIGITAAL,
          coe_test_aan_ ? "aan" : "uit", coe_node_());
    } else {
      log('v', "CoE-test niet verstuurd: %s", reden != nullptr ? reden : "onbekend");
    }
  }

  // Test stoppen: digitaal 16 uit en analoog 32 niet meer versturen. De UVR
  // houdt de laatste analoge waarde vast tot zijn eigen time-out.
  void coe_test_stop() {
    uint8_t m = 1u << ((COE_TEST_ANALOOG - 1) / 4);
    bool liep = coe_test_ooit_ || (coe_ana_actief_ & m);
    coe_test_aan_ = false;
    if (coe_dig_ & (1u << (COE_TEST_DIGITAAL - 1)))
      coe_digitaal(COE_TEST_DIGITAAL, false);
    coe_ana_actief_ &= ~m;
    coe_ana_nieuw_ &= ~m;
    coe_test_ooit_ = false;
    if (liep)
      log('v', "CoE-test gestopt: analoog %u en digitaal %u worden niet meer verstuurd", COE_TEST_ANALOOG,
          COE_TEST_DIGITAAL);
  }

  // Onderhoudslogboek als JSON, nieuwste eerst (voor de website).
  std::string ond_json() {
    esphome::LockGuard g(mutex_);
    std::string j = "{\"max\":";
    char b[96];
    std::snprintf(b, sizeof(b), "%u,\"regels\":[", OND_MAX);
    j += b;
    for (uint8_t n = 0; n < ond_.aantal && n < OND_MAX; n++) {
      const OndRegel &r = ond_.r[(ond_.volgende + OND_MAX - 1 - n) % OND_MAX];
      std::snprintf(b, sizeof(b), "%s{\"e\":%u,\"s\":%u,\"u\":%u,\"d\":[", n ? "," : "", (unsigned) r.epoch, r.soort,
                    r.uitslag);
      j += b;
      for (int k = 0; k < 4; k++) {
        if (r.druk[k] < 0)
          std::snprintf(b, sizeof(b), "%snull", k ? "," : "");
        else
          std::snprintf(b, sizeof(b), "%s%d.%02d", k ? "," : "", r.druk[k] / 100, r.druk[k] % 100);
        j += b;
      }
      j += "],\"t\":";
      char t[sizeof(r.tekst) + 1];
      std::memcpy(t, r.tekst, sizeof(r.tekst));
      t[sizeof(r.tekst)] = 0;
      json_tekst(j, t);
      j += "}";
    }
    j += "]}";
    return j;
  }

  // Inregelrondes als JSON, nieuwste eerst.
  std::string inr_json() {
    esphome::LockGuard g(mutex_);
    std::string j = "{\"doel\":[";
    char b[64];
    for (int k = 0; k < INR_GROEPEN; k++) {
      std::snprintf(b, sizeof(b), "%s%d.%d", k ? "," : "", inr_.doel[k] / 10, inr_.doel[k] % 10);
      j += b;
    }
    j += "],\"rondes\":[";
    for (uint8_t n = 0; n < inr_.aantal && n < INR_MAX; n++) {
      const InrRonde &r = inr_.r[(inr_.volgende + INR_MAX - 1 - n) % INR_MAX];
      std::snprintf(b, sizeof(b), "%s{\"e\":%u,\"oud\":[", n ? "," : "", (unsigned) r.epoch);
      j += b;
      for (int k = 0; k < INR_GROEPEN; k++) {
        std::snprintf(b, sizeof(b), "%s%u.%u", k ? "," : "", r.oud[k] / 10, r.oud[k] % 10);
        j += b;
      }
      j += "],\"nieuw\":[";
      for (int k = 0; k < INR_GROEPEN; k++) {
        std::snprintf(b, sizeof(b), "%s%u.%u", k ? "," : "", r.nieuw[k] / 10, r.nieuw[k] % 10);
        j += b;
      }
      j += "]}";
    }
    j += "]}";
    return j;
  }

  // ---------------------------------------------------------------- bediening
  void ack() {
    bool iets = false;
    for (auto &m : meldingen_)
      if (m.actief && !m.ack) {
        m.ack = true;
        iets = true;
        log('s', "Bevestigd: %s", m.naam);
      }
    buzz_uit_();
    if (!iets)
      ESP_LOGI(TAG, "Bevestigen: geen openstaande melding");
  }
  void test_buzzer() {
    test_buzzer_tot_ = millis() + 2000;
    log('y', "Test buzzer (2 s)");
  }
  void test_led() {
    test_led_tot_ = millis() + 4000;
    log('y', "Test led (4 s)");
  }
  void log_wissen() {
    {
      esphome::LockGuard g(mutex_);
      log_.clear();
      log_kop_ = 0;
    }
    log('y', "Logboek gewist");
  }
  void standaard_herstellen() {
    for (auto &i : inst_) {
      if (std::strncmp(i.key, "dat_", 4) == 0)
        continue;  // onderhoudsdatums horen niet bij de instellingen
      if (i.num != nullptr) {
        auto call = i.num->make_call();
        call.set_value(i.def_num);
        call.perform();
      } else if (i.txt != nullptr) {
        auto call = i.txt->make_call();
        call.set_value(i.def_txt);
        call.perform();
      }
    }
    log('i', "Alle instellingen terug naar standaard");
  }

  // Vanuit de webserver (andere taak): alleen in de wachtrij zetten.
  void wachtrij(const std::string &a, const std::string &b) {
    esphome::LockGuard g(mutex_);
    if (rij_.size() < 16)
      rij_.push_back({a, b});
  }

  std::string melding_tekst() const {
    const Melding *m = hoogste_();
    return m == nullptr ? std::string("Geen") : std::string(m->naam);
  }
  bool melding_actief() const { return hoogste_() != nullptr; }

  // --------------------------------------------------------- elke 100 ms
  void tick(uint32_t epoch) {
    epoch_ = epoch;
    uint32_t nu = millis();
    if (!opgestart_) {
      opgestart_ = true;
      start_ms_ = nu;
      log('y', "Controller opgestart (%s)", versie_);
    }
    ond_laad_();
    inr_laad_();
    ver_laad_();
    laad_laad_();
    verwerk_rij_();
    coe_tick_(nu);
    klus_tick_(nu);
    if (uvr_a(3)) {
      hist_comp_ooit_ = true;
      if (uvr_a(6))
        hist_boil_ooit_ = true;
    }
    bewaak_(nu);
    pinnen_tick_(nu);
    knop_tick_(nu);
    stuur_buzzer_(nu);
    stuur_led_(nu);
    if (nu - status_ms_ >= 2000) {
      status_ms_ = nu;
      bouw_status_(nu);
    }
  }

  // --------------------------------------------------------- elke 5 minuten
  void sample() {
    esphome::LockGuard g(mutex_);
    hist_kop_ = (hist_kop_ + 1) % HIST_N;
    if (hist_aantal_ < HIST_N)
      hist_aantal_++;
    for (auto &r : hist_)
      r[hist_kop_] = HIST_LEEG;
    if (p1_bereikbaar())
      hist_[R_P1][hist_kop_] = static_cast<int16_t>(std::lround(std::fmax(-32000.0f, std::fmin(32000.0f, p1_w_))));
    if (uvr_vers_(millis())) {
      for (uint8_t k = 0; k < 6; k++)
        if (!std::isnan(uvr_s_[k]))
          hist_[R_S1 + k][hist_kop_] = static_cast<int16_t>(std::lround(uvr_s_[k] * 10.0f));  // tienden
      // C8: aan als de compressor (of het boilerladen) ergens in de 5 min liep
      hist_[R_COMP][hist_kop_] = hist_comp_ooit_ || ((coe_in_dig_ >> 11) & 1);
      hist_[R_BOIL][hist_kop_] = hist_boil_ooit_ || (((coe_in_dig_ >> 11) & 1) && ((coe_in_dig_ >> 14) & 1));
    }
    hist_comp_ooit_ = hist_boil_ooit_ = false;
    // C10: per groep de kamer, het doel en de klep (bij geen stelmotoren: wat hij zou doen)
    uint8_t kl = 0;
    for (int i = 0; i < 6; i++) {
      const Kamer &k = kamer_[i];
      kh_t_[i][hist_kop_] = kh_d_[i][hist_kop_] = HIST_LEEG;
      if (kamers_vers_(millis()) && k.stand != 0) {
        if (!std::isnan(k.t))
          kh_t_[i][hist_kop_] = static_cast<int16_t>(std::lround(k.t * 10.0f));
        float ed = kamer_doel_(i);
        if (!std::isnan(ed))
          kh_d_[i][hist_kop_] = static_cast<int16_t>(std::lround(ed * 10.0f));
      }
      if (soort_vorig_ > 0 ? groep_open_[i] : zou_open_[i])
        kl |= 1u << i;
    }
    kh_k_[hist_kop_] = kl;
    hist_epoch_ = epoch_;
  }

  // ------------------------------------------- voor de webserver (andere taak)
  std::string status_json() {
    esphome::LockGuard g(mutex_);
    return status_;
  }

  std::string log_json() {
    esphome::LockGuard g(mutex_);
    std::string j;
    j.reserve(log_.size() * 110 + 64);
    char b[48];
    std::snprintf(b, sizeof(b), "{\"up\":%u,\"regels\":[", (unsigned) (millis() / 1000));
    j += b;
    size_t n = log_.size();
    for (size_t k = 0; k < n; k++) {
      // nieuwste eerst
      size_t idx = (log_kop_ + n - 1 - k) % n;
      const LogRegel &r = log_[idx];
      std::snprintf(b, sizeof(b), "%s{\"e\":%u,\"u\":%u,\"s\":\"%c\",\"t\":", k ? "," : "", (unsigned) r.epoch,
                    (unsigned) r.up_s, r.soort);
      j += b;
      json_tekst(j, r.tekst);
      j += '}';
    }
    j += "]}";
    return j;
  }

  std::string runs_json() {
    float grens = num("grens_aanvoer", 41);
    esphome::LockGuard g(mutex_);
    std::string j;
    j.reserve(runs_.size() * 64 + 64);
    char b[96];
    std::snprintf(b, sizeof(b), "{\"grens\":%.1f,\"tijd\":%u,\"bezig\":%s,\"runs\":[", grens, (unsigned) epoch_,
                  run_bezig_ ? "true" : "false");
    j += b;
    size_t n = runs_.size();
    auto w = [](char *q, size_t m, int16_t v) {
      if (v == INT16_MIN)
        std::snprintf(q, m, "null");
      else
        std::snprintf(q, m, "%.1f", v / 10.0f);
    };
    for (size_t k = 0; k < n; k++) {
      const RunRegel &r = runs_[(run_kop_ + n - 1 - k) % n];  // nieuwste eerst
      char a[12], c[12], d[12];
      w(a, sizeof(a), r.s4max);
      w(c, sizeof(c), r.s3eind);
      w(d, sizeof(d), r.s4eind);
      std::snprintf(b, sizeof(b), "%s{\"e\":%u,\"d\":%u,\"m\":%s,\"r\":%s,\"a\":%s,\"s\":%u}", k ? "," : "",
                    (unsigned) r.epoch, (unsigned) r.duur_s, a, c, d, r.soort);
      j += b;
    }
    j += "]}";
    return j;
  }

  std::string historie_json() {
    esphome::LockGuard g(mutex_);
    std::string j;
    j.reserve(4096);
    char b[64];
    std::snprintf(b, sizeof(b), "{\"stap\":%u,\"aantal\":%u,\"laatste\":%u", (unsigned) HIST_STAP_S,
                  (unsigned) hist_aantal_, (unsigned) hist_epoch_);
    j += b;
    for (uint8_t r = 0; r < R_AANTAL; r++) {
      bool heeft = false;
      for (size_t k = 0; k < hist_aantal_ && !heeft; k++)
        heeft = hist_[r][(hist_kop_ + HIST_N - k) % HIST_N] != HIST_LEEG;
      if (!heeft)
        continue;
      j += ",\"";
      j += REEKS_NAAM[r];
      j += "\":[";
      // oudste eerst
      for (size_t k = 0; k < hist_aantal_; k++) {
        size_t idx = (hist_kop_ + HIST_N - (hist_aantal_ - 1 - k)) % HIST_N;
        int16_t v = hist_[r][idx];
        if (k)
          j += ',';
        if (v == HIST_LEEG) {
          j += "null";
        } else {
          std::snprintf(b, sizeof(b), "%d", v);
          j += b;
        }
      }
      j += ']';
    }
    j += '}';
    return j;
  }

 protected:
  struct Opdracht {
    std::string a, b;
  };

  bool cmi_weg_() const { return millis() - cmi_ok_ms_ > 180000; }
  // Tijd sinds t, in ms. Een tijdstempel die net na 'nu' is gezet (millis()
  // loopt door tijdens een ronde) telt als 0 en niet als 49 dagen.
  static uint32_t sinds_(uint32_t nu, uint32_t t) { return static_cast<int32_t>(nu - t) > 0 ? nu - t : 0; }
  bool gemeten_vers_(uint32_t nu) const { return gemeten_ooit_ && nu - gemeten_ms_ < GEMETEN_VERS_MS; }
  bool uvr_vers_(uint32_t nu) const { return uvr_ana_ooit_ && nu - uvr_ana_ms_ < COE_IN_OUD_MS; }
  bool ras_vers_(uint32_t nu) const { return ras_ooit_ && sinds_(nu, ras_ms_) < COE_IN_OUD_MS; }
  static const char *ras_naam_(int v) {
    switch (v) {
      case 0: return "Auto";
      case 1: return "Normaal";
      case 2: return "Verlaagd";
      case 3: return "Standby";
      default: return "Onbekend";
    }
  }

  // Compressorruns volgen. Valt de CoE weg tijdens een run, dan telt die run niet.
  void run_volg_(uint32_t nu, bool live, bool comp) {
    auto t10 = [](float v) { return std::isnan(v) ? INT16_MIN : static_cast<int16_t>(std::lround(v * 10.0f)); };
    if (comp && !comp_aan_) {
      starts_ms_[starts_kop_ % 8] = nu;  // C10: starts per uur
      starts_kop_++;
      run_bezig_ = true;
      run_epoch_ = epoch_;
      run_s4max_ = NAN;
      run_boiler_ = false;
    }
    if (run_bezig_ && comp) {
      float s4 = uvr_s_[3];
      if (!std::isnan(s4) && (std::isnan(run_s4max_) || s4 > run_s4max_))
        run_s4max_ = s4;
      if ((coe_in_dig_ >> 14) & 1)  // A6 = 3-wegklep naar de boiler
        run_boiler_ = true;
      run_s3_ = uvr_s_[2];
      run_s4_ = uvr_s_[3];
    }
    if (run_bezig_ && !comp) {
      run_bezig_ = false;
      if (!live)
        return;
      float grens = num("grens_aanvoer", 41);
      RunRegel r{};
      r.epoch = run_epoch_;
      r.duur_s = (nu - comp_start_ms_) / 1000;
      r.s4max = t10(run_s4max_);
      r.s3eind = t10(run_s3_);
      r.s4eind = t10(run_s4_);
      r.soort = run_boiler_ ? 2 : (!std::isnan(run_s4max_) && run_s4max_ >= grens - 0.5f) ? 1 : 0;
      ESP_LOGI(TAG, "Run: %u s, S4 max %.1f, S3 %.1f, %s", (unsigned) r.duur_s, run_s4max_, run_s3_,
               r.soort == 2 ? "boiler" : r.soort == 1 ? "stop op de grens" : "stop voor de grens");
      esphome::LockGuard g(mutex_);
      if (runs_.size() < RUN_MAX) {
        runs_.push_back(r);
      } else {
        runs_[run_kop_] = r;
        run_kop_ = (run_kop_ + 1) % RUN_MAX;
      }
    }
  }

  // Doorstroming: na 20 minuten draaien het verschil over bron en afgifte
  // vergelijken met de grens. 15 minuten erboven = onderhoudstaak.
  void doorstroming_(uint32_t nu) {
    bool live = uvr_vers_(nu);
    bool comp = live && ((coe_in_dig_ >> 11) & 1);  // A3 = CoE-uitgang 12
    if (comp && !comp_aan_)
      comp_start_ms_ = nu;
    run_volg_(nu, live, comp);
    comp_aan_ = comp;
    bool lang = comp && nu - comp_start_ms_ >= DOOR_INLOOP_MS && !klus_bezig();
    meet_ = lang;
    auto bewaak = [&](bool pomp, float a, float b, float grens, float &dt, uint32_t &boven, bool &taak, float &taak_dt,
                      const char *wat) {
      if (!lang || !pomp || std::isnan(a) || std::isnan(b) || std::isnan(grens)) {
        boven = 0;
        return;
      }
      dt = std::fabs(a - b);
      if (dt <= grens) {
        boven = 0;
        return;
      }
      if (boven == 0)
        boven = nu;
      if (!taak && nu - boven >= DOOR_BOVEN_MS) {
        taak = true;
        taak_dt = dt;
        log('o', "Onderhoudstaak: %s, verschil %.1f K (grens %.1f K)", wat, dt, grens);
      }
    };
    bewaak((coe_in_dig_ >> 9) & 1, uvr_s_[1], uvr_s_[0], num("dt_bron_max", 8), dt_bron_, f1_boven_ms_, taak_f1_, taak_dt_f1_,
           "doorstroming bron te laag, filter 1 schoonmaken");
    bewaak((coe_in_dig_ >> 10) & 1, uvr_s_[3], uvr_s_[2], num("dt_afg_max", 9), dt_afg_, f2_boven_ms_, taak_f2_, taak_dt_f2_,
           "doorstroming afgifte te laag, filter 2 schoonmaken");
    zet_melding_(M_F1, taak_f1_);
    zet_melding_(M_F2, taak_f2_);
  }

  Melding *zoek_(uint8_t code) {
    for (auto &m : meldingen_)
      if (m.code == code)
        return &m;
    return nullptr;
  }
  const Melding *hoogste_() const {
    // Laagste code eerst: storingen van de warmtepomp gaan voor.
    for (auto &m : meldingen_)
      if (m.actief)
        return &m;
    return nullptr;
  }

  void zet_melding_(uint8_t code, bool actief) {
    Melding *m = zoek_(code);
    if (m == nullptr || m->actief == actief)
      return;
    m->actief = actief;
    if (actief) {
      m->ack = false;
      m->sinds_ms = millis();
      m->buzz_ooit = false;
      log('s', "Melding %u: %s", m->code, m->naam);
    } else {
      log('s', "Opgelost: %s", m->naam);
    }
  }

  void bewaak_(uint32_t nu) {
    // Home Assistant
    bool ha = esphome::api::global_api_server != nullptr && esphome::api::global_api_server->is_connected();
    if (ha != ha_vorig_) {
      ha_vorig_ = ha;
      if (ha) {
        if (ha_ooit_)
          log('v', "Home Assistant weer verbonden (%u min weg)", (unsigned) ((nu - ha_weg_ms_) / 60000));
        else
          log('v', "Home Assistant verbonden");
        ha_ooit_ = true;
      } else {
        ha_weg_ms_ = nu;
        log('v', "Home Assistant niet meer verbonden");
      }
    }
    if (!ha && !ha_ooit_)
      ha_weg_ms_ = start_ms_;
    float wacht_ha = num("wacht_ha", 5) * 60000.0f;
    zet_melding_(M_HA, !ha && sinds_(nu, ha_weg_ms_) > wacht_ha);
    ha_ = ha;

    // C.M.I.: via zijn webpagina. Vanaf C5 via de CoE-status die de C.M.I. terugstuurt.
    bool cmi_ingesteld = geldig_ip(txt("ip_cmi"));
    float wacht_cmi = num("wacht_cmi", 10) * 60000.0f;
    if (cmi_gemeld_ok_ && !cmi_bereikbaar())
      cmi_gemeld_ok_ = false;
    uint32_t cmi_sinds = cmi_ooit_ ? cmi_ok_ms_ : start_ms_;
    // Pas melden als er ook echt een poging via de webpagina is mislukt
    // sinds het laatste contact (of als de wifi weg is: dan kan de ESP het
    // niet proberen).
    auto *wf = esphome::wifi::global_wifi_component;
    bool wifi_weg = wf == nullptr || !wf->is_connected();
    bool poging_mislukt = cmi_fout_ooit_ && static_cast<int32_t>(cmi_fout_ms_ - cmi_sinds) > 0;
    zet_melding_(M_CMI, cmi_ingesteld && sinds_(nu, cmi_sinds) > wacht_cmi && (poging_mislukt || wifi_weg));

    // P1-meter
    bool p1_ingesteld = geldig_ip(txt("ip_p1"));
    uint32_t p1_sinds = p1_ooit_ ? p1_ok_ms_ : start_ms_;
    zet_melding_(M_P1, p1_ingesteld && sinds_(nu, p1_sinds) > 120000);
  }

  // Buzzer: 1 minuut, elk uur herhalen zolang de melding niet is bevestigd.
  // Ritme per soort: storing warmtepomp = lang (1 s aan, 1 s uit),
  // C.M.I. = 3 korte piepjes, Home Assistant = 2 korte piepjes.
  void stuur_buzzer_(uint32_t nu) {
    bool aan = false;
    if ((int32_t) (test_buzzer_tot_ - nu) > 0) {
      aan = true;
    } else {
      Melding *m = nullptr;
      for (auto &x : meldingen_)
        if (x.actief && !x.ack && x.buzz && !klus_bezig()) {
          m = &x;
          break;
        }
      if (m != nullptr) {
        if (!m->buzz_ooit || nu - m->buzz_start_ms >= 3600000UL) {
          m->buzz_ooit = true;
          m->buzz_start_ms = nu;
        }
        uint32_t t = nu - m->buzz_start_ms;
        if (t < 60000) {
          if (m->code <= 9) {
            aan = (t % 2000) < 1000;
          } else {
            uint32_t p = t % 2000;
            int piepjes = m->code == M_CMI ? 3 : 2;
            for (int k = 0; k < piepjes; k++)
              if (p >= (uint32_t) k * 250 && p < (uint32_t) k * 250 + 120)
                aan = true;
          }
        }
      }
    }
    // C9: 's nachts stil (niet bij de test)
    if (aan && (int32_t) (test_buzzer_tot_ - nu) <= 0 && buzzer_stil_())
      aan = false;
    if (aan != buzz_aan_) {
      buzz_aan_ = aan;
      if (buzzer_ != nullptr)
        buzzer_->set_state(aan);
      else if (pin_actief_[0] > 0)
        gpio_niveau_(pin_actief_[0], aan);
    }
  }
  void buzz_uit_() {
    test_buzzer_tot_ = millis();
    buzz_aan_ = false;
    if (buzzer_ != nullptr)
      buzzer_->turn_off();
    else if (pin_actief_[0] > 0)
      gpio_niveau_(pin_actief_[0], false);
  }

  // Led: korte flits elke 3 s = alles goed. Bij een melding knippert hij de code in
  // 4 bits, hoogste bit eerst: kort (0,2 s) = 0, lang (0,8 s) = 1, daarna 2,5 s pauze.
  void stuur_led_(uint32_t nu) {
    bool aan;
    // C9b: kleur voor een RGB-led (ESP32-S3): groen = goed, oranje =
    // onderhoudstaak, rood = storing, blauw = Home Assistant of C.M.I. weg.
    uint32_t kleur;
    if ((int32_t) (test_led_tot_ - nu) > 0) {
      aan = (nu / 150) % 2;
      kleur = 0xFFFFFF;
    } else {
      const Melding *m = hoogste_();
      if (m == nullptr) {
        // Heartbeat: elke 3 s even kort aan. Zo zie je dat de ESP leeft.
        aan = (nu % 3000) < 100;
        led_code_ = 0;
        kleur = 0x00FF00;
      } else if (m->code >= M_F1) {
        // Onderhoudstaak of kamermelding (14-18): dubbele heartbeat, net iets anders dan normaal.
        uint32_t t = nu % 3000;
        aan = t < 100 || (t >= 250 && t < 350);
        led_code_ = 0;
        kleur = 0xFF8000;
      } else {
        if (m->code != led_code_) {
          led_code_ = m->code;
          led_start_ms_ = nu;
        }
        aan = led_patroon_(m->code, nu - led_start_ms_);
        kleur = (m->code == M_HA || m->code == M_CMI) ? 0x0040FF : 0xFF0000;
      }
    }
    led_rgb_ = aan ? kleur : 0;
    if (aan != led_aan_) {
      led_aan_ = aan;
      if (led_ != nullptr)
        led_->set_state(aan);
      if (led2_ != nullptr)
        led2_->set_state(aan);
      if (led_ == nullptr && led2_ == nullptr && pin_actief_[1] > 0)
        gpio_niveau_(pin_actief_[1], aan);
    }
  }
  // ----------------------------------------------------------- C9b: pinnen
  // Mag een pin-instelling naar waarde p? Veilig voor die rol en niet al in
  // gebruik bij een andere rol.
  bool pin_wissel_mag_(const char *key, int p) {
    int r = -1;
    for (int k = 0; k < PIN_ROLLEN; k++)
      if (std::strcmp(key, PIN_KEY[k]) == 0)
        r = k;
    if (r < 0)
      return true;
    if (!pin_mag_(r, p)) {
      log('i', "Pin GPIO%d kan niet voor %s: geen veilige pin op deze chip", p, PIN_ROL[r]);
      return false;
    }
    if (p != 0)
      for (int k = 0; k < PIN_ROLLEN; k++)
        if (k != r && pin_gewenst_(k) == p) {
          log('i', "Pin GPIO%d kan niet voor %s: al in gebruik voor %s", p, PIN_ROL[r], PIN_ROL[k]);
          return false;
        }
    return true;
  }
  int pin_gewenst_(int r) const {
    int p = (int) std::lround(num(PIN_KEY[r], PIN_STANDAARD[r]));
    return pin_mag_(r, p) ? p : 0;
  }
  bool relais_laag_() const { return num("relais_laag", 0) >= 0.5f; }
  // Het niveau dat een rol nu op zijn pin hoort te zetten.
  bool pin_niveau_(int r) const {
    if (r == 0)
      return buzz_aan_;
    if (r == 1)
      return led_aan_;
    return grp_stroom_[r - 3] != relais_laag_();
  }
  void pinnen_tick_(uint32_t nu) {
    if (pin_ooit_ && nu - pin_ms_ < 500)
      return;
    pin_ms_ = nu;
    bool laag = relais_laag_();
    bool eerste = !pin_ooit_;
    pin_ooit_ = true;
    for (int r = 0; r < PIN_ROLLEN; r++) {
      // Met een ESPHome-uitgang (host-test of oude YAML) doet de controller niets
      if ((r == 0 && buzzer_ != nullptr) || (r == 1 && (led_ != nullptr || led2_ != nullptr)) ||
          (r >= 3 && grp_out_[r - 3] != nullptr))
        continue;
      int p = pin_gewenst_(r);
      if (p == pin_actief_[r])
        continue;
      int oud = pin_actief_[r];
      bool nog_gebruikt = false;
      for (int k = 0; k < PIN_ROLLEN; k++)
        if (k != r && pin_actief_[k] == oud)
          nog_gebruikt = true;
      if (oud > 0 && !nog_gebruikt)
        gpio_ingang_(oud, false);
      pin_actief_[r] = p;
      if (p > 0) {
        if (r == 2)
          gpio_ingang_(p, true);
        else
          gpio_uitgang_(p, pin_niveau_(r));
      }
      if (!eerste) {
        char a[16] = "geen", n[16] = "geen";
        if (oud > 0)
          std::snprintf(a, sizeof(a), "GPIO%d", oud);
        if (p > 0)
          std::snprintf(n, sizeof(n), "GPIO%d", p);
        log('i', "Pin %s: %s -> %s", PIN_ROL[r], a, n);
      }
    }
    if (eerste) {
      log('i', "Pinnen: buzzer %d, led %d, knop %d, groepen %d %d %d %d %d %d%s", pin_actief_[0], pin_actief_[1],
          pin_actief_[2], pin_actief_[3], pin_actief_[4], pin_actief_[5], pin_actief_[6], pin_actief_[7],
          pin_actief_[8], laag ? ", relais laag" : "");
    } else if (laag != pin_laag_vorig_) {
      log('i', "Relaisbord: aan bij %s", laag ? "laag" : "hoog");
    }
    // Relaisbord gewisseld: niveaus van de groepen opnieuw zetten
    if (laag != pin_laag_vorig_ || eerste)
      for (int i = 0; i < 6; i++)
        if (grp_out_[i] == nullptr && pin_actief_[3 + i] > 0)
          gpio_niveau_(pin_actief_[3 + i], pin_niveau_(3 + i));
    pin_laag_vorig_ = laag;
  }
  // Knop (C9b): ingang met pulldown, ingedrukt = hoog, 50 ms ontdenderen.
  void knop_tick_(uint32_t nu) {
    int p = pin_actief_[2];
    if (p <= 0)
      return;
    bool l = gpio_lees_(p);
    if (l != knop_ruw_) {
      knop_ruw_ = l;
      knop_ms_ = nu;
      return;
    }
    if (l != knop_stabiel_ && nu - knop_ms_ >= 50) {
      knop_stabiel_ = l;
      if (l)
        ack();
    }
  }
  static bool led_patroon_(uint8_t code, uint32_t t) {
    // 4 bits x (aan + 400 ms uit), dan pauze
    uint32_t duur[4];
    uint32_t totaal = 0;
    for (int k = 0; k < 4; k++) {
      bool bit = (code >> (3 - k)) & 1;
      duur[k] = bit ? 800 : 200;
      totaal += duur[k] + 400;
    }
    totaal += 2500;
    uint32_t p = t % totaal;
    for (int k = 0; k < 4; k++) {
      if (p < duur[k])
        return true;
      p -= duur[k];
      if (p < 400)
        return false;
      p -= 400;
    }
    return false;
  }

  void verwerk_rij_() {
    std::vector<Opdracht> rij;
    {
      esphome::LockGuard g(mutex_);
      rij.swap(rij_);
    }
    for (auto &o : rij) {
      if (o.a == "actie") {
        voer_uit_(o.b);
      } else {
        zet_(o.a, o.b);
      }
    }
  }

  void voer_uit_(const std::string &a) {
    if (a == "ack")
      ack();
    else if (a == "test_buzzer")
      test_buzzer();
    else if (a == "test_led")
      test_led();
    else if (a == "log_wissen")
      log_wissen();
    else if (a == "standaard")
      standaard_herstellen();
    else if (a == "boiler_een")
      boiler_een();
    else if (a == "adm_check")
      ;  // alleen de controle op de sleutel
    else if (a.rfind("coe_test", 0) == 0) {
      // "coe_test" of "coe_test:12.3"
      float w = NAN;
      size_t p = a.find(':');
      if (p != std::string::npos) {
        std::string t = a.substr(p + 1);
        for (auto &c : t)
          if (c == ',')
            c = '.';
        char *eind = nullptr;
        float v = std::strtof(t.c_str(), &eind);
        if (eind != t.c_str() && !std::isnan(v) && !std::isinf(v))
          w = v;
      }
      coe_test(w);
    }
    else if (a == "coe_stop")
      coe_test_stop();
    else if (a.rfind("klus_", 0) == 0 || a.rfind("ond_gedaan", 0) == 0 || a.rfind("druk_log", 0) == 0)
      klus_actie_(a);
    else if (a.rfind("inregel", 0) == 0)
      inr_actie_(a);
    else if (a == "herstart") {
      log('y', "Herstart via de website");
      esphome::App.safe_reboot();
    }
  }

  void zet_(const std::string &key, const std::string &waarde) {
    for (auto &i : inst_) {
      if (key != i.key)
        continue;
      if (i.num != nullptr) {
        char *eind = nullptr;
        float v = std::strtof(waarde.c_str(), &eind);
        if (eind == waarde.c_str() || std::isnan(v))
          return;
        if (std::strncmp(i.key, "pin_", 4) == 0 && !pin_wissel_mag_(i.key, (int) std::lround(v)))
          return;
        float lo = i.num->traits.get_min_value(), hi = i.num->traits.get_max_value();
        float st = i.num->traits.get_step();
        if (st > 0)
          v = std::round(v / st) * st;
        v = std::fmax(lo, std::fmin(hi, v));
        float oud = i.num->state;
        auto call = i.num->make_call();
        call.set_value(v);
        call.perform();
        log('i', "Instelling %s: %g -> %g", i.key, oud, v);
      } else if (i.txt != nullptr) {
        if (std::strncmp(i.key, "ip_", 3) == 0 && !waarde.empty() && !geldig_ip(waarde)) {
          log('i', "Ongeldig IP-adres voor %s: %.30s", i.key, waarde.c_str());
          return;
        }
        std::string oud = i.txt->state;
        auto call = i.txt->make_call();
        call.set_value(waarde);
        call.perform();
        log('i', "Instelling %s: %.30s -> %.30s", i.key, oud.c_str(), waarde.c_str());
      }
      return;
    }
  }

  // ------------------------------------------------------------ onderhoud
  // Datums als dagnummer sinds 1-1-1970 (UTC), 0 = nooit.
  uint32_t vandaag_() const { return epoch_ > 1700000000u ? epoch_ / 86400u : 0; }
  void zet_stil_(const char *key, float v) {
    for (auto &i : inst_)
      if (i.num != nullptr && std::strcmp(i.key, key) == 0) {
        auto call = i.num->make_call();
        call.set_value(v);
        call.perform();
      }
  }
  // C5f: verwarmen toegestaan bewaren ("WPV1"). Eerste keer zonder opgeslagen
  // stand: toegestaan, zoals HA hem normaal heeft staan.
  struct VerStand {
    uint16_t versie;
    uint8_t aan;
  };
  void ver_laad_() {
    if (ver_geladen_)
      return;
    ver_geladen_ = true;
    ver_pref_ = esphome::global_preferences->make_preference<VerStand>(0x57505631UL);  // "WPV1"
    VerStand t{};
    if (ver_pref_.load(&t) && t.versie == 1) {
      vr_verwarmen_ = t.aan != 0;
      log('r', "Verwarmen toegestaan na herstart: %s (bewaard)", vr_verwarmen_ ? "ja" : "nee");
    }
  }
  void ver_bewaar_() {
    VerStand t{1, (uint8_t) (vr_verwarmen_ ? 1 : 0)};
    ver_pref_.save(&t);
    esphome::global_preferences->sync();
  }
  void inr_laad_() {
    if (inr_geladen_)
      return;
    inr_geladen_ = true;
    inr_pref_ = esphome::global_preferences->make_preference<InrLog>(0x57504931UL);  // "WPI1"
    InrLog t{};
    bool ok = inr_pref_.load(&t) && t.versie == 1 && t.aantal <= INR_MAX && t.volgende < INR_MAX;
    esphome::LockGuard g(mutex_);
    if (ok) {
      inr_ = t;
    } else {
      std::memset(&inr_, 0, sizeof(inr_));
      inr_.versie = 1;
      static const int16_t STD[INR_GROEPEN] = {180, 180, 190, 190, 200, 200};
      std::memcpy(inr_.doel, STD, sizeof(STD));
    }
  }
  // Leest "a,b,c,d,e,f" (getallen) in v; true als er precies n geldige zijn.
  static bool inr_lees_(const std::string &t, int *v, int n, int lo, int hi) {
    int k = 0;
    const char *q = t.c_str();
    while (*q && k < n) {
      char *eind = nullptr;
      long x = std::strtol(q, &eind, 10);
      if (eind == q || x < lo || x > hi)
        return false;
      v[k++] = static_cast<int>(x);
      q = eind;
      if (*q == ',')
        q++;
      else
        break;
    }
    return k == n && *q == 0;
  }
  void inr_bewaar_() {
    inr_pref_.save(&inr_);
    esphome::global_preferences->sync();
  }
  // "inregel:<epoch>;<6 x oud>;<6 x nieuw>", "inregel_doel:<6 x doel>", "inregel_wis"
  void inr_actie_(const std::string &a) {
    inr_laad_();
    if (a == "inregel_wis") {
      {
        esphome::LockGuard g(mutex_);
        inr_.aantal = 0;
        inr_.volgende = 0;
      }
      inr_bewaar_();
      log('y', "Inregelrondes gewist");
      return;
    }
    size_t p = a.find(':');
    if (p == std::string::npos)
      return;
    std::string cmd = a.substr(0, p), arg = a.substr(p + 1);
    if (cmd == "inregel_doel") {
      int d[INR_GROEPEN];
      if (!inr_lees_(arg, d, INR_GROEPEN, 100, 260))
        return;
      {
        esphome::LockGuard g(mutex_);
        for (int k = 0; k < INR_GROEPEN; k++)
          inr_.doel[k] = static_cast<int16_t>(d[k]);
      }
      inr_bewaar_();
      log('y', "Doeltemperaturen inregelen opgeslagen");
      return;
    }
    if (cmd != "inregel")
      return;
    size_t p1 = arg.find(';'), p2 = p1 == std::string::npos ? p1 : arg.find(';', p1 + 1);
    if (p2 == std::string::npos)
      return;
    char *eind = nullptr;
    unsigned long e = std::strtoul(arg.substr(0, p1).c_str(), &eind, 10);
    int oud[INR_GROEPEN], nieuw[INR_GROEPEN];
    if (e < 1600000000UL || !inr_lees_(arg.substr(p1 + 1, p2 - p1 - 1), oud, INR_GROEPEN, 0, 250) ||
        !inr_lees_(arg.substr(p2 + 1), nieuw, INR_GROEPEN, 0, 250))
      return;
    {
      esphome::LockGuard g(mutex_);
      InrRonde &r = inr_.r[inr_.volgende];
      r.epoch = static_cast<uint32_t>(e);
      for (int k = 0; k < INR_GROEPEN; k++) {
        r.oud[k] = static_cast<uint8_t>(oud[k]);
        r.nieuw[k] = static_cast<uint8_t>(nieuw[k]);
      }
      inr_.volgende = (inr_.volgende + 1) % INR_MAX;
      if (inr_.aantal < INR_MAX)
        inr_.aantal++;
    }
    inr_bewaar_();
    log('y', "Inregelronde opgeslagen");
  }
  void ond_laad_() {
    if (ond_geladen_)
      return;
    ond_geladen_ = true;
    ond_pref_ = esphome::global_preferences->make_preference<OndLog>(0x57504F31UL);  // "WPO1"
    OndLog *t = new OndLog();
    bool ok = ond_pref_.load(t) && t->versie == 1 && t->aantal <= OND_MAX && t->volgende < OND_MAX;
    {
      esphome::LockGuard g(mutex_);
      if (ok) {
        ond_ = *t;
      } else {
        std::memset(&ond_, 0, sizeof(ond_));
        ond_.versie = 1;
      }
    }
    delete t;
  }
  // druk = 4 waarden in bar (NAN = niet ingevuld), of nullptr.
  void ond_voeg_(uint8_t soort, uint8_t uitslag, const float *druk, const char *tekst) {
    ond_laad_();
    {
      esphome::LockGuard g(mutex_);
      OndRegel &r = ond_.r[ond_.volgende];
      std::memset(&r, 0, sizeof(r));
      r.epoch = epoch_ > 1700000000u ? epoch_ : 0;
      r.soort = soort;
      r.uitslag = uitslag;
      for (int k = 0; k < 4; k++)
        r.druk[k] = (druk == nullptr || std::isnan(druk[k])) ? -1 : static_cast<int16_t>(std::lround(druk[k] * 100.0f));
      if (tekst != nullptr) {
        size_t n = std::strlen(tekst);
        if (n > sizeof(r.tekst) - 1) {
          n = sizeof(r.tekst) - 1;
          // niet midden in een UTF-8-teken afbreken
          while (n > 0 && (static_cast<unsigned char>(tekst[n]) & 0xC0) == 0x80)
            n--;
        }
        std::memcpy(r.tekst, tekst, n);
      }
      ond_.volgende = (ond_.volgende + 1) % OND_MAX;
      if (ond_.aantal < OND_MAX)
        ond_.aantal++;
    }
    ond_pref_.save(&ond_);
    esphome::global_preferences->sync();
  }
  // Legt de uitslag van een filterklus vast.
  void ond_klus_(uint8_t uitslag, const char *tekst) {
    float d[4] = {NAN, NAN, NAN, NAN};
    d[klus_ == 1 ? 0 : 2] = klus_druk_;
    ond_voeg_(klus_, uitslag, d, tekst);
  }
  static void komma_(char *q) {
    for (; *q; q++)
      if (*q == '.')
        *q = ',';
  }
  static const char *klus_naam_(uint8_t k) { return k == 1 ? "Filter 1 (bron)" : "Filter 2 (afgifte)"; }
  void klus_actie_(const std::string &a) {
    uint32_t nu = millis();
    size_t p = a.find(':');
    std::string arg = p == std::string::npos ? "" : a.substr(p + 1);
    std::string cmd = a.substr(0, p);
    if (cmd == "ond_gedaan") {
      uint32_t d = vandaag_();
      if (d == 0) {
        log('o', "Onderhoud niet vastgelegd: de klok is nog niet gelijkgezet");
        return;
      }
      zet_stil_("dat_ond", d);
      // opmerking: stuurtekens eruit
      for (auto &c : arg)
        if (static_cast<unsigned char>(c) < 0x20)
          c = ' ';
      if (arg.size() > 49) {
        size_t n = 49;
        while (n > 0 && (static_cast<unsigned char>(arg[n]) & 0xC0) == 0x80)
          n--;
        arg.resize(n);
      }
      ond_voeg_(4, 0, nullptr, arg.c_str());
      if (arg.empty())
        log('o', "Onderhoud gedaan, vastgelegd op vandaag");
      else
        log('o', "Onderhoud gedaan: %s", arg.c_str());
    } else if (cmd == "druk_log") {
      // "druk_log:bron;warmtepomp;afgifte;boiler", leeg = niet afgelezen
      static const char *const NAAM[4] = {"bron", "warmtepomp", "afgifte", "boiler"};
      static const char *const REF[4] = {"ref_bron", "ref_wp", "ref_afgifte", "ref_boiler"};
      float d[4] = {NAN, NAN, NAN, NAN};
      int k = 0, aantal = 0;
      size_t van = 0;
      while (k < 4 && van <= arg.size()) {
        size_t tot = arg.find(';', van);
        if (tot == std::string::npos)
          tot = arg.size();
        std::string w = arg.substr(van, tot - van);
        for (auto &c : w)
          if (c == ',')
            c = '.';
        char *eind = nullptr;
        float v = std::strtof(w.c_str(), &eind);
        if (eind != w.c_str() && !std::isnan(v) && v >= 0 && v <= 6) {
          d[k] = v;
          aantal++;
        }
        k++;
        van = tot + 1;
      }
      if (aantal == 0)
        return;
      float marge = num("druk_marge", 0.3f);
      bool laag = false;
      for (k = 0; k < 4; k++) {
        if (std::isnan(d[k]))
          continue;
        float ref = num(REF[k], 1.8f);
        char ds[10], rs[10];
        std::snprintf(ds, sizeof(ds), "%.1f", d[k]);
        std::snprintf(rs, sizeof(rs), "%.1f", ref);
        komma_(ds);
        komma_(rs);
        bool l = d[k] < ref - marge;
        laag = laag || l;
        log('o', "Druk %s %s bar%s (referentie %s)", NAAM[k], ds, l ? ", te laag" : "", rs);
      }
      ond_voeg_(3, laag ? 2 : 1, d, "");
    } else if (cmd == "klus_start") {
      int k = std::atoi(arg.c_str());
      if (k < 1 || k > 2 || klus_bezig())
        return;
      klus_ = k;
      klus_fase_ = 1;
      klus_stap_ = 0;
      klus_ms_ = nu;
      klus_druk_ = NAN;
      klus_afgebroken_ = false;
      klus_uitslag_[0] = 0;
      log('o', "Klus gestart: %s schoonmaken. Buzzer stil tot de klus klaar is", klus_naam_(k));
    } else if (cmd == "klus_stap") {
      int st = std::atoi(arg.c_str());
      if (klus_fase_ == 1 && st >= 0 && st <= 9)
        klus_stap_ = st;
    } else if (cmd == "klus_klaar") {
      if (klus_fase_ != 1)
        return;
      for (auto &c : arg)
        if (c == ',')
          c = '.';
      char *eind = nullptr;
      float d = std::strtof(arg.c_str(), &eind);
      if (eind == arg.c_str() || std::isnan(d) || d < 0 || d > 6)
        return;
      klus_druk_ = d;
      float ref = num(klus_ == 1 ? "ref_bron" : "ref_afgifte", 1.6f), marge = num("druk_marge", 0.3f);
      char ds[8], rs[8];
      std::snprintf(ds, sizeof(ds), "%.1f", d);
      std::snprintf(rs, sizeof(rs), "%.1f", ref);
      for (char *q : {ds, rs})
        for (; *q; q++)
          if (*q == '.')
            *q = ',';
      if (d < ref - marge)
        log('o', "Druk %s bar, te laag (referentie %s bar): laten bijvullen", ds, rs);
      else
        log('o', "Druk %s bar (referentie %s bar)", ds, rs);
      klus_fase_ = 2;
      klus_controle_ms_ = nu;
      klus_vrij_ms_ = merk_(nu);
      log('o', "Kranen open, filter dicht, pomp aan. Controle loopt 15 minuten");
    } else if (cmd == "klus_annuleer") {
      if (klus_fase_ == 1)
        klus_vrij_ms_ = merk_(nu);
      if (klus_fase_ == 1) {
        klus_afgebroken_ = true;
        log('o', "Klus afgebroken: controleer of de kranen open staan en het filter dicht is");
        ond_klus_(3, "");
      } else if (klus_fase_ == 2) {
        log('o', "Controle na de klus afgebroken");
        ond_klus_(3, "Controle gestopt");
      }
      klus_fase_ = 0;
    } else if (cmd == "klus_sluit") {
      if (klus_fase_ == 3)
        klus_fase_ = 0;
      klus_afgebroken_ = false;
    }
  }
  // C8: signalen voor de klus. Tijdens de stappen (fase 1) gaat eerst de
  // compressor uit en 2 min later de pomp. Na de klus gaat de pomp meteen weer
  // aan en mag de compressor 1 min later. Duurt een klus te lang, dan breekt
  // de controller hem af (instelling klus_max_min).
  void klus_sein_(uint32_t nu) {
    bool bezig = klus_fase_ == 1;
    if (bezig && nu - klus_ms_ >= num("klus_max_min", 120) * 60000.0f) {
      log('o', "Klus duurde langer dan %.0f min: afgebroken, de warmtepomp mag weer", num("klus_max_min", 120));
      klus_afgebroken_ = true;
      ond_klus_(3, "Te lang");
      klus_fase_ = 0;
      klus_vrij_ms_ = merk_(nu);
      bezig = false;
    }
    bool pomp = bezig && nu - klus_ms_ >= KLUS_POMP_NA_MS;
    bool comp = bezig || (klus_vrij_ms_ != 0 && nu - klus_vrij_ms_ < KLUS_COMP_NA_MS);
    if (!comp)
      klus_vrij_ms_ = 0;
    if (comp != sein_comp_)
      log('o', comp ? "Klus: compressor uit (D7)" : "Klus: compressor mag weer (D7)");
    if (pomp != sein_pomp_)
      log('o', pomp ? "Klus: %s uit" : "Klus: %s weer aan", klus_ == 1 ? "bronpomp A1 (D8)" : "cv-pomp A2 (D9)");
    sein_comp_ = comp;
    sein_pomp_ = pomp;
  }

  void klus_tick_(uint32_t nu) {
    // Onderhoud te laat?
    uint32_t d = static_cast<uint32_t>(num("dat_ond", 0)), v = vandaag_();
    float mnd = num("ond_interval", 12);
    zet_melding_(M_OND, d > 0 && v > 0 && v > d + static_cast<uint32_t>(mnd * 30.44f));
    if (klus_fase_ != 2)
      return;
    // Controle: geen storing van de UVR tijdens 15 minuten.
    for (auto &m : meldingen_)
      if (m.code <= 9 && m.actief) {
        std::snprintf(klus_uitslag_, sizeof(klus_uitslag_), "Niet geslaagd: storing %u (%s)", m.code, m.naam);
        klus_ok_ = false;
        klus_fase_ = 3;
        log('o', "%s. Kranen, filter en ontluchting nakijken", klus_uitslag_);
        ond_klus_(2, m.naam);
        return;
      }
    if (nu - klus_controle_ms_ < 15UL * 60UL * 1000UL)
      return;
    klus_ok_ = true;
    klus_fase_ = 3;
    if (coe_in_vers_(nu))
      std::snprintf(klus_uitslag_, sizeof(klus_uitslag_), "Geslaagd: 15 minuten zonder storing");
    else
      std::snprintf(klus_uitslag_, sizeof(klus_uitslag_), "Klaar, maar zonder storingsstatus van de UVR: controleer zelf");
    if (vandaag_() > 0)
      zet_stil_(klus_ == 1 ? "dat_f1" : "dat_f2", vandaag_());
    if (klus_ == 1 && taak_f1_)
      log('o', "Onderhoudstaak filter 1 afgerond");
    if (klus_ == 2 && taak_f2_)
      log('o', "Onderhoudstaak filter 2 afgerond");
    if (klus_ == 1)
      taak_f1_ = false;
    if (klus_ == 2)
      taak_f2_ = false;
    log('o', "%s: %s", klus_naam_(klus_), klus_uitslag_);
    ond_klus_(coe_in_vers_(nu) ? 1 : 4, "");
  }

  // ------------------------------------------------------------- CoE versturen
  int coe_node_() const {
    float n = num("coe_node", 0);
    return std::isnan(n) ? 0 : static_cast<int>(std::lround(n));
  }
  bool coe_open_() {
    if (coe_sock_ >= 0)
      return true;
    coe_sock_ = lwip_socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (coe_sock_ < 0)
      return false;
    // Op poort 5441 binden: zo komt ook wat de C.M.I. terugstuurt binnen.
    struct sockaddr_in sa;
    std::memset(&sa, 0, sizeof(sa));
    sa.sin_family = AF_INET;
    uint8_t *pp = reinterpret_cast<uint8_t *>(&sa.sin_port);
    pp[0] = COE_LUISTER_POORT >> 8;
    pp[1] = COE_LUISTER_POORT & 0xff;
    if (lwip_bind(coe_sock_, reinterpret_cast<struct sockaddr *>(&sa), sizeof(sa)) != 0)
      log('v', "CoE: poort %d niet vrij (fout %d), ontvangen lukt niet", COE_LUISTER_POORT, errno);
    return true;
  }
  bool coe_stuur_(const uint8_t *p, const uint8_t ip[4], int poort) {
    struct sockaddr_in sa;
    std::memset(&sa, 0, sizeof(sa));
    sa.sin_family = AF_INET;
    uint8_t *pp = reinterpret_cast<uint8_t *>(&sa.sin_port);
    pp[0] = static_cast<uint8_t>(poort >> 8);
    pp[1] = static_cast<uint8_t>(poort & 0xff);
    std::memcpy(&sa.sin_addr, ip, 4);  // a.b.c.d = netwerkvolgorde
    int r = lwip_sendto(coe_sock_, p, 14, MSG_DONTWAIT, reinterpret_cast<struct sockaddr *>(&sa), sizeof(sa));
    if (r != 14) {
      std::snprintf(coe_fout_buf_, sizeof(coe_fout_buf_), "versturen mislukt (fout %d)", errno);
      coe_fout_ms_ = millis();
      return false;
    }
    coe_pakketten_++;
    coe_laatst_ms_ = millis();
    coe_ooit_ = true;
    coe_fout_ms_ = 0;
    return true;
  }
  // Stuurt de blokken die aan de beurt zijn. Geeft terug waarom het niet kan
  // (nullptr = in orde, of niets te versturen).
  const char *coe_verstuur_(uint32_t nu) {
    if (!coe_dig_actief_ && coe_ana_actief_ == 0)
      return nullptr;
    auto *w = esphome::wifi::global_wifi_component;
    if (w == nullptr || !w->is_connected())
      return "geen wifi";
    int node = coe_node_();
    if (node < 1 || node > 62)
      return "nodenummer niet ingesteld";
    uint8_t ip[4];
    if (!lees_ip(txt("ip_cmi"), ip))
      return "geen geldig IP-adres van de C.M.I.";
    float pf = num("coe_poort", 5441);
    int poort = std::isnan(pf) ? 5441 : static_cast<int>(std::lround(pf));
    if (poort < 1 || poort > 65535)
      poort = 5441;
    // Na een mislukte poging 5 s wachten.
    if (coe_fout_ms_ != 0 && nu - coe_fout_ms_ < 5000)
      return coe_fout_buf_;
    if (!coe_open_()) {
      std::snprintf(coe_fout_buf_, sizeof(coe_fout_buf_), "geen socket vrij");
      coe_fout_ms_ = nu;
      return coe_fout_buf_;
    }
    uint8_t p[14];
    if (coe_dig_actief_ && (coe_dig_nieuw_ || nu - coe_dig_ms_ >= COE_HERHAAL_MS)) {
      std::memset(p, 0, sizeof(p));
      p[0] = static_cast<uint8_t>(node);
      p[1] = 0;
      p[2] = coe_dig_ & 0xff;
      p[3] = coe_dig_ >> 8;
      if (!coe_stuur_(p, ip, poort))
        return coe_fout_buf_;
      coe_dig_nieuw_ = false;
      coe_dig_ms_ = nu;
    }
    for (uint8_t blok = 0; blok < 8; blok++) {
      uint8_t m = 1u << blok;
      if (!(coe_ana_actief_ & m))
        continue;
      if (!(coe_ana_nieuw_ & m) && nu - coe_ana_ms_[blok] < COE_HERHAAL_MS)
        continue;
      std::memset(p, 0, sizeof(p));
      p[0] = static_cast<uint8_t>(node);
      p[1] = blok + 1;
      for (uint8_t k = 0; k < 4; k++) {
        uint16_t v = static_cast<uint16_t>(coe_ana_[blok * 4 + k]);
        p[2 + 2 * k] = v & 0xff;
        p[3 + 2 * k] = v >> 8;
        p[10 + k] = coe_eenh_[blok * 4 + k];
      }
      if (!coe_stuur_(p, ip, poort))
        return coe_fout_buf_;
      coe_ana_nieuw_ &= ~m;
      coe_ana_ms_[blok] = nu;
    }
    return nullptr;
  }
  // Pakketten van de C.M.I. lezen (niet-blokkerend).
  void coe_ontvang_(uint32_t nu) {
    auto *w = esphome::wifi::global_wifi_component;
    if (w == nullptr || !w->is_connected() || !coe_open_())
      return;
    uint8_t ip[4];
    bool ip_ok = lees_ip(txt("ip_cmi"), ip);
    for (int k = 0; k < 8; k++) {
      uint8_t p[32];
      struct sockaddr_in van;
      socklen_t len = sizeof(van);
      int n = lwip_recvfrom(coe_sock_, p, sizeof(p), MSG_DONTWAIT, reinterpret_cast<struct sockaddr *>(&van), &len);
      if (n <= 0)
        return;
      if (n != 14 || !ip_ok || std::memcmp(&van.sin_addr, ip, 4) != 0) {
        coe_in_vreemd_++;
        continue;
      }
      coe_in_pakketten_++;
      coe_in_ms_ = nu;
      cmi_ok();  // een pakket van de C.M.I. bewijst dat hij bereikbaar is
      coe_in_node_ = p[0];
      if (p[1] == 0) {
        coe_in_dig_ = (coe_in_dig_ & 0xffff0000u) | p[2] | (p[3] << 8);
        coe_in_dig_ooit_ = true;
        if (!coe_in_ooit_)
          log('v', "CoE: eerste storingsstatus van de C.M.I. ontvangen");
        coe_in_ooit_ = true;
      } else if (p[1] == 9) {
        coe_in_dig_ = (coe_in_dig_ & 0x0000ffffu) | (uint32_t(p[2] | (p[3] << 8)) << 16);
      } else if (p[1] == 1 || p[1] == 2 || p[1] == 3) {
        // Analoge CoE-uitgangen van de C.M.I.: 1-4, 5-8 en 9-12. 1-6 = S1-S6,
        // 7 = stand van de RAS, 8-11 = waarden van de UVR (C8).
        uint8_t blok = p[1] - 1;
        for (int k = 0; k < 4; k++) {
          uint8_t nr = blok * 4 + k;  // 0 = S1
          int16_t ruw = static_cast<int16_t>(p[2 + 2 * k] | (p[3 + 2 * k] << 8));
          if (nr == 6) {
            // Analoog 7: de stand van de RAS, een getal zonder eenheid.
            if (!ras_ooit_ || ruw != ras_)
              log('r', "RAS-stand: %s (waarde %d, eenheid %u)", ras_naam_(ruw), (int) ruw, (unsigned) p[10 + k]);
            ras_ = ruw;
            ras_ooit_ = true;
            ras_ms_ = nu;
          }
          if (nr >= 7 && nr <= 10) {
            // C8: analoog 8-11 = boiler laadt tot, gewenste kamer, gewenste
            // aanvoer, gemeten kamer (zoals de UVR ze gebruikt)
            uvr_x_[nr - 7] = p[10 + k] == COE_EENHEID_C ? ruw / 10.0f : NAN;
            uvr_x_ms_ = nu;
            uvr_x_ooit_ = true;
            continue;
          }
          if (nr >= 6)
            continue;
          uvr_s_[nr] = p[10 + k] == COE_EENHEID_C ? ruw / 10.0f : NAN;
        }
        if (!uvr_ana_ooit_)
          log('v', "CoE: eerste temperaturen van de UVR ontvangen (S1-S6)");
        uvr_ana_ooit_ = true;
        uvr_ana_ms_ = nu;
      }
    }
  }
  bool coe_in_vers_(uint32_t nu) const { return coe_in_dig_ooit_ && nu - coe_in_ms_ < COE_IN_OUD_MS; }

  // ------------------------------------------------- H7: boiler door de ESP
  void puls_(uint32_t nu) { puls_ms_ = merk_(nu); }
  bool hand_tick_() {
    if (!hand_aan_)
      return false;
    if (laad_klaar_) {
      hand_aan_ = false;
      return false;
    }
    return true;
  }
  // Zonneladen: teruglevering (P1) minstens zon_start_kw gedurende zon_start_min,
  // en de boiler (S6) onder zon_onder. Stopt als de zon wegvalt: tijdens het
  // laden telt de ESP het vermogen van het laden (BOILER_LAAD_W) bij de
  // teruglevering op; zakt dat 5 minuten onder zon_stop_kw, dan stopt hij.
  // Hij stopt ook als de laadbeurt klaar is (zie laad_volg_).
  // Tijdstempel als merkteken: 0 betekent "niet gezet", dus nooit 0.
  static uint32_t merk_(uint32_t nu) { return nu != 0 ? nu : 1; }
  // C12: het laadvermogen meten over de hele lading. Vlak voor het laden het
  // gemiddelde van de P1-meter over 2 minuten (de compressor stond toen stil),
  // tijdens het laden het gemiddelde vanaf minuut 5 tot het eind. De compressor
  // loopt tijdens het laden op (ongeveer 2 kW aan het begin, 3,5 kW aan het eind),
  // dus één meting na 5 minuten was te laag. Het verschil telt voor 30 % mee,
  // tussen 1 en 6 kW, en blijft bewaard na een herstart. Niet gemeten: korter
  // dan 15 minuten geladen, de compressor draaide vlak voor het laden (verwarmen),
  // of de controller stopte het zonneladen (dan veranderde de zon onderweg).
  static constexpr uint32_t LAAD_VOOR_MS = 2UL * 60000UL;
  static constexpr uint32_t LAAD_INLOOP_MS = 5UL * 60000UL;
  static constexpr uint32_t LAAD_MIN_MS = 15UL * 60000UL;
  static constexpr size_t LAAD_VOOR_N = 16;  // P1 elke 10 s: 2 minuten past ruim
  struct LaadMonster {
    uint32_t ms;
    float w;
  };
  void meet_laadvermogen_(uint32_t nu, bool p1) {
    bool nieuw = p1 && p1_ok_ms_ != laad_p1_ms_;
    if (nieuw)
      laad_p1_ms_ = p1_ok_ms_;
    if (!boiler_laadt_echt()) {
      if (laadt_sinds_ms_ != 0)
        laad_meting_klaar_(nu);
      if (uvr_a(3))
        laad_comp_ms_ = merk_(nu);  // de compressor draait voor het verwarmen
      if (nieuw) {
        laad_voor_[laad_voor_i_] = {merk_(nu), p1_w_};
        laad_voor_i_ = (laad_voor_i_ + 1) % LAAD_VOOR_N;
      }
      return;
    }
    if (laadt_sinds_ms_ == 0) {
      laadt_sinds_ms_ = merk_(nu);
      float som = 0.0f;
      int n = 0;
      for (auto &m : laad_voor_) {
        if (m.ms != 0 && nu - m.ms <= LAAD_VOOR_MS + 15000UL) {
          som += m.w;
          n++;
        }
        m.ms = 0;
      }
      p1_voor_ = n > 0 ? som / n : NAN;
      laad_voor_ok_ = n >= 3 && (laad_comp_ms_ == 0 || nu - laad_comp_ms_ >= LAAD_VOOR_MS);
      laad_som_ = 0.0f;
      laad_n_ = 0;
      laad_zon_stop_ = false;
    }
    if (nieuw && nu - laadt_sinds_ms_ >= LAAD_INLOOP_MS) {
      laad_som_ += p1_w_;
      laad_n_++;
    }
  }
  void laad_meting_klaar_(uint32_t nu) {
    uint32_t duur = nu - laadt_sinds_ms_;
    laadt_sinds_ms_ = 0;
    if (duur < LAAD_MIN_MS || laad_n_ < 10)
      return;  // te kort om te meten
    if (laad_zon_stop_) {
      log('b', "Laadvermogen niet gemeten: de controller stopte het zonneladen");
      return;
    }
    if (!laad_voor_ok_ || std::isnan(p1_voor_)) {
      log('b', "Laadvermogen niet gemeten: de compressor draaide vlak voor het laden");
      return;
    }
    float d = laad_som_ / laad_n_ - p1_voor_;
    if (d < 1000.0f || d > 6000.0f) {
      log('b', "Laadvermogen niet gemeten: het verschil (%.1f kW) past niet", d / 1000.0f);
      return;
    }
    laad_w_ = 0.7f * laad_w_ + 0.3f * d;
    log('b', "Laadvermogen gemeten over %u min: %.1f kW, gemiddeld nu %.1f kW", (unsigned) (duur / 60000UL),
        d / 1000.0f, laad_w_ / 1000.0f);
    laad_bewaar_();
  }
  // C12: het gemeten laadvermogen bewaren ("WPL1").
  struct LaadStand {
    uint16_t versie;
    float w;
  };
  void laad_laad_() {
    if (laad_geladen_)
      return;
    laad_geladen_ = true;
    laad_pref_ = esphome::global_preferences->make_preference<LaadStand>(0x57504C31UL);  // "WPL1"
    LaadStand t{};
    if (laad_pref_.load(&t) && t.versie == 1 && t.w >= 1000.0f && t.w <= 6000.0f) {
      laad_w_ = t.w;
      log('b', "Laadvermogen na herstart: %.1f kW (bewaard)", laad_w_ / 1000.0f);
    }
  }
  void laad_bewaar_() {
    LaadStand t{1, laad_w_};
    laad_pref_.save(&t);
    esphome::global_preferences->sync();
  }
  bool zon_tick_(uint32_t nu) {
    bool p1 = p1_bereikbaar() && !std::isnan(p1_w_);
    meet_laadvermogen_(nu, p1);
    float s6 = uvr_s(6);
    float terug = p1 ? -p1_w_ : 0.0f;  // teruglevering positief
    if (!zon_aan_) {
      // Na een onderbreking door bewolking laadt hij door tot de boiler vol is
      // (51,5 °C), ook boven zon_onder; de UVR start dan via Eenmalig laden.
      if (zon_onderbroken_ && (s6 >= BOILER_VOL || klok_min_ < zon_onderbroken_min_))
        zon_onderbroken_ = false;  // vol, of een nieuwe dag
      float onder = zon_onderbroken_ ? BOILER_VOL : num("zon_onder", 48.0f);
      bool genoeg = boiler_regie_nu_ && p1 && terug >= num("zon_start_kw", 2.5f) * 1000.0f && s6 < onder &&
                    !laad_klaar_blok_(nu);
      if (!genoeg) {
        zon_sinds_ms_ = 0;
        return false;
      }
      if (zon_sinds_ms_ == 0)
        zon_sinds_ms_ = merk_(nu);
      if (nu - zon_sinds_ms_ < num("zon_start_min", 10) * 60000.0f)
        return false;
      zon_aan_ = true;
      zon_laag_ms_ = 0;
      zon_start_ms_ = merk_(nu);
      buf_hoog_ms_ = 0;
      laad_start_(nu);
      if (zon_onderbroken_) {
        puls_(nu);  // de UVR start boven 48 °C alleen via Eenmalig laden
        log('b', "Zonneladen: doorladen, %.1f kW teruglevering, boiler %.1f °C", terug / 1000.0f, s6);
      } else {
        log('b', "Zonneladen: %.1f kW teruglevering, boiler %.1f °C", terug / 1000.0f, s6);
      }
      zon_onderbroken_ = false;
      return true;
    }
    // loopt
    if (!boiler_regie_nu_ || laad_klaar_) {
      zon_aan_ = false;
      zon_sinds_ms_ = 0;
      if (!boiler_regie_nu_)
        log('b', "Zonneladen gestopt: de controller kent de boiler of de klok niet meer");
      return false;
    }
    bool laadt = uvr_a(3) && uvr_a(6);
    float zon = terug + (laadt ? laad_w_ : 0.0f);
    // C11: boiler als buffer. Zakt het overschot te ver onder de startgrens (de
    // wasmachine gaat aan, of de zon zakt), dan stopt hij; pas na de minimale
    // looptijd (compressor). Is er daarna weer genoeg zon, dan laadt hij door tot vol.
    float buf_grens = (num("zon_start_kw", 2.5f) - num("buffer_stop_kw", 0.5f)) * 1000.0f;
    if (p1 && num("buffer", 1) >= 0.5f && zon < buf_grens) {
      if (buf_hoog_ms_ == 0)
        buf_hoog_ms_ = merk_(nu);
      if (nu - buf_hoog_ms_ >= num("buffer_stop_min", 5) * 60000.0f &&
          nu - zon_start_ms_ >= num("buffer_min_loop", 20) * 60000.0f) {
        zon_aan_ = false;
        zon_sinds_ms_ = 0;
        buf_hoog_ms_ = 0;
        if (laad_gezien_ && uvr_s(6) < BOILER_VOL) {
          zon_onderbroken_ = true;
          zon_onderbroken_min_ = klok_min_;
        }
        laad_zon_stop_ = laadt_sinds_ms_ != 0;
        log('b', "Zonneladen gestopt: overschot %.1f kW, onder %.1f kW (boiler als buffer)", zon / 1000.0f,
            buf_grens / 1000.0f);
        return false;
      }
    } else {
      buf_hoog_ms_ = 0;
    }
    if (!p1 || zon < num("zon_stop_kw", 1.0f) * 1000.0f) {
      if (zon_laag_ms_ == 0)
        zon_laag_ms_ = merk_(nu);
      if (nu - zon_laag_ms_ >= 5UL * 60000UL) {
        zon_aan_ = false;
        zon_sinds_ms_ = 0;
        if (laad_gezien_ && uvr_s(6) < BOILER_VOL) {
          zon_onderbroken_ = true;
          zon_onderbroken_min_ = klok_min_;
        }
        laad_zon_stop_ = laadt_sinds_ms_ != 0;
        log('b', "Zonneladen gestopt: te weinig zon (ongeveer %.1f kW)", std::fmax(0.0f, zon) / 1000.0f);
        return false;
      }
    } else {
      zon_laag_ms_ = 0;
    }
    return true;
  }
  // Avondcheck en nachtladen. Op avond_tijd kijkt de ESP naar de boiler: onder
  // avond_grens, dan laadt hij in het venster nacht_van tot nacht_tot. Start de
  // ESP tussen de check en het eind van het venster, dan kijkt hij meteen.
  static bool in_venster_(int m, int van, int tot) {
    return van <= tot ? (m >= van && m < tot) : (m >= van || m < tot);
  }
  static int uur_min_(float uur) {
    int m = (int) std::lround(uur * 60.0f);
    return ((m % 1440) + 1440) % 1440;
  }
  bool nacht_tick_(uint32_t nu) {
    if (klok_min_ < 0)
      return false;
    int avond = uur_min_(num("avond_tijd", 17.0f));
    int van = uur_min_(num("nacht_van", 2.0f)), tot = uur_min_(num("nacht_tot", 3.0f));
    if (in_venster_(klok_min_, avond, tot)) {
      // Is de boiler (nog) onbekend, bijvoorbeeld net na een herstart, dan
      // wacht de check tot hij bekend is, maar niet langer dan het nachtvenster.
      float s6 = uvr_s(6), grens = num("avond_grens", 45.0f);
      if (!avond_gekeken_ && (!std::isnan(s6) || in_venster_(klok_min_, van, tot))) {
        avond_gekeken_ = true;
        nacht_nodig_ = std::isnan(s6) || s6 < grens;
        avond_s6_ = s6;
        if (std::isnan(s6))
          log('b', "Avondcheck: boiler onbekend, vannacht laden (%02d:%02d-%02d:%02d)", van / 60, van % 60, tot / 60,
              tot % 60);
        else
          log('b', "Avondcheck: boiler %.1f °C, grens %.0f °C: vannacht %s", s6, grens,
              nacht_nodig_ ? "laden" : "niet laden");
      }
    } else if (avond_gekeken_) {
      avond_gekeken_ = false;
      nacht_nodig_ = false;
    }
    bool venster = in_venster_(klok_min_, van, tot);
    if (!venster) {
      if (nacht_aan_) {
        nacht_aan_ = false;
        log('b', "Nachtladen: venster voorbij");
      }
      nacht_klaar_ = false;
      return false;
    }
    if (!nacht_nodig_ || nacht_klaar_ || !boiler_regie_nu_)
      return nacht_aan_ = false;
    if (!nacht_aan_) {
      nacht_aan_ = true;
      laad_start_(nu);
      log('b', "Nachtladen: start");
    }
    if (laad_klaar_) {
      nacht_aan_ = false;
      nacht_klaar_ = true;
      return false;
    }
    return true;
  }
  // Volgt een laadbeurt die de ESP zelf vroeg: is hij klaar (compressor en
  // 3-wegklep A6 waren aan en zijn weer uit), of kwam hij er na 15 minuten niet
  // (de UVR vindt de boiler warm genoeg), dan stopt het verzoek. Na zo'n stop
  // wacht zonneladen een uur.
  void laad_start_(uint32_t nu) {
    laad_ms_ = nu;
    laad_gezien_ = false;
    laad_klaar_ = false;
  }
  bool laad_klaar_blok_(uint32_t nu) const { return laad_klaar_ms_ != 0 && nu - laad_klaar_ms_ < 60UL * 60000UL; }
  void laad_volg_(uint32_t nu, bool wil) {
    if (!wil || laad_klaar_ || (!zon_aan_ && !nacht_aan_ && !hand_aan_))
      return;
    bool laadt = uvr_a(3) && uvr_a(6);
    if (laadt) {
      laad_gezien_ = true;
    } else if (laad_gezien_) {
      laad_klaar_ = true;
      laad_klaar_ms_ = merk_(nu);
      log('b', "Boiler geladen: %.1f °C", uvr_s(6));
    } else if (nu - laad_ms_ >= 15UL * 60000UL) {
      laad_klaar_ = true;
      laad_klaar_ms_ = merk_(nu);
      log('b', "Boiler laden niet nodig: de UVR startte niet (boiler %.1f °C)", uvr_s(6));
    }
  }

  // ------------------------------------------------------------- C9 verdeler
  static constexpr uint32_t OEFEN_MS = 10UL * 60000UL;
  bool buzzer_stil_() const {
    if (klok_min_ < 0)
      return false;
    int van = uur_min_(num("stil_van", 0)), tot = uur_min_(num("stil_tot", 0));
    return van != tot && in_venster_(klok_min_, van, tot);
  }
  static const char *verd_reden_(char r) {
    switch (r) {
      case 'h': return "Home Assistant";
      case 'a': return "altijd open";
      case 'm': return "minimaal open";
      case 'o': return "testrun";
      case 't': return "wacht op de minimale tijd";
      case 's': return "start";
      case 'k': return "kamer vraagt warmte";
      case 'w': return "kamer warm genoeg";
      case 'u': return "kamer uit";
      case 'b': return "bodemtemperatuur";
      case 'v': return "vocht te hoog";
      case 'x': return "kamersensor weg";
      case 'p': return "te veel starts";
      case 'd': return "dauwpunt";
      default: return "";
    }
  }
  void zet_groep_stroom_(int i, bool stroom) {
    if (grp_gezet_[i] && grp_stroom_[i] == stroom)
      return;
    grp_gezet_[i] = true;
    grp_stroom_[i] = stroom;
    if (grp_out_[i] != nullptr)
      grp_out_[i]->set_state(stroom);
    else if (pin_actief_[3 + i] > 0)
      gpio_niveau_(pin_actief_[3 + i], stroom != relais_laag_());
  }
  void oefen_tick_(uint32_t nu) {
    if (oefen_groep_ >= 0) {
      if (nu - oefen_ms_ >= OEFEN_MS) {
        oefen_ms_ = nu;
        if (++oefen_groep_ >= 6) {
          oefen_groep_ = -1;
          log('r', "Verdeler: testrun klaar");
        }
      }
      return;
    }
    // testrun_dagen: bit 0 = maandag ... bit 6 = zondag
    long dagen = std::lround(num("testrun_dagen", 1));
    if (dagen <= 0 || weekdag_ < 1 || weekdag_ > 7 || !((dagen >> (weekdag_ - 1)) & 1) || klok_min_ < 0)
      return;
    if (klok_min_ != uur_min_(num("testrun_uur", 10)))
      return;
    uint32_t d = vandaag_();
    if (d == oefen_dag_gedaan_)
      return;
    oefen_dag_gedaan_ = d;
    oefen_groep_ = 0;
    oefen_ms_ = nu;
    log('r', "Verdeler: testrun begint (elke groep %u min de andere kant op)",
        (unsigned) (OEFEN_MS / 60000UL));
  }
  // C10: naam van de kamer op groep i (uit de integratie, anders de groep)
  const char *kamer_naam_(int i) const {
    return kamer_[i].naam.empty() ? GROEP_NAAM[i] : kamer_[i].naam.c_str();
  }
  bool kamers_vers_(uint32_t nu) const {
    uint32_t weg = (uint32_t) (std::max(1.0f, num("kamer_weg_min", 15)) * 60000.0f);
    return kamers_ooit_ && nu - kamers_ms_ < weg;
  }
  // Het doel dat telt: bij regelen het doel, bij uit de bodem (als die er is)
  float kamer_doel_(int i) const {
    const Kamer &k = kamer_[i];
    if (k.stand == 1 && !std::isnan(k.d))
      return k.d;
    if (k.stand != 0 && !std::isnan(k.bodem))
      return k.bodem;
    return NAN;
  }
  int starts_uur_(uint32_t nu) const {
    int n = 0;
    for (uint32_t k = 0; k < 8 && k < starts_kop_; k++)
      if (nu - starts_ms_[k] < 3600000UL)
        n++;
    return n;
  }
  void zet_kamer_melding_(uint8_t code, const std::string &namen) {
    Melding *m = zoek_(code);
    if (m == nullptr)
      return;
    if (namen.empty()) {
      zet_melding_(code, false);
      return;
    }
    char *buf = meld_k_[code - M_KS];
    const char *basis = code == M_KS ? "Kamersensor weg" : code == M_KV ? "Luchtvochtigheid te hoog" : "Klep reageert niet";
    std::snprintf(buf, sizeof(meld_k_[0]), "%s: %s", basis, namen.c_str());
    m->naam = buf;
    zet_melding_(code, true);
  }
  // Per groep: wat wil de kamer (kam_wil_, kam_r_), wie leidt de UVR, en
  // de meldingen 16-18. Draait elke seconde, ook zonder stelmotoren.
  void kamer_tick_(uint32_t nu, uint32_t dt, int soort) {
    int reg = (int) std::lround(num("regeling", 0));
    bool pk = reg == 1 && kamers_vers_(nu) && d0_;
    if (pk != per_kamer_) {
      per_kamer_ = pk;
      if (pk)
        log('r', "Regeling per kamer actief%s", soort > 0 ? "" : " (geen stelmotoren: alleen tonen)");
      else
        log('r', "Regeling: de woonkamer regelt%s",
            reg == 1 ? (d0_ ? " (geen kamergegevens)" : " (Home Assistant weg)") : "");
    }
    float mo = std::max(0.0f, num("kamer_marge_onder", 0.2f));
    float mb = std::max(0.0f, num("kamer_marge_boven", 0.2f));
    bool koel = d0_ && vr_koelen_ && !vr_verwarmen_;
    float koel_min = num("koel_min", 18.0f);
    uint32_t vocht_ms = (uint32_t) (std::max(1.0f, num("vocht_duur", 30)) * 60000.0f);
    std::string ks, kv, kk;
    auto erbij = [&](std::string &l, int i) {
      if (!l.empty())
        l += ", ";
      l += kamer_naam_(i);
    };
    for (int i = 0; i < 6; i++) {
      Kamer &k = kamer_[i];
      kam_wil_[i] = vr_groep_[i];
      kam_r_[i] = 'h';
      kam_tekort_[i] = NAN;
      if (!pk || k.stand == 0) {
        k.check_aan = k.klep_fout = k.vocht_hoog = k.bodem_aan = false;
        continue;
      }
      if (std::isnan(k.t)) {
        kam_wil_[i] = true;
        kam_r_[i] = 'x';
        k.check_aan = k.klep_fout = false;
        erbij(ks, i);
        continue;
      }
      // vocht: pas na vocht_duur te hoog telt het; 5 % terug is weer goed
      if (!std::isnan(k.vmax) && !std::isnan(k.h)) {
        if (k.h > k.vmax) {
          if (!k.vocht_hoog) {
            k.vocht_hoog = true;
            k.vocht_ms = nu;
          }
        } else if (k.h < k.vmax - 5.0f) {
          k.vocht_hoog = false;
        }
      } else {
        k.vocht_hoog = false;
      }
      bool vocht_open = k.vocht_hoog && nu - k.vocht_ms >= vocht_ms;
      if (vocht_open)
        erbij(kv, i);
      // bodem, met 0,5 graad terug
      if (!std::isnan(k.bodem)) {
        if (k.t < k.bodem)
          k.bodem_aan = true;
        else if (k.t > k.bodem + 0.5f)
          k.bodem_aan = false;
      } else {
        k.bodem_aan = false;
      }
      bool w;
      char r;
      if (k.stand == 2 || std::isnan(k.d)) {
        k.wens = false;
        w = false;
        r = 'u';
      } else if (koel) {
        if (k.t > k.d + mb)
          k.wens = true;
        else if (k.t < k.d - mo)
          k.wens = false;
        w = k.wens;
        r = w ? 'k' : 'w';
      } else {
        if (k.t < k.d - mo)
          k.wens = true;
        else if (k.t > k.d + mb)
          k.wens = false;
        w = k.wens;
        r = w ? 'k' : 'w';
      }
      if (koel) {
        // koelen: niet bij een dauwpunt vlak onder de laagste aanvoer, en niet onder de bodem
        if (w && !std::isnan(k.dp) && k.dp >= koel_min - 2.0f) {
          w = false;
          r = 'd';
        }
        if (w && k.bodem_aan) {
          w = false;
          r = 'b';
        }
      } else {
        if (!w && k.bodem_aan) {
          w = true;
          r = 'b';
        }
        if (!w && vocht_open) {
          w = true;
          r = 'v';
        }
      }
      kam_wil_[i] = w;
      kam_r_[i] = r;
      float ed = kamer_doel_(i);
      if (!std::isnan(ed))
        kam_tekort_[i] = koel ? k.t - ed : ed - k.t;
      // klep reageert niet: 3 uur open op warmtevraag, compressor liep, kamer niet warmer
      bool check = !koel && soort > 0 && groep_open_[i] && r == 'k' && k.t < k.d - 0.5f;
      if (!check) {
        k.check_aan = k.klep_fout = false;
      } else {
        if (!k.check_aan) {
          k.check_aan = true;
          k.check_ms = nu;
          k.check_t0 = k.t;
          k.check_comp = 0;
        }
        if (uvr_a(3))
          k.check_comp += dt;
        if (k.t - k.check_t0 >= 0.3f) {
          k.check_ms = nu;
          k.check_t0 = k.t;
          k.check_comp = 0;
          k.klep_fout = false;
        } else if (nu - k.check_ms >= KLEP_CHECK_MS && k.check_comp >= KLEP_COMP_MS) {
          k.klep_fout = true;
        }
      }
      if (k.klep_fout)
        erbij(kk, i);
    }
    zet_kamer_melding_(M_KS, ks);
    zet_kamer_melding_(M_KV, kv);
    zet_kamer_melding_(M_KK, kk);
    // De kamer met de grootste vraag; een andere kamer neemt pas over bij 0,2 graad meer
    int best = -1;
    for (int i = 0; i < 6; i++)
      if (!std::isnan(kam_tekort_[i]) && (best < 0 || kam_tekort_[i] > kam_tekort_[best]))
        best = i;
    if (leidend_ >= 0 && !std::isnan(kam_tekort_[leidend_]) && best >= 0 &&
        kam_tekort_[best] < kam_tekort_[leidend_] + 0.2f)
      best = leidend_;
    if (!pk)
      best = -1;
    if (best != leidend_ && best >= 0 && soort > 0)
      log('r', "UVR volgt nu kamer %s (%.1f °C, doel %.1f °C)", kamer_naam_(best), kamer_[best].t, kamer_doel_(best));
    leidend_ = best;
    // te veel starts: een extra groep open, na een uur rustig weer een minder
    int maxs = (int) std::lround(num("max_starts", 3));
    int su = starts_uur_(nu);
    if (pk && soort > 0 && maxs > 0) {
      if (su > maxs && extra_open_ < 5 && (extra_ms_ == 0 || nu - extra_ms_ >= 20UL * 60000UL)) {
        extra_open_++;
        extra_ms_ = nu;
        log('r', "Te veel starts (%d in het laatste uur): %d extra groep%s open", su, extra_open_,
            extra_open_ == 1 ? "" : "en");
      } else if (extra_open_ > 0 && su <= maxs && nu - extra_ms_ >= 60UL * 60000UL) {
        extra_open_--;
        extra_ms_ = nu;
        log('r', "Starts weer rustig: %d extra groep%s open", extra_open_, extra_open_ == 1 ? "" : "en");
      }
    } else if (extra_open_ > 0) {
      extra_open_ = 0;
      extra_ms_ = 0;
    }
  }
  // Volgorde om groepen open te zetten: de koudste kamer eerst (grootste
  // tekort), groepen zonder kamergegevens daarna, van groep 6 naar 1.
  void koud_volgorde_(int v[6]) const {
    float key[6];
    for (int i = 0; i < 6; i++) {
      v[i] = i;
      key[i] = (per_kamer_ && !std::isnan(kam_tekort_[i])) ? kam_tekort_[i] : -1000.0f + i;
    }
    for (int a = 0; a < 6; a++)
      for (int b = a + 1; b < 6; b++)
        if (key[v[b]] > key[v[a]])
          std::swap(v[a], v[b]);
  }
  void verdeler_tick_(uint32_t nu) {
    if (verd_ooit_ && nu - verd_ms_ < 1000)
      return;
    uint32_t dt = verd_ooit_ ? nu - verd_ms_ : 0;
    verd_ooit_ = true;
    verd_ms_ = nu;
    int soort = (int) std::lround(num("stel_soort", 0));
    if (soort < 0 || soort > 2)
      soort = 0;
    if (soort != soort_vorig_) {
      if (soort == 0) {
        if (soort_vorig_ > 0)
          log('r', "Verdeler: geen stelmotoren meer, alle uitgangen uit");
      } else {
        log('r', "Verdeler: stelmotoren %s, alle groepen open",
            soort == 1 ? "NO (stroomloos open)" : "NC (stroomloos dicht)");
      }
      soort_vorig_ = soort;
      for (int i = 0; i < 6; i++) {
        groep_open_[i] = zou_open_[i] = true;
        groep_ms_[i] = zou_ms_[i] = nu;
        groep_reden_[i] = soort ? 's' : 0;
        zou_reden_[i] = 's';
      }
      oefen_groep_ = -1;
    }
    kamer_tick_(nu, dt, soort);
    // Zonder stelmotoren rekent hij met een "zou"-stand, alleen om te tonen.
    bool *cur = soort ? groep_open_ : zou_open_;
    uint32_t *cms = soort ? groep_ms_ : zou_ms_;
    bool wil[6];
    char r[6];
    // 1. de wens: per kamer (C10), anders Home Assistant
    for (int i = 0; i < 6; i++) {
      wil[i] = kam_wil_[i];
      r[i] = kam_r_[i];
    }
    // 2. groepen die altijd open blijven (cijfers: 56 = groep 5 en 6)
    for (long a = std::lround(num("stel_altijd", 56)); a > 0; a /= 10) {
      int g = (int) (a % 10);
      if (g >= 1 && g <= 6 && !wil[g - 1]) {
        wil[g - 1] = true;
        r[g - 1] = 'a';
      }
    }
    // 3. testrun: een groep tijdelijk de andere kant op (alleen met stelmotoren)
    if (soort) {
      oefen_tick_(nu);
      if (oefen_groep_ >= 0) {
        wil[oefen_groep_] = !wil[oefen_groep_];
        r[oefen_groep_] = 'o';
      }
    }
    int volg[6];
    koud_volgorde_(volg);
    // 4. minimaal open (geen bypass): per kamer de koudste eerst, anders vanaf groep 6
    int min_open = (int) std::lround(num("stel_min_open", 2));
    min_open = std::max(1, std::min(6, min_open));
    int open = 0;
    for (bool w : wil)
      open += w ? 1 : 0;
    for (int k = 0; k < 6 && open < min_open; k++)
      if (!wil[volg[k]]) {
        wil[volg[k]] = true;
        r[volg[k]] = 'm';
        open++;
      }
    // 5. te veel starts (C10): daarbovenop extra groepen open, de koudste eerst
    for (int n = 0, k = 0; k < 6 && n < extra_open_; k++)
      if (!wil[volg[k]]) {
        wil[volg[k]] = true;
        r[volg[k]] = 'p';
        n++;
      }
    // 6. minimale tijd per stand: dichtzetten wacht, openen mag altijd
    uint32_t min_ms = (uint32_t) (std::max(0.0f, num("stel_min_tijd", 30)) * 60000.0f);
    for (int i = 0; i < 6; i++)
      if (!wil[i] && cur[i] && nu - cms[i] < min_ms) {
        wil[i] = true;
        r[i] = 't';
      }
    // 7. toepassen
    if (soort == 0) {
      for (int i = 0; i < 6; i++) {
        zet_groep_stroom_(i, false);
        if (wil[i] != zou_open_[i]) {
          zou_open_[i] = wil[i];
          zou_ms_[i] = nu;
          if (per_kamer_)
            log('r', "Verdeler: groep %d (%s) zou %s (%s)", i + 1, kamer_naam_(i),
                wil[i] ? "open" : "dicht", verd_reden_(r[i]));
        }
        zou_reden_[i] = r[i];
      }
      return;
    }
    for (int i = 0; i < 6; i++) {
      if (wil[i] != groep_open_[i]) {
        groep_open_[i] = wil[i];
        groep_ms_[i] = nu;
        log('r', "Verdeler: groep %d (%s) %s (%s)", i + 1, kamer_naam_(i), wil[i] ? "open" : "dicht",
            verd_reden_(r[i]));
      }
      groep_reden_[i] = r[i];
      zou_open_[i] = groep_open_[i];
      zou_reden_[i] = r[i];
      // NO: stroom = dicht. NC: stroom = open.
      zet_groep_stroom_(i, soort == 1 ? !groep_open_[i] : groep_open_[i]);
    }
  }

  void coe_tick_(uint32_t nu) {
    coe_ontvang_(nu);
    // Storingen 1-9 = digitale netwerkuitgangen 1-9 van de C.M.I.
    if (coe_in_dig_ooit_)
      for (uint8_t c = 1; c <= 9; c++)
        zet_melding_(c, (coe_in_dig_ >> (c - 1)) & 1);
    doorstroming_(nu);
    // Vaste kanalen naar de UVR (de UVR gebruikt ze na C4 en C7):
    //   D0 = Home Assistant verbonden (blijft aan tijdens de wachttijd)
    //   D1 = verwarmen toegestaan (HA)
    //   D2 = boiler laden nu (HA, met minimale aan- en uittijd)
    //   D3 = de ESP regelt de boiler (H7): zolang dit aan is, laadt de UVR op D2
    //        in plaats van op zijn tijdprogramma. Uit als de ESP de boiler (S6)
    //        of de klok niet kent, of als de schakelaar Boiler regelen uit staat.
    //   D4 = koelvraag (HA; niet tegelijk met verwarmen)
    //   D5 = onderhoudsstand, nog niet in gebruik
    //   D6 = puls Eenmalig laden (H7b), naar functie 28
    //   A1 = gewenste ruimtetemperatuur (HA, binnen ruimte_min en ruimte_max)
    //   A2 = laagste aanvoer bij koelen (koel_min)
    //   A5 = gemeten ruimtetemperatuur (HA), alleen zolang hij vers is
    bool d0 = ha_ || (ha_ooit_ && (nu - ha_weg_ms_) < num("wacht_ha", 5) * 60000.0f);
    d0_ = d0;
    if (!d0 && (vr_boiler_ || vr_koelen_)) {
      vr_boiler_ = vr_koelen_ = false;
      log('r', "Home Assistant weg: boiler en koelen van HA uit; de UVR regelt zelf");
    }
    if (!d0) {
      bool dicht = false;
      for (bool g : vr_groep_)
        dicht = dicht || !g;
      if (dicht) {
        for (bool &g : vr_groep_)
          g = true;
        log('r', "Home Assistant weg: alle groepen van de verdeler open");
      }
    }
    verdeler_tick_(nu);
    if (!d0 && ha_ooit_ && !ha_weg_gemeld_) {
      ha_weg_gemeld_ = true;
      log('r', "HA weg: de UVR regelt zelf; \"verwarmen %s\" blijft bewaard",
          vr_verwarmen_ ? "toegestaan" : "niet toegestaan");
    } else if (d0) {
      ha_weg_gemeld_ = false;
    }
    // Boiler (H7): HA vraagt, of de ESP zelf (zon via de P1-meter, nacht na de
    // avondcheck). Minimaal vat_min_aan aan en vat_min_uit uit.
    boiler_regie_nu_ = boiler_regie_ && klok_min_ >= 0 && !std::isnan(uvr_s(6));
    bool esp_zon = zon_tick_(nu);
    bool esp_nacht = nacht_tick_(nu);
    bool ha_boiler = d0 && vr_boiler_;
    bool esp_hand = hand_tick_();
    bool wil_boiler = ha_boiler || esp_hand || (boiler_regie_nu_ && (esp_zon || esp_nacht));
    boiler_reden_ = esp_hand ? 'm' : ha_boiler ? 'h' : !boiler_regie_nu_ ? 0 : esp_zon ? 'z' : esp_nacht ? 'n' : 0;
    laad_volg_(nu, wil_boiler);
    if (wil_boiler && !boiler_aan_) {
      if (!boiler_ooit_ || nu - boiler_ms_ >= num("vat_min_uit", 10) * 60000.0f) {
        boiler_aan_ = true;
        boiler_ooit_ = true;
        boiler_ms_ = nu;
        boiler_wacht_gemeld_ = false;
        log('b', "Boiler laden: aan");
      } else if (!boiler_wacht_gemeld_) {
        boiler_wacht_gemeld_ = true;
        log('g', "Boiler laden wacht: minimaal %.0f min uit", num("vat_min_uit", 10));
      }
    } else if (!wil_boiler && boiler_aan_) {
      if ((!d0 && !boiler_regie_nu_) || nu - boiler_ms_ >= num("vat_min_aan", 20) * 60000.0f) {
        boiler_aan_ = false;
        boiler_ms_ = nu;
        boiler_wacht_gemeld_ = false;
        log('b', "Boiler laden: uit");
      } else if (!boiler_wacht_gemeld_) {
        boiler_wacht_gemeld_ = true;
        log('g', "Boiler laden loopt door: minimaal %.0f min aan", num("vat_min_aan", 20));
      }
    } else {
      boiler_wacht_gemeld_ = false;
    }
    bool verwarmen = d0 && vr_verwarmen_;
    bool koelen = d0 && vr_koelen_ && !vr_verwarmen_;
    if (d0 && vr_koelen_ && vr_verwarmen_) {
      if (!koel_blok_gemeld_)
        log('g', "Koelvraag genegeerd: verwarmen staat ook aan");
      koel_blok_gemeld_ = true;
    } else {
      koel_blok_gemeld_ = false;
    }
    coe_digitaal(1, d0);
    coe_digitaal(2, verwarmen);
    coe_digitaal(3, boiler_aan_);
    coe_digitaal(4, boiler_regie_nu_);
    coe_digitaal(5, koelen);
    coe_digitaal(6, false);
    // D6 = puls Eenmalig laden (30 s), naar functie 28 van de UVR
    coe_digitaal(7, puls_ms_ != 0 && nu - puls_ms_ < 30000UL);
    // D7-D9 (C8): klus. D7 compressor uit, D8 bronpomp A1 uit, D9 cv-pomp A2 uit
    klus_sein_(nu);
    coe_digitaal(8, sein_comp_);
    coe_digitaal(9, sein_pomp_ && klus_ == 1);
    coe_digitaal(10, sein_pomp_ && klus_ == 2);
    if (puls_ms_ != 0 && nu - puls_ms_ >= 30000UL)
      puls_ms_ = 0;
    float lo = num("ruimte_min", 15.0f), hi = num("ruimte_max", 25.0f);
    bool kamer_uvr = per_kamer_ && soort_vorig_ > 0 && leidend_ >= 0;
    if (kamer_uvr != kamer_uvr_vorig_) {
      kamer_uvr_vorig_ = kamer_uvr;
      if (!kamer_uvr)
        log('r', "UVR volgt weer de woonkamer");
    }
    float gewenst = std::fmax(lo, std::fmin(hi, kamer_uvr ? kamer_doel_(leidend_) : num("ruimte_gewenst", 20.0f)));
    coe_analoog(1, gewenst, COE_EENHEID_C);
    coe_analoog(2, num("koel_min", 18.0f), COE_EENHEID_C);
    if (kamer_uvr) {
      coe_analoog(GEMETEN_ANALOOG, kamer_[leidend_].t, COE_EENHEID_C);
    } else if (gemeten_vers_(nu)) {
      coe_analoog(GEMETEN_ANALOOG, gemeten_, COE_EENHEID_C);
    } else {
      uint8_t m = 1u << ((GEMETEN_ANALOOG - 1) / 4);
      if (coe_ana_actief_ & m)
        log('r', "Gemeten temperatuur van HA al 15 min niet ververst: analoog %u gestopt", GEMETEN_ANALOOG);
      coe_ana_actief_ &= ~m;
      coe_ana_nieuw_ &= ~m;
    }
    const char *r = coe_verstuur_(nu);
    if (r == coe_reden_)
      return;
    // "geen wifi" niet in het logboek: dat zie je al aan de wifi zelf.
    bool was_fout = coe_reden_ != nullptr && std::strcmp(coe_reden_, "geen wifi") != 0;
    if (r != nullptr && std::strcmp(r, "geen wifi") != 0)
      log('v', "CoE: %s", r);
    else if (r == nullptr && was_fout)
      log('v', "CoE: versturen werkt weer");
    coe_reden_ = r;
  }

  void bouw_status_(uint32_t nu) {
    std::string j;
    j.reserve(2048);
    char b[160];
    char ip[esphome::network::IP_ADDRESS_BUFFER_SIZE] = "";
    char ssid[esphome::wifi::SSID_BUFFER_SIZE] = "";
    int rssi = 0;
    bool wifi = false;
    auto *w = esphome::wifi::global_wifi_component;
    if (w != nullptr) {
      wifi = w->is_connected();
      if (wifi) {
        auto ips = w->get_ip_addresses();
        for (auto &a : ips)
          if (a.is_set()) {
            a.str_to(ip);
            break;
          }
        w->wifi_ssid_to(ssid);
        rssi = w->wifi_rssi();
      }
    }
    std::snprintf(b, sizeof(b), "{\"versie\":\"%s\",\"up\":%u,\"tijd\":%u,\"wifi\":%s,\"ip\":\"%s\",\"rssi\":%d,",
                  versie_, (unsigned) (nu / 1000), (unsigned) epoch_, wifi ? "true" : "false", ip, rssi);
    j += b;
    j += "\"ssid\":";
    json_tekst(j, ssid);
    std::snprintf(b, sizeof(b), ",\"ha\":{\"ok\":%s,\"weg_s\":%u}", ha_ ? "true" : "false",
                  ha_ ? 0u : (unsigned) ((nu - ha_weg_ms_) / 1000));
    j += b;
    bool ci = geldig_ip(txt("ip_cmi"));
    std::snprintf(b, sizeof(b), ",\"cmi\":{\"ingesteld\":%s,\"getest\":%s,\"ok\":%s,\"leeftijd_s\":%d,\"via\":\"%s\"}",
                  ci ? "true" : "false", cmi_getest_ ? "true" : "false", cmi_bereikbaar() ? "true" : "false",
                  cmi_ooit_ ? (int) (sinds_(nu, cmi_ok_ms_) / 1000) : -1, cmi_via_coe() ? "coe" : "web");
    j += b;
    // onderhoudsklus
    {
      char dr[12] = "null";
      if (!std::isnan(klus_druk_))
        std::snprintf(dr, sizeof(dr), "%.2f", klus_druk_);
      int rest = klus_fase_ == 2 ? (int) ((15UL * 60UL * 1000UL - (nu - klus_controle_ms_)) / 1000) : -1;
      std::snprintf(b, sizeof(b), ",\"klus\":{\"nr\":%u,\"fase\":%u,\"stap\":%u,\"rest_s\":%d,\"druk\":%s,\"ok\":%s,\"afgebroken\":%s,",
                    klus_, klus_fase_, klus_stap_, rest, dr, klus_ok_ ? "true" : "false", klus_afgebroken_ ? "true" : "false");
      j += b;
      {
        int pomp_over = klus_fase_ == 1 && !sein_pomp_ ? (int) ((KLUS_POMP_NA_MS - (nu - klus_ms_)) / 1000) : 0;
        std::snprintf(b, sizeof(b), "\"sein_comp\":%s,\"sein_pomp\":%s,\"pomp_over_s\":%d,\"looptijd_s\":%d,\"uitslag\":",
                      sein_comp_ ? "true" : "false", sein_pomp_ ? "true" : "false", pomp_over < 0 ? 0 : pomp_over,
                      klus_fase_ == 1 ? (int) ((nu - klus_ms_) / 1000) : 0);
      }
      j += b;
      json_tekst(j, klus_uitslag_);
      j += "}";
    }
    bool pi = geldig_ip(txt("ip_p1"));
    if (p1_bereikbaar())
      std::snprintf(b, sizeof(b), ",\"p1\":{\"ingesteld\":%s,\"getest\":true,\"ok\":true,\"w\":%.0f,\"leeftijd_s\":%u}",
                    pi ? "true" : "false", p1_w_, (unsigned) (sinds_(nu, p1_ok_ms_) / 1000));
    else
      std::snprintf(b, sizeof(b), ",\"p1\":{\"ingesteld\":%s,\"getest\":%s,\"ok\":false,\"w\":null,\"leeftijd_s\":%d}",
                    pi ? "true" : "false", p1_getest_ ? "true" : "false",
                    p1_ooit_ ? (int) (sinds_(nu, p1_ok_ms_) / 1000) : -1);
    j += b;
    // CoE: wat de ESP naar de C.M.I. stuurt
    std::snprintf(b, sizeof(b),
                  ",\"coe\":{\"node\":%d,\"poort\":%d,\"pakketten\":%u,\"leeftijd_s\":%d,\"dig\":%u,\"a1\":%.1f,\"a2\":%.1f,\"reden\":",
                  coe_node_(), (int) std::lround(num("coe_poort", 5441)), (unsigned) coe_pakketten_,
                  coe_ooit_ ? (int) ((nu - coe_laatst_ms_) / 1000) : -1, (unsigned) (coe_dig_ & 0x3f), coe_ana_[0] / 10.0f,
                  coe_ana_[1] / 10.0f);
    j += b;
    if (coe_reden_ != nullptr)
      json_tekst(j, coe_reden_);
    else
      j += "null";
    if (gemeten_vers_(nu))
      std::snprintf(b, sizeof(b), ",\"a5\":%.1f", gemeten_);
    else
      std::snprintf(b, sizeof(b), ",\"a5\":null");
    j += b;
    if (coe_test_ooit_)
      std::snprintf(b, sizeof(b), ",\"test\":{\"w\":%.1f,\"d\":%s,\"a_nr\":%u,\"d_nr\":%u,\"leeftijd_s\":%u}}",
                    coe_test_w_, coe_test_aan_ ? "true" : "false", COE_TEST_ANALOOG, COE_TEST_DIGITAAL,
                    (unsigned) ((nu - coe_test_ms_) / 1000));
    else
      std::snprintf(b, sizeof(b), ",\"test\":{\"w\":%.1f,\"d\":%s,\"a_nr\":%u,\"d_nr\":%u,\"leeftijd_s\":-1}}",
                    coe_test_w_, coe_test_aan_ ? "true" : "false", COE_TEST_ANALOOG, COE_TEST_DIGITAAL);
    j += b;
    // Doorstroming (C4b)
    {
      auto f = [&](float v) {
        if (std::isnan(v))
          j += "null";
        else {
          std::snprintf(b, sizeof(b), "%.1f", v);
          j += b;
        }
      };
      j += ",\"door\":{\"bron\":";
      f(dt_bron_);
      j += ",\"afgifte\":";
      f(dt_afg_);
      j += ",\"taak_bron\":";
      f(taak_dt_f1_);
      j += ",\"taak_afgifte\":";
      f(taak_dt_f2_);
      j += ",\"grens_bron\":";
      f(num("dt_bron_max", 8));
      j += ",\"grens_afgifte\":";
      f(num("dt_afg_max", 9));
      std::snprintf(b, sizeof(b), ",\"meet\":%s,\"f1\":%s,\"f2\":%s}", meet_ ? "true" : "false",
                    taak_f1_ ? "true" : "false", taak_f2_ ? "true" : "false");
      j += b;
    }
    // Bediening door HA (H4)
    std::snprintf(b, sizeof(b),
                  ",\"bed\":{\"verwarmen\":%s,\"boiler\":%s,\"laadt\":%s,\"koelen\":%s,\"vakantie\":%s}",
                  vr_verwarmen_ ? "true" : "false", vr_boiler_ ? "true" : "false", boiler_aan_ ? "true" : "false",
                  vr_koelen_ ? "true" : "false", vakantie_ ? "true" : "false");
    j += b;
    // C9: verdeler
    {
      char v[128];
      std::snprintf(v, sizeof(v), ",\"verd\":{\"soort\":%d,\"oef\":%d,\"g\":[", std::max(0, soort_vorig_),
                    oefen_groep_ >= 0 ? oefen_groep_ + 1 : 0);
      j += v;
      for (int i = 0; i < 6; i++) {
        char r[2] = {groep_reden_[i], 0};
        std::snprintf(v, sizeof(v), "%s{\"o\":%s,\"w\":%s,\"r\":\"%s\",\"s\":%s}", i ? "," : "",
                      groep_open_[i] ? "true" : "false", vr_groep_[i] ? "true" : "false", r,
                      grp_stroom_[i] ? "true" : "false");
        j += v;
      }
      j += "]}";
      // C10: kamers
      {
        char q[200];
        int reg = (int) std::lround(num("regeling", 0));
        std::snprintf(q, sizeof(q),
                      ",\"kam\":{\"reg\":%d,\"pk\":%s,\"uvr\":%s,\"leid\":%d,\"extra\":%d,\"starts\":%d,\"vers\":%d,\"g\":[",
                      reg, per_kamer_ ? "true" : "false", kamer_uvr_vorig_ ? "true" : "false", leidend_ + 1,
                      extra_open_, starts_uur_(nu), kamers_ooit_ ? (int) (sinds_(nu, kamers_ms_) / 1000) : -1);
        j += q;
        auto f = [](char *o, size_t m, float x) {
          if (std::isnan(x))
            std::snprintf(o, m, "null");
          else
            std::snprintf(o, m, "%.1f", x);
        };
        for (int i = 0; i < 6; i++) {
          const Kamer &k = kamer_[i];
          char a[5][12];
          f(a[0], 12, k.t);
          f(a[1], 12, k.h);
          f(a[2], 12, k.dp);
          f(a[3], 12, kamer_doel_(i));
          f(a[4], 12, kam_tekort_[i]);
          char zr[2] = {zou_reden_[i], 0};
          j += i ? ",{\"n\":" : "{\"n\":";
          json_tekst(j, k.naam.c_str());
          std::snprintf(q, sizeof(q),
                        ",\"st\":%u,\"t\":%s,\"h\":%s,\"dp\":%s,\"d\":%s,\"tk\":%s,\"zo\":%s,\"zr\":\"%s\",\"bo\":%s,\"vh\":%s,\"kf\":%s}",
                        (unsigned) k.stand, a[0], a[1], a[2], a[3], a[4], zou_open_[i] ? "true" : "false", zr,
                        k.bodem_aan ? "true" : "false", k.vocht_hoog ? "true" : "false", k.klep_fout ? "true" : "false");
          j += q;
        }
        j += "]}";
      }
      // C9b: pinnen
      std::snprintf(v, sizeof(v), ",\"pins\":{\"chip\":\"%s\",\"laag\":%s,\"knop\":%s,\"actief\":[", CHIP,
                    relais_laag_() ? "true" : "false", knop_stabiel_ ? "true" : "false");
      j += v;
      for (int r = 0; r < PIN_ROLLEN; r++) {
        std::snprintf(v, sizeof(v), "%s%d", r ? "," : "", pin_actief_[r] < 0 ? 0 : pin_actief_[r]);
        j += v;
      }
      j += "],\"mag\":{\"uit\":[";
      for (size_t k = 0; k < sizeof(PIN_UIT); k++) {
        std::snprintf(v, sizeof(v), "%s%u", k ? "," : "", (unsigned) PIN_UIT[k]);
        j += v;
      }
      j += "],\"led\":[";
      bool eerste = true;
      for (uint8_t p : PIN_LED_EXTRA)
        if (p) {
          std::snprintf(v, sizeof(v), "%s%u", eerste ? "" : ",", (unsigned) p);
          j += v;
          eerste = false;
        }
      j += "],\"knop\":[";
      eerste = true;
      for (uint8_t p : PIN_KNOP_EXTRA)
        if (p) {
          std::snprintf(v, sizeof(v), "%s%u", eerste ? "" : ",", (unsigned) p);
          j += v;
          eerste = false;
        }
      std::snprintf(v, sizeof(v), "]},\"rgb\":%u}", (unsigned) led_rgb_);
      j += v;
    }
    // H7: boiler door de ESP
    {
      char r[2] = {boiler_reden_, 0};
      char s6[16];
      if (std::isnan(avond_s6_))
        std::snprintf(s6, sizeof(s6), "null");
      else
        std::snprintf(s6, sizeof(s6), "%.1f", avond_s6_);
      char bb[340];
      std::snprintf(bb, sizeof(bb),
                    ",\"boil\":{\"regie\":%s,\"schakelaar\":%s,\"klok\":%d,\"reden\":\"%s\",\"zon\":%s,\"nacht\":%s,"
                    "\"gekeken\":%s,\"nodig\":%s,\"avond_s6\":%s,\"hand\":%s,\"onderbr\":%s,\"echt\":%s,\"lw\":%.0f}",
                    boiler_regie_nu_ ? "true" : "false", boiler_regie_ ? "true" : "false", klok_min_, r,
                    zon_aan_ ? "true" : "false", nacht_aan_ ? "true" : "false", avond_gekeken_ ? "true" : "false",
                    nacht_nodig_ ? "true" : "false", s6, hand_aan_ ? "true" : "false",
                    zon_onderbroken_ ? "true" : "false", boiler_laadt_echt() ? "true" : "false", laad_w_);
      j += bb;
    }
    // C8: admin en de waarden 8-11 van de UVR
    {
      uint32_t nu2 = millis();
      j += ",\"admin_ingesteld\":";
      j += admin_ingesteld() ? "true" : "false";
      bool vers = uvr_x_ooit_ && nu2 - uvr_x_ms_ < COE_IN_OUD_MS;
      static const char *const K[4] = {"f4", "gk", "ga", "km"};
      j += ",\"uvrx\":{\"vers\":";
      j += vers ? "true" : "false";
      for (int i = 0; i < 4; i++) {
        char t[24];
        if (!vers || std::isnan(uvr_x_[i]))
          std::snprintf(t, sizeof(t), ",\"%s\":null", K[i]);
        else
          std::snprintf(t, sizeof(t), ",\"%s\":%.1f", K[i], uvr_x_[i]);
        j += t;
      }
      j += "}";
    }
    // UVR-gegevens volgen in C5 via CoE.
    if (coe_in_ooit_) {
      std::snprintf(b, sizeof(b), ",\"uvr\":{\"via\":\"coe\",\"vers\":%s,\"leeftijd_s\":%u,\"node\":%u,\"pakketten\":%u,\"storingen\":%u",
                    coe_in_vers_(nu) ? "true" : "false", (unsigned) ((nu - coe_in_ms_) / 1000), coe_in_node_,
                    (unsigned) coe_in_pakketten_, (unsigned) (coe_in_dig_ & 0x1ff));
      j += b;
      if (uvr_vers_(nu)) {
        for (uint8_t k = 0; k < 6; k++) {
          if (std::isnan(uvr_s_[k]))
            std::snprintf(b, sizeof(b), ",\"s%u\":null", k + 1);
          else
            std::snprintf(b, sizeof(b), ",\"s%u\":%.1f", k + 1, uvr_s_[k]);
          j += b;
        }
        for (uint8_t k = 0; k < 6; k++) {
          std::snprintf(b, sizeof(b), ",\"a%u\":%u", k + 1, (unsigned) ((coe_in_dig_ >> (9 + k)) & 1));
          j += b;
        }
      }
      if (ras_vers_(nu)) {
        std::snprintf(b, sizeof(b), ",\"ras\":%d", (int) ras_);
        j += b;
      }
      j += '}';
    } else {
      std::snprintf(b, sizeof(b), ",\"uvr\":null,\"coe_vreemd\":%u", (unsigned) coe_in_vreemd_);
      j += b;
    }
    j += ",\"meldingen\":[";
    bool eerste = true;
    for (auto &m : meldingen_) {
      if (!m.actief)
        continue;
      std::snprintf(b, sizeof(b), "%s{\"c\":%u,\"sinds_s\":%u,\"ack\":%s,\"t\":", eerste ? "" : ",", m.code,
                    (unsigned) ((nu - m.sinds_ms) / 1000), m.ack ? "true" : "false");
      j += b;
      json_tekst(j, m.naam);
      j += '}';
      eerste = false;
    }
    std::snprintf(b, sizeof(b), "],\"buzzer\":%s,\"inst\":{", buzz_aan_ ? "true" : "false");
    j += b;
    eerste = true;
    for (auto &i : inst_) {
      j += eerste ? "\"" : ",\"";
      j += i.key;
      j += "\":";
      if (i.num != nullptr) {
        if (i.num->has_state() && !std::isnan(i.num->state)) {
          std::snprintf(b, sizeof(b), "%g", i.num->state);
          j += b;
        } else {
          j += "null";
        }
      } else {
        json_tekst(j, i.txt->state.c_str());
      }
      eerste = false;
    }
    j += "}}";
    esphome::LockGuard g(mutex_);
    status_.swap(j);
  }

  std::vector<Melding> meldingen_;
  std::vector<Instelling> inst_;
  std::vector<LogRegel> log_;
  size_t log_kop_{0};
  std::vector<Opdracht> rij_;
  int16_t hist_[R_AANTAL][HIST_N];
  bool hist_comp_ooit_{false}, hist_boil_ooit_{false};
  size_t hist_kop_{0};
  size_t hist_aantal_{0};
  uint32_t hist_epoch_{0};
  std::string status_{"{}"};
  esphome::Mutex mutex_;

  esphome::output::BinaryOutput *buzzer_{nullptr}, *led_{nullptr}, *led2_{nullptr};
  const char *versie_{"?"};
  uint32_t epoch_{0};
  bool opgestart_{false};
  uint32_t start_ms_{0};
  uint32_t status_ms_{0};

  bool ha_{false}, ha_vorig_{false}, ha_ooit_{false};
  uint32_t ha_weg_ms_{0};
  bool cmi_ooit_{false}, cmi_getest_{false}, cmi_gemeld_ok_{false};
  uint32_t cmi_ok_ms_{0}, cmi_fout_ms_{0};
  bool cmi_fout_ooit_{false};
  bool p1_ooit_{false}, p1_getest_{false};
  uint32_t p1_ok_ms_{0}, p1_fout_ms_{0}, p1_poging_ms_{0};
  float p1_w_{NAN};

  // CoE
  int coe_sock_{-1};
  uint16_t coe_dig_{0};
  bool coe_dig_actief_{false}, coe_dig_nieuw_{false};
  uint32_t coe_dig_ms_{0};
  int16_t coe_ana_[32]{};
  uint8_t coe_eenh_[32]{};
  uint8_t coe_ana_actief_{0}, coe_ana_nieuw_{0};
  uint32_t coe_ana_ms_[8]{};
  uint32_t coe_pakketten_{0}, coe_laatst_ms_{0}, coe_fout_ms_{0};
  bool coe_ooit_{false};
  const char *coe_reden_{nullptr};
  char coe_fout_buf_[40]{};
  float coe_test_w_{12.3f};
  bool coe_test_aan_{false}, coe_test_ooit_{false};
  uint32_t coe_test_ms_{0};
  uint32_t coe_in_dig_{0}, coe_in_ms_{0}, coe_in_pakketten_{0}, coe_in_vreemd_{0};
  uint8_t coe_in_node_{0};
  // C4b: gegevens van de UVR via de C.M.I. en de doorstroming
  float uvr_s_[6]{NAN, NAN, NAN, NAN, NAN, NAN};
  bool uvr_ana_ooit_{false};
  uint32_t uvr_ana_ms_{0};
  bool comp_aan_{false}, meet_{false};
  // compressorruns
  std::vector<RunRegel> runs_;
  size_t run_kop_{0};
  bool run_bezig_{false}, run_boiler_{false};
  uint32_t run_epoch_{0};
  float run_s4max_{NAN}, run_s3_{NAN}, run_s4_{NAN};
  uint32_t comp_start_ms_{0}, f1_boven_ms_{0}, f2_boven_ms_{0};
  float dt_bron_{NAN}, dt_afg_{NAN};
  bool taak_f1_{false}, taak_f2_{false};
  float taak_dt_f1_{NAN}, taak_dt_f2_{NAN};  // het verschil toen de taak begon
  int16_t ras_{0};
  bool ras_ooit_{false};
  uint32_t ras_ms_{0};
  // H4: bediening door HA
  bool vr_verwarmen_{true}, vr_boiler_{false}, vr_koelen_{false};
  bool ver_geladen_{false}, ha_weg_gemeld_{false};
  esphome::ESPPreferenceObject ver_pref_;
  bool boiler_aan_{false}, boiler_ooit_{false}, boiler_wacht_gemeld_{false}, koel_blok_gemeld_{false};
  // H7
  int klok_min_{-1};
  bool boiler_regie_{true}, boiler_regie_bekend_{false}, boiler_regie_nu_{false};
  char boiler_reden_{0};
  bool zon_aan_{false}, nacht_aan_{false}, nacht_nodig_{false}, nacht_klaar_{false}, avond_gekeken_{false};
  float avond_s6_{NAN};
  uint32_t zon_sinds_ms_{0}, zon_laag_ms_{0};
  bool laad_gezien_{false}, laad_klaar_{false};
  bool hand_aan_{false}, zon_onderbroken_{false};
  int zon_onderbroken_min_{0};
  // C11: boiler als buffer en het gemeten laadvermogen; C12: over de hele lading
  float laad_w_{BOILER_LAAD_W}, p1_voor_{NAN};
  uint32_t zon_start_ms_{0}, buf_hoog_ms_{0}, laadt_sinds_ms_{0};
  LaadMonster laad_voor_[LAAD_VOOR_N]{};
  size_t laad_voor_i_{0};
  uint32_t laad_p1_ms_{0}, laad_comp_ms_{0};
  float laad_som_{0.0f};
  uint32_t laad_n_{0};
  bool laad_voor_ok_{false}, laad_zon_stop_{false}, laad_geladen_{false};
  esphome::ESPPreferenceObject laad_pref_;
  uint32_t puls_ms_{0};
  uint32_t laad_ms_{0}, laad_klaar_ms_{0};
  uint32_t boiler_ms_{0};
  bool vakantie_{false}, vakantie_bekend_{false};
  // C9: verdeler
  esphome::output::BinaryOutput *grp_out_[6]{};
  bool grp_gezet_[6]{}, grp_stroom_[6]{};
  bool vr_groep_[6]{true, true, true, true, true, true};
  bool groep_open_[6]{true, true, true, true, true, true};
  uint32_t groep_ms_[6]{};
  char groep_reden_[6]{};
  int soort_vorig_{-1}, oefen_groep_{-1}, weekdag_{0};
  uint32_t oefen_ms_{0}, oefen_dag_gedaan_{0xFFFFFFFFu}, verd_ms_{0};
  bool verd_ooit_{false};
  // C10: regelen per kamer
  Kamer kamer_[6];
  bool kamers_ooit_{false}, per_kamer_{false}, d0_{false}, kamer_uvr_vorig_{false};
  uint32_t kamers_ms_{0};
  bool kam_wil_[6]{true, true, true, true, true, true};
  char kam_r_[6]{'h', 'h', 'h', 'h', 'h', 'h'};
  float kam_tekort_[6]{NAN, NAN, NAN, NAN, NAN, NAN};
  bool zou_open_[6]{true, true, true, true, true, true};
  uint32_t zou_ms_[6]{};
  char zou_reden_[6]{};
  int leidend_{-1}, extra_open_{0};
  uint32_t extra_ms_{0};
  uint32_t starts_ms_[8]{}, starts_kop_{0};
  char meld_k_[3][72]{};
  int16_t kh_t_[6][HIST_N], kh_d_[6][HIST_N];
  uint8_t kh_k_[HIST_N]{};
  // C9b: pinnen
  int pin_actief_[PIN_ROLLEN]{-1, -1, -1, -1, -1, -1, -1, -1, -1};
  bool pin_ooit_{false}, pin_laag_vorig_{false};
  uint32_t pin_ms_{0};
  bool knop_ruw_{false}, knop_stabiel_{false};
  uint32_t knop_ms_{0};
  uint32_t led_rgb_{0};
  float gemeten_{NAN};
  uint32_t gemeten_ms_{0};
  bool gemeten_ooit_{false};
  // onderhoudslogboek
  OndLog ond_{};
  bool ond_geladen_{false};
  esphome::ESPPreferenceObject ond_pref_;
  // inregelrondes
  InrLog inr_{};
  bool inr_geladen_{false};
  esphome::ESPPreferenceObject inr_pref_;
  // onderhoudsklus: fase 0 = geen, 1 = bezig, 2 = controle, 3 = uitslag
  uint8_t klus_{0}, klus_fase_{0}, klus_stap_{0};
  uint32_t klus_ms_{0}, klus_controle_ms_{0}, klus_vrij_ms_{0};
  bool sein_comp_{false}, sein_pomp_{false};
  // C8: admin
  std::string admin_ww_;
  std::vector<std::string> sleutels_;
  esphome::Mutex sleutel_mutex_;
  uint8_t login_fout_{0};
  uint32_t login_fout_ms_{0};
  float uvr_x_[4]{NAN, NAN, NAN, NAN};
  uint32_t uvr_x_ms_{0};
  bool uvr_x_ooit_{false};
  float klus_druk_{NAN};
  bool klus_ok_{false}, klus_afgebroken_{false};
  char klus_uitslag_[90]{};
  bool coe_in_ooit_{false}, coe_in_dig_ooit_{false};

  uint32_t test_buzzer_tot_{0}, test_led_tot_{0};
  bool buzz_aan_{false}, led_aan_{false};
  uint8_t led_code_{0};
  uint32_t led_start_ms_{0};
};

inline Core core;

// ---------------------------------------------------------------------------
// Webserver-handler. Draait in de taak van de webserver: leest alleen
// kant-en-klare teksten en zet wijzigingen in de wachtrij.
// ---------------------------------------------------------------------------
class WebHandler : public esphome::web_server_idf::AsyncWebHandler {
 public:
  bool canHandle(esphome::web_server_idf::AsyncWebServerRequest *req) const override {
    char buf[esphome::web_server_idf::AsyncWebServerRequest::URL_BUF_SIZE];
    auto url = req->url_to(buf);
    std::string u(url.c_str(), url.size());
    auto m = req->method();
    if (u == "/")
      return m == HTTP_GET && !req->hasArg("esphome");
    if (m == HTTP_GET && (u == "/api/status" || u == "/api/log" || u == "/api/historie" || u == "/api/onderhoud" ||
                           u == "/api/inregel" || u == "/api/runs" || u == "/api/kamerhist"))
      return true;
    if (m == HTTP_POST && (u == "/api/set" || u == "/api/actie" || u == "/api/login" || u == "/api/uitloggen"))
      return true;
    return false;
  }

  void handleRequest(esphome::web_server_idf::AsyncWebServerRequest *req) override {
    char buf[esphome::web_server_idf::AsyncWebServerRequest::URL_BUF_SIZE];
    auto url = req->url_to(buf);
    std::string u(url.c_str(), url.size());
    if (u == "/") {
      auto *res = req->beginResponse(200, "text/html", WP_APP_GZ, sizeof(WP_APP_GZ));
      res->addHeader("Content-Encoding", "gzip");
      res->addHeader("Cache-Control", "no-cache");
      req->send(res);
      return;
    }
    if (u == "/api/status") {
      stuur_json_(req, core.status_json());
      return;
    }
    if (u == "/api/log") {
      stuur_json_(req, core.log_json());
      return;
    }
    if (u == "/api/historie") {
      stuur_json_(req, core.historie_json());
      return;
    }
    if (u == "/api/kamerhist") {
      stuur_json_(req, core.kamer_hist_json(std::atoi(req->arg("g").c_str())));
      return;
    }
    if (u == "/api/onderhoud") {
      stuur_json_(req, core.ond_json());
      return;
    }
    if (u == "/api/runs") {
      stuur_json_(req, core.runs_json());
      return;
    }
    if (u == "/api/inregel") {
      stuur_json_(req, core.inr_json());
      return;
    }
    // POST: alleen vanaf de eigen pagina (die stuurt deze kop mee).
    // Let op: de webserver van ESPHome kent alleen 200, 204, 400, 401, 404, 409
    // en 422; elke andere code gaat als 500 de deur uit.
    if (!req->hasHeader("X-WP")) {
      req->send(400, "text/plain", "Geweigerd");
      return;
    }
    // C8: inloggen als admin. Antwoord {"t":"sleutel"}; de pagina stuurt de
    // sleutel als t= mee bij admin-acties.
    if (u == "/api/login") {
      std::string w = req->arg("w");
      if (!core.admin_ingesteld()) {
        req->send(409, "text/plain", "Geen adminwachtwoord ingesteld (secrets.yaml)");
        return;
      }
      std::string t = w.size() <= 64 ? core.login(w) : "";
      if (t.empty()) {
        req->send(401, "text/plain", "Wachtwoord klopt niet");
        return;
      }
      stuur_json_(req, "{\"t\":\"" + t + "\"}");
      return;
    }
    if (u == "/api/uitloggen") {
      core.uitloggen(req->arg("t"));
      req->send(200, "text/plain", "OK");
      return;
    }
    if (u == "/api/set") {
      if (!core.is_admin(req->arg("t"))) {
        req->send(401, "text/plain", "Alleen voor de admin");
        return;
      }
      std::string k = req->arg("k");
      std::string v = req->arg("v");
      if (k.empty() || k.size() > 32 || v.size() > 64) {
        req->send(400, "text/plain", "Ongeldig");
        return;
      }
      core.wachtrij(k, v);
      req->send(200, "text/plain", "OK");
      return;
    }
    if (u == "/api/actie") {
      std::string a = req->arg("a");
      if (a.empty() || a.size() > 120) {
        req->send(400, "text/plain", "Ongeldig");
        return;
      }
      if (Core::actie_admin(a) && !core.is_admin(req->arg("t"))) {
        req->send(401, "text/plain", "Alleen voor de admin");
        return;
      }
      core.wachtrij("actie", a);
      req->send(200, "text/plain", "OK");
      return;
    }
    req->send(404);
  }

 protected:
  static void stuur_json_(esphome::web_server_idf::AsyncWebServerRequest *req, const std::string &j) {
    auto *res = req->beginResponse(200, "application/json", j);
    res->addHeader("Cache-Control", "no-store");
    req->send(res);
  }
};

// Nieuwe versie meteen als goed markeren, nog voor de wifi start. Bij het
// starten van de wifi zakt de voeding soms weg (brownout); zonder dit zou
// ESPHome dan na een update via wifi de vorige versie terugzetten.
// Nadeel: een versie die vastloopt, wordt niet vanzelf teruggezet. De veilige
// modus van ESPHome (na 10 mislukte starts alleen wifi + updaten) blijft wel.
inline void markeer_versie_goed() {
#ifdef ESP_PLATFORM
  if (esp_ota_get_running_partition() == esp_ota_get_boot_partition())
    esp_ota_mark_app_valid_cancel_rollback();
#endif
}

// Vroeg aanroepen (on_boot met hoge prioriteit), zodat deze handler vóór de
// standaardpagina van ESPHome staat en '/' de eigen website wordt.
inline void registreer_web() {
  static WebHandler handler;
  if (esphome::web_server_base::global_web_server_base != nullptr)
    esphome::web_server_base::global_web_server_base->add_handler(&handler);
}

}  // namespace wpesp

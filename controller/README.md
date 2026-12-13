# Controller (ESP32 met ESPHome)

De controller tussen Home Assistant en de warmtepomp: een ESP32 die via CoE met de C.M.I. praat (UVR610, node 5). Je installeert hem met ESPHome Builder.

| Bestand | Wat |
| --- | --- |
| `warmtepomp-esp.yaml` | De ESPHome-configuratie. Wachtwoorden staan alleen in `secrets.yaml` in Home Assistant. |
| `warmtepomp.h` | De logica: CoE, meldingen, boiler (met boiler als buffer, C11, en het laadvermogen over de hele lading, C12), verdeler, regeling per kamer, de website-API. |
| `warmtepomp_web.h` | De website, ingepakt. Wordt gemaakt door `web/bouw.py`. Niet met de hand wijzigen. |
| `web/` | De bron van de website: `app.html` en de scripts die `bouw.py` erin zet. |
| `tests/` | Tests op de computer, met nagemaakte ESPHome-onderdelen, en een nepcontroller voor de website. |
| `handboek/` | De bron van het handboek (HTML naar PDF). De omslagtekening staat hier niet in. |

## Installeren

Zet de drie bestanden `warmtepomp-esp.yaml`, `warmtepomp.h` en `warmtepomp_web.h` in `/config/esphome/` en kies in ESPHome Builder: Install, Wirelessly.

## Website opnieuw bouwen

```
cd web
python3 bouw.py
```

## Testen

```
cd tests
for t in test_c8 test_h7 test_c9 test_c9b test_c10 test_c11 test_c12; do
  g++ -std=gnu++20 -O1 -I. -I.. -o /tmp/$t $t.cpp && (cd /tmp && ./$t | tail -1)
done
```

Elke test eindigt met `ALLES OK`.

De website testen: `python3 mock_server.py ../web/app_gebouwd.html 8742 [--perkamer]` en dan `node web_c10.js 8742` (Playwright).

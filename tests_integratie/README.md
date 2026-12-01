# Test van de integratie

Een nagemaakte Home Assistant (`ha_stub/`) met alleen wat de integratie gebruikt, en een test die de wizard, de regeling, de reparaties, het dashboard en Configureren doorloopt.

```
pip install voluptuous pyyaml
python3 tests_integratie/test_integratie.py
```

Eindigt met `ALLES OK`. De test schrijft ook `dashboard/kamers_voorbeeld.yaml`.

De nagemaakte Home Assistant volgt de echte van 2026.11 (de temperatuur-API van climate met `native_`, de selectors, de reparaties), maar is geen vervanging: de echte test is de installatie in Home Assistant met de stand Meekijken.

"""Nagemaakt: homeassistant.helpers.storage.Store (in het geheugen, met OPSLAG)."""
from __future__ import annotations

import copy
import json

OPSLAG: dict = {}


class Store:
    def __init__(self, hass, version, key, **kw):
        self.hass, self.version, self.key = hass, version, key

    async def async_load(self):
        return copy.deepcopy(OPSLAG.get(self.key))

    async def async_save(self, data):
        json.dumps(data)  # moet als JSON te bewaren zijn
        OPSLAG[self.key] = copy.deepcopy(data)

    def async_delay_save(self, data_func, delay=0):
        data = data_func()
        json.dumps(data)
        OPSLAG[self.key] = copy.deepcopy(data)

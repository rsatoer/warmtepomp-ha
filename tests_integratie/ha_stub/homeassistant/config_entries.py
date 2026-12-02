"""Nagemaakt: homeassistant.config_entries (de flow-resultaten als dicts)."""
from __future__ import annotations

from typing import Any

ConfigFlowResult = dict


class ConfigEntry:
    def __init__(self, entry_id, data, options=None, title="Warmtepomp", version=1, minor_version=2):
        self.version = version
        self.minor_version = minor_version
        self.entry_id = entry_id
        self.data = dict(data)
        self.options = dict(options or {})
        self.title = title
        self._bij_unload: list = []

    def __class_getitem__(cls, item):
        return cls

    def async_on_unload(self, func):
        self._bij_unload.append(func)


class _Flow:
    hass = None
    handler = "warmtepomp"

    def async_show_form(self, *, step_id, data_schema=None, errors=None, description_placeholders=None, last_step=None):
        return {"type": "form", "step_id": step_id, "data_schema": data_schema, "errors": errors or {},
                "description_placeholders": description_placeholders, "last_step": last_step}

    def async_create_entry(self, *, title="", data):
        return {"type": "create_entry", "title": title, "data": data}

    def async_abort(self, *, reason):
        return {"type": "abort", "reason": reason}


class ConfigFlow(_Flow):
    def __init_subclass__(cls, domain=None, **kw):
        super().__init_subclass__(**kw)
        cls.DOMAIN = domain


class OptionsFlow(_Flow):
    _entry = None

    @property
    def config_entry(self):
        return self._entry


class OptionsFlowWithReload(OptionsFlow):
    pass

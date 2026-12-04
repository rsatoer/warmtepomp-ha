"""Nagemaakt: homeassistant.helpers.selector. Elke selector controleert ook de invoer."""
from __future__ import annotations

from enum import StrEnum
from typing import Any, TypedDict

import voluptuous as vol


class NumberSelectorMode(StrEnum):
    BOX = "box"
    SLIDER = "slider"


class SelectSelectorMode(StrEnum):
    LIST = "list"
    DROPDOWN = "dropdown"


class SelectOptionDict(TypedDict):
    value: str
    label: str


EntityFilterSelectorConfig = dict
NumberSelectorConfig = dict
SelectSelectorConfig = dict
EntitySelectorConfig = dict
TextSelectorConfig = dict
BooleanSelectorConfig = dict

TOEGESTAAN = {
    "NumberSelector": {"min", "max", "step", "unit_of_measurement", "mode", "translation_key"},
    "EntitySelector": {"filter", "multiple", "include_entities", "exclude_entities", "reorder"},
    "SelectSelector": {"options", "multiple", "custom_value", "mode", "translation_key", "sort"},
    "TextSelector": {"multiline", "prefix", "suffix", "type", "autocomplete", "multiple"},
    "BooleanSelector": set(),
    "TimeSelector": set(),
}
FILTER = {"integration", "domain", "device_class", "supported_features", "unit_of_measurement"}


class Selector:
    def __init__(self, config: dict | None = None):
        self.config = dict(config or {})
        onbekend = set(self.config) - TOEGESTAAN[type(self).__name__]
        assert not onbekend, f"{type(self).__name__}: onbekende sleutels {onbekend}"


class NumberSelector(Selector):
    def __call__(self, v: Any) -> float:
        v = float(v)
        if "min" in self.config and v < self.config["min"]:
            raise vol.Invalid("te laag")
        if "max" in self.config and v > self.config["max"]:
            raise vol.Invalid("te hoog")
        return v


class EntitySelector(Selector):
    def __init__(self, config=None):
        super().__init__(config)
        f = self.config.get("filter") or {}
        for item in (f if isinstance(f, list) else [f]):
            assert not set(item) - FILTER, f"filter: onbekend {set(item) - FILTER}"

    def __call__(self, v):
        if self.config.get("multiple"):
            assert isinstance(v, list)
            return [self._een(x) for x in v]
        return self._een(v)

    def _een(self, v):
        if not isinstance(v, str) or "." not in v:
            raise vol.Invalid("geen entiteit")
        f = self.config.get("filter") or {}
        dom = f.get("domain")
        if dom and v.split(".")[0] not in (dom if isinstance(dom, list) else [dom]):
            raise vol.Invalid("verkeerd domein")
        return v


class SelectSelector(Selector):
    def __call__(self, v):
        waarden = [o["value"] if isinstance(o, dict) else o for o in self.config["options"]]
        if self.config.get("multiple"):
            if not isinstance(v, list):
                raise vol.Invalid("geen lijst")
            for x in v:
                if x not in waarden and not self.config.get("custom_value"):
                    raise vol.Invalid("onbekende keuze")
            return v
        if v not in waarden and not self.config.get("custom_value"):
            raise vol.Invalid("onbekende keuze")
        return v


class TextSelector(Selector):
    def __call__(self, v):
        return str(v)


class BooleanSelector(Selector):
    def __call__(self, v):
        if not isinstance(v, bool):
            raise vol.Invalid("geen ja/nee")
        return v


class TimeSelector(Selector):
    def __call__(self, v):
        import re
        if not isinstance(v, str) or not re.fullmatch(r"\d{2}:\d{2}(:\d{2})?", v):
            raise vol.Invalid("geen tijd")
        return v

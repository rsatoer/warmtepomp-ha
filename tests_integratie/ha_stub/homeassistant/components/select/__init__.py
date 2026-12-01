"""Nagemaakt: homeassistant.components.select."""
from ...helpers.entity import Entity


class SelectEntity(Entity):
    platform_domain = "select"
    _attr_options: list = []
    _attr_current_option = None

    def toestand(self):
        assert self._attr_current_option in self._attr_options
        return self._attr_current_option

    def attributen(self):
        return {"options": list(self._attr_options)}

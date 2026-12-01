"""Nagemaakt: homeassistant.helpers.entity.Entity (sterk vereenvoudigd)."""
from __future__ import annotations


class Entity:
    hass = None
    entity_id: str | None = None
    platform_domain: str = ""
    _attr_has_entity_name = False
    _attr_should_poll = True
    _attr_name = None
    _attr_unique_id = None
    _attr_device_info = None
    _attr_extra_state_attributes = None
    _attr_icon = None
    _attr_translation_key = None

    @property
    def unique_id(self):
        return self._attr_unique_id

    @property
    def extra_state_attributes(self):
        return self._attr_extra_state_attributes

    def async_on_remove(self, func):
        self.__dict__.setdefault("_bij_verwijderen", []).append(func)

    async def async_added_to_hass(self) -> None:
        pass

    async def async_will_remove_from_hass(self) -> None:
        pass

    async def async_remove(self):
        for f in self.__dict__.get("_bij_verwijderen", []):
            f()
        await self.async_will_remove_from_hass()

    def toestand(self):
        raise NotImplementedError

    def attributen(self) -> dict:
        return dict(self.extra_state_attributes or {})

    def async_write_ha_state(self):
        assert self.hass is not None and self.entity_id, "entiteit nog niet toegevoegd"
        st = self.toestand()
        self.hass.states.async_set(self.entity_id, "unknown" if st is None else st, self.attributen())

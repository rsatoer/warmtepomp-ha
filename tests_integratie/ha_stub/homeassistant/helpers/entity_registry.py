"""Nagemaakt: homeassistant.helpers.entity_registry (vaste nummers, hernoemen)."""
from __future__ import annotations

from dataclasses import dataclass
import re
import uuid

EVENT_ENTITY_REGISTRY_UPDATED = "entity_registry_updated"
_GELDIG = re.compile(r"^(?!.+__)(?!_)[\da-z_]+(?<!_)\.(?!_)[\da-z_]+(?<!_)$")


@dataclass
class RegistryEntry:
    id: str
    entity_id: str
    platform: str
    unique_id: str
    device_id: str | None = None
    config_entry_id: str | None = None

    @property
    def domain(self):
        return self.entity_id.split(".")[0]


class _Entries(dict):
    def get_entry(self, uid):
        return next((e for e in self.values() if e.id == uid), None)


class Register:
    def __init__(self, hass):
        self.hass = hass
        self.entities = _Entries()

    def async_get_or_create(self, domain, platform, unique_id, entity_id, device_id=None, config_entry_id=None):
        e = RegistryEntry(uuid.uuid4().hex, entity_id, platform, unique_id, device_id, config_entry_id)
        self.entities[entity_id] = e
        self.hass.bus.async_fire(EVENT_ENTITY_REGISTRY_UPDATED, {"action": "create", "entity_id": entity_id})
        return e

    def async_get(self, entity_id_or_uuid):
        return self.entities.get(entity_id_or_uuid) or self.entities.get_entry(entity_id_or_uuid)

    def async_get_entity_id(self, platform_domain, platform, unique_id):
        return next((e.entity_id for e in self.entities.values()
                     if e.platform == platform and e.unique_id == unique_id
                     and e.entity_id.split(".")[0] == platform_domain), None)

    def async_hernoem(self, oud, nieuw):
        """Zoals HA bij een andere ruimte of naam: nieuwe ID, zelfde vaste nummer."""
        e = self.entities.pop(oud)
        e.entity_id = nieuw
        self.entities[nieuw] = e
        st = self.hass.states.get(oud)
        if st is not None:
            self.hass.states.async_remove(oud)
            self.hass.states.async_set(nieuw, st.state, st.attributes)
        self.hass.bus.async_fire(EVENT_ENTITY_REGISTRY_UPDATED, {
            "action": "update", "entity_id": nieuw, "old_entity_id": oud, "changes": {"entity_id": oud}})


def async_get(hass):
    if "entity_registry" not in hass.data:
        hass.data["entity_registry"] = Register(hass)
    return hass.data["entity_registry"]


def async_resolve_entity_id(registry, entity_id_or_uuid):
    if _GELDIG.match(entity_id_or_uuid):
        return entity_id_or_uuid
    e = registry.entities.get_entry(entity_id_or_uuid)
    return e.entity_id if e is not None else None


def async_entries_for_device(registry, device_id, include_disabled_entities=False):
    return [e for e in registry.entities.values() if e.device_id == device_id]

"""Nagemaakt: homeassistant.helpers.entity_platform."""
from typing import Protocol


class AddConfigEntryEntitiesCallback(Protocol):
    def __call__(self, new_entities, update_before_add=False): ...

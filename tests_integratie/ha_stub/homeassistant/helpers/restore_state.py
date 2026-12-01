"""Nagemaakt: homeassistant.helpers.restore_state."""
from .entity import Entity

OPGESLAGEN: dict = {}


class RestoreEntity(Entity):
    async def async_get_last_state(self):
        return OPGESLAGEN.get(self.entity_id)

"""Nagemaakt: homeassistant.components.button."""
from ...helpers.entity import Entity


class ButtonEntity(Entity):
    platform_domain = "button"

    def toestand(self):
        return None

    async def async_press(self) -> None:
        raise NotImplementedError

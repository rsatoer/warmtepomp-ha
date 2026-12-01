"""Nagemaakt: homeassistant.helpers.entity_registry."""


class Register:
    def __init__(self):
        self.ids: dict[tuple[str, str, str], str] = {}

    def async_get_entity_id(self, platform_domain, platform, unique_id):
        return self.ids.get((platform_domain, platform, unique_id))


def async_get(hass):
    return hass.data.setdefault("entity_registry", Register())

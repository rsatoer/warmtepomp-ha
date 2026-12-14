"""Nagemaakt: homeassistant.helpers.device_registry."""
from dataclasses import dataclass, field
import uuid


class DeviceInfo(dict):
    def __init__(self, **kw):
        super().__init__(**kw)


@dataclass
class DeviceEntry:
    id: str
    name: str | None = None
    name_by_user: str | None = None
    configuration_url: str | None = None
    config_entries: set = field(default_factory=set)
    sw_version: str | None = None


class DeviceRegistry:
    def __init__(self):
        self.devices: dict[str, DeviceEntry] = {}

    def async_get(self, device_id):
        return self.devices.get(device_id)

    def nep_apparaat(self, **kw) -> DeviceEntry:
        d = DeviceEntry(id=uuid.uuid4().hex, **kw)
        self.devices[d.id] = d
        return d


def async_get(hass):
    if "device_registry" not in hass.data:
        hass.data["device_registry"] = DeviceRegistry()
    return hass.data["device_registry"]

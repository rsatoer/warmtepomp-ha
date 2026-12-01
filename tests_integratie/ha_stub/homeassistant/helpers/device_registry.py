"""Nagemaakt: homeassistant.helpers.device_registry."""


class DeviceInfo(dict):
    def __init__(self, **kw):
        super().__init__(**kw)

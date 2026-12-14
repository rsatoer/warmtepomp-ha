"""Nagemaakt: homeassistant.components.frontend."""


def async_remove_panel(hass, frontend_url_path, *, warn_if_unknown=True):
    hass.data.setdefault("frontend_panels", {}).pop(frontend_url_path, None)

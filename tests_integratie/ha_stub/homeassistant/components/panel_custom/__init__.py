"""Nagemaakt: homeassistant.components.panel_custom."""


async def async_register_panel(hass, frontend_url_path, webcomponent_name, sidebar_title=None, sidebar_icon=None,
                               js_url=None, module_url=None, embed_iframe=False, trust_external=False, config=None,
                               require_admin=False, config_panel_domain=None):
    panelen = hass.data.setdefault("frontend_panels", {})
    assert frontend_url_path not in panelen, f"pagina {frontend_url_path} bestaat al"
    panelen[frontend_url_path] = {
        "webcomponent_name": webcomponent_name, "sidebar_title": sidebar_title, "sidebar_icon": sidebar_icon,
        "module_url": module_url, "embed_iframe": embed_iframe, "config": dict(config or {}),
        "require_admin": require_admin,
    }

"""Nagemaakt: homeassistant.components.websocket_api."""
import voluptuous as vol


class ActiveConnection:
    """Alleen voor de typehints; de test maakt een eigen nep-verbinding."""


def websocket_command(schema):
    def deco(func):
        soort = next(v for k, v in schema.items() if str(k) == "type")
        func._ws_type = soort
        func._ws_schema = vol.Schema(schema, extra=vol.ALLOW_EXTRA)
        return func
    return deco


def async_response(func):
    return func


def require_admin(func):
    func._ws_admin = True
    return func


def async_register_command(hass, handler):
    commando = hass.data.setdefault("websocket_api", {})
    assert handler._ws_type not in commando, f"{handler._ws_type} bestaat al"
    commando[handler._ws_type] = handler

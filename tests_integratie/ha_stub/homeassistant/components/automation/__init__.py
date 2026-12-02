"""Nagemaakt: homeassistant.components.automation (alleen blueprint_in_automation)."""


def blueprint_in_automation(hass, entity_id):
    return hass.data.get("automation_blueprints", {}).get(entity_id)

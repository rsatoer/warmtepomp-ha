"""Nagemaakt: homeassistant.helpers.issue_registry."""
from enum import StrEnum

ISSUES: dict = {}


class IssueSeverity(StrEnum):
    CRITICAL = "critical"
    ERROR = "error"
    WARNING = "warning"


def async_create_issue(hass, domain, issue_id, *, is_fixable, severity, translation_key,
                       translation_placeholders=None, **kw):
    assert isinstance(is_fixable, bool) and translation_key
    ISSUES[(domain, issue_id)] = {"translation_key": translation_key, "plaats": translation_placeholders, "severity": severity}


def async_delete_issue(hass, domain, issue_id):
    ISSUES.pop((domain, issue_id), None)

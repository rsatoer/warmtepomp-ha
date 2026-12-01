"""Nagemaakt: homeassistant.helpers.event. De test laat de tijd lopen met hass._later / _intervallen."""
from datetime import timedelta

from ..util import dt as dt_util


def async_track_state_change_event(hass, entity_ids, action, job_type=None):
    item = (set([entity_ids] if isinstance(entity_ids, str) else entity_ids), action)
    hass._volgers.append(item)

    def weg():
        if item in hass._volgers:
            hass._volgers.remove(item)
    return weg


def async_track_time_interval(hass, action, interval, *, name=None, cancel_on_shutdown=None):
    hass._intervallen.append(action)

    def weg():
        if action in hass._intervallen:
            hass._intervallen.remove(action)
    return weg


def async_call_later(hass, delay, action):
    if isinstance(delay, timedelta):
        delay = delay.total_seconds()
    item = [dt_util.utcnow() + timedelta(seconds=delay), action, True]
    hass._later.append(item)

    def weg():
        item[2] = False
    return weg

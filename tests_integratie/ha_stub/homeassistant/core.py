"""Nagemaakt: homeassistant.core, genoeg voor de integratie Warmtepomp."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from .util import dt as dt_util


def callback(func):
    return func


@dataclass
class State:
    entity_id: str
    state: str
    attributes: dict = field(default_factory=dict)
    last_changed: datetime = None
    last_updated: datetime = None
    last_reported: datetime = None

    def __post_init__(self):
        nu = dt_util.utcnow()
        self.last_changed = self.last_changed or nu
        self.last_updated = self.last_updated or self.last_changed
        self.last_reported = self.last_reported or self.last_updated


@dataclass
class Event:
    data: dict


class StateMachine:
    def __init__(self, hass):
        self.hass = hass
        self._s: dict[str, State] = {}

    def get(self, entity_id):
        return self._s.get(entity_id)

    def async_all(self, domain=None):
        return [s for e, s in self._s.items() if domain is None or e.split(".")[0] == domain]

    def async_set(self, entity_id, state, attributes=None, **tijden):
        oud = self._s.get(entity_id)
        nu = dt_util.utcnow()
        st = str(state)
        if oud is not None and oud.state == st and (attributes or {}) == oud.attributes and not tijden:
            oud.last_reported = nu  # zelfde waarde opnieuw gemeld
            return
        nieuw = State(entity_id, st, dict(attributes or {}),
                      last_changed=tijden.get("last_changed") or (oud.last_changed if oud is not None and oud.state == st else nu),
                      last_updated=tijden.get("last_updated") or nu,
                      last_reported=tijden.get("last_reported") or nu)
        self._s[entity_id] = nieuw
        for ids, actie in list(self.hass._volgers):
            if entity_id in ids:
                actie(Event({"entity_id": entity_id, "old_state": oud, "new_state": nieuw}))

    def async_remove(self, entity_id):
        self._s.pop(entity_id, None)


class ServiceRegistry:
    def __init__(self):
        self._d: dict[str, dict[str, Callable]] = {}
        self.aanroepen: list[tuple[str, str, dict]] = []
        self.fout: Exception | None = None

    def async_register(self, domain, service, func=None):
        self._d.setdefault(domain, {})[service] = func

    def async_remove(self, domain, service):
        self._d.get(domain, {}).pop(service, None)

    def has_service(self, domain, service):
        return service in self._d.get(domain, {})

    def async_services_for_domain(self, domain):
        return dict(self._d.get(domain, {}))

    async def async_call(self, domain, service, data=None, blocking=False, return_response=False):
        if self.fout is not None:
            raise self.fout
        if not self.has_service(domain, service):
            raise KeyError(f"{domain}.{service}")
        self.aanroepen.append((domain, service, data))
        func = self._d[domain][service]
        if callable(func):
            uit = func(data)
            if return_response:
                return uit


class Config:
    def __init__(self, map_):
        self.config_dir = map_
        self.components: set[str] = set()

    def path(self, *delen):
        import os
        return os.path.join(self.config_dir, *delen)


class Bus:
    def __init__(self):
        self._l: list = []

    def async_listen(self, event_type, func):
        item = (event_type, func)
        self._l.append(item)

        def weg():
            if item in self._l:
                self._l.remove(item)
        return weg

    def async_fire(self, event_type, data):
        for t, f in list(self._l):
            if t == event_type:
                f(Event(data))


class HomeAssistant:
    def __init__(self, config_dir="/tmp"):
        self.bus = Bus()
        self.states = StateMachine(self)
        self.services = ServiceRegistry()
        self.config = Config(config_dir)
        self.data: dict[str, Any] = {}
        self._volgers: list[tuple[set, Callable]] = []
        self._intervallen: list[Callable] = []
        self._later: list[list] = []  # [moment, actie, actief]
        self.config_entries = None
        from homeassistant.components.http import Http
        self.http = Http()

    async def async_add_executor_job(self, func, *args):
        return func(*args)

    def async_create_task(self, coro, *a, **k):
        return asyncio.ensure_future(coro)

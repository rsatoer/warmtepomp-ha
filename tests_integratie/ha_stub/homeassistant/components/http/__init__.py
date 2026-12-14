"""Nagemaakt: homeassistant.components.http."""
from dataclasses import dataclass


@dataclass(frozen=True)
class StaticPathConfig:
    url_path: str
    path: str
    cache_headers: bool = True


class Http:
    def __init__(self):
        self.statisch: dict[str, StaticPathConfig] = {}

    async def async_register_static_paths(self, configs):
        for c in configs:
            assert c.url_path not in self.statisch, f"{c.url_path} is al geregistreerd (aiohttp weigert dat)"
            self.statisch[c.url_path] = c

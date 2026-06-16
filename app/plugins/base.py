from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.catalog import Article
from app.external_services import LookupResult


@dataclass(frozen=True)
class PluginInfo:
    name: str
    plugin_type: str
    description: str
    enabled: bool = True


class LookupPlugin(Protocol):
    info: PluginInfo

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        ...


class ImportPlugin(Protocol):
    info: PluginInfo

    def import_items(self, **kwargs) -> list[Article]:
        ...

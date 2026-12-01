"""Engine-neutral localization catalog.

The translation pipeline produces ordered source/target units. Engine adapters
project that catalog into their runtime asset format; the QLIE adapter still
writes the legacy exact-map JSON until a second adapter needs a shared schema.
"""
from dataclasses import dataclass
from typing import Mapping

LOCALIZATION_SCHEMA_VERSION = 1
DEFAULT_LOCALE = 'zh-Hans'


@dataclass(frozen=True)
class LocalizationUnit:
    source: str
    target: str


@dataclass(frozen=True)
class LocalizationCatalog:
    adapter: str
    locale: str
    units: tuple[LocalizationUnit, ...]
    source_name: str = ''
    schema_version: int = LOCALIZATION_SCHEMA_VERSION

    @classmethod
    def from_exact_map(cls, mapping: Mapping[str, str], adapter: str,
                       locale: str = DEFAULT_LOCALE, source_name: str = ''):
        return cls(
            adapter=adapter,
            locale=locale,
            units=tuple(LocalizationUnit(source, target) for source, target in mapping.items()),
            source_name=source_name,
        )

    def exact_map(self) -> dict[str, str]:
        return {unit.source: unit.target for unit in self.units}

    def manifest(self) -> dict:
        return {
            'schema_version': self.schema_version,
            'adapter': self.adapter,
            'locale': self.locale,
            'entries': len(self.units),
            'source': self.source_name,
        }

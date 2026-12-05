"""Engine adapters: the only layer that knows how a game stores text.

The translation core works on an engine-neutral ``LocalizationTable``: rows
are keyed units with a source and a target cell. Adapters own both directions:

* ``extract`` turns raw game data into a table (read-only; planning uses the
  game directory, execution the staged copy);
* ``apply`` writes table targets back into the staged files, locating each
  unit by key and verifying its source before writing;
* ``post_apply`` runs engine-specific finishing steps (font glyph coverage).

An engine without ``extract`` can still take a shipped workbook but cannot use
the local model; that capability is read from the adapter instead of engine
name lists scattered across the pipeline.
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import font_fallback
import krkr_localization
import localization
import localization_dispatch
import localization_table
import qlie_localization
import rpgm_localization
import willplus_localization

RPGM_ENGINES = ('rmmv', 'rmmz')


@dataclass(frozen=True)
class EngineAdapter:
    name: str
    extract: Optional[Callable]
    apply: Callable
    post_apply: Optional[Callable] = None

    @property
    def can_extract(self) -> bool:
        return self.extract is not None


def _rpgm_assets(game_root):
    root = Path(game_root)
    return root / 'www' if (root / 'www' / 'data').is_dir() else root


def _rpgm_extract(game_root, executable=None):
    del executable
    units = rpgm_localization.extract_units(_rpgm_assets(game_root))
    return localization_table.LocalizationTable(
        engine='rpgm',
        entries=[localization_table.TableEntry(key, text) for key, text in units],
    )


def _rpgm_apply(staged_root, table, executable=None):
    del executable
    return rpgm_localization.apply_table(_rpgm_assets(staged_root), table)


def _rpgm_post_apply(staged_root, table, executable=None):
    del executable
    text = '\n'.join(table.targets())
    if not text:
        return None
    return font_fallback.ensure_glyph_coverage(_rpgm_assets(staged_root), text)


def _qlie_extract(game_root, executable=None):
    units = qlie_localization.extract_units(game_root, executable)
    return localization_table.LocalizationTable(
        engine='qlie',
        entries=[localization_table.TableEntry(key, text) for key, text in units],
    )


def _qlie_apply(staged_root, table, executable=None):
    return qlie_localization.apply_table(Path(staged_root), table, executable)


def _willplus_extract(game_root, executable=None):
    del executable
    units = willplus_localization.extract_units(game_root)
    return localization_table.LocalizationTable(
        engine='willplus',
        entries=[localization_table.TableEntry(key, text) for key, text in units],
    )


def _willplus_apply(staged_root, table, executable=None):
    del executable
    return willplus_localization.apply_table(Path(staged_root), table)


def _krkr_extract(game_root, executable=None):
    del executable
    units = krkr_localization.extract_units(game_root)
    return localization_table.LocalizationTable(
        engine='krkr',
        entries=[localization_table.TableEntry(key, text) for key, text in units],
    )


def _krkr_apply(staged_root, table, executable=None):
    del executable
    return krkr_localization.apply_table(Path(staged_root), table)


def _pack_apply(engine):
    def apply(staged_root, table, executable=None):
        catalog = localization.LocalizationCatalog.from_exact_map(
            table.exact_map(), engine, source_name=table.source_name)
        return localization_dispatch.localize_game(engine, Path(staged_root), catalog, executable)
    return apply


_RPGM = EngineAdapter('rpgm', _rpgm_extract, _rpgm_apply, _rpgm_post_apply)
_QLIE = EngineAdapter('qlie', _qlie_extract, _qlie_apply)
_WILLPLUS = EngineAdapter('willplus', _willplus_extract, _willplus_apply)
_KRKR = EngineAdapter('krkr', _krkr_extract, _krkr_apply)
_PACK = {
    engine: EngineAdapter(engine, None, _pack_apply(engine))
    for engine in localization_dispatch.ENGINES
}


def adapter_for(engine, *, qlie=False, willplus=False, krkr=False, localization_engine=None):
    """Return the adapter for a detected engine, or ``None`` when it is not localizable."""
    if engine in RPGM_ENGINES:
        return _RPGM
    if engine == 'crysirror':
        if qlie:
            return _QLIE
        if localization_engine in _PACK:
            return _PACK[localization_engine]
        if willplus:
            return _WILLPLUS
        if krkr:
            return _KRKR
    return None


__all__ = ['EngineAdapter', 'adapter_for', 'RPGM_ENGINES']

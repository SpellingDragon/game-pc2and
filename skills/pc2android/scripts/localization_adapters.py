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

The CrySirror text engines (Aoi, Pasture, SRPG Studio, Artemis, Bishop) take
the runtime-override route: extraction is a read-only portable parser in the
engine module, ``apply`` writes the ``pc2android-l10n.tsv`` override artifact
into the staged root, and ``fingerprint`` pins the extraction-time build so a
table from a different game copy fails by name.
"""
import functools
import hashlib
import importlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import font_fallback
import godot_localization
import krkr_localization
import localization_table
import malie_localization
import qlie_localization
import reallive_localization
import rgss3_localization
import rpgm_localization
import siglus_localization
import willplus_localization

RPGM_ENGINES = ('rmmv', 'rmmz')
RGSS_ENGINES = ('rgss1', 'rgss2', 'rgss3')
CRYSIRROR_TEXT_ENGINES = ('aoi', 'pasture', 'srpgstudio', 'artemis', 'bishop')


@dataclass(frozen=True)
class EngineAdapter:
    name: str
    extract: Optional[Callable]
    apply: Callable
    post_apply: Optional[Callable] = None
    fingerprint: Optional[Callable] = None
    exact_newlines: bool = False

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


def _rgss_extract(engine, game_root, executable=None):
    del executable
    units = rgss3_localization.extract_units_for_root(Path(game_root))
    return localization_table.LocalizationTable(
        engine=engine,
        entries=[localization_table.TableEntry(key, text) for key, text in units],
    )


def _rgss3_extract(game_root, executable=None):
    return _rgss_extract('rgss3', game_root, executable)


def _rgss3_apply(staged_root, table, executable=None):
    del executable
    return rgss3_localization.apply_table(Path(staged_root), table)


def _rgss3_post_apply(staged_root, table, executable=None):
    del executable
    text = '\n'.join(table.targets())
    if not text:
        return None
    return rgss3_localization.inject_zh_font(Path(staged_root), text)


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


def _reallive_extract(game_root, executable=None):
    units = reallive_localization.extract_units(game_root, executable)
    return localization_table.LocalizationTable(
        engine='reallive',
        entries=[localization_table.TableEntry(key, text) for key, text in units],
    )


def _reallive_apply(staged_root, table, executable=None):
    return reallive_localization.apply_table(Path(staged_root), table, executable)


def _malie_extract(game_root, executable=None):
    units = malie_localization.extract_units(game_root, executable)
    return localization_table.LocalizationTable(
        engine='malie',
        entries=[localization_table.TableEntry(key, text) for key, text in units],
    )


def _malie_apply(staged_root, table, executable=None):
    return malie_localization.apply_table(Path(staged_root), table, executable)


def _siglus_extract(game_root, executable=None):
    units = siglus_localization.extract_units(game_root, executable)
    return localization_table.LocalizationTable(
        engine='siglus',
        entries=[localization_table.TableEntry(key, text) for key, text in units],
    )


def _siglus_apply(staged_root, table, executable=None):
    return siglus_localization.apply_table(Path(staged_root), table, executable)


def _godot_extract(game_root, executable=None):
    del executable
    root = Path(game_root)
    units = godot_localization.extract_units(root)
    return localization_table.LocalizationTable(
        engine='godot',
        entries=[localization_table.TableEntry(key, text) for key, text in units],
        build=godot_localization.project_fingerprint(root),
    )


def _godot_apply(staged_root, table, executable=None):
    del executable
    return godot_localization.apply_table(Path(staged_root), table)


def _godot_post_apply(staged_root, table, executable=None):
    del executable
    text = '\n'.join(table.targets())
    if not text:
        return None
    root = Path(staged_root)
    return godot_localization.ensure_zh_font(
        root, text, config_version=godot_localization.project_config_version(root))


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _containers_digest(engine, root, relatives):
    root = Path(root)
    digest = hashlib.sha256()
    for relative in relatives:
        path = root / relative
        if not path.is_file():
            raise RuntimeError(f'{engine} localization fingerprint requires {path}')
        digest.update(Path(relative).as_posix().encode('utf-8'))
        digest.update(b'\x00')
        digest.update(_sha256_file(path).encode('ascii'))
    return f'{engine}:{digest.hexdigest()}'


def _aoi_fingerprint(game_root):
    root = Path(game_root)
    # Aoi mounts the archives sitting in the game root itself (03 design).
    archives = sorted(path.relative_to(root) for path in root.glob('*.vfs') if path.is_file())
    if not archives:
        raise RuntimeError(f'Aoi localization fingerprint requires *.vfs archives under {root}')
    return _containers_digest('aoi', root, archives)


def _pasture_fingerprint(game_root):
    return _containers_digest('pasture', game_root, ('game.exe',))


def _srpgstudio_fingerprint(game_root):
    return _containers_digest('srpgstudio', game_root, ('data.dts',))


def _artemis_volumes(game_root):
    root = Path(game_root)
    base = root / 'root.pfs'
    if not base.is_file():
        raise RuntimeError(f'artemis localization fingerprint requires {base}')
    numbered = []
    for path in root.iterdir():
        if not path.is_file():
            continue
        name = path.name
        if not name.startswith('root.pfs.'):
            continue
        suffix = name[len('root.pfs.'):]
        if not suffix or not (suffix.isascii() and suffix.isdigit()):
            continue
        numbered.append((int(suffix), name))
    numbered.sort()
    return ('root.pfs', *(name for _, name in numbered))


def _artemis_fingerprint(game_root):
    root = Path(game_root)
    return _containers_digest('artemis', root, _artemis_volumes(root))


def _bishop_fingerprint(game_root):
    return _containers_digest('bishop', game_root, (Path('data') / 'bsxx.dat',))


_FINGERPRINTS = {
    'aoi': _aoi_fingerprint,
    'pasture': _pasture_fingerprint,
    'srpgstudio': _srpgstudio_fingerprint,
    'artemis': _artemis_fingerprint,
    'bishop': _bishop_fingerprint,
}
_ENGINE_MODULES = {
    'aoi': 'aoi_localization',
    'pasture': 'pasture_localization',
    'srpgstudio': 'srpgstudio_localization',
    'artemis': 'artemis_localization',
    'bishop': 'bishop_localization',
}


def _crysirror_extract(engine, module_name, fingerprint, game_root, executable=None):
    del executable
    module = importlib.import_module(module_name)
    units = module.extract_units(Path(game_root))
    return localization_table.LocalizationTable(
        engine=engine,
        entries=[localization_table.TableEntry(key, text) for key, text in units],
        build=fingerprint(game_root),
    )


def _crysirror_apply(engine, fingerprint, staged_root, table, executable=None):
    del executable
    return localization_table.write_override_artifact(
        Path(staged_root), table, engine=engine, recompute=fingerprint)


def _crysirror_adapter(engine):
    return EngineAdapter(
        engine,
        functools.partial(_crysirror_extract, engine, _ENGINE_MODULES[engine],
                          _FINGERPRINTS[engine]),
        functools.partial(_crysirror_apply, engine, _FINGERPRINTS[engine]),
        fingerprint=_FINGERPRINTS[engine],
    )


_RPGM = EngineAdapter('rpgm', _rpgm_extract, _rpgm_apply, _rpgm_post_apply, exact_newlines=True)
_RGSS1 = EngineAdapter(
    'rgss1', functools.partial(_rgss_extract, 'rgss1'), _rgss3_apply, _rgss3_post_apply)
_RGSS2 = EngineAdapter(
    'rgss2', functools.partial(_rgss_extract, 'rgss2'), _rgss3_apply, _rgss3_post_apply)
_RGSS3 = EngineAdapter('rgss3', _rgss3_extract, _rgss3_apply, _rgss3_post_apply)
_QLIE = EngineAdapter('qlie', _qlie_extract, _qlie_apply)
_WILLPLUS = EngineAdapter('willplus', _willplus_extract, _willplus_apply)
_KRKR = EngineAdapter('krkr', _krkr_extract, _krkr_apply)
_REALLIVE = EngineAdapter('reallive', _reallive_extract, _reallive_apply)
_MALIE = EngineAdapter('malie', _malie_extract, _malie_apply)
_SIGLUS = EngineAdapter('siglus', _siglus_extract, _siglus_apply)
_GODOT = EngineAdapter(
    'godot', _godot_extract, _godot_apply, _godot_post_apply,
    fingerprint=godot_localization.project_fingerprint,
)
_PACK = {
    'reallive': _REALLIVE,
    'malie': _MALIE,
    'siglus': _SIGLUS,
}
_CRYSIRROR_TEXT = {engine: _crysirror_adapter(engine) for engine in CRYSIRROR_TEXT_ENGINES}
_ADAPTERS_BY_NAME = {
    adapter.name: adapter
    for adapter in (*_PACK.values(), _RPGM, _RGSS1, _RGSS2, _RGSS3, _QLIE, _WILLPLUS, _KRKR,
                    _GODOT, *_CRYSIRROR_TEXT.values())
}


def requires_exact_newlines(adapter_name):
    """Return True only when the adapter's write-back contract requires exact line counts."""
    adapter = _ADAPTERS_BY_NAME.get(adapter_name)
    return bool(adapter.exact_newlines) if adapter is not None else False


def adapter_for(engine, *, qlie=False, willplus=False, krkr=False, localization_engine=None):
    """Return the adapter for a detected engine, or ``None`` when it is not localizable."""
    if engine in RPGM_ENGINES:
        return _RPGM
    if engine == 'rgss1':
        return _RGSS1
    if engine == 'rgss2':
        return _RGSS2
    if engine == 'rgss3':
        return _RGSS3
    if engine == 'godot':
        return _GODOT
    if engine == 'crysirror':
        if qlie:
            return _QLIE
        if localization_engine == 'krkr':
            return _KRKR
        if localization_engine in _PACK:
            return _PACK[localization_engine]
        if localization_engine in _CRYSIRROR_TEXT:
            return _CRYSIRROR_TEXT[localization_engine]
        if willplus:
            return _WILLPLUS
        if krkr:
            return _KRKR
    return None


WRITEBACK_APPROVED_ENGINES = ()
_WRITEBACK_EVIDENCE_COLUMNS = ('engine', 'unit')


def gate_archive_writeback(engine, evidence_path=None):
    """Refuse the archive-writeback escape route unless its gates are met (09.3).

    The runtime override artifact is the only shipping route. Writing targets
    back into the original containers requires a named evidence file — one
    ``engine<TAB>unit`` row per unit whose visible text the override cannot
    reach (text outside ``TextRun``) — and an engine on
    ``WRITEBACK_APPROVED_ENGINES``. No engine implements a writer, so the
    approved list is empty and every call refuses by name; the gate is the one
    seam a future approval has to pass.
    """
    if evidence_path is None:
        raise RuntimeError(
            f'{engine} archive writeback is closed: no named evidence file was given')
    path = Path(evidence_path)
    if not path.is_file():
        raise RuntimeError(
            f'{engine} archive writeback is closed: evidence file {path} does not exist')
    rows = [line.split('\t') for line in
            path.read_text(encoding='utf-8').splitlines() if line]
    if not rows or tuple(rows[0]) != _WRITEBACK_EVIDENCE_COLUMNS:
        raise RuntimeError(
            f'{engine} archive writeback evidence {path} must start with the header '
            'engine<TAB>unit')
    units = []
    for row in rows[1:]:
        if len(row) != 2 or not row[0] or not row[1]:
            raise RuntimeError(
                f'{engine} archive writeback evidence row is malformed: {row!r}')
        if row[0] != engine:
            raise RuntimeError(
                f'{engine} archive writeback rejects unknown engine evidence: '
                f'row names {row[0]!r}')
        units.append(row[1])
    if not units:
        raise RuntimeError(
            f'{engine} archive writeback evidence {path} lists no units')
    if engine not in WRITEBACK_APPROVED_ENGINES:
        raise RuntimeError(
            f'{engine} archive writeback has no approved writer: only the runtime '
            'override artifact may ship')
    return units


__all__ = ['EngineAdapter', 'adapter_for', 'gate_archive_writeback', 'requires_exact_newlines',
           'CRYSIRROR_TEXT_ENGINES', 'RPGM_ENGINES', 'RGSS_ENGINES', 'WRITEBACK_APPROVED_ENGINES']

"""Engine-neutral synthetic fixtures for the localization adapter tests.

Engine facts live in ``tests/fixtures_<engine>.py``; krkr, reallive, malie and
siglus each ship one. This module owns the parts that must stay identical for
every adapter: the game root, the catalog, the original-archive hash invariant,
the report schema check and the crossread probe call. A missing fixture module
still raises ``NotImplementedError`` so a new engine fails loudly.
"""
import atexit
import fnmatch
import hashlib
import importlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
TESTS = Path(__file__).resolve().parent
CROSSREAD = TESTS / 'crossread/run_crossread.sh'
ENGINES = ('krkr', 'reallive', 'malie', 'siglus')
GENERATED_OVERRIDES = ('*-loc.*',)

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def crossread_available() -> bool:
    """The crossread probes need the CrySirror reader sources and cargo.

    Three-state gate (external resource): unavailable is a legal skip with a
    reason, except when PC2ANDROID_CROSSREAD_REQUIRED=1 turns it fatal.
    """
    root = Path(os.environ.get('CRYSIRROR_ROOT', Path.home() / '.pc2android' / 'crysirror'))
    has_toolchain = shutil.which('cargo') is not None or shutil.which('rustup') is not None
    return (root / 'crates').is_dir() and has_toolchain


def require_crossread(test) -> None:
    if crossread_available():
        return
    reason = (
        'crossread probe needs the CrySirror source tree (CRYSIRROR_ROOT) and cargo; '
        'set PC2ANDROID_CROSSREAD_REQUIRED=1 to make this fatal instead of skipped'
    )
    if os.environ.get('PC2ANDROID_CROSSREAD_REQUIRED') == '1':
        test.fail(reason)
    test.skipTest(reason)


def crossread_gate() -> None:
    """Same three-state gate, for helpers without a TestCase at hand."""
    if crossread_available():
        return
    reason = (
        'crossread probe needs the CrySirror source tree (CRYSIRROR_ROOT) and cargo; '
        'set PC2ANDROID_CROSSREAD_REQUIRED=1 to make this fatal instead of skipped'
    )
    if os.environ.get('PC2ANDROID_CROSSREAD_REQUIRED') == '1':
        raise AssertionError(reason)
    raise unittest.SkipTest(reason)

_TEMPORARY = []
_ORIGINS = {}


def _release():
    while _TEMPORARY:
        shutil.rmtree(_TEMPORARY.pop(), ignore_errors=True)


atexit.register(_release)


def _load(name, path):
    module = sys.modules.get(name)
    if module is not None:
        return module
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _fixtures(engine):
    if engine not in ENGINES:
        raise ValueError(f'unsupported fixture engine: {engine!r}')
    path = TESTS / f'fixtures_{engine}.py'
    if not path.is_file():
        raise NotImplementedError(f'fixtures for {engine} are not implemented in this slice')
    return _load(f'fixtures_{engine}', path)


def adapter(engine):
    if engine not in ENGINES:
        raise ValueError(f'unsupported engine: {engine!r}')
    importlib.import_module(f'{engine}_localization')
    return sys.modules[f'{engine}_localization']


def build_fixture_game(engine):
    """Create a temporary synthetic game root for ``engine``."""
    fixture = _fixtures(engine)
    root = Path(tempfile.mkdtemp(prefix=f'pc2android-{engine}-'))
    _TEMPORARY.append(root)
    fixture.build(root)
    _ORIGINS[root.resolve()] = engine
    return root


def build_catalog(engine, partial=False):
    from localization import LocalizationCatalog

    fixture = _fixtures(engine)
    return LocalizationCatalog.from_exact_map(fixture.catalog_map(partial=partial), engine)


def hash_tree(game_root):
    """Hash every original file under ``game_root``.

    Generated override packs (``*-loc.*``) are excluded: the invariant is that
    the files shipped with the game stay byte-identical, not that no file is
    ever added next to them.
    """
    digests = {}
    for path in sorted(Path(game_root).rglob('*')):
        if not path.is_file():
            continue
        if any(fnmatch.fnmatch(path.name, pattern) for pattern in GENERATED_OVERRIDES):
            continue
        relative = path.relative_to(game_root).as_posix()
        digests[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digests


def localize(engine, game_root, catalog):
    import localization_dispatch

    report = localization_dispatch.localize_game(engine, game_root, catalog)
    # The override artifact is not always inside the game root (RealLive writes
    # a sibling directory), so register it as an origin of this engine too.
    override = Path(report['override_path'])
    if not override.is_absolute():
        override = Path(game_root) / override
    _ORIGINS.setdefault(override.resolve(), engine)
    return report


def assert_report_schema(report):
    from localization_core import validate_report

    validate_report(report)
    expected = getattr(_fixtures(report['engine']), 'EXPECTED_ENCODING', None)
    if expected is not None and report['encoding'] != expected:
        raise AssertionError(f'unexpected translation encoding: {report["encoding"]!r}')


def assert_translated(game_root, report, catalog):
    """Every catalog source that occurs as a full line must be replaced."""
    fixture = _fixtures(report['engine'])
    original = fixture.read_scripts(Path(game_root) / fixture.ORIGINAL_ARCHIVE)
    override = fixture.read_scripts(Path(game_root) / report['override_path'])
    units = {
        unit.source: unit.target
        for unit in catalog.units
        if unit.target and unit.source != unit.target
        and '\r' not in unit.target and '\n' not in unit.target
    }
    replaced = 0
    for name, text in original.items():
        expected = [units.get(line, line) for line in text.splitlines()]
        actual = override.get(name, text).splitlines()
        if expected != actual:
            raise AssertionError(f'translated script does not match the catalog: {name}')
        replaced += sum(1 for line in text.splitlines() if line in units)
    if replaced == 0:
        raise AssertionError('fixture has no translatable line; the assertion is vacuous')


def assert_unmatched_preserved(game_root, report):
    """Lines outside the fixture catalog must survive verbatim and in order."""
    fixture = _fixtures(report['engine'])
    original = fixture.read_scripts(Path(game_root) / fixture.ORIGINAL_ARCHIVE)
    override = fixture.read_scripts(Path(game_root) / report['override_path'])
    sources = fixture.catalog_sources()
    for name, text in original.items():
        lines = text.splitlines()
        translated = override.get(name, text).splitlines()
        if len(lines) != len(translated):
            raise AssertionError(f'script line count changed in {name}')
        for before, after in zip(lines, translated):
            if before == after:
                continue
            if before not in sources:
                raise AssertionError(f'unmatched line changed in {name}: {before!r}')


def _origin_of(path):
    path = Path(path).resolve()
    for candidate in (path, *path.parents):
        if candidate in _ORIGINS:
            return _ORIGINS[candidate]
    raise ValueError(f'{path} was not created by build_fixture_game')


def corrupt_original(game_root):
    return _fixtures(_origin_of(game_root)).corrupt_original(game_root)


def corrupt_override(path):
    path = _resolve_override(path)
    return _fixtures(_origin_of(path)).corrupt_override(path)


def _resolve_override(path):
    path = Path(path)
    if path.is_absolute():
        return path
    for root in _ORIGINS:
        candidate = root / path
        # An override artifact is a file (packs) or a directory (loose scenes).
        if candidate.is_file() or candidate.is_dir():
            return candidate
    return path


def run_crossread(engine, path):
    """Run the CrySirror read-only probe; nonzero means the reader rejected it."""
    crossread_gate()
    path = _resolve_override(path)
    result = subprocess.run(
        ['bash', str(CROSSREAD), engine, str(path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
    return result.returncode


def write_workbook(path, pairs):
    """Write a minimal two-column translation workbook (source, target)."""
    strings = []
    indexes = {}
    for source, target in pairs:
        for value in (source, target):
            if value not in indexes:
                indexes[value] = len(strings)
                strings.append(value)
    shared = ['<?xml version="1.0" encoding="UTF-8"?>']
    shared.append(
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        f'count="{len(pairs) * 2}" uniqueCount="{len(strings)}">'
    )
    for value in strings:
        shared.append(f'<si><t xml:space="preserve">{escape(value)}</t></si>')
    shared.append('</sst>')
    rows = ['<?xml version="1.0" encoding="UTF-8"?>']
    rows.append(
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetData>'
    )
    for index, (source, target) in enumerate(pairs, 1):
        rows.append(
            f'<row r="{index}"><c r="A{index}" t="s"><v>{indexes[source]}</v></c>'
            f'<c r="B{index}" t="s"><v>{indexes[target]}</v></c></row>'
        )
    rows.append('</sheetData></worksheet>')
    path = Path(path)
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('xl/sharedStrings.xml', ''.join(shared))
        archive.writestr('xl/worksheets/sheet1.xml', ''.join(rows))
    return path

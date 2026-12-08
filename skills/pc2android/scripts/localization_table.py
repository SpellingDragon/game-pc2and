"""Engine-neutral localization table and its TSV interchange format.

Adapters convert engine assets into this table (``key``, ``source``,
``target``, optional ``context`` and per-row ``terms``); the translation core
only fills ``target`` cells, and adapters write the table back by key with a
source check. TSV keeps the table reviewable in a spreadsheet while every row
stays a single physical line: tabs, newlines and backslashes are escaped, and
no quoting rules are involved.
"""
import hashlib
import os
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

import workbook_template

SCHEMA_VERSION = 1
TABLE_SUFFIX = '.tsv'
TABLE_COLUMNS = ('key', 'source', 'target', 'context', 'terms')
REQUIRED_COLUMNS = ('key', 'source', 'target')
# Runtime override artifact: the standard columns plus the extraction-time
# fingerprint. It is a loose file in the staged game root, never JSON.
OVERRIDE_NAME = 'pc2android-l10n.tsv'
OVERRIDE_COLUMNS = TABLE_COLUMNS + ('build',)
BUILD_RE = re.compile(r'[0-9a-f]{64}')
# U+30FB (katakana middle dot) is a CJK punctuation mark, not kana: Chinese
# renderings legitimately keep it (魔力石・炎会心); only kana letters signal residue.
KANA_RE = re.compile(r'[\u3040-\u30fa\u30fc-\u30ff]')
MARKUP_RE = re.compile(r'\[[^\]]+\]')

REMEDIATION = []


def record_remediation(message):
    REMEDIATION.append(message)
    print(f'[remediation] {message}', flush=True)


def target_leaks_source_language(source, target):
    """True = a target still carries Japanese kana (outside markup), or is
    the untranslated kana source itself.

    Engine-neutral workbook gate shared by rgss3 and the CrySirror text
    engines. It mirrors the hymt3 gate's ``kana_residue``/``unchanged``
    checks at the character-class level: kanji-only Japanese is
    indistinguishable from Chinese by code point and is not covered here.
    """
    if not target:
        return False
    if KANA_RE.search(MARKUP_RE.sub('', target)):
        return True
    return target == source and bool(KANA_RE.search(source or ''))


def _escape(text):
    return (text.replace('\\', '\\\\').replace('\t', '\\t')
            .replace('\r', '\\r').replace('\n', '\\n'))


def _unescape(text):
    output = []
    position = 0
    while position < len(text):
        char = text[position]
        if char != '\\' or position + 1 >= len(text):
            output.append(char)
            position += 1
            continue
        escape = text[position + 1]
        output.append({'t': '\t', 'r': '\r', 'n': '\n', '\\': '\\'}.get(escape, '\\' + escape))
        position += 2
    return ''.join(output)


def _encode_terms(terms):
    return ';'.join(f'{source}={target}' for source, target in terms)


def _decode_terms(cell):
    terms = []
    for item in cell.split(';'):
        if not item:
            continue
        source, separator, target = item.partition('=')
        if not separator or not source or not target:
            continue
        terms.append((source, target))
    return tuple(terms)


@dataclass
class TableEntry:
    key: str
    source: str
    target: str = ''
    context: str = ''
    terms: tuple = ()


@dataclass
class LocalizationTable:
    engine: str = ''
    entries: list = field(default_factory=list)
    locale: str = 'zh-Hans'
    source_name: str = ''
    build: str = ''

    def rows(self):
        """Unique, non-empty source texts in first-seen order."""
        rows = []
        seen = set()
        for entry in self.entries:
            if entry.source and entry.source not in seen:
                seen.add(entry.source)
                rows.append(entry.source)
        return rows

    def pending_sources(self):
        """Unique sources that still have at least one empty target cell."""
        rows = []
        seen = set()
        for entry in self.entries:
            if entry.source and not entry.target and entry.source not in seen:
                seen.add(entry.source)
                rows.append(entry.source)
        return rows

    def fill_by_source(self, mapping, *, overwrite=False):
        """Fill targets from a ``source -> target`` map.

        The workbook route fills only empty cells; an explicit model run passes
        ``overwrite=True`` because it re-translates everything.
        """
        filled = 0
        for entry in self.entries:
            if (entry.target and not overwrite) or not entry.source:
                continue
            target = mapping.get(entry.source)
            if target and target.strip():
                entry.target = target
                filled += 1
        return filled

    def fill_by_key(self, keyed, *, overwrite=True):
        """Fill targets from ``key -> (source, target)`` (standard-table route)."""
        filled = 0
        for entry in self.entries:
            item = keyed.get(entry.key)
            if item is None:
                continue
            source, target = item
            if source != entry.source or not target or not target.strip():
                continue
            if entry.target and not overwrite:
                continue
            entry.target = target
            filled += 1
        return filled

    def exact_map(self):
        """``source -> target`` for adapters that only match by text."""
        mapping = {}
        for entry in self.entries:
            if entry.target:
                mapping[entry.source] = entry.target
        return mapping

    def targets(self):
        return [entry.target for entry in self.entries if entry.target]

    def filled_count(self):
        return sum(1 for entry in self.entries if entry.target.strip())

    def all_terms(self):
        terms = []
        seen = set()
        for entry in self.entries:
            for source, target in entry.terms:
                if source and target and source not in seen:
                    seen.add(source)
                    terms.append((source, target))
        return terms


def _write_rows(path, columns, rows):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lines = ['\t'.join(columns)]
    lines.extend('\t'.join(row) for row in rows)
    temporary = destination.with_name(destination.name + '.tmp')
    temporary.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    os.replace(temporary, destination)
    return destination


def write_table(path, table):
    """Write ``table`` as TSV; returns the resolved destination path."""
    return _write_rows(path, TABLE_COLUMNS, [
        (_escape(entry.key), _escape(entry.source), _escape(entry.target),
         _escape(entry.context), _escape(_encode_terms(entry.terms)))
        for entry in table.entries
    ])


def _tree_digest(root, skip):
    digest = hashlib.sha256()
    for path in sorted(p for p in Path(root).rglob('*') if p.is_file()):
        if path == skip:
            continue
        digest.update(path.relative_to(root).as_posix().encode('utf-8'))
        digest.update(b'\x00')
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def write_override_artifact(staged_root, table, *, engine, recompute=None):
    """Write the runtime translation override into the staged game root.

    Layout: ``pc2android-l10n.tsv`` — the standard columns plus ``build``
    (the extraction-time fingerprint, ``<engine>:<sha256>``). Only rows with
    a target are written, deduplicated by source; every key must carry this
    engine's prefix. The language gate clears targets that still carry
    source-language kana and fails by name when nothing survives. The
    original game bytes must stay untouched: an existing artifact of the
    same name, a staged fingerprint different from ``build``, or any tree
    digest change across the write is a named failure and leaves no
    artifact behind.
    """
    root = Path(staged_root)
    if not root.is_dir():
        raise RuntimeError(f'override artifact staged root is not a directory: {root}')
    build = (table.build or '').strip()
    prefix, separator, digest = build.partition(':')
    if not separator or prefix != engine or not BUILD_RE.fullmatch(digest):
        raise RuntimeError(
            f'override artifact build {build!r} is not an extraction fingerprint <{engine}:sha256>')
    if table.engine and table.engine != engine:
        raise RuntimeError(
            f'override artifact table engine {table.engine!r} does not match adapter {engine!r}')
    artifact = root / OVERRIDE_NAME
    if artifact.exists():
        raise RuntimeError(f'stale override artifact already exists: {artifact}')
    if recompute is not None:
        staged_build = recompute(root)
        if staged_build != build:
            raise RuntimeError(
                f'override artifact fingerprint drift for {engine}: '
                f'table build {build} != staged tree {staged_build}')
    rejected = 0
    for entry in table.entries:
        if entry.target and target_leaks_source_language(entry.source, entry.target):
            entry.target = ''
            rejected += 1
    if rejected:
        record_remediation(
            f'{engine} override language gate cleared {rejected} target(s) '
            'still carrying source-language kana')
    rows = []
    by_source = {}
    for entry in table.entries:
        if not entry.target or not entry.target.strip():
            continue
        if entry.key.partition(':')[0] != engine:
            raise RuntimeError(
                f'override artifact key {entry.key!r} does not carry the {engine}: prefix')
        if not entry.source:
            raise RuntimeError(f'override artifact key {entry.key!r} has no source text')
        previous = by_source.get(entry.source)
        if previous is not None:
            if previous.target != entry.target:
                raise RuntimeError(
                    f'override artifact maps source {entry.source!r} to two different targets')
            continue
        row = TableEntry(key=entry.key, source=entry.source, target=entry.target,
                         context=entry.context, terms=tuple(entry.terms))
        by_source[entry.source] = row
        rows.append(row)
    if not rows:
        raise RuntimeError(
            f'override artifact for {engine} has no translated rows after the language gate '
            f'({rejected} rejected)')
    cells = [
        (_escape(row.key), _escape(row.source), _escape(row.target),
         _escape(row.context), _escape(_encode_terms(row.terms)), build)
        for row in rows
    ]
    before = _tree_digest(root, artifact)
    _write_rows(artifact, OVERRIDE_COLUMNS, cells)
    after = _tree_digest(root, artifact)
    if before != after:
        artifact.unlink(missing_ok=True)
        raise RuntimeError(
            f'override artifact write changed original game bytes under {root}')
    return {'override_path': str(artifact), 'rows': len(rows),
            'matched_sources': len(by_source), 'build': build,
            'language_gate': {'rejected': rejected}}


def read_override_artifact(path):
    """Read and validate a runtime override artifact.

    Mirrors the runtime loader's fail-closed checks: every required column
    present, keys unique, sources mapped to exactly one target, one build
    value of the form ``<engine>:<sha256>`` matching every key prefix.
    """
    source = Path(path)
    lines = source.read_text(encoding='utf-8-sig').splitlines()
    if not lines:
        raise RuntimeError(f'override artifact is empty: {source}')
    header = [_unescape(cell).strip().lower() for cell in lines[0].split('\t')]
    for column in OVERRIDE_COLUMNS:
        if column not in header:
            raise RuntimeError(
                f'override artifact {source.name} has no {column!r} column')
    positions = {column: header.index(column) for column in header}
    entries = []
    seen_keys = set()
    by_source = {}
    builds = set()
    for number, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        cells = [_unescape(cell) for cell in line.split('\t')]
        def cell(column):
            position = positions.get(column)
            return cells[position] if position is not None and position < len(cells) else ''
        key, text, target = cell('key').strip(), cell('source'), cell('target')
        if not key or not text:
            raise RuntimeError(
                f'override artifact {source.name} line {number} lacks key or source')
        if not target.strip():
            raise RuntimeError(
                f'override artifact {source.name} line {number} has an empty target')
        if key in seen_keys:
            raise RuntimeError(
                f'override artifact {source.name} repeats key {key!r} (line {number})')
        seen_keys.add(key)
        previous = by_source.get(text)
        if previous is not None and previous != target:
            raise RuntimeError(
                f'override artifact {source.name} maps source {text!r} to two targets '
                f'(line {number})')
        by_source[text] = target
        builds.add(cell('build').strip())
        entries.append(TableEntry(
            key=key, source=text, target=target,
            context=cell('context'), terms=_decode_terms(cell('terms'))))
    if not entries:
        raise RuntimeError(f'override artifact {source.name} has no rows')
    if len(builds) != 1:
        raise RuntimeError(
            f'override artifact {source.name} carries {len(builds)} build fingerprints, '
            'expected one')
    build = builds.pop()
    prefix, separator, digest = build.partition(':')
    if not separator or not BUILD_RE.fullmatch(digest):
        raise RuntimeError(
            f'override artifact {source.name} build {build!r} is not <engine:sha256>')
    for entry in entries:
        if entry.key.partition(':')[0] != prefix:
            raise RuntimeError(
                f'override artifact {source.name} key {entry.key!r} does not match '
                f'build engine {prefix!r}')
    return LocalizationTable(engine=prefix, entries=entries,
                             source_name=source.name, build=build)


def read_table(path):
    """Read a TSV table; the header must carry key/source/target columns."""
    source = Path(path)
    lines = source.read_text(encoding='utf-8-sig').splitlines()
    if not lines:
        raise RuntimeError(f'standard table is empty: {source}')
    header = [_unescape(cell).strip().lower() for cell in lines[0].split('\t')]
    for column in REQUIRED_COLUMNS:
        if column not in header:
            raise RuntimeError(f'standard table {source.name} has no {column!r} column')
    positions = {column: header.index(column) for column in header}
    entries = []
    seen = set()
    for number, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        cells = [_unescape(cell) for cell in line.split('\t')]
        def cell(column):
            position = positions.get(column)
            return cells[position] if position is not None and position < len(cells) else ''
        key, text = cell('key').strip(), cell('source')
        if not key or not text:
            continue
        if key in seen:
            raise RuntimeError(f'standard table {source.name} repeats key {key!r} (line {number})')
        seen.add(key)
        entries.append(TableEntry(
            key=key, source=text, target=cell('target'),
            context=cell('context'), terms=_decode_terms(cell('terms'))))
    engine = entries[0].key.split(':', 1)[0] if entries else ''
    return LocalizationTable(engine=engine, entries=entries, source_name=source.name)


def find_table(source):
    """Find the richest standard table inside a game tree.

    A table with no filled target is a template and never counts as a
    translation source. Candidates rank by filled targets, then by depth.
    """
    root = Path(source)
    if not root.is_dir():
        return None
    best = None
    for current, directories, names in os.walk(root):
        directories[:] = sorted(
            name for name in directories
            if not name.startswith('.') and name not in workbook_template.BACKEND_DIRS)
        depth = len(Path(current).relative_to(root).parts)
        for name in sorted(names):
            if not name.lower().endswith(TABLE_SUFFIX):
                continue
            path = Path(current) / name
            try:
                table = read_table(path)
            except (OSError, RuntimeError, ValueError):
                continue
            filled = table.filled_count()
            if not filled:
                continue
            rank = (-filled, depth)
            if best is None or rank < best[0]:
                best = (rank, path, table)
    if best is None:
        return None
    return best[1], best[2]


__all__ = ['LocalizationTable', 'TableEntry', 'find_table', 'read_table', 'write_table',
           'OVERRIDE_NAME', 'read_override_artifact', 'target_leaks_source_language',
           'write_override_artifact']

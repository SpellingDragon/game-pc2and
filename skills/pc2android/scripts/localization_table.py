"""Engine-neutral localization table and its TSV interchange format.

Adapters convert engine assets into this table (``key``, ``source``,
``target``, optional ``context`` and per-row ``terms``); the translation core
only fills ``target`` cells, and adapters write the table back by key with a
source check. TSV keeps the table reviewable in a spreadsheet while every row
stays a single physical line: tabs, newlines and backslashes are escaped, and
no quoting rules are involved.
"""
import os
from dataclasses import dataclass, field, replace
from pathlib import Path

import workbook_template

SCHEMA_VERSION = 1
TABLE_SUFFIX = '.tsv'
TABLE_COLUMNS = ('key', 'source', 'target', 'context', 'terms')
REQUIRED_COLUMNS = ('key', 'source', 'target')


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


def write_table(path, table):
    """Write ``table`` as TSV; returns the resolved destination path."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lines = ['\t'.join(TABLE_COLUMNS)]
    for entry in table.entries:
        lines.append('\t'.join((
            _escape(entry.key), _escape(entry.source), _escape(entry.target),
            _escape(entry.context), _escape(_encode_terms(entry.terms)),
        )))
    temporary = destination.with_name(destination.name + '.tmp')
    temporary.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    os.replace(temporary, destination)
    return destination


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


__all__ = ['LocalizationTable', 'TableEntry', 'find_table', 'read_table', 'write_table']

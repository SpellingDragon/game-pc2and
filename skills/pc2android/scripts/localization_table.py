"""Engine-neutral localization table and its TSV interchange format.

Adapters convert engine assets into this table (``key``, ``source``,
``target``, optional ``context`` and per-row ``terms``); the translation core
only fills ``target`` cells, and adapters write the table back by key with a
source check. TSV keeps the table reviewable in a spreadsheet while every row
stays a single physical line: tabs, newlines and backslashes are escaped, and
no quoting rules are involved.
"""
import functools
import hashlib
import os
import re
import unicodedata
from dataclasses import dataclass, field, replace
from pathlib import Path

import think_leak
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
MARKUP_RE = re.compile(r'\[[^\]]+\]')
_SEGMENT_RE = re.compile(
    r'[^\s\u3000、。，．,.！？!?：:；;「」『』“”‘’"\'（）()【】\[\]<>《》…—\-]+'
)
TARGET_ALLOWED_SCRIPTS = {
    'zh-Hans': frozenset({'CJK', 'LATIN'}),
    'en': frozenset({'LATIN'}),
}
TARGET_PRIMARY_SCRIPTS = {
    'zh-Hans': frozenset({'CJK'}),
    'en': frozenset({'LATIN'}),
}
TARGET_LANGUAGE_ALIASES = {
    '简体中文': 'zh-Hans',
    'english': 'en',
}
# Continuous scripts write words without whitespace delimiters.
CONTINUOUS_SCRIPTS = frozenset({
    'CJK', 'KANA', 'THAI', 'KHMER', 'LAO', 'MYANMAR', 'TIBETAN',
})
# Logographic/syllabic code points carry a full morpheme or syllable on their
# own; alphabetic scripts require 2+ adjacent letters so single cross-language
# math/kaomoji symbols (α, β, Ω, ω, Д) are not flagged as untranslated text.
SYLLABIC_OR_LOGOGRAPHIC_SCRIPTS = frozenset({'CJK', 'KANA', 'HANGUL'})

REMEDIATION = []


def record_remediation(message):
    REMEDIATION.append(message)
    print(f'[remediation] {message}', flush=True)


@functools.lru_cache(maxsize=8192)
def char_script(char):
    """Return the coarse Unicode script family for a letter, or None."""
    category = unicodedata.category(char)
    if not category.startswith('L'):
        return None
    name = unicodedata.name(char, '')
    if not name:
        return None
    for prefix in ('FULLWIDTH ', 'HALFWIDTH '):
        if name.startswith(prefix):
            name = name[len(prefix):]
    head = name.split()[0]
    if head in ('CJK', 'IDEOGRAPHIC', 'KANGXI'):
        return 'CJK'
    if head in ('HIRAGANA', 'KATAKANA', 'KATAKANA-HIRAGANA'):
        return 'KANA'
    if head == 'LATIN' or 'LATIN ' in name:
        return 'LATIN'
    if head == 'GREEK' or 'GREEK ' in name:
        return 'GREEK'
    if head == 'CYRILLIC' or 'CYRILLIC ' in name:
        return 'CYRILLIC'
    if head == 'HANGUL':
        return 'HANGUL'
    if head in (
        'MODIFIER', 'MATHEMATICAL', 'LETTERLIKE', 'SUPERSCRIPT',
        'SUBSCRIPT', 'DOUBLE-STRUCK', 'BLACK-LETTER', 'SCRIPT',
    ):
        return 'LATIN' if 'LETTER' in name else None
    return head


@functools.lru_cache(maxsize=4096)
def _combining_script(char):
    category = unicodedata.category(char)
    if category not in ('Mn', 'Mc'):
        return None
    name = unicodedata.name(char, '')
    if not name:
        return None
    head = name.split()[0]
    if head == 'COMBINING':
        return 'COMBINING'
    if head in ('HIRAGANA', 'KATAKANA', 'KATAKANA-HIRAGANA'):
        return 'KANA'
    return head


def is_continuous_script(char):
    return char_script(char) in CONTINUOUS_SCRIPTS


def canonical_language(language):
    if not isinstance(language, str):
        return None
    if language in TARGET_ALLOWED_SCRIPTS:
        return language
    return TARGET_LANGUAGE_ALIASES.get(language.strip().lower())


def allowed_scripts_for(language):
    return TARGET_ALLOWED_SCRIPTS.get(language)


def foreign_script_runs(text, language='zh-Hans'):
    """Return unique contiguous runs of scripts disallowed for ``language``."""
    allowed = allowed_scripts_for(language)
    if not text or allowed is None:
        return []
    plain = MARKUP_RE.sub('', text)
    runs = []
    cur_script = None
    cur_chars = []
    letter_count = 0

    def flush():
        nonlocal cur_script, cur_chars, letter_count
        if cur_script is not None:
            min_len = 1 if cur_script in SYLLABIC_OR_LOGOGRAPHIC_SCRIPTS else 2
            if letter_count >= min_len:
                token = ''.join(cur_chars)
                if token not in runs:
                    runs.append(token)
        cur_script = None
        cur_chars = []
        letter_count = 0

    for ch in plain:
        script = char_script(ch)
        if script is not None:
            if script in allowed:
                flush()
            elif script == cur_script:
                cur_chars.append(ch)
                letter_count += 1
            else:
                flush()
                cur_script = script
                cur_chars = [ch]
                letter_count = 1
            continue
        mark = _combining_script(ch)
        if cur_script is not None and mark in (cur_script, 'COMBINING'):
            cur_chars.append(ch)
        else:
            flush()
    flush()
    return runs


def foreign_script_segments(text, language='zh-Hans'):
    """Return unique punctuation-bounded segments carrying foreign scripts."""
    allowed = allowed_scripts_for(language)
    if not text or allowed is None:
        return []
    plain = MARKUP_RE.sub('', text)
    chunks = []
    for match in _SEGMENT_RE.findall(plain):
        if foreign_script_runs(match, language) and match not in chunks:
            chunks.append(match)
    if not chunks:
        chunks.extend(foreign_script_runs(plain, language))
    return chunks


def has_foreign_script(text, language='zh-Hans'):
    return bool(foreign_script_runs(text, language))


def has_target_script(text, language='zh-Hans'):
    primary = TARGET_PRIMARY_SCRIPTS.get(language)
    if primary is None:
        return True
    plain = MARKUP_RE.sub('', text or '')
    return any(char_script(ch) in primary for ch in plain)


def target_leaks_source_language(source, target, language='zh-Hans'):
    """True when ``target`` (outside markup) carries scripts outside ``language``."""
    if not target:
        return False
    return has_foreign_script(target, language)


_JSON_JOIN_RE = re.compile(r'[”"][,，]\s*[“"]')
_CORRUPTION_MARKERS = (
    '```json', '输出：[', '输出：{', '输出:[', '输出:{', '输出格式：',
    '原json结构', '原数组等长', 'json 字符串数组', '# 目标文本列表',
    '提示：仅展示', '注意：输出仅包含', '✨ 翻译完成 ✨',
    '{"source"', '"corrected"', 'source":', 'draft":', '["', '"]',
    '修正后译文', '%e3%', '%e6%', '\\u4e', '\\u6',
)


def is_forbidden_control_char(ch):
    """Return True for Unicode Cc characters other than CR/LF/TAB."""
    return unicodedata.category(ch) == 'Cc' and ch not in ('\n', '\r', '\t')


def has_forbidden_control_chars(text):
    """Return True when ``text`` contains any forbidden Cc control character."""
    return bool(text) and any(is_forbidden_control_char(ch) for ch in text)


def strip_forbidden_control_chars(text):
    """Remove forbidden Cc control characters while keeping CR/LF/TAB intact."""
    if not text:
        return ''
    if not has_forbidden_control_chars(text):
        return text
    return ''.join(ch for ch in text if not is_forbidden_control_char(ch))


def _strip_safe_whitespace(text):
    if not has_forbidden_control_chars(text):
        return text.strip()
    start = 0
    end = len(text)
    while start < end and text[start].isspace() and not is_forbidden_control_char(text[start]):
        start += 1
    while end > start and text[end - 1].isspace() and not is_forbidden_control_char(text[end - 1]):
        end -= 1
    return text[start:end]


def has_structured_corruption(target, source=''):
    """Return True when ``target`` leaks LaTeX box hallucinations or JSON framing."""
    if not target:
        return False
    src = source or ''
    lowered = target.lower()
    src_lowered = src.lower()
    if 'oxed{' in lowered and 'oxed{' not in src_lowered:
        return True
    stripped = _strip_safe_whitespace(target)
    if stripped in (']', '}', '[', '{') and src.strip() != stripped:
        return True
    lstripped = target.lstrip()
    if lstripped.startswith((']', '}')) and not src.lstrip().startswith(lstripped[0]):
        return True
    if any(marker in lowered and marker not in src_lowered for marker in _CORRUPTION_MARKERS):
        return True
    if (
        len(_JSON_JOIN_RE.findall(target)) >= 2
        and len(_JSON_JOIN_RE.findall(target)) > len(_JSON_JOIN_RE.findall(src))
    ):
        return True
    return False


def is_corrupted_target(source, target):
    """Return True when ``target`` carries forbidden control chars or structured leaks."""
    if not target:
        return False
    if has_forbidden_control_chars(target):
        return True
    if has_structured_corruption(target, source):
        return True
    if think_leak.detect(target, source or '').leaked:
        return True
    return False


def sanitize_table_targets(table, *, engine=None):
    """Clear table targets with forbidden control chars or corrupted structure."""
    rejected = 0
    for entry in table.entries:
        target = getattr(entry, 'target', '')
        if not target:
            continue
        source = getattr(entry, 'source', '')
        if is_corrupted_target(source, target):
            entry.target = ''
            rejected += 1
    if rejected:
        prefix = f'{engine} ' if engine else ''
        record_remediation(
            f'{prefix}control-char gate cleared {rejected} target(s) '
            'carrying forbidden control chars or corrupted structure')
    return rejected


def sanitize_mapping_targets(mapping, *, engine=None):
    """Return ``(cleaned, rejected)`` with corrupted targets omitted."""
    cleaned = {}
    rejected = 0
    for source, target in (mapping or {}).items():
        if target and is_corrupted_target(source, target):
            rejected += 1
            continue
        cleaned[source] = target
    if rejected:
        prefix = f'{engine} ' if engine else ''
        record_remediation(
            f'{prefix}control-char gate rejected {rejected} target(s) '
            'carrying forbidden control chars or corrupted structure')
    return cleaned, rejected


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
    engine's prefix. The language gate clears targets carrying scripts outside
    the target language and fails by name when nothing survives. The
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
    ctrl_rejected = sanitize_table_targets(table, engine=f'{engine} override')
    rejected = 0
    language = table.locale or 'zh-Hans'
    for entry in table.entries:
        if entry.target and target_leaks_source_language(entry.source, entry.target, language):
            entry.target = ''
            rejected += 1
    if rejected:
        record_remediation(
            f'{engine} override language gate cleared {rejected} target(s) '
            f'carrying scripts outside {language}')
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
        detail = f'{rejected} rejected'
        if ctrl_rejected:
            detail = (
                f'{ctrl_rejected} control-char rejected, '
                f'{rejected} language rejected'
            )
        raise RuntimeError(
            f'override artifact for {engine} has no translated rows after the language gate '
            f'({detail})')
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
            'language_gate': {'rejected': rejected},
            'control_gate': {'rejected': ctrl_rejected}}


def read_override_artifact(path):
    """Read and validate a runtime override artifact.

    Mirrors the runtime loader's fail-closed checks: every required column
    present, keys unique, sources mapped to exactly one target, one build
    value of the form ``<engine>:<sha256>`` matching every key prefix.
    """
    source = Path(path)
    lines = source.read_text(encoding='utf-8-sig').replace('\r\n', '\n').replace('\r', '\n').split('\n')
    if not lines or (len(lines) == 1 and not lines[0]):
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
        if has_forbidden_control_chars(target):
            raise RuntimeError(
                f'override artifact {source.name} line {number} carries forbidden control character(s)')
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


__all__ = ['CONTINUOUS_SCRIPTS', 'LocalizationTable', 'OVERRIDE_NAME',
           'SYLLABIC_OR_LOGOGRAPHIC_SCRIPTS', 'TARGET_ALLOWED_SCRIPTS',
           'TARGET_PRIMARY_SCRIPTS', 'TableEntry', 'allowed_scripts_for',
           'char_script', 'find_table', 'foreign_script_runs',
           'foreign_script_segments', 'has_forbidden_control_chars',
           'has_foreign_script', 'has_structured_corruption',
           'has_target_script', 'is_continuous_script',
           'is_corrupted_target', 'is_forbidden_control_char',
           'read_override_artifact', 'read_table',
           'sanitize_mapping_targets', 'sanitize_table_targets',
           'strip_forbidden_control_chars', 'target_leaks_source_language',
           'write_override_artifact', 'write_table']

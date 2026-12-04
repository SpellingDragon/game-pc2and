"""RPG Maker MV/MZ text extraction and write-back on staged WebView assets.

The WebView pipeline copies the game's ``www`` tree into a staging directory
before building; this adapter translates that staged copy in place. The original
game directory is never opened for writing, so a build that fails midway leaves
the user's game untouched.

RPG Maker stores every piece of player-visible text in ``data/*.json``: event
command lists (dialogue lines, scroll text, choices), database records and
troop event lists. A translation must preserve the command sequence and the
JSON shape exactly, because the engine reads the file as a script, not as text.
A translation whose line count differs from the source would silently change
how many message boxes the event shows, so such a unit keeps its source text.
"""
import json
import os
import re
import tempfile
from pathlib import Path

from localization_core import validate_report

DATA_DIR = 'data'
JSON_SUFFIX = '.json'

# Database files whose records carry player-visible strings in fixed fields.
DATABASE_FILES = frozenset({
    'Actors', 'Classes', 'Items', 'Weapons', 'Armors', 'Enemies', 'Skills', 'States',
})
DATABASE_FIELDS = (
    'name', 'description', 'message', 'message1', 'message2', 'message3', 'message4',
)

# Event command codes that carry translatable text.
TEXT_COMMAND_CODES = frozenset({401, 405})
CHOICE_COMMAND_CODE = 102
# Script commands: the payload is JavaScript, its strings cannot be classified
# statically, so the whole line is protected and never translated.
SCRIPT_COMMAND_CODES = frozenset({355, 655})
# Comment commands carry no player-visible text.
COMMENT_COMMAND_CODES = frozenset({108, 408})

# Control codes the engine renders as markup rather than as text, transcribed
# from the RPG Maker MZ help page "Messages"; the MV page of the same name lists
# the same codes except \PX, \PY and \FS. They are swapped for private-use
# tokens before a text unit is looked up, so a catalog entry cannot accidentally
# match a half-tokenised variant and a model cannot rewrite them as ordinary
# characters. The engine recognises no lowercase variant; ``%1`` is the
# skill/item message placeholder.
ESCAPE_TOKENS = (
    '\\V[', '\\N[', '\\P[', '\\G', '\\C[', '\\I[', '\\{', '\\}', '\\\\',
    '\\$', '\\.', '\\|', '\\!', '\\>', '\\<', '\\^',
    '\\PX[', '\\PY[', '\\FS[',
    '%1',
)
_ESCAPE_PATTERN = re.compile('|'.join(re.escape(token) for token in ESCAPE_TOKENS))
_TOKEN_OPEN = '\ue000'
_TOKEN_CLOSE = '\ue001'

# A message line break is a real newline or the ``[r]`` marker some plugins use.
_LINE_SPLIT = re.compile(r'\r\n|\r|\n|\[r\]')

REMEDIATION = []


def record_remediation(message):
    REMEDIATION.append(message)
    print(f'[remediation] {message}', flush=True)


def protect_escapes(text):
    """Return ``(masked, tokens)`` with control codes swapped for tokens."""
    tokens = []

    def replace(match):
        tokens.append(match.group(0))
        return f'{_TOKEN_OPEN}{len(tokens) - 1}{_TOKEN_CLOSE}'

    return _ESCAPE_PATTERN.sub(replace, text), tokens


def restore_escapes(text, tokens):
    """Put the protected control codes back into ``text``."""
    if not tokens:
        return text

    def replace(match):
        position = int(match.group(1))
        return tokens[position] if position < len(tokens) else match.group(0)

    return re.sub(f'{_TOKEN_OPEN}(\\d+){_TOKEN_CLOSE}', replace, text)


def _line_count(text):
    return len(_LINE_SPLIT.split(text))


def _is_command(node):
    return (
        isinstance(node, dict)
        and isinstance(node.get('code'), int)
        and isinstance(node.get('parameters'), list)
    )


def _iter_commands(node):
    """Yield every event command dict below ``node`` in document order."""
    if isinstance(node, dict):
        if _is_command(node):
            yield node
            return
        for value in node.values():
            yield from _iter_commands(value)
    elif isinstance(node, list):
        for value in node:
            yield from _iter_commands(value)


def _iter_units(document, stem):
    """Yield ``(setter, text)`` pairs; ``setter(value)`` writes a unit back."""
    if stem in DATABASE_FILES and isinstance(document, list):
        for record in document:
            if not isinstance(record, dict):
                continue
            for field in DATABASE_FIELDS:
                text = record.get(field)
                if isinstance(text, str) and text.strip():
                    yield (lambda value, record=record, field=field:
                           record.__setitem__(field, value)), text
    for command in _iter_commands(document):
        code = command['code']
        if code in TEXT_COMMAND_CODES:
            parameters = command['parameters']
            if parameters and isinstance(parameters[0], str) and parameters[0].strip():
                yield (lambda value, parameters=parameters:
                       parameters.__setitem__(0, value)), parameters[0]
        elif code == CHOICE_COMMAND_CODE:
            parameters = command['parameters']
            if not parameters or not isinstance(parameters[0], list):
                continue
            choices = parameters[0]
            for position, choice in enumerate(choices):
                if isinstance(choice, str) and choice.strip():
                    yield (lambda value, choices=choices, position=position:
                           choices.__setitem__(position, value)), choice
                elif isinstance(choice, dict) and isinstance(choice.get('text'), str) \
                        and choice['text'].strip():
                    yield (lambda value, choice=choice:
                           choice.__setitem__('text', value)), choice['text']
        # Script and comment commands are deliberately left alone.


def _data_files(data_dir):
    return sorted(path for path in data_dir.glob(f'*{JSON_SUFFIX}') if path.is_file())


def _data_dir(assets):
    data_dir = Path(assets).resolve() / DATA_DIR
    if not data_dir.is_dir():
        raise FileNotFoundError(f'RPG Maker data directory not found: {data_dir}')
    return data_dir


def _detect_indent(text):
    for line in text.splitlines()[1:]:
        stripped = line.lstrip(' \t')
        if stripped and stripped != line:
            return line[:len(line) - len(stripped)]
    return None


def _load_json(path):
    text = path.read_text(encoding='utf-8')
    return json.loads(text), _detect_indent(text), text.endswith('\n')


def _write_json(path, document, indent, trailing_newline):
    handle, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + '.', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as stream:
            json.dump(document, stream, ensure_ascii=False, indent=indent)
            if trailing_newline:
                stream.write('\n')
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def extract_texts(assets):
    """Return ``{relative data JSON path: [text unit, ...]}`` for staged assets.

    Units keep their control codes verbatim; protection happens when a unit is
    looked up, so the same rows can feed a model and match a shipped workbook.
    """
    data_dir = _data_dir(assets)
    root = data_dir.parent
    scripts = {}
    for path in _data_files(data_dir):
        document, _, _ = _load_json(path)
        relative = path.relative_to(root).as_posix()
        scripts[relative] = [text for _, text in _iter_units(document, path.stem)]
    return scripts


def _catalog_index(catalog):
    mapping = catalog.exact_map() if hasattr(catalog, 'exact_map') else dict(catalog)
    index = {}
    for source, target in mapping.items():
        masked, _ = protect_escapes(source)
        index.setdefault(masked, target)
    return index


def apply_translations(assets, catalog):
    """Write catalog translations into the staged ``data/*.json`` files.

    Units whose translation has a different line count than the source keep the
    source text and are reported as unmatched; the command sequence and the JSON
    shape are never touched.
    """
    data_dir = _data_dir(assets)
    root = data_dir.parent
    index = _catalog_index(catalog)
    scripts_total = matched = multiline = unmatched = 0
    remediations = []
    for path in _data_files(data_dir):
        document, indent, trailing_newline = _load_json(path)
        relative = path.relative_to(root).as_posix()
        changed = False
        for position, (setter, source) in enumerate(_iter_units(document, path.stem)):
            scripts_total += 1
            if _line_count(source) > 1:
                multiline += 1
            masked, tokens = protect_escapes(source)
            target = index.get(masked)
            if target is None:
                unmatched += 1
                continue
            target = restore_escapes(target, tokens)
            if _line_count(target) != _line_count(source):
                unmatched += 1
                message = f'rpgm line-count mismatch: {relative}#{position}'
                record_remediation(message)
                remediations.append(message)
                continue
            matched += 1
            if target != source:
                setter(target)
                changed = True
        if changed:
            _write_json(path, document, indent, trailing_newline)
    report = {
        'engine': 'rpgm',
        'scripts_total': scripts_total,
        'matched': matched,
        'multiline': multiline,
        'unmatched': unmatched,
        'override_path': str(data_dir),
        'original_unchanged': True,
        'encoding': 'utf-8',
        'remediations': remediations,
    }
    validate_report(report)
    return report


def extract_units(assets):
    """Return ``[(key, text)]`` with ``rpgm:<relative data file>#<ordinal>`` keys.

    The ordinal is the position in :func:`_iter_units` order, which is stable
    for one game version and identical when the same file is walked again.
    """
    data_dir = _data_dir(assets)
    root = data_dir.parent
    units = []
    for path in _data_files(data_dir):
        document, _, _ = _load_json(path)
        relative = path.relative_to(root).as_posix()
        for position, (_, text) in enumerate(_iter_units(document, path.stem)):
            units.append((f'rpgm:{relative}#{position}', text))
    return units


def apply_table(assets, table):
    """Write a standard table back by key; every hit verifies the live source."""
    data_dir = _data_dir(assets)
    root = data_dir.parent
    expected = {
        entry.key: entry for entry in table.entries
        if entry.target and entry.target != entry.source
    }
    scripts_total = matched = multiline = unmatched = 0
    remediations = []
    for path in _data_files(data_dir):
        document, indent, trailing_newline = _load_json(path)
        relative = path.relative_to(root).as_posix()
        changed = False
        for position, (setter, source) in enumerate(_iter_units(document, path.stem)):
            scripts_total += 1
            if _line_count(source) > 1:
                multiline += 1
            entry = expected.get(f'rpgm:{relative}#{position}')
            if entry is None:
                unmatched += 1
                continue
            if entry.source != source:
                unmatched += 1
                message = f'rpgm table source drift: {relative}#{position}'
                record_remediation(message)
                remediations.append(message)
                continue
            target = entry.target
            if _line_count(target) != _line_count(source):
                unmatched += 1
                message = f'rpgm line-count mismatch: {relative}#{position}'
                record_remediation(message)
                remediations.append(message)
                continue
            matched += 1
            if target != source:
                setter(target)
                changed = True
        if changed:
            _write_json(path, document, indent, trailing_newline)
    report = {
        'engine': 'rpgm',
        'scripts_total': scripts_total,
        'matched': matched,
        'multiline': multiline,
        'unmatched': unmatched,
        'override_path': str(data_dir),
        'original_unchanged': True,
        'encoding': 'utf-8',
        'remediations': remediations,
    }
    validate_report(report)
    return report

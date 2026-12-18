"""Godot 3/4 (GDScript and C#) text extraction, .po write-back and zh font fallback.

Read-only extraction walks a Godot project directory (``project.godot`` is the
project marker) and collects display text in deterministic order:

* ``.tscn``/``.tres`` visible UI text properties (``text``, ``title``,
  ``dialog_text``, ``placeholder_text``, ``tooltip_text``, ``hint_tooltip``,
  ``window_title``, ``bbcode_text``);
* GDScript ``.gd`` and C# ``.cs`` string literals passed to ``tr()``/``Tr()``
  and literals carrying kana or ideographs (dialogue and menu text), with
  escapes decoded and resource paths, blank strings and number/symbol-only
  tokens left out;
* existing ``.csv``/``.po`` translation tables shipped with the project.

Keys are ``godot:<relative posix path>#<ordinal>``; the ordinal is the
zero-based position of the emitted unit inside its file, so two runs on the
same tree return the same sequence. A directory without ``project.godot``
fails by name instead of yielding an empty table.

Write-back targets a staged copy only: it writes a GNU Gettext ``.po`` file
(``res://pc2a_l10n.po``), registers it in ``project.godot`` under
``[internationalization]`` with the array type of that Godot generation
(``PackedStringArray`` for Godot 4 / config_version 5, ``PoolStringArray`` for
Godot 3 / config_version 4) and installs a small ``pc2a_l10n_boot.gd`` autoload
that selects the locale at startup. Repeating the write leaves every byte
identical. Font fallback copies a covering CJK font into the staged root and
registers it through ``[gui] theme/custom_font``; without one it raises by name.
"""
import csv
import hashlib
import io
import json
import os
import re
from pathlib import Path

import font_fallback

ENGINE = 'godot'
KEY_PREFIX = 'godot:'
PO_NAME = 'pc2a_l10n.po'
PO_RESOURCE = 'res://' + PO_NAME
BOOT_NAME = 'pc2a_l10n_boot.gd'
BOOT_RESOURCE = 'res://' + BOOT_NAME
L10N_AUTOLOAD = 'Pc2aL10nBoot'
LOCALE = 'zh_CN'
CONFIG_VERSION_TO_MAJOR = {4: 3, 5: 4}
MAJOR_TO_CONFIG_VERSION = {3: 4, 4: 5}
FONT_BASE_NAME = 'pc2a_zh_font'
FONT_TRES_NAME = 'pc2a_zh_font.tres'
FONT_TRES_RESOURCE = 'res://' + FONT_TRES_NAME
SKIP_DIRS = frozenset({
    '.git', '.godot', '.import', '.svn', '.hg', '.idea', '__pycache__', 'node_modules',
})
GENERATED_NAMES = frozenset({PO_NAME, BOOT_NAME})
SCENE_SUFFIXES = ('.tscn', '.tres')
SCRIPT_SUFFIXES = ('.gd', '.cs')
TABLE_SUFFIXES = ('.csv', '.po')
SCAN_SUFFIXES = SCENE_SUFFIXES + SCRIPT_SUFFIXES + TABLE_SUFFIXES
UI_TEXT_PROPERTIES = (
    'bbcode_text', 'dialog_text', 'hint_tooltip', 'placeholder_text', 'text', 'title',
    'tooltip_text', 'window_title',
)
UI_PROPERTY_RE = re.compile(
    r'^[ \t]*(?P<prop>'
    + '|'.join(sorted(UI_TEXT_PROPERTIES, key=len, reverse=True))
    + r')[ \t]*=[ \t]*"(?P<value>(?:[^"\\]|\\.)*)"[ \t]*(?:#.*)?$',
    re.MULTILINE,
)
TEXT_CHARACTER = re.compile('[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9d]')
RESOURCE_PATH_RE = re.compile(r'^(?:res|user|uid|http|https|ftp)://', re.I)
ASSET_PATH_RE = re.compile(
    r'^[\w./\\-]+\.(?:png|jpe?g|webp|svg|bmp|tga|ogg|wav|mp3|flac|ttf|otf|ttc|woff2?|'
    r'tscn|tres|gd|cs|csproj|import|cfg|json|xml|txt)$',
    re.I,
)
PLACEHOLDER_RE = re.compile(r'%[-+0-9.#*]*[sSdDfiouxXeEgGcCpT%]')
TR_CALL_NAMES = frozenset({'tr', 'Tr', 'Translate'})
SYSTEM_FONT_CANDIDATES = (
    '/System/Library/Fonts/PingFang.ttc',
    '/System/Library/Fonts/Hiragino Sans GB.ttc',
    '/System/Library/Fonts/STHeiti Light.ttc',
    '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
    '/System/Library/Fonts/Supplemental/Songti.ttc',
    '/Library/Fonts/Arial Unicode.ttf',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
    '/usr/share/fonts/truetype/arphic/uming.ttc',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
)


class GodotLocalizationError(RuntimeError):
    """A Godot localization source, table or font contract failed."""


def _read_text(path):
    path = Path(path)
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise GodotLocalizationError(f'Cannot read Godot localization source {path}: {error}') from error
    for encoding in ('utf-8-sig', 'cp932', 'gbk'):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise GodotLocalizationError(f'Godot localization source is not a decodable text file: {path}')


def project_config_version(project_root):
    """Return the Godot ``config_version`` (4 for Godot 3, 5 for Godot 4)."""
    root = Path(project_root)
    project_file = root / 'project.godot'
    if not project_file.is_file():
        raise GodotLocalizationError(f'Godot localization requires project.godot under {root}')
    text = _read_text(project_file)
    match = re.search(r'^\s*config_version\s*=\s*(\d+)\s*$', text, re.MULTILINE)
    if match:
        version = int(match.group(1))
        if version not in CONFIG_VERSION_TO_MAJOR:
            raise GodotLocalizationError(
                f'Unsupported Godot project config_version: {version} ({project_file})')
        return version
    feature = re.search(r'config/features\s*=\s*(?:Packed|Pool)StringArray\(\s*"(\d+)\.', text)
    if feature and int(feature.group(1)) in MAJOR_TO_CONFIG_VERSION:
        return MAJOR_TO_CONFIG_VERSION[int(feature.group(1))]
    raise GodotLocalizationError(f'Godot project.godot has no supported config_version: {project_file}')


def project_major(project_root):
    return CONFIG_VERSION_TO_MAJOR[project_config_version(project_root)]


def _project_files(root):
    root = Path(root)
    files = []
    for current, directories, names in os.walk(root):
        directories[:] = sorted(
            name for name in directories
            if not name.startswith('.') and name not in SKIP_DIRS
        )
        for name in sorted(names):
            if name.startswith('.'):
                continue
            path = Path(current) / name
            if not path.is_file():
                continue
            if path.suffix.lower() not in SCAN_SUFFIXES:
                continue
            files.append(path)
    files.sort(key=lambda path: path.relative_to(root).as_posix())
    return files


def project_fingerprint(project_root):
    """Return ``godot:<sha256>`` over the project's text-bearing source files."""
    root = Path(project_root)
    project_config_version(root)
    relatives = ['project.godot']
    for path in _project_files(root):
        if path.name in GENERATED_NAMES:
            continue
        relatives.append(path.relative_to(root).as_posix())
    digest = hashlib.sha256()
    for relative in sorted(set(relatives)):
        digest.update(relative.encode('utf-8'))
        digest.update(b'\0')
        digest.update(hashlib.sha256((root / relative).read_bytes()).digest())
    return f'{ENGINE}:{digest.hexdigest()}'


def _is_translatable(text):
    if not isinstance(text, str):
        return False
    stripped = text.strip()
    if not stripped:
        return False
    if RESOURCE_PATH_RE.match(stripped) or ASSET_PATH_RE.match(stripped):
        return False
    remainder = PLACEHOLDER_RE.sub('', stripped)
    return any(character.isalpha() for character in remainder)


def _unescape_godot(text):
    simple = {
        'n': '\n', 't': '\t', 'r': '\r', 'a': '\a', 'b': '\b', 'f': '\f', 'v': '\v',
        '\\': '\\', '"': '"', "'": "'", '0': '\0',
    }
    out = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char != '\\' or index + 1 >= length:
            out.append(char)
            index += 1
            continue
        nxt = text[index + 1]
        if nxt == 'u':
            if index + 2 < length and text[index + 2] == '{':
                close = text.find('}', index + 3)
                if close > 0:
                    try:
                        out.append(chr(int(text[index + 3:close], 16)))
                    except ValueError:
                        out.append(text[index:close + 1])
                    index = close + 1
                    continue
            if index + 6 <= length:
                try:
                    out.append(chr(int(text[index + 2:index + 6], 16)))
                    index += 6
                    continue
                except ValueError:
                    pass
        if nxt == 'U' and index + 10 <= length:
            try:
                out.append(chr(int(text[index + 2:index + 10], 16)))
                index += 10
                continue
            except ValueError:
                pass
        if nxt == '\n':
            index += 2
            continue
        if nxt in simple:
            out.append(simple[nxt])
            index += 2
            continue
        out.append(nxt)
        index += 2
    return ''.join(out)


def _read_quoted(text, start, quote, *, verbatim=False, raw=False):
    index = start + len(quote)
    length = len(text)
    pieces = []
    while index < length:
        if not verbatim and not raw and text[index] == '\\':
            if index + 1 < length:
                pieces.append(text[index:index + 2])
                index += 2
                continue
            pieces.append(text[index])
            index += 1
            continue
        if verbatim and text[index] == '"':
            if index + 1 < length and text[index + 1] == '"':
                pieces.append('""')
                index += 2
                continue
            index += 1
            return ''.join(pieces).replace('""', '"'), index
        if text.startswith(quote, index):
            index += len(quote)
            raw_value = ''.join(pieces)
            if raw:
                return raw_value, index
            if verbatim:
                return raw_value.replace('""', '"'), index
            return _unescape_godot(raw_value), index
        if len(quote) == 1 and text[index] == '\n':
            break
        pieces.append(text[index])
        index += 1
    raw_value = ''.join(pieces)
    if verbatim:
        return raw_value.replace('""', '"'), index
    if raw:
        return raw_value, index
    return _unescape_godot(raw_value), index


def _identifier_char_before(text, position):
    return position > 0 and (text[position - 1].isalnum() or text[position - 1] == '_')


def _preceded_by_call(text, position):
    index = position - 1
    while index >= 0 and text[index] in ' \t\r\n':
        index -= 1
    if index < 0 or text[index] != '(':
        return False
    index -= 1
    while index >= 0 and text[index] in ' \t\r\n':
        index -= 1
    end = index + 1
    while index >= 0 and (text[index].isalnum() or text[index] == '_'):
        index -= 1
    return text[index + 1:end] in TR_CALL_NAMES


def _script_strings(text, language):
    """Yield ``(position, decoded value)`` for every string literal in source order."""
    results = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if language == 'gdscript':
            if char == '#':
                end = text.find('\n', index)
                index = length if end < 0 else end + 1
                continue
            if char in ('"', "'"):
                if text.startswith(char * 3, index):
                    value, end = _read_quoted(text, index, char * 3)
                else:
                    value, end = _read_quoted(text, index, char)
                results.append((index, value))
                index = end
                continue
            if (char in ('r', 'R') and index + 1 < length and text[index + 1] in ('"', "'")
                    and not _identifier_char_before(text, index)):
                value, end = _read_quoted(text, index + 1, text[index + 1], raw=True)
                results.append((index, value))
                index = end
                continue
            if char in ('&', '^') and index + 1 < length and text[index + 1] in ('"', "'"):
                _, end = _read_quoted(text, index + 1, text[index + 1])
                index = end
                continue
            index += 1
            continue
        if char == '/' and index + 1 < length and text[index + 1] == '/':
            end = text.find('\n', index)
            index = length if end < 0 else end + 1
            continue
        if char == '/' and index + 1 < length and text[index + 1] == '*':
            end = text.find('*/', index + 2)
            index = length if end < 0 else end + 2
            continue
        if char == '@' and index + 1 < length and text[index + 1] == '"':
            value, end = _read_quoted(text, index + 1, '"', verbatim=True)
            results.append((index, value))
            index = end
            continue
        if char == '$' and index + 1 < length:
            if text[index + 1] == '"':
                value, end = _read_quoted(text, index + 1, '"')
                results.append((index, value))
                index = end
                continue
            if text[index + 1] == '@' and index + 2 < length and text[index + 2] == '"':
                value, end = _read_quoted(text, index + 2, '"', verbatim=True)
                results.append((index, value))
                index = end
                continue
        if char == '"':
            value, end = _read_quoted(text, index, '"')
            results.append((index, value))
            index = end
            continue
        if char == "'":
            cursor = index + 1
            while cursor < length:
                if text[cursor] == '\\':
                    cursor += 2
                    continue
                if text[cursor] == "'":
                    cursor += 1
                    break
                if text[cursor] == '\n':
                    break
                cursor += 1
            index = cursor if cursor > index else index + 1
            continue
        index += 1
    return results


def _script_texts(text, language):
    out = []
    for position, value in _script_strings(text, language):
        if not _is_translatable(value):
            continue
        if _preceded_by_call(text, position) or TEXT_CHARACTER.search(value):
            out.append(value)
    return out


def _scene_texts(text):
    normalized = text.replace('\r\n', '\n').replace('\r', '\n')
    out = []
    for match in UI_PROPERTY_RE.finditer(normalized):
        value = _unescape_godot(match.group('value'))
        if _is_translatable(value):
            out.append(value)
    return out


def _csv_texts(text):
    try:
        rows = list(csv.reader(io.StringIO(text)))
    except csv.Error as error:
        raise GodotLocalizationError(f'Invalid Godot CSV translation table: {error}') from error
    if not rows:
        return []
    data_rows = rows
    if rows[0] and rows[0][0].strip().lower() == 'keys':
        data_rows = rows[1:]
    out = []
    for row in data_rows:
        for cell in row:
            value = cell.strip()
            if _is_translatable(value):
                out.append(value)
    return out


def _po_unquote(chunk):
    chunk = chunk.strip()
    if not chunk.startswith('"'):
        return ''
    end = chunk.rfind('"')
    if end <= 0:
        return ''
    return _unescape_godot(chunk[1:end])


def _po_texts(text):
    blocks = []
    block = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            if block:
                blocks.append(block)
                block = []
            continue
        block.append(line)
    if block:
        blocks.append(block)
    out = []
    for block in blocks:
        fields = {}
        current = None
        for line in block:
            if line.startswith('#'):
                continue
            match = re.match(r'^(msgid_plural|msgctxt|msgstr(?:\[\d+\])?|msgid)\s+(.*)$', line)
            if match:
                current = match.group(1).split('[', 1)[0]
                fields.setdefault(current, []).append(_po_unquote(match.group(2)))
                continue
            if line.startswith('"') and current is not None:
                fields[current].append(_po_unquote(line))
        source = ''.join(fields.get('msgid', []))
        if source and _is_translatable(source):
            out.append(source)
    return out


def extract_units(project_root):
    """Return ``[(key, source)]`` for every translatable unit, in deterministic order."""
    root = Path(project_root)
    project_config_version(root)
    units = []
    seen = set()
    for path in _project_files(root):
        if path.name in GENERATED_NAMES:
            continue
        suffix = path.suffix.lower()
        relative = path.relative_to(root).as_posix()
        text = _read_text(path)
        if suffix in SCENE_SUFFIXES:
            sources = _scene_texts(text)
        elif suffix == '.gd':
            sources = _script_texts(text, 'gdscript')
        elif suffix == '.cs':
            sources = _script_texts(text, 'csharp')
        elif suffix == '.csv':
            sources = _csv_texts(text)
        else:
            sources = _po_texts(text)
        for ordinal, source in enumerate(sources):
            key = f'{KEY_PREFIX}{relative}#{ordinal}'
            if key in seen:
                raise GodotLocalizationError(f'Godot localization key collision: {key}')
            seen.add(key)
            units.append((key, source))
    return units


def _quote_config_string(value):
    return json.dumps(str(value), ensure_ascii=False)


def _write_if_changed(path, text):
    path = Path(path)
    payload = text.encode('utf-8')
    if path.is_file():
        try:
            if path.read_bytes() == payload:
                return False
        except OSError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.pc2a-tmp')
    try:
        temporary.write_bytes(payload)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return True


def _set_project_settings(path, values):
    """Set ConfigFile keys by section while keeping unrelated lines intact."""
    path = Path(path)
    raw = _read_text(path)
    newline = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.splitlines(keepends=True)
    sections = {}
    for index, line in enumerate(lines):
        match = re.match(r'^\s*\[([^\]]+)\]\s*(?:\r?\n)?$', line)
        if match:
            sections.setdefault(match.group(1), []).append(index)
    changed = False
    for section, entries in values.items():
        indexes = sections.get(section, [])
        if not indexes:
            if lines and lines[-1].strip():
                lines.append(newline)
            lines.append(f'[{section}]{newline}')
            start = len(lines)
            sections[section] = [start - 1]
            indexes = [start - 1]
        start = indexes[0] + 1
        end = len(lines)
        if len(indexes) > 1:
            end = indexes[1]
        else:
            for index in range(start, len(lines)):
                if re.match(r'^\s*\[[^\]]+\]\s*(?:\r?\n)?$', lines[index]):
                    end = index
                    break
        for key, value in entries.items():
            pattern = re.compile(rf'^(\s*){re.escape(key)}\s*=')
            replacement = f'{key}={value}{newline}'
            matched = False
            for index in range(start, end):
                if pattern.match(lines[index]):
                    indent = pattern.match(lines[index]).group(1)
                    desired = indent + replacement
                    if lines[index] != desired:
                        lines[index] = desired
                        changed = True
                    matched = True
                    break
            if not matched:
                insert_at = end
                while insert_at > start and not lines[insert_at - 1].strip():
                    insert_at -= 1
                lines.insert(insert_at, replacement)
                changed = True
                end += 1
                for name in sections:
                    sections[name] = [i + (i >= insert_at) for i in sections[name]]
                start = indexes[0] + 1
    if changed:
        temporary = path.with_name(path.name + '.pc2android-tmp')
        temporary.write_text(''.join(lines), encoding='utf-8')
        os.replace(temporary, path)
    return changed


def _translations_setting(root, major):
    project_file = Path(root) / 'project.godot'
    text = _read_text(project_file)
    entries = []
    match = re.search(
        r'^[ \t]*locale/translations[ \t]*=[ \t]*(?:Packed|Pool)StringArray\(([^)]*)\)',
        text, re.MULTILINE)
    if match:
        entries = [
            _unescape_godot(value)
            for value in re.findall(r'"((?:[^"\\]|\\.)*)"', match.group(1))
        ]
    if PO_RESOURCE not in entries:
        entries.append(PO_RESOURCE)
    constructor = 'PackedStringArray' if major == 4 else 'PoolStringArray'
    rendered = ', '.join(_quote_config_string(item) for item in entries)
    return f'{constructor}({rendered})'


def _po_quote(text):
    escaped = (
        text.replace('\\', '\\\\')
        .replace('"', '\\"')
        .replace('\n', '\\n')
        .replace('\r', '\\r')
        .replace('\t', '\\t')
    )
    return f'"{escaped}"'


def _render_po(rows, locale):
    lines = [
        '# PC2Android Godot localization table.',
        'msgid ""',
        'msgstr ""',
        '"Project-Id-Version: pc2android\\n"',
        f'"Language: {locale}\\n"',
        '"MIME-Version: 1.0\\n"',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        '"Content-Transfer-Encoding: 8bit\\n"',
    ]
    for source, target in rows:
        lines.append('')
        lines.append(f'msgid {_po_quote(source)}')
        lines.append(f'msgstr {_po_quote(target)}')
    return '\n'.join(lines) + '\n'


def _render_boot(locale):
    locale_literal = _quote_config_string(locale)
    po_literal = _quote_config_string(PO_RESOURCE)
    return (
        'extends Node\n'
        '\n'
        '# PC2Android localization bootstrap: selects the packaged locale on startup.\n'
        '\n'
        'func _ready():\n'
        f'\tTranslationServer.set_locale({locale_literal})\n'
        f'\tvar translation = load({po_literal})\n'
        '\tif translation != null:\n'
        '\t\tTranslationServer.add_translation(translation)\n'
    )


def apply_table(staged_project_root, table, *, locale=LOCALE):
    """Write a standard table into the staged Godot project as a registered .po."""
    root = Path(staged_project_root)
    config_version = project_config_version(root)
    major = CONFIG_VERSION_TO_MAJOR[config_version]
    units = extract_units(root)
    source_by_key = {key: source for key, source in units}
    entries = list(getattr(table, 'entries', []) or ())
    valid = {}
    drift = 0
    unknown_keys = 0
    empty_targets = 0
    remediations = []
    for entry in entries:
        key = getattr(entry, 'key', '') or ''
        source = getattr(entry, 'source', '') or ''
        target = getattr(entry, 'target', '') or ''
        if not target.strip():
            empty_targets += 1
            continue
        if key not in source_by_key:
            unknown_keys += 1
            remediations.append(f'unknown key rejected: {key}')
            continue
        if source_by_key[key] != source:
            drift += 1
            remediations.append(f'source drift rejected: {key}')
            continue
        valid[key] = target
    rows = []
    seen_sources = {}
    for key, source in units:
        target = valid.get(key)
        if target is None:
            continue
        previous = seen_sources.get(source)
        if previous is not None:
            if previous != target:
                raise GodotLocalizationError(
                    f'Godot localization maps source {source!r} to two different targets')
            continue
        seen_sources[source] = target
        rows.append((source, target))
    multiline = sum(1 for source, target in rows if '\n' in source or '\n' in target)
    changed = False
    po_path = root / PO_NAME
    boot_path = root / BOOT_NAME
    if rows:
        if _write_if_changed(po_path, _render_po(rows, locale)):
            changed = True
        if _write_if_changed(boot_path, _render_boot(locale)):
            changed = True
        settings = {
            'internationalization': {
                'locale/translations': _translations_setting(root, major),
                'locale/test': _quote_config_string(locale),
            },
            'autoload': {L10N_AUTOLOAD: _quote_config_string(f'*{BOOT_RESOURCE}')},
        }
        if _set_project_settings(root / 'project.godot', settings):
            changed = True
    report = {
        'engine': ENGINE,
        'scripts_total': len(units),
        'matched': len(valid),
        'multiline': multiline,
        'unmatched': drift + unknown_keys,
        'drift': drift,
        'unknown_keys': unknown_keys,
        'empty_targets': empty_targets,
        'rows': len(rows),
        'override_path': str(po_path),
        'po_path': str(po_path),
        'locale': locale,
        'registered': bool(rows),
        'boot_script': str(boot_path) if rows else None,
        'changed': changed,
        'original_unchanged': True,
        'encoding': 'utf-8',
        'remediations': remediations,
    }
    return report


def _candidate_font_paths(root, font_source, search_system):
    seen = set()

    def resolve(path):
        try:
            resolved = Path(path).expanduser().resolve()
        except OSError:
            return None
        if resolved in seen or not resolved.is_file():
            return None
        seen.add(resolved)
        return resolved

    if font_source:
        found = resolve(font_source)
        if found is not None:
            yield found
    environment = os.environ.get('PC2ANDROID_ZH_FONT')
    if environment:
        found = resolve(environment)
        if found is not None:
            yield found
    for path in sorted(root.glob(f'{FONT_BASE_NAME}.*')):
        if path.suffix.lower() in ('.ttf', '.otf', '.ttc'):
            found = resolve(path)
            if found is not None:
                yield found
    project_fonts = sorted(
        (path for path in root.rglob('*')
         if path.is_file() and path.suffix.lower() in ('.ttf', '.otf', '.ttc')),
        key=lambda path: path.relative_to(root).as_posix(),
    )
    for path in project_fonts:
        found = resolve(path)
        if found is not None:
            yield found
    if search_system:
        for candidate in SYSTEM_FONT_CANDIDATES:
            found = resolve(candidate)
            if found is not None:
                yield found


def _install_font_face(source, root, notes):
    suffix = source.suffix.lower()
    if suffix in ('.ttf', '.otf'):
        destination = root / f'{FONT_BASE_NAME}{suffix}'
        try:
            payload = source.read_bytes()
        except OSError as error:
            notes.append(f'font copy failed: {source} ({error})')
            return None
        if destination.is_file():
            try:
                if destination.read_bytes() == payload:
                    return destination
            except OSError:
                pass
        temporary = destination.with_name(destination.name + '.pc2a-tmp')
        try:
            temporary.write_bytes(payload)
            os.replace(temporary, destination)
        except OSError as error:
            notes.append(f'font copy failed: {source} ({error})')
            return None
        finally:
            temporary.unlink(missing_ok=True)
        return destination
    if suffix == '.ttc':
        destination = root / f'{FONT_BASE_NAME}.ttf'
        try:
            from fontTools.ttLib import TTFont
        except Exception as error:
            notes.append(f'fontTools unavailable for TTC conversion: {error}')
            return None
        temporary = destination.with_name(destination.name + '.pc2a-tmp')
        try:
            font = TTFont(str(source), lazy=False, fontNumber=0)
            try:
                font.save(str(temporary))
            finally:
                font.close()
            os.replace(temporary, destination)
        except Exception as error:
            notes.append(f'TTC conversion failed: {source} ({error})')
            return None
        finally:
            temporary.unlink(missing_ok=True)
        return destination
    notes.append(f'unsupported font suffix: {source}')
    return None


def _render_dynamic_font_resource(font_file_name):
    return (
        '[gd_resource type="DynamicFont" load_steps=2 format=2]\n\n'
        f'[ext_resource path="res://{font_file_name}" type="DynamicFontData" id=1]\n\n'
        '[resource]\n'
        'font_data = ExtResource( 1 )\n'
    )


def ensure_zh_font(staged_project_root, text, *, config_version=5,
                   font_source=None, downloader=None, search_system=True):
    """Install a covering CJK font into the staged project and register it in [gui]."""
    root = Path(staged_project_root)
    if not (root / 'project.godot').is_file():
        raise GodotLocalizationError(f'Godot font fallback requires project.godot under {root}')
    if config_version not in CONFIG_VERSION_TO_MAJOR:
        raise GodotLocalizationError(
            f'Unsupported Godot project config_version for font fallback: {config_version}')
    major = CONFIG_VERSION_TO_MAJOR[config_version]
    required = sorted(font_fallback._required_codepoints(text))
    notes = []
    if not required:
        return {
            'covered': True,
            'missing': [],
            'font': None,
            'tres': None,
            'resource': None,
            'config_version': config_version,
            'registered': False,
            'changed': False,
            'notes': notes,
        }
    if not font_fallback.fonttools_available():
        raise GodotLocalizationError(
            'Godot zh font fallback requires fontTools to verify glyph coverage')
    chosen = None
    for candidate in _candidate_font_paths(root, font_source, search_system):
        try:
            if font_fallback._covers(candidate, set(required)):
                chosen = candidate
                break
            notes.append(f'font lacks translated glyphs: {candidate}')
        except Exception as error:
            notes.append(f'unreadable font skipped: {candidate} ({error})')
    destination = None
    if chosen is not None:
        destination = _install_font_face(chosen, root, notes)
    if destination is None:
        download_target = root / f'{FONT_BASE_NAME}.otf'
        if font_fallback._download_font(download_target, set(required), downloader, notes):
            destination = download_target
        else:
            summary = '; '.join(notes[-4:]) if notes else 'no candidate fonts found'
            raise GodotLocalizationError(
                f'Godot zh font fallback found no font covering {len(required)} translated '
                f'code point(s) under {root} ({summary})')
    changed = False
    tres_path = None
    if major == 3:
        tres_path = root / FONT_TRES_NAME
        if _write_if_changed(tres_path, _render_dynamic_font_resource(destination.name)):
            changed = True
        resource = FONT_TRES_RESOURCE
    else:
        resource = f'res://{destination.name}'
    if _set_project_settings(root / 'project.godot', {'gui': {'theme/custom_font': _quote_config_string(resource)}}):
        changed = True
    return {
        'covered': True,
        'missing': [],
        'font': str(destination),
        'tres': str(tres_path) if tres_path is not None else None,
        'resource': resource,
        'config_version': config_version,
        'registered': True,
        'changed': changed,
        'notes': notes,
    }


__all__ = [
    'BOOT_NAME', 'ENGINE', 'FONT_BASE_NAME', 'FONT_TRES_NAME', 'GodotLocalizationError',
    'KEY_PREFIX', 'L10N_AUTOLOAD', 'LOCALE', 'PO_NAME', 'PO_RESOURCE', 'apply_table',
    'ensure_zh_font', 'extract_units', 'project_config_version', 'project_fingerprint',
    'project_major',
]

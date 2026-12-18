"""RPG Maker RGSS1/2/3 localization: Marshal 4.8 units in Data/* data files.

Byte-preserving strategy: the parser records the exact byte span of every
translatable string (length prefix + payload); applying translations rewrites
only those spans (re-encoding the length prefix) and copies every other byte
verbatim. Non-text bytes are never re-serialized, so they cannot drift.
"""
import json
import re
from pathlib import Path

import font_fallback
import rgss3_archive
from localization_table import target_leaks_source_language

DB_STEMS = ('Actors', 'Classes', 'Skills', 'Items',
            'Weapons', 'Armors', 'Enemies', 'States')
EVENT_STEMS = ('CommonEvents', 'Troops')
DATA_SUFFIXES = ('.rxdata', '.rvdata', '.rvdata2')
ARCHIVE_SPECS = (
    ('Game.rgssad', '.rxdata'),
    ('Game.rgss2a', '.rvdata'),
    ('Game.rgss3a', '.rvdata2'),
)
DB_FILES = tuple(stem + '.rvdata2' for stem in DB_STEMS)
EVENT_FILES = tuple(stem + '.rvdata2' for stem in EVENT_STEMS)
KNOWN_FILES = frozenset(DB_FILES + EVENT_FILES + ('System.rvdata2',))
KEY_RE = re.compile(r'^rpgvx:([^#]+)#(\d+)$')


def _data_suffix(basename):
    for suffix in DATA_SUFFIXES:
        if basename.endswith(suffix):
            return suffix
    return None


def _file_stem(basename):
    suffix = _data_suffix(basename)
    return basename[:-len(suffix)] if suffix else basename


def _is_event_file(basename):
    if _data_suffix(basename) is None:
        return False
    stem = _file_stem(basename)
    return stem.startswith('Map') or stem in EVENT_STEMS


def _is_db_file(basename):
    return _data_suffix(basename) is not None and _file_stem(basename) in DB_STEMS


def _is_system_file(basename):
    return _data_suffix(basename) is not None and _file_stem(basename) == 'System'


def _is_text_file(basename):
    return (_is_event_file(basename) or _is_db_file(basename)
            or _is_system_file(basename))


def _find_archive(root):
    for archive_name, suffix in ARCHIVE_SPECS:
        path = root / archive_name
        if path.is_file():
            return path, suffix
    return None, None


def reject_invalid_targets(table):
    """Clear workbook targets carrying scripts outside the target language."""
    rejected = 0
    language = table.locale or 'zh-Hans'
    for entry in table.entries:
        if target_leaks_source_language(entry.source, entry.target, language):
            entry.target = ''
            rejected += 1
    return rejected


class MarshalError(RuntimeError):
    pass


class Node:
    __slots__ = ('kind', 'start', 'end', 'value', 'children', 'cls',
                 'len_start', 'payload_end')

    def __init__(self, kind, start):
        self.kind = kind
        self.start = start
        self.end = start
        self.value = None
        self.children = []
        self.cls = None
        self.len_start = None
        self.payload_end = None


def _enc_fixnum(value):
    if value == 0:
        return b'\x00'
    if 0 < value < 123:
        return bytes([value + 5])
    if -124 < value < 0:
        return bytes([(value - 5) & 0xFF])
    if value > 0:
        length = (value.bit_length() + 7) // 8
        return bytes([length]) + value.to_bytes(length, 'little')
    length = ((value ^ -1).bit_length() + 7) // 8
    return bytes([256 - length]) + (value & ((1 << (8 * length)) - 1)).to_bytes(length, 'little')


class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.symbols = []
        self.objects = []

    def _u8(self):
        if self.pos >= len(self.data):
            raise MarshalError('unexpected end of Marshal stream')
        byte = self.data[self.pos]
        self.pos += 1
        return byte

    def _take(self, count):
        if count < 0:
            raise MarshalError(f'negative length {count} at {self.pos}')
        if self.pos + count > len(self.data):
            raise MarshalError('unexpected end of Marshal stream')
        chunk = self.data[self.pos:self.pos + count]
        self.pos += count
        return chunk

    def _count(self):
        count = self.fixnum()
        if count < 0 or count > len(self.data) - self.pos:
            raise MarshalError(f'bad element count {count} at {self.pos}')
        return count

    def fixnum(self):
        c = self._u8()
        if c == 0:
            return 0
        if 0 < c <= 4:
            return int.from_bytes(self._take(c), 'little')
        if 0xFC <= c <= 0xFF:
            count = 256 - c
            return int.from_bytes(self._take(count), 'little') - (1 << (8 * count))
        if c >= 0x80:
            return c - 256 + 5
        return c - 5

    def read_value(self):
        start = self.pos
        if self.pos >= len(self.data):
            raise MarshalError('unexpected end of Marshal stream')
        tag = chr(self.data[self.pos])
        self.pos += 1
        if tag == '0':
            node = Node('nil', start)
            node.end = self.pos
            return node
        if tag in 'TF':
            node = Node('bool', start)
            node.value = tag == 'T'
            node.end = self.pos
            return node
        if tag == 'i':
            node = Node('int', start)
            node.value = self.fixnum()
            node.end = self.pos
            return node
        if tag == ':' or tag == ';':
            node = Node('sym', start)
            if tag == ':':
                length = self.fixnum()
                if length < 0:
                    raise MarshalError(f'bad symbol length {length} at {start}')
                node.value = self._take(length).decode('utf-8', errors='replace')
                self.symbols.append(node.value)
            else:
                index = self.fixnum()
                if not 0 <= index < len(self.symbols):
                    raise MarshalError(f'bad symbol link {index} at {start}')
                node.value = self.symbols[index]
            node.end = self.pos
            return node
        if tag == '@':
            node = Node('ref', start)
            index = self.fixnum()
            if not 0 <= index < len(self.objects):
                raise MarshalError(f'bad object link {index} at {start}')
            node.value = self.objects[index]
            node.end = self.pos
            return node
        if tag == '"':
            node = Node('str', start)
            self.objects.append(node)
            node.len_start = self.pos
            length = self.fixnum()
            if length < 0:
                raise MarshalError(f'bad string length {length} at {start}')
            node.payload_end = self.pos + length
            self._take(length)
            node.end = self.pos
            return node
        if tag == 'I':
            inner = self.read_value()
            if inner.kind != 'str':
                raise MarshalError('I tag without a string payload')
            for _ in range(self._count()):
                self.read_value()  # ivar name
                self.read_value()  # ivar value (encoding flags are kept verbatim)
            inner.start = start
            inner.end = self.pos
            return inner
        if tag == '[':
            node = Node('array', start)
            self.objects.append(node)
            node.children = [self.read_value() for _ in range(self._count())]
            node.end = self.pos
            return node
        if tag == '{' or tag == '}':
            node = Node('hash', start)
            self.objects.append(node)
            node.children = [(self.read_value(), self.read_value())
                             for _ in range(self._count())]
            if tag == '}':
                self.read_value()
            node.end = self.pos
            return node
        if tag == 'o' or tag == 'S':
            node = Node('object' if tag == 'o' else 'struct', start)
            self.objects.append(node)
            cls = self.read_value()
            node.cls = cls.value if cls.kind == 'sym' else None
            node.children = [(self.read_value(), self.read_value())
                             for _ in range(self._count())]
            node.end = self.pos
            return node
        if tag == 'u':
            node = Node('userdef', start)
            self.read_value()
            self._take(self.fixnum())
            node.end = self.pos
            self.objects.append(node)
            return node
        if tag in 'UeC':
            node = Node('wrapper', start)
            self.read_value()
            node.children = [self.read_value()]
            node.end = self.pos
            if tag == 'U':
                self.objects.append(node)
            return node
        if tag == 'f':
            node = Node('float', start)
            self._take(self.fixnum())
            node.end = self.pos
            self.objects.append(node)
            return node
        if tag == 'l':
            node = Node('bignum', start)
            sign = self._u8()
            if sign not in (0x2B, 0x2D):
                raise MarshalError(f'bad bignum sign at {start}')
            count = self.fixnum()
            if count < 0:
                raise MarshalError(f'bad bignum length {count} at {start}')
            self._take(count * 2)
            node.end = self.pos
            self.objects.append(node)
            return node
        if tag in 'cmM':
            node = Node('str', start)
            self.objects.append(node)
            length = self.fixnum()
            if length < 0:
                raise MarshalError(f'bad string length {length} at {start}')
            node.len_start = self.pos
            node.payload_end = self.pos + length
            self._take(length)
            node.end = self.pos
            return node
        if tag == '/':
            node = Node('regexp', start)
            length = self.fixnum()
            if length < 0:
                raise MarshalError(f'bad regexp length {length} at {start}')
            self._take(length)
            self._u8()
            node.end = self.pos
            self.objects.append(node)
            return node
        raise MarshalError(f'unsupported Marshal type {tag!r} at {start}')

    def read_root(self):
        if len(self.data) < 2 or self.data[0] != 4 or self.data[1] != 8:
            raise MarshalError('not a Marshal 4.8 stream')
        self.pos = 2
        return self.read_value()


def node_text(data, node):
    return data[node.len_start:node.payload_end][_fixnum_len(data, node.len_start):].decode(
        'utf-8', errors='replace')


def _fixnum_len(data, pos):
    c = data[pos]
    if c == 0:
        return 1
    if 0 < c <= 4:
        return 1 + c
    if 0xFC <= c <= 0xFF:
        return 1 + (256 - c)
    return 1


def patch_strings(data, replacements):
    """Rewrite only the given string spans; every other byte is copied verbatim."""
    out = bytearray(data)
    for node, text in sorted(replacements, key=lambda item: item[0].len_start, reverse=True):
        payload = text.encode('utf-8')
        out[node.len_start:node.payload_end] = _enc_fixnum(len(payload)) + payload
    return bytes(out)


def _ivar(node, name):
    if node is None or node.kind not in ('object', 'struct'):
        return None
    for key, value in node.children:
        if key.kind == 'sym' and key.value == name:
            return value
    return None


def _walk_objects(node, class_name, found, visited):
    if node is None or id(node) in visited:
        return
    visited.add(id(node))
    if node.kind in ('object', 'struct') and node.cls == class_name:
        found.append(node)
    if node.kind in ('array', 'wrapper'):
        for child in node.children:
            _walk_objects(child, class_name, found, visited)
    elif node.kind in ('hash', 'object', 'struct'):
        for key, value in node.children:
            _walk_objects(key, class_name, found, visited)
            _walk_objects(value, class_name, found, visited)
    elif node.kind == 'ref':
        _walk_objects(node.value, class_name, found, visited)


def _str_nodes(node):
    if node is None:
        return
    if node.kind == 'array':
        for child in node.children:
            yield from _str_nodes(child)
    elif node.kind == 'str':
        yield node


def _add_terms(terms, context, add):
    if terms is None:
        return
    if terms.kind == 'array':
        values = list(terms.children)
    elif terms.kind in ('object', 'struct', 'hash'):
        values = [value for _, value in terms.children]
    else:
        values = []
    for value in values:
        if value.kind == 'str':
            add(value, context)
        else:
            for text_node in _str_nodes(value):
                add(text_node, context)


def extract_units(data, basename):
    """[(key, source, context, node)] in file order (deterministic indices)."""
    root = Reader(data).read_root()
    units = []
    counter = 0

    def add(node, context):
        nonlocal counter
        if node is None or node.kind != 'str':
            return
        text = node_text(data, node)
        if not text.strip():
            return
        units.append((f'rpgvx:{basename}#{counter}', text, context, node))
        counter += 1

    suffix = _data_suffix(basename)
    if suffix is None:
        return units
    stem = _file_stem(basename)
    if stem.startswith('Map') or stem in EVENT_STEMS:
        found = []
        _walk_objects(root, 'RPG::EventCommand', found, set())
        for cmd in found:
            code_node = _ivar(cmd, '@code')
            params = _ivar(cmd, '@parameters')
            code = code_node.value if code_node is not None and code_node.kind == 'int' else None
            if params is None or params.kind != 'array':
                continue
            if code in (401, 405):
                if params.children:
                    add(params.children[0], f'event:{code}')
            elif code == 101:
                if (params.children and params.children[0].kind == 'str'
                        and (suffix == '.rxdata' or len(params.children) == 1)):
                    add(params.children[0], 'event:101')
            elif code == 102:
                if params.children and params.children[0].kind == 'array':
                    for text_node in _str_nodes(params.children[0]):
                        add(text_node, 'event:102')
            elif code == 402:
                if len(params.children) > 1:
                    add(params.children[1], 'event:402')
        # Map display name (banner shown on transfer). Appended after all event
        # units so every existing rpgvx:<file>#<idx> key keeps its index.
        if stem.startswith('Map') and root.kind == 'object' and root.cls == 'RPG::Map':
            add(_ivar(root, '@display_name'), 'map:display_name')
    elif stem in DB_STEMS:
        values = root.children if root.kind == 'array' else []
        for obj in values:
            if obj.kind not in ('object', 'struct'):
                continue
            add(_ivar(obj, '@name'), 'db:name')
            add(_ivar(obj, '@description'), 'db:description')
    elif stem == 'System':
        found = []
        _walk_objects(root, 'RPG::System', found, set())
        for system in found:
            if suffix != '.rxdata':
                _add_terms(_ivar(system, '@terms'), 'system:terms', add)
            if suffix == '.rxdata':
                _add_terms(_ivar(system, '@words'), 'system:words', add)
            if suffix != '.rvdata2':
                add(_ivar(system, '@game_title'), 'system:game_title')
                elements = _ivar(system, '@elements')
                if elements is not None and elements.kind == 'str':
                    add(elements, 'system:elements')
                else:
                    _add_terms(elements, 'system:elements', add)
    return units


def extract_units_for_root(game_root):
    """[(key, source)] across the archive or the loose Data/ folder."""
    root = Path(game_root)
    out = []
    archive_path, suffix = _find_archive(root)
    if archive_path is not None:
        archive = rgss3_archive.Archive(archive_path)
        for entry in archive.entries:
            basename = entry.name.split('/')[-1]
            if not basename.endswith(suffix) or not _is_text_file(basename):
                continue
            try:
                data = archive.read(entry)
                out.extend((key, text) for key, text, _, _ in extract_units(data, basename))
            except (rgss3_archive.ArchiveError, MarshalError) as error:
                raise MarshalError(f'{basename}: {error}') from None
    else:
        data_dir = root / 'Data'
        if data_dir.is_dir():
            for path in sorted(data_dir.iterdir()):
                if not path.is_file() or not _is_text_file(path.name):
                    continue
                out.extend((key, text) for key, text, _, _ in extract_units(
                    path.read_bytes(), path.name))
    return out


def _apply_file(data, basename, keyed):
    units = extract_units(data, basename)
    stats = {'applied': 0, 'drift': 0}
    replacements = []
    for key, source, _, node in units:
        recorded, target = keyed.get(key, (None, None))
        if not target or not target.strip():
            continue
        if recorded is not None and recorded != source:
            stats['drift'] += 1
            continue
        replacements.append((node, target))
        stats['applied'] += 1
    if not replacements:
        return data, stats
    return patch_strings(data, replacements), stats


def apply_table(game_root, table):
    """Write rgss table targets back into the staged copy (archive or folder)."""
    root = Path(game_root)
    keyed = {}
    for entry in table.entries:
        if KEY_RE.match(entry.key or ''):
            keyed[entry.key] = (entry.source, entry.target)
    stats = {'applied': 0, 'drift': 0, 'files': 0}
    archive_path, suffix = _find_archive(root)
    if archive_path is not None:
        archive = rgss3_archive.Archive(archive_path)
        packed = []
        for entry in archive.entries:
            basename = entry.name.split('/')[-1]
            payload = archive.read(entry)
            if basename.endswith(suffix) and _is_text_file(basename) and keyed:
                payload, file_stats = _apply_file(payload, basename, keyed)
                stats['applied'] += file_stats['applied']
                stats['drift'] += file_stats['drift']
            packed.append((entry.name, payload))
        if stats['applied']:
            builder = rgss3_archive.build_v1 if archive.version == 1 else rgss3_archive.build
            archive_path.write_bytes(builder(packed))
            stats['files'] += 1
        return stats
    data_dir = root / 'Data'
    if data_dir.is_dir():
        for path in sorted(data_dir.iterdir()):
            if not path.is_file() or not _is_text_file(path.name):
                continue
            data = path.read_bytes()
            new_data, file_stats = _apply_file(data, path.name, keyed)
            stats['applied'] += file_stats['applied']
            stats['drift'] += file_stats['drift']
            if new_data != data:
                path.write_bytes(new_data)
                stats['files'] += 1
    return stats


CHEAT_STEMS = {
    'Items': ('@price', 'price'),
    'Weapons': ('@price', 'price'),
    'Armors': ('@price', 'price'),
    'Enemies': ('@exp', 'exp'),
}
CHEAT_FILES = {stem + '.rvdata2': spec for stem, spec in CHEAT_STEMS.items()}


def _cheat_spec(basename):
    if _data_suffix(basename) is None:
        return None
    return CHEAT_STEMS.get(_file_stem(basename))


def _cheat_file_data(data, basename, stats):
    spec = _cheat_spec(basename)
    if spec is None:
        return data
    ivar_name, kind = spec
    top = Reader(data).read_root()
    values = top.children if top.kind == 'array' else []
    replacements = []
    for obj in values:
        if obj.kind not in ('object', 'struct'):
            continue
        field = _ivar(obj, ivar_name)
        if field is None or field.kind != 'int':
            continue
        old = field.value
        if kind == 'price':
            if old > 0:
                replacements.append((field, -old))
                stats['prices'] += 1
        elif old != 0:
            new = (1 if old > 0 else -1) * int('1' + str(abs(int(old))))
            if new != old:
                replacements.append((field, new))
                stats['exp'] += 1
    if not replacements:
        return data
    out = bytearray(data)
    for node, value in sorted(replacements, key=lambda item: item[0].start, reverse=True):
        out[node.start:node.end] = b'i' + _enc_fixnum(value)
    return bytes(out)


def apply_cheats(game_root):
    """RGSS cheat (MV semantics): shop prices negated, enemy exp boosted.

    Only the numeric spans change; every other byte of the data files (and of
    the archive entries) is preserved.
    """
    root = Path(game_root)
    stats = {'prices': 0, 'exp': 0, 'files': 0}
    archive_path, suffix = _find_archive(root)
    if archive_path is not None:
        archive = rgss3_archive.Archive(archive_path)
        packed = []
        for entry in archive.entries:
            basename = entry.name.split('/')[-1]
            payload = archive.read(entry)
            if basename.endswith(suffix) and _cheat_spec(basename) is not None:
                payload = _cheat_file_data(payload, basename, stats)
            packed.append((entry.name, payload))
        if stats['prices'] or stats['exp']:
            builder = rgss3_archive.build_v1 if archive.version == 1 else rgss3_archive.build
            archive_path.write_bytes(builder(packed))
            stats['files'] += 1
        return stats
    data_dir = root / 'Data'
    if data_dir.is_dir():
        for path in sorted(data_dir.iterdir()):
            if not path.is_file() or _cheat_spec(path.name) is None:
                continue
            data = path.read_bytes()
            new_data = _cheat_file_data(data, path.name, stats)
            if new_data != data:
                path.write_bytes(new_data)
                stats['files'] += 1
    return stats


FONT_SUFFIXES = ('.ttf', '.otf', '.ttc')
FONT_SLOT = Path('Fonts') / 'VL-Gothic-Regular.ttf'


def _font_families(root):
    """{family: code point set} for every font file under ``Fonts/``."""
    families = {}
    fonts = Path(root) / 'Fonts'
    if not fonts.is_dir():
        return families
    for path in sorted(fonts.iterdir()):
        if path.suffix.lower() not in FONT_SUFFIXES or not path.is_file():
            continue
        try:
            family = font_fallback._font_family(path)
            families.setdefault(family, set()).update(font_fallback._cmap(path))
        except Exception:
            continue
    return families


def font_sub_covers(subs, families, required):
    """True = every fontSub target family renders all required code points."""
    for entry in subs or ():
        if not isinstance(entry, str) or '>' not in entry:
            continue
        _, target = entry.split('>', 1)
        covered = families.get(target)
        if covered is None or not set(required) <= covered:
            return False
    return True


def retarget_font_subs(game_root, required):
    """mkxp-z renders through fontSub targets, so an injected font is only
    used once the sub chain resolves to a family covering the translated
    glyphs. Rewrites uncovered targets in ``mkxp.json`` to the injected
    family (or any covering family). Returns {from: new_target} changed."""
    root = Path(game_root)
    config_path = root / 'mkxp.json'
    if not config_path.is_file():
        return {}
    try:
        config = json.loads(config_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    subs = config.get('fontSub')
    if not isinstance(subs, list) or not subs:
        return {}
    required = set(required)
    families = _font_families(root)
    if font_sub_covers(subs, families, required):
        return {}
    replacement = None
    slot = root / FONT_SLOT
    if slot.is_file():
        try:
            family = font_fallback._font_family(slot)
            if required <= families.get(family, set()):
                replacement = family
        except Exception:
            replacement = None
    if replacement is None:
        replacement = next((name for name, cmap in sorted(families.items())
                            if required <= cmap), None)
    if replacement is None:
        return {}
    changed = {}
    rewritten = []
    for entry in subs:
        if isinstance(entry, str) and '>' in entry:
            source, target = entry.split('>', 1)
            covered = families.get(target)
            if covered is None or not required <= covered:
                entry = f'{source}>{replacement}'
                changed[source] = replacement
        rewritten.append(entry)
    if not changed:
        return {}
    config['fontSub'] = rewritten
    config_path.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return changed


def inject_zh_font(game_root, text, *, downloader=None):
    """Make the game's Fonts/ render the translated text (Source Han Sans).

    Returns ``{'covered', 'missing', 'font', 'notes'}``: ``covered`` means the
    shipped fonts already cover every code point; otherwise a covering font is
    downloaded and written to ``Fonts/VL-Gothic-Regular.ttf`` (the substitution
    slot ``mkxp.json`` points at), and ``font`` reports that path.
    """
    root = Path(game_root)
    fonts = root / 'Fonts'
    required = font_fallback._required_codepoints(text)
    notes = []
    if not required:
        return {'covered': True, 'missing': [], 'font': None, 'notes': notes}
    if not font_fallback.fonttools_available():
        notes.append('fontTools unavailable; glyph coverage cannot be verified')
        return {'covered': False, 'missing': sorted(required), 'font': None, 'notes': notes}
    available = set()
    if fonts.is_dir():
        for path in sorted(fonts.iterdir()):
            if path.suffix.lower() in FONT_SUFFIXES and path.is_file():
                try:
                    available |= font_fallback._cmap(path)
                except Exception:
                    notes.append(f'font unreadable: {path.name}')
    missing = sorted(code for code in required if code not in available)
    if not missing:
        return {'covered': True, 'missing': [], 'font': None, 'notes': notes,
                'fontSub': retarget_font_subs(root, required)}
    fonts.mkdir(parents=True, exist_ok=True)
    destination = fonts / 'VL-Gothic-Regular.ttf'
    if not (destination.is_file() and font_fallback._covers(destination, set(missing))):
        if not font_fallback._download_font(destination, set(missing), downloader, notes):
            notes.append('font download failed for every source')
            return {'covered': False, 'missing': missing, 'font': None, 'notes': notes}
    return {'covered': False, 'missing': missing, 'font': str(destination), 'notes': notes,
            'fontSub': retarget_font_subs(root, required)}


__all__ = [
    'MarshalError', 'KEY_RE', 'DB_FILES', 'extract_units', 'extract_units_for_root',
    'apply_table', 'patch_strings', 'node_text', 'inject_zh_font',
    'retarget_font_subs', 'font_sub_covers',
    'target_leaks_source_language', 'reject_invalid_targets',
    '_enc_fixnum', '_fixnum_len',
]

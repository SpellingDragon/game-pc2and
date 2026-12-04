"""Prepare QLIE localization as an ordinary dataN.pack override.

The engine mounts the generated archive like any other game pack. No engine
translation hooks, runtime JSON assets, or source patches are involved.
"""
import hashlib
import re
import struct
from dataclasses import dataclass
from pathlib import Path

from localization import LocalizationCatalog

PACK_SIGNATURE = b'FilePackVer3.0\0\0'
MAX_PACK_ENTRIES = 1_000_000
MAX_ENTRY_SIZE = 512 * 1024 * 1024
MAX_KEY_BYTES = 1024 * 1024
MAX_EXECUTABLE_BYTES = 128 * 1024 * 1024
MIN_MATCH_RATIO = 0.5


@dataclass(frozen=True)
class PackEntry:
    name: str
    offset: int
    stored_size: int
    size: int
    compressed: bool
    encrypted: bool


def _padw(left, right):
    result = 0
    for index in range(4):
        lane = ((left >> (index * 16)) & 0xFFFF) + ((right >> (index * 16)) & 0xFFFF)
        result |= (lane & 0xFFFF) << (index * 16)
    return result


def _padd(left, right):
    low = ((left & 0xFFFFFFFF) + (right & 0xFFFFFFFF)) & 0xFFFFFFFF
    high = (((left >> 32) + (right >> 32)) & 0xFFFFFFFF) << 32
    return low | high


def _padb(left, right):
    result = 0
    for index in range(8):
        lane = ((left >> (index * 8)) & 0xFF) + ((right >> (index * 8)) & 0xFF)
        result |= (lane & 0xFF) << (index * 8)
    return result


def _derive_seed(data):
    key = 0
    result = 0
    for offset in range(0, len(data) - 7, 8):
        key = _padw(key, 0x0307030703070307)
        block = struct.unpack_from('<Q', data, offset)[0]
        result = _padw(result, block ^ key)
    result ^= result >> 32
    return result & 0x0FFFFFFF


def _hash_v30(data):
    whole = data[:len(data) - (len(data) % 8)]
    key = 0
    result = 0
    for offset in range(0, len(whole), 8):
        key = _padw(key, 0x0307030703070307)
        block = struct.unpack_from('<Q', whole, offset)[0]
        result = _padw(result, block ^ key)
    result ^= result >> 32
    return result & 0xFFFFFFFF


class _Mersenne:
    def __init__(self, seed):
        state = [0] * 64
        state[0] = seed
        for index in range(1, 64):
            state[index] = ((state[index - 1] ^ (state[index - 1] >> 30)) * 1712438297 + index) & 0xFFFFFFFF
        self.state = state
        self.offset = 64

    def next(self):
        state = self.state
        if self.offset >= 64:
            for index in range(63):
                mixed = (state[index] & 0x80000000) | ((state[index + 1] & 0x7FFFFFFF) >> 1)
                state[index] = (
                    state[(index + 39) % 64] ^ mixed
                    ^ (0x9908B0DF if state[index + 1] & 1 else 0)
                ) & 0xFFFFFFFF
            mixed = (state[63] & 0x80000000) | ((state[0] & 0x7FFFFFFF) >> 1)
            state[63] = (state[38] ^ mixed ^ (0x9908B0DF if state[63] & 1 else 0)) & 0xFFFFFFFF
            self.offset = 0
        value = state[self.offset]
        self.offset += 1
        value ^= value >> 11
        value ^= (value << 7) & 0x9C4F88E3
        value ^= (value << 15) & 0xE7F70000
        value ^= value >> 18
        return value & 0xFFFFFFFF

    def wide(self):
        return self.next() | (self.next() << 32)

    def xor_state(self, key):
        for index in range(min(len(key) // 4, 64)):
            self.state[index] ^= struct.unpack_from('<I', key, index * 4)[0]


def _feedback_decrypt(data, seed):
    output = bytearray(data)
    initial = ((seed + len(data)) & 0xFFFFFFFF) ^ 0xFEC9753E
    previous = initial | (initial << 32)
    key = 0xA73C5F9DA73C5F9D
    for offset in range(0, len(output) - (len(output) % 8), 8):
        key = _padd(key, 0xCE24F523CE24F523) ^ previous
        block = struct.unpack_from('<Q', output, offset)[0]
        value = block ^ key
        previous = value
        struct.pack_into('<Q', output, offset, value)
    return bytes(output)


def _decrypt(data, seed, name, key1, key2):
    if key1 is None and key2 is None:
        return _feedback_decrypt(data, seed)
    output = bytearray(data)
    mutator = 0x85F532
    state = 0x33F641
    for index, byte in enumerate(name):
        mutator = (mutator + byte * (index & 0xFF)) & 0xFFFFFFFF
        state ^= mutator
    length = len(data) & 0xFFFFFFFF
    state = (
        state + (seed ^ ((7 * length + length + mutator + (mutator ^ length ^ 0x8F32DC)) & 0xFFFFFFFF))
    ) & 0xFFFFFFFF
    state = ((state & 0xFFFFFF) * 9) & 0xFFFFFFFF
    if key2:
        state ^= 0x453A
    stream = _Mersenne(state)
    if key1:
        stream.xor_state(key1)
    if key2:
        stream.xor_state(key2)
    table = [stream.wide() for _ in range(16)]
    for _ in range(9):
        stream.next()
    state = stream.wide()
    index = stream.next() % 16
    for offset in range(0, len(output) - (len(output) % 8), 8):
        state ^= table[index]
        state = _padd(state, table[index])
        value = struct.unpack_from('<Q', output, offset)[0] ^ state
        struct.pack_into('<Q', output, offset, value)
        state = _padb(state, value) ^ value
        state = (state << 1) & 0xFFFFFFFEFFFFFFFE
        state = _padw(state, value)
        index = (index + 1) % 16
    return bytes(output)


class _Cursor:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def left(self):
        return len(self.data) - self.offset

    def u8(self):
        value = self.data[self.offset]
        self.offset += 1
        return value

    def u16(self):
        value = struct.unpack_from('<H', self.data, self.offset)[0]
        self.offset += 2
        return value

    def u32(self):
        value = struct.unpack_from('<I', self.data, self.offset)[0]
        self.offset += 4
        return value

    def u64(self):
        value = struct.unpack_from('<Q', self.data, self.offset)[0]
        self.offset += 8
        return value

    def take(self, size):
        if size < 0 or self.offset + size > len(self.data):
            raise RuntimeError('QLIE pack table is truncated')
        value = self.data[self.offset:self.offset + size]
        self.offset += size
        return value


def _decompress(data, size):
    cursor = _Cursor(data)
    if cursor.take(4) != b'1PC\xFF':
        raise RuntimeError('QLIE payload is not in the expected compressed format')
    short = cursor.u32() > 0
    if cursor.u32() != size:
        raise RuntimeError('QLIE compressed size header does not match the entry table')
    output = bytearray()
    while cursor.left() > 0:
        direct = list(range(256))
        chained = [0] * 256
        index = 0
        while index < 256:
            count = cursor.u8()
            if count > 127:
                index += count - 127
                count = 0
                if index >= 256:
                    break
            for _ in range(count + 1):
                if index >= 256:
                    raise RuntimeError('QLIE dictionary exceeded 256 entries')
                direct[index] = cursor.u8()
                if direct[index] != index:
                    chained[index] = cursor.u8()
                index += 1
        remaining = cursor.u16() if short else cursor.u32()
        stack = []
        steps = 0
        while len(output) < size:
            steps += 1
            if steps > size * 512 + 1:
                raise RuntimeError('QLIE dictionary contains a cycle')
            if stack:
                value = stack.pop()
            else:
                if remaining == 0:
                    break
                remaining -= 1
                value = cursor.u8()
            if direct[value] == value:
                output.append(value)
            else:
                if len(stack) > 254:
                    raise RuntimeError('QLIE dictionary stack overflow')
                stack.append(chained[value])
                stack.append(direct[value])
    if len(output) != size:
        raise RuntimeError(f'QLIE decompressed size {len(output)} does not match {size}')
    return bytes(output)


def _parse_pack(path):
    path = Path(path)
    size = path.stat().st_size
    with path.open('rb') as stream:
        if size < 28:
            raise RuntimeError(f'QLIE pack is too small: {path.name}')
        stream.seek(size - 28)
        tail = stream.read(28)
        if tail[:16] == b'FilePackVer3.1\0\0':
            raise RuntimeError(f'QLIE FilePackVer3.1 is not supported yet: {path.name}')
        if tail[:16] != PACK_SIGNATURE:
            raise RuntimeError(f'Not a QLIE FilePackVer3.0 archive: {path.name}')
        count = struct.unpack_from('<I', tail, 16)[0]
        if count > MAX_PACK_ENTRIES:
            raise RuntimeError(f'QLIE pack entry budget exceeded: {path.name}')
        table_offset = struct.unpack_from('<Q', tail, 20)[0]
        if table_offset > size - 28:
            raise RuntimeError(f'QLIE pack table offset is invalid: {path.name}')
        stream.seek(table_offset)
        table = stream.read(size - 28 - table_offset)
    skip = _Cursor(table)
    for _ in range(count):
        name_size = skip.u16()
        skip.take(name_size)
        skip.take(28)
    header = skip.take(28)
    if not (header.startswith(b'HashVer1.3\0') or header.startswith(b'HashVer1.4\0')):
        raise RuntimeError(f'Unsupported QLIE hash directory: {path.name}')
    hash14 = header.startswith(b'HashVer1.4\0')
    extra = skip.u32()
    skip.take(extra)
    key_offset = len(table) - 1024
    if key_offset < 0:
        raise RuntimeError(f'QLIE key table is missing: {path.name}')
    if skip.offset + (72 if hash14 else 36) != key_offset:
        raise RuntimeError(f'QLIE hash/key trailer layout is invalid: {path.name}')
    seed = _derive_seed(table[key_offset:key_offset + 256])
    cursor = _Cursor(table)
    parsed = []
    for _ in range(count):
        name_size = cursor.u16()
        raw = bytearray(cursor.take(name_size))
        marker = ((seed ^ 0x3E) + name_size) & 0xFF
        for index in range(name_size):
            position = (index + 1) & 0xFF
            raw[index] ^= ((position ^ marker) + position) & 0xFF
        try:
            name = bytes(raw).decode('cp932')
        except UnicodeDecodeError as error:
            raise RuntimeError(f'QLIE entry name is not CP932: {path.name}') from error
        offset = cursor.u64()
        stored_size = cursor.u32()
        expanded_size = cursor.u32()
        compressed = cursor.u32() > 0
        encrypted = cursor.u32() > 0
        cursor.u32()
        if stored_size > MAX_ENTRY_SIZE or expanded_size > MAX_ENTRY_SIZE:
            raise RuntimeError(f'QLIE entry exceeds the size budget: {name}')
        if offset + stored_size > table_offset:
            raise RuntimeError(f'QLIE entry points outside the payload area: {name}')
        parsed.append(PackEntry(name, offset, stored_size, expanded_size, compressed, encrypted))
    return seed, parsed, table_offset


def _icon_key(executable):
    if executable is None or not Path(executable).is_file():
        return None
    data = Path(executable).read_bytes()
    if len(data) > MAX_EXECUTABLE_BYTES:
        raise RuntimeError('QLIE executable exceeds the key-scan budget')
    component = b'\x06TImage\x0cIconKeyImage'
    marker = b'\x0cPicture.Data\x0a'
    keys = []
    start = 0
    while True:
        offset = data.find(component, start)
        if offset < 0:
            break
        start = offset + 1
        property_offset = data.find(marker, offset, min(len(data), offset + 65536))
        if property_offset < 0:
            continue
        value_offset = property_offset + len(marker)
        length = struct.unpack_from('<I', data, value_offset)[0]
        value_offset += 4
        value = data[value_offset:value_offset + length]
        if len(value) < 262 or not value.startswith(b'\x05TIcon'):
            continue
        keys.append(value[6:262])
    distinct = {key for key in keys}
    if len(distinct) > 1:
        raise RuntimeError('QLIE executable contains conflicting icon keys')
    return next(iter(distinct), None)


def _key_material(game_root, executable):
    game_root = Path(game_root)
    fkey = None
    for path in (game_root / 'DLL/key.fkey', game_root / 'key.fkey'):
        if not path.is_file():
            continue
        if path.stat().st_size > MAX_KEY_BYTES:
            raise RuntimeError('QLIE fkey exceeds the key budget')
        fkey = path.read_bytes()
        if len(fkey) < 256:
            raise RuntimeError('QLIE fkey is shorter than 256 bytes')
        break
    return fkey, _icon_key(executable)


def _read_entry(path, entry):
    with Path(path).open('rb') as stream:
        stream.seek(entry.offset)
        data = stream.read(entry.stored_size)
    if len(data) != entry.stored_size:
        raise RuntimeError(f'QLIE entry is truncated: {entry.name}')
    return data


def _entry_data(path, entry, seed, key1, key2):
    data = _read_entry(path, entry)
    if entry.encrypted:
        data = _decrypt(data, seed, entry.name.encode('cp932'), key1, key2)
    if entry.compressed:
        data = _decompress(data, entry.size)
    if len(data) != entry.size:
        raise RuntimeError(f'QLIE entry size mismatch: {entry.name}')
    return data


def _is_keyfile(entry):
    return 'pack_keyfile' in entry.name.replace('\\', '/').rsplit('/', 1)[-1]


def extract_scripts(game_root, executable=None):
    game_root = Path(game_root)
    packs = sorted(path for path in (game_root / 'GameData').glob('data*.pack') if path.is_file())
    if not packs:
        raise RuntimeError('QLIE localization requires GameData/data*.pack archives')
    base_key1, key2 = _key_material(game_root, executable)
    scripts = {}
    for pack in packs:
        seed, entries, _ = _parse_pack(pack)
        key1 = base_key1
        for entry in entries:
            if not _is_keyfile(entry):
                continue
            key1 = _entry_data(pack, entry, seed, key1, key2)
        for entry in entries:
            if not entry.name.lower().endswith('.s'):
                continue
            scripts[entry.name] = _entry_data(pack, entry, seed, key1, key2)
    return scripts


_SELECT_LINE = re.compile(r'^([ \t]*\^select,)(.*)$')
_TEXT_CHARACTER = re.compile(
    r'[\u3005\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]')


def extract_units(game_root, executable=None):
    """Return ``[(key, text)]`` with ``qlie:<script>#<line index>`` keys.

    A line is a translation unit when it is not a command (``^``), a label
    (``@@``) or blank and carries at least one Japanese/CJK character. A
    ``^select`` line contributes its option list, the same key
    :func:`apply_catalog` matches for selection menus. The ordinal is the line
    index inside the decoded script, so a write-back can find the exact line.
    """
    scripts = extract_scripts(game_root, executable)
    units = []
    for name, data in scripts.items():
        text, _ = _decode_script(data)
        for index, body in enumerate(text.splitlines()):
            selection = _SELECT_LINE.match(body)
            if selection:
                candidate = selection.group(2)
            elif body.lstrip().startswith(('^', '@@', '\\')):
                continue
            else:
                candidate = body
            if not candidate.strip() or not _TEXT_CHARACTER.search(candidate):
                continue
            units.append((f'qlie:{name}#{index}', candidate))
    return units


def extract_texts(game_root, executable=None):
    """Return ``{script name: [translatable line, ...]}`` for a QLIE game."""
    texts = {}
    for key, text in extract_units(game_root, executable):
        name = key[len('qlie:'):].rsplit('#', 1)[0]
        texts.setdefault(name, []).append(text)
    return texts


def apply_table(game_root, table, executable=None):
    """Write a standard table back by line key; every hit verifies the line."""
    game_root = Path(game_root)
    entries = {
        entry.key: entry for entry in table.entries
        if entry.target and entry.target != entry.source
    }
    scripts = extract_scripts(game_root, executable)
    changed = {}
    matched = set()
    replaced_lines = 0
    multiline = 0
    unmatched_entries = 0
    remediations = []
    for name, data in scripts.items():
        text, _ = _decode_script(data)
        output = []
        modified = False
        for index, raw in enumerate(text.splitlines(keepends=True)):
            body = raw.rstrip('\r\n')
            ending = raw[len(body):]
            entry = entries.get(f'qlie:{name}#{index}')
            if entry is None:
                output.append(raw)
                continue
            selection = _SELECT_LINE.match(body)
            current = selection.group(2) if selection else body
            if entry.source != current:
                unmatched_entries += 1
                message = f'qlie table source drift: {name}#{index}'
                record_remediation(message)
                remediations.append(message)
                output.append(raw)
                continue
            target = entry.target
            if '\r' in target or '\n' in target:
                multiline += 1
                unmatched_entries += 1
                message = f'qlie multiline target skipped: {name}#{index}'
                record_remediation(message)
                remediations.append(message)
                output.append(raw)
                continue
            if selection:
                # Selection menus are a comma list; only a translation with
                # the same option count is usable, and the stored command keeps
                # ASCII separators.
                options = entry.source.split(',')
                if target.count('，') == len(options) - 1:
                    translated = target.split('，')
                elif target.count(',') == len(options) - 1:
                    translated = target.split(',')
                else:
                    translated = []
                if len(options) < 2 or len(translated) != len(options) or not all(translated):
                    unmatched_entries += 1
                    message = f'qlie select options mismatch: {name}#{index}'
                    record_remediation(message)
                    remediations.append(message)
                    output.append(raw)
                    continue
                transformed = selection.group(1) + ','.join(translated)
            else:
                transformed = target
            matched.add(entry.key)
            replaced_lines += 1
            if transformed != body:
                modified = True
            output.append(transformed + ending)
        if modified:
            changed[name] = _encode_script(''.join(output))
    if not entries or not matched:
        raise RuntimeError(
            'QLIE localization matched no catalog text in the game scripts; '
            'check that the translation workbook belongs to this game'
        )
    if len(entries) >= 20 and len(matched) / len(entries) < MIN_MATCH_RATIO:
        raise RuntimeError(
            f'QLIE localization matched only {len(matched)}/{len(entries)} usable catalog entries')
    if not changed:
        raise RuntimeError('QLIE localization produced no translated scripts')
    ordered = sorted(changed.items())
    pack_path = write_override_pack(game_root / 'GameData', ordered)
    _verify_override_pack(pack_path, ordered)
    return {
        'adapter': 'qlie',
        'locale': table.locale,
        'source': table.source_name,
        'catalog_entries': len(table.entries),
        'matched_sources': len(matched),
        'unmatched_entries': len(table.entries) - len(matched),
        'scripts': len(scripts),
        'changed_scripts': len(changed),
        'replaced_lines': replaced_lines,
        'multiline_sources': multiline,
        'pack': pack_path.relative_to(game_root).as_posix(),
        'pack_bytes': pack_path.stat().st_size,
        'unmatched_targets': unmatched_entries,
        'remediations': remediations,
    }


def _decode_script(data):
    if data.startswith(b'\xFE\xFF'):
        raise RuntimeError('QLIE scripts with UTF-16BE BOM are not supported')
    if data.startswith(b'\xFF\xFE') or any(byte == 0 for byte in data[:512]):
        raw = data[2:] if data.startswith(b'\xFF\xFE') else data
        if len(raw) % 2:
            raise RuntimeError('QLIE UTF-16 script has an odd byte length')
        return raw.decode('utf-16-le'), True
    try:
        return data.decode('cp932'), False
    except UnicodeDecodeError as error:
        raise RuntimeError('QLIE script is neither CP932 nor UTF-16LE with BOM') from error


def _encode_script(text):
    return b'\xFF\xFE' + text.encode('utf-16-le')


def apply_catalog(scripts, catalog: LocalizationCatalog):
    mapping = catalog.exact_map()
    usable = {}
    multiline = 0
    for source, target in mapping.items():
        if not target or source == target:
            continue
        if '\r' in target or '\n' in target:
            multiline += 1
            continue
        usable[source] = target
    selects = {}
    for source, target in usable.items():
        options = source.split(',')
        if len(options) < 2:
            continue
        if target.count('，') == len(options) - 1:
            translated = target.split('，')
        elif target.count(',') == len(options) - 1:
            translated = target.split(',')
        else:
            continue
        if len(translated) == len(options) and all(translated):
            selects[source] = ','.join(translated)
    selection = re.compile(r'^([ \t]*\^select,)(.*)$')
    matched = set()
    changed = {}
    replaced_lines = 0
    for name, data in scripts.items():
        text, _ = _decode_script(data)
        lines = text.splitlines(keepends=True)
        output = []
        modified = False
        for raw in lines:
            body = raw.rstrip('\r\n')
            ending = raw[len(body):]
            if body in usable:
                matched.add(body)
                body = usable[body]
                replaced_lines += 1
                modified = True
            else:
                command = selection.match(body)
                if command and command.group(2) in selects:
                    matched.add(command.group(2))
                    body = command.group(1) + selects[command.group(2)]
                    replaced_lines += 1
                    modified = True
            output.append(body + ending)
        if modified:
            changed[name] = _encode_script(''.join(output))
    return changed, {
        'scripts': len(scripts),
        'changed_scripts': len(changed),
        'matched_sources': len(matched),
        'usable_sources': len(usable),
        'catalog_entries': len(catalog.units),
        'replaced_lines': replaced_lines,
        'multiline_sources': multiline,
    }


def _encrypt_name(name, seed):
    raw = name.encode('cp932')
    marker = ((seed ^ 0x3E) + len(raw)) & 0xFF
    encrypted = bytearray()
    for index, byte in enumerate(raw):
        position = (index + 1) & 0xFF
        encrypted.append(byte ^ (((position ^ marker) + position) & 0xFF))
    return bytes(encrypted)


def _key_table():
    return hashlib.sha256(b'pc2android-localization').digest() * 32


def build_override_pack(entries):
    entries = list(entries)
    if not entries:
        raise ValueError('QLIE override pack requires at least one entry')
    key_table = _key_table()
    seed = _derive_seed(key_table[:256])
    data = bytearray()
    specs = []
    for name, payload in entries:
        offset = len(data)
        data.extend(payload)
        specs.append((_encrypt_name(name, seed), offset, len(payload), _hash_v30(payload) & 0x0FFFFFFF))
    table = bytearray()
    for raw_name, offset, size, hash_value in specs:
        table.extend(struct.pack('<H', len(raw_name)))
        table.extend(raw_name)
        table.extend(struct.pack('<QIIIII', offset, size, size, 0, 0, hash_value))
    table.extend(b'HashVer1.3\0'.ljust(28, b'\0'))
    table.extend(struct.pack('<I', 0))
    table.extend(b'\0' * 36)
    table.extend(key_table)
    table_offset = len(data)
    data.extend(table)
    data.extend(PACK_SIGNATURE)
    data.extend(struct.pack('<I', len(specs)))
    data.extend(struct.pack('<Q', table_offset))
    return bytes(data)


def next_pack_path(game_data):
    game_data = Path(game_data)
    for slot in range(8, 32):
        candidate = game_data / f'data{slot}.pack'
        if not candidate.exists():
            return candidate
    raise RuntimeError('QLIE override pack slot budget exceeded')


def write_override_pack(game_data, entries):
    target = next_pack_path(game_data)
    target.write_bytes(build_override_pack(entries))
    return target


def _verify_override_pack(path, entries):
    _, parsed, _ = _parse_pack(path)
    available = {entry.name: entry for entry in parsed}
    if len(available) != len(entries):
        raise RuntimeError('QLIE override pack verification found a game pack conflict')
    for name, payload in entries:
        entry = available.get(name)
        if entry is None or entry.encrypted or entry.compressed:
            raise RuntimeError(f'QLIE override pack entry is not a plain script: {name}')
        if _read_entry(path, entry) != payload:
            raise RuntimeError(f'QLIE override pack payload changed on write: {name}')


def localize_qlie_game(game_root, catalog: LocalizationCatalog, executable=None):
    if catalog.adapter != 'qlie':
        raise RuntimeError(f'QLIE localization received a {catalog.adapter} catalog')
    game_root = Path(game_root)
    scripts = extract_scripts(game_root, executable)
    changed, stats = apply_catalog(scripts, catalog)
    entries = len(catalog.units)
    usable = stats['usable_sources']
    if stats['matched_sources'] == 0:
        raise RuntimeError(
            'QLIE localization matched no catalog text in the game scripts; '
            'check that the translation workbook belongs to this game'
        )
    if usable >= 20 and stats['matched_sources'] / usable < MIN_MATCH_RATIO:
        raise RuntimeError(
            f'QLIE localization matched only {stats["matched_sources"]}/{usable} usable catalog entries'
        )
    if not changed:
        raise RuntimeError('QLIE localization produced no translated scripts')
    ordered = sorted(changed.items())
    pack_path = write_override_pack(game_root / 'GameData', ordered)
    _verify_override_pack(pack_path, ordered)
    return {
        'adapter': catalog.adapter,
        'locale': catalog.locale,
        'source': catalog.source_name,
        'catalog_entries': entries,
        'matched_sources': stats['matched_sources'],
        'unmatched_entries': entries - stats['matched_sources'],
        'scripts': stats['scripts'],
        'changed_scripts': stats['changed_scripts'],
        'replaced_lines': stats['replaced_lines'],
        'multiline_sources': stats['multiline_sources'],
        'pack': pack_path.relative_to(game_root).as_posix(),
        'pack_bytes': pack_path.stat().st_size,
    }

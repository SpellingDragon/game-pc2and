"""Deterministic synthetic Malie game for the localization adapter tests.

The pack bytes are authored here, independently of the adapter writer, so a
reader test cannot pass by writing and reading with the same implementation.
Layout: one plaintext LIBP archive (`data1.dat`) with two UTF-8 `.ms` scripts
and one Shift-JIS CSV that the adapter must leave alone.

Script lines are separated by ASCII statements: consecutive non-ASCII lines are
a single Malie text run, so a statement line is what makes two dialogue units
independent.
"""
import struct
from pathlib import Path

PACK_MAGIC = b'LIBP'
ALIGNMENT = 4096
UNIT = 1024
NAME_BYTES = 20
FILE_FLAG = 0x10000
ORIGINAL_ARCHIVE = 'data1.dat'
EXPECTED_ENCODING = 'utf-8'

OP_SCRIPT = (
    '// Malie script source fixture\r\n'
    '#include "data/script/common.ms"\r\n'
    'message(1)\r\n'
    'こんにちは、世界。\r\n'
    'wait(500)\r\n'
    '「今日はいい天気ですね」\r\n'
    'wait(500)\r\n'
    '二行目の\r\n'
    '続きの文です。\r\n'
    'wait(500)\r\n'
    '終わり。\r\n'
)
EXTRA_SCRIPT = (
    '// unmatched fixture script\r\n'
    '別の台詞です。\r\n'
)
NAMECONV = '名前,Name\r\n読み,Reading\r\n'.encode('cp932')

TRANSLATIONS = {
    'こんにちは、世界。': '你好，世界。',
    '「今日はいい天気ですね」': '「今天天气真不错呢」',
    '終わり。': '结束。',
}
MULTILINE_UNIT = ('二行目の\n続きの文です。', '第二行\n接着的句子。')
REJECTED_UNIT = ('未使用の台詞。', 'ASCII 混じり')
PARTIAL_SOURCES = ('こんにちは、世界。',)
SCRIPT_NAMES = ('data/script/extra.ms', 'data/script/op.ms')


def _record(name, flags, offset, size):
    raw = name.encode('cp932')
    if len(raw) > NAME_BYTES:
        raise ValueError(f'fixture entry name is too long: {name}')
    return raw.ljust(NAME_BYTES, b'\0') + struct.pack('<III', flags, offset, size)


def _tree(files):
    tree = {}
    for name, payload in files:
        node = tree
        parts = name.split('/')
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = payload
    return tree


def _pack(files):
    records = []
    payloads = []

    def walk(index, name, node):
        start = len(records)
        subdirectories = []
        for child in sorted(node):
            value = node[child]
            if isinstance(value, dict):
                subdirectories.append((len(records), child, value))
                records.append(None)
            else:
                records.append([child, FILE_FLAG, len(payloads), len(value)])
                payloads.append(value)
        records[index] = [name, 0, start, len(records) - start]
        for child_index, child, value in subdirectories:
            walk(child_index, child, value)

    records.append(None)
    walk(0, '', _tree(files))
    table_bytes = len(records) * (NAME_BYTES + 12) + len(payloads) * 4
    base = (16 + table_bytes + ALIGNMENT - 1) & ~(ALIGNMENT - 1)
    table = bytearray()
    units = []
    cursor = 0
    for name, flags, offset, size in records:
        if flags == FILE_FLAG:
            unit = -(-cursor // UNIT)
            units.append(unit)
            cursor = unit * UNIT + size
        table.extend(_record(name, flags, offset, size))
    for unit in units:
        table.extend(struct.pack('<I', unit))
    data = bytearray(PACK_MAGIC + struct.pack('<II', len(records), len(payloads)) + b'\0' * 4)
    data.extend(table)
    data.extend(b'\0' * (base - len(data)))
    for payload in payloads:
        data.extend(b'\0' * (-len(data) % UNIT))
        data.extend(payload)
    return bytes(data)


def read_scripts(path):
    """Read the UTF-8 scripts of a LIBP archive (fixture-side reader)."""
    data = Path(path).read_bytes()
    if data[:4] != PACK_MAGIC:
        raise ValueError(f'not a fixture LIBP archive: {path}')
    count, units = struct.unpack_from('<II', data, 4)
    base = (16 + count * (NAME_BYTES + 12) + units * 4 + ALIGNMENT - 1) & ~(ALIGNMENT - 1)
    offsets = struct.unpack_from(f'<{units}I', data, 16 + count * (NAME_BYTES + 12))
    scripts = {}
    pending = [(0, '')]
    seen = set()
    while pending:
        index, root = pending.pop()
        if index in seen:
            raise ValueError(f'fixture archive directory cycle: {path}')
        seen.add(index)
        record = data[16 + index * (NAME_BYTES + 12):16 + (index + 1) * (NAME_BYTES + 12)]
        name = record[:NAME_BYTES].split(b'\0')[0].decode('cp932').replace('\\', '/')
        flags, offset, size = struct.unpack_from('<III', record, NAME_BYTES)
        path_name = f'{root}/{name}' if root else name
        if flags & 0x30000:
            position = base + offsets[offset] * UNIT
            if path_name.endswith('.ms'):
                scripts[path_name] = data[position:position + size].decode('utf-8')
            continue
        pending.extend((child, path_name) for child in reversed(range(offset, offset + size)))
    return scripts


def build(root):
    root = Path(root)
    (root / 'malie.ini').write_bytes('[system]\r\nScreenWidth=1280\r\nScreenHeight=720\r\n'.encode('cp932'))
    (root / 'malie.exe').write_bytes(b'MZ' + b'\0' * 510)
    (root / ORIGINAL_ARCHIVE).write_bytes(_pack([
        ('data/script/op.ms', OP_SCRIPT.encode('utf-8')),
        ('data/script/extra.ms', EXTRA_SCRIPT.encode('utf-8')),
        ('data/system/nameconv.csv', NAMECONV),
    ]))


def catalog_map(partial: bool = False):
    mapping = dict(TRANSLATIONS)
    if partial:
        mapping = {source: target for source, target in mapping.items() if source in PARTIAL_SOURCES}
    mapping[MULTILINE_UNIT[0]] = MULTILINE_UNIT[1]
    mapping[REJECTED_UNIT[0]] = REJECTED_UNIT[1]
    return mapping


def catalog_sources():
    return set(catalog_map())


def corrupt_original(game_root):
    path = Path(game_root) / ORIGINAL_ARCHIVE
    data = bytearray(path.read_bytes())
    data[:4] = b'XXXX'
    path.write_bytes(bytes(data))


def corrupt_override(path):
    data = bytearray(Path(path).read_bytes())
    data[4:8] = struct.pack('<I', 0)
    Path(path).write_bytes(bytes(data))


def expected_script(name, partial: bool = False):
    """Authored translation of a fixture script, byte for byte."""
    if name == 'data/script/op.ms':
        text = OP_SCRIPT
        for source, target in TRANSLATIONS.items():
            if partial and source not in PARTIAL_SOURCES:
                continue
            text = text.replace(source, target)
        return text.encode('utf-8')
    if name == 'data/script/extra.ms':
        return EXTRA_SCRIPT.encode('utf-8')
    raise KeyError(name)

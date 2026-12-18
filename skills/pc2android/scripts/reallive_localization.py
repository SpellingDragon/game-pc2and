"""Prepare RealLive localization as loose Seen scenario overrides.

The engine loads ``SEENnnnn.TXT`` files next to ``Seen.txt`` and lets them
shadow the archive entries; this is the documented patch route of the format,
so the original archive is never rewritten. The adapter itself writes the loose
scenes to a sibling ``<game>.reallive-override/`` directory (the original tree
stays hash-identical); the staging layer in ``pc2android.py`` copies them into
the staged game root, which is the only place the boot scan reads. Translations
are re-encoded as GBK and record that encoding in the RLdev metadata block of
every rewritten scenario, which the reader honours per scenario.

The scenario bytecode carries absolute byte offsets for flow control.  A
translation changes the byte length of its text, so every jump target behind
a rewritten text element is relocated when the code is rebuilt.  Truncating
or silently shifting a jump is never an option: a scenario that cannot be
rebuilt is reported as an error.
"""
import hashlib
import json
import struct
from bisect import bisect_right
from pathlib import Path

from localization import LocalizationCatalog

SOURCE_ENCODING = 'cp932'
TARGET_ENCODING = 'gbk'
ENGINE = 'reallive'
SCENE_TOC_ENTRIES = 10_000
SCENE_HEADER_SIZE = 0x1D0
MAX_SCENE_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_BYTES = 128 * 1024 * 1024
RLDEV_ENCODING_GBK = 1
OVERRIDE_SUFFIX = '.reallive-override'
MANIFEST_NAME = 'override-manifest.json'
MIN_MATCH_RATIO = 0.5
SCENE_END_TEXT = '\uff33\uff45\uff45\uff4e\uff25\uff4e\uff44'

# Fixed 256-byte mask of the first-level scenario compression.
XOR_MASK = bytes([
    0x8b, 0xe5, 0x5d, 0xc3, 0xa1, 0xe0, 0x30, 0x44, 0x00, 0x85, 0xc0, 0x74, 0x09, 0x5f, 0x5e, 0x33,
    0xc0, 0x5b, 0x8b, 0xe5, 0x5d, 0xc3, 0x8b, 0x45, 0x0c, 0x85, 0xc0, 0x75, 0x14, 0x8b, 0x55, 0xec,
    0x83, 0xc2, 0x20, 0x52, 0x6a, 0x00, 0xe8, 0xf5, 0x28, 0x01, 0x00, 0x83, 0xc4, 0x08, 0x89, 0x45,
    0x0c, 0x8b, 0x45, 0xe4, 0x6a, 0x00, 0x6a, 0x00, 0x50, 0x53, 0xff, 0x15, 0x34, 0xb1, 0x43, 0x00,
    0x8b, 0x45, 0x10, 0x85, 0xc0, 0x74, 0x05, 0x8b, 0x4d, 0xec, 0x89, 0x08, 0x8a, 0x45, 0xf0, 0x84,
    0xc0, 0x75, 0x78, 0xa1, 0xe0, 0x30, 0x44, 0x00, 0x8b, 0x7d, 0xe8, 0x8b, 0x75, 0x0c, 0x85, 0xc0,
    0x75, 0x44, 0x8b, 0x1d, 0xd0, 0xb0, 0x43, 0x00, 0x85, 0xff, 0x76, 0x37, 0x81, 0xff, 0x00, 0x00,
    0x04, 0x00, 0x6a, 0x00, 0x76, 0x43, 0x8b, 0x45, 0xf8, 0x8d, 0x55, 0xfc, 0x52, 0x68, 0x00, 0x00,
    0x04, 0x00, 0x56, 0x50, 0xff, 0x15, 0x2c, 0xb1, 0x43, 0x00, 0x6a, 0x05, 0xff, 0xd3, 0xa1, 0xe0,
    0x30, 0x44, 0x00, 0x81, 0xef, 0x00, 0x00, 0x04, 0x00, 0x81, 0xc6, 0x00, 0x00, 0x04, 0x00, 0x85,
    0xc0, 0x74, 0xc5, 0x8b, 0x5d, 0xf8, 0x53, 0xe8, 0xf4, 0xfb, 0xff, 0xff, 0x8b, 0x45, 0x0c, 0x83,
    0xc4, 0x04, 0x5f, 0x5e, 0x5b, 0x8b, 0xe5, 0x5d, 0xc3, 0x8b, 0x55, 0xf8, 0x8d, 0x4d, 0xfc, 0x51,
    0x57, 0x56, 0x52, 0xff, 0x15, 0x2c, 0xb1, 0x43, 0x00, 0xeb, 0xd8, 0x8b, 0x45, 0xe8, 0x83, 0xc0,
    0x20, 0x50, 0x6a, 0x00, 0xe8, 0x47, 0x28, 0x01, 0x00, 0x8b, 0x7d, 0xe8, 0x89, 0x45, 0xf4, 0x8b,
    0xf0, 0xa1, 0xe0, 0x30, 0x44, 0x00, 0x83, 0xc4, 0x08, 0x85, 0xc0, 0x75, 0x56, 0x8b, 0x1d, 0xd0,
    0xb0, 0x43, 0x00, 0x85, 0xff, 0x76, 0x49, 0x81, 0xff, 0x00, 0x00, 0x04, 0x00, 0x6a, 0x00, 0x76,
])


def _char_len_sjis(byte):
    return 2 if (0x81 <= byte <= 0x9F or 0xE0 <= byte <= 0xFC) else 1


def _char_len_gbk(byte):
    return 2 if 0x81 <= byte <= 0xFE else 1


def _i32(data, offset):
    return struct.unpack_from('<i', data, offset)[0]


def _natural(data, offset, what):
    value = _i32(data, offset)
    if value < 0:
        raise RuntimeError(f'RealLive scenario {what} at 0x{offset:x} is negative')
    return value


def _decompress(src, unpacked_len):
    """Mirror of the engine's first-level LZ77 decode (XOR-masked stream)."""
    if unpacked_len > MAX_SCENE_BYTES:
        raise RuntimeError('RealLive scenario decode exceeds the byte budget')
    out = bytearray()
    at = 8
    mask = 8
    if at >= len(src):
        raise RuntimeError('RealLive compressed block is empty')
    flag = src[at] ^ XOR_MASK[mask % 256]
    at += 1
    mask += 1
    bit = 1
    while at < len(src) and len(out) < unpacked_len:
        if bit == 256:
            bit = 1
            flag = src[at] ^ XOR_MASK[mask % 256]
            at += 1
            mask += 1
        if flag & bit:
            if at >= len(src):
                break
            out.append(src[at] ^ XOR_MASK[mask % 256])
            at += 1
            mask += 1
        else:
            if at + 1 >= len(src):
                break
            low = src[at] ^ XOR_MASK[mask % 256]
            high = src[at + 1] ^ XOR_MASK[(mask + 1) % 256]
            at += 2
            mask += 2
            count = low | (high << 8)
            distance = count >> 4
            length = (count & 0x0F) + 2
            if distance == 0 or distance > len(out):
                raise RuntimeError(f'RealLive compressed data is corrupt (distance {distance})')
            start = len(out) - distance
            for index in range(length):
                if len(out) >= unpacked_len:
                    break
                out.append(out[start + index])
        bit <<= 1
    return bytes(out)


def _compress_literal(code):
    """Literal-only LZ77 encode: valid, deterministic, not size-optimal."""
    if not code:
        raise RuntimeError('RealLive scenario code is empty')
    raw = bytearray(8)
    for start in range(0, len(code), 8):
        chunk = code[start:start + 8]
        raw.append(0xFF if len(chunk) == 8 else (1 << len(chunk)) - 1)
        raw.extend(chunk)
    struct.pack_into('<I', raw, 0, len(raw))
    struct.pack_into('<I', raw, 4, len(code))
    for index in range(8, len(raw)):
        raw[index] ^= XOR_MASK[index % 256]
    return bytes(raw)


def _element_text(raw, char_len):
    """Mirror of ``Element::text``: strip quotes, segment commas and escapes."""
    out = bytearray()
    quoted = False
    index = 0
    while index < len(raw):
        byte = raw[index]
        if byte == 0x22:
            quoted = not quoted
            index += 1
        elif not quoted and byte == 0x2C:
            index += 1
        elif quoted and byte == 0x5C:
            if raw[index + 1:index + 2] == b'"':
                out.append(0x22)
                index += 2
            else:
                out.append(0x5C)
                index += 1
        else:
            length = min(char_len(byte), len(raw) - index)
            out.extend(raw[index:index + length])
            index += length
    return bytes(out)


class _Cursor:
    __slots__ = ('data', 'pos', 'char_len')

    def __init__(self, data, pos=0, char_len=_char_len_sjis):
        self.data = data
        self.pos = pos
        self.char_len = char_len

    def at(self, offset):
        index = self.pos + offset
        return self.data[index] if 0 <= index < len(self.data) else 0

    def expect(self, byte, context):
        if self.at(0) != byte:
            raise RuntimeError(
                f'RealLive bytecode expected {byte!r} in {context} at 0x{self.pos:x}'
            )
        self.pos += 1


def _unescaped_quote(data, start, at):
    return data[at] == 0x22 and (at == start or data[at - 1] != 0x5C)


def _string_len(cursor):
    data = cursor.data
    start = cursor.pos
    end = start
    quoted = False
    while end < len(data):
        byte = data[end]
        if quoted:
            if _unescaped_quote(data, start, end):
                end += 1
                break
        else:
            quoted = _unescaped_quote(data, start, end)
            if data[end:end + 9] == b'###PRINT(':
                inner = _Cursor(data, end + 9, cursor.char_len)
                _skip_expression(inner)
                end = inner.pos + 1
                continue
            tag = byte == 0x61 and end + 1 < len(data) and data[end + 1] < 0x20
            alnum = 0x30 <= byte <= 0x39 or 0x41 <= byte <= 0x5A or 0x61 <= byte <= 0x7A
            allowed = (not tag and (cursor.char_len(byte) > 1 or alnum)) or byte in b' ?_"\\'
            if not allowed:
                break
        end += cursor.char_len(byte)
    return min(end, len(data)) - start


def _skip_token(cursor):
    byte = cursor.at(0)
    if byte == 0xFF:
        cursor.pos += 5
    elif byte == 0xC8:
        cursor.pos += 1
    elif cursor.at(1) == 0x5B:
        cursor.pos += 2
        _skip_expression(cursor)
        cursor.expect(0x5D, 'memory reference')
    else:
        raise RuntimeError(f'RealLive unknown expression token 0x{byte:02x} at 0x{cursor.pos:x}')


def _skip_term(cursor):
    byte = cursor.at(0)
    following = cursor.at(1)
    if byte == 0x24:
        cursor.pos += 1
        _skip_token(cursor)
    elif byte == 0x5C and following == 0x00:
        cursor.pos += 2
        _skip_term(cursor)
    elif byte == 0x5C and following == 0x01:
        cursor.pos += 2
        _skip_term(cursor)
    elif byte == 0x28:
        cursor.pos += 1
        _skip_boolean(cursor)
        cursor.expect(0x29, 'parenthesised expression')
    else:
        raise RuntimeError(f'RealLive unknown expression term 0x{byte:02x} at 0x{cursor.pos:x}')


def _skip_high(cursor):
    while cursor.at(0) == 0x5C and 0x02 <= cursor.at(1) <= 0x09:
        cursor.pos += 2
        _skip_term(cursor)


def _skip_arithmetic(cursor):
    _skip_term(cursor)
    _skip_high(cursor)
    while cursor.at(0) == 0x5C and cursor.at(1) in (0x00, 0x01):
        cursor.pos += 2
        _skip_term(cursor)
        _skip_high(cursor)


def _skip_condition(cursor):
    _skip_arithmetic(cursor)
    while cursor.at(0) == 0x5C and 0x28 <= cursor.at(1) <= 0x2D:
        cursor.pos += 2
        _skip_arithmetic(cursor)


def _skip_and(cursor):
    _skip_condition(cursor)
    while cursor.at(0) == 0x5C and cursor.at(1) == 0x3C:
        cursor.pos += 2
        _skip_condition(cursor)


def _skip_boolean(cursor):
    _skip_and(cursor)
    while cursor.at(0) == 0x5C and cursor.at(1) == 0x3D:
        cursor.pos += 2
        _skip_and(cursor)


def _skip_expression(cursor):
    _skip_boolean(cursor)


def _skip_assignment(cursor):
    _skip_term(cursor)
    if cursor.at(0) != 0x5C:
        raise RuntimeError(f'RealLive expected an assignment operator at 0x{cursor.pos:x}')
    if not 0x14 <= cursor.at(1) <= 0x1E:
        raise RuntimeError(f'RealLive undefined assignment operator 0x{cursor.at(1):02x}')
    cursor.pos += 2
    _skip_expression(cursor)


def _skip_expression_tail(cursor):
    while cursor.at(0) == 0x5C:
        cursor.pos += 2
        _skip_term(cursor)


def _skip_data(cursor):
    while True:
        byte = cursor.at(0)
        if byte == 0x2C:
            cursor.pos += 1
        elif byte == 0x0A:
            cursor.pos += 3
        else:
            break
    byte = cursor.at(0)
    if (cursor.char_len(byte) > 1 or 0x30 <= byte <= 0x39 or 0x41 <= byte <= 0x5A
            or byte in b' ?_"' or cursor.data[cursor.pos:cursor.pos + 9] == b'###PRINT('):
        cursor.pos += _string_len(cursor)
        return
    if byte in (0x61, 0x28):
        if byte == 0x61:
            cursor.pos += 2
            if cursor.at(0) == 0x61:
                cursor.pos += 2
            if cursor.at(0) != 0x28:
                _skip_data(cursor)
                return
        cursor.pos += 1
        while True:
            while cursor.at(0) in (0x2C, 0x0A):
                cursor.pos += 1 if cursor.at(0) == 0x2C else 3
            if cursor.at(0) == 0x29:
                break
            if cursor.pos >= len(cursor.data):
                raise RuntimeError('RealLive unterminated parameter list')
            _skip_data(cursor)
        cursor.pos += 1
        if cursor.at(0) == 0x5C:
            _skip_expression_tail(cursor)
        return
    _skip_expression(cursor)


def _data_len(cursor):
    probe = _Cursor(cursor.data, cursor.pos, cursor.char_len)
    _skip_data(probe)
    return probe.pos - cursor.pos


def _skip_params(cursor):
    if cursor.at(0) != 0x28:
        return
    cursor.pos += 1
    while True:
        byte = cursor.at(0)
        if byte == 0x2C:
            cursor.pos += 1
            continue
        if byte == 0x0A:
            cursor.pos += 3
            continue
        if byte == 0x29:
            break
        if cursor.pos >= len(cursor.data):
            raise RuntimeError('RealLive unterminated parameter list')
        cursor.pos += _data_len(cursor)
    cursor.pos += 1


def _flow_kind(module, opcode):
    key = (module, opcode)
    if key in ((1, 0), (1, 5), (5, 1), (5, 5), (6, 1), (6, 5)):
        return 'goto'
    if key in ((1, 1), (1, 2), (1, 6), (1, 7), (5, 2), (5, 6), (5, 7),
               (6, 0), (6, 2), (6, 6), (6, 7)):
        return 'goto_if'
    if key in ((1, 3), (1, 8), (5, 3), (5, 8), (6, 3), (6, 8)):
        return 'goto_on'
    if key in ((1, 4), (1, 9), (5, 4), (5, 9), (6, 4), (6, 9)):
        return 'goto_case'
    if key in ((1, 16), (6, 16)):
        return 'gosub_with'
    if module == 2 and (opcode <= 3 or opcode == 16):
        return 'select'
    return None


def _read_target(cursor, jumps):
    if cursor.pos + 4 > len(cursor.data):
        raise RuntimeError('RealLive truncated jump target')
    target = _i32(cursor.data, cursor.pos)
    jumps.append((cursor.pos, target))
    cursor.pos += 4


def _skip_select(cursor, argc, units=None):
    if cursor.at(0) == 0x28:
        cursor.pos += 1
        _skip_expression(cursor)
        cursor.expect(0x29, 'select window')
    cursor.expect(0x7B, 'select block')
    if cursor.at(0) == 0x0A:
        cursor.pos += 3
    for _ in range(argc):
        while cursor.at(0) == 0x2C:
            cursor.pos += 1
        if cursor.at(0) == 0x28:
            cursor.pos += 1
            while cursor.at(0) != 0x29:
                if cursor.pos >= len(cursor.data):
                    raise RuntimeError('RealLive unterminated select condition')
                if cursor.at(0) == 0x28:
                    _skip_expression(cursor)
                effect = cursor.at(0)
                cursor.pos += 1
                if effect not in (0x32, 0x33) and cursor.at(0) != 0x29 and not (
                        0x30 <= cursor.at(0) <= 0x39):
                    _skip_expression(cursor)
            cursor.pos += 1
        start = cursor.pos
        length = _string_len(cursor)
        cursor.pos += length
        if units is not None and length:
            units.append(('select', start, start + length))
        cursor.expect(0x0A, 'select option line marker')
        cursor.pos += 2
    while cursor.at(0) == 0x0A:
        cursor.pos += 3
    cursor.expect(0x7D, 'select block end')


def _skip_command(cursor, jumps, units=None):
    if cursor.pos + 8 > len(cursor.data):
        raise RuntimeError('RealLive truncated command')
    header = cursor.data[cursor.pos:cursor.pos + 8]
    modtype = header[1]
    module = header[2]
    opcode = struct.unpack_from('<H', header, 3)[0]
    argc = struct.unpack_from('<H', header, 5)[0]
    cursor.pos += 8
    flow = _flow_kind(module, opcode) if modtype == 0 else None
    if flow == 'goto':
        _read_target(cursor, jumps)
    elif flow == 'goto_if':
        if cursor.at(0) == 0x28:
            cursor.pos += 1
            _skip_expression(cursor)
            cursor.expect(0x29, 'goto condition')
        _read_target(cursor, jumps)
    elif flow == 'goto_on':
        _skip_expression(cursor)
        cursor.expect(0x7B, 'goto_on block')
        for _ in range(argc):
            _read_target(cursor, jumps)
        cursor.expect(0x7D, 'goto_on block end')
    elif flow == 'goto_case':
        _skip_expression(cursor)
        cursor.expect(0x7B, 'goto_case block')
        for _ in range(argc):
            cursor.expect(0x28, 'goto_case entry')
            if cursor.at(0) != 0x29:
                _skip_expression(cursor)
            cursor.expect(0x29, 'goto_case entry end')
            _read_target(cursor, jumps)
        cursor.expect(0x7D, 'goto_case block end')
    elif flow == 'gosub_with':
        _skip_params(cursor)
        _read_target(cursor, jumps)
    elif flow == 'select':
        _skip_select(cursor, argc, units)
    else:
        _skip_params(cursor)


TEXT_TERMINATORS = (0x00, 0x23, 0x24, 0x0A, 0x40)


def _textout_end(cursor, marker):
    data = cursor.data
    start = cursor.pos
    end = start
    quoted = False
    while end < len(data):
        byte = data[end]
        if quoted:
            quoted = byte != 0x22
            if byte == 0x5C and data[end + 1:end + 2] == b'"':
                end += 1
        else:
            if byte == 0x2C:
                end += 1
                byte = data[end] if end < len(data) else 0
            quoted = byte == 0x22
            if byte in TEXT_TERMINATORS or byte == marker:
                break
        end += cursor.char_len(data[end] if end < len(data) else 0)
    return min(end, len(data))


def _scan(code, char_len=_char_len_sjis):
    """Decode the flat element list and collect its translatable text units.

    Returns the elements, the absolute jump-target fields and the text units
    (text-output runs and ``sel`` option strings) in document order.
    """
    elements = []
    jumps = []
    units = []
    cursor = _Cursor(code, 0, char_len)
    marker = 0x40
    while cursor.pos < len(code):
        start = cursor.pos
        byte = code[start]
        if byte in (0x00, 0x2C):
            cursor.pos += 1
            kind = 'comma'
        elif byte == 0x0A:
            if start + 3 > len(code):
                raise RuntimeError(f'RealLive truncated line marker at 0x{start:x}')
            cursor.pos += 3
            kind = 'line'
        elif byte in (0x40, 0x21):
            if byte == 0x21:
                marker = 0x21
            if start + 3 > len(code):
                raise RuntimeError(f'RealLive truncated kidoku marker at 0x{start:x}')
            cursor.pos += 3
            kind = 'marker'
        elif byte == 0x24:
            _skip_assignment(cursor)
            kind = 'expression'
        elif byte == 0x23:
            _skip_command(cursor, jumps, units)
            kind = 'command'
        else:
            cursor.pos = _textout_end(cursor, marker)
            kind = 'text'
            if cursor.pos > start:
                units.append(('text', start, cursor.pos))
        if cursor.pos <= start:
            raise RuntimeError(f'RealLive bytecode made no progress at 0x{start:x}')
        elements.append((kind, start, cursor.pos))
    units.sort(key=lambda unit: unit[1])
    return elements, jumps, units


def _parse_scenario(data):
    if len(data) < SCENE_HEADER_SIZE:
        raise RuntimeError(f'RealLive scenario is truncated ({len(data)} bytes)')
    if _i32(data, 0) != SCENE_HEADER_SIZE:
        raise RuntimeError(f'RealLive scenario header size {_i32(data, 0)} is not 0x1d0')
    version = _i32(data, 4)
    if version != 10002:
        if version in (110002, 1110002):
            raise RuntimeError(
                'RealLive scenario uses a second-level XOR key; '
                'the adapter cannot rebuild these scenarios'
            )
        raise RuntimeError(f'RealLive scenario compiler version {version} is unsupported')
    kidoku_at = _natural(data, 0x08, 'kidoku table offset')
    kidoku_count = _natural(data, 0x0C, 'kidoku table count')
    if kidoku_at + kidoku_count * 4 > len(data):
        raise RuntimeError('RealLive kidoku table exceeds the scenario')
    dramatis_at = _natural(data, 0x14, 'dramatis offset')
    dramatis_count = _natural(data, 0x18, 'dramatis count')
    dramatis_len = _natural(data, 0x1C, 'dramatis length')
    if dramatis_count > len(data) // 4:
        raise RuntimeError('RealLive dramatis count is impossible')
    metadata_at = dramatis_at + dramatis_len
    if metadata_at > len(data):
        raise RuntimeError('RealLive metadata range exceeds the scenario')
    code_at = _natural(data, 0x20, 'code offset')
    code_len = _natural(data, 0x24, 'code length')
    packed_len = _natural(data, 0x28, 'packed code length')
    if code_len > MAX_SCENE_BYTES or code_at + packed_len > len(data):
        raise RuntimeError('RealLive code block exceeds the scenario')
    rldev = None
    if metadata_at != code_at:
        meta_len = _i32(data, metadata_at)
        id_len = _i32(data, metadata_at + 4)
        if meta_len < 0 or id_len < 0:
            raise RuntimeError('RealLive metadata length is negative')
        if meta_len >= id_len + 18:
            index = metadata_at + id_len + 17
            if index >= code_at:
                raise RuntimeError('RealLive RLdev encoding byte lies outside the metadata block')
            rldev = data[index]
    if rldev == RLDEV_ENCODING_GBK:
        encoding = TARGET_ENCODING
    elif rldev in (None, 0):
        encoding = SOURCE_ENCODING
    else:
        raise RuntimeError(f'RealLive RLdev text encoding {rldev} is not supported')
    code = _decompress(data[code_at:code_at + packed_len], code_len)
    if len(code) != code_len:
        raise RuntimeError(
            f'RealLive code block decoded to {len(code)} bytes, header says {code_len}'
        )
    return {
        'kidoku_at': kidoku_at,
        'kidoku_count': kidoku_count,
        'dramatis_at': dramatis_at,
        'dramatis_len': dramatis_len,
        'metadata_at': metadata_at,
        'code_at': code_at,
        'code_len': code_len,
        'encoding': encoding,
        'tail': data[code_at + packed_len:],
        'code': code,
    }


def _metadata_block(header, data):
    """RLdev metadata with encoding=GBK, reusing an existing block when possible."""
    meta_at = header['metadata_at']
    code_at = header['code_at']
    if meta_at == code_at:
        block = bytearray(22)
        struct.pack_into('<i', block, 0, 22)
        struct.pack_into('<i', block, 4, 4)
        block[8:12] = b'PC2A'
        block[21] = RLDEV_ENCODING_GBK
        return bytes(block)
    existing = data[meta_at:code_at]
    meta_len = _i32(existing, 0)
    id_len = _i32(existing, 4)
    if meta_len < id_len + 18 or meta_len > len(existing):
        raise RuntimeError('RealLive RLdev metadata block is too short to carry an encoding')
    block = bytearray(existing[:meta_len])
    block[id_len + 17] = RLDEV_ENCODING_GBK
    return bytes(block)


def _rebuild_scenario(data, header, code):
    metadata = _metadata_block(header, data)
    prefix = bytearray(data[:header['metadata_at']])
    packed = _compress_literal(code)
    struct.pack_into('<i', prefix, 0x20, len(prefix) + len(metadata))
    struct.pack_into('<i', prefix, 0x24, len(code))
    struct.pack_into('<i', prefix, 0x28, len(packed))
    return bytes(prefix) + metadata + packed + header['tail']


def _relocate(code, elements, jumps, replacements):
    """Rebuild the code with new text bytes and every jump target relocated.

    ``replacements`` maps an old start offset to ``(old end, payload)``; a
    replacement may cover a whole text element or an option string inside a
    command element.  Jump fields behind a replacement are shifted by the
    accumulated size delta.
    """
    starts = [element[1] for element in elements]
    rebuilt = bytearray()
    mapping = {}
    shifts = []
    for kind, start, end in elements:
        mapping[start] = len(rebuilt)
        spans = sorted(
            (span_start, span_end, payload)
            for span_start, (span_end, payload) in replacements.items()
            if start <= span_start < end
        )
        pos = start
        element_shifts = []
        for span_start, span_end, payload in spans:
            rebuilt.extend(code[pos:span_start])
            rebuilt.extend(payload)
            pos = span_end
            element_shifts.append((span_end, len(payload) - (span_end - span_start)))
        rebuilt.extend(code[pos:end])
        shifts.append(element_shifts)
    mapping[len(code)] = len(rebuilt)
    for field, target in jumps:
        index = bisect_right(starts, field) - 1
        if index < 0 or field >= elements[index][2]:
            raise RuntimeError(f'RealLive jump field 0x{field:x} is outside any element')
        element_start = elements[index][1]
        delta = sum(shift for limit, shift in shifts[index] if limit <= field)
        new_field = mapping[element_start] + (field - element_start) + delta
        if target < 0 or target not in mapping:
            raise RuntimeError(
                f'RealLive jump target 0x{target:x} is not an element boundary'
            )
        struct.pack_into('<i', rebuilt, new_field, mapping[target])
    return bytes(rebuilt)


def _quote_text(raw):
    if b'\x00' in raw:
        raise RuntimeError('RealLive translated text contains a NUL byte')
    if b'\\"' in raw or raw.endswith(b'\\'):
        raise RuntimeError('RealLive translated text cannot escape a trailing quote')
    return b'"' + raw.replace(b'"', b'\\"') + b'"'


def _string_value(raw):
    """Mirror of the parameter string token: strip quotes, unescape ``\\"``."""
    body = raw[1:-1] if len(raw) >= 2 and raw[0] == 0x22 and raw[-1] == 0x22 else raw
    out = bytearray()
    index = 0
    while index < len(body):
        if body[index] == 0x5C and body[index + 1:index + 2] == b'"':
            out.append(0x22)
            index += 2
        else:
            out.append(body[index])
            index += 1
    return bytes(out)


def _usable_entries(catalog):
    """Return (source -> GBK bytes, multiline source count).

    Units that cannot be quoted are dropped: they are not injectable, and a
    scene that keeps them stays source-only (all-or-nothing per scene).
    """
    usable = {}
    multiline = 0
    for source, target in catalog.exact_map().items():
        if not target or source == target:
            continue
        if '\r' in target or '\n' in target:
            multiline += 1
            continue
        try:
            encoded = target.encode(TARGET_ENCODING)
        except UnicodeEncodeError:
            continue
        try:
            _quote_text(encoded)
        except RuntimeError:
            continue
        usable[source] = encoded
    return usable, multiline


def extract_scripts(game_root, executable=None):
    """Return the scenario bytes of a game root, loose overrides applied."""
    del executable  # parity with the engine contract; RealLive needs no key material
    root = Path(game_root)
    if not root.is_dir():
        raise RuntimeError(f'RealLive game root is not a directory: {root}')
    archive_path = None
    for candidate in root.iterdir():
        if candidate.is_file() and candidate.name.lower() == 'seen.txt':
            archive_path = candidate
            break
    loose = {}
    for candidate in root.iterdir():
        if not candidate.is_file():
            continue
        name = candidate.name.upper()
        if len(name) == 12 and name.startswith('SEEN') and name.endswith('.TXT'):
            number = name[4:8]
            if number.isdigit():
                loose[int(number)] = candidate.read_bytes()
    if archive_path is not None:
        data = archive_path.read_bytes()
        if len(data) > MAX_ARCHIVE_BYTES:
            raise RuntimeError('RealLive archive exceeds the byte budget')
        if len(data) < SCENE_TOC_ENTRIES * 8:
            raise RuntimeError('RealLive archive table is truncated')
        scripts = {}
        for number in range(SCENE_TOC_ENTRIES):
            at = number * 8
            offset = struct.unpack_from('<I', data, at)[0]
            length = struct.unpack_from('<I', data, at + 4)[0]
            if offset == 0:
                continue
            if offset < SCENE_TOC_ENTRIES * 8 or offset + length > len(data):
                raise RuntimeError(f'RealLive scene {number} range exceeds the archive')
            scripts[number] = data[offset:offset + length]
        scripts.update(loose)
    elif loose:
        scripts = dict(loose)
    else:
        raise RuntimeError('RealLive localization requires Seen.txt or SEENnnnn.TXT scenes')
    if not scripts:
        raise RuntimeError('RealLive archive contains no scenarios')
    return dict(sorted(scripts.items()))


def _unit_key(number, ordinal):
    return f'reallive:SEEN{number:04d}.TXT#{ordinal}'


def _script_units(number, data):
    header = _parse_scenario(data)
    char_len = _encoding_tools(header['encoding'])
    _, _, spans = _scan(header['code'], char_len)
    for ordinal, (kind, start, end) in enumerate(spans):
        raw = _unit_text(header['code'], kind, start, end, char_len)
        if not raw:
            continue
        try:
            source = raw.decode(header['encoding'])
        except UnicodeDecodeError as error:
            raise RuntimeError(
                f'RealLive scene {number} unit {ordinal} is not valid '
                f'{header["encoding"]}'
            ) from error
        if not source.strip():
            continue
        if kind == 'text' and source.startswith(SCENE_END_TEXT):
            continue
        yield _unit_key(number, ordinal), source


def extract_units(game_root, executable=None):
    """Return unique, deterministic ``(key, text)`` rows for a RealLive game."""
    scripts = extract_scripts(game_root, executable)
    units = []
    for number in sorted(scripts):
        units.extend(_script_units(number, scripts[number]))
    if not units:
        raise RuntimeError(f'RealLive localization found no text under {game_root}')
    return units


def _encoding_tools(encoding):
    if encoding == TARGET_ENCODING:
        return _char_len_gbk
    return _char_len_sjis


def _unit_text(data, kind, start, end, char_len):
    raw = data[start:end]
    return _element_text(raw, char_len) if kind == 'text' else _string_value(raw)


def apply_catalog(scripts, catalog):
    """Re-encode matched text units as GBK and relocate every moved jump.

    A scenario carries one text encoding, so a rewritten scene must be fully
    covered by the catalog: unmatched text keeps its original bytes (the byte
    fidelity contract) and a scene that would mix encodings is left untouched
    instead of turning the leftover text into mojibake.
    """
    if catalog.adapter != ENGINE:
        raise RuntimeError(f'RealLive localization received a {catalog.adapter} catalog')
    usable, multiline = _usable_entries(catalog)
    matched = set()
    changed = {}
    for number in sorted(scripts):
        data = scripts[number]
        header = _parse_scenario(data)
        code = header['code']
        char_len = _encoding_tools(header['encoding'])
        elements, jumps, spans = _scan(code, char_len)
        units = []
        for kind, start, end in spans:
            raw = _unit_text(code, kind, start, end, char_len)
            if not raw:
                continue
            try:
                source = raw.decode(header['encoding'])
            except UnicodeDecodeError:
                source = None
            units.append((kind, start, end, source))
        replacements = {}
        scene_end = []
        leftovers = 0
        for kind, start, end, source in units:
            if kind == 'text' and source is not None and source.startswith(SCENE_END_TEXT):
                scene_end.append((start, end, source))
                continue
            target = usable.get(source) if source is not None else None
            if target is None:
                leftovers += 1
                continue
            replacements[start] = (end, _quote_text(target))
        if leftovers or not replacements:
            # A skipped scene applies nothing, so every unit stays source.
            continue
        for start, end, source in scene_end:
            # The engine halts a scene on this text, so it must be in the
            # encoding the rebuilt scenario declares.
            try:
                payload = _quote_text(source.encode(TARGET_ENCODING))
            except UnicodeEncodeError as error:
                raise RuntimeError('RealLive scene terminator is not GBK encodable') from error
            replacements[start] = (end, payload)
        rebuilt = _relocate(code, elements, jumps, replacements)
        changed[number] = _rebuild_scenario(data, header, rebuilt)
        matched.update(
            source for kind, start, end, source in units
            if source is not None
            and not (kind == 'text' and source.startswith(SCENE_END_TEXT))
        )
    stats = {
        'scripts': len(scripts),
        'matched_sources': len(matched),
        'usable_sources': len(usable),
        'catalog_entries': len(catalog.units),
        'multiline_sources': multiline,
    }
    return changed, stats


def _override_dir(game_root):
    root = Path(game_root)
    return root.parent / (root.name + OVERRIDE_SUFFIX)


def _hash_tree(root):
    root = Path(root)
    entries = []
    for path in sorted(root.rglob('*')):
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            entries.append(f'{path.relative_to(root).as_posix()}\t{digest}')
    return hashlib.sha256('\n'.join(entries).encode('utf-8')).hexdigest()


def _source_archive(game_root):
    root = Path(game_root)
    for candidate in root.iterdir():
        if candidate.is_file() and candidate.name.lower() == 'seen.txt':
            return candidate
    raise RuntimeError('RealLive override requires the original Seen.txt in the game root')


def _manifest_path(override_dir):
    return override_dir / MANIFEST_NAME


def _read_manifest(override_dir):
    path = _manifest_path(override_dir)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding='ascii'))
    except (ValueError, UnicodeDecodeError) as error:
        raise RuntimeError(f'RealLive override manifest is unreadable: {path}') from error


def build_override_pack(entries, game_root):
    """Write loose SEENnnnn.TXT scenes and their manifest; return the directory."""
    if hasattr(entries, 'items'):
        items = sorted(entries.items())
    else:
        items = sorted(entries)
    if not items:
        raise ValueError('RealLive override pack requires at least one scene')
    payloads = {}
    for number, payload in items:
        if not 0 <= int(number) < SCENE_TOC_ENTRIES:
            raise ValueError(f'RealLive scene number {number} is out of range')
        payloads[int(number)] = bytes(payload)
    archive = _source_archive(game_root)
    source_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
    override_dir = _override_dir(game_root)
    existing = _read_manifest(override_dir) if override_dir.is_dir() else None
    if existing is not None and existing.get('source_sha256') != source_hash:
        raise ValueError(
            'RealLive original archive changed since the override was built; '
            'refusing to mix a translation with a different game build'
        )
    override_dir.mkdir(parents=True, exist_ok=True)
    manifest_scenes = []
    wanted = set()
    for number in sorted(payloads):
        name = f'SEEN{number:04d}.TXT'
        wanted.add(name)
        payload = payloads[number]
        _parse_scenario(payload)
        (override_dir / name).write_bytes(payload)
        manifest_scenes.append({
            'file': name,
            'number': number,
            'sha256': hashlib.sha256(payload).hexdigest(),
        })
    for stale in sorted(override_dir.glob('SEEN*.TXT')):
        if stale.name.upper() not in wanted:
            stale.unlink()
    manifest = {
        'encoding': TARGET_ENCODING,
        'engine': ENGINE,
        'schema_version': 1,
        'scenes': manifest_scenes,
        'source': archive.name,
        'source_sha256': source_hash,
    }
    _manifest_path(override_dir).write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + '\n', encoding='ascii')
    return override_dir


def _verify_override(override_dir, payloads):
    for number, payload in payloads.items():
        name = override_dir / f'SEEN{number:04d}.TXT'
        written = name.read_bytes()
        if written != payload:
            raise RuntimeError(f'RealLive override file changed on write: {name.name}')
        header = _parse_scenario(written)
        if header['encoding'] != TARGET_ENCODING:
            raise RuntimeError(f'RealLive override scene lost its GBK metadata: {name.name}')
        _scan(header['code'], _char_len_gbk)


def localize_reallive_game(game_root, catalog, executable=None):
    """Produce the GBK override of a RealLive game and report its coverage."""
    if catalog.adapter != ENGINE:
        raise RuntimeError(f'RealLive localization received a {catalog.adapter} catalog')
    root = Path(game_root)
    before = _hash_tree(root)
    scripts = extract_scripts(root, executable)
    changed, stats = apply_catalog(scripts, catalog)
    if stats['matched_sources'] == 0:
        raise RuntimeError(
            'RealLive localization matched no catalog text in the game scripts; '
            'check that the translation workbook belongs to this game'
        )
    if stats['usable_sources'] >= 20 and (
            stats['matched_sources'] / stats['usable_sources'] < MIN_MATCH_RATIO):
        raise RuntimeError(
            f'RealLive localization matched only {stats["matched_sources"]}/'
            f'{stats["usable_sources"]} usable catalog entries'
        )
    if not changed:
        raise RuntimeError('RealLive localization produced no translated scenes')
    override_dir = build_override_pack(changed, root)
    _verify_override(override_dir, changed)
    after = _hash_tree(root)
    if after != before:
        raise RuntimeError('RealLive localization modified the original game files')
    return {
        'engine': ENGINE,
        'scripts_total': stats['scripts'],
        'matched': stats['matched_sources'],
        'multiline': stats['multiline_sources'],
        'unmatched': stats['catalog_entries'] - stats['matched_sources'],
        'override_path': str(override_dir),
        'original_unchanged': before == after,
        'encoding': TARGET_ENCODING,
    }


def apply_table(game_root, table, executable=None):
    """Validate a keyed table against the scenarios and write the override."""
    root = Path(game_root)
    if getattr(table, 'engine', '') and table.engine != ENGINE:
        raise RuntimeError(f'RealLive localization received a {table.engine} table')
    scripts = extract_scripts(root, executable)
    sources = {}
    for number in sorted(scripts):
        for key, source in _script_units(number, scripts[number]):
            sources[key] = source
    mapping = {}
    for entry in table.entries:
        if entry.key not in sources:
            raise RuntimeError(f'RealLive table key not found in game scripts: {entry.key}')
        if entry.source != sources[entry.key]:
            raise RuntimeError(f'RealLive table source drift: {entry.key}')
        target = entry.target or ''
        if not target.strip() or target == entry.source:
            continue
        mapping[entry.source] = target
    if not mapping:
        raise RuntimeError(
            'RealLive localization matched no catalog text in the game scripts; '
            'check that the translation workbook belongs to this game'
        )
    catalog = LocalizationCatalog.from_exact_map(
        mapping, ENGINE, source_name=getattr(table, 'source_name', ''))
    return localize_reallive_game(root, catalog, executable)

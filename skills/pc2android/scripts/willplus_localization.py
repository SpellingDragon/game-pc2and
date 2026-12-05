"""WillPlus/AdvHD localization over Pulltop-layout ARC and WS2 V3 scripts.

Text is located with the VNTextPatch WS2 V3 operand layouts (MIT; see
THIRD_PARTY_NOTICES). Characters CP932 cannot carry use the same SJIS tunnel
encoding: a two-byte pair with a trailing byte below 0x40 indexes
``sjis_ext.bin`` written beside the scripts. Scripts are ror-2 encoded inside
the ARC; rewriting keeps every jump address pointing at the same instruction.

Only the read-only Pulltop layout is handled here. Other ARC layouts fail by
name instead of being rewritten.
"""
import os
import re
import struct
import tempfile
from dataclasses import dataclass
from pathlib import Path

V3_LAYOUT = {
    0x00: '', 0x01: 'bhfaa', 0x02: 'a', 0x04: 's', 0x05: '', 0x06: 'a',
    0x07: 's', 0x08: 'b', 0x09: 'bhf', 0x0A: 'hf', 0x0B: 'hb', 0x0C: 'hbh*',
    0x0D: 'hhf', 0x0E: 'hhb', 0x0F: 'b', 0x11: 'sbf', 0x12: 'sbs', 0x13: '',
    0x14: 'issb', 0x15: 'sb', 0x16: 'bb', 0x17: '', 0x18: 'bs', 0x19: '',
    0x1A: 's', 0x1B: 'b', 0x1C: 'sshb', 0x1D: 'h', 0x1E: 'ssffhhbf',
    0x1F: 'sf', 0x20: 'sfh', 0x21: 'shhh', 0x22: 'sb', 0x28: 'ssffhhbhhbf',
    0x29: 'sf', 0x2A: 'sfh', 0x2B: 's', 0x2C: 's', 0x2D: 'sb', 0x2E: '',
    0x2F: 'shf', 0x32: 's', 0x33: 'ssbb', 0x34: 'ssbb', 0x35: 'ssbbb',
    0x36: 'sfffffffbb', 0x37: 's', 0x38: 'sb', 0x39: 'sbbh*', 0x3A: 'sbb',
    0x3B: 'sshhhffffffff', 0x3C: 's', 0x3D: 'h', 0x3E: '', 0x3F: 's*',
    0x40: 'ssb', 0x41: 'sb', 0x42: 'sh', 0x43: 's', 0x44: 'ssb',
    0x45: 'shffff', 0x46: 'shbffff', 0x47: 'sshbbfffffhf', 0x48: 'sshbbs',
    0x49: 'sss', 0x4A: 'ss', 0x4B: 'shhffff', 0x4C: 'shhbffff',
    0x4D: 'sshhbbfffffhf', 0x4E: 'sshhbbs', 0x4F: 'sshs', 0x50: 'ssh',
    0x51: 'sshfb', 0x52: 'ssfhfbs', 0x53: 'ss', 0x54: 'sss', 0x55: 'ss',
    0x56: 'sbhfffffffffffbffffbhshssf', 0x57: 'sh', 0x58: 'ss', 0x59: 'ssh',
    0x5A: 'sh*', 0x5B: 'shb', 0x5C: 's', 0x5D: 'ssb', 0x5E: 'sff', 0x5F: 's',
    0x60: 'hhhh', 0x61: 'bffff', 0x62: 's', 0x63: 'sb', 0x64: 'b',
    0x65: 'hbffbs', 0x66: 's', 0x67: 'bbhfffffb', 0x68: 'b',
    0x69: 'sbbfffffhf', 0x6A: 'shbbs', 0x6B: 'ss', 0x6C: 'sff', 0x6E: 'ss',
    0x6F: 's', 0x70: 'sh', 0x71: '', 0x72: 'shhs', 0x73: 'ssh', 0x74: 'ss',
    0x75: 'ss', 0x78: 'ssbbb', 0x79: 'ssf', 0x7A: 'ssfbbs', 0x7B: 'ss',
    0x7C: 'ssf', 0x7D: 'sf', 0x7E: 's', 0x7F: 'sfffff', 0x80: 's',
    0x81: 'sbsffb', 0x82: 'ssf', 0x83: 'ssff', 0x84: 'sssfhf', 0x85: 'ssbf',
    0x86: 'sfff', 0x87: 'sf', 0x88: 'sssfhf', 0x8C: 'sssbb', 0x8D: 'issbbs',
    0x8E: 'issbbs', 0x8F: 'ss', 0x90: 's', 0x96: 'hffff', 0x97: 'hbffff',
    0x98: 'shbbfffffhf', 0x99: 'shbbs', 0x9A: '', 0x9B: 's', 0x9C: 'ss',
    0x9D: 's', 0x9E: 'sb', 0x9F: 'sb', 0xC8: '', 0xC9: 'sshhhh', 0xCA: 'ss',
    0xCB: 'sbb', 0xCC: '', 0xCD: 'sssssfb', 0xCE: 'b', 0xCF: 'ssf',
    0xD0: 'sh', 0xD1: 'sh', 0xD2: 's', 0xD3: 's', 0xD4: 'shh', 0xE6: 'ii',
    0xE7: '', 0xE8: '', 0xF0: 'b', 0xF8: '', 0xF9: 'bs', 0xFA: '', 0xFB: 'b',
    0xFC: 'h', 0xFD: '', 0xFE: 's', 0xFF: '',
}

NAME_CODES = ('%LC', '%LF', '%LR')
TRAILING_CODES = re.compile(r'(?:%\w+)+$')
TUNNEL_LIMIT = 0x3B * 0x3A
SPEC_EXTENSIONS = ('.ws2',)


@dataclass
class ArcEntry:
    name: str
    data: bytes


def _ror2(data):
    return bytes(((b >> 2) | ((b & 3) << 6)) & 0xFF for b in data)


def _rol2(data):
    return bytes(((b << 2) | (b >> 6)) & 0xFF for b in data)


def read_arc(path):
    """Read a Pulltop-layout ARC; other layouts fail with their path named."""
    path = Path(path)
    raw = path.read_bytes()
    if len(raw) < 8:
        raise RuntimeError(f'willplus ARC too short: {path}')
    count, table_size = struct.unpack_from('<II', raw, 0)
    table_end = 8 + table_size
    if count > 100_000 or table_end > len(raw):
        raise RuntimeError(f'willplus ARC is not the Pulltop layout: {path}')
    at = 8
    entries = []
    for _ in range(count):
        if at + 8 > table_end:
            raise RuntimeError(f'willplus ARC table truncated: {path}')
        size, offset = struct.unpack_from('<II', raw, at)
        at += 8
        units = []
        while True:
            if at + 2 > table_end:
                raise RuntimeError(f'willplus ARC name overrun: {path}')
            unit = raw[at:at + 2]
            at += 2
            if unit == b'\x00\x00':
                break
            units.append(unit)
        name = b''.join(units).decode('utf-16-le')
        start = table_end + offset
        if start + size > len(raw):
            raise RuntimeError(f'willplus ARC entry out of bounds: {path}#{name}')
        entries.append(ArcEntry(name, raw[start:start + size]))
    if at != table_end:
        raise RuntimeError(f'willplus ARC table size mismatch: {path}')
    return entries


def write_arc(path, entries):
    path = Path(path)
    records = bytearray()
    data = bytearray()
    for entry in entries:
        name = entry.name.encode('utf-16-le') + b'\x00\x00'
        records += struct.pack('<II', len(entry.data), len(data)) + name
        data += entry.data
    payload = struct.pack('<II', len(entries), len(records)) + bytes(records) + bytes(data)
    handle, temporary = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
    try:
        with os.fdopen(handle, 'wb') as output:
            output.write(payload)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


class _Reader:
    def __init__(self, data, what):
        self.data = data
        self.at = 0
        self.what = what
        self.addresses = []

    def take(self, size):
        end = self.at + size
        if end > len(self.data):
            raise RuntimeError(f'willplus WS2 overrun in {self.what}')
        value = self.data[self.at:end]
        self.at = end
        return value

    def byte(self):
        return self.take(1)[0]

    def operand(self, kind):
        if kind == 'b':
            return self.byte()
        if kind == 'h':
            return struct.unpack('<h', self.take(2))[0]
        if kind == 'i':
            return struct.unpack('<i', self.take(4))[0]
        if kind == 'f':
            return struct.unpack('<f', self.take(4))[0]
        if kind == 'a':
            at = self.at
            value = struct.unpack('<i', self.take(4))[0]
            if value < 0 or value >= len(self.data):
                raise RuntimeError(f'willplus WS2 address outside source in {self.what}')
            self.addresses.append(at)
            return value
        if kind == 's':
            start = self.at
            end = self.data.find(b'\x00', start)
            if end < 0:
                raise RuntimeError(f'willplus WS2 unterminated string in {self.what}')
            self.at = end + 1
            return (start, end)
        raise RuntimeError(f'willplus WS2 operand layout {kind!r} in {self.what}')

    def operands(self, template):
        values = []
        index = 0
        while index < len(template):
            kind = template[index]
            if index + 1 < len(template) and template[index + 1] == '*':
                count = self.byte()
                index += 2
                values.extend(self.operand(kind) for _ in range(count))
            else:
                values.append(self.operand(kind))
                index += 1
        return values

    def instruction(self):
        opcode = self.byte()
        template = V3_LAYOUT.get(opcode)
        if template is None:
            raise RuntimeError(
                f'willplus WS2 opcode {opcode:#04x} is not in the V3 layout: {self.what}')
        return opcode, self.operands(template)


def disassemble(data, what='script'):
    """Return text ranges ``(kind, start, end)`` and address field offsets."""
    reader = _Reader(data, what)
    texts = []
    while reader.at < len(data) - 8:
        opcode, operands = reader.instruction()
        if opcode == 0x14:
            texts.append(('message', *operands[2]))
        elif opcode == 0x15:
            texts.append(('name', *operands[0]))
        elif opcode == 0x0F:
            for _ in range(operands[0]):
                choice = reader.operands('hsbh')
                texts.append(('message', *choice[1]))
                reader.instruction()
    if reader.at > len(data) - 8:
        raise RuntimeError(f'willplus WS2 trailer overrun: {what}')
    return texts, reader.addresses


def _display(raw, kind):
    if kind == 'name':
        for code in NAME_CODES:
            raw = raw.replace(code, '')
        return raw
    raw = TRAILING_CODES.sub('', raw)
    return raw.replace('\\n', '\n')


def _restore(original, target, kind):
    if kind == 'name':
        for code in NAME_CODES:
            if original.startswith(code):
                return code + target
        return target
    match = TRAILING_CODES.search(original)
    text = target.replace('\r\n', '\n').replace('\n', ' \\n')
    return text + (match.group(0) if match else '')


def _tunnel_code(index):
    if index >= TUNNEL_LIMIT:
        raise RuntimeError('willplus SJIS tunnel limit exceeded')
    high, low = divmod(index, 0x3A)
    low += 1
    for boundary in (0x09, 0x0A, 0x0D, 0x20, 0x2C):
        if low >= boundary:
            low += 1
    high = 0x81 + high if high < 0x1F else 0xE0 + (high - 0x1F)
    return (high << 8) | low


class SjisTunnel:
    """Assign tunnel codes on first use; ``table`` is the runtime mapping."""

    def __init__(self):
        self._codes = {}
        self._chars = []

    @property
    def characters(self):
        return len(self._chars)

    def encode(self, text):
        out = bytearray()
        for character in text:
            if ord(character) > 0xFFFF:
                raise RuntimeError('willplus SJIS tunnel cannot carry surrogate characters')
            code = self._codes.get(character)
            if code is not None:
                out += code.to_bytes(2, 'big')
                continue
            try:
                encoded = character.encode('cp932')
            except UnicodeEncodeError:
                encoded = None
            if encoded is not None and (len(encoded) == 1 or encoded[0] < 0xF0):
                out += encoded
                continue
            code = _tunnel_code(len(self._chars))
            self._codes[character] = code
            self._chars.append(character)
            out += code.to_bytes(2, 'big')
        return bytes(out)

    def table(self):
        return b''.join(ord(character).to_bytes(2, 'little') for character in self._chars)


def _arc_paths(root):
    return sorted(path for path in Path(root).iterdir()
                  if path.is_file() and path.suffix.lower() == '.arc')


def _scripts(entries):
    return [entry for entry in entries if entry.name.lower().endswith(SPEC_EXTENSIONS)]


def _key(arc, script, ordinal):
    return f'willplus:{arc.name}#{script.name}#{ordinal}'


def extract_units(root):
    units = []
    for arc_path in _arc_paths(root):
        entries = read_arc(arc_path)
        for script in _scripts(entries):
            data = _ror2(script.data)
            texts, _ = disassemble(data, f'{arc_path.name}#{script.name}')
            for ordinal, (kind, start, end) in enumerate(texts):
                try:
                    raw = data[start:end].decode('cp932')
                except UnicodeDecodeError as error:
                    raise RuntimeError(
                        f'willplus source script carries SJIS tunnel text ({arc_path.name}#{script.name}); '
                        'restore the original scripts before extracting') from error
                display = _display(raw, kind)
                if display.strip():
                    units.append((_key(arc_path, script, ordinal), display))
    if not units:
        raise RuntimeError(f'willplus localization found no WS2 text under {root}')
    return units


def _rewrite(data, plans, addresses, tunnel):
    output = bytearray()
    cursor = 0
    mappings = []
    for start, end, new_raw in plans:
        output += data[cursor:start]
        encoded = tunnel.encode(new_raw)
        output += encoded + b'\x00'
        old_length = end + 1 - start
        new_length = len(encoded) + 1
        if new_length != old_length:
            mappings.append((start, end + 1, new_length - old_length))
        cursor = end + 1
    output += data[cursor:]

    def map_offset(offset):
        delta = 0
        for old_start, old_end, change in mappings:
            if offset >= old_end:
                delta += change
            elif offset > old_start:
                raise RuntimeError('willplus WS2 address points inside rewritten text')
            else:
                break
        return offset + delta

    for field in addresses:
        value = struct.unpack_from('<i', data, field)[0]
        struct.pack_into('<i', output, map_offset(field), map_offset(value))
    return bytes(output)


def apply_table(root, table):
    targets = {entry.key: entry for entry in table.entries if entry.target.strip()}
    tunnel = SjisTunnel()
    scripts = 0
    replaced = 0
    for arc_path in _arc_paths(root):
        entries = read_arc(arc_path)
        changed = False
        for script in _scripts(entries):
            data = _ror2(script.data)
            texts, addresses = disassemble(data, f'{arc_path.name}#{script.name}')
            plans = []
            used = False
            for ordinal, (kind, start, end) in enumerate(texts):
                raw = data[start:end].decode('cp932')
                item = targets.get(_key(arc_path, script, ordinal))
                if item is None:
                    plans.append((start, end, raw))
                    continue
                if item.source != _display(raw, kind):
                    raise RuntimeError(
                        f'willplus table source drift: {arc_path.name}#{script.name}#{ordinal}')
                plans.append((start, end, _restore(raw, item.target, kind)))
                used = True
                replaced += 1
            if not used:
                continue
            script.data = _rol2(_rewrite(data, plans, addresses, tunnel))
            changed = True
            scripts += 1
        if changed:
            write_arc(arc_path, entries)
    if scripts:
        Path(root, 'sjis_ext.bin').write_bytes(tunnel.table())
    return {'arcs': len(_arc_paths(root)), 'scripts': scripts, 'replaced': replaced,
            'tunnel_characters': tunnel.characters}

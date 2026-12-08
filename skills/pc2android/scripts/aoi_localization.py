"""Aoi/AGS event scripts: the message text operands of the ``AOIEV8`` stream.

Aoi keeps every displayed line in BOX8 containers inside the game's ``*.vfs``
archives. Each container entry is an ``AOIEV8`` script: a 16-byte header
(``AOIEV8\\0\\0`` + code length + string count), a code section and a
NUL-separated string heap. This module mounts the archives read-only, XOR-
decodes each box entry (key ``0x5F``), segments the instruction stream with the
census layout (``changes/03-aoi-adapter/design.md`` §5/03.13,
``crates/crysirror-aoi/src/census.rs``) and yields the string operands the
native message window publishes:

* ``0x30`` one message line;
* ``0x32`` the speaker (the second string is a voice asset id, not display
  text);
* ``0x33`` one option label (u32 restore address + three tagged values);
* ``0x81`` the 100-byte status message.

Keys are ``aoi:<box entry>#<instruction ordinal>``; the ordinal is the
zero-based instruction index in the script, the same ``unit`` counter the
CrySirror ``Machine`` reports. The output is deterministic: archives sort by
name, boxes and entries keep the container order, units keep instruction order.

Encoding is decided per script, never per string, and the raw heap bytes stay
authoritative: the decision only names the codec the text view uses. Every
non-ASCII string is tried with GBK first (the runtime decodes GBK:
``Script::text`` in ``crates/crysirror-aoi/src/archive.rs``; all 31,273
non-ASCII strings of the reference install decode GBK) and Shift-JIS second; a
heap that fits neither codec fails by name. ``census()`` returns the per-script
decision as the record the extraction contract asks for; a heap with no
non-ASCII string records ``ascii``.

Only units carrying kana or an ideograph are emitted, and printf templates
(``%d``/``%s``) are left out, matching the five-engine extraction contract
(09-localization design D2 rule 3). Everything structural is strict instead:
an opcode outside the layout, a value tag outside the native dispatcher, a
truncated container, a string index past the heap or a branch label past the
code section fails by name, and no partial table is returned.

Format evidence (read-only): ``docs/native-api/aoi.md`` and
``changes/03-aoi-adapter/design.md`` §5/03.13. Corpus census on the reference
install: 19 archives, 10,599 entries, 40 boxes, 352 scripts, 352 box entries,
81,242 instructions.
"""
import re
import struct
from dataclasses import dataclass
from pathlib import Path

VFS_MAGIC = b'VF'
VFS_HEADER_LEN = 16
VFS_NAME_LEN = 19
VFS_MIN_STRIDE = 27
VFS_VERSIONS = (0x100, 0x101)

BOX_MAGIC = b'AOIBOX8\0'
BOX_VERSION = b'OX8\0'
BOX_HEADER_LEN = 16
BOX_ENTRY_LEN = 24
BOX_NAME_LEN = 16
BOX8_XOR_KEY = 0x5F

SCRIPT_MAGIC = b'AOIEV8\0\0'
SCRIPT_HEADER_LEN = 16

# Operand layout of every opcode the profile executes (``census::layout``).
# ``u32`` is a raw little-endian dword, ``value`` a tagged value decoded below.
# ``0x0a`` is deliberately absent: its operands depend on the first tag and
# ``_branch`` decodes both established forms.
_LAYOUT = {
    **{opcode: () for opcode in (
        0x01, 0x04, 0x05, 0x06, 0x0c, 0x31, 0x39, 0x41, 0x51, 0x55, 0x59, 0x72,
        0x80, 0xe0)},
    **{opcode: ('u32',) for opcode in (0x02, 0x03, 0x0b)},
    **{opcode: ('value',) for opcode in (
        0x07, 0x26, 0x27, 0x2b, 0x30, 0x35, 0x40, 0x42, 0x61, 0x65, 0x73, 0x75,
        0x76, 0x81, 0xe1, 0xe3)},
    **{opcode: ('value', 'value') for opcode in (
        0x20, 0x2a, 0x32, 0x34, 0x38, 0x4a, 0x50, 0x53, 0x66, 0x71, 0x74, 0xe2)},
    0x33: ('u32', 'value', 'value', 'value'),
    **{opcode: ('value', 'value', 'value') for opcode in (
        0x21, 0x22, 0x23, 0x24, 0x25, 0x28, 0x29, 0x5a, 0x62, 0x63, 0x78)},
    **{opcode: ('value', 'value', 'value', 'value') for opcode in (0x52, 0x70, 0x77)},
    **{opcode: ('value',) * 5 for opcode in (0x58, 0x60)},
    0x64: ('value',) * 6,
}

# Opcodes whose first tagged operand is display text (``0x32``'s voice operand
# is the second one and stays out).
_TEXT_OPCODES = (0x30, 0x32, 0x33, 0x81)

# One script's codec, tried in this order. GBK first because the retail runtime
# decodes GBK (``Script::text``); Shift-JIS only wins when the heap's bytes
# reject GBK, which is the only case where the two views can disagree.
_SCRIPT_ENCODINGS = ('gbk', 'shift_jis')

# The extraction contract's text filter (09-localization design D2 rule 3).
_KANA = range(0x3041, 0x3100)
_FORMAT_PLACEHOLDER = re.compile(r'%[-+ #0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[diouxXeEfgGaAcsp]')


@dataclass(frozen=True)
class _Mount:
    archives: int
    entries: int
    boxes: int
    scripts: tuple


@dataclass(frozen=True)
class _Script:
    label: str
    entry: str
    strings: tuple
    encoding: str
    instructions: int
    operands: tuple

    def rows(self):
        """``(key, source)`` for every text operand that carries kana/kanji."""
        for unit, index in self.operands:
            text = self.strings[index].decode(self.encoding)
            if _is_text(text):
                yield f'aoi:{self.entry}#{unit}', text


def _is_kana(unit):
    return unit in _KANA


def _is_ideograph(unit):
    return (0x4E00 <= unit <= 0x9FFF or 0x3400 <= unit <= 0x4DBF
            or 0x3005 <= unit <= 0x3007)


def _is_text(text):
    """True when the unit carries kana or an ideograph and is not a template."""
    if _FORMAT_PLACEHOLDER.search(text):
        return False
    return any(_is_kana(ord(character)) or _is_ideograph(ord(character))
               for character in text)


def _decodes(raw, encoding):
    try:
        raw.decode(encoding)
    except UnicodeDecodeError:
        return False
    return True


def _decide_encoding(strings, label):
    """The one codec a script's heap is written in (``ascii`` when undecided)."""
    non_ascii = [(index, raw) for index, raw in enumerate(strings)
                 if any(byte >= 0x80 for byte in raw)]
    if not non_ascii:
        return 'ascii'
    for encoding in _SCRIPT_ENCODINGS:
        if all(_decodes(raw, encoding) for _, raw in non_ascii):
            return encoding
    gbk_index, gbk_raw = next(
        (index, raw) for index, raw in non_ascii if not _decodes(raw, 'gbk'))
    sjis_index, sjis_raw = next(
        (index, raw) for index, raw in non_ascii if not _decodes(raw, 'shift_jis'))
    raise RuntimeError(
        f'aoi script {label} string heap fits no profile codec: GBK rejects string '
        f'{gbk_index} ({gbk_raw.hex()}), Shift-JIS rejects string {sjis_index} '
        f'({sjis_raw.hex()})')


def _instruction_failure(label, unit, pc, detail):
    return RuntimeError(
        f'aoi script {label} instruction {unit} (pc {pc:#06x}): {detail}')


def _read_u32(code, at, label, unit, pc):
    if at + 4 > len(code):
        raise _instruction_failure(label, unit, pc,
                                   'a u32 operand runs past the code section')
    return struct.unpack_from('<I', code, at)[0]


def _require_label(code, target, label, unit, pc):
    if target >= len(code):
        raise _instruction_failure(
            label, unit, pc,
            f'label {target:#x} is past the {len(code)} byte code section')


def _operand(code, at, label, unit, pc, string_count, depth=0):
    """Decode one tagged value: ``(next offset, kind, string index)``.

    Tag values are the native dispatcher at ``0x40562d``; ``0x22``/``0x82``
    carry one further tagged value (their slot selector).
    """
    if depth > 8:
        raise _instruction_failure(label, unit, pc,
                                   'a tagged selector nests deeper than 8 values')
    if at >= len(code):
        raise _instruction_failure(label, unit, pc,
                                   'a value tag runs past the code section')
    tag = code[at]
    if tag == 0x01:
        return at + 1, 'absent', None
    if tag == 0x04:
        if at + 3 > len(code):
            raise _instruction_failure(label, unit, pc,
                                       'a string reference runs past the code section')
        index = struct.unpack_from('<H', code, at + 1)[0]
        if index >= string_count:
            raise _instruction_failure(
                label, unit, pc,
                f'string reference {index} is outside the {string_count} string heap')
        return at + 3, 'text', index
    if tag == 0x10:
        if at + 5 > len(code):
            raise _instruction_failure(label, unit, pc,
                                       'an immediate runs past the code section')
        return at + 5, 'number', None
    if tag in (0x20, 0x80):
        if at + 3 > len(code):
            raise _instruction_failure(label, unit, pc,
                                       'a slot reference runs past the code section')
        return at + 3, ('number' if tag == 0x20 else 'flag'), None
    if tag in (0x22, 0x82):
        if at + 3 > len(code):
            raise _instruction_failure(label, unit, pc,
                                       'a slot reference runs past the code section')
        next_at, kind, _index = _operand(
            code, at + 3, label, unit, pc, string_count, depth + 1)
        if kind != 'number':
            raise _instruction_failure(
                label, unit, pc,
                f'slot selector {tag:#04x} carries a {kind} where the native '
                'dispatcher resolves a number')
        return next_at, ('number' if tag == 0x22 else 'flag'), None
    if tag == 0x40:
        if at + 2 > len(code):
            raise _instruction_failure(label, unit, pc,
                                       'a selector operand runs past the code section')
        return at + 2, 'flag', None
    raise _instruction_failure(
        label, unit, pc,
        f'value tag {tag:#04x} is outside the native value dispatcher (0x40562d)')


def _branch(code, at, cursor, label, unit, string_count):
    """Decode ``0x0a``: the two forms the handler at ``0x403370`` accepts."""
    cursor, first, _index = _operand(code, cursor, label, unit, at, string_count)
    if first == 'flag':
        cursor, second, _index = _operand(code, cursor, label, unit, at, string_count)
        if second != 'flag':
            raise _instruction_failure(
                label, unit, at,
                f'0x0a compares a flag with a {second}; the handler reads two flags')
    elif first == 'number':
        if cursor >= len(code):
            raise _instruction_failure(
                label, unit, at, 'the comparison operator runs past the code section')
        operator = code[cursor]
        if operator > 5:
            raise _instruction_failure(
                label, unit, at,
                f'comparison operator {operator} is outside the six-entry native '
                'jump table (0x405559)')
        cursor += 1
        cursor, second, _index = _operand(code, cursor, label, unit, at, string_count)
        if second != 'number':
            raise _instruction_failure(
                label, unit, at,
                f'0x0a compares a number with a {second}; the handler reads two numbers')
    else:
        raise _instruction_failure(
            label, unit, at,
            f'0x0a takes a {first} as its first operand; the native handler accepts '
            'a flag or a number and no literal-selector form is established')
    target = _read_u32(code, cursor, label, unit, at)
    _require_label(code, target, label, unit, at)
    return cursor + 4, ()


def _decode(code, at, label, unit, string_count):
    """Advance one instruction: ``(next offset, opcode, tagged values)``."""
    opcode = code[at]
    cursor = at + 1
    if opcode == 0x0a:
        next_at, values = _branch(code, at, cursor, label, unit, string_count)
        return next_at, opcode, values
    layout = _LAYOUT.get(opcode)
    if layout is None:
        raise _instruction_failure(
            label, unit, at, f'opcode {opcode:#04x} is not in the AOIEV8 layout')
    values = []
    for kind in layout:
        if kind == 'u32':
            target = _read_u32(code, cursor, label, unit, at)
            _require_label(code, target, label, unit, at)
            cursor += 4
        else:
            cursor, value_kind, index = _operand(
                code, cursor, label, unit, at, string_count)
            values.append((value_kind, index))
    return cursor, opcode, tuple(values)


def _scan(code, label, string_count):
    """Segment the code section; ``(instruction count, text operands)``."""
    operands = []
    at = 0
    unit = 0
    while at < len(code):
        next_at, opcode, values = _decode(code, at, label, unit, string_count)
        if opcode in _TEXT_OPCODES:
            kind, index = values[0]
            if kind == 'text':
                operands.append((unit, index))
            elif kind != 'absent':
                raise _instruction_failure(
                    label, unit, at,
                    f'opcode {opcode:#04x} takes a {kind} as its text operand; a '
                    'string reference is required')
        at = next_at
        unit += 1
    return unit, tuple(operands)


def _script_record(label, entry, body):
    """Parse and fully validate one ``AOIEV8`` payload."""
    header = body[:8]
    if header != SCRIPT_MAGIC:
        raise RuntimeError(
            f'aoi script {label} is not an AOIEV8 payload: header {header!r}')
    if len(body) < SCRIPT_HEADER_LEN:
        raise RuntimeError(
            f'aoi script {label} is truncated: {len(body)} bytes is shorter than the '
            f'{SCRIPT_HEADER_LEN} byte header')
    code_len, declared = struct.unpack_from('<II', body, 8)
    code_end = SCRIPT_HEADER_LEN + code_len
    if code_end > len(body):
        raise RuntimeError(
            f'aoi script {label} code section {code_len} bytes runs past the '
            f'{len(body)} byte payload')
    code = body[SCRIPT_HEADER_LEN:code_end]
    strings = body[code_end:].split(b'\x00')
    if strings and strings[-1] == b'':
        strings.pop()
    if len(strings) != declared:
        raise RuntimeError(
            f'aoi script {label} declares {declared} strings but the heap holds '
            f'{len(strings)}')
    encoding = _decide_encoding(strings, label)
    instructions, operands = _scan(code, label, len(strings))
    return _Script(label, entry, tuple(strings), encoding, instructions, operands)


def _name(field):
    """Entry name decoded losslessly so the key stays injective."""
    return field.split(b'\x00', 1)[0].decode('latin-1')


def _extension_of(field):
    name = field.split(b'\x00', 1)[0]
    dot = name.rfind(b'.')
    if dot < 0 or dot == len(name) - 1:
        return b''
    return name[dot + 1:].lower()


def _vfs_boxes(path):
    """``(entry count, [(box name, payload)])`` of one ``*.vfs`` archive."""
    data = path.read_bytes()
    if len(data) < VFS_HEADER_LEN:
        raise RuntimeError(
            f'aoi VFS {path.name} is truncated: {len(data)} bytes is shorter than the '
            f'{VFS_HEADER_LEN} byte header')
    if data[:2] != VFS_MAGIC:
        raise RuntimeError(
            f'aoi VFS {path.name} is not a VFS archive: signature {data[:2]!r}')
    version, count, stride = struct.unpack_from('<HHH', data, 2)
    if version not in VFS_VERSIONS:
        raise RuntimeError(
            f'aoi VFS {path.name} has version {version:#06x}; this profile reads '
            '0x100/0x101')
    if stride < VFS_MIN_STRIDE:
        raise RuntimeError(
            f'aoi VFS {path.name} entry stride {stride} is too small for a named entry')
    if VFS_HEADER_LEN + count * stride > len(data):
        raise RuntimeError(
            f'aoi VFS {path.name} entry table ({count} x {stride}) runs past the '
            f'{len(data)} byte archive')
    boxes = []
    for index in range(count):
        at = VFS_HEADER_LEN + index * stride
        name = data[at:at + VFS_NAME_LEN]
        if _extension_of(name) != b'box':
            continue
        offset, size = struct.unpack_from('<II', data, at + VFS_NAME_LEN)
        end = offset + size
        if end > len(data):
            raise RuntimeError(
                f'aoi VFS {path.name} entry {index} ({_name(name)}) ends at {end:#x} '
                f'past the {len(data)} byte archive')
        boxes.append((_name(name), data[offset:end]))
    return count, boxes


def _box_entries(payload, label):
    """``[(entry name, XOR-decoded body)]`` of one BOX8 container."""
    header = payload[:8]
    if header != BOX_MAGIC:
        if len(header) == 8 and header[:4] == b'AOIB':
            raise RuntimeError(
                f'aoi BOX {label} version field {header[4:]!r} is outside this '
                f'profile ({BOX_VERSION!r})')
        raise RuntimeError(
            f'aoi BOX {label} is not an AOIBOX8 container: header {header!r}')
    count = struct.unpack_from('<I', payload, 8)[0]
    if BOX_HEADER_LEN + count * BOX_ENTRY_LEN > len(payload):
        raise RuntimeError(
            f'aoi BOX {label} index ({count} x {BOX_ENTRY_LEN}) runs past the '
            f'{len(payload)} byte container')
    entries = []
    for index in range(count):
        at = BOX_HEADER_LEN + index * BOX_ENTRY_LEN
        name = _name(payload[at:at + BOX_NAME_LEN])
        offset, size = struct.unpack_from('<II', payload, at + BOX_NAME_LEN)
        end = offset + size
        if end > len(payload):
            raise RuntimeError(
                f'aoi BOX {label} entry {name} ends at {end:#x} past the '
                f'{len(payload)} byte container')
        body = bytes(byte ^ BOX8_XOR_KEY for byte in payload[offset:end])
        entries.append((name, body))
    return entries


def _mount(game_root):
    """Read-only walk of ``*.vfs`` -> BOX8 entries -> ``AOIEV8`` scripts."""
    root = Path(game_root)
    if not root.is_dir():
        raise RuntimeError(f'aoi localization requires a game root directory: {root}')
    archives = sorted(path for path in root.iterdir()
                      if path.is_file() and len(path.name) > 4
                      and path.name.lower().endswith('.vfs'))
    if not archives:
        raise RuntimeError(f'aoi localization requires *.vfs archives under {root}')
    entries = 0
    boxes = 0
    scripts = []
    for path in archives:
        count, found = _vfs_boxes(path)
        entries += count
        for box_name, payload in found:
            boxes += 1
            label = f'{path.name}/{box_name}'
            for entry, body in _box_entries(payload, label):
                if body[:8] != SCRIPT_MAGIC:
                    raise RuntimeError(
                        f'aoi BOX {label} entry {entry} is not an AOIEV8 payload: '
                        f'header {body[:8]!r}')
                scripts.append((f'{label}/{entry}', entry, body))
    return _Mount(len(archives), entries, boxes, tuple(scripts))


def extract_units(game_root):
    """Return ``[(key, source)]`` for every message text operand, in walk order.

    Read-only: every archive is opened for reading only. The whole walk is
    validated before a row is returned, so a structural mismatch raises by
    name instead of yielding a partial table.
    """
    root = Path(game_root)
    mount = _mount(root)
    units = []
    seen = set()
    for label, entry, body in mount.scripts:
        for key, text in _script_record(label, entry, body).rows():
            if key in seen:
                raise RuntimeError(f'aoi localization key collision: {key}')
            seen.add(key)
            units.append((key, text))
    if not units:
        raise RuntimeError(f'aoi localization found no text units under {root}')
    return units


def census(game_root):
    """Read-only counters, including the per-script encoding decision.

    ``encodings`` maps ``<archive>/<box>/<entry>`` to ``gbk``, ``shift_jis``
    or ``ascii`` (a heap without non-ASCII strings). The other keys are the
    denominators this module checks against the CrySirror census: archive and
    entry counts, parsed boxes, scripts, instructions, heap strings and
    emitted units.
    """
    mount = _mount(Path(game_root))
    encodings = {}
    strings = 0
    instructions = 0
    units = 0
    for label, entry, body in mount.scripts:
        record = _script_record(label, entry, body)
        encodings[label] = record.encoding
        strings += len(record.strings)
        instructions += record.instructions
        units += sum(1 for _ in record.rows())
    return {
        'vfs_archives': mount.archives,
        'vfs_entries': mount.entries,
        'boxes': mount.boxes,
        'scripts': len(mount.scripts),
        'instructions': instructions,
        'strings': strings,
        'units': units,
        'encodings': encodings,
    }

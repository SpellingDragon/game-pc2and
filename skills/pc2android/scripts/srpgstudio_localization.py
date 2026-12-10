"""SRPG Studio ``data.dts``: the five read-only text surfaces of 09.1c.

The container is the ``SDTS`` version-1 archive this engine loads
(``docs/native-api/srpgstudio.md`` §Container). Five surfaces carry display
text, and each one is read here the way the port reads it in
``crates/crysirror-srpgstudio``:

* the trailing plaintext store run (``0x22B9BDC8..0x2312DA2E`` in the retail
  copy) holds 255 UTF-16LE JavaScript units and 19 PNG records
  (``archive/sdts.rs::read_store_run``); a unit's string literals are its
  display text, keyed ``#js:<unit>@<offset>``;
* the data section past the run is one RC4 region under the ``_dynamic`` key
  (``crypto.rs::derive_data_schedule``). Its first complete event page list
  holds tagged command records whose text fields are the scenario lines, keyed
  ``#rec:<offset>`` (``event.rs::COMMAND_CLASSES``);
* the project-config block carries the six window/title texts and the
  voice-category name, keyed ``#project:<field>``
  (``project.rs::decode_project_config``);
* the project UI and text-UI tables carry one display name per keyed record,
  keyed ``#textui:<key>`` (``project.rs::decode_project_ui``). A UI record's
  key is prefixed ``ui:`` so the two tables never share a key space;
* the five ``CommandLayoutType`` lists carry one display name per keyed
  command record — the title's menu labels among them — keyed
  ``#cmd:<layout>:<index>`` (``event.rs::locate_command_layouts``). The
  runtime draws exactly these names: the title scene's scrollbar resolves a
  command's caption through ``getCommandName`` -> ``CommandLayout.getName``
  and submits it as a ``TextRun`` source.

Every offset in a key is a byte offset: for ``#js`` inside the record's stored
UTF-16LE payload (the opening quote), for ``#rec`` inside the decrypted data
section (the text's ``u32`` byte-length word, so two texts of one record stay
distinct). The order is the walk order: JavaScript units in store order,
records in section order, project texts in the block's own field order, then UI
records and text-UI records in table order, then the five command-layout lists
in ``CommandLayoutType`` order with each list's records in list order.

Read-only throughout: the container and ``system.dat`` are opened for reading
and nothing under the game root is written or created. A container that does
not align (store run, text length, page/command grammar, project/UI segment,
command-layout run) fails by name with the file and the offset and never
returns a partial table.

Text units keep the engine's boundary: one JavaScript literal, one record text
field, one project text, one table display name. Only units with kana or an
ideograph are emitted (the extractor contract's §3 rule); pure ASCII strings,
format templates and file paths count as non-text. A text field stores its byte
length including a trailing NUL terminator, which the native accessors trim
before drawing (``CommandObject::answer``); the unit is the trimmed text so it
matches the drawn string.
"""
import hashlib
import re
import struct
import unicodedata
from array import array
from dataclasses import dataclass
from pathlib import Path

CONTAINER_NAME = 'data.dts'
SYSTEM_NAME = 'system.dat'

# `SDTS` v1 header (`archive/sdts.rs`).
MAGIC = b'SDTS'
VERSION = 1
DATA_BASE = 0xA8
TAG_OFFSET = 0x08
PAYLOAD_END_OFFSET = 0x14
GROUP_TABLE_OFFSET = 0x1C
GROUP_TABLE_LEN = 35
HEADER_LEN = 0x120

# The data section's hand-off (`event.rs::DataSection`).
MATERIAL_LENGTH = 16
LEAD_OFFSET = 0x10
LEAD_SKIP = 0xFF
LEAD_CURSOR = 0x14
SKIPPED_LEAD_CURSOR = 0x18
SYSTEM_MAGIC = b'SDAT'
SYSTEM_LENGTH = 8 + MATERIAL_LENGTH

# `_dynamic` as the provider's string path hashes it: `lstrlenW` counts UTF-16
# characters while `CryptHashData` takes a byte count, so only the first four
# characters are hashed and the MD5 digest is the 128-bit key
# (`crypto.rs::MATERIAL_DYNAMIC`).
MATERIAL_DYNAMIC = b'\x5f\x00\x64\x00\x79\x00\x6e\x00'
DYNAMIC_KEY = hashlib.md5(MATERIAL_DYNAMIC).digest()

MAX_RECORDS = 1 << 20
MAX_NAME_BYTES = 4096
MAX_TEXT_BYTES = 1 << 20
# The structural scans bound a candidate's first count word to one `u16`, so
# the scan can walk every `\0\0` pair instead of every byte. A list, text or
# table outside that bound cannot be a retail record.
SCAN_MAX_COUNT = 0xFFFF
SCAN_MAX_RECORDS = 4096
SCAN_MAX_TEXT_BYTES = 0x4000

# `[0x503268]`, the header word that gates the version-dependent fields.
VERSION_GATED_TAG = 0x40F

# Field kinds, in the order a class's `load` reads them (`event.rs::Field`).
WORD = 'word'
GATED_WORD = 'gated-word'
TEXT = 'text'

# The command classes whose `load` was read, keyed by their type id.
COMMAND_CLASSES = {
    0: ('MessageShow', (WORD, WORD, WORD, WORD, TEXT)),
    1: ('MessageErase', (WORD, WORD, WORD)),
    2: ('MessageTerop', (WORD, WORD, GATED_WORD, GATED_WORD, GATED_WORD, TEXT)),
    3: ('StillMessage', (WORD, WORD, GATED_WORD, TEXT)),
    100: ('MessageScroll', (WORD, WORD, WORD, WORD, TEXT)),
    101: ('MessageTitle', (WORD, WORD, TEXT)),
}

# Ids the factory builds whose `load` was not read: a record of such a class is
# a named refusal in the port, so a page list carrying one is not accepted
# either (`event.rs::COMMAND_CLASSES` `unread`).
UNREAD_COMMAND_CLASSES = {103: 'ChoiceShow'}

# The ids the script-visible factory at 0x4857E0 builds, as inclusive spans.
COMMAND_ID_SPANS = (
    (0x01, 0x03), (0x64, 0x67), (0xC8, 0xCC), (0x12C, 0x130), (0x190, 0x195),
    (0x1F4, 0x1FF), (0x3E8, 0x3EB), (0x44C, 0x44F), (0x4B0, 0x4B3),
    (0x514, 0x515), (0x578, 0x57C), (0x5DC, 0x5E0), (0x640, 0x648),
    (0x6A5, 0x6A5), (0x708, 0x708),
)

# The project-config block (`project.rs::decode_project_config`).
PROJECT_TEXT_FIELDS = (
    'window_title', 'game_title', 'staff_roll_string',
    'project_text_1', 'project_text_2', 'project_text_3',
)
PROJECT_TEXTS = 6
PROJECT_OPTIONS = 8
PROJECT_MAX_VALUES = 7
PROJECT_MAX_PARAMETERS = 11
PROJECT_BATTLE_VALUES = 4
MAX_VALUE_DOMAIN = 10_000_000
MAX_PARAMETER_DOMAIN = 1_000_000
BATTLE_VALUE_DOMAIN = 1_000_000
RESOLUTION_DOMAIN = 63
MAX_PARAMETER_DEFAULT = 0x1E
# Tags from which the block grows a field (`project.rs` write-point table).
MAX_PARAMETER_TAG = 0x418
UNIT_COMMAND_TAG = 0x43D
UNIT_COMMAND_ENTRY_TAG = 0x4F3
UNIT_COMMAND_EXTRA_TAG = 0x4D5
EXTENSION_FIRST_OFFSET = 0x38C
EXTENSION_WORD_COUNT = 41
VOICE_CATEGORY_TAG = 0x3EA
ALLY_BATTLE_TAG = 0x415
ALLY_BATTLE_WORD = (0x3E8 - EXTENSION_FIRST_OFFSET) // 4

# The `UserExtension` gate chain of `0x483540`, in cursor order:
# `(tag, first project offset, closed-gate defaults)`.
EXTENSION_GATES = (
    (0x3EA, 0x38C, (0, 0, 0, 0)),
    (0x3EE, 0x39C, (0, 0, 0)),
    (0x3EF, 0x3A8, (0,)),
    (0x3F0, 0x3AC, (0,)),
    (0x3F1, 0x3B0, (0, 0)),
    (0x3F3, 0x3B8, (0,)),
    (0x3F9, 0x3BC, (0,)),
    (0x3FB, 0x3C0, (0,)),
    (0x3FE, 0x3C4, (0, 0, 0)),
    (0x401, 0x3D0, (0, 0, 0)),
    (0x404, 0x3DC, (0,)),
    (0x409, 0x3E0, (0,)),
    (0x40F, 0x3E4, (0,)),
    (0x413, 0x3E8, (1,)),
    (0x415, 0x3EC, (0,)),
    (0x418, 0x3F0, (1, 0, 0)),
    (0x42B, 0x3FC, (100, 100)),
    (0x431, 0x404, (1, 1, 1)),
    (0x437, 0x410, (1,)),
    (0x43D, 0x414, (1,)),
    (0x441, 0x418, (0,)),
    (0x446, 0x41C, (0,)),
    (0x477, 0x420, (0,)),
    (0x489, 0x424, (0,)),
    (0x4A6, 0x42C, (1,)),
    (0x4D2, 0x428, (0,)),
)

# The project UI/text-UI tables (`project.rs::decode_project_ui`).
MAX_UI_RECORDS = 4096
MAX_GRAPHICS_SELECTOR = 2
GRAPHICS_GROUPS = 14
UI_KEY_LIMIT = 128
COLOR_DOMAIN = 0x00FF_FFFF

# The five `CommandLayoutType` lists (`event.rs::locate_command_layouts`):
# `TITLE` 0 .. `UNITMARSHAL` 4, `CommandVisibleType` `SHOW` 0 ..
# `HIDE` 3, and the `CommandActionType` ids the store names. The record
# grammar is the stored index, the visible/action/layout words, one condition
# word, the two `(kind, index)` words exactly when it is non-zero, then the
# UTF-16LE name with its byte length.
COMMAND_LAYOUT_TYPES = 5
MAX_LAYOUT_RECORDS = 256
COMMAND_VISIBLE_MAX = 3
COMMAND_ACTIONS = frozenset(
    tuple(range(0, 3)) + tuple(range(10, 18)) + tuple(range(20, 28))
    + tuple(range(30, 36)) + tuple(range(40, 45)))

# The JavaScript unit scanner: a regex literal follows an operator or one of
# these keywords, everything else is a division (`event.rs`'s `<`/`/` case is
# the same ambiguity; the store's units are ES5).
REGEX_KEYWORDS = frozenset((
    'return', 'typeof', 'case', 'in', 'of', 'delete', 'void', 'instanceof',
    'new', 'do', 'else', 'throw',
))
REGEX_OPERATORS = frozenset('(,=:[!&|?{};+-*%<>~^')

_KANA = range(0x3040, 0x3100)


class _Reject(RuntimeError):
    """A structural candidate that does not decode; a scan moves on."""


@dataclass(frozen=True)
class StoreCensus:
    """The store walk of one copy, as a census anchor quotes it."""
    records: int
    js_units: int
    png_records: int
    run_start: int
    run_end: int


@dataclass(frozen=True)
class _Header:
    tag: int
    payload_end: int
    run_start: int


@dataclass(frozen=True)
class _Record:
    name: str
    offset: int
    length: int


@dataclass(frozen=True)
class _DataSection:
    bytes: bytes
    cursor: int


@dataclass(frozen=True)
class _Command:
    label_offset: int
    label: str
    texts: tuple


@dataclass(frozen=True)
class _ProjectBlock:
    structure_offset: int
    texts: tuple
    voice_category_name: str
    game_options: tuple
    max_values: tuple
    max_parameters: tuple
    resolution_index: int
    battle_values: tuple


@dataclass(frozen=True)
class _UiRecord:
    key: str
    display: str


@dataclass(frozen=True)
class _ProjectUi:
    ui_offset: int
    ui: tuple
    text_ui_offset: int
    text_ui: tuple


def _word(data, at, what):
    if at < 0 or at + 4 > len(data):
        raise _Reject(
            f'{what} at {at:#x} runs past the {len(data)}-byte region')
    return struct.unpack_from('<I', data, at)[0]


def _utf16(raw, what):
    try:
        return raw.decode('utf-16-le')
    except UnicodeDecodeError as error:
        raise _Reject(f'{what} is not valid UTF-16LE ({error.reason})') from None


def _text_field(data, at, what, limit, *, scan=False, required=False):
    """One text field: `u32` byte length, then that many UTF-16LE bytes."""
    length = _word(data, at, what)
    if length % 2:
        raise _Reject(
            f'{what} at {at:#x} declares {length} bytes, not a UTF-16LE length')
    if length > limit:
        raise _Reject(
            f'{what} at {at:#x} declares {length} bytes (limit {limit})')
    start = at + 4
    if start + length > len(data):
        raise _Reject(
            f'{what} text at {start:#x} ({length} bytes) runs past the '
            f'{len(data)}-byte region')
    text = _utf16(data[start:start + length], f'{what} at {at:#x}')
    if scan and not _display_text(text, required):
        raise _Reject(f'scan: {what} at {at:#x} is not a display text')
    return text, start + length


def _is_control(character):
    return unicodedata.category(character) == 'Cc'


def _display_text(text, required):
    """Whether ``text`` reads as a stored display string.

    The stored byte length may include trailing NULs (the retail titles do); a
    NUL inside the text or any other control character except CR/LF/TAB is not
    a display string.
    """
    core = text.rstrip('\0')
    if '\0' in core:
        return False
    if required and not core:
        return False
    return all(ch in '\r\n\t' or not _is_control(ch) for ch in core)


def _is_ideograph(character):
    code = ord(character)
    return (0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF
            or 0x3005 <= code <= 0x3007)


def _has_source_language(text):
    """Whether ``text`` carries kana or an ideograph (the unit filter)."""
    return any(ord(ch) in _KANA or _is_ideograph(ch) for ch in text)


def _text_unit(text, what, path):
    """One stored text field as a unit: the accessors' trailing-NUL trim."""
    unit = text.rstrip('\0')
    if '\0' in unit:
        raise RuntimeError(
            f'srpgstudio {what} carries a NUL inside its text: {path}')
    return unit


def _read_header(handle, path):
    handle.seek(0)
    header = handle.read(HEADER_LEN)
    if len(header) < HEADER_LEN:
        raise RuntimeError(
            f'srpgstudio {path.name} header truncated: {len(header)} bytes, need '
            f'{HEADER_LEN:#x}: {path}')
    if header[:4] != MAGIC:
        raise RuntimeError(
            f'srpgstudio {path.name} magic {header[:4]!r} is not SDTS: {path}')
    version = struct.unpack_from('<I', header, 4)[0]
    if version != VERSION:
        raise RuntimeError(
            f'srpgstudio {path.name} version {version} is not the known {VERSION}: {path}')
    tag = struct.unpack_from('<I', header, TAG_OFFSET)[0]
    payload_end = struct.unpack_from('<I', header, PAYLOAD_END_OFFSET)[0] + DATA_BASE
    if payload_end < HEADER_LEN:
        raise RuntimeError(
            f'srpgstudio {path.name} declares its payload end at {payload_end:#x}, '
            f'before the {HEADER_LEN:#x}-byte header: {path}')
    groups = []
    for index in range(GROUP_TABLE_LEN):
        at = GROUP_TABLE_OFFSET + index * 4
        absolute = struct.unpack_from('<I', header, at)[0] + DATA_BASE
        if groups and absolute < groups[-1]:
            raise RuntimeError(
                f'srpgstudio {path.name} group table not increasing at entry '
                f'{index} ({groups[-1]:#x} then {absolute:#x}): {path}')
        if absolute < HEADER_LEN:
            raise RuntimeError(
                f'srpgstudio {path.name} group {index} starts inside the header '
                f'({absolute:#x}): {path}')
        groups.append(absolute)
    run_start = groups[-1]
    if run_start >= payload_end:
        raise RuntimeError(
            f'srpgstudio {path.name} store run starts at {run_start:#x}, at or past '
            f'the payload end {payload_end:#x}: {path}')
    return _Header(tag, payload_end, run_start)


def _read_run(handle, header, path):
    length = header.payload_end - header.run_start
    handle.seek(header.run_start)
    run = handle.read(length)
    if len(run) != length:
        raise RuntimeError(
            f'srpgstudio {path.name} ends at {header.run_start + len(run):#x}, before '
            f'the declared payload end {header.payload_end:#x}: {path}')
    return run


def _walk_run(run, path):
    """Walk the plaintext store run record by record; the end must land exactly."""
    records = []
    cursor = 0
    try:
        while cursor < len(run):
            store_at = cursor
            count = _word(run, cursor, 'store count')
            if count > MAX_RECORDS:
                raise RuntimeError(
                    f'srpgstudio {path.name} store at {store_at:#x} declares {count} '
                    f'records (limit {MAX_RECORDS}): {path}')
            cursor += 4
            for index in range(count):
                name_length = _word(run, cursor, f'record {index} name length')
                if (name_length == 0 or name_length > MAX_NAME_BYTES
                        or name_length % 2):
                    raise RuntimeError(
                        f'srpgstudio {path.name} record {index} of store {store_at:#x} '
                        f'has name length {name_length}: {path}')
                cursor += 4
                name = _utf16(
                    run[cursor:cursor + name_length],
                    f'record {index} name of store {store_at:#x}')
                cursor += name_length
                name = name.rstrip('\0')
                data_length = _word(run, cursor, f'record {name!r} data length')
                cursor += 4
                if cursor + data_length > len(run):
                    raise RuntimeError(
                        f'srpgstudio {path.name} record {name!r} payload at '
                        f'{cursor:#x} ({data_length} bytes) runs past the store run '
                        f'end {len(run):#x}: {path}')
                records.append(_Record(name, cursor, data_length))
                cursor += data_length
    except _Reject as error:
        raise RuntimeError(
            f'srpgstudio {path.name} store run does not align: {error}: {path}') from None
    if cursor != len(run):
        raise RuntimeError(
            f'srpgstudio {path.name} store run ended at {cursor:#x}, not at the '
            f'payload end {len(run):#x}: {path}')
    return tuple(records)


def _read_system_material(path):
    if not path.is_file():
        raise RuntimeError(
            f'srpgstudio data section needs the record key copy {path}: the '
            'section\'s first 16 bytes are that material')
    raw = path.read_bytes()
    if len(raw) != SYSTEM_LENGTH:
        raise RuntimeError(
            f'srpgstudio {path.name} is {len(raw)} bytes (expected {SYSTEM_LENGTH}: '
            f'SDAT + version + {MATERIAL_LENGTH}-byte body): {path}')
    if raw[:4] != SYSTEM_MAGIC:
        raise RuntimeError(
            f'srpgstudio {path.name} magic {raw[:4]!r} is not SDAT: {path}')
    return raw[8:8 + MATERIAL_LENGTH]


def _xor_keystream(key, data):
    """RC4 under ``key`` as one keystream over ``data`` (ARC4, 256-byte state)."""
    state = list(range(256))
    other = 0
    for index in range(256):
        other = (other + state[index] + key[index % len(key)]) & 0xFF
        state[index], state[other] = state[other], state[index]
    stream = bytearray(len(data))
    first = 0
    second = 0
    for position in range(len(data)):
        first = (first + 1) & 0xFF
        head = state[first]
        second = (second + head) & 0xFF
        tail = state[second]
        state[first] = tail
        state[second] = head
        stream[position] = state[(head + tail) & 0xFF]
    xor = int.from_bytes(data, 'big') ^ int.from_bytes(stream, 'big')
    return xor.to_bytes(len(data), 'big')


def _read_data_section(handle, header, material, path):
    handle.seek(0, 2)
    end = handle.tell()
    if end <= header.payload_end:
        raise RuntimeError(
            f'srpgstudio {path.name} ends at {end:#x}, so the data section after '
            f'{header.payload_end:#x} is empty: {path}')
    length = end - header.payload_end
    handle.seek(header.payload_end)
    stored = handle.read(length)
    if len(stored) != length:
        raise RuntimeError(
            f'srpgstudio {path.name} data section truncated: {len(stored)} of '
            f'{length} bytes: {path}')
    section = _xor_keystream(DYNAMIC_KEY, stored)
    copy = section[:MATERIAL_LENGTH]
    if copy != material:
        raise RuntimeError(
            f'srpgstudio {path.name} data section starts with {copy.hex()} instead of '
            f'the {SYSTEM_NAME}[8..24] material {material.hex()}; the `_dynamic` key or '
            f'the region boundary is wrong: {path}')
    if len(section) < LEAD_OFFSET + 4:
        raise RuntimeError(
            f'srpgstudio {path.name} data section is {len(section)} bytes, too short for '
            f'its {MATERIAL_LENGTH}-byte key copy and leading word: {path}')
    lead = struct.unpack_from('<I', section, LEAD_OFFSET)[0]
    cursor = SKIPPED_LEAD_CURSOR if lead == LEAD_SKIP else LEAD_CURSOR
    if cursor > len(section):
        raise RuntimeError(
            f'srpgstudio {path.name} {len(section)}-byte data section cannot hold its '
            f'{cursor:#x}-byte hand-off (leading word {lead}): {path}')
    return _DataSection(section, cursor)


SMALL_WORDS = re.compile(
    rb'(?=[\x01-\xff]\x00\x00\x00)|(?=[\x00-\xff][\x01-\xff]\x00\x00)')


def _small_word_candidates(data):
    """Even offsets where a little-endian ``u32`` is ``1..0xFFFF``.

    Every count, text length and table count these scans accept fits that
    bound, is at least one and starts on an even offset (every section field is
    a ``u32`` or an even-length text), so the scans visit only those words
    instead of every byte of the region.
    """
    found = array('I')
    for match in SMALL_WORDS.finditer(data):
        at = match.start()
        if not at & 1:
            found.append(at)
    return found


def _utf16_code_units(text):
    return len(text) + sum(1 for character in text if ord(character) > 0xFFFF)


def _regex_start(text, at):
    previous = at - 1
    while previous >= 0 and text[previous] in ' \t':
        previous -= 1
    if previous < 0:
        return True
    character = text[previous]
    if character in REGEX_OPERATORS:
        return True
    if character.isalpha() or character == '_' or character == '$':
        start = previous
        while start >= 0 and (text[start].isalnum() or text[start] in '_$'):
            start -= 1
        return text[start + 1:previous + 1] in REGEX_KEYWORDS
    return False


def _regex_end(text, at):
    """Index of the regex literal's closing ``/``, or where it stops being one."""
    cursor = at + 1
    in_class = False
    while cursor < len(text):
        character = text[cursor]
        if character == '\\':
            cursor += 2
            continue
        if character == '[':
            in_class = True
        elif character == ']':
            in_class = False
        elif character == '/' and not in_class:
            return cursor
        elif character in '\r\n':
            return cursor
        cursor += 1
    return cursor


def _js_literals(text):
    """Yield ``(offset, raw)`` for the string literals of one JavaScript unit.

    Comments are skipped, a regular-expression literal is recognised after an
    operator or one of ``REGEX_KEYWORDS``, and a quote that never closes on its
    line is not a literal: the scan moves one character on instead of borrowing
    the next quote. The store's units are ES5, so a template literal is not a
    unit (the retail copy carries none).
    """
    at = 0
    size = len(text)
    while at < size:
        character = text[at]
        if character == '/' and at + 1 < size and text[at + 1] == '/':
            end = text.find('\n', at)
            at = size if end < 0 else end + 1
            continue
        if character == '/' and at + 1 < size and text[at + 1] == '*':
            end = text.find('*/', at + 2)
            at = size if end < 0 else end + 2
            continue
        if character in '"\'':
            end = at + 1
            while end < size and text[end] != character:
                if text[end] == '\\':
                    end += 2
                    continue
                if text[end] in '\r\n':
                    break
                end += 1
            if end < size and text[end] == character:
                yield at, text[at + 1:end]
                at = end + 1
            else:
                at += 1
            continue
        if character == '/' and _regex_start(text, at):
            at = _regex_end(text, at) + 1
            continue
        at += 1


_JS_SIMPLE_ESCAPES = {
    'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', 'v': '\v',
    '0': '\0', '\\': '\\', "'": "'", '"': '"',
}


def _hex_escape(raw, at, width, unit):
    digits = raw[at:at + width]
    if len(digits) != width or any(digit not in '0123456789abcdefABCDEF'
                                   for digit in digits):
        raise RuntimeError(
            f'srpgstudio script unit {unit!r} has a malformed {width}-digit escape '
            f'at {at:#x}: {digits!r}')
    return int(digits, 16)


def _decode_js_string(raw, unit):
    """The literal's logical value: escape sequences resolved."""
    out = []
    at = 0
    size = len(raw)
    while at < size:
        character = raw[at]
        if character != '\\':
            out.append(character)
            at += 1
            continue
        if at + 1 >= size:
            raise RuntimeError(
                f'srpgstudio script unit {unit!r} ends inside an escape sequence at '
                f'{at:#x}')
        escape = raw[at + 1]
        at += 2
        if escape in _JS_SIMPLE_ESCAPES:
            out.append(_JS_SIMPLE_ESCAPES[escape])
        elif escape in '\r\n':
            if escape == '\r' and at < size and raw[at] == '\n':
                at += 1
        elif escape == 'x':
            if at + 2 > size:
                raise RuntimeError(
                    f'srpgstudio script unit {unit!r} has a truncated \\x escape at '
                    f'{at:#x}')
            out.append(chr(_hex_escape(raw, at, 2, unit)))
            at += 2
        elif escape == 'u':
            if at + 4 > size:
                raise RuntimeError(
                    f'srpgstudio script unit {unit!r} has a truncated \\u escape at '
                    f'{at:#x}')
            out.append(chr(_hex_escape(raw, at, 4, unit)))
            at += 4
        else:
            out.append(escape)
    return ''.join(out)


def _js_units(run, records, path):
    units = []
    for record in records:
        if not record.name.lower().endswith('.js'):
            continue
        raw = run[record.offset:record.offset + record.length]
        try:
            text = raw.decode('utf-16-le')
        except UnicodeDecodeError as error:
            raise RuntimeError(
                f'srpgstudio {path.name} script unit {record.name!r} is not valid '
                f'UTF-16LE ({error.reason}): {path}') from None
        wide = _utf16_code_units(text) != len(text)
        for at, literal in _js_literals(text):
            source = _decode_js_string(literal, record.name)
            if not _has_source_language(source):
                continue
            offset = 2 * (_utf16_code_units(text[:at]) if wide else at)
            units.append(
                (f'srpgstudio:{CONTAINER_NAME}#js:{record.name}@{offset:x}', source))
    return units


def _command_fields(type_id):
    """The field order of ``type_id``, or the port's own named refusal."""
    class_fields = COMMAND_CLASSES.get(type_id)
    if class_fields is not None:
        return class_fields[1]
    if type_id in UNREAD_COMMAND_CLASSES:
        raise _Reject(
            f'command type {type_id} ({UNREAD_COMMAND_CLASSES[type_id]}) is built by the '
            'factory but its `load` was not read')
    if any(low <= type_id <= high for low, high in COMMAND_ID_SPANS):
        raise _Reject(
            f'command type {type_id} ({type_id:#x}) is built by the factory at 0x4857E0, '
            'but its `load` was not read')
    raise _Reject(
        f'no command {type_id}: the factory at 0x4857E0 has no case for it')


def _decode_tagged_commands(section, offset, tag):
    """One page's tagged command list; every record names its own class."""
    count = _word(section, offset, 'command count')
    if count > MAX_RECORDS:
        raise _Reject(
            f'command list at {offset:#x} declares {count} records (limit {MAX_RECORDS})')
    cursor = offset + 4
    commands = []
    for _ in range(count):
        record_at = cursor
        cursor += 4  # the `u32` `loadDataList` stores at the object's +8
        type_id = _word(section, cursor, 'command type')
        cursor += 4
        fields = _command_fields(type_id)
        flags = _word(section, cursor, 'command flags')
        cursor += 4
        label_offset = cursor if flags >> 16 == 1 else 0
        label = None
        if label_offset:
            label, cursor = _text_field(section, cursor, 'command label', MAX_TEXT_BYTES)
        condition = _word(section, cursor, 'command condition flag')
        cursor += 4
        if condition != 0:
            raise _Reject(
                f'the record at {record_at:#x} carries a condition (flag {condition}); '
                'the condition structure loaded by 0x48B1D0 is not decoded')
        cursor += 4  # the word `0x48F18B` stores at the factory object's +8
        texts = []
        for kind in fields:
            if kind == TEXT:
                texts_at = cursor
                text, cursor = _text_field(
                    section, cursor, 'command text', MAX_TEXT_BYTES)
                texts.append((texts_at, text))
            elif kind == GATED_WORD and tag < VERSION_GATED_TAG:
                continue
            else:
                cursor += 4
                if cursor > len(section):
                    raise _Reject(
                        f'command field at {cursor - 4:#x} runs past the '
                        f'{len(section)}-byte section')
        commands.append(_Command(label_offset, label, tuple(texts)))
    return tuple(commands), cursor


def _decode_page_list(section, offset, tag):
    """One page list, its event-record tail included (`event.rs`)."""
    count = _word(section, offset, 'page count')
    if count > MAX_RECORDS:
        raise _Reject(
            f'page list at {offset:#x} declares {count} pages (limit {MAX_RECORDS})')
    cursor = offset + 4
    pages = []
    for _ in range(count):
        page_at = cursor
        cursor += 4  # the page's index
        condition = _word(section, cursor, 'page condition flag')
        cursor += 4
        if condition != 0:
            raise _Reject(
                f'the page at {page_at:#x} carries a condition (flag {condition}); the '
                'condition structure loaded by 0x48B1D0 is not decoded')
        commands, cursor = _decode_tagged_commands(section, cursor, tag)
        pages.append(commands)
    _name, cursor = _text_field(section, cursor, 'event record name', MAX_TEXT_BYTES)
    if cursor + 8 > len(section):
        raise _Reject(
            f'the event record after the page list at {offset:#x} ends before its '
            'eight-byte field')
    cursor += 8
    event_name, cursor = _text_field(section, cursor, 'event name', MAX_TEXT_BYTES)
    _tail, cursor = _text_field(section, cursor, 'event tail', MAX_TEXT_BYTES)
    return tuple(pages), cursor, event_name


def _locate_page_list(section, start, tag, path, candidates):
    """Find the first page list the section carries (`event.rs::locate_page_list`).

    The class lists that lead to the event records are not decoded, so a list is
    addressed by structure: pages, tagged command lists, per-record types and
    the event-record tail all have to parse, and the word after the tail names a
    following record. Every field is a `u32` or an even-length text, so a list
    starts on a four-byte boundary that matches the hand-off's. The candidate
    loop checks the three words every list must agree on first (a page, a zero
    condition, a command count) and, when that count is non-zero, that the first
    record names a decoded class; the section is dense in small words, so the
    full decode runs only on the survivors.
    """
    unpack = struct.unpack_from
    size = len(section)
    for at in candidates:
        if at < start or (at - start) % 4 or at + 28 > size:
            continue
        count = unpack('<I', section, at)[0]
        if not 1 <= count <= SCAN_MAX_COUNT:
            continue
        if unpack('<I', section, at + 8)[0] != 0:
            continue
        commands = unpack('<I', section, at + 12)[0]
        if commands > SCAN_MAX_COUNT:
            continue
        if commands and unpack('<I', section, at + 20)[0] not in COMMAND_CLASSES:
            continue
        try:
            pages, end, event_name = _decode_page_list(section, at, tag)
        except _Reject:
            continue
        if not pages or not event_name:
            continue
        if not any(page for page in pages):
            continue
        if end + 4 > size:
            continue
        following = unpack('<I', section, end)[0]
        if not 1 <= following <= 4096:
            continue
        return pages
    raise RuntimeError(
        f'srpgstudio no event page list in the {len(section)}-byte data section (the '
        f'scan starts at {start:#x}); the class lists before it are not decoded, so a '
        f'list is addressed by the page/command grammar of {CONTAINER_NAME}: {path}')


def _record_units(section, tag, start, path, candidates):
    pages = _locate_page_list(section, start, tag, path, candidates)
    units = []
    for command in (command for page in pages for command in page):
        if command.label is not None:
            label = _text_unit(command.label, f'record label at {command.label_offset:#x}',
                               path)
            if _has_source_language(label):
                units.append((
                    f'srpgstudio:{CONTAINER_NAME}#rec:{command.label_offset:x}', label))
        for at, text in command.texts:
            unit = _text_unit(text, f'record text at {at:#x}', path)
            if _has_source_language(unit):
                units.append((f'srpgstudio:{CONTAINER_NAME}#rec:{at:x}', unit))
    return units


class _Cursor:
    """A sequential reader over the section with named failures."""

    def __init__(self, data, at, scan):
        self.data = data
        self.at = at
        self.scan = scan

    def word(self, what):
        value = _word(self.data, self.at, what)
        self.at += 4
        return value

    def words(self, count, what):
        return tuple(self.word(what) for _ in range(count))

    def count(self, what, limit):
        value = self.word(what)
        if value > limit:
            raise _Reject(f'{what} declares {value} records (limit {limit})')
        return value

    def text(self, what, required):
        limit = SCAN_MAX_TEXT_BYTES if self.scan else MAX_TEXT_BYTES
        text, self.at = _text_field(
            self.data, self.at, what, limit, scan=self.scan, required=required)
        return text


def _decode_project_block(section, start, tag, scan):
    """The project-config block at ``start`` (`project.rs::decode_at`)."""
    cursor = _Cursor(section, start, scan)
    count_limit = SCAN_MAX_RECORDS if scan else MAX_RECORDS
    texts = tuple(
        cursor.text(f'{name} (+{0x2D8 + index * 4:#x})', index == 0)
        for index, name in enumerate(PROJECT_TEXT_FIELDS))
    game_options = cursor.words(PROJECT_OPTIONS, 'game option word (+0x2F0)')
    if scan and any(word > 1 for word in game_options):
        raise _Reject('scan: game option outside the boolean domain')
    max_values = cursor.words(PROJECT_MAX_VALUES, 'max value word (+0x310)')
    if scan and any(word == 0 or word > MAX_VALUE_DOMAIN for word in max_values):
        raise _Reject('scan: max value outside the editor domain')
    if tag >= MAX_PARAMETER_TAG:
        max_parameters = cursor.words(
            PROJECT_MAX_PARAMETERS, 'max parameter word (+0x32C)')
    else:
        read = cursor.words(9, 'max parameter word (+0x32C)')
        max_parameters = read + (MAX_PARAMETER_DEFAULT, MAX_PARAMETER_DEFAULT)
    if scan and any(word == 0 or word > MAX_PARAMETER_DOMAIN
                    for word in max_parameters):
        raise _Reject('scan: max parameter outside the editor domain')
    resolution_index = cursor.word('resolution index (+0x368)')
    if scan and resolution_index > RESOLUTION_DOMAIN:
        raise _Reject('scan: resolution index outside the mode domain')
    battle_values = cursor.words(PROJECT_BATTLE_VALUES, 'battle value word (+0x358)')
    if scan and any(word > BATTLE_VALUE_DOMAIN for word in battle_values):
        raise _Reject('scan: battle value outside the editor domain')
    cursor.words(4, 'project tail word (+0x36C)')
    if tag >= UNIT_COMMAND_TAG:
        cursor.word('project tail word (+0x37C)')
    units = cursor.count('unit-command list count (+0x380)', count_limit)
    for _ in range(units):
        cursor.words(2, 'unit-command record word')
        if tag >= UNIT_COMMAND_TAG:
            cursor.word('unit-command record word')
        if tag >= UNIT_COMMAND_ENTRY_TAG:
            entries = cursor.count('unit-command entry list count', count_limit)
            for _ in range(entries):
                cursor.words(13, 'unit-command entry word')
                if tag >= UNIT_COMMAND_EXTRA_TAG:
                    cursor.word('unit-command entry word')
    skips = cursor.count('project skip-list count (+0x384)', count_limit)
    cursor.words(skips, 'project skip-list word (+0x384)')
    voice_category_name = ''
    if tag >= VOICE_CATEGORY_TAG:
        voice_category_name = cursor.text('voice category name (+0x388)', False)
    words = [0] * EXTENSION_WORD_COUNT
    for gate_tag, offset, defaults in EXTENSION_GATES:
        index = (offset - EXTENSION_FIRST_OFFSET) // 4
        if tag >= gate_tag:
            for slot in range(index, index + len(defaults)):
                words[slot] = cursor.word('user-extension word')
        else:
            words[index:index + len(defaults)] = defaults
    # The closed `0x415` branch writes `[edi+0x60]` (`+0x3E8`) again, forcing
    # the ally-battle flag to 1 even when the `0x413` gate had read it.
    if tag < ALLY_BATTLE_TAG:
        words[ALLY_BATTLE_WORD] = 1
    return _ProjectBlock(
        start, texts, voice_category_name, game_options, max_values,
        max_parameters, resolution_index, battle_values)


def _plausible_block(block):
    """The editor's value domains, used to reject look-alike byte runs."""
    return (
        all(word <= 1 for word in block.game_options)
        and all(word != 0 and word <= MAX_VALUE_DOMAIN for word in block.max_values)
        and all(word != 0 and word <= MAX_PARAMETER_DOMAIN
                for word in block.max_parameters)
        and block.resolution_index <= RESOLUTION_DOMAIN
        and all(word <= BATTLE_VALUE_DOMAIN for word in block.battle_values)
        and _display_text(block.texts[0], True)
        and all(_display_text(text, False) for text in block.texts[1:])
        and _display_text(block.voice_category_name, False)
    )


def _text_chain_precheck(section, at):
    """Whether ``at`` opens six bound-respecting text fields."""
    cursor = at
    for index in range(PROJECT_TEXTS):
        head = section[cursor:cursor + 4]
        if len(head) < 4:
            return False
        length = struct.unpack('<I', head)[0]
        if length % 2 or length > SCAN_MAX_TEXT_BYTES or (index == 0 and length == 0):
            return False
        start = cursor + 4
        if start + length > len(section):
            return False
        if index == 0:
            try:
                text = section[start:start + length].decode('utf-16-le')
            except UnicodeDecodeError:
                return False
            if not _display_text(text, True):
                return False
        cursor = start + length
    return True


def _locate_project_block(section, start, tag, path, candidates):
    """The project-config block: the cursor first, then a structural scan.

    A candidate is accepted only when the six texts, the numeric block, the
    `0x195` list, the skip list and the gated extension run all decode, and its
    values stay inside the editor's domains. Exactly one candidate must remain.
    """
    try:
        return _decode_project_block(section, start, tag, False)
    except _Reject as cursor_error:
        cursor_reason = str(cursor_error)
    found = []
    unpack = struct.unpack_from
    size = len(section)
    for at in candidates:
        if at < start or (at - start) % 2 or at + 12 > size:
            continue
        length = unpack('<I', section, at)[0]
        if not length or length % 2 or length > SCAN_MAX_TEXT_BYTES:
            continue
        second_at = at + 4 + length
        if second_at + 4 > size:
            continue
        second = unpack('<I', section, second_at)[0]
        if second % 2 or second > SCAN_MAX_TEXT_BYTES or second_at + 4 + second > size:
            continue
        if not _text_chain_precheck(section, at):
            continue
        try:
            block = _decode_project_block(section, at, tag, True)
        except _Reject:
            continue
        if _plausible_block(block):
            found.append(block)
    if len(found) == 1:
        return found[0]
    if not found:
        raise RuntimeError(
            f'srpgstudio no complete project config segment in the {len(section)}-byte '
            f'data section (the scan starts at {start:#x}); the class lists before the '
            f'segment are not decoded, so the segment must match the loader grammar '
            f'exactly. The cursor attempt failed with: {cursor_reason}: {path}')
    offsets = ', '.join(f'{block.structure_offset:#x}' for block in found)
    raise RuntimeError(
        f'srpgstudio {len(found)} structurally complete project config segments at '
        f'{offsets}; the port refuses to pick one: {path}')


def _project_units(block, path):
    units = []
    for name, text in zip(PROJECT_TEXT_FIELDS, block.texts):
        unit = _text_unit(text, f'project text {name}', path)
        if _has_source_language(unit):
            units.append((f'srpgstudio:{CONTAINER_NAME}#project:{name}', unit))
    voice = _text_unit(block.voice_category_name, 'voice category name', path)
    if _has_source_language(voice):
        units.append(
            (f'srpgstudio:{CONTAINER_NAME}#project:voice_category_name', voice))
    return units


def _ui_key(key):
    if not key or len(key) > UI_KEY_LIMIT:
        return False
    first = key[0]
    if not (first.isascii() and (first.isalpha() or first == '_')):
        return False
    return all(character.isascii() and (character.isalnum() or character == '_')
               for character in key)


def _decode_ui_pair(section, start):
    """The UI table and the text-UI table that follows it (`project.rs`)."""
    cursor = _Cursor(section, start, True)
    ui_count = cursor.count('UI table count', MAX_UI_RECORDS)
    if ui_count == 0:
        raise _Reject(f'UI table at {start:#x} is empty')
    ui = []
    for index in range(ui_count):
        record_id = cursor.word('UI record id')
        _image = cursor.word('UI record image')
        graphics = cursor.word('UI record graphics')
        group = cursor.word('UI record group')
        display = cursor.text('UI record display name', False)
        key = cursor.text('UI record key', False).rstrip('\0')
        if record_id != index:
            raise _Reject(
                f'UI record {index} carries id {record_id}; the loader stores the '
                'record index as the id')
        if graphics >> 16 > MAX_GRAPHICS_SELECTOR:
            raise _Reject(
                f'UI record {index} selects graphics {graphics:#x}, outside the '
                'resolver\'s branches')
        if group > GRAPHICS_GROUPS:
            raise _Reject(
                f'UI record {index} carries group {group}; the resolver indexes 15 '
                'graphics lists')
        if not _ui_key(key):
            raise _Reject(f'UI record {index} key {key!r} is not an identifier')
        if any(record.key == key for record in ui):
            raise _Reject(f'UI record {index} repeats key {key!r}')
        ui.append(_UiRecord(key, display))
    text_ui_offset = cursor.at
    text_count = cursor.count('text-UI table count', MAX_UI_RECORDS)
    if text_count == 0:
        raise _Reject(f'text-UI table at {text_ui_offset:#x} is empty')
    text_ui = []
    for index in range(text_count):
        record_id = cursor.word('text-UI record id')
        _font = cursor.word('text-UI record font')
        color = cursor.word('text-UI record color')
        _image_group = cursor.word('text-UI record image group')
        image = cursor.word('text-UI record image')
        cursor.word('text-UI record option')
        display = cursor.text('text-UI record display name', False)
        key = cursor.text('text-UI record key', False).rstrip('\0')
        if record_id != index:
            raise _Reject(
                f'text-UI record {index} carries id {record_id}; the loader stores the '
                'record index as the id')
        if color > COLOR_DOMAIN or image >> 16 > MAX_GRAPHICS_SELECTOR:
            raise _Reject(
                f'text-UI record {index} carries color {color:#x} / image {image:#x}, '
                'outside the record\'s domain')
        if not _ui_key(key):
            raise _Reject(f'text-UI record {index} key {key!r} is not an identifier')
        if any(record.key == key for record in text_ui):
            raise _Reject(f'text-UI record {index} repeats key {key!r}')
        text_ui.append(_UiRecord(key, display))
    return _ProjectUi(start, tuple(ui), text_ui_offset, tuple(text_ui))


def _locate_project_ui(section, path, candidates):
    found = []
    unpack = struct.unpack_from
    size = len(section)
    for at in candidates:
        if at + 20 > size:
            continue
        count = unpack('<I', section, at)[0]
        if not 1 <= count <= MAX_UI_RECORDS:
            continue
        # The first UI record's id is its list index, its graphics selector is
        # one of the resolver's branches and its group one of the 15 lists.
        if unpack('<I', section, at + 4)[0] != 0:
            continue
        if unpack('<I', section, at + 12)[0] >> 16 > MAX_GRAPHICS_SELECTOR:
            continue
        if unpack('<I', section, at + 16)[0] > GRAPHICS_GROUPS:
            continue
        try:
            found.append(_decode_ui_pair(section, at))
        except _Reject:
            continue
        if len(found) > 1:
            break
    if len(found) == 1:
        return found[0]
    if not found:
        raise RuntimeError(
            f'srpgstudio no complete UI/text-UI table pair in the {len(section)}-byte '
            f'data section; the records are addressed by the class-0x2BF/0x2C0 '
            f'loaders\' grammar of {CONTAINER_NAME}: {path}')
    offsets = ', '.join(f'{pair.ui_offset:#x}' for pair in found)
    raise RuntimeError(
        f'srpgstudio {len(found)} structurally complete UI/text-UI table pairs at '
        f'{offsets}; the port refuses to pick one: {path}')


def _ui_units(project_ui, path):
    units = []
    for record in project_ui.ui:
        display = _text_unit(record.display, f'UI record {record.key!r}', path)
        if _has_source_language(display):
            units.append(
                (f'srpgstudio:{CONTAINER_NAME}#textui:ui:{record.key}', display))
    for record in project_ui.text_ui:
        display = _text_unit(record.display, f'text-UI record {record.key!r}', path)
        if _has_source_language(display):
            units.append((f'srpgstudio:{CONTAINER_NAME}#textui:{record.key}', display))
    return units


def _decode_layout_list(section, offset, expected, path):
    """One command-layout list (`event.rs::decode_layout_list`).

    A record is the stored index, ``visible``, ``action``, ``layout``, the
    condition word, the two switch words exactly when it is non-zero, and the
    name text. The index must equal the list position, ``layout`` must equal
    the list's type, ``visible`` stays inside ``CommandVisibleType`` and
    ``action`` inside the ids ``CommandActionType`` names, so arbitrary bytes
    cannot pass as a list.
    """
    count = _word(section, offset, 'command layout count')
    if not 1 <= count <= MAX_LAYOUT_RECORDS:
        raise _Reject(
            f'command layout list at {offset:#x} declares {count} records '
            f'(limit {MAX_LAYOUT_RECORDS}, at least one)')
    cursor = offset + 4
    records = []
    for position in range(count):
        record_at = cursor
        index = _word(section, cursor, 'command layout index')
        cursor += 4
        visible = _word(section, cursor, 'command visible type')
        cursor += 4
        if visible > COMMAND_VISIBLE_MAX:
            raise _Reject(
                f'command layout record at {record_at:#x} declares visible type '
                f'{visible} (CommandVisibleType has 0..={COMMAND_VISIBLE_MAX})')
        action = _word(section, cursor, 'command action type')
        cursor += 4
        if action not in COMMAND_ACTIONS:
            raise _Reject(
                f'command layout record at {record_at:#x} declares action {action}, '
                'which CommandActionType does not name')
        layout = _word(section, cursor, 'command layout type')
        cursor += 4
        if layout != expected:
            raise _Reject(
                f'command layout record at {record_at:#x} carries layout type {layout}, '
                f"not the list's {expected}")
        if index != position:
            raise _Reject(
                f'command layout record at {record_at:#x} carries index {index}, '
                f'not the list position {position}')
        condition = _word(section, cursor, 'command condition word')
        cursor += 4
        if condition:
            cursor += 8
        name, cursor = _text_field(
            section, cursor, 'command layout name', MAX_TEXT_BYTES)
        records.append((record_at, name.rstrip('\0')))
    return records, cursor


def _locate_command_layouts(section, start, path, candidates):
    """The five `CommandLayoutType` lists the section carries.

    The native loader reaches them through the data-section class sequence
    (`0x45CE5A` onward), which the port does not decode; like the page list
    they are addressed by structure (`event.rs::locate_command_layouts`). A
    candidate must yield all five lists in order: non-empty, `layout` equal
    to the list's position, every action and visible type inside their
    vocabularies, every name a non-empty UTF-16 text, and the word after the
    fifth list names a following record (`1..=4096`).
    """
    unpack = struct.unpack_from
    size = len(section)
    for at in candidates:
        if at < start or (at - start) % 2:
            continue
        if unpack('<I', section, at)[0] > MAX_LAYOUT_RECORDS:
            continue
        try:
            lists = []
            cursor = at
            for expected in range(COMMAND_LAYOUT_TYPES):
                records, cursor = _decode_layout_list(section, cursor, expected, path)
                lists.append(records)
        except _Reject:
            continue
        if any(not records for records in lists):
            continue
        if cursor + 4 > size:
            continue
        following = unpack('<I', section, cursor)[0]
        if not 1 <= following <= 4096:
            continue
        return lists
    raise RuntimeError(
        f'srpgstudio no command layout table in the {size}-byte data section (the '
        f'scan starts at {start:#x}); the copy carries no five-list CommandLayoutType '
        f'run: {path}')


def _command_layout_units(lists, path):
    units = []
    for layout, records in enumerate(lists):
        for index, (record_at, name) in enumerate(records):
            unit = _text_unit(name, f'command layout name at {record_at:#x}', path)
            if _has_source_language(unit):
                units.append(
                    (f'srpgstudio:{CONTAINER_NAME}#cmd:{layout}:{index}', unit))
    return units


def store_census(game_root):
    """The container's plaintext store walk: records, JS units and PNG records."""
    path = Path(game_root) / CONTAINER_NAME
    if not path.is_file():
        raise RuntimeError(f'srpgstudio localization requires {path}')
    with open(path, 'rb') as handle:
        header = _read_header(handle, path)
        run = _read_run(handle, header, path)
    records = _walk_run(run, path)
    names = [record.name.lower() for record in records]
    return StoreCensus(
        records=len(records),
        js_units=sum(name.endswith('.js') for name in names),
        png_records=sum(name.endswith('.png') for name in names),
        run_start=header.run_start,
        run_end=header.payload_end)


def extract_units(game_root):
    """Return ``[(key, source)]`` for the five ``data.dts`` text surfaces.

    Read-only: ``data.dts`` and ``system.dat`` are opened for reading. Every
    surface is addressed by its own grammar and self-proof; any deviation fails
    by name with the file and the offset and no partial table is returned.
    """
    root = Path(game_root)
    path = root / CONTAINER_NAME
    if not path.is_file():
        raise RuntimeError(f'srpgstudio localization requires {path}')
    material = _read_system_material(root / SYSTEM_NAME)
    with open(path, 'rb') as handle:
        header = _read_header(handle, path)
        run = _read_run(handle, header, path)
        records = _walk_run(run, path)
        section = _read_data_section(handle, header, material, path)
    units = []
    units.extend(_js_units(run, records, path))
    candidates = _small_word_candidates(section.bytes)
    units.extend(_record_units(
        section.bytes, header.tag, section.cursor, path, candidates))
    units.extend(_project_units(_locate_project_block(
        section.bytes, section.cursor, header.tag, path, candidates), path))
    units.extend(_ui_units(
        _locate_project_ui(section.bytes, path, candidates), path))
    units.extend(_command_layout_units(
        _locate_command_layouts(section.bytes, section.cursor, path, candidates), path))
    return units

"""Bishop (BSXScript 3.3) text extraction: the ``data/bsxx.dat`` message table.

Bishop keeps every displayed line in one compiled script program, but the text
is not in the opcode stream: it sits in a message block at the end of the file,
indexed by a 4-byte offset table whose entries are UTF-16 code-unit starts
relative to the block. Extraction is a read-only parse of the header
descriptors plus that table and block. The opcode stream is walked only to
locate ``0x1D`` message sites as context (``message_site_offsets``); no record,
operand or VM semantics are decoded here.

Format evidence (read-only): ``openspec/changes/unsupported-engines/changes/
02-bishop-adapter/design.md`` §02.7 (byte-level inventory: offset table
@0x205AC0, 37,086 x 4 B; message block 0x229E40-EOF, 37,086 UTF-16LE strings)
and §02.10.6 (``BSXScript 3.3`` signature, header descriptors, instruction
lengths). Corpus census on a real install: 4,573,162 B file, 37,086 messages
filling exactly 1,152,213 code units, 37,000 ``0x1D`` sites, code block
[0x100, 0x169469) decoding to its declared end.

One surface is adapter-owned text, not the container's: the rewritten title
menu (02.10g/h, ``crates/crysirror-bishop/src/title_scene.rs``) draws its six
captions through the shared ``TextRun`` surface, and the runtime submits the
whole row text — ``"▶ "`` plus the caption on the selected row, two spaces on
every other row (``title_scene.rs`` ``MENU``/``CURSOR``/``NO_CURSOR``,
``redraw``:465-469). Those literals are emitted as ``bishop:#ui:<ordinal>``
rows, ordinal = menu position, so the 09.4 face map can target the title and
menu faces the runtime really submits. They are the adapter's own string
table, never passed off as script text.

Keys are ``bishop:bsxx.dat#msg:<index>`` with ``index`` the offset-table order,
so a table exported here lines up with the table a runtime override rebuild
must rewrite. Every failure is named and returns no partial table: a header
count that disagrees with the offset table, a string count that disagrees with
it, a block that runs past the file, and a final message without a NUL
terminator all raise instead of yielding the parseable prefix.
"""
import struct
from pathlib import Path

SCRIPT_NAME = Path('data') / 'bsxx.dat'
KEY_TEMPLATE = 'bishop:bsxx.dat#msg:{}'
ENCODING = 'utf-16le'

# The rewritten title menu's captions (``title_scene.rs`` ``MENU``), the
# selected-row cursor prefix and the unselected two-space prefix
# (``title_scene.rs`` ``CURSOR``/``NO_CURSOR``). The runtime submits
# ``<prefix><caption>`` as one ``TextRun`` text, so these exact strings are the
# #ui surface's sources.
TITLE_UI_KEY = 'bishop:#ui:{}'
TITLE_CURSOR = '▶ '
TITLE_NO_CURSOR = '  '
TITLE_CAPTIONS = ('开始', '读取', '设置', '博物馆', '开场', '退出')

# ``BSXScript 3.3`` signature: the 13 ASCII bytes plus three NUL bytes.
SIGNATURE = b'BSXScript 3.3\x00\x00\x00'
SIGNATURE_SIZE = 16

# Header fields (design §02.10.6): the code block pair, the message count, then
# fourteen (offset, size) descriptor pairs. The message offset table and the
# message block are the last two pairs. The block's declared size is not used:
# on the reference install it overruns the file end, and the block really runs
# to EOF.
CODE_OFFSET_FIELD = 0x2C
CODE_SIZE_FIELD = 0x30
MESSAGE_COUNT_FIELD = 0x34
DESCRIPTOR_BASE = 0x38
DESCRIPTOR_PAIRS = 14
MESSAGE_TABLE_PAIR = 12
MESSAGE_BLOCK_PAIR = 13
DESCRIPTOR_END = DESCRIPTOR_BASE + 8 * DESCRIPTOR_PAIRS

# Opcode encoding (design §02.10.6). Only lengths are used, and only to step
# over instruction boundaries looking for ``0x1D`` message sites.
MESSAGE_OPCODE = 0x1D
VARIABLE_LENGTH_OPCODE = 0x3E
FIXED_OPCODE_LENGTHS = {
    **{opcode: 1 for opcode in (0x00, 0x01, 0x02, 0x0A, 0x0B)},
    **{opcode: 5 for opcode in (
        0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x34, 0x36, 0x38)},
    **{opcode: 12 for opcode in (0x1A, 0x1B, 0x1C, 0x3D)},
    **{opcode: 13 for opcode in (0x33,)},
    **{opcode: 18 for opcode in (
        0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17,
        0x18, 0x19, 0x3A, 0x3B, 0x3C)},
    **{opcode: 1 for opcode in range(0x1E, 0x33)},
    **{opcode: 1 for opcode in (0x35, 0x37, 0x39)},
    **{opcode: 1 for opcode in range(0x3F, 0x42)},
}


def _u32(blob, offset):
    return struct.unpack_from('<I', blob, offset)[0]


def _read_script(game_root):
    path = Path(game_root) / SCRIPT_NAME
    if not path.is_file():
        raise RuntimeError(f'bishop localization requires {path}')
    return path.read_bytes()


def _descriptors(blob):
    if len(blob) < DESCRIPTOR_END:
        raise RuntimeError(
            f'bishop bsxx.dat header is truncated: {len(blob)} bytes, expected {DESCRIPTOR_END}')
    signature = bytes(blob[:SIGNATURE_SIZE])
    if signature != SIGNATURE:
        raise RuntimeError(f'bishop bsxx.dat signature {signature!r} is not BSXScript 3.3')
    return [
        (_u32(blob, DESCRIPTOR_BASE + 8 * pair), _u32(blob, DESCRIPTOR_BASE + 8 * pair + 4))
        for pair in range(DESCRIPTOR_PAIRS)
    ]


def _block_strings(blob, block_offset):
    """NUL-terminated messages of the block, with their code-unit starts."""
    end = len(blob)
    at = block_offset
    messages = []
    while at < end:
        start = at
        while at + 1 < end and blob[at:at + 2] != b'\x00\x00':
            at += 2
        if at + 1 >= end:
            raise RuntimeError(
                f'bishop bsxx.dat message block is truncated: message {len(messages)} at code '
                f'unit {(start - block_offset) // 2} has no NUL before the end of the file')
        try:
            text = bytes(blob[start:at]).decode(ENCODING)
        except UnicodeDecodeError as exc:
            raise RuntimeError(
                f'bishop message {len(messages)} is not valid {ENCODING}: {exc}') from exc
        messages.append(((start - block_offset) // 2, text))
        at += 2
    return messages


def ui_units():
    """The rewritten title menu's six row texts, keyed ``bishop:#ui:<ordinal>``.

    Ordinal is the ``title_scene.rs`` ``MENU`` position. The selected row (the
    boot state puts the cursor on 开始) carries the ``"▶ "`` prefix; every
    other row carries two spaces. The runtime replaces the whole row text, so
    these are the exact sources the title and menu faces stand on.
    """
    return [
        (TITLE_UI_KEY.format(index),
         (TITLE_CURSOR if index == 0 else TITLE_NO_CURSOR) + caption)
        for index, caption in enumerate(TITLE_CAPTIONS)
    ]


def extract_units(game_root):
    """Return ``[(key, source)]`` for the message table and the title menu.

    The ``#msg:`` rows come from ``data/bsxx.dat`` (read-only); the ``#ui:``
    rows are the adapter's own title captions (see the module doc), emitted
    after the pool so the container parse stays the first surface.
    """
    return _message_units(game_root) + ui_units()


def _message_units(game_root):
    """``[(key, source)]`` for every ``data/bsxx.dat`` message, by index."""
    blob = _read_script(game_root)
    descriptors = _descriptors(blob)
    table_offset, table_size = descriptors[MESSAGE_TABLE_PAIR]
    block_offset = descriptors[MESSAGE_BLOCK_PAIR][0]
    if table_size % 4:
        raise RuntimeError(
            f'bishop message offset table size {table_size} is not a multiple of 4 bytes')
    entries = table_size // 4
    declared = _u32(blob, MESSAGE_COUNT_FIELD)
    if declared != entries:
        raise RuntimeError(
            f'bishop header declares {declared} messages but the offset table holds {entries}')
    if (table_offset < DESCRIPTOR_END or table_offset + table_size > block_offset
            or block_offset >= len(blob)):
        raise RuntimeError(
            f'bishop message offset table {table_offset:#x}+{table_size} / block '
            f'{block_offset:#x} is out of bounds of {len(blob)} bytes')
    messages = _block_strings(blob, block_offset)
    if len(messages) != entries:
        raise RuntimeError(
            f'bishop bsxx.dat holds {len(messages)} message strings but the offset table '
            f'declares {entries} entries')
    units = []
    for index, (code_unit, text) in enumerate(messages):
        offset = _u32(blob, table_offset + 4 * index)
        if offset != code_unit:
            raise RuntimeError(
                f'bishop message offset table entry {index} is {offset} but message {index} '
                f'starts at code unit {code_unit}')
        units.append((KEY_TEMPLATE.format(index), text))
    return units


def message_site_offsets(blob):
    """File offsets of every ``0x1D`` message site in the opcode stream.

    Context only: the runtime override needs the message table, so this walk
    exists so a translator table can name the site that displays a message
    (09-localization design, ``context`` column) without this module claiming
    any operand or VM semantics. Instruction lengths are the documented
    encoding; nothing else is read.
    """
    code_offset = _u32(blob, CODE_OFFSET_FIELD)
    code_size = _u32(blob, CODE_SIZE_FIELD)
    end = code_offset + code_size
    if code_offset < DESCRIPTOR_END or end > len(blob):
        raise RuntimeError(
            f'bishop code block {code_offset:#x}+{code_size:#x} is out of bounds of '
            f'{len(blob)} bytes')
    sites = []
    at = code_offset
    while at < end:
        opcode = blob[at]
        if opcode == MESSAGE_OPCODE:
            sites.append(at)
            if at + 2 > len(blob):
                raise RuntimeError(f'bishop message site at {at:#x} is truncated')
            variant = blob[at + 1]
            step = 4 * variant + 6
            if variant > 1:
                if at + 14 > len(blob):
                    raise RuntimeError(f'bishop message site at {at:#x} is truncated')
                step += 4 * _u32(blob, at + 10)
        elif opcode == VARIABLE_LENGTH_OPCODE:
            if at + 5 > len(blob):
                raise RuntimeError(f'bishop opcode stream at {at:#x} is truncated')
            step = 5 + 4 * _u32(blob, at + 1)
        elif opcode in FIXED_OPCODE_LENGTHS:
            step = FIXED_OPCODE_LENGTHS[opcode]
        else:
            raise RuntimeError(
                f'bishop opcode stream holds an uncatalogued opcode {opcode:#04x} at {at:#x}')
        at += step
    if at != end:
        raise RuntimeError(
            f'bishop opcode stream ends at {at:#x}, not at the declared code end {end:#x}')
    return tuple(sites)

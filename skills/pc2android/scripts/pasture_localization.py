"""Pasture/CrySirror text pool: the UTF-16LE segments embedded in ``game.exe``.

Pasture keeps its display text inside the executable: NUL-terminated UTF-16LE
runs in ``.rdata`` plus the fan-patch ``.trstr``, and 24-byte scene records in
``.data`` that point at those runs (``changes/08-prison-adapter/design.md``
08.15/08.18a). This module rebuilds the pool read-only; nothing is written and
nothing is executed.

Every segment is keyed by its RVA because that is the id the native code
addresses the same segment with. A segment starts on a string boundary with
kana or an ideograph, continues over the pool's character repertoire, and is at
least two characters long. ``.data`` is not a pool section: decoded as text it
yields 839 pseudo-segments of pointer and constant tables.

The pool belongs to one title archive. ``game.exe`` is hashed before anything
is decoded and an unknown digest fails by name: the segment census and every
RVA-derived key are that build's, so another build needs its own archive entry
instead of being scanned as if it were this one.

Scene records are context, not units. A record's text pointer resolves to a pool
segment that the pool scan already yielded, so emitting ``#rec:`` rows would
re-read the same source twice; the table is deduplicated by source anyway. The
records are read to prove their text/name pointers resolve — a record pointing
outside the pool fails by name instead of being skipped, and the whole table is
abandoned rather than returned partially. The ``voice`` field (+0x0C) belongs to
the runtime audio path and has no localization consumer, so it is not read.
"""
import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

EXE_NAME = 'game.exe'

# Sections that carry pool segments. ``.data`` is excluded on purpose: its
# pointer and constant tables decode as hundreds of text pseudo-hits.
POOL_SECTIONS = ('.rdata', '.trstr')

# Implemented title archives: archive id -> SHA-256 of its ``game.exe``. The
# digest is a title selector, not an engine detector; a second title is added
# here only together with its own census.
TITLE_ARCHIVES = {
    'prison-i386-2026-06':
        '9c5f86d6448d4767ce56bd10c10f85fc30f4ca23be909268f28445fb4bd5da67',
}

# Page bases the port dispatches by (08.18b ``PageScheduler`` rows). Records are
# read as context only; a kind outside the decoded steps fails by name instead
# of being guessed at.
SCENE_PAGES = (0x88A78, 0x88AD8, 0x88EC8)
RECORD_STRIDE = 0x18
PAGE_RECORD_LIMIT = 64
PAGE_BOUNDARY_KIND = 0x16
TEXT_LINE_KIND = 0
NAME_KIND = 1
RECORD_TEXT_FIELD = 0x14
RECORD_NAME_FIELD = 0x10

# The character repertoire a segment may contain (``text.rs::is_text_unit``).
_KANA = range(0x3041, 0x3100)
_PUNCTUATION = range(0x3000, 0x3040)
_FULLWIDTH = range(0xFF01, 0xFF61)
_ASCII = range(0x20, 0x7F)
_SYMBOLS = frozenset((
    0x2015, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026, 0x25CB, 0x25CF, 0x00D7,
    0x2500, 0x2501,
))


@dataclass(frozen=True)
class _Section:
    name: str
    virtual_address: int
    raw_offset: int
    raw_size: int


def _is_kana(unit):
    return unit in _KANA


def _is_ideograph(unit):
    return (0x4E00 <= unit <= 0x9FFF or 0x3400 <= unit <= 0x4DBF
            or 0x3005 <= unit <= 0x3007)


def _is_text_unit(unit):
    return (_is_kana(unit) or _is_ideograph(unit) or unit in _PUNCTUATION
            or unit in _FULLWIDTH or unit in _ASCII or unit in _SYMBOLS)


def exe_sha256(exe_bytes):
    """Lowercase hex SHA-256 of ``exe_bytes``."""
    return hashlib.sha256(exe_bytes).hexdigest()


def implemented_archives():
    """Every implemented title archive with its digest, for refusals."""
    return ', '.join(f'{title} = {digest}' for title, digest in TITLE_ARCHIVES.items())


def title_archive(digest):
    """The title archive ``digest`` selects; an unknown build fails by name.

    The RVA-derived keys and the segment census belong to one archive, so a
    build outside ``TITLE_ARCHIVES`` must be added as its own archive instead
    of being scanned under the implemented one.
    """
    for title, sha in TITLE_ARCHIVES.items():
        if sha.lower() == digest.lower():
            return title
    raise RuntimeError(
        f'unsupported Pasture title archive: game.exe SHA-256 {digest} matches no '
        f'implemented archive ({implemented_archives()}); the segment census and every '
        'RVA-derived key belong to one archive, so another build needs its own')


class _PeImage:
    """The PE32 section table the pool and the record stream are read through."""

    def __init__(self, image_base, sections):
        self.image_base = image_base
        self.sections = sections

    @classmethod
    def parse(cls, exe_bytes, path):
        if len(exe_bytes) < 0x40:
            raise RuntimeError(
                f'pasture game.exe is not a PE image: DOS header truncated: {path}')
        if exe_bytes[:2] != b'MZ':
            raise RuntimeError(
                f'pasture game.exe is not a PE image: missing MZ signature: {path}')
        pe_offset = struct.unpack_from('<I', exe_bytes, 0x3C)[0]
        if pe_offset + 24 > len(exe_bytes):
            raise RuntimeError(
                f'pasture game.exe is not a PE image: COFF header truncated: {path}')
        if exe_bytes[pe_offset:pe_offset + 4] != b'PE\0\0':
            raise RuntimeError(
                f'pasture game.exe is not a PE image: missing PE signature: {path}')
        section_count, = struct.unpack_from('<H', exe_bytes, pe_offset + 6)
        optional_size, = struct.unpack_from('<H', exe_bytes, pe_offset + 20)
        optional_offset = pe_offset + 24
        if optional_size < 32 or optional_offset + optional_size > len(exe_bytes):
            raise RuntimeError(
                f'pasture game.exe is not a PE image: optional header truncated: {path}')
        magic, = struct.unpack_from('<H', exe_bytes, optional_offset)
        if magic != 0x10B:
            raise RuntimeError(
                f'pasture game.exe has unsupported PE optional header magic {magic:#06x} '
                f'(PE32 expected): {path}')
        image_base, = struct.unpack_from('<I', exe_bytes, optional_offset + 28)

        sections = []
        table_offset = optional_offset + optional_size
        for index in range(section_count):
            header_offset = table_offset + index * 40
            if header_offset + 40 > len(exe_bytes):
                raise RuntimeError(
                    f'pasture game.exe is not a PE image: section table truncated: {path}')
            name = exe_bytes[header_offset:header_offset + 8].split(b'\0', 1)[0]
            name = name.decode('latin-1')
            _, virtual_address, raw_size, raw_offset = struct.unpack_from(
                '<IIII', exe_bytes, header_offset + 8)
            if raw_size == 0:
                continue
            raw_end = raw_offset + raw_size
            if raw_end > len(exe_bytes):
                raise RuntimeError(
                    f'pasture game.exe section {name} raw range {raw_offset:#x}..{raw_end:#x} '
                    f'exceeds game.exe size {len(exe_bytes):#x}: {path}')
            sections.append(_Section(name, virtual_address, raw_offset, raw_size))
        return cls(image_base, sections)

    def section_data(self, exe_bytes, name, path):
        """``(base_rva, bytes)`` of the section ``name``."""
        for section in self.sections:
            if section.name == name:
                start = section.raw_offset
                return (section.virtual_address,
                        exe_bytes[start:start + section.raw_size])
        raise RuntimeError(
            f'pasture game.exe has no {name} section: not a Pasture native image: {path}')

    def read_u32(self, exe_bytes, rva):
        """The little-endian dword at ``rva``; ``None`` outside the section data."""
        for section in self.sections:
            if rva < section.virtual_address:
                continue
            offset = rva - section.virtual_address
            if offset + 4 > section.raw_size:
                continue
            return struct.unpack_from('<I', exe_bytes, section.raw_offset + offset)[0]
        return None

    def text_run(self, exe_bytes, rva, path):
        """The NUL-terminated text run starting at ``rva``, or a named failure."""
        for section in self.sections:
            if not (section.virtual_address <= rva < section.virtual_address + section.raw_size):
                continue
            end = section.raw_offset + section.raw_size
            cursor = section.raw_offset + rva - section.virtual_address
            units = []
            while cursor + 2 <= end:
                unit, = struct.unpack_from('<H', exe_bytes, cursor)
                if unit == 0:
                    break
                if not _is_text_unit(unit):
                    raise RuntimeError(
                        f'pasture text run {rva:#010x} carries non-text unit {unit:#06x}: {path}')
                units.append(chr(unit))
                cursor += 2
            else:
                raise RuntimeError(
                    f'pasture text run {rva:#010x} is not NUL-terminated: {path}')
            if not units:
                raise RuntimeError(f'pasture text run {rva:#010x} is empty: {path}')
            return ''.join(units)
        raise RuntimeError(
            f'pasture text run {rva:#010x} is outside the .rdata/.trstr sections: {path}')


def _unit(data, offset):
    return struct.unpack_from('<H', data, offset)[0]


def _scan_section(base_rva, data, out):
    """Append ``(rva, text)`` for every segment of one pool section."""
    size = len(data)
    cursor = 0
    while cursor + 2 <= size:
        unit = _unit(data, cursor)
        # A candidate starts on a fresh string boundary and opens with kana or
        # an ideograph: ASCII-only literals belong to the separate literal
        # census, not the pool.
        opens_string = cursor == 0 or (data[cursor - 1] == 0 and data[cursor - 2] == 0)
        if not (opens_string and unit != 0 and (_is_kana(unit) or _is_ideograph(unit))):
            cursor += 2
            continue
        units = []
        end = cursor
        rejected = False
        while end + 2 <= size:
            current = _unit(data, end)
            if current == 0:
                break
            if not _is_text_unit(current):
                rejected = True
                break
            units.append(chr(current))
            end += 2
        terminated = end + 2 <= size and _unit(data, end) == 0
        if not rejected and terminated and len(units) >= 2:
            out.append((base_rva + cursor, ''.join(units)))
            cursor = end + 2
        else:
            cursor += 2


def _require_record_context(image, exe_bytes, pool_ids, path):
    """Walk the dispatched pages and prove their pointers resolve.

    The mapping is context only: each text pointer lands on a pool segment the
    pool scan already produced, and each name pointer must be a text run in the
    same sections (a one-character name is below the pool's two-character
    threshold, so it is read from the pointer instead of looked up as a key).
    """
    for page in SCENE_PAGES:
        for index in range(PAGE_RECORD_LIMIT):
            record = page + index * RECORD_STRIDE
            kind = image.read_u32(exe_bytes, record)
            if kind is None:
                raise RuntimeError(
                    f'pasture scene record {record:#010x} is outside the PE section data: {path}')
            if kind == PAGE_BOUNDARY_KIND:
                break
            if kind == TEXT_LINE_KIND:
                text_va = image.read_u32(exe_bytes, record + RECORD_TEXT_FIELD)
                if text_va is None:
                    raise RuntimeError(
                        f'pasture scene record {record:#010x} has no text pointer: {path}')
                if text_va - image.image_base not in pool_ids:
                    raise RuntimeError(
                        f'pasture scene record {record:#010x} text pointer {text_va:#010x} is '
                        f'not a pool segment: {path}')
            elif kind == NAME_KIND:
                name_va = image.read_u32(exe_bytes, record + RECORD_NAME_FIELD)
                if name_va is None:
                    raise RuntimeError(
                        f'pasture scene record {record:#010x} has no name pointer: {path}')
                image.text_run(exe_bytes, name_va - image.image_base, path)
            else:
                raise RuntimeError(
                    f'pasture scene page {page:#010x} record {record:#010x} kind {kind:#x} is '
                    f'not a decoded step: {path}')
        else:
            raise RuntimeError(
                f'pasture scene page {page:#010x} has no {PAGE_BOUNDARY_KIND:#x} page boundary '
                f'within {PAGE_RECORD_LIMIT} records: {path}')


def extract_units(game_root):
    """Return ``[(key, source)]`` for the pool, ascending by segment RVA.

    Read-only: ``game.exe`` is opened for reading. The digest must select an
    implemented title archive; any deviation in the pool or in the record
    pointers fails by name without returning a partial table.
    """
    root = Path(game_root)
    path = root / EXE_NAME
    if not path.is_file():
        raise RuntimeError(f'pasture localization requires {path}')
    exe_bytes = path.read_bytes()
    digest = exe_sha256(exe_bytes)
    # Title archive gate: the segment census and every RVA-derived key are one
    # build's, so a digest outside the implemented archives fails here.
    title_archive(digest)

    image = _PeImage.parse(exe_bytes, path)
    segments = []
    for section in POOL_SECTIONS:
        base_rva, data = image.section_data(exe_bytes, section, path)
        _scan_section(base_rva, data, segments)
    segments.sort()
    _require_record_context(image, exe_bytes, {rva for rva, _ in segments}, path)

    prefix = f'pasture:{digest[:12]}'
    return [(f'{prefix}#seg:{rva:x}', text) for rva, text in segments]

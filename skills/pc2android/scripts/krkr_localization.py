"""Prepare KiriKiri localization as an ordinary XP3 override archive.

The adapter reads the original ``*.xp3`` archives, replaces catalog lines inside
``.ks`` scripts and writes one extra archive named ``<game>-loc.xp3``. The
archive is a valid XP3 the CrySirror reader parses, and the original archives
stay byte-identical; no engine-side translation hook or runtime JSON is
involved. Shadow-mounting the override (a ``KrkrPatch.json`` ``patchArchives``
entry emitted by the launcher) is not wired yet.

Archive layout follows the KiriKiri XP3 container as read by CrySirror's
``crysirror-formats-arc::Xp3``: header (magic, index offset, version), an index
chain (plain or zlib), ``File`` records with ``info``/``segm``/``adlr`` chunks.
The override writer emits the plain subset (version 1, uncompressed segments).
Unknown index records, compressed segments and ciphered ``.ks`` streams are
rejected with ``Xp3Error`` instead of being guessed at.
"""
import hashlib
import struct
import zlib
from pathlib import Path

from localization import LocalizationCatalog
from localization_core import validate_report

XP3_MAGIC = b'XP3\r\n \n\x1a\x8bg\x01'
HEADER_SIZE = len(XP3_MAGIC) + 8 + 4
OVERRIDE_SUFFIX = '-loc.xp3'
SCRIPT_SUFFIXES = ('.ks',)
TRANSLATION_ENCODING = 'utf-8-bom'
UTF16LE_BOM = b'\xff\xfe'
UTF8_BOM = b'\xef\xbb\xbf'
ENCODING_UTF16LE = 'utf16le'
ENCODING_UTF8 = 'utf8'
ENCODING_CP932 = 'cp932'
MAX_INDEX_BYTES = 64 * 1024 * 1024
MAX_SCRIPT_BYTES = 16 * 1024 * 1024
SEGMENT_SIZE = 28


class Xp3Error(RuntimeError):
    """Raised when an archive does not follow the supported XP3 subset."""


def _u16(data, offset):
    if offset + 2 > len(data):
        raise Xp3Error('XP3 chunk is truncated')
    return struct.unpack_from('<H', data, offset)[0]


def _u32(data, offset):
    if offset + 4 > len(data):
        raise Xp3Error('XP3 chunk is truncated')
    return struct.unpack_from('<I', data, offset)[0]


def _u64(data, offset):
    if offset + 8 > len(data):
        raise Xp3Error('XP3 chunk is truncated')
    return struct.unpack_from('<Q', data, offset)[0]


def _utf16(data, offset, chars):
    end = offset + chars * 2
    if end > len(data):
        raise Xp3Error('XP3 file name is truncated')
    return data[offset:end].decode('utf-16-le')


def _index_offset(data):
    if not data.startswith(XP3_MAGIC):
        raise Xp3Error('KiriKiri XP3 magic mismatch')
    first = _u64(data, len(XP3_MAGIC))
    if _u32(data, HEADER_SIZE - 4) == 1:
        extra = first
        if extra + 17 > len(data):
            raise Xp3Error('XP3 version 2 header is truncated')
        return _u64(data, extra + 9)
    return first


def _read_index(data, at):
    table = bytearray()
    visited = set()
    while True:
        if at in visited or len(visited) >= 1024:
            raise Xp3Error('XP3 index chain is cyclic')
        visited.add(at)
        if at >= len(data):
            raise Xp3Error('XP3 index offset is beyond the archive')
        flag = data[at]
        method = flag & 0x7F
        if method > 1:
            raise Xp3Error(f'unsupported XP3 index method {flag:#x}')
        sizes = 16 if method == 1 else 8
        packed = _u64(data, at + 1)
        decoded = _u64(data, at + 9) if method == 1 else packed
        body_at = at + 1 + sizes
        if body_at + packed > len(data):
            raise Xp3Error('XP3 index chunk is truncated')
        if decoded > MAX_INDEX_BYTES:
            raise Xp3Error('XP3 index exceeds the byte limit')
        chunk = data[body_at:body_at + packed]
        table.extend(zlib.decompress(chunk) if method == 1 else chunk)
        if len(table) > MAX_INDEX_BYTES:
            raise Xp3Error('XP3 index exceeds the byte limit')
        if not flag & 0x80:
            return bytes(table)
        at = body_at + packed
        if at + 8 > len(data):
            raise Xp3Error('XP3 index continuation is truncated')
        at = _u64(data, at)


def _file_chunks(body):
    chunks = {}
    at = 0
    while at < len(body):
        if at + 12 > len(body):
            raise Xp3Error('XP3 file record is truncated')
        tag = body[at:at + 4]
        size = _u64(body, at + 4)
        start = at + 12
        if start + size > len(body):
            raise Xp3Error('XP3 file chunk is truncated')
        if tag in chunks:
            raise Xp3Error(f'duplicate XP3 file chunk {tag!r}')
        chunks[tag] = body[start:start + size]
        at = start + size
    return chunks


def _parse_file(body, data):
    chunks = _file_chunks(body)
    info = chunks.get(b'info')
    segments = chunks.get(b'segm')
    adler = chunks.get(b'adlr')
    if info is None or segments is None:
        raise Xp3Error('XP3 file record is missing info/segm chunks')
    if adler is None:
        raise Xp3Error('XP3 file record is missing the adlr chunk')
    flags = _u32(info, 0)
    if flags & 0x7FFFFFFF:
        raise Xp3Error(f'unsupported XP3 info flags {flags:#x}')
    if len(info) < 22:
        raise Xp3Error('XP3 info chunk is truncated')
    chars = _u16(info, 20)
    if chars > 8192:
        raise Xp3Error('XP3 file name exceeds the length limit')
    name = _utf16(info, 22, chars)
    if len(segments) % SEGMENT_SIZE:
        raise Xp3Error('XP3 segment chunk has an invalid size')
    parts = []
    for offset in range(0, len(segments), SEGMENT_SIZE):
        segment_flags = _u32(segments, offset)
        if segment_flags & ~7:
            raise Xp3Error(f'unsupported XP3 segment flags {segment_flags:#x}')
        if segment_flags & 7:
            raise Xp3Error('compressed XP3 segments are not supported yet')
        start = _u64(segments, offset + 4)
        size = _u64(segments, offset + 12)
        stored = _u64(segments, offset + 20)
        if stored != size:
            raise Xp3Error('plain XP3 segment size mismatch')
        if start + stored > len(data):
            raise Xp3Error('XP3 segment points beyond the archive')
        parts.append(data[start:start + stored])
    return name, _u32(adler, 0), b''.join(parts)


def read_archive(path):
    """Return ``{entry name: payload bytes}`` for one XP3 archive."""
    path = Path(path)
    try:
        data = path.read_bytes()
    except OSError as error:
        raise Xp3Error(f'KiriKiri archive is unreadable: {path.name}') from error
    at = _index_offset(data)
    table = _read_index(data, at)
    names = {}
    entries = {}
    position = 0
    while position < len(table):
        if position + 12 > len(table):
            raise Xp3Error('XP3 index record is truncated')
        tag = table[position:position + 4]
        size = _u64(table, position + 4)
        start = position + 12
        if start + size > len(table):
            raise Xp3Error('XP3 index record is truncated')
        body = table[start:start + size]
        position = start + size
        if tag == b'File':
            name, adler, payload = _parse_file(body, data)
            name = names.get(adler, name)
            if name in entries:
                raise Xp3Error(f'duplicate XP3 entry {name!r}')
            entries[name] = payload
        elif tag in (b'hnfn', b'eliF'):
            if len(body) < 6:
                raise Xp3Error('XP3 name record is truncated')
            names[_u32(body, 0)] = _utf16(body, 6, _u16(body, 4))
        else:
            raise Xp3Error(f'unsupported XP3 index record {tag!r}')
    return entries


def _looks_utf16le(data):
    """True for BOM-less UTF-16LE: its ASCII half leaves zero high bytes."""
    if len(data) < 4 or len(data) % 2:
        return False
    zeros = data[1::2].count(0)
    return zeros >= max(2, len(data) // 8)


def _decode_utf16le(raw):
    if len(raw) % 2:
        raise Xp3Error('KiriKiri UTF-16LE script has an odd byte length')
    return raw.decode('utf-16-le')


def _decode_script(data):
    """Return ``(text, encoding, bom)`` for one ``.ks`` payload.

    The buckets follow CrySirror ``decode_auto``: UTF-16LE first (BOM, or the
    zero-byte shape BOM-less UTF-16LE leaves), then UTF-8 (BOM or plain), and
    cp932 for everything else. The BOM state travels with the text so a
    rewrite can keep it.
    """
    if data.startswith(b'\xfe\xfe'):
        raise Xp3Error('ciphered or compressed KiriKiri scripts are not supported yet')
    if data.startswith(b'\xfe\xff'):
        raise Xp3Error('KiriKiri UTF-16BE scripts are not supported')
    if data.startswith(UTF16LE_BOM):
        return _decode_utf16le(data[len(UTF16LE_BOM):]), ENCODING_UTF16LE, True
    if data.startswith(UTF8_BOM):
        return data[len(UTF8_BOM):].decode('utf-8'), ENCODING_UTF8, True
    if _looks_utf16le(data):
        return _decode_utf16le(data), ENCODING_UTF16LE, False
    try:
        return data.decode('utf-8'), ENCODING_UTF8, False
    except UnicodeDecodeError:
        pass
    try:
        return data.decode('cp932'), ENCODING_CP932, False
    except UnicodeDecodeError as error:
        raise Xp3Error('KiriKiri script is neither UTF-8 nor cp932') from error


def decode_script(data):
    """Decode one ``.ks`` payload to text."""
    return _decode_script(data)[0]


def _encode_script(text, encoding, bom):
    """Encode one rewritten script in its own family, keeping the BOM state."""
    if encoding == ENCODING_UTF16LE:
        return (UTF16LE_BOM if bom else b'') + text.encode('utf-16-le')
    if encoding == ENCODING_UTF8:
        return (UTF8_BOM if bom else b'') + text.encode('utf-8')
    # cp932 cannot carry the translation, so a rewritten cp932 script is fully
    # translated and UTF-8 BOM is lossless for it.
    return UTF8_BOM + text.encode('utf-8')


def _is_text_unit(raw):
    """A text unit is a line whose bytes a re-encoding could change."""
    return any(ord(char) > 0x7F for char in raw)


def _script_archives(game_root):
    game_root = Path(game_root)
    packs = sorted(
        path for path in game_root.glob('*.xp3')
        if path.is_file() and not path.name.endswith(OVERRIDE_SUFFIX)
    )
    if not packs:
        raise Xp3Error('KiriKiri localization requires *.xp3 archives in the game root')
    return packs


def extract_scripts(game_root, executable=None):
    """Return ``{entry name: script bytes}`` for every ``.ks`` entry.

    ``executable`` is accepted for dispatch parity; archives bound inside an
    executable are not scanned yet.
    """
    scripts = {}
    for pack in _script_archives(game_root):
        try:
            entries = read_archive(pack)
        except Xp3Error as error:
            raise Xp3Error(f'{pack.name}: {error}') from error
        for name, payload in entries.items():
            if not name.lower().endswith(SCRIPT_SUFFIXES):
                continue
            if len(payload) > MAX_SCRIPT_BYTES:
                raise Xp3Error(f'KiriKiri script exceeds the byte limit: {name}')
            scripts[name] = payload
    if not scripts:
        raise Xp3Error('KiriKiri localization found no .ks scripts in the archives')
    return scripts


def apply_catalog(scripts, catalog: LocalizationCatalog):
    """Replace whole script lines that exactly match a catalog source.

    A text unit is one script line that carries non-ASCII text: only such a
    line's bytes can change when a script is re-encoded, so only such a line is
    held to the byte-fidelity contract (C6) and only such a line is counted in
    ``unmatched``.

    A rewritten script keeps its own encoding family and BOM state (UTF-8 stays
    UTF-8, UTF-16LE stays UTF-16LE), which is what lets every unmatched unit
    keep its exact bytes. cp932 cannot carry the UTF-8 translation, so a cp932
    script is rewritten only when all of its text units are translated;
    otherwise the whole script is skipped and every one of its units counts as
    ``unmatched`` instead of being re-encoded. ``unmatched`` is that unit count,
    including the units of skipped scripts -- not a catalog-row count.
    """
    if catalog.adapter != 'krkr':
        raise RuntimeError(f'KiriKiri localization received a {catalog.adapter} catalog')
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
    matched = set()
    changed = {}
    unmatched_units = 0
    for name in sorted(scripts):
        text, encoding, bom = _decode_script(scripts[name])
        lines = text.splitlines(keepends=True)
        units = [raw for raw in lines if _is_text_unit(raw)]
        output = []
        modified = False
        for raw in lines:
            body = raw.rstrip('\r\n')
            ending = raw[len(body):]
            if body in usable:
                matched.add(body)
                body = usable[body]
                modified = True
            output.append(body + ending)
        file_unmatched = sum(
            1 for raw in units if raw.rstrip('\r\n') not in usable)
        if not modified:
            unmatched_units += len(units)
            continue
        if encoding == ENCODING_CP932 and file_unmatched:
            # Re-encoding the whole file would transcode the untranslated
            # units: skip it whole, the base archive keeps serving it.
            unmatched_units += len(units)
            continue
        changed[name] = _encode_script(''.join(output), encoding, bom)
        unmatched_units += file_unmatched
    return changed, {
        'scripts': len(scripts),
        'matched_sources': len(matched),
        'multiline_sources': multiline,
        'unmatched_units': unmatched_units,
    }


def _build_xp3(entries):
    data = bytearray()
    records = []
    for name, payload in entries:
        offset = HEADER_SIZE + len(data)
        data.extend(payload)
        info = struct.pack('<IQQH', 0, len(payload), len(payload), len(name))
        info += name.encode('utf-16-le')
        segment = struct.pack('<IQQQ', 0, offset, len(payload), len(payload))
        adler = struct.pack('<I', zlib.adler32(payload) & 0xFFFFFFFF)
        body = b''.join((
            b'info', struct.pack('<Q', len(info)), info,
            b'segm', struct.pack('<Q', len(segment)), segment,
            b'adlr', struct.pack('<Q', len(adler)), adler,
        ))
        records.append(b'File' + struct.pack('<Q', len(body)) + body)
    table = b''.join(records)
    index_offset = HEADER_SIZE + len(data)
    index = b'\x00' + struct.pack('<Q', len(table)) + table
    return XP3_MAGIC + struct.pack('<QI', index_offset, 0) + bytes(data) + index


def override_pack_path(game_root):
    game_root = Path(game_root)
    return game_root / f'{game_root.name}{OVERRIDE_SUFFIX}'


def build_override_pack(entries, game_root):
    """Write ``<game>-loc.xp3`` from ``(name, payload)`` pairs and return it."""
    entries = list(entries)
    if not entries:
        raise ValueError('KiriKiri override pack requires at least one entry')
    target = override_pack_path(game_root)
    target.write_bytes(_build_xp3(entries))
    return target


def _verify_override_pack(path, entries):
    available = read_archive(path)
    if len(available) != len(entries):
        raise Xp3Error('KiriKiri override pack lost entries on write')
    for name, payload in entries:
        if available.get(name) != payload:
            raise Xp3Error(f'KiriKiri override pack payload changed on write: {name}')


def _snapshot(game_root, skip):
    snapshot = {}
    for path in Path(game_root).rglob('*'):
        if not path.is_file():
            continue
        relative = path.relative_to(game_root).as_posix()
        if relative in skip:
            continue
        snapshot[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return snapshot


def localize_krkr_game(game_root, catalog: LocalizationCatalog, executable=None):
    """Write the localization override pack for one KiriKiri game root.

    Report keys are frozen (design D6). ``unmatched`` counts the text units
    that were not rewritten, including every unit of a skipped script; it is
    not a catalog-row count. ``encoding`` names the UTF-8 BOM channel a cp932
    script is promoted to; scripts that already ship UTF-8 or UTF-16LE keep
    their own encoding family.
    """
    if catalog.adapter != 'krkr':
        raise RuntimeError(f'KiriKiri localization received a {catalog.adapter} catalog')
    game_root = Path(game_root)
    pack = override_pack_path(game_root)
    skip = {pack.relative_to(game_root).as_posix()}
    before = _snapshot(game_root, skip)
    scripts = extract_scripts(game_root, executable)
    changed, stats = apply_catalog(scripts, catalog)
    if stats['matched_sources'] == 0:
        raise RuntimeError(
            'KiriKiri localization matched no catalog text in the game scripts; '
            'check that the translation workbook belongs to this game'
        )
    if not changed:
        raise RuntimeError('KiriKiri localization produced no translated scripts')
    ordered = sorted(changed.items())
    pack_path = build_override_pack(ordered, game_root)
    _verify_override_pack(pack_path, ordered)
    if _snapshot(game_root, skip) != before:
        raise RuntimeError('KiriKiri localization modified the original game files')
    report = {
        'engine': 'krkr',
        'scripts_total': stats['scripts'],
        'matched': stats['matched_sources'],
        'multiline': stats['multiline_sources'],
        'unmatched': stats['unmatched_units'],
        'override_path': str(pack_path),
        'original_unchanged': True,
        'encoding': TRANSLATION_ENCODING,
    }
    validate_report(report)
    return report

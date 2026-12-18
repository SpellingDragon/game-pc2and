"""Prepare Malie localization as an ordinary `<game>-loc.pack` override.

The runtime reads script sources from the game's LIBP archives and compiles the
`.ms` channel as UTF-8 (crysirror-malie `compiler/source.rs`, 693580), so the
adapter rewrites only UTF-8 `.ms` text runs and ships them in a new LIBP
archive. Original archives are never modified and the engine has no hooks. The
generated pack is an ordinary LIBP archive the CrySirror reader parses; mounting
it as a shadow override is a launcher-side step that is not wired yet.
"""
import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

from localization import LocalizationCatalog

PACK_SIGNATURE = b'LIBP'
PACK_HEADER_SIZE = 16
DIRECTORY_RECORD_SIZE = 32
DIRECTORY_NAME_BYTES = 20
FILE_FLAG = 0x10000
DIRECTORY_FLAG_MASK = 0x30000
OFFSET_UNIT = 1024
DATA_ALIGNMENT = 4096
MAX_PACK_ENTRIES = 200_000
MAX_ENTRY_SIZE = 512 * 1024 * 1024
MAX_DIRECTORY_DEPTH = 256
SCRIPT_SUFFIX = '.ms'
OVERRIDE_SUFFIX = '-loc.pack'
NAME_ENCODING = 'cp932'
REPORT_ENCODING = 'utf-8'
PACK_PREFIX = 'data'
PACK_SUFFIX = '.dat'


@dataclass(frozen=True)
class PackEntry:
    name: str
    offset: int
    size: int


def _align(value, alignment):
    return (value + alignment - 1) & ~(alignment - 1)


def _entry_name(raw):
    end = raw.find(b'\0')
    raw = raw if end < 0 else raw[:end]
    try:
        return raw.decode(NAME_ENCODING)
    except UnicodeDecodeError as error:
        raise RuntimeError('Malie pack entry name is not CP932') from error


def _encode_name(name):
    if '\0' in name or '/' in name or '\\' in name:
        raise ValueError(f'Malie pack entry name contains a path separator: {name!r}')
    try:
        raw = name.encode(NAME_ENCODING)
    except UnicodeEncodeError as error:
        raise ValueError(f'Malie pack entry name is not CP932: {name!r}') from error
    if len(raw) > DIRECTORY_NAME_BYTES:
        raise ValueError(f'Malie pack entry name exceeds {DIRECTORY_NAME_BYTES} bytes: {name!r}')
    return raw


def _join_path(root, name):
    name = name.replace('\\', '/')
    if name.startswith('/') or ':' in name or '\0' in name:
        raise RuntimeError(f'Invalid Malie archive path: {name!r}')
    if not name:
        return root
    parts = name.split('/')
    if any(part in ('', '.', '..') for part in parts):
        raise RuntimeError(f'Invalid Malie archive path: {name!r}')
    return f'{root}/{name}' if root else name


def _read_pack(path):
    path = Path(path)
    size = path.stat().st_size
    with path.open('rb') as stream:
        header = stream.read(PACK_HEADER_SIZE)
        if len(header) != PACK_HEADER_SIZE or header[:4] != PACK_SIGNATURE:
            raise RuntimeError(f'Malie pack is encrypted or not a LIBP archive: {path.name}')
        count, units = struct.unpack_from('<II', header, 4)
        if not 0 < count <= MAX_PACK_ENTRIES or units > MAX_PACK_ENTRIES:
            raise RuntimeError(f'Malie pack index budget violated: {path.name}')
        table_bytes = count * DIRECTORY_RECORD_SIZE + units * 4
        if PACK_HEADER_SIZE + table_bytes > size:
            raise RuntimeError(f'Malie pack index is truncated: {path.name}')
        table = stream.read(table_bytes)
    if len(table) != table_bytes:
        raise RuntimeError(f'Malie pack index is truncated: {path.name}')
    base = _align(PACK_HEADER_SIZE + table_bytes, DATA_ALIGNMENT)
    offsets = struct.unpack_from(f'<{units}I', table, count * DIRECTORY_RECORD_SIZE)
    records = [table[index * DIRECTORY_RECORD_SIZE:(index + 1) * DIRECTORY_RECORD_SIZE] for index in range(count)]
    entries = []
    names = set()
    directories = set()
    stack = [(0, '', 0)]
    while stack:
        index, root, depth = stack.pop()
        if index >= count or index in directories or depth > MAX_DIRECTORY_DEPTH:
            raise RuntimeError(f'Malie pack directory table is cyclic or too deep: {path.name}')
        directories.add(index)
        record = records[index]
        name = _entry_name(record[:DIRECTORY_NAME_BYTES])
        flags, offset, length = struct.unpack_from('<III', record, DIRECTORY_NAME_BYTES)
        current = _join_path(root, name)
        if flags & DIRECTORY_FLAG_MASK:
            if offset >= units or length > MAX_ENTRY_SIZE:
                raise RuntimeError(f'Malie pack entry table is invalid: {path.name}')
            position = base + offsets[offset] * OFFSET_UNIT
            if position + length > size or not current or current in names:
                raise RuntimeError(f'Malie pack entry is outside the archive: {current or path.name}')
            names.add(current)
            entries.append(PackEntry(current, position, length))
            continue
        if offset <= index or offset + length > count:
            raise RuntimeError(f'Malie pack directory range is invalid: {path.name}')
        children = [(child, current, depth + 1) for child in range(offset, offset + length)]
        stack.extend(reversed(children))
    return entries


def _read_entry(path, entry):
    with Path(path).open('rb') as stream:
        stream.seek(entry.offset)
        data = stream.read(entry.size)
    if len(data) != entry.size:
        raise RuntimeError(f'Malie pack entry is truncated: {entry.name}')
    return data


def _game_packs(game_root, override):
    packs = []
    for path in sorted(Path(game_root).iterdir()):
        name = path.name.lower()
        if not path.is_file() or path == override:
            continue
        if name.startswith(PACK_PREFIX) and name.endswith(PACK_SUFFIX):
            packs.append(path)
    if not packs:
        raise RuntimeError(f'Malie localization requires {PACK_PREFIX}*{PACK_SUFFIX} archives in the game root')
    return packs


def _decode_script(name, data):
    if data.startswith(b'\xff\xfe') or data.startswith(b'\xfe\xff'):
        raise RuntimeError(f'Malie script {name!r} is UTF-16; only the UTF-8 {SCRIPT_SUFFIX} channel is supported')
    bom = data.startswith(b'\xef\xbb\xbf')
    try:
        return data[3:].decode('utf-8') if bom else data.decode('utf-8'), bom
    except UnicodeDecodeError as error:
        raise RuntimeError(f'Malie script {name!r} is not UTF-8; it cannot carry the translation') from error


def _encode_script(text, bom):
    return (b'\xef\xbb\xbf' if bom else b'') + text.encode('utf-8')


def extract_scripts(game_root, executable=None):
    game_root = Path(game_root)
    override = _override_path(game_root)
    scripts = {}
    for pack in _game_packs(game_root, override):
        for entry in _read_pack(pack):
            if Path(entry.name).suffix.lower() != SCRIPT_SUFFIX:
                continue
            if entry.name in scripts:
                raise RuntimeError(f'Malie script {entry.name!r} appears in more than one archive')
            scripts[entry.name] = _read_entry(pack, entry)
    return scripts


def _line_units(name, data):
    text, _ = _decode_script(name, data)
    for index, line in enumerate(text.splitlines()):
        core = line.strip(' \t')
        if not core or not all(ord(char) >= 0x80 for char in core):
            continue
        yield f'malie:{name}#{index}', core


def extract_units(game_root, executable=None):
    """Return unique, deterministic ``(key, text)`` rows for a Malie game."""
    scripts = extract_scripts(game_root, executable)
    units = []
    for name in sorted(scripts):
        units.extend(_line_units(name, scripts[name]))
    if not units:
        raise RuntimeError(f'Malie localization found no UTF-8 text under {game_root}')
    return units


def apply_catalog(scripts, catalog: LocalizationCatalog):
    """Replace catalogued text lines; return the changed scripts and statistics."""
    if catalog.adapter != 'malie':
        raise RuntimeError(f'Malie localization received a {catalog.adapter} catalog')
    usable = {}
    multiline = 0
    for source, target in catalog.exact_map().items():
        if not target or source == target:
            continue
        # A catalog unit that spans lines cannot be placed line by line without
        # changing the script's line structure; the count is reported instead.
        if '\r' in target or '\n' in target:
            multiline += 1
            continue
        # An ASCII byte ends a Malie text run, so the translation may only hold
        # non-ASCII characters.
        if any(ord(char) < 0x80 for char in target):
            continue
        usable[source] = target
    changed = {}
    matched = set()
    for name in sorted(scripts):
        text, bom = _decode_script(name, scripts[name])
        output = []
        modified = False
        for line in text.splitlines(keepends=True):
            body = line.rstrip('\r\n')
            core = body.strip(' \t')
            # Only a line that is exactly one text run may be replaced: any
            # ASCII character on the same line is code the adapter must not
            # touch.
            target = usable.get(core) if core and all(ord(char) >= 0x80 for char in core) else None
            if target is None:
                output.append(line)
                continue
            leading = body[:len(body) - len(body.lstrip(' \t'))]
            trailing = body[len(body.rstrip(' \t')):]
            output.append(leading + target + trailing + line[len(body):])
            matched.add(core)
            modified = True
        if modified:
            changed[name] = _encode_script(''.join(output), bom)
    return changed, {
        'matched_sources': len(matched),
        'multiline': multiline,
    }


def _split_path(name):
    name = name.replace('\\', '/')
    if name.startswith('/') or ':' in name or '\0' in name:
        raise ValueError(f'Invalid Malie pack path: {name!r}')
    parts = name.split('/')
    if not parts or any(part in ('', '.', '..') for part in parts):
        raise ValueError(f'Invalid Malie pack path: {name!r}')
    return parts


def _tree(entries):
    root = {}
    for name, payload in entries:
        if not isinstance(payload, (bytes, bytearray)) or not payload:
            raise ValueError(f'Malie override payload is empty or not bytes: {name!r}')
        parts = _split_path(name)
        node = root
        for part in parts[:-1]:
            child = node.setdefault(part, {})
            if not isinstance(child, dict):
                raise ValueError(f'Malie override path conflicts with a file: {name!r}')
            node = child
        if parts[-1] in node:
            raise ValueError(f'Malie override path is duplicated: {name!r}')
        node[parts[-1]] = bytes(payload)
    return root


def _libp(entries):
    tree = _tree(entries)
    records = []
    units = []
    payload = bytearray()
    cursor = 0

    def place(data):
        nonlocal cursor
        unit = -(-cursor // OFFSET_UNIT)
        position = unit * OFFSET_UNIT
        payload.extend(b'\0' * (position - len(payload)))
        payload.extend(data)
        cursor = position + len(data)
        units.append(unit)
        return len(units) - 1

    def fill(index, node):
        start = len(records)
        subdirectories = []
        for name in sorted(node):
            value = node[name]
            if isinstance(value, dict):
                subdirectories.append((len(records), value))
                records.append([name, 0, 0, 0])
            else:
                records.append([name, FILE_FLAG, place(value), len(value)])
        records[index] = [records[index][0], 0, start, len(records) - start]
        for child, value in subdirectories:
            fill(child, value)

    records.append(['', 0, 0, 0])
    fill(0, tree)
    if len(records) > MAX_PACK_ENTRIES or len(units) > MAX_PACK_ENTRIES:
        raise ValueError('Malie override pack entry budget exceeded')
    table = bytearray()
    for name, flags, offset, size in records:
        table.extend(_encode_name(name).ljust(DIRECTORY_NAME_BYTES, b'\0'))
        table.extend(struct.pack('<III', flags, offset, size))
    for unit in units:
        table.extend(struct.pack('<I', unit))
    header = PACK_SIGNATURE + struct.pack('<II', len(records), len(units)) + b'\0' * 4
    data = bytearray(header)
    data.extend(table)
    data.extend(b'\0' * (_align(len(header) + len(table), DATA_ALIGNMENT) - len(data)))
    data.extend(payload)
    return bytes(data)


def _override_path(game_root):
    game_root = Path(game_root)
    name = game_root.name or 'game'
    return game_root / f'{name}{OVERRIDE_SUFFIX}'


def build_override_pack(entries, game_root):
    entries = sorted((name, bytes(payload)) for name, payload in entries)
    if not entries:
        raise ValueError('Malie override pack requires at least one entry')
    path = _override_path(game_root)
    path.write_bytes(_libp(entries))
    return path


def _verify_override_pack(path, entries):
    """Structural self-check; the CrySirror cross-read probe is the authority."""
    available = {entry.name: entry for entry in _read_pack(path)}
    if len(available) != len(entries):
        raise RuntimeError('Malie override pack verification found an entry count mismatch')
    for name, payload in entries:
        entry = available.get(name)
        if entry is None or _read_entry(path, entry) != payload:
            raise RuntimeError(f'Malie override pack payload changed on write: {name}')


def _tree_digest(game_root, ignore):
    digest = {}
    game_root = Path(game_root)
    for path in sorted(game_root.rglob('*')):
        if not path.is_file() or path == ignore:
            continue
        digest[path.relative_to(game_root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest


def localize_malie_game(game_root, catalog, executable=None) -> dict:
    """Write the override pack for ``catalog`` and return the D6 report.

    ``scripts_total``/``unmatched`` count script entries, ``matched`` counts
    catalog units placed and ``multiline`` counts units skipped because their
    target spans lines.
    """
    game_root = Path(game_root)
    if catalog.adapter != 'malie':
        raise RuntimeError(f'Malie localization received a {catalog.adapter} catalog')
    override = _override_path(game_root)
    before = _tree_digest(game_root, override)
    scripts = extract_scripts(game_root, executable)
    changed, stats = apply_catalog(scripts, catalog)
    if stats['matched_sources'] == 0:
        raise RuntimeError(
            'Malie localization matched no catalog text in the game scripts; '
            'check that the translation workbook belongs to this game'
        )
    if not changed:
        raise RuntimeError('Malie localization produced no translated scripts')
    entries = sorted(changed.items())
    path = build_override_pack(entries, game_root)
    _verify_override_pack(path, entries)
    if _tree_digest(game_root, path) != before:
        raise RuntimeError('Malie localization changed the original game files')
    return {
        'engine': 'malie',
        'scripts_total': len(scripts),
        'matched': stats['matched_sources'],
        'multiline': stats['multiline'],
        'unmatched': len(scripts) - len(changed),
        'override_path': str(path),
        'original_unchanged': True,
        'encoding': REPORT_ENCODING,
    }


def apply_table(game_root, table, executable=None):
    """Validate a keyed table against the scripts and write the override pack."""
    root = Path(game_root)
    if getattr(table, 'engine', '') and table.engine != 'malie':
        raise RuntimeError(f'Malie localization received a {table.engine} table')
    scripts = extract_scripts(root, executable)
    sources = {}
    for name in sorted(scripts):
        for key, source in _line_units(name, scripts[name]):
            sources[key] = source
    mapping = {}
    for entry in table.entries:
        if entry.key not in sources:
            raise RuntimeError(f'Malie table key not found in game scripts: {entry.key}')
        if entry.source != sources[entry.key]:
            raise RuntimeError(f'Malie table source drift: {entry.key}')
        target = entry.target or ''
        if not target.strip() or target == entry.source:
            continue
        mapping[entry.source] = target
    if not mapping:
        raise RuntimeError(
            'Malie localization matched no catalog text in the game scripts; '
            'check that the translation workbook belongs to this game'
        )
    catalog = LocalizationCatalog.from_exact_map(
        mapping, 'malie', source_name=getattr(table, 'source_name', ''))
    return localize_malie_game(root, catalog, executable)

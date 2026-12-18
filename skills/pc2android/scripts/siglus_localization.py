"""Prepare Siglus localization as an ordinary Scene.pck override.

The generated pack is a complete scene pack in the original container ABI; the
CrySirror reader parses it like any other Scene.pck. Mounting it at runtime
(host config naming Scene.pck, or a resolver that accepts ``Scene-loc.pck``) is
not wired yet, so no translation hooks, runtime JSON assets, or source patches
are involved.

Format reference (read-only): ``crysirror`` crates ``crysirror-siglus-vm``
(``scene_pck.rs`` container, ``scene_stream.rs`` scene chunk, ``keys.rs`` XOR
tables, ``crysirror-resource/src/backref_lzss.rs`` compression).  Scene text
lives in a per-scene UTF-16 code unit table whose code units are XOR
obfuscated with ``28807 * string_id``; scene chunks inside a compressed
container are LZSS deflated and then XOR obfuscated with the 256-byte scene
table (plus the optional 16-byte ``key.toml`` executable key).

Byte fidelity rule: an unmatched string is carried over as raw source code
units, never re-encoded from decoded text, so a decoder difference cannot leak
into untouched entries.
"""
import hashlib
import re
import struct
from dataclasses import dataclass, replace
from pathlib import Path

from localization import LocalizationCatalog

SCENE_PACK_NAME = 'Scene.pck'
DATA_SCENE_PACK_NAME = 'Data/Scene.pck'
OVERRIDE_PACK_NAME = 'Scene-loc.pck'
KEY_TOML_NAME = 'key.toml'
ENCODING = 'utf-16le'

PACK_SIGNATURE = b'pack_scn'
PACK_HEADER_FIELDS = 23
PACK_HEADER_SIZE = PACK_HEADER_FIELDS * 4
SCENE_HEADER_FIELDS = 33
SCENE_HEADER_SIZE = SCENE_HEADER_FIELDS * 4
MIN_HEADER_SIZE = 92

# Siglus scene string tables XOR every UTF-16 code unit with this key.
STRING_KEY_MULTIPLIER = 28807

MAX_PACK_BYTES = 512 * 1024 * 1024
MAX_SCENE_BYTES = 64 * 1024 * 1024
MAX_KEY_BYTES = 64 * 1024
MIN_MATCH_RATIO = 0.5

# ``crysirror-siglus-vm/src/keys.rs`` ``SCENE_KEY``: fixed format table, not a
# recovered game key.  Applied to the compressed bytes of every scene chunk.
SCENE_KEY = bytes((
    0x70, 0xF8, 0xA6, 0xB0, 0xA1, 0xA5, 0x28, 0x4F, 0xB5, 0x2F, 0x48, 0xFA, 0xE1, 0xE9, 0x4B, 0xDE,
    0xB7, 0x4F, 0x62, 0x95, 0x8B, 0xE0, 0x03, 0x80, 0xE7, 0xCF, 0x0F, 0x6B, 0x92, 0x01, 0xEB, 0xF8,
    0xA2, 0x88, 0xCE, 0x63, 0x04, 0x38, 0xD2, 0x6D, 0x8C, 0xD2, 0x88, 0x76, 0xA7, 0x92, 0x71, 0x8F,
    0x4E, 0xB6, 0x8D, 0x01, 0x79, 0x88, 0x83, 0x0A, 0xF9, 0xE9, 0x2C, 0xDB, 0x67, 0xDB, 0x91, 0x14,
    0xD5, 0x9A, 0x4E, 0x79, 0x17, 0x23, 0x08, 0x96, 0x0E, 0x1D, 0x15, 0xF9, 0xA5, 0xA0, 0x6F, 0x58,
    0x17, 0xC8, 0xA9, 0x46, 0xDA, 0x22, 0xFF, 0xFD, 0x87, 0x12, 0x42, 0xFB, 0xA9, 0xB8, 0x67, 0x6C,
    0x91, 0x67, 0x64, 0xF9, 0xD1, 0x1E, 0xE4, 0x50, 0x64, 0x6F, 0xF2, 0x0B, 0xDE, 0x40, 0xE7, 0x47,
    0xF1, 0x03, 0xCC, 0x2A, 0xAD, 0x7F, 0x34, 0x21, 0xA0, 0x64, 0x26, 0x98, 0x6C, 0xED, 0x69, 0xF4,
    0xB5, 0x23, 0x08, 0x6E, 0x7D, 0x92, 0xF6, 0xEB, 0x93, 0xF0, 0x7A, 0x89, 0x5E, 0xF9, 0xF8, 0x7A,
    0xAF, 0xE8, 0xA9, 0x48, 0xC2, 0xAC, 0x11, 0x6B, 0x2B, 0x33, 0xA7, 0x40, 0x0D, 0xDC, 0x7D, 0xA7,
    0x5B, 0xCF, 0xC8, 0x31, 0xD1, 0x77, 0x52, 0x8D, 0x82, 0xAC, 0x41, 0xB8, 0x73, 0xA5, 0x4F, 0x26,
    0x7C, 0x0F, 0x39, 0xDA, 0x5B, 0x37, 0x4A, 0xDE, 0xA4, 0x49, 0x0B, 0x7C, 0x17, 0xA3, 0x43, 0xAE,
    0x77, 0x06, 0x64, 0x73, 0xC0, 0x43, 0xA3, 0x18, 0x5A, 0x0F, 0x9F, 0x02, 0x4C, 0x7E, 0x8B, 0x01,
    0x9F, 0x2D, 0xAE, 0x72, 0x54, 0x13, 0xFF, 0x96, 0xAE, 0x0B, 0x34, 0x58, 0xCF, 0xE3, 0x00, 0x78,
    0xBE, 0xE3, 0xF5, 0x61, 0xE4, 0x87, 0x7C, 0xFC, 0x80, 0xAF, 0xC4, 0x8D, 0x46, 0x3A, 0x5D, 0xD0,
    0x36, 0xBC, 0xE5, 0x60, 0x77, 0x68, 0x08, 0x4F, 0xBB, 0xAB, 0xE2, 0x78, 0x07, 0xE8, 0x73, 0xBF,
))

# PackScnHeader field indices (little-endian i32; offsets are file-absolute).
_PACK_SCN_NAME_INDEX_LIST_OFS = 13
_PACK_SCN_NAME_LIST_OFS = 15
_PACK_SCN_NAME_CNT = 16
_PACK_SCN_DATA_INDEX_LIST_OFS = 17
_PACK_SCN_DATA_INDEX_CNT = 18
_PACK_SCN_DATA_LIST_OFS = 19
_PACK_SCN_DATA_CNT = 20
_PACK_EXE_ANGOU_MOD = 21
_PACK_ORIGINAL_SOURCE_HEADER_SIZE = 22

# ScnHeader field indices inside a scene chunk.
_SCENE_STR_INDEX_LIST_OFS = 3
_SCENE_STR_INDEX_CNT = 4
_SCENE_STR_LIST_OFS = 5
_SCENE_STR_CNT = 6

# (offset field, count field, element size) of the auxiliary lists that follow
# the header.  ``None`` marks a list whose element size this writer cannot
# compute; such a list is only accepted when it ends before the string table.
_SCENE_LIST_LAYOUT = (
    (7, 8, 4),      # label_list
    (9, 10, 4),     # z_label_list
    (11, 12, 4),    # cmd_label_list
    (13, 14, 8),    # scn_prop_list
    (15, 16, 8),    # scn_prop_name_index_list
    (17, 18, 2),    # scn_prop_name_list
    (19, 20, 4),    # scn_cmd_list
    (21, 22, 8),    # scn_cmd_name_index_list
    (23, 24, 2),    # scn_cmd_name_list
    (25, 26, 8),    # call_prop_name_index_list
    (27, 28, 2),    # call_prop_name_list
    (29, 30, None),  # namae_list
    (31, 32, 4),    # read_flag_list
)


@dataclass(frozen=True)
class SceneScript:
    """One scene chunk plus the text units it carries."""

    name: str
    index: int
    strings: tuple
    chunk: bytes
    codec: str = 'xor'


@dataclass(frozen=True)
class SceneEntry:
    """One scene chunk as it must appear in the override pack."""

    name: str
    index: int
    payload: bytes


@dataclass(frozen=True)
class _Pack:
    path: Path
    data: bytes
    has_signature: bool
    header: tuple
    names: dict
    compressed: bool
    exe_key: bytes
    codec: str

    @property
    def scene_count(self):
        declared = self.header[_PACK_SCN_DATA_CNT]
        if declared > 0:
            return declared
        return max(self.header[_PACK_SCN_DATA_INDEX_CNT], 0)

    def index_entry(self, scene_no):
        return _read_index(self.data, self.header[_PACK_SCN_DATA_INDEX_LIST_OFS] + scene_no * 8)

    def stored(self, scene_no):
        offset, size = self.index_entry(scene_no)
        start = self.header[_PACK_SCN_DATA_LIST_OFS] + offset
        end = start + size
        if offset < 0 or size < 0 or end > len(self.data):
            raise RuntimeError(f'Siglus scene chunk points outside the pack: scene {scene_no}')
        return self.data[start:end]

    def chunk(self, scene_no):
        return _decode_chunk(self.stored(scene_no), self)


def _read_index(data, offset):
    if offset < 0 or offset + 8 > len(data):
        raise RuntimeError('Siglus scene index list is truncated')
    return struct.unpack_from('<ii', data, offset)


def xor_cycle(data, key):
    if not key:
        return bytes(data)
    length = len(key)
    return bytes(value ^ key[index % length] for index, value in enumerate(data))


def lzss_unpack(data):
    """Bounded LZSS decoder mirroring the reader's lenient variant."""

    if len(data) < 8:
        raise RuntimeError('Siglus scene chunk is shorter than the LZSS header')
    arc_size, org_size = struct.unpack_from('<II', data, 0)
    if org_size == 0:
        raise RuntimeError('Siglus LZSS header declares an empty output')
    if org_size > MAX_SCENE_BYTES:
        raise RuntimeError('Siglus LZSS output exceeds the size budget')
    end = min(arc_size, len(data))
    if end < 8:
        raise RuntimeError('Siglus LZSS payload start is out of bounds')
    out = bytearray()
    position = 8
    while len(out) < org_size:
        if position >= end:
            break
        flags = data[position]
        position += 1
        for _ in range(8):
            if len(out) >= org_size or position >= end:
                break
            if flags & 1:
                out.append(data[position])
                position += 1
            else:
                if position + 2 > end:
                    break
                token = data[position] | (data[position + 1] << 8)
                position += 2
                back = token >> 4
                count = (token & 0x0F) + 2
                if back == 0 or back > len(out):
                    break
                source = len(out) - back
                for _ in range(count):
                    if len(out) >= org_size:
                        break
                    out.append(out[source])
                    source += 1
            flags >>= 1
    if len(out) != org_size:
        raise RuntimeError(f'Siglus LZSS output is {len(out)} bytes, expected {org_size}')
    return bytes(out)


def lzss_pack(data):
    """Literal-only LZSS stream; the reader's decoder accepts it as-is."""
    if not data:
        raise ValueError('Siglus scene chunk cannot be empty')
    payload = bytearray()
    for start in range(0, len(data), 8):
        payload.append(0xFF)
        payload.extend(data[start:start + 8])
    return struct.pack('<II', 8 + len(payload), len(data)) + bytes(payload)


def _angou_keys(pack):
    keys = [SCENE_KEY]
    if pack.header[_PACK_EXE_ANGOU_MOD] != 0 and pack.exe_key:
        keys.insert(0, pack.exe_key)
    return keys


def _decode_chunk(stored, pack):
    if not pack.compressed:
        return stored
    data = stored
    for key in _angou_keys(pack):
        data = xor_cycle(data, key)
    return lzss_unpack(data)


def _encode_chunk(payload, pack):
    if not pack.compressed:
        return payload
    data = lzss_pack(payload)
    for key in _angou_keys(pack):
        data = xor_cycle(data, key)
    return data


def find_scene_pack(game_root):
    """Resolve the game's Scene.pck (root first, then the legacy Data/ layout)."""
    game_root = Path(game_root)
    for relative in (SCENE_PACK_NAME, DATA_SCENE_PACK_NAME):
        direct = game_root / relative
        if direct.is_file():
            return direct
        parent = direct.parent
        if not parent.is_dir():
            continue
        wanted = direct.name.lower()
        for candidate in sorted(parent.iterdir()):
            if candidate.is_file() and candidate.name.lower() == wanted:
                return candidate
    raise RuntimeError(f'Siglus localization requires {SCENE_PACK_NAME} under {game_root}')


def _read_pack_header(data, has_signature):
    start = 8 if has_signature else 0
    if start + PACK_HEADER_SIZE > len(data):
        raise RuntimeError('Siglus pack header is truncated')
    header = struct.unpack_from('<%di' % PACK_HEADER_FIELDS, data, start)
    if header[0] < MIN_HEADER_SIZE or header[0] > len(data) - start:
        raise RuntimeError('Siglus pack header size is invalid')
    return header


def _read_scene_names(data, header):
    names = {}
    index_ofs = header[_PACK_SCN_NAME_INDEX_LIST_OFS]
    list_ofs = header[_PACK_SCN_NAME_LIST_OFS]
    count = header[_PACK_SCN_NAME_CNT]
    if count <= 0 or index_ofs < 0 or list_ofs < 0:
        return names
    if index_ofs + count * 8 > len(data) or list_ofs > len(data):
        return names
    for name_no in range(count):
        offset, size = _read_index(data, index_ofs + name_no * 8)
        if offset < 0 or size < 0:
            continue
        start = list_ofs + offset * 2
        end = start + size * 2
        if end > len(data):
            continue
        text = _decode_units(data[start:end])
        if text:
            names[name_no] = text
    return names


def _read_key_toml(game_root):
    game_root = Path(game_root)
    path = game_root / KEY_TOML_NAME
    if not path.is_file():
        if not game_root.is_dir():
            return {}
        for candidate in sorted(game_root.iterdir()):
            if candidate.is_file() and candidate.name.lower() == KEY_TOML_NAME:
                path = candidate
                break
        else:
            return {}
    if path.stat().st_size > MAX_KEY_BYTES:
        raise RuntimeError('Siglus key.toml exceeds the key budget')
    return _parse_key_toml(path.read_text(encoding='utf-8', errors='replace'))


def _parse_hex_bytes(raw):
    compact = re.sub(r'[^0-9A-Fa-f]', '', raw)
    if not compact or len(compact) % 2:
        raise RuntimeError('Siglus key.toml contains a malformed hex byte string')
    return bytes.fromhex(compact)


def _parse_key_toml(text):
    """Read the two key.toml entries the shared reader consumes."""
    settings = {}
    for line in text.splitlines():
        line = line.split('#', 1)[0].strip()
        if not line or '=' not in line:
            continue
        key, value = line.split('=', 1)
        settings[key.strip().lower()] = value.strip().strip('"').strip("'").strip()
    exe_key = b''
    for key in ('key', 'key_hex'):
        if key in settings:
            exe_key = _parse_hex_bytes(settings[key])
            if len(exe_key) != 16:
                raise RuntimeError('Siglus key.toml key must contain exactly 16 bytes')
            break
    return {'exe_key': exe_key, 'codec': settings.get('override_string_encryption', 'xor').lower()}


def _string_codec(settings):
    codec = settings.get('codec', 'xor')
    if codec == 'xor':
        return 'xor'
    if codec == 'none':
        return 'plain'
    raise RuntimeError(
        'Siglus key.toml selects override_string_encryption=%r; only explicit '
        '"xor" or "none" can be reproduced by this writer' % codec
    )


def _key_root_for(path):
    """key.toml lives next to Scene.pck, or one level up for a Data/ layout."""
    parent = Path(path).parent
    if (parent / KEY_TOML_NAME).is_file():
        return parent
    if (parent.parent / KEY_TOML_NAME).is_file():
        return parent.parent
    return parent


def read_pack(path, key_root=None):
    """Parse one scene pack file; ``key_root`` defaults to the pack directory."""
    path = Path(path)
    data = path.read_bytes()
    if len(data) > MAX_PACK_BYTES:
        raise RuntimeError(f'Siglus pack exceeds the size budget: {path.name}')
    has_signature = data[:8] == PACK_SIGNATURE
    header = _read_pack_header(data, has_signature)
    settings = _read_key_toml(_key_root_for(path) if key_root is None else key_root)
    if (
        header[_PACK_ORIGINAL_SOURCE_HEADER_SIZE] > 0
        and header[_PACK_EXE_ANGOU_MOD] != 0
        and not settings.get('exe_key')
    ):
        raise RuntimeError(
            'Siglus Scene.pck requires executable decode material; '
            'supply the 16-byte key as key.toml key/key_hex'
        )
    return _Pack(
        path=path,
        data=data,
        has_signature=has_signature,
        header=header,
        names=_read_scene_names(data, header),
        compressed=header[_PACK_ORIGINAL_SOURCE_HEADER_SIZE] > 0,
        exe_key=settings.get('exe_key', b''),
        codec=_string_codec(settings),
    )


def load_pack(game_root):
    """Read the game's own Scene.pck with the key material of ``game_root``.

    Called once per phase (extract/build/verify) on purpose: the builder and
    the verifier each take their truth from disk, so a half-written pack can
    never satisfy both. Do not cache the parsed pack across phases.
    """
    game_root = Path(game_root)
    return read_pack(find_scene_pack(game_root), key_root=game_root)


def _decode_units(raw):
    if len(raw) % 2:
        raw = raw[:len(raw) - 1]
    units = struct.unpack('<%dH' % (len(raw) // 2), raw) if raw else ()
    text = bytearray()
    for unit in units:
        if unit == 0:
            break
        text.extend(struct.pack('<H', unit))
    if not text:
        return ''
    try:
        return bytes(text).decode('utf-16-le')
    except UnicodeDecodeError as error:
        raise RuntimeError('Siglus scene text is not valid UTF-16LE') from error


def _encode_units(text):
    if '\x00' in text:
        raise ValueError('Siglus scene text cannot contain a NUL code unit')
    raw = text.encode('utf-16-le')
    return list(struct.unpack('<%dH' % (len(raw) // 2), raw))


def _string_key(string_id):
    return (STRING_KEY_MULTIPLIER * string_id) & 0xFFFF


def _xor_units(raw, key):
    if key == 0:
        return raw
    out = bytearray(len(raw) - (len(raw) % 2))
    for index in range(0, len(out), 2):
        unit = (raw[index] | (raw[index + 1] << 8)) ^ key
        out[index] = unit & 0xFF
        out[index + 1] = (unit >> 8) & 0xFF
    return bytes(out)


def _scene_header(chunk):
    if len(chunk) < SCENE_HEADER_SIZE:
        raise RuntimeError('Siglus scene chunk is shorter than the scene header')
    header = struct.unpack_from('<%di' % SCENE_HEADER_FIELDS, chunk, 0)
    if header[0] < MIN_HEADER_SIZE or header[0] > len(chunk):
        raise RuntimeError('Siglus scene header size is invalid')
    for label, field in (('str_index_list_ofs', _SCENE_STR_INDEX_LIST_OFS),
                         ('str_index_cnt', _SCENE_STR_INDEX_CNT),
                         ('str_list_ofs', _SCENE_STR_LIST_OFS),
                         ('str_cnt', _SCENE_STR_CNT)):
        if header[field] < 0:
            raise RuntimeError(f'Siglus scene header has a negative {label}')
    return header


def _scene_string_span(chunk, header):
    index_ofs = header[_SCENE_STR_INDEX_LIST_OFS]
    list_ofs = header[_SCENE_STR_LIST_OFS]
    count = header[_SCENE_STR_CNT]
    if index_ofs + header[_SCENE_STR_INDEX_CNT] * 8 > len(chunk):
        raise RuntimeError('Siglus scene string index list is out of bounds')
    if list_ofs > len(chunk):
        raise RuntimeError('Siglus scene string list is out of bounds')
    return index_ofs, list_ofs, count


def _scene_string_bytes(chunk, index_ofs, list_ofs, string_id):
    offset, size = _read_index(chunk, index_ofs + string_id * 8)
    if offset < 0 or size < 0:
        raise RuntimeError(f'Siglus scene string {string_id} has a negative index')
    start = list_ofs + offset * 2
    end = start + size * 2
    if end > len(chunk):
        raise RuntimeError(f'Siglus scene string {string_id} is out of bounds')
    return chunk[start:end]


def decode_scene_strings(chunk, codec):
    header = _scene_header(chunk)
    index_ofs, list_ofs, count = _scene_string_span(chunk, header)
    strings = []
    for string_id in range(count):
        raw = _scene_string_bytes(chunk, index_ofs, list_ofs, string_id)
        if codec == 'xor':
            raw = _xor_units(raw, _string_key(string_id))
        strings.append(_decode_units(raw))
    return tuple(strings)


def _rebuild_scene_chunk(chunk, replacements, codec):
    """Rewrite the string table; carry every other byte over unchanged."""
    header = _scene_header(chunk)
    index_ofs, list_ofs, count = _scene_string_span(chunk, header)
    if index_ofs < SCENE_HEADER_SIZE or index_ofs > list_ofs:
        raise RuntimeError('Siglus scene stores its string table before the index list')
    index_end = index_ofs + count * 8
    if index_end > list_ofs:
        raise RuntimeError('Siglus scene string index list overlaps the string table')
    if header[_SCENE_STR_INDEX_CNT] != count:
        raise RuntimeError(
            'Siglus scene string index count %d does not match %d strings'
            % (header[_SCENE_STR_INDEX_CNT], count)
        )

    entries = []
    text = bytearray()
    for string_id in range(count):
        if string_id in replacements:
            units = _encode_units(replacements[string_id]) + [0]
            key = _string_key(string_id) if codec == 'xor' else 0
            raw = b''.join(struct.pack('<H', unit ^ key) for unit in units)
        else:
            raw = _scene_string_bytes(chunk, index_ofs, list_ofs, string_id)
        entries.append((len(text) // 2, len(raw) // 2))
        text.extend(raw)

    middle = chunk[index_end:list_ofs]
    trailing = []
    for offset_field, count_field, element_size in _SCENE_LIST_LAYOUT:
        region_ofs = header[offset_field]
        region_cnt = header[count_field]
        if region_cnt <= 0 or region_ofs < list_ofs:
            continue
        if element_size is None:
            raise RuntimeError(
                'Siglus scene stores a namae list after the string table; '
                'the layout cannot be rebuilt without its element size'
            )
        region_end = region_ofs + region_cnt * element_size
        if region_end > len(chunk):
            raise RuntimeError('Siglus scene auxiliary list is out of bounds')
        trailing.append((offset_field, chunk[region_ofs:region_end]))

    index = b''.join(struct.pack('<ii', offset, size) for offset, size in entries)
    new_list_ofs = index_ofs + len(index) + len(middle)
    new_end = new_list_ofs + len(text) + sum(len(region) for _, region in trailing)

    fields = list(header)
    fields[_SCENE_STR_LIST_OFS] = new_list_ofs
    fields[_SCENE_STR_CNT] = count
    fields[_SCENE_STR_INDEX_CNT] = count
    for offset_field, count_field, _ in _SCENE_LIST_LAYOUT:
        if fields[count_field] == 0 and fields[offset_field] >= list_ofs:
            fields[offset_field] = new_end
    cursor = new_list_ofs + len(text)
    for offset_field, region in trailing:
        fields[offset_field] = cursor
        cursor += len(region)

    out = bytearray(chunk[:index_ofs])
    out[:SCENE_HEADER_SIZE] = struct.pack('<%di' % SCENE_HEADER_FIELDS, *fields)
    out.extend(index)
    out.extend(middle)
    out.extend(text)
    for _, region in trailing:
        out.extend(region)
    return bytes(out)


def extract_scripts(game_root, executable=None, pack=None):
    """Read every scene chunk and its text units.

    ``executable`` is accepted for the frozen adapter signature: Siglus scene
    containers are keyed by the fixed scene table plus an optional ``key.toml``
    entry, never by bytes scanned out of the game executable. ``pack`` lets the
    caller reuse one parse of the source pack; ``None`` parses ``game_root``.
    """
    if pack is None:
        pack = load_pack(game_root)
    scripts = {}
    for scene_no in range(pack.scene_count):
        name = pack.names.get(scene_no) or f'#{scene_no}'
        if name in scripts:
            name = f'{name}#{scene_no}'
        stored = pack.stored(scene_no)
        if not stored:
            scripts[name] = SceneScript(name, scene_no, (), b'', pack.codec)
            continue
        chunk = _decode_chunk(stored, pack)
        scripts[name] = SceneScript(
            name,
            scene_no,
            decode_scene_strings(chunk, pack.codec),
            chunk,
            pack.codec,
        )
    return scripts


def _script_units(script):
    for string_id, text in enumerate(script.strings):
        if not text or not text.strip():
            continue
        yield f'siglus:{script.name}#{string_id}', text


def extract_units(game_root, executable=None):
    """Return unique, deterministic ``(key, text)`` rows for a Siglus game."""
    scripts = extract_scripts(game_root, executable)
    units = []
    for script in sorted(scripts.values(), key=lambda item: item.index):
        units.extend(_script_units(script))
    if not units:
        raise RuntimeError(f'Siglus localization found no scene text under {game_root}')
    return units


def apply_catalog(scripts, catalog):
    """Return one entry per scene plus the match statistics."""
    if catalog.adapter != 'siglus':
        raise RuntimeError(f'Siglus localization received a {catalog.adapter} catalog')
    usable = {}
    multiline = 0
    for source, target in catalog.exact_map().items():
        if not target or source == target:
            continue
        if '\r' in target or '\n' in target:
            multiline += 1
            continue
        if '\x00' in target:
            continue
        usable[source] = target

    matched = set()
    changed_scenes = 0
    entries = []
    for name, script in scripts.items():
        replacements = {}
        for string_id, text in enumerate(script.strings):
            target = usable.get(text)
            if target is None:
                continue
            replacements[string_id] = target
            matched.add(text)
        if replacements:
            changed_scenes += 1
            payload = _rebuild_scene_chunk(script.chunk, replacements, script.codec)
        else:
            payload = script.chunk
        entries.append(SceneEntry(name, script.index, payload))
    return entries, {
        'changed_scenes': changed_scenes,
        'matched_sources': len(matched),
        'usable_sources': len(usable),
        'multiline_sources': multiline,
    }


def build_override_pack(entries, game_root, pack=None):
    """Write ``Scene-loc.pck`` next to the source pack and return its path."""
    if pack is None:
        pack = load_pack(game_root)
    entries = list(entries)
    if not entries:
        raise ValueError('Siglus override pack requires at least one scene')
    by_index = {}
    for entry in entries:
        if not isinstance(entry, SceneEntry):
            raise TypeError('Siglus override entries must be SceneEntry values')
        if entry.index in by_index:
            raise ValueError(f'Siglus override pack lists scene {entry.index} twice')
        by_index[entry.index] = entry
    if len(by_index) != pack.scene_count:
        raise ValueError(
            'Siglus override pack covers %d of %d scenes' % (len(by_index), pack.scene_count)
        )

    index_ofs = pack.header[_PACK_SCN_DATA_INDEX_LIST_OFS]
    data_ofs = pack.header[_PACK_SCN_DATA_LIST_OFS]
    prefix = bytearray(pack.data[:data_ofs])
    payload = bytearray()
    for scene_no in range(pack.scene_count):
        entry = by_index[scene_no]
        name = pack.names.get(scene_no)
        if name is not None and entry.name != name:
            raise ValueError(
                'Siglus override scene %d is %r, the pack has %r' % (scene_no, entry.name, name)
            )
        offset, size = pack.index_entry(scene_no)
        if size <= 0:
            if entry.payload:
                raise ValueError(f'Siglus override scene {scene_no} has no storage slot')
            continue
        stored = pack.stored(scene_no)
        encoded = stored if pack.chunk(scene_no) == entry.payload else _encode_chunk(entry.payload, pack)
        struct.pack_into('<ii', prefix, index_ofs + scene_no * 8, len(payload), len(encoded))
        payload.extend(encoded)

    target = pack.path.parent / OVERRIDE_PACK_NAME
    target.write_bytes(bytes(prefix) + bytes(payload))
    return target


def _verify_override_pack(path, entries, pack):
    """Read the written pack back through the reader; a lost string is a failure."""
    written = replace(read_pack(path), exe_key=pack.exe_key, codec=pack.codec)
    if written.scene_count != pack.scene_count:
        raise RuntimeError(
            'Siglus override pack holds %d scenes, expected %d'
            % (written.scene_count, pack.scene_count)
        )
    by_index = {entry.index: entry for entry in entries}
    for scene_no in range(pack.scene_count):
        entry = by_index[scene_no]
        if written.chunk(scene_no) != entry.payload:
            raise RuntimeError(f'Siglus override scene {scene_no} changed on write')
    return written


def hash_tree(game_root):
    """Stable digest of every original file under ``game_root``.

    The generated override pack is our own output, so it is skipped; the digest
    then answers "did the localization run change the original files?".
    """
    game_root = Path(game_root)
    digests = {}
    for path in sorted(game_root.rglob('*')):
        if not path.is_file():
            continue
        if path.name.lower() == OVERRIDE_PACK_NAME.lower():
            continue
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
        digests[path.relative_to(game_root).as_posix()] = digest.hexdigest()
    return digests


def localize_siglus_game(game_root, catalog, executable=None):
    """Write ``Scene-loc.pck`` for ``catalog`` and return the D6 report.

    ``scripts_total`` counts the scene chunks that carry at least one text
    unit; ``matched``, ``multiline`` and ``unmatched`` count catalog rows
    (matched sources, rows skipped because the target spans lines, and rows
    left unmatched).
    """
    if catalog.adapter != 'siglus':
        raise RuntimeError(f'Siglus localization received a {catalog.adapter} catalog')
    game_root = Path(game_root)
    before = hash_tree(game_root)
    # One parse of the source pack feeds extraction and packing; the verifier
    # re-reads the written pack from disk, so builder and verifier still take
    # their truth independently.
    pack = load_pack(game_root)
    scripts = extract_scripts(game_root, executable, pack=pack)
    entries, stats = apply_catalog(scripts, catalog)
    if stats['matched_sources'] == 0:
        raise RuntimeError(
            'Siglus localization matched no catalog text in the game scenes; '
            'check that the translation workbook belongs to this game'
        )
    usable = stats['usable_sources']
    if usable >= 20 and stats['matched_sources'] / usable < MIN_MATCH_RATIO:
        raise RuntimeError(
            'Siglus localization matched only %d/%d usable catalog entries'
            % (stats['matched_sources'], usable)
        )
    if stats['changed_scenes'] == 0:
        raise RuntimeError('Siglus localization produced no translated scenes')
    override_path = build_override_pack(entries, game_root, pack=pack)
    _verify_override_pack(override_path, entries, pack)
    if before != hash_tree(game_root):
        raise RuntimeError('Siglus localization modified the original game archives')
    return {
        'engine': 'siglus',
        'scripts_total': sum(1 for script in scripts.values() if any(script.strings)),
        'matched': stats['matched_sources'],
        'multiline': stats['multiline_sources'],
        'unmatched': len(catalog.units) - stats['matched_sources'],
        'override_path': str(override_path),
        'original_unchanged': True,
        'encoding': ENCODING,
    }


def apply_table(game_root, table, executable=None):
    """Validate a keyed table against the scenes and write the override pack."""
    root = Path(game_root)
    if getattr(table, 'engine', '') and table.engine != 'siglus':
        raise RuntimeError(f'Siglus localization received a {table.engine} table')
    scripts = extract_scripts(root, executable)
    sources = {}
    for script in scripts.values():
        for key, source in _script_units(script):
            sources[key] = source
    mapping = {}
    for entry in table.entries:
        if entry.key not in sources:
            raise RuntimeError(f'Siglus table key not found in game scenes: {entry.key}')
        if entry.source != sources[entry.key]:
            raise RuntimeError(f'Siglus table source drift: {entry.key}')
        target = entry.target or ''
        if not target.strip() or target == entry.source:
            continue
        mapping[entry.source] = target
    if not mapping:
        raise RuntimeError(
            'Siglus localization matched no catalog text in the game scenes; '
            'check that the translation workbook belongs to this game'
        )
    catalog = LocalizationCatalog.from_exact_map(
        mapping, 'siglus', source_name=getattr(table, 'source_name', ''))
    return localize_siglus_game(root, catalog, executable)

"""Siglus synthetic fixture: one scene pack with hit, miss and control-code text.

Every byte is self-authored: no game archive is read or copied.  The LZSS
encoder here is a second, independent implementation (real backref tokens) than
the adapter's literal-only writer, so a write-side regression cannot hide
behind a matching Python decoder; the CrySirror crossread probe is the third,
authoritative reader.  The scene layout mirrors the reference builder in
``crysirror-siglus-vm`` (``fixture::SceneBuilder::finish`` / ``pack_scene``).
"""
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import localization  # noqa: E402
import siglus_localization  # noqa: E402

ORIGINAL_ARCHIVE = siglus_localization.SCENE_PACK_NAME
EXPECTED_ENCODING = siglus_localization.ENCODING

# cd::EOF closes the scene bytecode; the text table is what localization reads.
SCENE_CODE = bytes((0x16,))

SCENE_TEXT = (
    ('entry', ('こんにちは', '\\n制御コード行\\n', 'そのまま', '複数行の原文')),
    ('sub', ('二番目のシーン', '置換対象', '置換されない行')),
)

# ``sub`` carries non-empty label tables *after* the string table, i.e. the
# layout where a longer translation has to relocate them; ``entry`` keeps the
# string table last, like the reference builder.
SCENE_LABELS = {'sub': (0,)}
SCENE_Z_LABELS = {'sub': (0,)}

CATALOG_FULL = {
    'こんにちは': '你好',
    '二番目のシーン': '第二个场景',
    '置換対象': '替换目标',
    '複数行の原文': '第一行\n第二行',
    '存在しない原文': '不存在的原文',
}
CATALOG_PARTIAL = {
    'こんにちは': '你好',
    '複数行の原文': '第一行\n第二行',
    '存在しない原文': '不存在的原文',
}


def _units(text):
    raw = text.encode('utf-16-le')
    return list(struct.unpack('<%dH' % (len(raw) // 2), raw))


def lzss_compress(data):
    """Second, independent Siglus LZSS encoder (greedy backrefs).

    The adapter writes literal-only streams; this one emits real backref
    tokens, so an override that re-encodes an untouched chunk cannot stay
    byte-identical to the source and the fidelity assertion has teeth.
    """
    out = bytearray()
    position = 0
    size = len(data)
    index = {}
    while position < size:
        flag_at = len(out)
        out.append(0)
        flags = 0
        for bit in range(8):
            if position >= size:
                break
            best_length = 0
            best_offset = 0
            if position + 1 < size:
                for candidate in reversed(index.get(bytes(data[position:position + 2]), ())):
                    if position - candidate > 4095:
                        break
                    length = 2
                    while (
                        length < 17
                        and position + length < size
                        and data[candidate + length] == data[position + length]
                    ):
                        length += 1
                    if length > best_length:
                        best_length = length
                        best_offset = position - candidate
            if best_length >= 2:
                out.extend(struct.pack('<H', (best_offset << 4) | (best_length - 2)))
                step = best_length
            else:
                out.append(data[position])
                step = 1
                flags |= 1 << bit
            for offset in range(step):
                key = bytes(data[position + offset:position + offset + 2])
                index.setdefault(key, []).append(position + offset)
            position += step
        out[flag_at] = flags
    return struct.pack('<II', 8 + len(out), size) + bytes(out)


def build_scene_chunk(strings, labels=(), z_labels=()):
    """One scene chunk in the layout the reader expects.

    Empty label tables put the string table last (reference builder layout,
    with the single empty z-label entry it writes); otherwise both tables
    follow the string table, so a shorter or longer translation has to
    relocate them.
    """
    code_ofs = siglus_localization.SCENE_HEADER_SIZE
    if labels or z_labels:
        prefix_bytes = b''
        z_label_bytes = b''.join(struct.pack('<i', value) for value in z_labels)
        label_bytes = b''.join(struct.pack('<i', value) for value in labels)
    else:
        prefix_bytes = struct.pack('<i', 0)
        label_bytes = b''
        z_label_bytes = b''
        z_labels = (0,)
    index_ofs = code_ofs + len(SCENE_CODE) + len(prefix_bytes)
    text = bytearray()
    index = bytearray()
    for string_id, value in enumerate(strings):
        units = _units(value) + [0]
        key = (siglus_localization.STRING_KEY_MULTIPLIER * string_id) & 0xFFFF
        raw = b''.join(struct.pack('<H', unit ^ key) for unit in units)
        index.extend(struct.pack('<ii', len(text) // 2, len(raw) // 2))
        text.extend(raw)
    text_ofs = index_ofs + len(index)
    label_ofs = text_ofs + len(text)
    z_label_ofs = label_ofs + len(label_bytes)
    end = z_label_ofs + len(z_label_bytes)

    header = [0] * siglus_localization.SCENE_HEADER_FIELDS
    header[0] = siglus_localization.SCENE_HEADER_SIZE
    header[1] = siglus_localization.SCENE_HEADER_SIZE
    header[2] = len(SCENE_CODE)
    header[3] = index_ofs
    header[4] = len(strings)
    header[5] = text_ofs
    header[6] = len(strings)
    if labels or z_label_bytes:
        header[7] = label_ofs
        header[8] = len(labels)
        header[9] = z_label_ofs
        header[10] = len(z_labels)
    else:
        header[7] = code_ofs + len(SCENE_CODE)
        header[8] = 0
        header[9] = header[7]
        header[10] = 1
    for field in range(11, siglus_localization.SCENE_HEADER_FIELDS, 2):
        header[field] = end
    head = struct.pack('<%di' % siglus_localization.SCENE_HEADER_FIELDS, *header)
    return (
        head + SCENE_CODE + prefix_bytes + bytes(index) + bytes(text)
        + label_bytes + z_label_bytes
    )


def scene_list_regions(chunk):
    """Label / z-label table bytes of a scene chunk (layout read-back)."""
    header = struct.unpack_from('<%di' % siglus_localization.SCENE_HEADER_FIELDS, chunk, 0)
    regions = {}
    for name, offset_field, count_field, size in (
        ('label', 7, 8, 4),
        ('z_label', 9, 10, 4),
    ):
        start = header[offset_field]
        regions[name] = chunk[start:start + header[count_field] * size]
    return regions


def build_scene_pack(scenes):
    """Compressed, obfuscated Scene.pck holding one chunk per scene."""
    names = [(name, _units(name)) for name, _ in scenes]
    signature = siglus_localization.PACK_SIGNATURE
    name_index_ofs = len(signature) + siglus_localization.PACK_HEADER_SIZE
    name_list_ofs = name_index_ofs + 8 * len(names)
    name_list = bytearray()
    name_index = bytearray()
    for _, units in names:
        name_index.extend(struct.pack('<ii', len(name_list) // 2, len(units)))
        name_list.extend(b''.join(struct.pack('<H', unit) for unit in units))
    data_index_ofs = name_list_ofs + len(name_list)
    data_ofs = data_index_ofs + 8 * len(scenes)

    stored = []
    for name, strings in scenes:
        chunk = build_scene_chunk(
            strings,
            labels=SCENE_LABELS.get(name, ()),
            z_labels=SCENE_Z_LABELS.get(name, ()),
        )
        encoded = lzss_compress(chunk)
        if siglus_localization.lzss_unpack(encoded) != chunk:
            raise RuntimeError('synthetic LZSS encoder roundtrip failed')
        stored.append(siglus_localization.xor_cycle(encoded, siglus_localization.SCENE_KEY))

    index = bytearray()
    payload = bytearray()
    for encoded in stored:
        index.extend(struct.pack('<ii', len(payload), len(encoded)))
        payload.extend(encoded)

    header = [0] * siglus_localization.PACK_HEADER_FIELDS
    header[0] = siglus_localization.PACK_HEADER_SIZE
    header[13] = name_index_ofs
    header[14] = len(names)
    header[15] = name_list_ofs
    header[16] = len(names)
    header[17] = data_index_ofs
    header[18] = len(scenes)
    header[19] = data_ofs
    header[20] = len(scenes)
    header[21] = 0
    header[22] = siglus_localization.PACK_HEADER_SIZE
    head = struct.pack('<%di' % siglus_localization.PACK_HEADER_FIELDS, *header)
    return signature + head + bytes(name_index) + bytes(name_list) + bytes(index) + bytes(payload)


def build(game_root, scenes=SCENE_TEXT):
    game_root = Path(game_root)
    game_root.mkdir(parents=True, exist_ok=True)
    (game_root / ORIGINAL_ARCHIVE).write_bytes(build_scene_pack(scenes))
    (game_root / 'game.exe').write_bytes(b'MZ synthetic Siglus build')
    return game_root


def build_game():
    """Create a temporary game root holding the synthetic scene pack."""
    return str(build(tempfile.mkdtemp(prefix='pc2android-siglus-')))


def catalog_map(partial=False):
    return dict(CATALOG_PARTIAL if partial else CATALOG_FULL)


def catalog_sources():
    return set(CATALOG_FULL)


def build_catalog(partial=False):
    return localization.LocalizationCatalog.from_exact_map(
        catalog_map(partial=partial),
        'siglus',
        source_name='synthetic-siglus.xlsx',
    )


def read_scene_strings(path):
    """Scene name -> text units, read back through the adapter's own parser."""
    pack = siglus_localization.read_pack(path)
    scenes = {}
    for scene_no in range(pack.scene_count):
        name = pack.names.get(scene_no) or '#%d' % scene_no
        scenes[name] = siglus_localization.decode_scene_strings(pack.chunk(scene_no), pack.codec)
    return scenes


def read_scripts(archive_path):
    """Scene name -> text, one line per string unit (the engine-neutral view)."""
    return {
        name: '\n'.join(strings)
        for name, strings in read_scene_strings(archive_path).items()
    }


def corrupt_original(game_root):
    """Truncate the source archive so no reader can parse it."""
    archive = Path(game_root) / ORIGINAL_ARCHIVE
    data = archive.read_bytes()
    archive.write_bytes(data[:-24])
    return archive


def corrupt_override(path):
    """Flip the pack header size field so no reader can accept the archive."""
    path = Path(path)
    data = bytearray(path.read_bytes())
    offset = len(siglus_localization.PACK_SIGNATURE) if data[:8] == siglus_localization.PACK_SIGNATURE else 0
    if len(data) < offset + 4:
        raise RuntimeError(f'not a Siglus scene pack: {path}')
    data[offset:offset + 4] = struct.pack('<i', 0)
    path.write_bytes(bytes(data))
    return path


def hash_tree(game_root):
    return siglus_localization.hash_tree(game_root)

"""KiriKiri synthetic fixture: one XP3 archive with hit, miss and tag lines.

The archive writer below is deliberately a second, independent encoder of the
XP3 subset the adapter reads. It does not import the adapter writer, so a writer
bug cannot hide behind a matching Python reader; the CrySirror crossread probe
is the third, authoritative reader.
"""
import struct
import zlib
from pathlib import Path

MAGIC = b'XP3\r\n \n\x1a\x8bg\x01'
HEADER_BYTES = len(MAGIC) + 8 + 4
ORIGINAL_ARCHIVE = 'data.xp3'
EXPECTED_ENCODING = 'utf-8-bom'
SCRIPT_SUFFIX = '.ks'

SCRIPT_TEXT = {
    'scenario\\prologue.ks': (
        '*start',
        'こんにちは、世界。',
        '[r]',
        '彼女は[r]微笑んだ。',
    ),
    'scenario\\branch.ks': (
        '@click',
        'おはよう',
    ),
    # A UTF-8 script is rewritten in its own encoding, so it may mix
    # translated and untranslated units: the untranslated ones must survive
    # byte for byte.
    'scenario\\dialogue.ks': (
        '*start',
        'こんにちは、世界。',
        'これは未訳の行です',
        'そのままの行',
    ),
    # The same contract one encoding family over: UTF-16LE keeps its BOM.
    'scenario\\route.ks': (
        '*start',
        'おはよう',
        'そのままの行',
    ),
}
SCRIPT_ENCODINGS = {
    'scenario\\prologue.ks': 'cp932',
    'scenario\\branch.ks': 'cp932',
    'scenario\\dialogue.ks': 'utf-8',
    'scenario\\route.ks': 'utf-16le',
}
BOMLESS_NAME = 'scenario\\bomless.ks'
BOMLESS_LINES = (
    '*start',
    'こんにちは、世界。',
    'そのままの行',
)
EXTRA_ENTRIES = {
    'image\\background.tlg': b'TLG\x00fixture-image',
}
CATALOG_FULL = {
    'こんにちは、世界。': '你好，世界。',
    '彼女は[r]微笑んだ。': '她[r]微微笑了。',
    'おはよう': '早上好',
    'この行は存在しない': '这行不存在',
    'おやすみ': '晚安\n做个好梦',
}
CATALOG_PARTIAL = {
    'こんにちは、世界。': '你好，世界。',
    'この行は存在しない': '这行不存在',
}
ENCODING_LINES = (
    '*start',
    'こんにちは、世界。',
    '彼女は[r]微笑んだ。',
    'そのままの行',
)
ENCODED_SCRIPTS = {
    'scenario\\utf16le.ks': 'utf-16le',
    'scenario\\utf8bom.ks': 'utf-8-bom',
    'scenario\\utf8.ks': 'utf-8',
    'scenario\\shiftjis.ks': 'shift_jis',
}
_ENCODING_BOMS = {'utf-16le': b'\xff\xfe', 'utf-8-bom': b'\xef\xbb\xbf'}
_ENCODING_CODECS = {
    'utf-16le': 'utf-16-le',
    'utf-8-bom': 'utf-8',
    'utf-8': 'utf-8',
    'shift_jis': 'shift_jis',
    'cp932': 'cp932',
}


def script_bytes(lines):
    """cp932 bytes: the legacy Windows encoding a KiriKiri script ships in."""
    return encode_script(lines, 'cp932')


def script_entry_bytes(name):
    """The exact bytes ``build`` puts in the archive for one script."""
    return encode_script(SCRIPT_TEXT[name], SCRIPT_ENCODINGS[name])


def is_text_unit(line):
    """A text unit is a line whose bytes a re-encoding could change."""
    return any(ord(char) > 0x7F for char in line)


def text_units():
    """Text units per script: the base the report's ``unmatched`` counts."""
    return {
        name: sum(1 for line in lines if is_text_unit(line))
        for name, lines in SCRIPT_TEXT.items()
    }


def rewrite_bytes(lines, encoding, mapping, bom=True):
    """Bytes the injector must emit for ``lines`` in their own encoding."""
    usable = {
        source: target for source, target in mapping.items()
        if target and source != target and '\r' not in target and '\n' not in target
    }
    replaced = [usable.get(line, line) for line in lines]
    return encode_script(replaced, encoding, bom=bom)


def rewritten_bytes(name, mapping):
    return rewrite_bytes(
        SCRIPT_TEXT[name], SCRIPT_ENCODINGS[name], mapping)


def encode_script(lines, encoding, bom=True):
    """Encode one script the way a KiriKiri source file ships it."""
    try:
        codec = _ENCODING_CODECS[encoding]
    except KeyError:
        raise ValueError(f'unsupported fixture encoding: {encoding!r}') from None
    text = '\r\n'.join(lines) + '\r\n'
    prefix = _ENCODING_BOMS.get(encoding, b'') if bom else b''
    return prefix + text.encode(codec)


def encoded_script_bytes(name):
    return encode_script(ENCODING_LINES, ENCODED_SCRIPTS[name])


def _record(name, payload, offset):
    info = struct.pack('<IQQH', 0, len(payload), len(payload), len(name))
    info += name.encode('utf-16-le')
    segments = struct.pack('<IQQQ', 0, offset, len(payload), len(payload))
    adler = struct.pack('<I', zlib.adler32(payload) & 0xFFFFFFFF)
    body = b''.join((
        b'info', struct.pack('<Q', len(info)), info,
        b'segm', struct.pack('<Q', len(segments)), segments,
        b'adlr', struct.pack('<Q', len(adler)), adler,
    ))
    return b'File' + struct.pack('<Q', len(body)) + body


def build_xp3(entries):
    entries = list(entries)
    data = bytearray()
    offsets = []
    for name, payload in entries:
        offsets.append(HEADER_BYTES + len(data))
        data.extend(payload)
    table = b''.join(
        _record(name, payload, offset)
        for (name, payload), offset in zip(entries, offsets)
    )
    index = b'\x00' + struct.pack('<Q', len(table)) + table
    index_offset = HEADER_BYTES + len(data)
    return MAGIC + struct.pack('<QI', index_offset, 0) + bytes(data) + index


def build(game_root):
    game_root = Path(game_root)
    game_root.mkdir(parents=True, exist_ok=True)
    entries = [(name, script_entry_bytes(name)) for name in sorted(SCRIPT_TEXT)]
    entries.extend(sorted(EXTRA_ENTRIES.items()))
    (game_root / ORIGINAL_ARCHIVE).write_bytes(build_xp3(entries))
    return game_root


def build_bomless_utf16(game_root):
    """Archive with one BOM-less UTF-16LE script: the zero-byte heuristic."""
    game_root = Path(game_root)
    game_root.mkdir(parents=True, exist_ok=True)
    payload = encode_script(BOMLESS_LINES, 'utf-16le', bom=False)
    (game_root / ORIGINAL_ARCHIVE).write_bytes(
        build_xp3([(BOMLESS_NAME, payload)]))
    return game_root


def build_encoded(game_root):
    """Archive whose scripts cover every source encoding ``decode_script`` takes.

    Three source encodings with UTF-8 in both its BOM and plain variants: the
    BOM branch is what the override writer emits, the plain branch is what an
    already-patched UTF-8 script looks like on disk.
    """
    game_root = Path(game_root)
    game_root.mkdir(parents=True, exist_ok=True)
    entries = sorted(
        (name, encoded_script_bytes(name)) for name in ENCODED_SCRIPTS
    )
    (game_root / ORIGINAL_ARCHIVE).write_bytes(build_xp3(entries))
    return game_root


def catalog_map(partial=False):
    return dict(CATALOG_PARTIAL if partial else CATALOG_FULL)


def catalog_sources():
    return set(CATALOG_FULL)


def read_scripts(archive_path):
    """Decode every ``.ks`` entry of one archive; names map to script text."""
    from krkr_localization import decode_script, read_archive

    texts = {}
    for name, payload in read_archive(archive_path).items():
        if name.lower().endswith(SCRIPT_SUFFIX):
            texts[name] = decode_script(payload)
    return texts


def corrupt_original(game_root):
    archive = Path(game_root) / ORIGINAL_ARCHIVE
    data = archive.read_bytes()
    archive.write_bytes(data[:-24])
    return archive


def corrupt_override(path):
    path = Path(path)
    data = path.read_bytes()
    path.write_bytes(data[:-24])
    return path

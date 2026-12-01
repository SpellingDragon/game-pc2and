"""Synthetic RealLive game fixtures for the localization adapter tests.

Every byte is generated here, so the tests need no game and no engine.  The
scenes deliberately cover the bytecode shapes the adapter must survive:
text runs next to control bytes, a quoted segment with an escaped quote, a
full-width space (Shift-JIS 0x8140, whose trail byte is ``@``), a flow jump
that lands behind a translated text, and untouched scenes for the partial
catalog path.
"""
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from localization import LocalizationCatalog  # noqa: E402

SCENE_TOC_ENTRIES = 10_000
SCENE_HEADER_SIZE = 0x1D0
ARCHIVE_NAME = 'Seen.txt'
ORIGINAL_ARCHIVE = ARCHIVE_NAME
EXPECTED_ENCODING = 'gbk'

# Shift-JIS sources and their GBK targets.  U+4E02 encodes to 8140 (trail
# byte '@') and U+4E57 to 815C (trail byte '\\'): the two bytecode scanners
# must treat both as one character, never as syntax.
SCENE_ONE = [
    ('「おはよう」', '「早上好」'),
    ('「今日はいい天気だね」', '「今天天气真好」'),
    ('「彼は"そう"と言った」（　）', '「他说"好"呀」（　）'),
]
SCENE_TWO_JUMPED = ('あ　い', '啊啊　呀呀')
SCENE_TWO_AFTER_JUMP = ('う', '呜呜')
SCENE_TWO_LAST = ('え', '乗丂')
SCENE_TWO_OPTIONS = [('はい', '是'), ('いいえ', '否')]
SCENE_THREE = [
    ('「ここは未翻訳の行だ」', '「这是未翻译的行」'),
    ('ふつうの文', '普通的句子'),
]
SCENE_END = 'ＳｅｅｎＥｎｄ'
CATALOG_FULL = dict(SCENE_ONE + SCENE_THREE + SCENE_TWO_OPTIONS + [
    SCENE_TWO_JUMPED,
    SCENE_TWO_AFTER_JUMP,
    SCENE_TWO_LAST,
])
CATALOG_PARTIAL = {
    source: CATALOG_FULL[source]
    for source in (
        SCENE_TWO_JUMPED[0], SCENE_TWO_AFTER_JUMP[0], SCENE_TWO_LAST[0],
        SCENE_TWO_OPTIONS[0][0], SCENE_TWO_OPTIONS[1][0], SCENE_ONE[0][0],
    )
}


def _i16(value):
    return struct.pack('<h', value)


def _i32(value):
    return struct.pack('<i', value)


def _marker(index):
    return b'@' + _i16(index)


def _line(number):
    return b'\n' + _i16(number)


def _int(value):
    return b'$\xff' + _i32(value)


def _mem(bank, index):
    return b'$' + bytes([bank]) + b'[' + _int(index) + b']'


def _assign(left, operation, right):
    return left + b'\\' + bytes([operation]) + right


def _command(module, opcode, params=(), modtype=0, argc=None, overload=0):
    out = bytearray(b'#')
    out.append(modtype)
    out.append(module)
    out.extend(struct.pack('<H', opcode))
    out.extend(struct.pack('<H', argc if argc is not None else len(params)))
    out.append(overload)
    if params:
        out.extend(b'(')
        for param in params:
            out.extend(param)
        out.extend(b')')
    return bytes(out)


def _header(module, opcode, argc, modtype=0):
    return _command(module, opcode, (), modtype=modtype, argc=argc)[:8]


def _goto(target):
    return _command(1, 0, ()) + _i32(target)


def _quoted(text):
    return b'"' + text.encode('cp932') + b'"'


def _text(text):
    return text.encode('cp932') + b'\x00'


def _scene_one():
    code = bytearray()
    code.extend(_marker(0))
    code.extend(_line(1))
    code.extend(_text(SCENE_ONE[0][0]))
    code.extend(_line(2))
    code.extend(_assign(_mem(0, 0), 0x1E, _int(1)))
    code.extend(_line(3))
    code.extend(_command(4, 0, (_quoted('BG01'),)))
    code.extend(_line(4))
    code.extend(_text(SCENE_ONE[1][0]))
    code.extend(_line(5))
    code.extend(_marker(1))
    code.extend(_line(6))
    # One quoted text run holding an escaped quote and a full-width space.
    code.extend(b'"' + SCENE_ONE[2][0].encode('cp932').replace(b'"', b'\\"') + b'"')
    code.extend(b'\x00')
    code.extend(_line(7))
    code.extend(_text(SCENE_END))
    return bytes(code)


def _scene_two():
    code = bytearray()
    code.extend(_marker(0))
    code.extend(_line(1))
    code.extend(_text(SCENE_TWO_JUMPED[0]))
    jump_at = len(code)
    code.extend(_goto(0))  # patched below
    code.extend(_line(2))
    code.extend(_text(SCENE_TWO_AFTER_JUMP[0]))
    target = len(code)
    code.extend(_line(3))
    code.extend(_text(SCENE_TWO_LAST[0]))
    # goto_on: two absolute targets, both on the scene terminator line.
    goto_on_at = len(code)
    code.extend(_header(1, 3, 2))
    code.extend(_mem(0, 1))
    code.extend(b'{')
    code.extend(_i32(0))
    code.extend(_i32(0))
    code.extend(b'}')
    # sel: two plain options whose strings are translatable text.
    code.extend(_header(2, 0, len(SCENE_TWO_OPTIONS)))
    code.extend(b'{')
    for index, (option, _) in enumerate(SCENE_TWO_OPTIONS, 5):
        code.extend(_quoted(option))
        code.extend(_line(index))
    code.extend(b'}')
    # gosub_with: one integer parameter, then the absolute target.
    code.extend(_header(1, 16, 1))
    code.extend(b'(' + _int(3) + b')')
    gosub_at = len(code)
    code.extend(_i32(0))
    code.extend(_line(4))
    code.extend(_text(SCENE_END))
    struct.pack_into('<i', code, jump_at + 8, target)
    for offset in (goto_on_at + 8 + len(_mem(0, 1)) + 1,
                   goto_on_at + 8 + len(_mem(0, 1)) + 5, gosub_at):
        struct.pack_into('<i', code, offset, len(code) - len(_text(SCENE_END)) - 3)
    return bytes(code)


def _scene_three():
    code = bytearray()
    code.extend(_marker(0))
    code.extend(_line(1))
    code.extend(_text(SCENE_THREE[0][0]))
    code.extend(_line(2))
    code.extend(_text(SCENE_THREE[1][0]))
    code.extend(_line(3))
    code.extend(_text(SCENE_END))
    return bytes(code)


XOR_MASK = bytes([
    0x8B, 0xE5, 0x5D, 0xC3, 0xA1, 0xE0, 0x30, 0x44, 0x00, 0x85, 0xC0, 0x74, 0x09, 0x5F, 0x5E, 0x33,
    0xC0, 0x5B, 0x8B, 0xE5, 0x5D, 0xC3, 0x8B, 0x45, 0x0C, 0x85, 0xC0, 0x75, 0x14, 0x8B, 0x55, 0xEC,
    0x83, 0xC2, 0x20, 0x52, 0x6A, 0x00, 0xE8, 0xF5, 0x28, 0x01, 0x00, 0x83, 0xC4, 0x08, 0x89, 0x45,
    0x0C, 0x8B, 0x45, 0xE4, 0x6A, 0x00, 0x6A, 0x00, 0x50, 0x53, 0xFF, 0x15, 0x34, 0xB1, 0x43, 0x00,
    0x8B, 0x45, 0x10, 0x85, 0xC0, 0x74, 0x05, 0x8B, 0x4D, 0xEC, 0x89, 0x08, 0x8A, 0x45, 0xF0, 0x84,
    0xC0, 0x75, 0x78, 0xA1, 0xE0, 0x30, 0x44, 0x00, 0x8B, 0x7D, 0xE8, 0x8B, 0x75, 0x0C, 0x85, 0xC0,
    0x75, 0x44, 0x8B, 0x1D, 0xD0, 0xB0, 0x43, 0x00, 0x85, 0xFF, 0x76, 0x37, 0x81, 0xFF, 0x00, 0x00,
    0x04, 0x00, 0x6A, 0x00, 0x76, 0x43, 0x8B, 0x45, 0xF8, 0x8D, 0x55, 0xFC, 0x52, 0x68, 0x00, 0x00,
    0x04, 0x00, 0x56, 0x50, 0xFF, 0x15, 0x2C, 0xB1, 0x43, 0x00, 0x6A, 0x05, 0xFF, 0xD3, 0xA1, 0xE0,
    0x30, 0x44, 0x00, 0x81, 0xEF, 0x00, 0x00, 0x04, 0x00, 0x81, 0xC6, 0x00, 0x00, 0x04, 0x00, 0x85,
    0xC0, 0x74, 0xC5, 0x8B, 0x5D, 0xF8, 0x53, 0xE8, 0xF4, 0xFB, 0xFF, 0xFF, 0x8B, 0x45, 0x0C, 0x83,
    0xC4, 0x04, 0x5F, 0x5E, 0x5B, 0x8B, 0xE5, 0x5D, 0xC3, 0x8B, 0x55, 0xF8, 0x8D, 0x4D, 0xFC, 0x51,
    0x57, 0x56, 0x52, 0xFF, 0x15, 0x2C, 0xB1, 0x43, 0x00, 0xEB, 0xD8, 0x8B, 0x45, 0xE8, 0x83, 0xC0,
    0x20, 0x50, 0x6A, 0x00, 0xE8, 0x47, 0x28, 0x01, 0x00, 0x8B, 0x7D, 0xE8, 0x89, 0x45, 0xF4, 0x8B,
    0xF0, 0xA1, 0xE0, 0x30, 0x44, 0x00, 0x83, 0xC4, 0x08, 0x85, 0xC0, 0x75, 0x56, 0x8B, 0x1D, 0xD0,
    0xB0, 0x43, 0x00, 0x85, 0xFF, 0x76, 0x49, 0x81, 0xFF, 0x00, 0x00, 0x04, 0x00, 0x6A, 0x00, 0x76,
])


def _compress_literal(code):
    """Fixture-side literal encoder, independent of the adapter's compressor."""
    if not code:
        raise RuntimeError('fixture scenario code is empty')
    raw = bytearray(8)
    for start in range(0, len(code), 8):
        chunk = code[start:start + 8]
        raw.append(0xFF if len(chunk) == 8 else (1 << len(chunk)) - 1)
        raw.extend(chunk)
    struct.pack_into('<I', raw, 0, len(raw))
    struct.pack_into('<I', raw, 4, len(code))
    for index in range(8, len(raw)):
        raw[index] ^= XOR_MASK[index % 256]
    return bytes(raw)


def _scenario(code, kidoku, dramatis):
    out = bytearray(SCENE_HEADER_SIZE)
    struct.pack_into('<i', out, 0, SCENE_HEADER_SIZE)
    struct.pack_into('<i', out, 4, 10002)
    struct.pack_into('<i', out, 0x08, len(out))
    struct.pack_into('<i', out, 0x0C, len(kidoku))
    for value in kidoku:
        out.extend(_i32(value))
    dramatis_at = len(out)
    struct.pack_into('<i', out, 0x14, dramatis_at)
    struct.pack_into('<i', out, 0x18, len(dramatis))
    for name in dramatis:
        out.extend(_i32(len(name) + 1))
        out.extend(name)
        out.extend(b'\x00')
    struct.pack_into('<i', out, 0x1C, len(out) - dramatis_at)
    packed = _compress_literal(code)
    struct.pack_into('<i', out, 0x20, len(out))
    struct.pack_into('<i', out, 0x24, len(code))
    struct.pack_into('<i', out, 0x28, len(packed))
    out.extend(packed)
    return bytes(out)


def build_archive(scenes):
    out = bytearray(SCENE_TOC_ENTRIES * 8)
    for number, data in scenes.items():
        offset = len(out)
        struct.pack_into('<I', out, number * 8, offset)
        struct.pack_into('<I', out, number * 8 + 4, len(data))
        out.extend(data)
    return bytes(out)


def build(game_root):
    """Write the synthetic game (original archive and config) into ``game_root``."""
    root = Path(game_root)
    root.mkdir(parents=True, exist_ok=True)
    scenes = {
        1: _scenario(_scene_one(), [1_000_000, 0], [b'\x88\xa2']),
        2: _scenario(_scene_two(), [1_000_000], []),
        3: _scenario(_scene_three(), [1_000_000], []),
    }
    (root / ARCHIVE_NAME).write_bytes(build_archive(scenes))
    (root / 'Gameexe.ini').write_text(
        '#REGNAME="PC2ANDROID_SYNTHETIC"\n#SEEN_START=1\n#SCREENSIZE_MOD=0\n',
        encoding='ascii')
    return root


def build_game():
    """Create a synthetic RealLive game root and return its path."""
    return str(build(tempfile.mkdtemp(prefix='reallive-fixture-')))


def catalog_map(partial=False):
    return dict(CATALOG_PARTIAL if partial else CATALOG_FULL)


def catalog_sources():
    return set(CATALOG_FULL)


def build_catalog(partial=False):
    """Return a catalog for the fixture; ``partial`` leaves scenes untranslated."""
    return LocalizationCatalog.from_exact_map(catalog_map(partial), 'reallive', source_name='fixture')


def read_scripts(path):
    """Decode a Seen archive or a loose override directory into text units."""
    import reallive_localization

    target = Path(path)
    if target.is_dir():
        loose = {}
        for candidate in target.iterdir():
            name = candidate.name.upper()
            if len(name) == 12 and name.startswith('SEEN') and name.endswith('.TXT'):
                loose[int(name[4:8])] = candidate.read_bytes()
        scripts = loose
    else:
        data = target.read_bytes()
        scripts = {}
        for number in range(SCENE_TOC_ENTRIES):
            offset = struct.unpack_from('<I', data, number * 8)[0]
            length = struct.unpack_from('<I', data, number * 8 + 4)[0]
            if offset:
                scripts[number] = data[offset:offset + length]
    texts = {}
    for number, payload in sorted(scripts.items()):
        header = reallive_localization._parse_scenario(payload)
        char_len = reallive_localization._encoding_tools(header['encoding'])
        _, _, spans = reallive_localization._scan(header['code'], char_len)
        units = [
            reallive_localization._unit_text(header['code'], kind, start, end, char_len)
            .decode(header['encoding'])
            for kind, start, end in spans
        ]
        texts[f'SEEN{number:04d}'] = '\n'.join(units)
    return texts


def find_archive(game_root):
    root = Path(game_root)
    for candidate in root.iterdir():
        if candidate.is_file() and candidate.name.lower() == 'seen.txt':
            return candidate
    raise RuntimeError(f'fixture game root has no Seen.txt: {root}')


def corrupt_original(game_root):
    """Break the first scenario header of the original archive."""
    path = find_archive(game_root)
    data = bytearray(path.read_bytes())
    for number in range(SCENE_TOC_ENTRIES):
        offset = struct.unpack_from('<I', data, number * 8)[0]
        if offset:
            struct.pack_into('<i', data, offset, 0x999)
            break
    else:
        raise RuntimeError('fixture archive has no scenarios to corrupt')
    path.write_bytes(bytes(data))


def corrupt_override(path):
    """Break the first loose scene of an override directory (or the file itself)."""
    target = Path(path)
    if target.is_dir():
        scenes = sorted(target.glob('SEEN*.TXT'))
        if not scenes:
            raise RuntimeError(f'override directory has no loose scenes: {target}')
        target = scenes[0]
    data = bytearray(target.read_bytes())
    if len(data) < 4:
        raise RuntimeError(f'override scene is too small to corrupt: {target}')
    struct.pack_into('<i', data, 0, 0x999)
    target.write_bytes(bytes(data))


def hash_tree(root):
    import hashlib
    root = Path(root)
    lines = []
    for path in sorted(root.rglob('*')):
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f'{path.relative_to(root).as_posix()}\t{digest}')
    return hashlib.sha256('\n'.join(lines).encode('utf-8')).hexdigest()

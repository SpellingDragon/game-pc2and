"""09.1c：SRPG Studio 引擎只读文本抽取（`srpgstudio_localization.extract_units`）。

正锚：test_srpgstudio_extract_reads_script_units_and_project_texts；
负锚：test_srpgstudio_extract_truncated_store_fails_by_name。

夹具手工合成一个 `SDTS` v1 容器（明文记录库 + `_dynamic` 加密的 data 段），
段内布局按 `event.rs`/`project.rs` 的记录语法写入：事件页标签流、项目配置块、
UI/textUI 两表、五张 `CommandLayoutType` 命令布局表。不含任何游戏数据。
真实目录经 `PC2A_SRPGSTUDIO_GAME` 三态门控：未设具名 skip，设了则只读核对
255 JS / 274 记录 census、30+42 条 UI/textUI 与 77 条命令布局记录，并确认
`data.dts` 未被改写。
"""
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import srpgstudio_localization  # noqa: E402

TAG = 0x524
LEAD = 238
MATERIAL = bytes(range(16))
RUN_START = 0x400
GAME = os.environ.get('PC2A_SRPGSTUDIO_GAME')

# 06 域实测（changes/06-srpgstudio-adapter/tasks.md αᶜ 取证命令）与 06.10/06.11a 的
# UI/textUI 表计数（docs/native-api/srpgstudio.md §The project UI and text-UI tables）。
REAL_STORE_RECORDS = 274
REAL_JS_UNITS = 255
REAL_PNG_RECORDS = 19
REAL_TEXT_UI_RECORDS = 30 + 42
# 命令布局五表（`event.rs::locate_command_layouts` 的零售记录：TITLE 10、
# BATTLESETUP 23、MAPCOMMAND 21、REST 21、UNITMARSHAL 2）。
REAL_COMMAND_LAYOUT_LISTS = (10, 23, 21, 21, 2)
REAL_COMMAND_LAYOUT_RECORDS = sum(REAL_COMMAND_LAYOUT_LISTS)
DYNAMIC_KEY_HEX = '004e8ec9234705fbaeb7452cab2e70e5'

BASE_UNIT = 'base\\base-top.js'
TITLE_UNIT = 'scene\\scene-title.js'
BASE_SOURCE = (
    "\r\nvar label = 'こんにちは';\r\n"
    "// 'コメント' は文字列ではない\r\n"
    "var template = 'ABC %d';\r\n"
    "var escaped = '\\u3053\\u3093';\r\n"
    "var quoted = \"二重 \\\"引用\\\" です\";\r\n"
)
TITLE_SOURCE = (
    '\r\nvar limit = /\\d+/;\r\n'
    "var title = '第一章';\r\n"
    "/* 'ブロック' は文字列ではない */\r\n"
)


def utf16(text):
    return text.encode('utf-16-le')


def text_field(text):
    return struct.pack('<I', len(utf16(text))) + utf16(text)


def rc4(key, data):
    """An independent RC4, so the fixture does not borrow the module's cipher."""
    state = list(range(256))
    other = 0
    for index in range(256):
        other = (other + state[index] + key[index % len(key)]) % 256
        state[index], state[other] = state[other], state[index]
    out = bytearray()
    first = 0
    second = 0
    for byte in data:
        first = (first + 1) % 256
        second = (second + state[first]) % 256
        state[first], state[second] = state[second], state[first]
        out.append(byte ^ state[(state[first] + state[second]) % 256])
    return bytes(out)


def store(records):
    out = struct.pack('<I', len(records))
    for name, payload in records:
        raw = utf16(name + '\0')
        out += struct.pack('<I', len(raw)) + raw
        out += struct.pack('<I', len(payload)) + payload
    return out


def build_run():
    """Two stores: the JavaScript library and the image library."""
    scripts = store([
        (BASE_UNIT, utf16(BASE_SOURCE)),
        (TITLE_UNIT, utf16(TITLE_SOURCE)),
    ])
    images = store([('img\\logo.png', b'\x89PNG\r\n\x1a\nfixture')])
    return scripts + images


def build_run_inflating_last_record():
    """The same run, with the last record's declared data length past the end."""
    scripts = store([
        (BASE_UNIT, utf16(BASE_SOURCE)),
        (TITLE_UNIT, utf16(TITLE_SOURCE)),
    ])
    name = 'img\\logo.png'
    raw = utf16(name + '\0')
    payload = b'\x89PNG\r\n\x1a\nfixture'
    images = struct.pack('<I', 1) + struct.pack('<I', len(raw)) + raw
    images += struct.pack('<I', len(payload) + 8) + payload
    return scripts + images


def tagged_command(index, type_id, words, text=None, flags=0):
    out = struct.pack('<II', index, type_id)
    out += struct.pack('<I', flags)
    out += struct.pack('<II', 0, 0)
    out += b''.join(struct.pack('<I', 0) for _ in range(words))
    if text is not None:
        out += text_field(text)
    return out


def page_block():
    """One page, one tagged command list: MessageShow, MessageTitle, MessageErase."""
    commands = (
        tagged_command(0, 0, 4, text='はじめまして'),      # MessageShow
        tagged_command(1, 101, 2, text='第一話'),          # MessageTitle
        tagged_command(2, 1, 3),                          # MessageErase, no text
    )
    out = struct.pack('<I', 1)
    out += struct.pack('<II', 0, 0)
    out += struct.pack('<I', len(commands)) + b''.join(commands)
    out += text_field('ev0') + b'\x00' * 8
    out += text_field('事件') + text_field('')
    out += struct.pack('<I', 7)  # the word after the tail names a following record
    return out


def project_block():
    """The project-config block of `project.rs::decode_at`, under `TAG`."""
    out = b''.join(text_field(text) for text in
                   ('テスト見出し', 'テスト題名', '', '', '', ''))
    out += struct.pack('<8I', 1, 0, 1, 0, 0, 0, 0, 1)
    out += struct.pack('<7I', 999, 999, 20, 8, 250, 200, 50)
    out += struct.pack('<11I', 9999, 999, 999, 999, 999, 999, 999, 99, 99, 30, 30)
    out += struct.pack('<I', 1)
    out += struct.pack('<4I', 5, 1, 40, 20)
    out += struct.pack('<4I', 0, 0, 0, 0)   # +0x36C words
    out += struct.pack('<I', 0)             # +0x37C, tag >= 0x43D
    out += struct.pack('<I', 0)             # the 0x195 list, empty
    out += struct.pack('<I', 0)             # the 0x9C4 skip list, empty
    out += text_field('ボイス')
    out += struct.pack('<41I', *([0] * 41))
    return out


def ui_block():
    """The UI table and the text-UI table that follows it."""
    out = struct.pack('<I', 2)
    out += struct.pack('<4I', 0, 0x00010000, 0x00000000, 0)
    out += text_field('見出し一') + text_field('cursor_one')
    out += struct.pack('<4I', 1, 0, 0x00020000, 14)
    out += text_field('見出し二') + text_field('logo_frame')
    out += struct.pack('<I', 2)
    out += struct.pack('<6I', 0, 0, 0x00FFFFFF, 0, 0, 0)
    out += text_field('見出し三') + text_field('window_default')
    out += struct.pack('<6I', 1, 0, 0x0000FF, 0, 0x00010000, 0)
    out += text_field('見出し四') + text_field('chapter_frame')
    return out


def layout_record(index, visible, action, layout, name, condition=None):
    """One command-layout record (`event.rs::decode_layout_list`)."""
    out = struct.pack('<IIII', index, visible, action, layout)
    if condition is None:
        out += struct.pack('<I', 0)
    else:
        out += struct.pack('<III', 1, condition[0], condition[1])
    return out + text_field(name)


def command_layout_block():
    """The five `CommandLayoutType` lists and the word after them."""
    lists = (
        (layout_record(0, 0, 0, 0, 'めにゅー一'),
         layout_record(1, 0, 1, 0, 'めにゅー二'),
         layout_record(2, 0, 2, 0, 'おわる')),
        (layout_record(0, 0, 15, 1, 'たたかう'),
         layout_record(1, 1, 13, 1, 'みせ', condition=(0, 3))),
        (layout_record(0, 0, 10, 2, 'しゅつげき'),),
        (layout_record(0, 0, 25, 3, 'きりかえ'),),
        (layout_record(0, 0, 11, 4, 'へんせい'),),
    )
    out = b''.join(struct.pack('<I', len(records)) + b''.join(records)
                   for records in lists)
    out += struct.pack('<I', 7)  # the word after the fifth list names a following record
    return out


def build_container(run, section):
    header = bytearray(0x120)
    header[0:4] = b'SDTS'
    struct.pack_into('<I', header, 4, 1)
    struct.pack_into('<I', header, 8, TAG)
    payload_end = RUN_START + len(run)
    struct.pack_into('<I', header, 0x14, payload_end - 0xA8)
    for index in range(35):
        struct.pack_into('<I', header, 0x1C + index * 4, RUN_START - 0xA8)
    name = utf16('srpgfixture')
    struct.pack_into('<I', header, 0xF0, len(name))
    header[0xF4:0xF4 + len(name)] = name
    return bytes(header) + b'\x00' * (RUN_START - len(header)) + run + section


def build_section(blocks):
    plain = bytearray(MATERIAL)
    plain += struct.pack('<I', LEAD)
    assert len(plain) == 0x14
    for block in blocks:
        plain += block
    plain = bytes(plain)
    return plain, rc4(bytes.fromhex(DYNAMIC_KEY_HEX), plain)


def fixture_blocks(ui_extra=0):
    blocks = [page_block(), project_block()]
    for _ in range(1 + ui_extra):
        blocks.append(ui_block())
    blocks.append(command_layout_block())
    return blocks


class TestSrpgstudioExtraction(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-srpgstudio-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_game(self, run=None, blocks=None):
        run = build_run() if run is None else run
        blocks = fixture_blocks() if blocks is None else blocks
        plain, cipher = build_section(blocks)
        container = build_container(run, cipher)
        root = self.tmp / 'game'
        root.mkdir(parents=True, exist_ok=True)
        (root / 'data.dts').write_bytes(container)
        (root / 'system.dat').write_bytes(b'SDAT' + struct.pack('<I', 0) + MATERIAL)
        return root, plain

    def test_srpgstudio_extract_reads_script_units_and_project_texts(self):
        root, plain = self.make_game()
        units = srpgstudio_localization.extract_units(root)
        prefix = 'srpgstudio:data.dts'

        def literal(unit, needle, source):
            return f'{prefix}#js:{unit}@{2 * source.index(needle):x}'

        expected = [
            (literal(BASE_UNIT, "'こんにちは'", BASE_SOURCE), 'こんにちは'),
            (literal(BASE_UNIT, "'\\u3053\\u3093'", BASE_SOURCE), 'こん'),
            (literal(BASE_UNIT, '"二重', BASE_SOURCE), '二重 "引用" です'),
            (literal(TITLE_UNIT, "'第一章'", TITLE_SOURCE), '第一章'),
            (f'{prefix}#rec:{plain.index(utf16("はじめまして")) - 4:x}', 'はじめまして'),
            (f'{prefix}#rec:{plain.index(utf16("第一話")) - 4:x}', '第一話'),
            (f'{prefix}#project:window_title', 'テスト見出し'),
            (f'{prefix}#project:game_title', 'テスト題名'),
            (f'{prefix}#project:voice_category_name', 'ボイス'),
            (f'{prefix}#textui:ui:cursor_one', '見出し一'),
            (f'{prefix}#textui:ui:logo_frame', '見出し二'),
            (f'{prefix}#textui:window_default', '見出し三'),
            (f'{prefix}#textui:chapter_frame', '見出し四'),
            (f'{prefix}#cmd:0:0', 'めにゅー一'),
            (f'{prefix}#cmd:0:1', 'めにゅー二'),
            (f'{prefix}#cmd:0:2', 'おわる'),
            (f'{prefix}#cmd:1:0', 'たたかう'),
            (f'{prefix}#cmd:1:1', 'みせ'),
            (f'{prefix}#cmd:2:0', 'しゅつげき'),
            (f'{prefix}#cmd:3:0', 'きりかえ'),
            (f'{prefix}#cmd:4:0', 'へんせい'),
        ]
        self.assertEqual(expected, units)
        keys = [key for key, _ in units]
        self.assertEqual(len(keys), len(set(keys)), '抽出的 key 必须唯一')
        sources = [text for _, text in units]
        for rejected, why in (
                ('コメント', '行注释里的引号不是字面量'),
                ('ブロック', '块注释里的引号不是字面量'),
                ('ABC %d', '纯 ASCII 模板不入表')):
            self.assertNotIn(rejected, sources, why)
        census = srpgstudio_localization.store_census(root)
        self.assertEqual(3, census.records)
        self.assertEqual(2, census.js_units)
        self.assertEqual(1, census.png_records)
        self.assertEqual(units, srpgstudio_localization.extract_units(root))

    def test_srpgstudio_extract_truncated_store_fails_by_name(self):
        root, _ = self.make_game()
        container = (root / 'data.dts').read_bytes()
        # The copy is cut inside the declared store run: its header still names
        # the full run end, so the walk cannot align.
        (root / 'data.dts').write_bytes(container[:RUN_START + 24])
        with self.assertRaisesRegex(RuntimeError, 'before the declared payload end') as caught:
            srpgstudio_localization.extract_units(root)
        self.assertIn('data.dts', str(caught.exception))

    def test_srpgstudio_extract_record_length_overflow_fails_by_name(self):
        root, _ = self.make_game(run=build_run_inflating_last_record())
        with self.assertRaisesRegex(
                RuntimeError, 'runs past the store run end') as caught:
            srpgstudio_localization.extract_units(root)
        self.assertIn('img\\\\logo.png', str(caught.exception))

    def test_srpgstudio_extract_ambiguous_ui_tables_fail_by_name(self):
        root, _ = self.make_game(blocks=fixture_blocks(ui_extra=1))
        with self.assertRaisesRegex(
                RuntimeError, 'structurally complete UI/text-UI table pairs'):
            srpgstudio_localization.extract_units(root)

    def test_srpgstudio_extract_missing_key_copy_fails_by_name(self):
        root, _ = self.make_game()
        (root / 'system.dat').unlink()
        with self.assertRaisesRegex(RuntimeError, 'needs the record key copy'):
            srpgstudio_localization.extract_units(root)

    def test_srpgstudio_rc4_matches_the_standard_vector_and_the_dynamic_key(self):
        # ARC4 "Key"/"Plaintext" is the published test vector; the derived key is
        # the one `crypto.rs` recovers for `_dynamic`.
        self.assertEqual('bbf316e8d940af0ad3',
                         srpgstudio_localization._xor_keystream(
                             b'Key', b'Plaintext').hex())
        self.assertEqual(DYNAMIC_KEY_HEX,
                         srpgstudio_localization.DYNAMIC_KEY.hex())


class TestSrpgstudioRealDirectory(unittest.TestCase):
    """真实目录只读核对：255 JS / 274 记录（06 域 census），UI/textUI 30+42，
    命令布局五表 10/23/21/21/2（共 77 条）。"""

    def test_srpgstudio_extract_real_directory_matches_the_frozen_census(self):
        if not GAME:
            self.skipTest('PC2A_SRPGSTUDIO_GAME 未设置：SRPG Studio 真实目录 census 跳过')
        root = Path(GAME)
        container = root / 'data.dts'
        if not container.is_file():
            self.fail(f'PC2A_SRPGSTUDIO_GAME={root} 下没有 data.dts')
        before = (container.stat().st_size, container.stat().st_mtime_ns)
        census = srpgstudio_localization.store_census(root)
        units = srpgstudio_localization.extract_units(root)
        after = (container.stat().st_size, container.stat().st_mtime_ns)
        self.assertEqual(before, after, '抽取改写了 data.dts')
        self.assertEqual(REAL_STORE_RECORDS, census.records)
        self.assertEqual(REAL_JS_UNITS, census.js_units)
        self.assertEqual(REAL_PNG_RECORDS, census.png_records)
        self.assertGreaterEqual(census.run_start, 0x120)
        keys = [key for key, _ in units]
        self.assertEqual(len(keys), len(set(keys)), '抽出的 key 必须唯一')
        self.assertTrue(all(key.startswith('srpgstudio:data.dts#') for key in keys))
        kinds = {}
        for key in keys:
            kinds[key.split('#', 1)[1].split(':', 1)[0]] = kinds.get(
                key.split('#', 1)[1].split(':', 1)[0], 0) + 1
        self.assertEqual(REAL_TEXT_UI_RECORDS, kinds.get('textui', 0))
        self.assertGreaterEqual(kinds.get('js', 0), REAL_JS_UNITS)
        self.assertGreaterEqual(kinds.get('rec', 0), 1, '事件页标签流必须给出记录文本')
        self.assertIn('srpgstudio:data.dts#project:window_title', keys)
        self.assertIn('srpgstudio:data.dts#project:game_title', keys)
        self.assertIn('srpgstudio:data.dts#textui:ui:mapcursor', keys)
        self.assertIn('srpgstudio:data.dts#textui:default_window', keys)
        # 命令布局：五表按 CommandLayoutType 计 10/23/21/21/2，键是
        # `#cmd:<layout>:<index>`；TITLE 表第一条与结束项必须在场（09.4 的
        # title/menu 面就落在前两条上）。
        self.assertEqual(REAL_COMMAND_LAYOUT_RECORDS, kinds.get('cmd', 0))
        layout_counts = [0] * len(REAL_COMMAND_LAYOUT_LISTS)
        for key in keys:
            if '#cmd:' in key:
                layout, index = key.split('#cmd:', 1)[1].split(':')
                self.assertTrue(index.isascii() and index.isdigit(), f'索引不是十进制：{key}')
                layout_counts[int(layout)] += 1
        self.assertEqual(list(REAL_COMMAND_LAYOUT_LISTS), layout_counts)
        self.assertIn('srpgstudio:data.dts#cmd:0:0', keys)
        self.assertIn('srpgstudio:data.dts#cmd:0:1', keys)
        self.assertIn('srpgstudio:data.dts#cmd:0:9', keys)
        by_key = dict(units)
        self.assertTrue(by_key['srpgstudio:data.dts#project:window_title'])
        self.assertTrue(by_key['srpgstudio:data.dts#project:game_title'])
        self.assertTrue(by_key['srpgstudio:data.dts#cmd:0:0'])
        self.assertTrue(by_key['srpgstudio:data.dts#cmd:0:1'])


if __name__ == '__main__':
    unittest.main()

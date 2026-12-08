"""09.1a：Aoi 引擎只读文本抽取（`aoi_localization.extract_units`）。

正锚：test_aoi_extract_reads_box_text_operands；
负锚：test_aoi_extract_unknown_opcode_fails_by_name。

夹具手工合成 `*.vfs` -> `AOIBOX8` -> `AOIEV8` 形状（GBK / Shift-JIS / ASCII
各一脚本），不含任何游戏数据。真实目录经 `PC2A_AOI_GAME` 三态门控：未设具名
skip，设了则只读核对 19 归档 / 10,599 条目 / 40 BOX / 352 脚本 / 81,242 指令
census（03.1 实测），不符具名 fail。
"""
import hashlib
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

import aoi_localization  # noqa: E402

GAME_ENV = 'PC2A_AOI_GAME'

# 03.1 census（crysirror-aoi `examples/aoi_census.rs`，只读实测）
REAL_ARCHIVES = 19
REAL_ENTRIES = 10599
REAL_BOXES = 40
REAL_SCRIPTS = 352
REAL_INSTRUCTIONS = 81242
REAL_STRINGS = 41386
REAL_UNITS = 41543
REAL_ENCODINGS = {'gbk': 299, 'ascii': 53}


def text(index):
    """One ``0x04`` string reference."""
    return b'\x04' + struct.pack('<H', index)


def line(index):
    return b'\x30' + text(index)


ABSENT = b'\x01'


def script(code, strings, declared=None):
    """An ``AOIEV8`` payload: header + code section + NUL-separated heap."""
    count = len(strings) if declared is None else declared
    heap = b''.join(raw + b'\x00' for raw in strings)
    return b'AOIEV8\x00\x00' + struct.pack('<II', len(code), count) + code + heap


def box(entries):
    """An ``AOIBOX8`` container with XOR-``0x5F`` bodies."""
    offset = 16 + 24 * len(entries)
    directory = b''
    bodies = b''
    for name, body in entries:
        blob = bytes(byte ^ 0x5F for byte in body)
        directory += (name.encode('ascii').ljust(16, b'\x00')
                      + struct.pack('<II', offset, len(blob)))
        offset += len(blob)
        bodies += blob
    return (b'AOIBOX8\x00' + struct.pack('<I', len(entries)) + b'\x00' * 4
            + directory + bodies)


def vfs(boxes):
    """A ``VF`` archive (version ``0x101``, stride 32) holding the boxes."""
    stride = 32
    offset = 16 + stride * len(boxes)
    table = b''
    payload = b''
    for name, body in boxes:
        table += (name.encode('ascii').ljust(19, b'\x00')
                  + struct.pack('<III', offset, len(body), len(body)) + b'\x00')
        offset += len(body)
        payload += body
    total = 16 + len(table) + len(payload)
    return (b'VF' + struct.pack('<HHH', 0x101, len(boxes), stride)
            + struct.pack('<II', 16 + len(table), total) + table + payload)


PROMPT = '　要看ＯＰ么？'
SPEAKER = 'クー'
CHOICE = '選んで'
STATUS = '状態です'
SECOND_BOX_LINE = 'ソあ'


def pro00_script():
    """GBK heap: line, speaker + voice, option and status operands."""
    strings = [
        PROMPT.encode('gbk'),
        SPEAKER.encode('gbk'),
        b'!EA0773',
        'はい'.encode('gbk'),
        STATUS.encode('gbk'),
        b'ASCII ONLY',
        '%d 件'.encode('gbk'),
        CHOICE.encode('gbk'),
    ]
    code = b''.join((
        b'\x05',                                          # unit 0
        line(0),                                          # unit 1 probe row
        b'\x32' + text(1) + text(2),                      # unit 2 speaker
        b'\x32' + text(3) + ABSENT,                       # unit 3 speaker
        b'\x33' + struct.pack('<I', 0) + text(7) + ABSENT + ABSENT,  # unit 4
        b'\x81' + text(4),                                # unit 5 status
        line(5),                                          # unit 6 ASCII: filtered
        line(6),                                          # unit 7 template: filtered
        b'\x06',                                          # unit 8
        b'\x06',                                          # unit 9
    ))
    return script(code, strings)


def ev0002_script():
    """Shift-JIS heap: a half-width kana string rejects GBK for the script."""
    strings = [b'\x83\x5c\x82\xa0', b'\xb1']
    code = b'\x30' + text(0) + b'\x06'
    return script(code, strings)


def open00_script():
    """ASCII heap: the codec decision records ``ascii`` and no unit is emitted."""
    return script(b'\x30' + text(0) + b'\x06', [b'OPEN'])


EXPECTED_UNITS = [
    ('aoi:pro00.txt#1', PROMPT),
    ('aoi:pro00.txt#2', SPEAKER),
    ('aoi:pro00.txt#3', 'はい'),
    ('aoi:pro00.txt#4', CHOICE),
    ('aoi:pro00.txt#5', STATUS),
    ('aoi:ev0002.txt#0', SECOND_BOX_LINE),
]


def default_payload():
    return vfs([
        ('pro.box', box([('pro00.txt', pro00_script())])),
        ('ev.box', box([('ev0002.txt', ev0002_script()),
                        ('open00.txt', open00_script())])),
    ])


def tree_hash(root):
    digest = hashlib.sha256()
    for path in sorted(p for p in Path(root).rglob('*') if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode('utf-8'))
        digest.update(path.read_bytes())
    return digest.hexdigest()


class TestAoiExtraction(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-aoi-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_game(self, payload=None):
        root = self.tmp / 'game'
        root.mkdir(parents=True, exist_ok=True)
        (root / 'game.vfs').write_bytes(default_payload() if payload is None else payload)
        return root

    def test_aoi_extract_reads_box_text_operands(self):
        root = self.make_game()
        before = tree_hash(root)
        units = aoi_localization.extract_units(root)
        self.assertEqual(EXPECTED_UNITS, units)
        self.assertEqual(before, tree_hash(root), 'extraction must stay read-only')
        self.assertEqual(units, aoi_localization.extract_units(root))
        keys = [key for key, _ in units]
        self.assertEqual(len(keys), len(set(keys)))
        report = aoi_localization.census(root)
        self.assertEqual(1, report['vfs_archives'])
        self.assertEqual(2, report['boxes'])
        self.assertEqual(3, report['scripts'])
        self.assertEqual(14, report['instructions'])
        self.assertEqual(11, report['strings'])
        self.assertEqual(len(EXPECTED_UNITS), report['units'])
        self.assertEqual({
            'game.vfs/pro.box/pro00.txt': 'gbk',
            'game.vfs/ev.box/ev0002.txt': 'shift_jis',
            'game.vfs/ev.box/open00.txt': 'ascii',
        }, report['encodings'])

    def test_aoi_extract_unknown_opcode_fails_by_name(self):
        payload = vfs([('pro.box', box([('bad.txt', script(b'\x67', []))]))])
        root = self.make_game(payload)
        with self.assertRaisesRegex(
                RuntimeError, 'opcode 0x67 is not in the AOIEV8 layout') as caught:
            aoi_localization.extract_units(root)
        message = str(caught.exception)
        self.assertIn('bad.txt', message)
        self.assertIn('instruction 0', message)
        self.assertIn('pc 0x0000', message)

    def test_aoi_extract_value_tag_outside_profile_fails_by_name(self):
        payload = vfs([('pro.box', box([('bad.txt', script(b'\x30\x33', []))]))])
        root = self.make_game(payload)
        with self.assertRaisesRegex(RuntimeError, 'value tag 0x33') as caught:
            aoi_localization.extract_units(root)
        self.assertIn('0x40562d', str(caught.exception))

    def test_aoi_extract_label_past_code_fails_by_name(self):
        payload = vfs([('pro.box', box([('bad.txt',
                                        script(b'\x02' + struct.pack('<I', 0x100), []))]))])
        root = self.make_game(payload)
        with self.assertRaisesRegex(RuntimeError, 'label 0x100 is past the 5 byte code'):
            aoi_localization.extract_units(root)

    def test_aoi_extract_string_index_outside_heap_fails_by_name(self):
        payload = vfs([('pro.box', box([('bad.txt',
                                        script(line(1), ['一行'.encode('gbk')]))]))])
        root = self.make_game(payload)
        with self.assertRaisesRegex(
                RuntimeError, 'string reference 1 is outside the 1 string heap'):
            aoi_localization.extract_units(root)

    def test_aoi_extract_number_text_operand_fails_by_name(self):
        payload = vfs([('pro.box', box([('bad.txt',
                                        script(b'\x30\x10' + struct.pack('<I', 3), []))]))])
        root = self.make_game(payload)
        with self.assertRaisesRegex(RuntimeError,
                                    'takes a number as its text operand'):
            aoi_localization.extract_units(root)

    def test_aoi_extract_truncated_vfs_entry_fails_by_name(self):
        payload = bytearray(default_payload())
        struct.pack_into('<I', payload, 16 + 19 + 4, 1 << 20)
        root = self.make_game(bytes(payload))
        with self.assertRaisesRegex(RuntimeError, 'game.vfs entry 0 \\(pro.box\\) ends at') \
                as caught:
            aoi_localization.extract_units(root)
        self.assertIn('past the', str(caught.exception))

    def test_aoi_extract_box_version_outside_profile_fails_by_name(self):
        payload = bytearray(box([('pro00.txt', pro00_script())]))
        payload[:8] = b'AOIBOX7\x00'
        root = self.make_game(vfs([('pro.box', bytes(payload))]))
        with self.assertRaisesRegex(RuntimeError, 'version field') as caught:
            aoi_localization.extract_units(root)
        self.assertIn('OX7', str(caught.exception))

    def test_aoi_extract_non_script_box_entry_fails_by_name(self):
        payload = vfs([('pro.box', box([('pro00.txt', b'NOTANEV8')]))])
        root = self.make_game(payload)
        with self.assertRaisesRegex(RuntimeError, 'is not an AOIEV8 payload'):
            aoi_localization.extract_units(root)

    def test_aoi_extract_string_count_mismatch_fails_by_name(self):
        payload = vfs([('pro.box', box([('bad.txt',
                                        script(b'\x06', [b'x'], declared=5))]))])
        root = self.make_game(payload)
        with self.assertRaisesRegex(RuntimeError,
                                    'declares 5 strings but the heap holds 1'):
            aoi_localization.extract_units(root)

    def test_aoi_extract_missing_archives_fails_by_name(self):
        root = self.tmp / 'empty'
        root.mkdir(parents=True, exist_ok=True)
        with self.assertRaisesRegex(RuntimeError, r'requires \*\.vfs archives'):
            aoi_localization.extract_units(root)


class TestAoiRealDirectory(unittest.TestCase):
    """真实目录只读 census：未设 `PC2A_AOI_GAME` 具名 skip，设了只读核对计数。"""

    def test_aoi_real_directory_matches_the_frozen_census(self):
        configured = os.environ.get(GAME_ENV)
        if not configured:
            self.skipTest(f'{GAME_ENV} 未设置：Aoi 真实目录 census 具名跳过')
        root = Path(configured)
        if not root.is_dir():
            self.fail(f'{GAME_ENV}={root} 不是目录：有门无目录是 Fatal，不是 Skip')
        archives = sorted(path for path in root.iterdir()
                          if path.is_file() and path.name.lower().endswith('.vfs'))
        if not archives:
            self.fail(f'{GAME_ENV}={root} 下没有 *.vfs：有门无归档是 Fatal，不是 Skip')
        before = [(path.name, path.stat().st_size, path.stat().st_mtime_ns)
                  for path in archives]
        report = aoi_localization.census(root)
        units = aoi_localization.extract_units(root)
        after = [(path.name, path.stat().st_size, path.stat().st_mtime_ns)
                 for path in archives]
        self.assertEqual(before, after, 'census must stay read-only')
        self.assertEqual(REAL_ARCHIVES, report['vfs_archives'])
        self.assertEqual(REAL_ENTRIES, report['vfs_entries'])
        self.assertEqual(REAL_BOXES, report['boxes'])
        self.assertEqual(REAL_SCRIPTS, report['scripts'])
        self.assertEqual(REAL_INSTRUCTIONS, report['instructions'])
        self.assertEqual(REAL_STRINGS, report['strings'])
        self.assertEqual(REAL_UNITS, report['units'])
        self.assertEqual(REAL_UNITS, len(units))
        encodings = {}
        for encoding in report['encodings'].values():
            encodings[encoding] = encodings.get(encoding, 0) + 1
        self.assertEqual(REAL_ENCODINGS, encodings)
        # 03.13/09 D5 的 pro00 OP 询问行与两项选择（指令序号零基）
        self.assertEqual(('aoi:pro00.txt#48', PROMPT),
                         next(row for row in units if row[0] == 'aoi:pro00.txt#48'))
        self.assertEqual(['aoi:pro00.txt#46', 'aoi:pro00.txt#47'],
                         [key for key, _ in units if key in (
                             'aoi:pro00.txt#46', 'aoi:pro00.txt#47')])


if __name__ == '__main__':
    unittest.main()

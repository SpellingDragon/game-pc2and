"""09.1b：Pasture 引擎只读文本池抽取（`pasture_localization.extract_units`）。

正锚：pasture_extract_rebuilds_the_utf16_pool；
负锚：pasture_extract_digest_mismatch_fails_by_name。

夹具手工合成一个 PE32 形状（`.rdata`/`.trstr` 池 + `.data` 24 B 记录流），
不含任何游戏数据。真实目录经 `PC2A_PASTURE_GAME` 三态门控：未设具名 skip，
设了则只读核对 3,642 段 / 51,997 字 census 并确认 `game.exe` 未被改写。
"""
import contextlib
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

import pasture_localization  # noqa: E402

IMAGE_BASE = 0x400000
RDATA_VA = 0x1000
TRSTR_VA = 0x2000
DATA_VA = 0x88800
DATA_SIZE = 0x740
OPTIONAL_SIZE = 0xE0
GAME = os.environ.get('PC2A_PASTURE_GAME')

# 08 域实测（changes/08-prison-adapter/tasks.md 08.10/08.15 取证命令）
REAL_EXE_SHA12 = '9c5f86d6448d'
REAL_SEGMENTS = 3642
REAL_CHARS = 51997


def utf16(text):
    return text.encode('utf-16-le') + b'\x00\x00'


class Pool:
    """A pool section payload that remembers where each fixture run landed."""

    def __init__(self):
        self.data = bytearray()
        self.at = {}

    def run(self, name, text):
        self.at[name] = len(self.data)
        self.data += utf16(text)

    def raw(self, name, payload):
        self.at[name] = len(self.data)
        self.data += payload

    def rva(self, name, base):
        return base + self.at[name]


def build_exe(rdata, trstr, data):
    """A PE32 image with `.rdata`, `.trstr` and `.data` at the frozen RVAs."""
    sections = (
        ('.rdata', RDATA_VA, rdata),
        ('.trstr', TRSTR_VA, trstr),
        ('.data', DATA_VA, data),
    )
    table_offset = 0x40 + 24 + OPTIONAL_SIZE
    payload_offset = table_offset + len(sections) * 40
    payload_offset += (-payload_offset) % 0x200
    image = bytearray(payload_offset)
    image[0:2] = b'MZ'
    struct.pack_into('<I', image, 0x3C, 0x40)
    image[0x40:0x44] = b'PE\0\0'
    struct.pack_into('<HH', image, 0x40 + 4, 0x14C, len(sections))
    struct.pack_into('<H', image, 0x40 + 20, OPTIONAL_SIZE)
    optional = 0x40 + 24
    struct.pack_into('<H', image, optional, 0x10B)
    struct.pack_into('<I', image, optional + 28, IMAGE_BASE)
    for index, (name, virtual_address, payload) in enumerate(sections):
        header = table_offset + index * 40
        image[header:header + 8] = name.encode('ascii').ljust(8, b'\0')
        struct.pack_into('<IIII', image, header + 8, len(payload),
                         virtual_address, len(payload), payload_offset)
        struct.pack_into('<I', image, header + 36, 0x40000040)
        image += payload
        payload_offset += len(payload)
    return bytes(image)


def write_record(data, rva, kind, text=None, name=None):
    offset = rva - DATA_VA
    struct.pack_into('<I', data, offset, kind)
    if name is not None:
        struct.pack_into('<I', data, offset + pasture_localization.RECORD_NAME_FIELD,
                         IMAGE_BASE + name)
    if text is not None:
        struct.pack_into('<I', data, offset + pasture_localization.RECORD_TEXT_FIELD,
                         IMAGE_BASE + text)


def fixture_payload():
    """Pool sections, record stream and the expected rows of one fixture."""
    rdata = Pool()
    # Rejected: a single character is below the pool's two-character threshold.
    rdata.run('single', 'あ')
    rdata.run('seg_a', 'そうか')
    rdata.run('seg_b', '千寻')
    # Name run read through the record pointer, not looked up as a segment.
    rdata.run('name', '我')
    # Rejected: ASCII-only literals are the separate literal census.
    rdata.run('ascii', 'DATA %d')
    # Rejected: private-use unit is outside the pool's repertoire.
    rdata.raw('foreign', 'そ'.encode('utf-16-le') + (0xE000).to_bytes(2, 'little')
              + 'か'.encode('utf-16-le') + b'\x00\x00')
    # Rejected: a run the section ends on has no terminator.
    rdata.raw('unterminated', 'かな'.encode('utf-16-le'))

    trstr = Pool()
    trstr.run('seg_c', 'はい、わかりました')

    data = bytearray(DATA_SIZE)
    rva = {
        'name': rdata.rva('name', RDATA_VA),
        'seg_a': rdata.rva('seg_a', RDATA_VA),
        'seg_b': rdata.rva('seg_b', RDATA_VA),
        'seg_c': trstr.rva('seg_c', TRSTR_VA),
    }
    pages = (
        (0x88A78, ('seg_a', 'seg_b')),
        (0x88AD8, ('seg_c',)),
        (0x88EC8, ('seg_a',)),
    )
    for page, lines in pages:
        record = page
        write_record(data, record, pasture_localization.NAME_KIND, name=rva['name'])
        for name in lines:
            record += pasture_localization.RECORD_STRIDE
            write_record(data, record, pasture_localization.TEXT_LINE_KIND, text=rva[name])
        record += pasture_localization.RECORD_STRIDE
        write_record(data, record, pasture_localization.PAGE_BOUNDARY_KIND)
    # A kana-open run inside `.data`: decoding that section as text is the
    # 839 pseudo-segments trap, so it must never become a row.
    data[0x40:0x40 + len(utf16('でーた'))] = utf16('でーた')

    expected = (
        (rva['seg_a'], 'そうか'),
        (rva['seg_b'], '千寻'),
        (rva['seg_c'], 'はい、わかりました'),
    )
    return bytes(rdata.data), bytes(trstr.data), bytes(data), expected


@contextlib.contextmanager
def admit(digest):
    """Admit one synthetic archive; `TITLE_ARCHIVES` is the only gate."""
    saved = dict(pasture_localization.TITLE_ARCHIVES)
    pasture_localization.TITLE_ARCHIVES['fixture-i386-test'] = digest
    try:
        yield
    finally:
        pasture_localization.TITLE_ARCHIVES.clear()
        pasture_localization.TITLE_ARCHIVES.update(saved)


class TestPastureExtraction(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-pasture-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_game(self, rdata, trstr, data):
        root = self.tmp / 'game'
        root.mkdir(parents=True, exist_ok=True)
        exe = build_exe(rdata, trstr, data)
        (root / pasture_localization.EXE_NAME).write_bytes(exe)
        return root, exe

    def test_pasture_extract_rebuilds_the_utf16_pool(self):
        rdata, trstr, data, expected = fixture_payload()
        root, exe = self.make_game(rdata, trstr, data)
        digest = hashlib.sha256(exe).hexdigest()
        with admit(digest):
            units = pasture_localization.extract_units(root)
        prefix = f'pasture:{digest[:12]}#seg:'
        self.assertEqual([(f'{prefix}{rva:x}', text) for rva, text in expected], units)
        rvas = [int(key.rsplit('#seg:', 1)[1], 16) for key, _ in units]
        self.assertEqual(sorted(rvas), rvas)
        pool = [text for _, text in units]
        for rejected, why in (
                ('あ', 'single character'),
                ('DATA %d', 'ASCII literal'),
                ('でーた', '.data pseudo-segment')):
            self.assertNotIn(rejected, pool, why)
        self.assertNotIn('我', pool, 'name run is below the pool threshold')
        with admit(digest):
            self.assertEqual(units, pasture_localization.extract_units(root))

    def test_pasture_extract_digest_mismatch_fails_by_name(self):
        rdata, trstr, data, _ = fixture_payload()
        root, exe = self.make_game(rdata, trstr, data)
        digest = hashlib.sha256(exe).hexdigest()
        with self.assertRaisesRegex(RuntimeError, 'unsupported Pasture title archive') as caught:
            pasture_localization.extract_units(root)
        self.assertIn(digest, str(caught.exception))
        self.assertIn(REAL_EXE_SHA12, str(caught.exception))

    def test_pasture_extract_record_pointer_outside_pool_fails_by_name(self):
        rdata, trstr, data, _ = fixture_payload()
        data = bytearray(data)
        stray = DATA_VA + 0x600
        write_record(data, pasture_localization.SCENE_PAGES[0]
                     + pasture_localization.RECORD_STRIDE, pasture_localization.TEXT_LINE_KIND,
                     text=stray)
        root, exe = self.make_game(rdata, trstr, bytes(data))
        with admit(hashlib.sha256(exe).hexdigest()):
            with self.assertRaisesRegex(RuntimeError, 'is not a pool segment') as caught:
                pasture_localization.extract_units(root)
        message = str(caught.exception)
        self.assertIn(f'{pasture_localization.SCENE_PAGES[0] + 0x18:#010x}', message)
        self.assertIn(f'{IMAGE_BASE + stray:#010x}', message)

    def test_pasture_extract_foreign_image_fails_by_name(self):
        root = self.tmp / 'game'
        root.mkdir(parents=True, exist_ok=True)
        exe = b'MZ' + bytes(0x3E) + b'not a PE image'
        (root / pasture_localization.EXE_NAME).write_bytes(exe)
        with admit(hashlib.sha256(exe).hexdigest()):
            with self.assertRaisesRegex(RuntimeError, 'missing PE signature'):
                pasture_localization.extract_units(root)

    def test_pasture_missing_exe_fails_by_name(self):
        root = self.tmp / 'empty'
        root.mkdir(parents=True, exist_ok=True)
        with self.assertRaisesRegex(RuntimeError, 'requires .*game.exe'):
            pasture_localization.extract_units(root)


class TestPastureRealDirectory(unittest.TestCase):
    """真实目录只读核对：3,642 段 / 51,997 字（08 域实测 census）。"""

    def test_pasture_extract_real_directory_matches_the_frozen_census(self):
        if not GAME:
            self.skipTest('PC2A_PASTURE_GAME 未设置：Pasture 真实目录 census 跳过')
        root = Path(GAME)
        exe = root / pasture_localization.EXE_NAME
        if not exe.is_file():
            self.fail(f'PC2A_PASTURE_GAME={root} 下没有 game.exe')
        before = (exe.stat().st_size, exe.stat().st_mtime_ns)
        units = pasture_localization.extract_units(root)
        after = (exe.stat().st_size, exe.stat().st_mtime_ns)
        self.assertEqual(before, after, '抽取改写了 game.exe')
        self.assertEqual(REAL_SEGMENTS, len(units))
        self.assertEqual(REAL_CHARS, sum(len(text) for _, text in units))
        self.assertEqual(REAL_SEGMENTS, len({key for key, _ in units}))
        self.assertTrue(all(key.startswith(f'pasture:{REAL_EXE_SHA12}#seg:')
                            for key, _ in units))
        rvas = [int(key.rsplit('#seg:', 1)[1], 16) for key, _ in units]
        self.assertEqual(sorted(rvas), rvas)


if __name__ == '__main__':
    unittest.main()

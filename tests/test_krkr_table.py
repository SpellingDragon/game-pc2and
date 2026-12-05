import importlib.util
import struct
import sys
import zlib
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

SPEC = importlib.util.spec_from_file_location('krkr_localization', SCRIPTS / 'krkr_localization.py')
krkr = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(krkr)

SAMPLE = '''*start
[CH_NAME_W name = "菜奈美"]
こんにちは、元気ですか？[r]
[link target=*choice]はい[endlink]
前[r]後
[iscript]
var x = 1; // コメント
[endscript]
[title name="タイトル"]
'''.encode('cp932')


def make_xp3(path, entries):
    out = bytearray(krkr.XP3_MAGIC + struct.pack('<Q', 23) + struct.pack('<I', 1)
                    + b'\x80' + b'\x00' * 8 + b'\x00' * 8)
    records = []
    for name, data, compressed in entries:
        adler = zlib.adler32(data) & 0xFFFFFFFF
        if compressed:
            stored = zlib.compress(data, 9)
            flags = 1
        else:
            stored = data
            flags = 0
        offset = len(out)
        out += stored
        records.append((name, data, flags, offset, len(stored), adler))
    table = bytearray()
    for name, data, flags, offset, stored, adler in records:
        encoded = name.encode('utf-16-le')
        chunk = struct.pack('<IQQH', 0x80000000, len(data), len(data), len(encoded) // 2) + encoded
        body = b'info' + struct.pack('<Q', len(chunk)) + chunk
        chunk = struct.pack('<IQQQ', flags, offset, len(data), stored)
        body += b'segm' + struct.pack('<Q', len(chunk)) + chunk
        body += b'adlr' + struct.pack('<Q', 4) + struct.pack('<I', adler)
        table += b'File' + struct.pack('<Q', len(body)) + body
    table_at = len(out)
    out += b'\x00' + struct.pack('<Q', len(table)) + table
    struct.pack_into('<Q', out, 32, table_at)
    Path(path).write_bytes(out)


class KrkrLocalizationTests(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-krkr-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        make_xp3(self.tmp / 'data.xp3', [
            ('scenario/sample.ks', SAMPLE, True),
            ('data.bin', b'raw-entry', False),
        ])

    def test_extract_units_finds_lines_choices_and_attributes(self):
        units = dict(krkr.extract_units(self.tmp))
        self.assertEqual('菜奈美', units['krkr:scenario/sample.ks#1/name'])
        self.assertEqual('こんにちは、元気ですか？', units['krkr:scenario/sample.ks#2'])
        self.assertEqual('はい', units['krkr:scenario/sample.ks#3'])
        self.assertEqual('タイトル', units['krkr:scenario/sample.ks#8/name'])
        self.assertNotIn('krkr:scenario/sample.ks#4', units)
        self.assertNotIn('krkr:scenario/sample.ks#6', units)

    def test_apply_rewrites_utf8_and_keeps_other_entries(self):
        targets = [
            SimpleNamespace(key='krkr:scenario/sample.ks#1/name', source='菜奈美', target='菜菜美'),
            SimpleNamespace(key='krkr:scenario/sample.ks#2', source='こんにちは、元気ですか？',
                            target='你好，最近还好吗？'),
            SimpleNamespace(key='krkr:scenario/sample.ks#3', source='はい', target='是'),
            SimpleNamespace(key='krkr:scenario/sample.ks#8/name', source='タイトル', target='标题'),
        ]
        report = krkr.apply_table(self.tmp, SimpleNamespace(entries=targets))
        self.assertEqual(1, report['scripts'])
        archive = krkr.Xp3Archive(self.tmp / 'data.xp3')
        script = archive.read(next(e for e in archive.entries if e.name == 'scenario/sample.ks'))
        self.assertEqual(b'raw-entry', archive.read(
            next(e for e in archive.entries if e.name == 'data.bin')))
        text = script.decode('utf-8')
        self.assertIn('name = "菜菜美"', text)
        self.assertIn('你好，最近还好吗？[r]', text)
        self.assertIn('[link target=*choice]是[endlink]', text)
        self.assertIn('name="标题"', text)
        self.assertIn('前[r]後', text)
        self.assertIn('var x = 1; // コメント', text)
        self.assertNotIn('こんにちは', text)

    def test_apply_rejects_source_drift(self):
        targets = [SimpleNamespace(key='krkr:scenario/sample.ks#2', source='wrong', target='译文')]
        with self.assertRaisesRegex(RuntimeError, 'source drift'):
            krkr.apply_table(self.tmp, SimpleNamespace(entries=targets))

    def test_layout_and_studio_detection(self):
        spec = importlib.util.spec_from_file_location('pc2android', SCRIPTS / 'pc2android.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual('crysirror', module.detect_engine(self.tmp))
        self.assertTrue(module.krkr_layout(self.tmp))
        studio = importlib.util.spec_from_file_location('studio_options', SCRIPTS / 'studio_options.py')
        options = importlib.util.module_from_spec(studio)
        studio.loader.exec_module(options)
        ids = [option['id'] for option in options.build_options({'engine': 'crysirror', 'krkr': True})]
        self.assertIn('localization', ids)


if __name__ == '__main__':
    unittest.main()

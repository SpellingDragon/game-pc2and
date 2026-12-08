"""Artemis `pf8` read-only text extraction (09.1d).

The fixture is synthesised here, never a game file: a `pf8` volume is a header
(`pf8`, `u32` index size, `u32` entry count), the index (entry-count word,
records, the auxiliary block) and the payloads XORed with the repeating 20-byte
pad `SHA-1(index)`. Building one needs no engine asset, and the builder below is
the only place the format is written down in this test.

The real-directory check is gated by `PC2A_ARTEMIS_GAME`: unset is a named skip,
set is a read-only census that must match `docs/native-api/artemis.md`
(§Script containers) and the 07.8 used surface, otherwise it fails by name.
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
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import artemis_localization  # noqa: E402

PAD_LEN = 20
VOLUMES = ('root.pfs', 'root.pfs.000', 'root.pfs.001', 'root.pfs.002')

#: A scene table with every collected form: a message body (one and split over
#: lines), a speaker `name`, a `select` option `text`, an ASCII-only message the
#: contract drops, and a `cond` expression that is an id, not text.
AST = '''ast = {
    {
        {"bg", file = "bg01a", id = 3, path = ":bg/"},
        {"text"}
    },
    {
        name = {"name", name = "由乃"},
        {"「おはよう、先輩。」"}
    },
    {
        {"一行目",
         {"rt2"},
         "二行目"}
    },
    {
        {"select", file = "map_umi", text = "祐未"}
    },
    {
        {"excall", cond = "f.祐未フラグ==1", file = "02_yumi_01"}
    },
    {
        {"Accept"}
    },
    label = { main = 1 },
}
'''

AST_EXPECTED = [
    ('artemis:script/a.ast#7:1', '由乃'),
    ('artemis:script/a.ast#8:1', '「おはよう、先輩。」'),
    ('artemis:script/a.ast#11:1', '一行目'),
    ('artemis:script/a.ast#13:1', '二行目'),
    ('artemis:script/a.ast#16:1', '祐未'),
]
#: The `.002` patch volume stores `script/a.ast` again with CRLF; its payload
#: must win while the entry keeps its first-appearance position.
PATCH = ('ast = {\r\n    {\r\n        name = {"name", name = "雅也"},\r\n'
         '        {"「置き換え。」"}\r\n    },\r\n}\r\n')
PATCH_EXPECTED = [
    ('artemis:script/a.ast#3:1', '雅也'),
    ('artemis:script/a.ast#4:1', '「置き換え。」'),
]
SECOND_AST = '''ast = {
    {
        {"「二本目。」"}
    },
}
'''
SECOND_EXPECTED = [('artemis:script/b.ast#3:1', '「二本目。」')]
#: A script whose Japanese sits only in a comment, CP932 like the two retail
#: `.ipt` files; its code is ASCII and it carries no unit.
CP932_IPT = '-- メニュー配置\nlocal t = { a = "0,0,648,56" }\n'


def _xor(data, pad):
    if not data:
        return b''
    key = (pad * (len(data) // PAD_LEN + 1))[:len(data)]
    return (int.from_bytes(data, 'big') ^ int.from_bytes(key, 'big')).to_bytes(len(data), 'big')


def build_volume(entries):
    """Return one `pf8` volume: ``[(name, payload)]`` -> archive bytes."""
    count = len(entries)
    record_bytes = sum(4 + len(name) + 12 for name, _ in entries)
    auxiliary = (count + 1) * 8 + 8
    index_size = 4 + record_bytes + auxiliary
    offset = 7 + index_size
    records = b''
    for name, payload in entries:
        records += struct.pack('<I', len(name)) + name.encode('ascii')
        records += struct.pack('<III', 0, offset, len(payload))
        offset += len(payload)
    index = struct.pack('<I', count) + records + struct.pack('<II', count + 1, 34)
    index += b'\x00' * ((count + 1) * 8)
    assert len(index) == index_size, (len(index), index_size)
    pad = hashlib.sha1(index).digest()
    # The pad restarts at every entry's first byte, so each payload is
    # obfuscated on its own.
    body = b''.join(_xor(payload, pad) for _, payload in entries)
    return b'pf8' + struct.pack('<I', index_size) + index + body


class ArtemisFixture(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-artemis-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / 'game'

    def write_volume(self, name, entries):
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / name
        path.write_bytes(build_volume(entries))
        return path

    def write_pack(self, patch=True):
        scripts = [
            ('script\\a.ast', AST.encode('utf-8')),
            ('script\\b.ast', SECOND_AST.encode('utf-8')),
            ('system\\x.ipt', CP932_IPT.encode('cp932')),
            # A CJK label in framework code: counted as an unscanned gap, never
            # published as a unit (the scan covers `.ast` only).
            ('system\\init.lua', 'local m = { title = "セーブ" }\n'.encode('utf-8')),
        ]
        self.write_volume('root.pfs', scripts)
        self.write_volume('root.pfs.000', [('image\\bg\\bg01a.png', b'\x89PNG\r\n\x1a\n')])
        self.write_volume('root.pfs.001', [('sound\\se_01.ogg', b'OggS' + b'\x00' * 12)])
        if patch:
            self.write_volume('root.pfs.002', [('script\\a.ast', PATCH.encode('utf-8'))])
        else:
            self.write_volume('root.pfs.002', [])
        return self.root

    def tree_state(self):
        return {
            path.relative_to(self.root).as_posix(): (path.stat().st_size, path.stat().st_mtime_ns)
            for path in sorted(self.root.rglob('*')) if path.is_file()
        }


class TestArtemisExtraction(ArtemisFixture):

    def test_artemis_extract_reads_inline_ast_text(self):
        """Positive anchor: inline `.ast` text, speaker/option strings, patch order."""
        root = self.write_pack()
        before = self.tree_state()
        units = artemis_localization.extract_units(root)
        self.assertEqual(PATCH_EXPECTED + SECOND_EXPECTED, units)
        # The overridden payload wins and keeps the first-appearance position;
        # `b.ast` follows it, and the ASCII-only and `cond` strings are absent.
        self.assertEqual([key for key, _ in units], sorted({key for key, _ in units}))
        self.assertNotIn('「おはよう、先輩。」', [source for _, source in units])
        self.assertNotIn('f.祐未フラグ==1', [source for _, source in units])
        self.assertNotIn('Accept', [source for _, source in units])
        self.assertTrue(all(key.startswith('artemis:') for key, _ in units))
        # Read-only: no byte or timestamp of the pack moved.
        self.assertEqual(before, self.tree_state())

    def test_artemis_extract_reads_unpatched_ast_text(self):
        """Without the patch volume the first volume's own strings are the units."""
        root = self.write_pack(patch=False)
        units = artemis_localization.extract_units(root)
        self.assertEqual(AST_EXPECTED + SECOND_EXPECTED, units)

    def test_artemis_extract_is_deterministic(self):
        root = self.write_pack()
        first = artemis_localization.extract_units(root)
        second = artemis_localization.extract_units(root)
        self.assertEqual(first, second)

    def test_artemis_extract_unknown_pack_version_fails_by_name(self):
        """Negative anchor: a `pf7` volume is not read as if it were `pf8`."""
        root = self.write_pack()
        path = root / 'root.pfs.001'
        data = bytearray(path.read_bytes())
        data[:3] = b'pf7'
        path.write_bytes(bytes(data))
        with self.assertRaises(artemis_localization.ArtemisPackError) as caught:
            artemis_localization.extract_units(root)
        message = str(caught.exception)
        self.assertIn('root.pfs.001', message)
        self.assertIn('pf7', message)
        self.assertIn('pf8', message)

    def test_artemis_extract_corrupt_directory_fails_by_name(self):
        """An index, directory or entry range that breaks the layout is named."""
        cases = {
            'truncated index': lambda data: data[:20],
            'entry past the volume': lambda data: data[:-4],
            'index below the auxiliary block': lambda data: (
                b'pf8' + struct.pack('<I', 4) + struct.pack('<I', 3) + data[11:]),
            'empty index': lambda data: b'pf8' + struct.pack('<I', 0) + struct.pack('<I', 1),
        }
        for label, mangle in cases.items():
            with self.subTest(label):
                root = self.write_pack()
                path = root / 'root.pfs.002'
                path.write_bytes(mangle(path.read_bytes()))
                with self.assertRaises(artemis_localization.ArtemisPackError) as caught:
                    artemis_localization.extract_units(root)
                message = str(caught.exception)
                self.assertIn('root.pfs.002', message)
                self.assertTrue(
                    any(word in message for word in ('truncated', 'past the', 'derivable',
                                                     'directory ends')),
                    message)

    def test_artemis_extract_missing_volume_fails_by_name(self):
        root = self.write_pack()
        (root / 'root.pfs.000').unlink()
        with self.assertRaises(artemis_localization.ArtemisPackError) as caught:
            artemis_localization.extract_units(root)
        self.assertIn('root.pfs.000', str(caught.exception))

    def test_artemis_extract_undecodable_ast_fails_by_name(self):
        """CP932 text outside a comment is not the declared UTF-8 form."""
        root = self.write_pack()
        self.write_volume('root.pfs.002', [
            ('script\\a.ast', 'ast = { {"日本語"} }\n'.encode('cp932')),
        ])
        with self.assertRaises(artemis_localization.ArtemisPackError) as caught:
            artemis_localization.extract_units(root)
        message = str(caught.exception)
        self.assertIn('script/a.ast', message)
        self.assertIn('UTF-8', message)

    def test_artemis_census_counts_scripts_and_cp932_comments(self):
        root = self.write_pack(patch=False)
        census = artemis_localization.census(root)
        self.assertEqual(4, census['volumes'])
        self.assertEqual(6, census['records'])
        self.assertEqual(6, census['entries'])
        self.assertEqual(0, census['overridden'])
        self.assertEqual(4, census['scripts'])
        self.assertEqual({'utf-8': 3, 'cp932-comments': 1}, census['encodings'])
        self.assertEqual(2, census['extensions']['.ast'])
        # `{"Accept"}` is an identifier-first table, so the command census counts
        # it exactly as the Rust `scan_ast_commands` does; the CJK gate keeps it
        # out of the units either way.
        self.assertEqual(
            {'text': 1, 'name': 1, 'bg': 1, 'rt2': 1, 'select': 1, 'excall': 1, 'Accept': 1},
            census['commands'])
        self.assertEqual({'cond': 1}, census['excluded_attributes'])
        self.assertEqual({'.lua': 1, '.iet': 0, '.ipt': 0}, census['unscanned_cjk'])
        self.assertEqual(2, census['pads_verified'])
        self.assertEqual(len(AST_EXPECTED + SECOND_EXPECTED), census['units'])

    def test_artemis_census_counts_patch_overrides(self):
        """A repeated name is one entry: the `.002` payload wins, the record stays counted."""
        root = self.write_pack()
        census = artemis_localization.census(root)
        self.assertEqual(7, census['records'])
        self.assertEqual(6, census['entries'])
        self.assertEqual(1, census['overridden'])
        self.assertEqual(len(PATCH_EXPECTED + SECOND_EXPECTED), census['units'])


GAME = os.environ.get('PC2A_ARTEMIS_GAME')
GATED_CENSUS = {
    'volumes': 4,
    'records': 13295,
    'entries': 13003,
    'overridden': 292,
    'scripts': 746,
    'ast_bytes': 7447910,
    'pads_verified': 4,
}
GATED_EXTENSIONS = {'.ast': 277, '.ipt': 424, '.lua': 44, '.iet': 1, '.asb': 3}


class TestArtemisRealPack(unittest.TestCase):
    """Env-gated read-only census of the installed title (no file is written).

    Reproduce with::

        PC2A_ARTEMIS_GAME=<game root> python3 -m unittest tests.test_artemis_localization

    The numbers are `docs/native-api/artemis.md` §Script containers (13,003
    unique names, 292 patch overrides, 277 `.ast` / 7,447,910 B, 746 scripts of
    which 744 are UTF-8 and 2 keep CP932 comments) and its 07.8 used surface
    (`text` 28,240 / `name` 15,518, 23 commands). `units` is the measurement of
    this extractor on the same copy (47,644); a drift there means the extraction
    rule moved, not that the game changed.
    """

    def test_artemis_real_pack_census_matches_engine_docs(self):
        if not GAME:
            self.skipTest('PC2A_ARTEMIS_GAME 未设置：真实 Artemis 目录只读 census 跳过')
        root = Path(GAME)
        volumes = [root / name for name in VOLUMES]
        before = {path.name: (path.stat().st_size, path.stat().st_mtime_ns) for path in volumes}
        census = artemis_localization.census(root)
        for key, expected in GATED_CENSUS.items():
            self.assertEqual(expected, census[key], key)
        self.assertEqual('utf-8', max(census['encodings'], key=census['encodings'].get))
        self.assertEqual({'utf-8': 744, 'cp932-comments': 2}, census['encodings'])
        for suffix, expected in GATED_EXTENSIONS.items():
            self.assertEqual(expected, census['extensions'][suffix], suffix)
        self.assertEqual(23, len(census['commands']))
        self.assertEqual(28240, census['commands']['text'])
        self.assertEqual(15518, census['commands']['name'])
        self.assertEqual(47644, census['units'])
        # Forms the extractor does not scan, counted so the gap is visible: the
        # `.lua` literals are developer notifications, `.ipt`/`.iet` hold none.
        self.assertEqual({'.ipt': 0, '.lua': 294, '.iet': 0}, census['unscanned_cjk'])
        units = artemis_localization.extract_units(root)
        self.assertEqual(47644, len(units))
        self.assertEqual(len(units), len({key for key, _ in units}))
        self.assertTrue(all(key.startswith('artemis:') for key, _ in units))
        after = {path.name: (path.stat().st_size, path.stat().st_mtime_ns) for path in volumes}
        self.assertEqual(before, after, 'the four volumes must stay byte-for-byte untouched')


if __name__ == '__main__':
    unittest.main()

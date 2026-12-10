"""05.11 anchors: one-APK asset packing for oversized game trees.

Synthetic trees only — the real 5.36GB game stays on the orchestrator's disk.
The pak format has two consumers: this module's packer (Python) and the Android
template's `MainActivity` (zstd-jni). The reference reader below mirrors the
Java checks (magic/version/count/name rules) so header drift turns red here
before it reaches a device.
"""
import importlib.util
import io
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills' / 'pc2android' / 'scripts' / 'pc2android.py'
TEMPLATE = ROOT / 'skills' / 'pc2android' / 'templates' / 'crysirror-host' / 'app' / 'build.gradle.kts'
MAGIC = b'PC2APAK1'

try:
    import zstandard
except ImportError:  # pragma: no cover - environment probe
    zstandard = None


def load_module():
    spec = importlib.util.spec_from_file_location('pc2android_asset_pack', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PakError(RuntimeError):
    pass


def read_exact(handle, count):
    data = handle.read(count)
    if len(data) != count:
        raise PakError('pak header is truncated')
    return data


def decode_payload(payload):
    if zstandard is not None:
        with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(payload)) as reader:
            return reader.read()
    executable = shutil.which('zstd')
    if executable is None:
        raise unittest.SkipTest('no python zstandard and no zstd CLI to decode the pak')
    result = subprocess.run(
        [executable, '-dc'], input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise PakError('zstd CLI decode failed: ' + result.stderr.decode('utf-8', 'replace'))
    return result.stdout


def parse_pak(path, *, decode=True):
    """Reference reader for the header + single zstd stream; mirrors the Java checks."""
    with open(path, 'rb') as handle:
        if read_exact(handle, len(MAGIC)) != MAGIC:
            raise PakError('pak magic mismatch')
        version, count = struct.unpack('<II', read_exact(handle, 8))
        if version != 1:
            raise PakError(f'pak version unsupported: {version}')
        if count <= 0 or count > 1_000_000:
            raise PakError(f'pak entry count out of range: {count}')
        entries = []
        for _ in range(count):
            (length,) = struct.unpack('<H', read_exact(handle, 2))
            if length <= 0:
                raise PakError('pak name length out of range: 0')
            name = read_exact(handle, length).decode('utf-8')
            if '\x00' in name or '\\' in name or name.startswith('/'):
                raise PakError(f'pak name is not a relative POSIX path: {name!r}')
            if any(part in ('', '.', '..') for part in name.split('/')):
                raise PakError(f'pak name escapes the game root: {name!r}')
            (size,) = struct.unpack('<Q', read_exact(handle, 8))
            if size > 2 ** 63 - 1:
                raise PakError(f'pak entry too large: {name}')
            entries.append((name, size))
        payload = handle.read()
    if not decode:
        return entries, None
    contents = decode_payload(payload)
    result = {}
    offset = 0
    for name, size in entries:
        chunk = contents[offset:offset + size]
        if len(chunk) != size:
            raise PakError(f'pak is truncated at {name}')
        result[name] = chunk
        offset += size
    if offset != len(contents):
        raise PakError(f'pak has {len(contents) - offset} trailing bytes')
    return entries, result


class TestAssetPack(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='pc2aassetpack-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.pc2 = load_module()
        self.game = self.tmp / 'assets' / 'game'
        self.pak = self.tmp / 'assets' / 'game.pak'
        self.game.mkdir(parents=True)

    def write_tree(self):
        files = {
            '剧本/第一话.txt': ('こんにちは世界\n' * 40).encode('utf-8'),
            'audio/bgm.ogg': bytes(range(256)) * 64,
            'empty.txt': b'',
            'nested/deep/中文名.bin': bytes((index * 37) % 256 for index in range(4096)),
        }
        for relative, data in files.items():
            path = self.game / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (self.game / 'pc2android-build.txt').write_text(
            'variant=game.exe\nsaves=none:0\ntree=abc\n', encoding='utf-8')
        return files

    def test_synthetic_tree_roundtrips_through_the_pak(self):
        files = self.write_tree()
        report = self.pc2.pack_crysirror_assets(self.game, self.pak, threshold=0)
        self.assertTrue(report['packed'], report)
        self.assertEqual(len(files), report['entries'])
        self.assertEqual(sum(len(data) for data in files.values()), report['bytes'])
        self.assertTrue(self.pak.is_file())
        self.assertEqual(
            {'pc2android-build.txt'}, {path.name for path in self.game.iterdir()},
            'the build marker must stay a loose asset next to the pak')
        header_bytes = 8 + 8 + sum(2 + len(name.encode('utf-8')) + 8 for name in files)
        with open(self.pak, 'rb') as handle:
            self.assertEqual(MAGIC, handle.read(8))
            self.assertEqual((1, len(files)), struct.unpack('<II', handle.read(8)))
            handle.seek(header_bytes)
            self.assertEqual(0xFD2FB528, struct.unpack('<I', handle.read(4))[0],
                             'the payload must be a zstd frame')
        entries, contents = parse_pak(self.pak)
        self.assertEqual(sorted(files), [name for name, _ in entries])
        self.assertEqual(files, contents)

    def test_below_threshold_and_disabled_keep_the_tree(self):
        files = self.write_tree()
        total = sum(len(data) for data in files.values())
        report = self.pc2.pack_crysirror_assets(self.game, self.pak, threshold=total)
        self.assertFalse(report['packed'])
        self.assertEqual('below-threshold', report['reason'])
        self.assertFalse(self.pak.exists())
        for relative in files:
            self.assertTrue((self.game / relative).is_file(), relative)
        report = self.pc2.pack_crysirror_assets(self.game, self.pak, threshold=None)
        self.assertFalse(report['packed'])
        self.assertEqual('disabled', report['reason'])
        self.assertFalse(self.pak.exists())

    def test_empty_tree_never_packs(self):
        report = self.pc2.pack_crysirror_assets(self.game, self.pak, threshold=0)
        self.assertFalse(report['packed'])
        self.assertEqual('empty-tree', report['reason'])
        self.assertFalse(self.pak.exists())

    def test_threshold_environment_and_override_documentation(self):
        default = 3 * 1024 ** 3
        self.assertEqual(default, self.pc2.crysirror_asset_pack_threshold({}))
        self.assertEqual(4096, self.pc2.crysirror_asset_pack_threshold(
            {'PC2A_ASSET_PACK_THRESHOLD': '4096'}))
        self.assertIsNone(self.pc2.crysirror_asset_pack_threshold(
            {'PC2A_ASSET_PACK_THRESHOLD': 'off'}))
        self.assertIsNone(self.pc2.crysirror_asset_pack_threshold(
            {'PC2A_ASSET_PACK_THRESHOLD': '0'}))
        with self.assertRaisesRegex(RuntimeError, 'byte count or "off"'):
            self.pc2.crysirror_asset_pack_threshold(
                {'PC2A_ASSET_PACK_THRESHOLD': 'lots'})

    def test_cli_fallback_matches_the_python_stream(self):
        files = self.write_tree()
        with mock.patch.object(self.pc2, 'crysirror_zstandard_module', return_value=None):
            if shutil.which('zstd') is None:
                with self.assertRaisesRegex(RuntimeError, 'install python zstandard or zstd CLI'):
                    self.pc2.pack_crysirror_assets(self.game, self.pak, threshold=0)
                self.assertFalse(self.pak.exists())
                return
            report = self.pc2.pack_crysirror_assets(self.game, self.pak, threshold=0)
        self.assertTrue(report['packed'], report)
        _, contents = parse_pak(self.pak)
        self.assertEqual(files, contents)

    def test_fail_closed_when_no_zstd_is_available(self):
        self.write_tree()
        with mock.patch.object(self.pc2, 'crysirror_zstandard_module', return_value=None):
            with mock.patch.object(self.pc2.shutil, 'which', return_value=None):
                with self.assertRaises(RuntimeError) as raised:
                    self.pc2.pack_crysirror_assets(self.game, self.pak, threshold=0)
        message = str(raised.exception)
        self.assertIn('install python zstandard or zstd CLI', message)
        self.assertIn('PC2A_ASSET_PACK_THRESHOLD', message)
        self.assertFalse(self.pak.exists())
        self.assertTrue((self.game / 'empty.txt').is_file(), 'a failed pack must keep the tree')

    def test_packer_rejects_names_the_reader_would_misread(self):
        for relative in ('a/../b', '/abs', 'a\\b', '', 'x' * 70000):
            with self.assertRaises(RuntimeError, msg=relative):
                self.pc2.crysirror_pak_name(relative)
        (self.game / 'evil\\name.txt').write_bytes(b'x')
        with self.assertRaisesRegex(RuntimeError, 'backslash'):
            self.pc2.pack_crysirror_assets(self.game, self.pak, threshold=0)
        self.assertFalse(self.pak.exists())

    def test_reference_reader_rejects_malformed_headers(self):
        header = MAGIC + struct.pack('<II', 1, 1)
        cases = {
            'magic': b'PC2APAK0' + struct.pack('<II', 1, 1),
            'version': MAGIC + struct.pack('<II', 2, 1),
            'count': MAGIC + struct.pack('<II', 1, 0),
            'name-length': header + struct.pack('<H', 0),
            'truncated-name': header + struct.pack('<H', 5) + b'ab',
            'nul': header + struct.pack('<H', 3) + b'a\x00b' + struct.pack('<Q', 0),
            'absolute': header + struct.pack('<H', 4) + b'/abs' + struct.pack('<Q', 0),
            'backslash': header + struct.pack('<H', 3) + b'a\\b' + struct.pack('<Q', 0),
            'dotdot': header + struct.pack('<H', 4) + b'../x' + struct.pack('<Q', 0),
            'traversal': header + struct.pack('<H', 6) + b'a/../b' + struct.pack('<Q', 0),
        }
        for label, data in cases.items():
            path = self.tmp / f'{label}.pak'
            path.write_bytes(data)
            with self.assertRaises(PakError, msg=label):
                parse_pak(path, decode=False)

    def test_pak_extension_is_excluded_from_apk_compression(self):
        extensions = self.pc2.NO_COMPRESS_ASSET_EXTENSIONS
        self.assertIn('pak', extensions)
        self.assertEqual('json', extensions[0])
        self.assertIn('asar', extensions)
        text = TEMPLATE.read_text(encoding='utf-8')
        match = re.search(r'noCompress[^\n]*', text)
        self.assertIsNotNone(match, 'the template must declare noCompress')
        self.assertIn('"pak"', match.group(0))
        self.assertIn('com.github.luben:zstd-jni:1.5.6-8', text)

    def test_apk_size_gate_is_hard(self):
        apk = self.tmp / 'app-debug.apk'
        apk.write_bytes(b'x' * 10)
        self.assertEqual(10, self.pc2.enforce_crysirror_apk_size(apk, limit=10))
        self.assertEqual(4_290_000_000, self.pc2.CRYSIRROR_APK_SIZE_LIMIT)
        oversized = self.tmp / 'oversized.apk'
        with open(oversized, 'wb') as handle:
            handle.truncate(self.pc2.CRYSIRROR_APK_SIZE_LIMIT + 1)
        with self.assertRaises(RuntimeError) as raised:
            self.pc2.enforce_crysirror_apk_size(oversized)
        message = str(raised.exception)
        self.assertIn(str(self.pc2.CRYSIRROR_APK_SIZE_LIMIT + 1), message)
        self.assertIn('4,290,000,000', message)
        self.assertIn('4,096MiB', message)
        self.assertIn('PC2A_ASSET_PACK_THRESHOLD', message)
        oversized.unlink()


if __name__ == '__main__':
    unittest.main()

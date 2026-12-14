import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import pc2android


def _riff_chunk(tag: bytes, payload: bytes) -> bytes:
    pad = b'\x00' if len(payload) & 1 else b''
    return tag + struct.pack('<I', len(payload)) + payload + pad


def _riff_list(form: bytes, body: bytes) -> bytes:
    return _riff_chunk(b'LIST', form + body)


def build_synthetic_avi(handler: bytes = b'iv50', bi_compression: bytes = b'IV50') -> bytes:
    avih = _riff_chunk(b'avih', b'\x00' * 56)
    strh_body = b'vids' + handler + (b'\x00' * 48)
    strf_body = struct.pack('<IiiHH', 40, 64, 48, 1, 24) + bi_compression + (b'\x00' * 20)
    strl = _riff_list(b'strl', _riff_chunk(b'strh', strh_body) + _riff_chunk(b'strf', strf_body))
    hdrl = _riff_list(b'hdrl', avih + strl)
    movi = _riff_list(b'movi', b'')
    return _riff_chunk(b'RIFF', b'AVI ' + hdrl + movi)


class TestAoiIv50Transcode(unittest.TestCase):
    def test_is_iv50_avi_detects_strh_and_strf_fourcc(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            iv50_both = root / 'both.avi'
            iv50_both.write_bytes(build_synthetic_avi(b'iv50', b'IV50'))
            iv50_strf_only = root / 'strf.avi'
            iv50_strf_only.write_bytes(build_synthetic_avi(b'\x00\x00\x00\x00', b'IV50'))
            cinepak = root / 'cinepak.avi'
            cinepak.write_bytes(build_synthetic_avi(b'cvid', b'cvid'))
            not_avi = root / 'plain.avi'
            not_avi.write_bytes(b'OggS\x00\x02dummy')

            self.assertTrue(pc2android.is_iv50_avi(iv50_both))
            self.assertTrue(pc2android.is_iv50_avi(iv50_strf_only))
            self.assertFalse(pc2android.is_iv50_avi(cinepak))
            self.assertFalse(pc2android.is_iv50_avi(not_avi))
            self.assertFalse(pc2android.is_iv50_avi(root / 'missing.avi'))

    def test_transcode_replaces_iv50_with_ogv_and_keeps_cinepak(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            iv50_avi = root / 'cutscene.avi'
            iv50_avi.write_bytes(build_synthetic_avi(b'iv50', b'IV50'))
            cinepak_avi = root / 'other.avi'
            cinepak_avi.write_bytes(build_synthetic_avi(b'cvid', b'cvid'))
            seen_cmds = []

            def fake_run(cmd, **kwargs):
                seen_cmds.append(cmd)
                Path(cmd[-1]).write_bytes(b'OggS\x00\x02synthetic-theora-vorbis')
                return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')

            with mock.patch.object(pc2android.subprocess, 'run', side_effect=fake_run):
                outputs = pc2android.transcode_aoi_iv50_movies(root, ffmpeg_bin='/fake/ffmpeg')

            self.assertEqual(outputs, ['cutscene.ogv'])
            self.assertEqual(len(seen_cmds), 1)
            self.assertIn('libtheora', seen_cmds[0])
            self.assertIn('libvorbis', seen_cmds[0])
            self.assertIn('-f', seen_cmds[0])
            self.assertFalse(iv50_avi.exists())
            self.assertTrue((root / 'cutscene.ogv').is_file())
            self.assertTrue((root / 'cutscene.ogv').read_bytes().startswith(b'OggS'))
            self.assertTrue(cinepak_avi.is_file())

    def test_transcode_fails_visibly_when_ffmpeg_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            iv50_avi = root / 'cutscene.avi'
            iv50_avi.write_bytes(build_synthetic_avi(b'iv50', b'IV50'))
            with mock.patch.object(pc2android.shutil, 'which', return_value=None):
                with self.assertRaises(RuntimeError) as ctx:
                    pc2android.transcode_aoi_iv50_movies(root)
            self.assertIn('ffmpeg', str(ctx.exception))
            self.assertTrue(iv50_avi.is_file())

    def test_transcode_fails_and_cleans_tmp_on_bad_ffmpeg_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            iv50_avi = root / 'cutscene.avi'
            iv50_avi.write_bytes(build_synthetic_avi(b'iv50', b'IV50'))

            def fake_bad_magic(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b'NOT_OGG')
                return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')

            with mock.patch.object(pc2android.subprocess, 'run', side_effect=fake_bad_magic):
                with self.assertRaises(RuntimeError) as ctx:
                    pc2android.transcode_aoi_iv50_movies(root, ffmpeg_bin='/fake/ffmpeg')
            self.assertIn('OggS', str(ctx.exception))
            self.assertTrue(iv50_avi.is_file())
            self.assertFalse((root / 'cutscene.ogv').exists())
            self.assertEqual(list(root.glob('*.tmp')), [])

            def fake_fail(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b'partial')
                return subprocess.CompletedProcess(cmd, 1, stdout='', stderr='encoder error')

            with mock.patch.object(pc2android.subprocess, 'run', side_effect=fake_fail):
                with self.assertRaises(RuntimeError) as ctx:
                    pc2android.transcode_aoi_iv50_movies(root, ffmpeg_bin='/fake/ffmpeg')
            self.assertIn('encoder error', str(ctx.exception))
            self.assertTrue(iv50_avi.is_file())
            self.assertEqual(list(root.glob('*.tmp')), [])

    def test_stage_crysirror_game_invokes_aoi_iv50_transcode_without_mutating_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'src'
            dst = root / 'dst'
            src.mkdir()
            (src / 'AGS.dll').write_bytes(b'MZ')
            (src / 'box.vfs').write_bytes(b'VFS')
            (src / 'Dragon.exe').write_bytes(b'MZ')
            (src / 'opening.avi').write_bytes(build_synthetic_avi(b'iv50', b'IV50'))

            def fake_run(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b'OggS\x00\x02transcoded')
                return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')

            with mock.patch.object(pc2android.shutil, 'which', return_value='/fake/ffmpeg'), \
                    mock.patch.object(pc2android.subprocess, 'run', side_effect=fake_run):
                pc2android.stage_crysirror_game(src, dst, localize=False)

            self.assertTrue((src / 'opening.avi').is_file())
            self.assertFalse((src / 'opening.ogv').exists())
            self.assertFalse((dst / 'opening.avi').exists())
            self.assertTrue((dst / 'opening.ogv').is_file())
            self.assertTrue((dst / pc2android.CRYSIRROR_BUILD_MARKER).is_file())

    def test_real_ffmpeg_theora_vorbis_command_produces_oggs(self):
        ffmpeg = shutil.which('ffmpeg')
        if not ffmpeg:
            self.skipTest('ffmpeg not installed on PATH')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample = root / 'sample.avi'
            gen = subprocess.run(
                [
                    ffmpeg, '-nostdin', '-y',
                    '-f', 'lavfi', '-i', 'color=c=blue:s=64x48:r=10:d=0.3',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:duration=0.3',
                    '-c:v', 'rawvideo', '-c:a', 'pcm_s16le',
                    str(sample),
                ],
                capture_output=True, text=True,
            )
            self.assertEqual(gen.returncode, 0, gen.stderr)
            with mock.patch.object(pc2android, 'is_iv50_avi', return_value=True):
                outputs = pc2android.transcode_aoi_iv50_movies(root, ffmpeg_bin=ffmpeg)
            self.assertEqual(outputs, ['sample.ogv'])
            ogv = root / 'sample.ogv'
            self.assertTrue(ogv.is_file())
            self.assertGreater(ogv.stat().st_size, 100)
            self.assertTrue(ogv.read_bytes().startswith(b'OggS'))
            self.assertFalse(sample.exists())


if __name__ == '__main__':
    unittest.main()

"""Resource preprocessing: whitelist pass-through, ffmpeg in-place conversion, kept video.

Synthetic trees only. Conversions are mocked so the suite pins the command line,
the atomic replace (temp beside target, no stray files) and the failure surface;
one optional real-ffmpeg case proves a WAV body under a foreign extension is
replaced by FLAC bytes without renaming the asset.
"""
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills' / 'pc2android' / 'scripts' / 'resource_preprocess.py'


def load_module():
    spec = importlib.util.spec_from_file_location('pc2android_resource_preprocess', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestResourcePreprocess(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='pc2apreprocess-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.module = load_module()
        self.game = self.tmp / 'game'
        self.game.mkdir(parents=True)
        self.report = self.tmp / 'assets.preprocess.tsv'

    def write(self, relative, data):
        path = self.game / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def fake_converter(self, payload, returncode=0, stderr=b''):
        """Stand-in for ffmpeg: records argv and writes `payload` to the output path."""
        calls = []

        def run(command, **kwargs):
            calls.append(list(command))
            if returncode == 0:
                Path(command[-1]).write_bytes(payload)
            return subprocess.CompletedProcess(command, returncode, b'', stderr)

        return calls, run

    def names(self, directory):
        return sorted(path.name for path in directory.iterdir())

    def test_whitelisted_formats_pass_through_untouched(self):
        png = self.write('img/bg.png', b'\x89PNG\r\n\x1a\nPNGDATA')
        wav = self.write('audio/bgm.wav', b'RIFFxxxxWAVEdata')
        ttf = self.write('fonts/ui.ttf', b'\x00\x01\x00\x00TTF')
        jfif = self.write('img/photo.jfif', b'\xff\xd8\xff\xe0JFIF')
        with mock.patch.object(self.module.subprocess, 'run') as run:
            report = self.module.preprocess_assets(self.game, report_path=self.report)
        run.assert_not_called()
        self.assertEqual(b'\x89PNG\r\n\x1a\nPNGDATA', png.read_bytes())
        self.assertEqual(b'RIFFxxxxWAVEdata', wav.read_bytes())
        self.assertEqual(b'\x00\x01\x00\x00TTF', ttf.read_bytes())
        self.assertEqual(b'\xff\xd8\xff\xe0JFIF', jfif.read_bytes())
        self.assertEqual([], report['converted'])
        self.assertEqual(4, report['kept_whitelisted'])
        self.assertEqual([], report['kept_no_target'])
        self.assertEqual(0, report['ignored'])
        self.assertEqual('', self.report.read_text(encoding='utf-8'))

    def test_audio_conversion_keeps_name_and_replaces_content(self):
        source = self.write('audio/track.wma', b'WMA-BYTES')
        calls, run = self.fake_converter(b'fLaC\x00converted-audio')
        with mock.patch.dict(os.environ, {'PC2A_FFMPEG': '/fake/ffmpeg'}), \
                mock.patch.object(self.module.subprocess, 'run', side_effect=run):
            report = self.module.preprocess_assets(self.game, report_path=self.report)
        self.assertEqual([('audio/track.wma', '/fake/ffmpeg')], report['converted'])
        self.assertEqual(['track.wma'], self.names(self.game / 'audio'))
        self.assertEqual(b'fLaC\x00converted-audio', source.read_bytes())
        command = calls[0]
        self.assertEqual('/fake/ffmpeg', command[0])
        self.assertEqual(str(source), command[command.index('-i') + 1])
        self.assertEqual('error', command[command.index('-v') + 1])
        self.assertEqual('-1', command[command.index('-map_metadata') + 1])
        self.assertEqual('flac', command[command.index('-c:a') + 1])
        self.assertIn('-y', command)
        self.assertIn('-bitexact', command)
        self.assertEqual(
            'audio\taudio/track.wma\tconverted\t/fake/ffmpeg\tflac\n',
            self.report.read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg is not installed')
    def test_real_ffmpeg_converts_wav_content_under_a_foreign_name(self):
        path = self.game / 'audio' / 'track.wma'
        path.parent.mkdir(parents=True)
        with wave.open(str(path), 'wb') as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(8000)
            handle.writeframes(b'\x00\x00' * 800)
        with mock.patch.dict(os.environ):
            os.environ.pop('PC2A_FFMPEG', None)
            report = self.module.preprocess_assets(self.game, report_path=self.report)
        self.assertEqual([('audio/track.wma', shutil.which('ffmpeg'))], report['converted'])
        self.assertEqual(['track.wma'], self.names(path.parent))
        self.assertEqual(b'fLaC', path.read_bytes()[:4])
        self.assertGreater(path.stat().st_size, 4)

    def test_image_conversions_replace_content_in_place(self):
        avif = self.write('img/bg.avif', b'AVIFDATA')
        jxl = self.write('img/bg2.jxl', b'JXLDATA')
        calls, run = self.fake_converter(b'\x89PNG\r\n\x1a\nconverted-image')
        with mock.patch.dict(os.environ, {'PC2A_FFMPEG': '/fake/ffmpeg'}), \
                mock.patch.object(self.module.subprocess, 'run', side_effect=run):
            report = self.module.preprocess_assets(self.game, report_path=self.report)
        self.assertEqual(
            [('img/bg.avif', '/fake/ffmpeg'), ('img/bg2.jxl', '/fake/ffmpeg')],
            report['converted'])
        self.assertEqual(['bg.avif', 'bg2.jxl'], self.names(self.game / 'img'))
        self.assertEqual(b'\x89PNG\r\n\x1a\nconverted-image', avif.read_bytes())
        self.assertEqual(b'\x89PNG\r\n\x1a\nconverted-image', jxl.read_bytes())
        for command in calls:
            self.assertEqual('1', command[command.index('-frames:v') + 1])
        self.assertEqual(
            'image\timg/bg.avif\tconverted\t/fake/ffmpeg\tpng\n'
            'image\timg/bg2.jxl\tconverted\t/fake/ffmpeg\tpng\n',
            self.report.read_text(encoding='utf-8'))

    def test_video_is_kept_without_invoking_a_tool(self):
        movie = self.write('movie/op.mpg', b'MPEGDATA')
        with mock.patch.object(self.module.subprocess, 'run') as run:
            report = self.module.preprocess_assets(self.game, report_path=self.report)
        run.assert_not_called()
        self.assertEqual([], report['converted'])
        self.assertEqual(0, report['kept_whitelisted'])
        self.assertEqual(['movie/op.mpg'], report['kept_no_target'])
        self.assertEqual(b'MPEGDATA', movie.read_bytes())
        self.assertEqual(
            'video\tmovie/op.mpg\tkept\t\tno-whitelist-target\n',
            self.report.read_text(encoding='utf-8'))

    def test_unknown_extensions_are_ignored_and_not_reported(self):
        archive = self.write('data/game.bsa', b'BSADATA')
        with mock.patch.object(self.module.subprocess, 'run') as run:
            report = self.module.preprocess_assets(self.game, report_path=self.report)
        run.assert_not_called()
        self.assertEqual(1, report['ignored'])
        self.assertEqual([], report['converted'])
        self.assertEqual(0, report['kept_whitelisted'])
        self.assertEqual([], report['kept_no_target'])
        self.assertEqual(b'BSADATA', archive.read_bytes())
        self.assertEqual('', self.report.read_text(encoding='utf-8'))

    def test_missing_ffmpeg_fails_closed_by_name(self):
        source = self.write('audio/track.m4a', b'M4ADATA')
        with mock.patch.dict(os.environ, {'PC2A_FFMPEG': ''}), \
                mock.patch.object(self.module.shutil, 'which', return_value=None), \
                mock.patch.object(self.module.subprocess, 'run') as run:
            with self.assertRaises(RuntimeError) as raised:
                self.module.preprocess_assets(self.game, report_path=self.report)
        run.assert_not_called()
        message = str(raised.exception)
        self.assertIn('audio/track.m4a', message)
        self.assertIn('PC2A_FFMPEG', message)
        self.assertEqual(b'M4ADATA', source.read_bytes())
        self.assertEqual(['track.m4a'], self.names(self.game / 'audio'))
        self.assertFalse(self.report.exists())

    def test_converter_failure_names_the_asset_and_keeps_the_original(self):
        source = self.write('audio/track.ape', b'APEDATA')
        calls, run = self.fake_converter(
            b'', returncode=1,
            stderr=b'Invalid data found when processing input\nlast line')
        with mock.patch.dict(os.environ, {'PC2A_FFMPEG': '/fake/ffmpeg'}), \
                mock.patch.object(self.module.subprocess, 'run', side_effect=run):
            with self.assertRaises(RuntimeError) as raised:
                self.module.preprocess_assets(self.game, report_path=self.report)
        message = str(raised.exception)
        self.assertIn('audio/track.ape', message)
        self.assertIn('/fake/ffmpeg', message)
        self.assertIn('Invalid data found when processing input', message)
        self.assertIn('(exit 1)', message)
        self.assertEqual(b'APEDATA', source.read_bytes())
        self.assertEqual(['track.ape'], self.names(self.game / 'audio'))
        self.assertFalse(self.report.exists())

    def test_report_tsv_is_deterministic(self):
        self.write('video/z.mpg', b'MPEG')
        self.write('audio/b.wma', b'WMA')
        self.write('img/a.avif', b'AVIF')
        self.write('data/c.bsa', b'BSA')
        first = self.tmp / 'first.tsv'
        second = self.tmp / 'second.tsv'
        for target in (first, second):
            _, run = self.fake_converter(b'CONVERTED')
            with mock.patch.dict(os.environ, {'PC2A_FFMPEG': '/fake/ffmpeg'}), \
                    mock.patch.object(self.module.subprocess, 'run', side_effect=run):
                self.module.preprocess_assets(self.game, report_path=target)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        lines = first.read_text(encoding='utf-8').splitlines()
        self.assertEqual(['audio/b.wma', 'img/a.avif', 'video/z.mpg'],
                         [line.split('\t')[1] for line in lines])


    def test_conversion_binding_resolves_real_rules_and_rejects_invented(self):
        self.assertEqual(
            'resource_preprocess:AUDIO_CONVERSIONS:wma',
            self.module.conversion_binding('resource_preprocess:AUDIO_CONVERSIONS:wma'))
        self.assertEqual(
            'resource_preprocess:IMAGE_CONVERSIONS:avif',
            self.module.conversion_binding('resource_preprocess:IMAGE_CONVERSIONS:avif'))
        self.assertEqual(
            'transcode_aoi_iv50_movies',
            self.module.conversion_binding(
                'transcode_aoi_iv50_movies (skills/pc2android/scripts/pc2android.py)'))
        self.assertIsNone(
            self.module.conversion_binding('resource_preprocess:AUDIO_CONVERSIONS:wav'))
        self.assertIsNone(
            self.module.conversion_binding('resource_preprocess:VIDEO_EXTENSIONS:avi'))
        self.assertIsNone(
            self.module.conversion_binding('resource_preprocess:AUDIO_CONVERSIONS:'))
        self.assertIsNone(self.module.conversion_binding('nonexistent_magic_converter'))
        self.assertIsNone(self.module.conversion_binding(''))


if __name__ == '__main__':
    unittest.main()

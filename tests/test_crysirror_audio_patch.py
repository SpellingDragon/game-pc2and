import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_OUTPUT = '''pub const OUTPUT_RATE: u32 = 48_000;
pub const OUTPUT_CAPACITY: usize = OUTPUT_RATE as usize / 4;
'''
OLD_SUBMIT = '''            if !tail.iter().flatten().any(|s| s.is_finite() && *s != 0.) {
                return Ok(());
            }
        }
        self.shared.push(frames);'''
OLD_EMBEDDED = '''        let mut frames = 0u64;
        let mut pointer_activity = None;
                let now = Instant::now();
                let ms = now.duration_since(previous).as_millis().min(100) as u64;
                previous = now;'''


class CrySirrorAudioPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        output = source / 'crates/crysirror-audio/src/pcm_output.rs'
        output.parent.mkdir(parents=True)
        output.write_text(OLD_OUTPUT + OLD_SUBMIT, encoding='utf-8')
        embedded = source / 'crates/crysirror-desktop/src/app/embedded.rs'
        embedded.parent.mkdir(parents=True)
        embedded.write_text(OLD_EMBEDDED, encoding='utf-8')
        return source

    def test_audio_patch_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_audio(source)
            output = source / 'crates/crysirror-audio/src/pcm_output.rs'
            embedded = source / 'crates/crysirror-desktop/src/app/embedded.rs'
            text = output.read_text(encoding='utf-8')
            self.assertIn('OUTPUT_CAPACITY: usize = OUTPUT_RATE as usize * 2', text)
            self.assertIn('OUTPUT_START_SILENCE', text)
            self.assertIn('self.shared.push(&vec![[0.; 2]; OUTPUT_START_SILENCE]);', text)
            embedded_text = embedded.read_text(encoding='utf-8')
            self.assertIn('let mut audio_remainder_us = 0u64;', embedded_text)
            self.assertIn('as_micros().min(2_000_000)', embedded_text)
            self.assertIn('audio_remainder_us = elapsed_us % 1000;', embedded_text)
            self.assertNotIn('as_millis()', embedded_text)
            text_modified = output.stat().st_mtime_ns
            embedded_modified = embedded.stat().st_mtime_ns
            pc2android.patch_crysirror_audio(source)
            self.assertEqual(text, output.read_text(encoding='utf-8'))
            self.assertEqual(embedded_text, embedded.read_text(encoding='utf-8'))
            self.assertEqual(text_modified, output.stat().st_mtime_ns)
            self.assertEqual(embedded_modified, embedded.stat().st_mtime_ns)

    def test_prior_catchup_patch_is_upgraded_in_place(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            embedded = source / 'crates/crysirror-desktop/src/app/embedded.rs'
            embedded.write_text(
                OLD_EMBEDDED.replace('as_millis().min(100)', 'as_millis().min(2000)'),
                encoding='utf-8',
            )
            pc2android.patch_crysirror_audio(source)
            text = embedded.read_text(encoding='utf-8')
            self.assertIn('audio_remainder_us = elapsed_us % 1000;', text)
            self.assertNotIn('as_millis()', text)
            modified = embedded.stat().st_mtime_ns
            pc2android.patch_crysirror_audio(source)
            self.assertEqual(text, embedded.read_text(encoding='utf-8'))
            self.assertEqual(modified, embedded.stat().st_mtime_ns)

    def test_audio_patch_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            output = source / 'crates/crysirror-audio/src/pcm_output.rs'
            output.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_audio(source)
            self.assertEqual(output.read_text(encoding='utf-8'), 'unrelated source\n')

    def test_embedded_drift_does_not_leave_partial_output_patch(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            output = source / 'crates/crysirror-audio/src/pcm_output.rs'
            original = output.read_text(encoding='utf-8')
            embedded = source / 'crates/crysirror-desktop/src/app/embedded.rs'
            embedded.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_audio(source)
            self.assertEqual(output.read_text(encoding='utf-8'), original)

    def test_marker_collision_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_audio(source)
            embedded = source / 'crates/crysirror-desktop/src/app/embedded.rs'
            embedded.write_text(
                embedded.read_text(encoding='utf-8') + '\n' + OLD_EMBEDDED + '\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_audio(source)

    def test_source_notice_describes_audio_patch(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_audio(source)
            licenses = Path(temporary) / 'licenses'
            licenses.mkdir()

            def fake_git(command, **kwargs):
                args = tuple(command[3:])
                values = {
                    ('remote', 'get-url', 'fork'): '',
                    ('remote', 'get-url', 'origin'): 'https://github.com/xmoezzz/CrySirror.git',
                    ('rev-parse', 'HEAD'): 'a' * 40,
                    ('branch', '--show-current'): 'main',
                    ('log', '-1', '--format=%s'): 'upstream',
                    ('status', '--porcelain'): 'M crates/crysirror-audio/src/pcm_output.rs\n'
                        ' M crates/crysirror-desktop/src/app/embedded.rs',
                }
                return values[args]

            with mock.patch.object(pc2android.subprocess, 'check_output', side_effect=fake_git):
                pc2android.write_crysirror_source_notice(source, licenses)
            notice = (licenses / 'CRYIRROR-SOURCE.txt').read_text(encoding='utf-8')
            self.assertIn('larger mobile output queue', notice)
            self.assertIn('sub-millisecond frame time', notice)
            self.assertIn('two seconds of real-time audio catch-up', notice)
            self.assertIn('  - crates/crysirror-audio/src/pcm_output.rs\n', notice)
            self.assertIn('  - crates/crysirror-desktop/src/app/embedded.rs\n', notice)


if __name__ == '__main__':
    unittest.main()

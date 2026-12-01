import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_OBJECTS = '''                    let bundle = self
                        .objects
                        .get_mut(&id)
                        .unwrap()
                        .bundle
                        .as_mut()
                        .context("QLIE sound replacement needs animation")?;
'''


class CrySirrorQlieSoundFallbackPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        objects = source / 'crates/crysirror-qlie/src/adapter/objects.rs'
        objects.parent.mkdir(parents=True)
        objects.write_text(OLD_OBJECTS, encoding='utf-8')
        return source

    def test_sound_fallback_patch_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_qlie_sound_fallback(source)
            objects = source / 'crates/crysirror-qlie/src/adapter/objects.rs'
            text = objects.read_text(encoding='utf-8')
            self.assertIn(pc2android.CRYSIRROR_QLIE_SOUND_FALLBACK_MARKER, text)
            self.assertNotIn('QLIE sound replacement needs animation', text)
            modified = objects.stat().st_mtime_ns
            pc2android.patch_crysirror_qlie_sound_fallback(source)
            self.assertEqual(text, objects.read_text(encoding='utf-8'))
            self.assertEqual(modified, objects.stat().st_mtime_ns)

    def test_patch_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            objects = source / 'crates/crysirror-qlie/src/adapter/objects.rs'
            objects.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_qlie_sound_fallback(source)

    def test_patch_rejects_marker_collision(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            objects = source / 'crates/crysirror-qlie/src/adapter/objects.rs'
            objects.write_text(
                OLD_OBJECTS + '\n// ' + pc2android.CRYSIRROR_QLIE_SOUND_FALLBACK_MARKER + '\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_qlie_sound_fallback(source)


if __name__ == '__main__':
    unittest.main()

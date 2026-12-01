import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_THREAD = '''        for id in ids {
            let object = self.objects.remove(&id).unwrap();
            self.free_object(h, object)?;
        }
'''


class CrySirrorQlieSystemCleanupPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        thread = source / 'crates/crysirror-qlie/src/adapter/thread.rs'
        thread.parent.mkdir(parents=True)
        thread.write_text(OLD_THREAD, encoding='utf-8')
        return source

    def test_system_cleanup_patch_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_qlie_system_cleanup(source)
            thread = source / 'crates/crysirror-qlie/src/adapter/thread.rs'
            text = thread.read_text(encoding='utf-8')
            self.assertIn(pc2android.CRYSIRROR_QLIE_SYSTEM_CLEANUP_MARKER, text)
            self.assertNotIn('let object = self.objects.remove(&id).unwrap();', text)
            modified = thread.stat().st_mtime_ns
            pc2android.patch_crysirror_qlie_system_cleanup(source)
            self.assertEqual(text, thread.read_text(encoding='utf-8'))
            self.assertEqual(modified, thread.stat().st_mtime_ns)

    def test_patch_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            thread = source / 'crates/crysirror-qlie/src/adapter/thread.rs'
            thread.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_qlie_system_cleanup(source)

    def test_patch_rejects_marker_collision(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            thread = source / 'crates/crysirror-qlie/src/adapter/thread.rs'
            thread.write_text(
                OLD_THREAD + '\n// ' + pc2android.CRYSIRROR_QLIE_SYSTEM_CLEANUP_MARKER + '\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_qlie_system_cleanup(source)


if __name__ == '__main__':
    unittest.main()

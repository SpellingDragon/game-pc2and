import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_LAYER = '''/// Snapshots may contain snapshot draws (a captured tree that already held a
/// frozen region); renderers rasterize inner payloads first. Bounded so that
/// validation and rasterization recursion stay small.
pub const MAX_SNAPSHOT_NESTING: usize = 3;
'''


class CrySirrorSnapshotPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        layer = source / 'crates/crysirror-scene/src/layer.rs'
        layer.parent.mkdir(parents=True)
        layer.write_text(OLD_LAYER, encoding='utf-8')
        return source

    def test_snapshot_patch_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_snapshot_nesting(source)
            layer = source / 'crates/crysirror-scene/src/layer.rs'
            text = layer.read_text(encoding='utf-8')
            self.assertIn('pub const MAX_SNAPSHOT_NESTING: usize = 8;', text)
            self.assertIn('QLIE config/save', text)
            self.assertNotIn('usize = 3;', text)
            modified = layer.stat().st_mtime_ns
            pc2android.patch_crysirror_snapshot_nesting(source)
            self.assertEqual(text, layer.read_text(encoding='utf-8'))
            self.assertEqual(modified, layer.stat().st_mtime_ns)

    def test_patch_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            layer = source / 'crates/crysirror-scene/src/layer.rs'
            layer.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_snapshot_nesting(source)

    def test_patch_rejects_marker_collision(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            layer = source / 'crates/crysirror-scene/src/layer.rs'
            layer.write_text(
                OLD_LAYER + '// pub const MAX_SNAPSHOT_NESTING: usize = 8;\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_snapshot_nesting(source)


if __name__ == '__main__':
    unittest.main()

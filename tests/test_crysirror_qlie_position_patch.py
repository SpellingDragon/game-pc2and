import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_OBJECTS = '''                "?p" => {
                    let o = &self.objects[&id];
                    let mut position = o.position;
                    if o.created {
                        let layer: serde_json::Value = serde_json::from_slice(
                            &h.query_engine(self.client, EngineQuery::Layer(o.layer))?,
                        )?;
                        position[0] =
                            layer["rect"][0].as_f64().context("QLIE position query X")? as i32;
                        position[1] =
                            layer["rect"][1].as_f64().context("QLIE position query Y")? as i32;
                    }
                    for (i, value) in position.into_iter().enumerate() {
                        m.result(i, Value::Int(value));
                    }
                }'''


class CrySirrorQliePositionPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        objects = source / 'crates/crysirror-qlie/src/adapter/objects.rs'
        objects.parent.mkdir(parents=True)
        objects.write_text(OLD_OBJECTS, encoding='utf-8')
        return source

    def test_position_patch_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_qlie_position_semantics(source)
            objects = source / 'crates/crysirror-qlie/src/adapter/objects.rs'
            text = objects.read_text(encoding='utf-8')
            self.assertIn(pc2android.CRYSIRROR_QLIE_POSITION_TARGET_MARKER, text)
            self.assertNotIn('EngineQuery::Layer(o.layer)', text)
            modified = objects.stat().st_mtime_ns
            pc2android.patch_crysirror_qlie_position_semantics(source)
            self.assertEqual(text, objects.read_text(encoding='utf-8'))
            self.assertEqual(modified, objects.stat().st_mtime_ns)

    def test_patch_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            objects = source / 'crates/crysirror-qlie/src/adapter/objects.rs'
            objects.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_qlie_position_semantics(source)

    def test_patch_rejects_marker_collision(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            objects = source / 'crates/crysirror-qlie/src/adapter/objects.rs'
            objects.write_text(
                OLD_OBJECTS + '\n// ' + pc2android.CRYSIRROR_QLIE_POSITION_TARGET_MARKER + '\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_qlie_position_semantics(source)


if __name__ == '__main__':
    unittest.main()

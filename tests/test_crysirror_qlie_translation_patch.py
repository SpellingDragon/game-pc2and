import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_ADAPTER = '''pub struct QlieVm {
    text: BTreeMap<String, String>,
    objects: BTreeMap<String, Object>,
}
impl QlieVm {
    pub fn new() -> Self {
        Self {
            text: BTreeMap::new(),
            objects: BTreeMap::new(),
        }
    }
}
'''

OLD_MESSAGE = '''use crysirror_text::grid::{layout_cells_with_breaks, CellCursor, CellLayoutOptions};
//5051A4 ->4FF2B4 builds the original sixteen face/style passes.
pub(super) fn native_glyph_style() {}

fn integer(a: &[Value], i: usize, default: i32) -> Result<i32> {
    a.get(i)
        .map(Value::integer)
        .transpose()
        .map(|v| v.unwrap_or(default))
}
fn glyphs(h: &dyn HostServices, message: &mut Message, text: &str) -> Result<()> {
    Ok(())
}

impl QlieVm {
    pub(super) fn publish_message(&mut self, h: &mut dyn HostServices, id: &str) -> Result<()> {
        Ok(())
    }
    pub(super) fn message_method(&mut self) -> Result<bool> {
        match op {
            "o" | "t" | "n" => {
                let text = if op == "n" {
                    "[n]".into()
                } else if op == "t" {
                    ins.args.first().cloned().unwrap_or_default()
                } else {
                    a.first().map(Value::text).unwrap_or_default()
                };
                let layer = self.objects[id].message.as_ref().unwrap().layer;
                Ok(())
            }
        }
    }
}
'''


class CrySirrorQlieTranslationPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
        adapter.parent.mkdir(parents=True)
        adapter.write_text(OLD_ADAPTER, encoding='utf-8')
        message = source / 'crates/crysirror-qlie/src/adapter/message.rs'
        message.parent.mkdir(parents=True, exist_ok=True)
        message.write_text(OLD_MESSAGE, encoding='utf-8')
        return source

    def test_translation_patch_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_qlie_translation(source)
            adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
            message = source / 'crates/crysirror-qlie/src/adapter/message.rs'
            adapter_text = adapter.read_text(encoding='utf-8')
            message_text = message.read_text(encoding='utf-8')
            self.assertIn('translations: message::TranslationMap,', adapter_text)
            self.assertIn('translations: message::TranslationMap::default(),', adapter_text)
            self.assertIn('translations_loaded: false,', adapter_text)
            self.assertIn(pc2android.CRYSIRROR_QLIE_TRANSLATION_MARKER, message_text)
            self.assertIn('struct TranslationMap', message_text)
            self.assertIn('fn ensure_translations', message_text)
            self.assertIn('fn translated_text(translations: &TranslationMap', message_text)
            self.assertIn('translations.normalized.get(&plain_text(text))', message_text)
            adapter_modified = adapter.stat().st_mtime_ns
            message_modified = message.stat().st_mtime_ns
            pc2android.patch_crysirror_qlie_translation(source)
            self.assertEqual(adapter_text, adapter.read_text(encoding='utf-8'))
            self.assertEqual(message_text, message.read_text(encoding='utf-8'))
            self.assertEqual(adapter_modified, adapter.stat().st_mtime_ns)
            self.assertEqual(message_modified, message.stat().st_mtime_ns)

    def test_patch_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
            adapter.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_qlie_translation(source)

    def test_patch_rejects_marker_collision(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            message = source / 'crates/crysirror-qlie/src/adapter/message.rs'
            message.write_text(
                OLD_MESSAGE + '// ' + pc2android.CRYSIRROR_QLIE_TRANSLATION_MARKER + '\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_qlie_translation(source)


if __name__ == '__main__':
    unittest.main()

import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_ADAPTER = '''    fn run(&mut self, h: &mut dyn HostServices, budget: u32) -> Result<VmYield> {
        if self.random.is_none() {
            // body
        }
        let result = (|| {
            if self.frame_event.is_none()
                && self.cross_host.is_none()
                && self.last_frame_event != Some(h.now_ms())
                && self.load.is_none()
            {
                // dispatch
            }
        })();
    }
'''


OLD_RENDER = '''                    if button_wait && activated && vm.button_clicked.is_none() {
                        vm.button_clicked = Some(object_id.clone());
                    } else if o.kind == "sbtn" && activated {
                        ensure!(
                            vm.button_callbacks.len() < 256,
                            "QLIE pending button callback budget"
                        );
                        vm.button_callbacks.push_back(object_id.clone());
                    }'''


class CrySirrorQlieButtonPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
        adapter.parent.mkdir(parents=True)
        adapter.write_text(OLD_ADAPTER, encoding='utf-8')
        render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
        render.parent.mkdir(parents=True, exist_ok=True)
        render.write_text(OLD_RENDER, encoding='utf-8')
        return source

    def test_button_patch_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_qlie_button_dispatch(source)
            adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
            render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
            text = adapter.read_text(encoding='utf-8')
            render_text = render.read_text(encoding='utf-8')
            self.assertIn(pc2android.CRYSIRROR_QLIE_BUTTON_MARKER, text)
            self.assertIn('let system_button_pending = self.pending_system_button();', text)
            self.assertIn('(self.frame_event.is_none() || system_button_pending)', text)
            self.assertIn('input/pending_click', render_text)
            modified = adapter.stat().st_mtime_ns
            render_modified = render.stat().st_mtime_ns
            pc2android.patch_crysirror_qlie_button_dispatch(source)
            self.assertEqual(text, adapter.read_text(encoding='utf-8'))
            self.assertEqual(render_text, render.read_text(encoding='utf-8'))
            self.assertEqual(modified, adapter.stat().st_mtime_ns)
            self.assertEqual(render_modified, render.stat().st_mtime_ns)

    def test_patch_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
            adapter.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_qlie_button_dispatch(source)

    def test_patch_rejects_marker_collision(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
            adapter.write_text(
                OLD_ADAPTER + '\n// let system_button_pending = self.pending_system_button();\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_qlie_button_dispatch(source)


if __name__ == '__main__':
    unittest.main()

import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_ANIMATION = '''pub(super) struct Animation {
    pub size: [u32; 2],
    pub depth: u32,
    pub motions: Vec<Motion>,
    pub capture_both: bool,
    /// Header memo (TABMPData+3C), assigned to a list by `mem`.
    pub memo: String,
}
impl Animation {
    pub fn parse(bytes: &[u8], wide: bool) -> Result<Self> {
        let metadata = r.text()?;
        let capture_both = metadata
            .lines()
            .any(|line| line.trim().eq_ignore_ascii_case("*CaptureFadein=1"));
        let count = r.byte()?;
        Ok(Self {
            size,
            depth,
            motions,
            capture_both,
            memo: metadata,
        })
    }
}
'''

OLD_RENDER = '''    fn bundle(&mut self, bundle: &resources::Bundle) -> Result<()> {
        let mut external = [0.; 32];
        for (index, value) in external.iter_mut().enumerate() {
            if let Some(argument) = self
                .object
                .properties
                .get(&format!("exv/{index}"))
                .and_then(|a| a.first())
            {
                *value = argument
                    .text()
                    .parse::<f32>()
                    .context("QLIE external animation number")?;
                ensure!(
                    value.is_finite(),
                    "QLIE external animation number is not finite"
                );
            }
        }
        Ok(())
    }
}
'''


class CrySirrorQlieExternalPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        animation = source / 'crates/crysirror-qlie/src/adapter/animation.rs'
        animation.parent.mkdir(parents=True)
        animation.write_text(OLD_ANIMATION, encoding='utf-8')
        render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
        render.write_text(OLD_RENDER, encoding='utf-8')
        return source

    def test_external_value_metadata_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_qlie_external_values(source)
            animation = source / 'crates/crysirror-qlie/src/adapter/animation.rs'
            render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
            animation_text = animation.read_text(encoding='utf-8')
            render_text = render.read_text(encoding='utf-8')
            self.assertIn('pub external: [f32; 32],', animation_text)
            self.assertIn('pub external_scale: [f32; 32],', animation_text)
            self.assertIn('strip_prefix("*value[")', animation_text)
            self.assertIn('external,\n            external_scale,', animation_text)
            self.assertIn('let mut external = bundle.animation.external;', render_text)
            self.assertIn('*value *= bundle.animation.external_scale[index];', render_text)
            animation_modified = animation.stat().st_mtime_ns
            render_modified = render.stat().st_mtime_ns
            pc2android.patch_crysirror_qlie_external_values(source)
            self.assertEqual(animation_text, animation.read_text(encoding='utf-8'))
            self.assertEqual(render_text, render.read_text(encoding='utf-8'))
            self.assertEqual(animation_modified, animation.stat().st_mtime_ns)
            self.assertEqual(render_modified, render.stat().st_mtime_ns)

    def test_patch_rejects_drifted_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            animation = source / 'crates/crysirror-qlie/src/adapter/animation.rs'
            animation.write_text(
                OLD_ANIMATION.replace('pub capture_both: bool,', 'pub capture: bool,'),
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_qlie_external_values(source)

    def test_patch_rejects_marker_collision(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            animation = source / 'crates/crysirror-qlie/src/adapter/animation.rs'
            animation.write_text(
                OLD_ANIMATION + '// pub external_scale: [f32; 32],\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_qlie_external_values(source)


if __name__ == '__main__':
    unittest.main()

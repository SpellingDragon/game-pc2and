import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


OLD_RENDER = '''        Ok(frame.quad(&transform,[sample.position[0]-pivot[0],sample.position[1]-pivot[1]],
            [0.,0.,size[0],size[1]],self.canvas.map(|value|value as f32)))
    }
    fn blend_mode(&self,sample:&animation::Sample)->u8 {
        sample.native_blend
    }
                    let Some(mask) = self.object.hit_mask_job.as_mut().unwrap().1.try_take()? else {
                        self.collision_pending = true;
                        continue;
                    };
                        //coverage as this draw's successful collision result.
                        self.collision_pending = true;
                        continue;
                    }
        if collision_pending {
            //A native collision pass publishes one complete table. A subset
            //whose sibling source is pending cannot replace a live gesture.
            o.hit_bounds = previous_hit.0;
            o.hit_mask = previous_hit.1;
            o.hit_world_space = previous_hit.2;
        } else if collision_pass {
            o.hit_mask_job=None;
        }
'''


class CrySirrorQlieCollisionPatchTests(unittest.TestCase):
    def make_source(self, root):
        source = Path(root) / 'crysirror'
        render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
        render.parent.mkdir(parents=True)
        render.write_text(OLD_RENDER, encoding='utf-8')
        return source

    def test_collision_patch_is_applied_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            pc2android.patch_crysirror_qlie_collision_placeholder(source)
            render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
            text = render.read_text(encoding='utf-8')
            self.assertIn(pc2android.CRYSIRROR_QLIE_COLLISION_PLACEHOLDER_MARKER, text)
            self.assertEqual(text.count('self.collision_placeholder(quad)?;'), 2)
            self.assertIn('if previous_hit.0.is_some() {', text)
            self.assertIn('WidgetHitMask::union(&collision_regions', text)
            modified = render.stat().st_mtime_ns
            pc2android.patch_crysirror_qlie_collision_placeholder(source)
            self.assertEqual(text, render.read_text(encoding='utf-8'))
            self.assertEqual(modified, render.stat().st_mtime_ns)

    def test_patch_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
            render.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'does not match'):
                pc2android.patch_crysirror_qlie_collision_placeholder(source)

    def test_patch_rejects_marker_collision(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.make_source(temporary)
            render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
            render.write_text(
                OLD_RENDER + '\n// ' + pc2android.CRYSIRROR_QLIE_COLLISION_PLACEHOLDER_MARKER + '\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                pc2android.patch_crysirror_qlie_collision_placeholder(source)


if __name__ == '__main__':
    unittest.main()

import os
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-srpgstudio").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for SRPG playable loop check")


def run_srpg_lib_tests(root: Path, filter_name: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            "cargo",
            "test",
            "--manifest-path",
            str(root / "Cargo.toml"),
            "--release",
            "-p",
            "crysirror-srpgstudio",
            "--lib",
            filter_name,
        ],
        cwd=root,
        capture_output=True,
        text=True,
    )


class TestPlayableLoopSrpg(unittest.TestCase):
    def test_srpg_play_scene_renders_picture(self):
        scene_controller = "scene_controller"
        root = crysirror_root()
        crate = root / "crates" / "crysirror-srpgstudio"
        picture_rs = crate / "src" / "picture.rs"
        draw_rs = crate / "src" / "draw.rs"
        script_js = crate / "src" / "script_js.rs"
        self.assertTrue(picture_rs.is_file(), f"missing {picture_rs}")
        self.assertTrue(draw_rs.is_file(), f"missing {draw_rs}")
        self.assertTrue(script_js.is_file(), f"missing {script_js}")

        picture_src = picture_rs.read_text(encoding="utf-8")
        draw_src = draw_rs.read_text(encoding="utf-8")
        script_src = script_js.read_text(encoding="utf-8")

        # 消费者锚 scene_controller lives in script_js.rs and resolves the scene
        # background picture from the installed picture provider.
        self.assertIn("pub fn scene_controller(", script_src)
        self.assertIn("scene_controller", script_src)
        self.assertIn("resolve_ui_record", picture_src)
        self.assertIn("scene_background", picture_src)
        self.assertIn("resolved_picture_object", draw_src)
        self.assertIn("Op::Picture", draw_src)
        self.assertNotIn("Ok(JsValue::from(160.0))", draw_src)

        proc = run_srpg_lib_tests(root, "srpg_playable_")
        self.assertEqual(
            proc.returncode,
            0,
            f"cargo test --release -p crysirror-srpgstudio --lib srpg_playable_ failed:\n"
            f"{proc.stdout}\n{proc.stderr}",
        )
        self.assertIn("test result: ok.", proc.stdout)
        self.assertNotIn("0 passed;", proc.stdout)
        for name in [
            "srpg_playable_scene_background_picture_from_runtime_pool",
            "srpg_playable_ui_selector_resolves_real_pictures",
            "srpg_playable_picture_draw_ops_commit_real_sprites",
            "srpg_playable_placeholder_frame_is_rejected",
            "srpg_playable_map_state_booleans_draw_chips",
            "srpg_playable_unit_chip_draws_after_map_state",
        ]:
            self.assertIn(name, proc.stdout)

    def test_srpg_rejects_placeholder_frame(self):
        root = crysirror_root()
        crate = root / "crates" / "crysirror-srpgstudio"
        draw_rs = crate / "src" / "draw.rs"
        script_js = crate / "src" / "script_js.rs"
        self.assertTrue(draw_rs.is_file(), f"missing {draw_rs}")
        self.assertTrue(script_js.is_file(), f"missing {script_js}")
        draw_src = draw_rs.read_text(encoding="utf-8")
        self.assertIn("scene_controller", script_js.read_text(encoding="utf-8"))
        self.assertNotIn("Ok(JsValue::from(160.0))", draw_src)
        self.assertNotIn("width: 160,", draw_src)
        self.assertNotIn("height: 160,", draw_src)
        self.assertNotIn("render a layered window skin frame", draw_src)

        proc = run_srpg_lib_tests(root, "srpg_playable_placeholder_frame_is_rejected")
        self.assertEqual(
            proc.returncode,
            0,
            f"cargo test --release -p crysirror-srpgstudio --lib "
            f"srpg_playable_placeholder_frame_is_rejected failed:\n{proc.stdout}\n{proc.stderr}",
        )
        self.assertIn("1 passed; 0 failed", proc.stdout)


if __name__ == "__main__":
    unittest.main()

import os
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        root = Path(env)
        if (root / "crates" / "crysirror-artemis").is_dir():
            return root
        raise AssertionError(f"CRYSIRROR_SOURCE does not hold crates/crysirror-artemis: {root}")
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-artemis").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 Artemis playable-loop check")


def run_cargo_lib_test(root: Path, filt: str) -> tuple[int, str]:
    proc = subprocess.run(
        [
            "cargo",
            "test",
            "--release",
            "-p",
            "crysirror-artemis",
            "--lib",
            filt,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=1200,
    )
    output = proc.stdout + proc.stderr
    return proc.returncode, output


class TestPlayableLoopArtemis(unittest.TestCase):
    def assert_cargo_test_passes(self, root: Path, name: str):
        self.assert_cargo_tests_pass(root, f"vm::playable_loop_tests::{name}", [name])

    def assert_cargo_tests_pass(self, root: Path, filt: str, names):
        code, output = run_cargo_lib_test(root, filt)
        self.assertEqual(code, 0, f"cargo lib test {filt} failed:\n{output[-4000:]}")
        self.assertIn("test result: ok.", output, output[-2000:])
        for name in names:
            self.assertIn(f"vm::playable_loop_tests::{name} ... ok", output, output[-2000:])
        self.assertIn("0 failed", output, output[-2000:])

    # ---- 05.4: one physical press consumes exactly one @ click wait ----

    def test_artemis_press_advances_exactly_one_line(self):
        Machine = "Machine"
        root = crysirror_root()
        vm_rs = root / "crates" / "crysirror-artemis" / "src" / "vm.rs"
        self.assertTrue(vm_rs.is_file(), f"missing {vm_rs}")
        source = vm_rs.read_text(encoding="utf-8")
        self.assertIn(f"pub struct {Machine}", source)
        self.assertIn("fn frame_push", source)
        self.assertIn("push_echo_suppress", source)
        self.assertIn("push_echo_pending", source)
        self.assert_cargo_test_passes(root, "artemis_press_advances_exactly_one_line")

    def test_artemis_rejects_double_advance_on_release(self):
        root = crysirror_root()
        vm_rs = root / "crates" / "crysirror-artemis" / "src" / "vm.rs"
        source = vm_rs.read_text(encoding="utf-8")
        self.assertIn("fn frame_push", source)
        self.assertIn("!self.push_echo_suppress && self.bindings.override_push()", source)
        self.assert_cargo_test_passes(root, "artemis_press_release_does_not_advance_a_second_line")

    # ---- 05.5: the night scene's layer video no longer raises / stalls ----

    def test_artemis_night_scene_runs_without_hang(self):
        NATIVE_TAGS = "NATIVE_TAGS"
        root = crysirror_root()
        host_map_rs = root / "crates" / "crysirror-artemis" / "src" / "host_map.rs"
        vm_rs = root / "crates" / "crysirror-artemis" / "src" / "vm.rs"
        self.assertTrue(host_map_rs.is_file(), f"missing {host_map_rs}")
        self.assertTrue(vm_rs.is_file(), f"missing {vm_rs}")
        host_map = host_map_rs.read_text(encoding="utf-8")
        vm_source = vm_rs.read_text(encoding="utf-8")
        self.assertIn(NATIVE_TAGS, host_map)
        self.assertIn('pub const VIDEO_ATTRIBUTES: &[&str] = &["id",', host_map)
        self.assertIn('Entry { name: "video", route: Route::Media }', host_map)
        self.assertIn("layer_videos", vm_source)
        self.assertIn("fn advance_layer_videos", vm_source)
        self.assert_cargo_test_passes(root, "artemis_night_video_layer_plays_without_stalling")

    def test_artemis_rejects_night_scene_exception(self):
        root = crysirror_root()
        vm_rs = root / "crates" / "crysirror-artemis" / "src" / "vm.rs"
        source = vm_rs.read_text(encoding="utf-8")
        self.assertIn("tag.only(host_map::VIDEO_ATTRIBUTES)?", source)
        self.assertIn("fn advance_layer_videos", source)
        self.assert_cargo_test_passes(root, "artemis_night_video_rejects_unknown_attribute")

    # ---- 05.6: the 16 named delivery gaps are implemented or named absent ----

    def test_artemis_gaps_closed_or_named_absent(self):
        Machine = "Machine"
        root = crysirror_root()
        host_map_rs = root / "crates" / "crysirror-artemis" / "src" / "host_map.rs"
        vm_rs = root / "crates" / "crysirror-artemis" / "src" / "vm.rs"
        host_map = host_map_rs.read_text(encoding="utf-8")
        vm_source = vm_rs.read_text(encoding="utf-8")
        self.assertIn(f"pub struct {Machine}", vm_source)
        self.assertIn("pub const PLAYABLE_GAPS", host_map)
        self.assertIn("pub fn validate_playable_gaps", host_map)
        self.assertIn("fn advance_auto_modes", vm_source)
        self.assertIn("fn fire_registered_event", vm_source)
        self.assert_cargo_tests_pass(
            root,
            "artemis_",
            [
                "artemis_playable_gaps_ledger_is_terminal",
                "artemis_automode_and_skip_release_the_click_wait",
                "artemis_control_skip_key_advances_and_releases",
                "artemis_save_writes_client_mount_roundtrip_unit",
                "artemis_playable_direction_keys_deliver_pushes",
            ],
        )

    def test_artemis_rejects_open_gap(self):
        root = crysirror_root()
        host_map_rs = root / "crates" / "crysirror-artemis" / "src" / "host_map.rs"
        host_map = host_map_rs.read_text(encoding="utf-8")
        self.assertIn("GapDisposition::Open", host_map)
        self.assertIn("open playable gap", host_map)
        self.assert_cargo_test_passes(root, "artemis_playable_gaps_reject_open_row")


if __name__ == "__main__":
    unittest.main()

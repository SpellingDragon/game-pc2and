import os
import re
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_GAPS = [
    "auto",
    "backlog",
    "choice",
    "config",
    "control-cancel",
    "control-left",
    "control-right",
    "modal-overlay",
    "page",
    "return_title",
    "save",
    "skip",
    "transition",
]

ABSENT_GAPS = {"modal-overlay", "transition"}


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-bishop").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 Bishop playable-loop check")


def run_cargo_test(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["cargo", "test", "--release", "-p", "crysirror-bishop", *args],
        cwd=root,
        capture_output=True,
        text=True,
    )
    output = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise AssertionError(
            f"cargo test --release -p crysirror-bishop {' '.join(args)} failed "
            f"(exit {proc.returncode}):\n{output}"
        )
    return output


def play_frame_has_background(commands) -> bool:
    """Acceptance predicate of one play frame: a canvas-sized background sprite below the text."""
    for command in commands:
        if command.get("kind") != "put_visual":
            continue
        if command.get("id") != 0x7000:
            continue
        node = command.get("node", {})
        if node.get("visual") != "sprite":
            continue
        bounds = node.get("bounds", {})
        if (
            bounds.get("width") == 1024
            and bounds.get("height") == 768
            and node.get("z", 0) < 0x2000
        ):
            return True
    return False


class TestPlayableLoopBishop(unittest.TestCase):
    GAP_RE = re.compile(
        r'PlayableGap\s*\{\s*id:\s*"([^"]+)",\s*state:\s*GapState::(\w+),\s*evidence:\s*"([^"]*)",?\s*\}',
        re.S,
    )

    def _parse_gaps(self, adapter_src: str):
        start = adapter_src.index("pub const PLAYABLE_GAPS")
        end = adapter_src.index("];", start)
        block = adapter_src[start:end]
        return [
            {"id": match.group(1), "state": match.group(2), "evidence": match.group(3)}
            for match in self.GAP_RE.finditer(block)
        ]

    def test_bishop_play_scene_renders_background(self):
        BishopVm = "BishopVm"
        root = crysirror_root()
        vm_src = (root / "crates" / "crysirror-bishop" / "src" / "vm.rs").read_text(encoding="utf-8")
        image_src = (root / "crates" / "crysirror-bishop" / "src" / "image.rs").read_text(encoding="utf-8")
        adapter_src = (root / "crates" / "crysirror-bishop" / "src" / "adapter.rs").read_text(encoding="utf-8")

        self.assertIn("pub struct BishopVm", adapter_src)
        self.assertIn("BishopVm", adapter_src)

        for marker in (
            "pub const BACKGROUND_VISUAL_BASE",
            "pub const BACKGROUND_Z",
            "visual: Visual::Sprite(Sprite",
            "publish_image_resource",
            "fn show_background",
            "fn ensure_background",
            "decode_background",
            "is_background_object",
            "background_asset",
            "Command::PutVisual",
        ):
            self.assertIn(marker, vm_src, f"vm.rs missing {marker}")
        for marker in (
            "pub fn is_background_object",
            "pub fn background_asset",
            "pub fn background_fallback_asset",
            "pub fn decode_background",
            "decode_bsg",
        ):
            self.assertIn(marker, image_src, f"image.rs missing {marker}")

        out = run_cargo_test(root, "--lib", "m2_bishop_play_scene_renders_background")
        self.assertRegex(out, r"m2_bishop_play_scene_renders_background \.\.\. ok")
        self.assertIn("test result: ok.", out)

    def test_bishop_play_scene_rejects_black_frame(self):
        black_frame = [
            {
                "kind": "put_visual",
                "id": 0x7100,
                "node": {"z": 0x2000, "visual": "text", "text": "日本史教師"},
            }
        ]
        self.assertFalse(
            play_frame_has_background(black_frame),
            "a text-only frame is a black frame and is rejected",
        )
        rendered_frame = [
            {
                "kind": "put_visual",
                "id": 0x7000,
                "node": {
                    "z": 0x0100,
                    "visual": "sprite",
                    "bounds": {"width": 1024, "height": 768},
                },
            }
        ]
        self.assertTrue(play_frame_has_background(rendered_frame))

        root = crysirror_root()
        adapter_src = (root / "crates" / "crysirror-bishop" / "src" / "adapter.rs").read_text(encoding="utf-8")
        self.assertIn("BishopVm", adapter_src)
        out = run_cargo_test(root, "--lib", "m2_bishop_play_scene_rejects_black_frame")
        self.assertRegex(out, r"m2_bishop_play_scene_rejects_black_frame \.\.\. ok")
        self.assertIn("test result: ok.", out)

    def test_bishop_gaps_closed_or_named_absent(self):
        BishopVm = "BishopVm"
        root = crysirror_root()
        adapter_src = (root / "crates" / "crysirror-bishop" / "src" / "adapter.rs").read_text(encoding="utf-8")
        vm_src = (root / "crates" / "crysirror-bishop" / "src" / "vm.rs").read_text(encoding="utf-8")
        title_src = (root / "crates" / "crysirror-bishop" / "src" / "title_scene.rs").read_text(encoding="utf-8")
        scroll_src = (root / "crates" / "crysirror-bishop" / "src" / "units" / "scroll_bar.rs").read_text(encoding="utf-8")

        self.assertIn("pub struct BishopVm", adapter_src)
        gaps = self._parse_gaps(adapter_src)
        self.assertEqual(len(gaps), len(EXPECTED_GAPS), gaps)
        self.assertEqual(sorted(gap["id"] for gap in gaps), EXPECTED_GAPS)
        open_gaps = [gap["id"] for gap in gaps if gap["state"] == "Open"]
        self.assertEqual(open_gaps, [], f"open gaps remain: {open_gaps}")
        for gap in gaps:
            self.assertIn(gap["state"], ("Closed", "Absent"), gap)
            self.assertTrue(gap["evidence"].strip(), gap)
        absent = sorted(gap["id"] for gap in gaps if gap["state"] == "Absent")
        self.assertEqual(absent, sorted(ABSENT_GAPS))

        anchors = {
            "control-left": (title_src, ["buttons::UP | buttons::LEFT"]),
            "control-right": (title_src, ["buttons::DOWN | buttons::RIGHT"]),
            "control-cancel": (title_src, ["buttons::ESCAPE | buttons::CTRL"]),
            "save": (adapter_src, ["IN_GAME_SAVE_KEY", "IN_GAME_LOAD_KEY"]),
            "backlog": (vm_src, ["BACKLOG_VISUAL_ID", "fn open_backlog"]),
            "auto": (vm_src, ["AUTO_ADVANCE_MS", "self.auto_advance = !self.auto_advance"]),
            "skip": (vm_src, ["self.skip = !self.skip"]),
            "config": (title_src, ["ConfigOverlay", "config::Settings"]),
            "return_title": (adapter_src, ["IN_GAME_MENU_KEY", "fn return_to_title"]),
            "choice": (vm_src, ["SELECT_VISUAL_ID", "fn exec_select_option", "fn exec_select_end"]),
            "page": (vm_src, ["BACKLOG_PAGE_LINES", "buttons::PAGE_UP | buttons::WHEEL_UP"]),
        }
        closed = {gap["id"] for gap in gaps if gap["state"] == "Closed"}
        self.assertEqual(sorted(closed), sorted(anchors))
        for gap_id, (source, markers) in anchors.items():
            for marker in markers:
                self.assertIn(marker, source, f"{gap_id}: missing `{marker}`")
        self.assertIn("WHEEL_UP", scroll_src)

        out = run_cargo_test(root, "--lib", "m2_bishop_gaps_closed_or_named_absent")
        self.assertRegex(out, r"m2_bishop_gaps_closed_or_named_absent \.\.\. ok")
        self.assertIn("test result: ok.", out)

        for test_name in (
            "bishop_title_load_item_lists_and_loads_the_first_slot",
            "bishop_in_game_save_keys_round_trip_the_session",
            "bishop_text_ui_consumes_backlog_auto_and_skip",
            "bishop_title_menu_items_are_all_reachable",
            "bishop_game_returns_to_title_and_restarts",
            "bishop_game_execution_select_menu_branches",
        ):
            out = run_cargo_test(root, "--test", "vm", test_name)
            self.assertRegex(out, rf"{test_name} \.\.\. ok")
            self.assertIn("test result: ok.", out)

    def test_bishop_rejects_open_menu_gap(self):
        root = crysirror_root()
        adapter_src = (root / "crates" / "crysirror-bishop" / "src" / "adapter.rs").read_text(encoding="utf-8")
        self.assertIn("pub struct BishopVm", adapter_src)
        self.assertIn("pub fn unresolved_gaps", adapter_src)

        def unresolved(table):
            return [gap["id"] for gap in table if gap["state"] == "Open"]

        gaps = self._parse_gaps(adapter_src)
        self.assertEqual(unresolved(gaps), [])
        fabricated = [dict(gap) for gap in gaps]
        for gap in fabricated:
            if gap["id"] == "save":
                gap["state"] = "Open"
        fabricated.append({"id": "menu", "state": "Open", "evidence": ""})
        open_gaps = unresolved(fabricated)
        self.assertIn("save", open_gaps)
        self.assertIn("menu", open_gaps)

        out = run_cargo_test(root, "--lib", "m2_bishop_rejects_open_menu_gap")
        self.assertRegex(out, r"m2_bishop_rejects_open_menu_gap \.\.\. ok")
        self.assertIn("test result: ok.", out)


if __name__ == "__main__":
    unittest.main()

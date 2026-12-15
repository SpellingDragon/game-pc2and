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
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 shared glyph filter check")


class TestOpenCensusGlyph(unittest.TestCase):
    def test_shared_glyph_filter_covers_non_m1_engines(self):
        Paint = "Paint"
        root = crysirror_root()
        text_lib = root / "crates" / "crysirror-text" / "src" / "lib.rs"
        scene_layer = root / "crates" / "crysirror-scene" / "src" / "layer.rs"
        rust_test = root / "crates" / "crysirror-text" / "tests" / "glyph_control.rs"
        evidence_doc = root / "docs" / "validation" / "glyph-control-shared.md"

        self.assertTrue(text_lib.is_file(), f"missing {text_lib}")
        self.assertTrue(scene_layer.is_file(), f"missing {scene_layer}")
        self.assertTrue(rust_test.is_file(), f"missing shared glyph control test: {rust_test}")
        self.assertTrue(evidence_doc.is_file(), f"missing shared glyph validation doc: {evidence_doc}")

        text_src = text_lib.read_text(encoding="utf-8")
        self.assertIn("fn positioned(", text_src)
        self.assertIn("pub fn position_simple(", text_src)
        self.assertIn("pub fn layout_glyphs(", text_src)
        self.assertIn("is_non_layout_control", text_src)

        layer_src = scene_layer.read_text(encoding="utf-8")
        self.assertIn(Paint, layer_src)
        self.assertIn("GlyphRun", layer_src)
        self.assertIn("!glyph.character.is_control()", layer_src)

        doc_text = evidence_doc.read_text(encoding="utf-8")
        self.assertIn("crysirror-text", doc_text)
        self.assertIn("crysirror-scene", doc_text)

        proc = subprocess.run(
            [
                "cargo",
                "test",
                "--manifest-path",
                str(root / "Cargo.toml"),
                "--release",
                "-p",
                "crysirror-text",
                "--test",
                "glyph_control",
            ],
            cwd=root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"cargo test --release -p crysirror-text --test glyph_control failed:\n{proc.stdout}\n{proc.stderr}",
        )
        self.assertIn("test result: ok.", proc.stdout)
        self.assertNotIn("0 passed;", proc.stdout)

    def test_shared_glyph_filter_rejects_control_glyph(self):
        root = crysirror_root()
        scene_layer = root / "crates" / "crysirror-scene" / "src" / "layer.rs"
        rust_test = root / "crates" / "crysirror-text" / "tests" / "glyph_control.rs"

        self.assertTrue(rust_test.is_file(), f"missing shared glyph control test: {rust_test}")
        layer_src = scene_layer.read_text(encoding="utf-8")
        self.assertIn("!glyph.character.is_control()", layer_src)
        self.assertIn("invalid positioned glyph", layer_src)

        scene_proc = subprocess.run(
            [
                "cargo",
                "test",
                "--manifest-path",
                str(root / "Cargo.toml"),
                "--release",
                "-p",
                "crysirror-scene",
                "--lib",
                "layer::glyph_control_tests::glyph_run_validate_still_rejects_control_characters",
                "--",
                "--exact",
            ],
            cwd=root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            scene_proc.returncode,
            0,
            f"scene glyph control rejection test failed:\n{scene_proc.stdout}\n{scene_proc.stderr}",
        )
        self.assertIn("1 passed; 0 failed", scene_proc.stdout)

        proc = subprocess.run(
            [
                "cargo",
                "test",
                "--manifest-path",
                str(root / "Cargo.toml"),
                "--release",
                "-p",
                "crysirror-text",
                "--test",
                "glyph_control",
            ],
            cwd=root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"shared glyph control rejection suite failed:\n{proc.stdout}\n{proc.stderr}",
        )


if __name__ == "__main__":
    unittest.main()

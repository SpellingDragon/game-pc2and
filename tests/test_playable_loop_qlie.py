import os
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

RUST_TESTS = (
    "machine::playable_loop_qlie_tests::long_play_injected_branch_jumps_stay_bounded",
    "machine::playable_loop_qlie_tests::save_screen_array_churn_and_checkpoint_round_trip",
    "machine::playable_loop_qlie_tests::rejects_unbounded_transient_and_missing_module_without_panic",
    "expression::playable_loop_qlie_tests::malformed_expressions_never_panic",
)


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-qlie").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for QLIE playable loop check")


def qlie_sources(root: Path):
    src = root / "crates" / "crysirror-qlie" / "src"
    machine = src / "machine.rs"
    adapter = src / "adapter.rs"
    expression = src / "expression.rs"
    return src, machine, adapter, expression


def run_qlie_playable_loop_tests(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            "cargo",
            "test",
            "--release",
            "-p",
            "crysirror-qlie",
            "--features",
            "runtime",
            "--lib",
            "playable_loop_qlie_tests",
            "--",
            "--nocapture",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=1800,
    )


class TestPlayableLoopQlie(unittest.TestCase):
    def test_qlie_long_play_and_save_no_panic(self):
        Machine = "Machine"
        root = crysirror_root()
        src, machine, adapter, expression = qlie_sources(root)
        for path in (machine, adapter, expression):
            self.assertTrue(path.is_file(), f"missing {path}")

        machine_src = machine.read_text(encoding="utf-8")
        adapter_src = adapter.read_text(encoding="utf-8")
        expression_src = expression.read_text(encoding="utf-8")

        self.assertIn("pub struct Machine", machine_src)
        self.assertIn("pub fn inject(", machine_src)
        self.assertIn("pub fn jump(", machine_src)
        self.assertIn("fn return_frame(", machine_src)
        self.assertIn("self.transient.remove(&self.frame.path)", machine_src)
        self.assertIn("self.transient.remove(&name)", machine_src)
        self.assertIn("QLIE jump module absent", machine_src)
        self.assertIn("QLIE block start out of range", machine_src)

        self.assertIn("pub struct QlieVm", adapter_src)
        self.assertIn("while let Some(scope) = self.selection.get(self.scope_next)", adapter_src)
        self.assertIn("m.scope = self.selection.first().cloned().unwrap_or_default()", adapter_src)

        self.assertIn("pub fn evaluate_checked(", expression_src)
        self.assertIn("self.tokens.get(self.at)", expression_src)

        proc = run_qlie_playable_loop_tests(root)
        output = proc.stdout + proc.stderr
        self.assertEqual(
            proc.returncode,
            0,
            f"cargo test --release -p crysirror-qlie --features runtime --lib playable_loop_qlie_tests failed:\n{output}",
        )
        self.assertIn("test result: ok.", output)
        self.assertIn("0 failed", output)
        for name in RUST_TESTS:
            self.assertIn(f"test {name} ... ok", output)

    def test_qlie_rejects_memory_growth_or_panic(self):
        root = crysirror_root()
        src, machine, adapter, expression = qlie_sources(root)
        for path in (machine, adapter, expression):
            self.assertTrue(path.is_file(), f"missing {path}")

        machine_src = machine.read_text(encoding="utf-8")
        adapter_src = adapter.read_text(encoding="utf-8")
        expression_src = expression.read_text(encoding="utf-8")

        self.assertIn("pub struct Machine", machine_src)
        self.assertNotIn("self.programs[", machine_src)
        self.assertNotIn("self.tokens[self.at]", expression_src)
        self.assertNotIn("self.tokens[p.at]", expression_src)
        self.assertNotIn("self.selection[", adapter_src)
        self.assertIn(".code.get(start)", machine_src)
        self.assertIn(".code.get(pc)", machine_src)
        self.assertIn("if let Err(error) = self.jump(\"@@top\", Some(&name), Some(vec![]), false)", machine_src)
        self.assertIn("QLIE jump module absent", machine_src)

        proc = run_qlie_playable_loop_tests(root)
        output = proc.stdout + proc.stderr
        self.assertEqual(
            proc.returncode,
            0,
            f"cargo test --release -p crysirror-qlie --features runtime --lib playable_loop_qlie_tests failed:\n{output}",
        )
        reject_name = (
            "machine::playable_loop_qlie_tests::"
            "rejects_unbounded_transient_and_missing_module_without_panic"
        )
        self.assertIn(f"test {reject_name} ... ok", output)
        malformed = "expression::playable_loop_qlie_tests::malformed_expressions_never_panic"
        self.assertIn(f"test {malformed} ... ok", output)
        self.assertNotIn("panicked at", output)


if __name__ == "__main__":
    unittest.main()

"""PR scope gate anchors (C34): empty diff and out-of-scope files fail."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("check_pr_scope.sh")


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True,
                   capture_output=True, text=True)


class TestCheckPrScope(unittest.TestCase):
    def make_repo(self, root):
        repo = Path(root) / "engine"
        repo.mkdir()
        git(repo, "init", "-q")
        git(repo, "config", "user.email", "anchor@example.invalid")
        git(repo, "config", "user.name", "anchor")
        (repo / "crates/crysirror-qlie/src").mkdir(parents=True)
        (repo / "crates/crysirror-qlie/src/lib.rs").write_text("// base\n", encoding="utf-8")
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "base")
        base = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                              check=True, capture_output=True, text=True).stdout.strip()
        return repo, base

    def run_gate(self, repo, base):
        env = dict(os.environ, PR_BASE_REF=base)
        return subprocess.run(["bash", str(SCRIPT), str(repo)],
                              capture_output=True, text=True, env=env)

    def test_check_pr_scope_nonempty(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base = self.make_repo(temporary)
            result = self.run_gate(repo, base)
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("empty diff", result.stderr)

    def test_check_pr_scope_allows_in_scope(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base = self.make_repo(temporary)
            (repo / "crates/crysirror-qlie/src/lib.rs").write_text("// fixed\n", encoding="utf-8")
            git(repo, "commit", "-qam", "fix")
            result = self.run_gate(repo, base)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_check_pr_scope_rejects_other_engines(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base = self.make_repo(temporary)
            (repo / "crates/crysirror-malie/src").mkdir(parents=True)
            (repo / "crates/crysirror-malie/src/lib.rs").write_text("// leak\n", encoding="utf-8")
            git(repo, "add", ".")
            git(repo, "commit", "-qm", "leak")
            result = self.run_gate(repo, base)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("crates/crysirror-malie/src/lib.rs", result.stderr)

    def test_check_pr_scope_missing_base_is_exit_2(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base = self.make_repo(temporary)
            (repo / "crates/crysirror-qlie/src/lib.rs").write_text("// fixed\n", encoding="utf-8")
            git(repo, "commit", "-qam", "fix")
            env = dict(os.environ, PR_BASE_REF="refs/heads/does-not-exist")
            result = subprocess.run(["bash", str(SCRIPT), str(repo)],
                                    capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn("base ref", result.stderr)

    def test_check_pr_scope_allows_docs_and_root_markdown(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base = self.make_repo(temporary)
            (repo / "docs").mkdir()
            (repo / "docs/engine.md").write_text("docs\n", encoding="utf-8")
            (repo / "README.md").write_text("root doc\n", encoding="utf-8")
            git(repo, "add", ".")
            git(repo, "commit", "-qm", "docs")
            result = self.run_gate(repo, base)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_check_pr_scope_rejects_nested_markdown(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base = self.make_repo(temporary)
            (repo / "scripts").mkdir()
            (repo / "scripts/notes.md").write_text("nested\n", encoding="utf-8")
            git(repo, "add", ".")
            git(repo, "commit", "-qm", "nested notes")
            result = self.run_gate(repo, base)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("scripts/notes.md", result.stderr)


if __name__ == "__main__":
    unittest.main()

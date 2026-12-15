import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-srpgstudio").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 snapshot debt check")


class TestOpenCensusSnapshot(unittest.TestCase):
    def test_shared_snapshot_debts_adjudicated(self):
        root = crysirror_root()
        BishopVm = "BishopVm"
        bishop_adapter_src = (root / "crates" / "crysirror-bishop" / "src" / "adapter.rs").read_text(encoding="utf-8")
        self.assertIn(BishopVm, bishop_adapter_src, "Bishop snapshot refusal belongs to BishopVm")
        bishop_ledger = root / "crates" / "crysirror-bishop" / "open-ledger.tsv"
        bishop_satd = root / "crates" / "crysirror-bishop" / "SATD.md"
        vocab_doc = root / "docs" / "native-api" / "open-adjudication.md"

        self.assertTrue(bishop_ledger.is_file(), f"missing {bishop_ledger}")
        self.assertTrue(bishop_satd.is_file(), f"missing {bishop_satd}")
        self.assertTrue(vocab_doc.is_file(), f"missing {vocab_doc}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")

        ledger_text = bishop_ledger.read_text(encoding="utf-8")
        self.assertIn("SATD-bishop-snapshot", ledger_text)
        snapshot_rows = [line for line in ledger_text.splitlines() if "SATD-bishop-snapshot" in line]
        self.assertTrue(snapshot_rows, "SATD-bishop-snapshot must be recorded in Bishop open-ledger.tsv")
        for row in snapshot_rows:
            cols = row.split("\t")
            self.assertGreaterEqual(len(cols), 5)
            self.assertEqual(cols[3].strip(), "unsupported", f"snapshot debt must be adjudicated unsupported: {row}")
            self.assertTrue(cols[4].strip())

        self.assertIn("SATD-bishop-snapshot", vocab_doc.read_text(encoding="utf-8"))

        from open_census import scan_engine, unadjudicated

        report = scan_engine(root, "bishop")
        self.assertEqual(unadjudicated(report), 0)

    def test_shared_snapshot_refusal_stays_named(self):
        root = crysirror_root()
        bishop_adapter = root / "crates" / "crysirror-bishop" / "src" / "adapter.rs"
        bishop_ledger = root / "crates" / "crysirror-bishop" / "open-ledger.tsv"

        self.assertTrue(bishop_adapter.is_file(), f"missing {bishop_adapter}")
        self.assertTrue(bishop_ledger.is_file(), f"missing {bishop_ledger}")

        adapter_src = bishop_adapter.read_text(encoding="utf-8")
        self.assertIn("fn snapshot(&self)", adapter_src)
        self.assertIn("fn restore(&mut self", adapter_src)
        self.assertIn("Error::Unsupported(", adapter_src)
        self.assertIn("SATD-bishop-snapshot", adapter_src)
        self.assertIn("no state serialisation", adapter_src)


if __name__ == "__main__":
    unittest.main()

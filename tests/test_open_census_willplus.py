import os
import re
import sys
import tempfile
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
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 willplus check")


class TestOpenCensusWillplus(unittest.TestCase):
    def test_willplus_stays_zero_open(self):
        root = crysirror_root()
        ledger_path = root / "crates" / "crysirror-willplus" / "open-ledger.tsv"
        doc_path = root / "docs" / "native-api" / "willplus.md"

        self.assertTrue(ledger_path.is_file(), f"missing WillPlus open-ledger.tsv: {ledger_path}")
        self.assertTrue(doc_path.is_file(), f"missing {doc_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")

        doc_text = doc_path.read_text(encoding="utf-8")
        dangling_partial = [
            line for line in doc_text.splitlines()
            if "| Partial |" in line or re.search(r"\bPartial:\s*AdvHD\b", line)
        ]
        self.assertEqual(
            dangling_partial,
            [],
            f"docs/native-api/willplus.md contains dangling Partial claims: {dangling_partial}",
        )

        from open_census import scan_engine, unadjudicated

        report = scan_engine(root, "willplus")
        self.assertEqual(unadjudicated(report), 0, f"WillPlus must stay zero unadjudicated: {report}")

    def test_willplus_rejects_partial_or_open(self):
        root = crysirror_root()
        ledger_path = root / "crates" / "crysirror-willplus" / "open-ledger.tsv"
        self.assertTrue(ledger_path.is_file(), f"missing WillPlus open-ledger.tsv: {ledger_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            crate = tmp_root / "crates" / "crysirror-willplus"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "wp-bad\t0x42\tPartial\tpartial\treopened partial\n",
                encoding="utf-8",
            )
            try:
                report = scan_engine(tmp_root, "willplus")
            except NotImplementedError:
                raise
            except (ValueError, KeyError):
                report = None
            else:
                if not isinstance(report, dict) or not (
                    unadjudicated(report) > 0 or bool(report.get("errors"))
                ):
                    self.fail(f"Partial/Open row must be rejected for WillPlus: {report}")


if __name__ == "__main__":
    unittest.main()

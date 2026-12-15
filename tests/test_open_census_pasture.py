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

TERMINAL_CATEGORIES = frozenset({
    "implemented",
    "unsupported",
    "host-substitute",
    "unreachable",
    "preprocess-substitute",
})


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-srpgstudio").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 pasture check")


def _parse_pasture_open_behaviours(rules_text: str, table_symbol: str) -> list[str]:
    block = rules_text.split(f"pub const {table_symbol}", 1)[1].split("];", 1)[0]
    return re.findall(r'Behaviour\s*\{\s*name:\s*"([^"]+)"[^}]*status:\s*Open\b', block)


def _read_tsv_rows(path: Path) -> list[dict[str, str]]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    headers = lines[0].split("\t")
    return [dict(zip(headers, line.split("\t"))) for line in lines[1:]]


class TestOpenCensusPasture(unittest.TestCase):
    def test_pasture_host_rows_relabelled(self):
        BEHAVIOURS = "BEHAVIOURS"
        root = crysirror_root()
        rules_path = root / "crates" / "crysirror-pasture" / "src" / "rules.rs"
        ledger_path = root / "crates" / "crysirror-pasture" / "open-ledger.tsv"
        rs_test_path = root / "crates" / "crysirror-pasture" / "tests" / "open_ledger.rs"

        self.assertTrue(rules_path.is_file(), f"missing {rules_path}")
        self.assertTrue(ledger_path.is_file(), f"missing Pasture open-ledger.tsv: {ledger_path}")
        self.assertTrue(rs_test_path.is_file(), f"missing Pasture open_ledger.rs: {rs_test_path}")

        rules_text = rules_path.read_text(encoding="utf-8")
        self.assertIn(BEHAVIOURS, rules_text)
        open_names = _parse_pasture_open_behaviours(rules_text, BEHAVIOURS)
        self.assertEqual(len(open_names), 13, f"expected 13 Open rows in {BEHAVIOURS}, got {len(open_names)}")

        rows = _read_tsv_rows(ledger_path)
        by_surface = {row.get("surface", "").strip(): row for row in rows}
        for name in open_names:
            self.assertIn(name, by_surface, f"Pasture open-ledger missing BEHAVIOURS row: {name}")
            row = by_surface[name]
            self.assertIn(row.get("category", "").strip(), TERMINAL_CATEGORIES)
            self.assertTrue(row.get("evidence", "").strip(), f"missing evidence for {name}")

        for row in rows:
            self.assertNotEqual(row.get("category", "").strip().lower(), "open")
            self.assertIn(row.get("category", "").strip(), TERMINAL_CATEGORIES)

        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        report = scan_engine(root, "pasture")
        self.assertEqual(unadjudicated(report), 0, f"Pasture still has unadjudicated rows: {report}")

    def test_pasture_rejects_open_host_row(self):
        root = crysirror_root()
        ledger_path = root / "crates" / "crysirror-pasture" / "open-ledger.tsv"
        self.assertTrue(ledger_path.is_file(), f"missing Pasture open-ledger.tsv: {ledger_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            crate = tmp_root / "crates" / "crysirror-pasture"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "pasture-01\twindow-class\tOpen\topen\treopened host row\n",
                encoding="utf-8",
            )
            try:
                report = scan_engine(tmp_root, "pasture")
            except NotImplementedError:
                raise
            except (ValueError, KeyError):
                report = None
            else:
                if not isinstance(report, dict) or not (
                    unadjudicated(report) > 0 or bool(report.get("errors"))
                ):
                    self.fail(f"injected Open host row must be rejected: {report}")


if __name__ == "__main__":
    unittest.main()

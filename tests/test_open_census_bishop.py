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
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 bishop check")


def _extract_bishop_open_ids(system_text: str, table_symbol: str) -> list[str]:
    block = system_text.split(f"pub const {table_symbol}: &[ApiEntry] = &[", 1)[1].split("\n];", 1)[0]
    return re.findall(r'\bopen\(\s*"([^"]+)"', block)


def _read_tsv_rows(path: Path) -> list[dict[str, str]]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    headers = lines[0].split("\t")
    return [dict(zip(headers, line.split("\t"))) for line in lines[1:]]


class TestOpenCensusBishop(unittest.TestCase):
    def test_bishop_long_tail_adjudicated(self):
        API = "API"
        root = crysirror_root()
        system_path = root / "crates" / "crysirror-bishop" / "src" / "system.rs"
        ledger_path = root / "crates" / "crysirror-bishop" / "open-ledger.tsv"
        rs_test_path = root / "crates" / "crysirror-bishop" / "tests" / "open_ledger.rs"

        self.assertTrue(system_path.is_file(), f"missing {system_path}")
        self.assertTrue(ledger_path.is_file(), f"missing Bishop open-ledger.tsv: {ledger_path}")
        self.assertTrue(rs_test_path.is_file(), f"missing Bishop open_ledger.rs: {rs_test_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")

        system_text = system_path.read_text(encoding="utf-8")
        self.assertIn(API, system_text)
        open_ids = _extract_bishop_open_ids(system_text, API)
        self.assertEqual(len(open_ids), 633, f"expected 633 Open rows in {API}, got {len(open_ids)}")

        rows = _read_tsv_rows(ledger_path)
        surfaces = {row.get("surface", "").strip() for row in rows}
        ids = {row.get("id", "").strip() for row in rows}
        for entry_id in open_ids:
            self.assertTrue(
                entry_id in surfaces or entry_id in ids,
                f"Bishop open-ledger missing API Open row: {entry_id}",
            )
        self.assertGreaterEqual(len(rows), 633 + 47, "Bishop ledger must cover 633 API Open + 47 Lua native Open")
        for row in rows:
            self.assertIn(row.get("category", "").strip(), TERMINAL_CATEGORIES)
            self.assertTrue(row.get("evidence", "").strip())

        from open_census import scan_engine, unadjudicated

        report = scan_engine(root, "bishop")
        self.assertEqual(unadjudicated(report), 0, f"Bishop still has unadjudicated rows: {report}")

    def test_bishop_rejects_reopened_open_row(self):
        root = crysirror_root()
        ledger_path = root / "crates" / "crysirror-bishop" / "open-ledger.tsv"
        self.assertTrue(ledger_path.is_file(), f"missing Bishop open-ledger.tsv: {ledger_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            crate = tmp_root / "crates" / "crysirror-bishop"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "bishop-reopen\tnative:1ff724\tOpen\topen\treopened\n",
                encoding="utf-8",
            )
            try:
                report = scan_engine(tmp_root, "bishop")
            except NotImplementedError:
                raise
            except (ValueError, KeyError):
                report = None
            else:
                if not isinstance(report, dict) or not (
                    unadjudicated(report) > 0 or bool(report.get("errors"))
                ):
                    self.fail(f"reopened Bishop Open row must be rejected: {report}")


if __name__ == "__main__":
    unittest.main()

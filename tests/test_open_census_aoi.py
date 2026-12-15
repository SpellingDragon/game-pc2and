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
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 aoi check")


def _extract_aoi_recorded_ids(syscalls_text: str, table_symbol: str) -> list[str]:
    block = syscalls_text.split(f"pub const {table_symbol}", 1)[1].split("];", 1)[0]
    return re.findall(r'call\(\s*"([^"]+)",\s*"[^"]+",\s*0x[0-9a-fA-F]+,\s*"[^"]*",\s*(?:Recorded|Open)\b', block)


def _read_tsv_rows(path: Path) -> list[dict[str, str]]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    headers = lines[0].split("\t")
    return [dict(zip(headers, line.split("\t"))) for line in lines[1:]]


class TestOpenCensusAoi(unittest.TestCase):
    def test_aoi_long_tail_adjudicated(self):
        INVENTORY = "INVENTORY"
        root = crysirror_root()
        syscalls_path = root / "crates" / "crysirror-aoi" / "src" / "syscalls.rs"
        ledger_path = root / "crates" / "crysirror-aoi" / "open-ledger.tsv"
        rs_test_path = root / "crates" / "crysirror-aoi" / "tests" / "open_ledger.rs"

        self.assertTrue(syscalls_path.is_file(), f"missing {syscalls_path}")
        self.assertTrue(ledger_path.is_file(), f"missing Aoi open-ledger.tsv: {ledger_path}")
        self.assertTrue(rs_test_path.is_file(), f"missing Aoi open_ledger.rs: {rs_test_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")

        syscalls_text = syscalls_path.read_text(encoding="utf-8")
        self.assertIn(INVENTORY, syscalls_text)
        recorded_ids = _extract_aoi_recorded_ids(syscalls_text, INVENTORY)
        self.assertEqual(len(recorded_ids), 42, f"expected 42 Recorded syscalls in {INVENTORY}")

        rows = _read_tsv_rows(ledger_path)
        surfaces = {row.get("surface", "").strip() for row in rows}
        for syscall_id in recorded_ids:
            self.assertIn(syscall_id, surfaces, f"Aoi open-ledger missing Recorded syscall: {syscall_id}")
        for row in rows:
            self.assertIn(row.get("category", "").strip(), TERMINAL_CATEGORIES)
            self.assertTrue(row.get("evidence", "").strip())

        from open_census import scan_engine, unadjudicated

        report = scan_engine(root, "aoi")
        self.assertEqual(unadjudicated(report), 0, f"Aoi still has unadjudicated rows: {report}")

    def test_aoi_rejects_reopened_open_row(self):
        root = crysirror_root()
        ledger_path = root / "crates" / "crysirror-aoi" / "open-ledger.tsv"
        self.assertTrue(ledger_path.is_file(), f"missing Aoi open-ledger.tsv: {ledger_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            crate = tmp_root / "crates" / "crysirror-aoi"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "aoi-reopen\t0x63\tOpen\topen\treopened\n",
                encoding="utf-8",
            )
            try:
                report = scan_engine(tmp_root, "aoi")
            except NotImplementedError:
                raise
            except (ValueError, KeyError):
                report = None
            else:
                if not isinstance(report, dict) or not (
                    unadjudicated(report) > 0 or bool(report.get("errors"))
                ):
                    self.fail(f"reopened Aoi Open row must be rejected: {report}")


if __name__ == "__main__":
    unittest.main()

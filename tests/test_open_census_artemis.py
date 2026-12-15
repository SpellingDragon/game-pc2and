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
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 artemis check")


def _extract_entries(host_map_text: str, kind: str) -> list[tuple[str, str]]:
    pattern = rf'Entry\s*\{{\s*name:\s*"([^"]+)",\s*route:\s*Route::{kind}\("([^"]*)"\)'
    return re.findall(pattern, host_map_text)


def _read_tsv_rows(path: Path) -> list[dict[str, str]]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    headers = lines[0].split("\t")
    return [dict(zip(headers, line.split("\t"))) for line in lines[1:]]


class TestOpenCensusArtemis(unittest.TestCase):
    def test_artemis_unsupported_whitelist_pinned(self):
        NATIVE_TAGS = "NATIVE_TAGS"
        Route = "Route"
        root = crysirror_root()
        host_map_path = root / "crates" / "crysirror-artemis" / "src" / "host_map.rs"
        doc_path = root / "docs" / "native-api" / "artemis.md"
        rs_test_path = root / "crates" / "crysirror-artemis" / "tests" / "open_ledger.rs"

        self.assertTrue(host_map_path.is_file(), f"missing {host_map_path}")
        self.assertTrue(doc_path.is_file(), f"missing {doc_path}")
        self.assertTrue(rs_test_path.is_file(), f"missing Artemis open_ledger.rs: {rs_test_path}")

        host_map_text = host_map_path.read_text(encoding="utf-8")
        doc_text = doc_path.read_text(encoding="utf-8")
        self.assertIn(NATIVE_TAGS, host_map_text)
        self.assertIn(Route, host_map_text)

        unsupported_entries = _extract_entries(host_map_text, "Unsupported")
        self.assertGreaterEqual(len(unsupported_entries), 19)
        self.assertTrue(
            "UNSUPPORTED_WHITELIST" in host_map_text or "UnsupportedPolicy" in host_map_text,
            "host_map.rs must pin Route::Unsupported whitelist with policy category and rationale",
        )
        for name, reason in unsupported_entries:
            self.assertTrue(reason.strip(), f"Route::Unsupported({name}) missing policy reason")
            self.assertIn(name, doc_text, f"docs/native-api/artemis.md missing pinned refusal {name}")

    def _assert_rejected_scan(self, tmp_root: Path, scan_engine, unadjudicated, message: str):
        try:
            report = scan_engine(tmp_root, "artemis")
        except NotImplementedError:
            raise
        except (ValueError, KeyError):
            return
        if not isinstance(report, dict) or not (
            unadjudicated(report) > 0 or bool(report.get("errors"))
        ):
            self.fail(f"{message}: {report}")

    def test_artemis_rejects_unlisted_refusal(self):
        root = crysirror_root()
        rs_test_path = root / "crates" / "crysirror-artemis" / "tests" / "open_ledger.rs"
        self.assertTrue(rs_test_path.is_file(), f"missing Artemis open_ledger.rs: {rs_test_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            crate = tmp_root / "crates" / "crysirror-artemis"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "artemis-bad\tunlisted_refusal_tag\tUnsupported\tunsupported\t\n",
                encoding="utf-8",
            )
            self._assert_rejected_scan(
                tmp_root,
                scan_engine,
                unadjudicated,
                "unlisted/unreasoned refusal must be rejected",
            )

    def test_artemis_long_tail_adjudicated(self):
        Route = "Route"
        root = crysirror_root()
        host_map_path = root / "crates" / "crysirror-artemis" / "src" / "host_map.rs"
        ledger_path = root / "crates" / "crysirror-artemis" / "open-ledger.tsv"
        self.assertTrue(ledger_path.is_file(), f"missing Artemis open-ledger.tsv: {ledger_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")

        host_map_text = host_map_path.read_text(encoding="utf-8")
        self.assertIn(Route, host_map_text)
        open_entries = _extract_entries(host_map_text, "Open")
        self.assertEqual(len(open_entries), 10, f"expected 10 Route::Open entries, got {len(open_entries)}")

        rows = _read_tsv_rows(ledger_path)
        surfaces = {row.get("surface", "").strip() for row in rows}
        for name, _ in open_entries:
            self.assertIn(name, surfaces, f"Artemis open-ledger missing Route::Open row: {name}")
        for row in rows:
            self.assertIn(row.get("category", "").strip(), TERMINAL_CATEGORIES)
            self.assertTrue(row.get("evidence", "").strip())
        ids = {row.get("id", "").strip() for row in rows}
        self.assertEqual(len(ids), len(rows), "Artemis open-ledger has duplicate ids")
        satd_path = root / "crates" / "crysirror-artemis" / "SATD.md"
        self.assertTrue(satd_path.is_file(), f"missing Artemis SATD.md: {satd_path}")
        satd_sections = [
            f"SATD-{m.group(1)}"
            for m in re.finditer(r"^## SATD-([^\s(]+)", satd_path.read_text(encoding="utf-8"), re.M)
        ]
        self.assertEqual(len(satd_sections), 39, f"expected 39 SATD sections, got {len(satd_sections)}")
        for section in satd_sections:
            self.assertIn(section, surfaces, f"Artemis open-ledger missing SATD section row: {section}")

        from open_census import scan_engine, unadjudicated

        report = scan_engine(root, "artemis")
        self.assertEqual(unadjudicated(report), 0, f"Artemis still has unadjudicated rows: {report}")

    def test_artemis_rejects_reopened_open_row(self):
        root = crysirror_root()
        ledger_path = root / "crates" / "crysirror-artemis" / "open-ledger.tsv"
        self.assertTrue(ledger_path.is_file(), f"missing Artemis open-ledger.tsv: {ledger_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            crate = tmp_root / "crates" / "crysirror-artemis"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "artemis-reopen\tcallnative\tOpen\topen\treopened\n",
                encoding="utf-8",
            )
            self._assert_rejected_scan(
                tmp_root,
                scan_engine,
                unadjudicated,
                "reopened Open row must be rejected",
            )


if __name__ == "__main__":
    unittest.main()

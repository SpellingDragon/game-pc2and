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

EVIDENCE_PATH_RE = re.compile(r"\b(?:crates|docs)/[A-Za-z0-9_./-]+\.(?:rs|md|tsv)\b")


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-qlie").is_dir() and (
            candidate / "crates" / "crysirror-krkr"
        ).is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 qlie/krkr check")


def _extract_native_api_non_handled(doc_path: Path) -> list[tuple[str, str]]:
    """Extract all non-Handled API rows from the generated dispatch tables."""
    lines = doc_path.read_text(encoding="utf-8").splitlines()
    in_generated = False
    in_subselectors = False
    section = ""
    entries: list[tuple[str, str]] = []

    for line in lines:
        if "<!-- BEGIN GENERATED DISPATCH TABLES -->" in line:
            in_generated = True
            continue
        if not in_generated:
            continue
        if line.startswith("## "):
            section = line[3:].strip()
            if section.lower().startswith("subselectors"):
                in_subselectors = True
            continue
        if in_subselectors or not line.startswith("| "):
            continue
        parts = [part.strip() for part in line.strip("|").split("|")]
        if len(parts) != 5 or parts[0].startswith("---") or parts[0] == "ID / API":
            continue
        api_cell, _purpose, status, _gap, _src = parts
        if status != "Handled":
            surface = f"{section} :: {api_cell.strip('`')}"
            entries.append((surface, status))
    return entries


def _write_ledger(root: Path, engine: str, rows: list[str]) -> Path:
    crate_dir = root / "crates" / f"crysirror-{engine}"
    crate_dir.mkdir(parents=True, exist_ok=True)
    ledger = crate_dir / "open-ledger.tsv"
    header = "id\tsurface\tnative_status\tcategory\tevidence"
    ledger.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    return ledger


class TestOpenCensusQlieKrkr(unittest.TestCase):
    def test_qlie_and_krkr_open_ledgers_zero_unadjudicated(self):
        root = crysirror_root()
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import MANAGED_ENGINES, load_ledger, scan_engine, unadjudicated

        self.assertIn("qlie", MANAGED_ENGINES)
        self.assertIn("krkr", MANAGED_ENGINES)

        expectations = (
            ("qlie", 19, "QlieVm::snapshot / QlieVm::restore"),
            ("krkr", 116, "KrkrVm::snapshot / KrkrVm::restore"),
        )
        for engine, expected_doc_non_handled, checkpoint_surface in expectations:
            ledger_path = root / "crates" / f"crysirror-{engine}" / "open-ledger.tsv"
            doc_path = root / "docs" / "native-api" / f"{engine}.md"
            self.assertTrue(ledger_path.is_file(), f"missing {engine} open-ledger.tsv: {ledger_path}")
            self.assertTrue(doc_path.is_file(), f"missing {engine} native-api doc: {doc_path}")

            loaded = load_ledger(ledger_path)
            self.assertIsInstance(loaded, list)
            self.assertGreater(len(loaded), 0, f"{engine} open-ledger.tsv must not be empty")

            report = scan_engine(root, engine, require_non_empty=True)
            self.assertTrue(report["exists"], f"{engine} ledger must exist: {report}")
            self.assertEqual(report["errors"], [], f"{engine} ledger has errors: {report['errors']}")
            self.assertEqual(unadjudicated(report), 0, f"{engine} has unadjudicated rows: {report}")
            self.assertEqual(report["total"], len(loaded))
            self.assertEqual(sum(report["counts"].values()), len(loaded))

            ids = [row["id"] for row in report["rows"]]
            self.assertEqual(len(ids), len(set(ids)), f"duplicate id detected in {engine} ledger")

            surfaces = {row["surface"] for row in report["rows"]}
            doc_entries = _extract_native_api_non_handled(doc_path)
            self.assertEqual(
                len(doc_entries),
                expected_doc_non_handled,
                f"unexpected non-Handled count in {doc_path}",
            )
            missing_surfaces = [
                f"{surface} ({status})"
                for surface, status in doc_entries
                if surface not in surfaces
            ]
            self.assertEqual(
                missing_surfaces,
                [],
                f"{engine} open-ledger.tsv missing native-api non-Handled entries: {missing_surfaces}",
            )
            self.assertIn(
                checkpoint_surface,
                surfaces,
                f"{engine} open-ledger.tsv must adjudicate VM checkpoint refusal {checkpoint_surface!r}",
            )

            for row in report["rows"]:
                self.assertIn(row["category"], TERMINAL_CATEGORIES)
                self.assertTrue(row["evidence"].strip())
                referenced_paths = EVIDENCE_PATH_RE.findall(row["evidence"])
                self.assertTrue(
                    referenced_paths,
                    f"{engine} row {row['id']} evidence must cite a real CrySirror source/doc path: {row['evidence']!r}",
                )
                for rel_path in referenced_paths:
                    self.assertTrue(
                        (root / rel_path).is_file(),
                        f"{engine} row {row['id']} cites nonexistent file: {root / rel_path}",
                    )

    def test_qlie_krkr_rejects_unadjudicated_row(self):
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import load_ledger, scan_engine, unadjudicated

        bad_cases = (
            ("category-open", ["id-1\tsym\tOpen\topen\tcrates/crysirror-qlie/src/adapter.rs:1"]),
            ("category-partial", ["id-1\tsym\tPartial\tpartial\tcrates/crysirror-qlie/src/adapter.rs:1"]),
            ("category-deferred", ["id-1\tsym\tOpen\tdeferred\tcrates/crysirror-qlie/src/adapter.rs:1"]),
            ("category-tier-exempt", ["id-1\tsym\tOpen\ttier_exempt\tcrates/crysirror-qlie/src/adapter.rs:1"]),
            ("missing-evidence", ["id-1\tsym\tUnsupported\tunsupported\t"]),
            (
                "duplicate-id",
                [
                    "dup-1\tsym_a\tUnsupported\tunsupported\tcrates/crysirror-qlie/src/adapter.rs:1",
                    "dup-1\tsym_b\tUnsupported\tunsupported\tcrates/crysirror-qlie/src/adapter.rs:2",
                ],
            ),
        )

        for engine in ("qlie", "krkr"):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_root = Path(tmp)

                # Missing ledger file must be blocked.
                missing_root = tmp_root / "missing"
                missing_root.mkdir()
                missing_report = scan_engine(missing_root, engine)
                self.assertGreater(
                    unadjudicated(missing_report),
                    0,
                    f"{engine} missing ledger must be blocked: {missing_report}",
                )
                self.assertTrue(
                    missing_report["errors"],
                    f"{engine} missing ledger must record errors: {missing_report}",
                )

                # Header-only empty ledger must be blocked when require_non_empty=True.
                empty_root = tmp_root / "empty"
                _write_ledger(empty_root, engine, [])
                empty_report = scan_engine(empty_root, engine, require_non_empty=True)
                self.assertGreater(
                    unadjudicated(empty_report),
                    0,
                    f"{engine} empty ledger must be blocked under require_non_empty=True: {empty_report}",
                )
                self.assertTrue(
                    empty_report["errors"],
                    f"{engine} empty ledger must record errors: {empty_report}",
                )

                # Each malformed/unadjudicated row must be blocked.
                for label, rows in bad_cases:
                    case_root = tmp_root / label
                    ledger = _write_ledger(case_root, engine, rows)
                    report = scan_engine(case_root, engine)
                    self.assertGreater(
                        unadjudicated(report),
                        0,
                        f"{engine} {label} must fail unadjudicated > 0: {report}",
                    )
                    self.assertTrue(
                        report["errors"],
                        f"{engine} {label} must populate errors: {report}",
                    )
                    with self.assertRaises(ValueError, msg=f"{engine} {label} must fail strict load_ledger"):
                        load_ledger(ledger)

                # Standalone tier_exempt.json must be blocked even with valid ledger rows.
                exempt_root = tmp_root / "exempt_cfg"
                _write_ledger(
                    exempt_root,
                    engine,
                    [f"{engine}-ok\tsym\tUnsupported\tunsupported\tcrates/crysirror-{engine}/src/adapter.rs:1"],
                )
                (exempt_root / "crates" / f"crysirror-{engine}" / "tier_exempt.json").write_text(
                    '{"exempt": true}\n',
                    encoding="utf-8",
                )
                exempt_report = scan_engine(exempt_root, engine)
                self.assertGreater(
                    unadjudicated(exempt_report),
                    0,
                    f"{engine} tier_exempt.json must be rejected: {exempt_report}",
                )
                self.assertTrue(exempt_report["errors"])


if __name__ == "__main__":
    unittest.main()

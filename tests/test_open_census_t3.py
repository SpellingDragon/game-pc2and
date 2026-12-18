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

T3_ENGINES = ("reallive", "malie", "siglus")
T3_CRATE_DIRS = {
    "reallive": "crysirror-reallive",
    "malie": "crysirror-malie",
    "siglus": "crysirror-siglus-integrated",
}
TERMINAL_CATEGORIES = frozenset({
    "implemented",
    "unsupported",
    "host-substitute",
    "unreachable",
    "preprocess-substitute",
})
EVIDENCE_PATH_RE = re.compile(r"\b(?:crates|docs)/[A-Za-z0-9_./-]+\.(?:rs|md|tsv)\b")
EVIDENCE_LINE_RE = re.compile(
    r"\b((?:crates|docs)/[A-Za-z0-9_./-]+\.(?:rs|md|tsv))(?::(\d+)(?:-(\d+))?)?"
)


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if all((candidate / "crates" / crate).is_dir() for crate in T3_CRATE_DIRS.values()):
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for T3 open-census check")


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


def _write_ledger(root: Path, crate_dir_name: str, rows: list[str]) -> Path:
    crate_dir = root / "crates" / crate_dir_name
    crate_dir.mkdir(parents=True, exist_ok=True)
    ledger = crate_dir / "open-ledger.tsv"
    header = "id\tsurface\tnative_status\tcategory\tevidence"
    ledger.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    return ledger


class TestOpenCensusT3(unittest.TestCase):
    def test_t3_open_ledgers_zero_unadjudicated(self):
        root = crysirror_root()
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        import open_census
        from open_census import MANAGED_ENGINES, load_ledger, scan_engine, unadjudicated

        for engine in T3_ENGINES:
            self.assertIn(engine, MANAGED_ENGINES, f"{engine} absent from MANAGED_ENGINES")
        self.assertEqual(
            open_census.engine_crate_dir("siglus"),
            "crysirror-siglus-integrated",
        )
        self.assertEqual(open_census.engine_crate_dir("malie"), "crysirror-malie")
        self.assertEqual(open_census.engine_crate_dir("reallive"), "crysirror-reallive")

        reports = {}
        for engine in T3_ENGINES:
            crate_dir = T3_CRATE_DIRS[engine]
            ledger_path = root / "crates" / crate_dir / "open-ledger.tsv"
            self.assertTrue(
                ledger_path.is_file(),
                f"missing {engine} open-ledger.tsv: {ledger_path}",
            )
            loaded = load_ledger(ledger_path)
            self.assertIsInstance(loaded, list)
            self.assertGreater(len(loaded), 0, f"{engine} open-ledger.tsv must not be empty")

            report = scan_engine(root, engine, require_non_empty=True)
            reports[engine] = report
            self.assertTrue(report["exists"], f"{engine} ledger must exist: {report}")
            self.assertEqual(
                Path(report["ledger"]).resolve(),
                ledger_path.resolve(),
                f"{engine} ledger path mismatch: {report}",
            )
            self.assertEqual(report["errors"], [], f"{engine} ledger has errors: {report['errors']}")
            self.assertEqual(
                open_census.unadjudicated(report),
                0,
                f"{engine} has unadjudicated rows: {report}",
            )
            self.assertEqual(report["total"], len(loaded))
            self.assertEqual(sum(report["counts"].values()), len(loaded))

            ids = [row["id"] for row in report["rows"]]
            self.assertEqual(len(ids), len(set(ids)), f"duplicate id detected in {engine} ledger")
            for row in report["rows"]:
                self.assertIn(row["category"], TERMINAL_CATEGORIES)
                self.assertTrue(row["evidence"].strip())
                paths = EVIDENCE_PATH_RE.findall(row["evidence"])
                self.assertTrue(
                    paths,
                    f"{engine} row {row['id']} evidence cites no CrySirror source path: {row['evidence']!r}",
                )
                for rel_path in paths:
                    target = root / rel_path
                    self.assertTrue(
                        target.is_file(),
                        f"{engine} row {row['id']} cites nonexistent file: {target}",
                    )
                for rel_path, start, end in EVIDENCE_LINE_RE.findall(row["evidence"]):
                    target = root / rel_path
                    if not target.is_file():
                        continue
                    line_count = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
                    first = int(start) if start else 0
                    last = int(end) if end else first
                    if start:
                        self.assertTrue(
                            1 <= first <= last <= line_count,
                            f"{engine} row {row['id']} cites out-of-range lines "
                            f"{rel_path}:{start}-{end} (file has {line_count} lines)",
                        )

        # RealLive native-api doc non-Handled rows stay fully adjudicated.
        doc_path = root / "docs" / "native-api" / "reallive.md"
        self.assertTrue(doc_path.is_file(), f"missing RealLive native-api doc: {doc_path}")
        doc_entries = _extract_native_api_non_handled(doc_path)
        self.assertEqual(len(doc_entries), 25, "unexpected non-Handled count in reallive.md")
        surfaces = {row["surface"] for row in reports["reallive"]["rows"]}
        missing_surfaces = [
            f"{surface} ({status})"
            for surface, status in doc_entries
            if surface not in surfaces
        ]
        self.assertEqual(
            missing_surfaces,
            [],
            f"reallive open-ledger.tsv missing native-api non-Handled entries: {missing_surfaces}",
        )

        # Siglus ledger lives under the integrated runtime crate, not crysirror-siglus.
        siglus_ledger = root / "crates" / "crysirror-siglus-integrated" / "open-ledger.tsv"
        self.assertEqual(Path(reports["siglus"]["ledger"]).resolve(), siglus_ledger.resolve())
        self.assertFalse(
            (root / "crates" / "crysirror-siglus" / "open-ledger.tsv").is_file(),
            "siglus must not read a ledger from crates/crysirror-siglus",
        )

    def test_t3_census_rejects_missing_ledger(self):
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import load_ledger, scan_engine, unadjudicated

        bad_cases = (
            ("category-open", ["id-1\tsym\tOpen\topen\tcrates/crysirror-malie/src/adapter.rs:1"]),
            ("category-partial", ["id-1\tsym\tPartial\tpartial\tcrates/crysirror-malie/src/adapter.rs:1"]),
            ("category-deferred", ["id-1\tsym\tOpen\tdeferred\tcrates/crysirror-malie/src/adapter.rs:1"]),
            ("category-tier-exempt", ["id-1\tsym\tOpen\ttier_exempt\tcrates/crysirror-malie/src/adapter.rs:1"]),
            ("missing-evidence", ["id-1\tsym\tUnsupported\tunsupported\t"]),
            (
                "duplicate-id",
                [
                    "dup-1\tsym_a\tUnsupported\tunsupported\tcrates/crysirror-malie/src/adapter.rs:1",
                    "dup-1\tsym_b\tUnsupported\tunsupported\tcrates/crysirror-malie/src/adapter.rs:2",
                ],
            ),
        )

        for engine in T3_ENGINES:
            crate_dir = T3_CRATE_DIRS[engine]
            with tempfile.TemporaryDirectory() as tmp:
                tmp_root = Path(tmp)

                missing_root = tmp_root / "missing"
                missing_root.mkdir()
                missing_report = scan_engine(missing_root, engine)
                self.assertGreater(
                    unadjudicated(missing_report),
                    0,
                    f"{engine} missing ledger must be blocked: {missing_report}",
                )
                self.assertTrue(
                    any(crate_dir in error for error in missing_report["errors"]),
                    f"{engine} missing ledger error must name {crate_dir}: {missing_report}",
                )

                empty_root = tmp_root / "empty"
                _write_ledger(empty_root, crate_dir, [])
                empty_report = scan_engine(empty_root, engine, require_non_empty=True)
                self.assertGreater(
                    unadjudicated(empty_report),
                    0,
                    f"{engine} empty ledger must be blocked under require_non_empty=True: {empty_report}",
                )
                self.assertTrue(empty_report["errors"])

                for label, rows in bad_cases:
                    case_root = tmp_root / label
                    ledger = _write_ledger(case_root, crate_dir, rows)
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

                exempt_root = tmp_root / "exempt_cfg"
                _write_ledger(
                    exempt_root,
                    crate_dir,
                    [f"{engine}-ok\tsym\tUnsupported\tunsupported\tcrates/{crate_dir}/src/adapter.rs:1"],
                )
                (exempt_root / "crates" / crate_dir / "tier_exempt.json").write_text(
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

        # siglus resolves crates/crysirror-siglus-integrated, never crates/crysirror-siglus.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            decoy = _write_ledger(
                tmp_root,
                "crysirror-siglus",
                ["siglus-decoy\tScene.pck\tOpen\timplemented\tcrates/crysirror-siglus/src/adapter.rs:1"],
            )
            self.assertTrue(decoy.is_file())
            report = scan_engine(tmp_root, "siglus", require_non_empty=True)
            self.assertGreater(
                unadjudicated(report),
                0,
                f"siglus decoy ledger under crysirror-siglus must not satisfy the scan: {report}",
            )
            self.assertTrue(
                any("crysirror-siglus-integrated" in error for error in report["errors"]),
                f"siglus scan error must name crysirror-siglus-integrated: {report}",
            )

            _write_ledger(
                tmp_root,
                "crysirror-siglus-integrated",
                [
                    "siglus-scene-pack\tScene.pck\tHandled\timplemented\t"
                    "crates/crysirror-siglus-integrated/src/native_vm/resource.rs:1"
                ],
            )
            mapped = scan_engine(tmp_root, "siglus", require_non_empty=True)
            self.assertEqual(mapped["errors"], [], f"siglus mapped ledger errors: {mapped}")
            self.assertEqual(unadjudicated(mapped), 0)
            self.assertTrue(
                mapped["ledger"].replace("\\", "/").endswith(
                    "crates/crysirror-siglus-integrated/open-ledger.tsv"
                ),
                f"siglus ledger path must map to the integrated crate: {mapped['ledger']}",
            )


if __name__ == "__main__":
    unittest.main()

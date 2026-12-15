import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

SIX_ENGINES = ("aoi", "pasture", "srpgstudio", "artemis", "bishop", "willplus")
CANONICAL_CATEGORIES = frozenset({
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
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 open-census audit")


def _write_ledger(root: Path, engine: str, rows: list[str]) -> Path:
    crate_dir = root / "crates" / f"crysirror-{engine}"
    crate_dir.mkdir(parents=True, exist_ok=True)
    ledger = crate_dir / "open-ledger.tsv"
    header = "id\tsurface\tnative_status\tcategory\tevidence"
    ledger.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    return ledger


class TestOpenCensusCore(unittest.TestCase):
    def _require_open_census(self):
        census_path = SCRIPTS_DIR / "open_census.py"
        self.assertTrue(
            census_path.is_file(),
            f"missing universal open-census scanner: {census_path}",
        )

    def test_census_classifies_rows_into_five_categories(self):
        self._require_open_census()
        from open_census import CATEGORIES, load_ledger, scan_engine, unadjudicated

        self.assertEqual(set(CATEGORIES), CANONICAL_CATEGORIES)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = _write_ledger(
                root,
                "demo",
                [
                    "demo-1\tsyscall_a\tOpen\timplemented\tsrc/adapter.rs:10",
                    "demo-2\tsyscall_b\tUnsupported\tunsupported\tpolicy:platform-api",
                    "demo-3\tsyscall_c\tOpen\thost-substitute\tcrysirror-core::HostServices",
                    "demo-4\tsyscall_d\tOpen\tunreachable\tcallsite-census:0-refs",
                    "demo-5\tmovie_iv50\tOpen\tpreprocess-substitute\ttranscode_aoi_iv50_movies",
                ],
            )
            loaded = load_ledger(ledger)
            self.assertEqual(len(loaded), 5)
            report = scan_engine(root, "demo")
            self.assertIsInstance(report, dict)
            self.assertEqual(unadjudicated(report), 0)
            counts = report.get("counts", {})
            for category in CANONICAL_CATEGORIES:
                self.assertEqual(counts.get(category), 1, f"expected 1 row in {category}: {report}")

    def _assert_rejected(self, action, unadjudicated_fn, message: str):
        try:
            report = action()
        except NotImplementedError:
            raise
        except (ValueError, KeyError):
            return
        if not isinstance(report, dict) or not (
            unadjudicated_fn(report) > 0 or bool(report.get("errors"))
        ):
            self.fail(f"{message}: {report}")

    def test_census_rejects_unknown_category_and_missing_evidence(self):
        self._require_open_census()
        from open_census import CATEGORIES, load_ledger, scan_engine, unadjudicated

        self.assertEqual(len(CATEGORIES), 5)
        with tempfile.TemporaryDirectory() as tmp:
            root_unknown = Path(tmp) / "unknown"
            ledger_unknown = _write_ledger(
                root_unknown,
                "demo",
                ["demo-1\tsyscall_x\tOpen\tdeferred\twaiting-for-m3"],
            )

            def _scan_unknown():
                loaded = load_ledger(ledger_unknown)
                self.assertTrue(loaded)
                return scan_engine(root_unknown, "demo")

            self._assert_rejected(_scan_unknown, unadjudicated, "unknown category must be rejected")

            root_missing_ev = Path(tmp) / "missing_ev"
            _write_ledger(
                root_missing_ev,
                "demo",
                ["demo-2\tsyscall_y\tOpen\tunreachable\t"],
            )
            self._assert_rejected(
                lambda: scan_engine(root_missing_ev, "demo"),
                unadjudicated,
                "missing evidence must be rejected",
            )

    def test_live_census_has_zero_unadjudicated_rows(self):
        self._require_open_census()
        from open_census import CATEGORIES, load_ledger, scan_engine, unadjudicated

        self.assertEqual(set(CATEGORIES), CANONICAL_CATEGORIES)
        root = crysirror_root()
        for engine in SIX_ENGINES:
            ledger = root / "crates" / f"crysirror-{engine}" / "open-ledger.tsv"
            self.assertTrue(ledger.is_file(), f"missing open-ledger.tsv for {engine}: {ledger}")
            self.assertIsNotNone(load_ledger(ledger))
            report = scan_engine(root, engine)
            self.assertEqual(
                unadjudicated(report),
                0,
                f"{engine} has unadjudicated open-census rows: {report}",
            )
            self.assertFalse(report.get("errors"), f"{engine} census errors: {report}")

    def test_live_census_rejects_tier_exemption(self):
        self._require_open_census()
        from open_census import CATEGORIES, load_ledger, scan_engine, unadjudicated

        self.assertEqual(len(CATEGORIES), 5)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = _write_ledger(
                root,
                "demo",
                ["demo-1\tsyscall_z\tOpen\ttier_exempt\tM2 分层豁免"],
            )
            (root / "crates" / "crysirror-demo" / "tier_exempt.json").write_text(
                '{"tier_exempt": ["syscall_z"]}\n',
                encoding="utf-8",
            )

            def _scan_exempt():
                _ = load_ledger(ledger)
                return scan_engine(root, "demo")

            self._assert_rejected(
                _scan_exempt,
                unadjudicated,
                "tier_exempt / M2 分层豁免 must be rejected",
            )
        live_root = crysirror_root()
        for engine in SIX_ENGINES:
            self.assertFalse(
                (live_root / "crates" / f"crysirror-{engine}" / "tier_exempt.json").exists(),
                f"tier_exempt config forbidden on {engine}",
            )

    def test_load_ledger_returns_none_when_missing_and_rejects_malformed_tsv(self):
        self._require_open_census()
        from open_census import load_ledger

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(load_ledger(root / "crates" / "crysirror-demo" / "open-ledger.tsv"))

            crate = root / "crates" / "crysirror-demo"
            crate.mkdir(parents=True)

            empty_ledger = crate / "open-ledger.tsv"
            empty_ledger.write_text("# comment only\n\n", encoding="utf-8")
            with self.assertRaises((ValueError, KeyError)):
                load_ledger(empty_ledger)

            bad_header = crate / "bad-header.tsv"
            bad_header.write_text("id\tsurface\tcategory\tevidence\n", encoding="utf-8")
            with self.assertRaises((ValueError, KeyError)):
                load_ledger(bad_header)

            bad_cols = crate / "bad-cols.tsv"
            bad_cols.write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "demo-1\tsyscall_a\tOpen\timplemented\n",
                encoding="utf-8",
            )
            with self.assertRaises((ValueError, KeyError)) as ctx_cols:
                load_ledger(bad_cols)
            self.assertIn(":2:", str(ctx_cols.exception))

            bad_cat = crate / "bad-cat.tsv"
            bad_cat.write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "demo-1\tsyscall_a\tOpen\tpartial\tsrc/a.rs:1\n",
                encoding="utf-8",
            )
            with self.assertRaises((ValueError, KeyError)) as ctx_cat:
                load_ledger(bad_cat)
            self.assertIn(":2:", str(ctx_cat.exception))

            bad_ev = crate / "bad-ev.tsv"
            bad_ev.write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "demo-1\tsyscall_a\tOpen\tunreachable\t   \n",
                encoding="utf-8",
            )
            with self.assertRaises((ValueError, KeyError)) as ctx_ev:
                load_ledger(bad_ev)
            self.assertIn(":2:", str(ctx_ev.exception))

    def test_scan_engine_flags_missing_ledger_malformed_rows_and_tier_exempt_config(self):
        self._require_open_census()
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            missing_root = Path(tmp) / "missing"
            missing_root.mkdir()
            self._assert_rejected(
                lambda: scan_engine(missing_root, "demo"),
                unadjudicated,
                "missing open-ledger.tsv must be reported as unadjudicated/error",
            )

            exempt_root = Path(tmp) / "exempt"
            _write_ledger(
                exempt_root,
                "demo",
                ["demo-1\tsyscall_a\tOpen\timplemented\tsrc/adapter.rs:10"],
            )
            (exempt_root / "crates" / "crysirror-demo" / "tier_exempt.json").write_text(
                '{"tier_exempt": ["syscall_a"]}\n',
                encoding="utf-8",
            )
            self._assert_rejected(
                lambda: scan_engine(exempt_root, "demo"),
                unadjudicated,
                "standalone tier_exempt.json must be rejected even with valid ledger rows",
            )

            bad_col_root = Path(tmp) / "bad_col"
            _write_ledger(
                bad_col_root,
                "demo",
                ["demo-1\tsyscall_a\tOpen\timplemented"],
            )
            self._assert_rejected(
                lambda: scan_engine(bad_col_root, "demo"),
                unadjudicated,
                "malformed TSV column count must be rejected",
            )

    def test_scan_engine_empty_ledger_idempotent_and_direct_unadjudicated(self):
        self._require_open_census()
        from open_census import load_ledger, scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            crate = root / "crates" / "crysirror-demo"
            crate.mkdir(parents=True)
            ledger = crate / "open-ledger.tsv"
            ledger.write_text(
                "# zero open rows\n"
                "id\tsurface\tnative_status\tcategory\tevidence\n\n",
                encoding="utf-8",
            )
            before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
            self.assertEqual(load_ledger(ledger), [])
            first = scan_engine(root, "demo")
            second = scan_engine(root, "demo")
            after = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))

            self.assertEqual(before, after)
            self.assertEqual(first, second)
            self.assertEqual(unadjudicated(first), 0)
            self.assertEqual(first.get("errors"), [])
            for cat in CANONICAL_CATEGORIES:
                self.assertEqual(first["counts"].get(cat), 0)

        self.assertEqual(
            unadjudicated(
                {
                    "rows": [
                        {"category": "implemented", "evidence": "src/a.rs:1"},
                        {"category": "open", "evidence": "x"},
                        {"category": "unreachable", "evidence": ""},
                        {"evidence": "missing-cat"},
                    ]
                }
            ),
            3,
        )


if __name__ == "__main__":
    unittest.main()

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

README_PATH = REPO_ROOT / "skills" / "pc2android" / "README.md"
CHANGELOG_PATH = REPO_ROOT / "skills" / "pc2android" / "CHANGELOG.md"

CANONICAL_CHINESE = (
    "已实现",
    "Unsupported",
    "宿主替代",
    "静态不可达",
    "资源预处理替代",
)


class TestOpenCensusRelease(unittest.TestCase):
    def test_release_docs_record_m2_single_layer(self):
        self.assertTrue(README_PATH.is_file(), f"missing {README_PATH}")
        self.assertTrue(CHANGELOG_PATH.is_file(), f"missing {CHANGELOG_PATH}")

        readme = README_PATH.read_text(encoding="utf-8")
        changelog = CHANGELOG_PATH.read_text(encoding="utf-8")

        self.assertIn("m2-zero-unadjudicated-open", changelog)
        self.assertTrue(
            "单层" in changelog and ("零未裁定" in changelog or "实质零 Open" in changelog),
            "CHANGELOG.md must record M2 single-layer zero-unadjudicated gate",
        )
        self.assertTrue(
            "单层" in readme and ("零未裁定" in readme or "实质零 Open" in readme),
            "README.md must record single-layer zero-unadjudicated quality contract",
        )
        for term in CANONICAL_CHINESE:
            self.assertIn(term, readme, f"README.md missing canonical adjudication term: {term}")

    def _assert_rejects_tier_exemption_claim(self):
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        readme = README_PATH.read_text(encoding="utf-8")
        changelog = CHANGELOG_PATH.read_text(encoding="utf-8")
        self.assertIn("m2-zero-unadjudicated-open", changelog)
        self.assertNotIn("tier_exempt", readme)
        self.assertNotIn("tier_exempt", changelog)

        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            crate = tmp_root / "crates" / "crysirror-demo"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "rel-bad\tsym\tOpen\ttier_exempt\tM2 分层豁免\n",
                encoding="utf-8",
            )
            try:
                report = scan_engine(tmp_root, "demo")
            except NotImplementedError:
                raise
            except (ValueError, KeyError):
                report = None
            else:
                if not isinstance(report, dict) or not (
                    unadjudicated(report) > 0 or bool(report.get("errors"))
                ):
                    self.fail(f"tier-exemption claim must be rejected: {report}")

    def test_release_docs_rejects_tier_exemption_claim(self):
        self._assert_rejects_tier_exemption_claim()

    def test_release_docs_reject_tier_exemption_claim(self):
        self._assert_rejects_tier_exemption_claim()


if __name__ == "__main__":
    unittest.main()

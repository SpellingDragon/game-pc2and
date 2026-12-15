import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

CANONICAL_TERMS = (
    ("implemented", "已实现"),
    ("unsupported", "Unsupported"),
    ("host-substitute", "宿主替代"),
    ("unreachable", "静态不可达"),
    ("preprocess-substitute", "资源预处理替代"),
)


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-srpgstudio").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 vocabulary check")


class TestOpenCensusVocab(unittest.TestCase):
    def test_vocabulary_docs_match_canonical_categories(self):
        root = crysirror_root()
        doc_path = root / "docs" / "native-api" / "open-adjudication.md"
        self.assertTrue(doc_path.is_file(), f"missing canonical vocabulary doc: {doc_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")

        text = doc_path.read_text(encoding="utf-8")
        for slug, zh in CANONICAL_TERMS:
            self.assertIn(slug, text, f"open-adjudication.md missing canonical slug {slug}")
            self.assertIn(zh, text, f"open-adjudication.md missing Chinese term {zh}")
        self.assertTrue(
            "反例" in text or "counter-example" in text.lower() or "禁止" in text,
            "open-adjudication.md must include counter-examples for misused status terms",
        )
        for engine in ("aoi", "pasture", "srpgstudio", "artemis", "bishop", "willplus"):
            self.assertIn(
                f"crates/crysirror-{engine}/open-ledger.tsv",
                text,
                f"open-adjudication.md missing ledger anchor for {engine}",
            )
        self.assertIn(
            "SATD-bishop-snapshot",
            text,
            "open-adjudication.md must archive the SATD-bishop-snapshot ruling",
        )

        from open_census import CATEGORIES

        self.assertEqual(set(CATEGORIES), {slug for slug, _ in CANONICAL_TERMS})
        self.assertEqual(tuple(CATEGORIES), tuple(slug for slug, _ in CANONICAL_TERMS))

    def test_vocabulary_rejects_mixed_terms(self):
        root = crysirror_root()
        doc_path = root / "docs" / "native-api" / "open-adjudication.md"
        self.assertTrue(doc_path.is_file(), f"missing canonical vocabulary doc: {doc_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        for mixed_term in ("partial", "deferred", "open", "tier_exempt"):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_root = Path(tmp)
                crate = tmp_root / "crates" / "crysirror-demo"
                crate.mkdir(parents=True)
                (crate / "open-ledger.tsv").write_text(
                    "id\tsurface\tnative_status\tcategory\tevidence\n"
                    f"vocab-bad\tsym\tOpen\t{mixed_term}\tmixed-term-check\n",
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
                        self.fail(f"mixed status term {mixed_term!r} must be rejected: {report}")


if __name__ == "__main__":
    unittest.main()

import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.test_zero_open_gate import evaluate_runtime_evidence_bound  # noqa: E402

EVIDENCE_PATH = (
    REPO_ROOT
    / "openspec"
    / "changes"
    / "archive"
    / "2026-12-15-m2-zero-unadjudicated-open"
    / "acceptance"
    / "runtime-evidence.tsv"
)
REQUIRED_ENGINES = ("willplus", "aoi", "pasture", "srpgstudio", "artemis", "bishop", "krkr")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class TestOpenCensusEvidence(unittest.TestCase):
    def test_m2_runtime_evidence_bound_to_current_builds(self):
        self.assertTrue(EVIDENCE_PATH.is_file(), f"missing M2 runtime-evidence.tsv: {EVIDENCE_PATH}")
        rows = {}
        for line in EVIDENCE_PATH.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#") or line.startswith("engine\t"):
                continue
            cols = line.split("\t")
            rows[cols[0].strip()] = cols

        for engine in REQUIRED_ENGINES:
            errs = evaluate_runtime_evidence_bound(EVIDENCE_PATH, engine)
            self.assertEqual(errs, [], f"{engine} runtime evidence not bound: {errs}")
            cols = rows[engine]
            self.assertRegex(cols[1].strip().lower(), SHA256_RE, f"{engine} invalid source_sha")
            self.assertRegex(cols[2].strip().lower(), SHA256_RE, f"{engine} invalid artifact_sha")
            self.assertRegex(cols[3].strip().lower(), SHA256_RE, f"{engine} invalid installed_sha")
            self.assertEqual(cols[2].strip().lower(), cols[3].strip().lower())
            self.assertEqual(cols[5].strip(), "0")
            if len(cols) > 6:
                self.assertEqual(cols[6].strip(), "pass")

    def test_m2_runtime_evidence_rejects_unbound_sha(self):
        self.assertTrue(EVIDENCE_PATH.is_file(), f"missing M2 runtime-evidence.tsv: {EVIDENCE_PATH}")
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "runtime-evidence.tsv"
            bad.write_text(
                "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\n"
                "aoi\taaa\tbbb\tccc\tsilent\t1\n",
                encoding="utf-8",
            )
            errs = evaluate_runtime_evidence_bound(bad, "aoi")
            self.assertEqual(len(errs), 3, f"expected sha-mismatch + audio + gap errors, got {errs}")


if __name__ == "__main__":
    unittest.main()

import inspect
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import pc2android  # noqa: E402
from pc2android import evaluate_delivery_steps_zero_open  # noqa: E402


class TestOpenCensusDelivery(unittest.TestCase):
    def test_delivery_gate_applies_single_layer_census(self):
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        self.assertTrue(callable(scan_engine))
        self.assertTrue(callable(unadjudicated))

        stage_src = inspect.getsource(pc2android.stage_crysirror_game)
        gate_src = inspect.getsource(evaluate_delivery_steps_zero_open)
        self.assertTrue(
            "open_census" in stage_src or "open-census" in stage_src or "open_census" in gate_src,
            "pc2android delivery path must wire single-layer open_census checks",
        )

        clean_tsv = (
            "step\tplane\taction\tdelta\tstatus\tnote\n"
            "open-census\tgate\tscan\t0\tpassed\tunadjudicated=0;single-layer\n"
            "control-enter\tcontrol\tENTER\t0.1\tpassed\tok\n"
        )
        self.assertEqual(evaluate_delivery_steps_zero_open(clean_tsv), [])

    def test_delivery_gate_rejects_unadjudicated_open(self):
        bad_unadjudicated = (
            "step\tplane\taction\tdelta\tstatus\tnote\n"
            "open-census\tgate\tscan\t0\tpassed\tunadjudicated=3\n"
        )
        blockers_unadj = evaluate_delivery_steps_zero_open(bad_unadjudicated)
        self.assertTrue(
            blockers_unadj,
            "evaluate_delivery_steps_zero_open must block unadjudicated>0 even if status claims passed",
        )

        bad_tier_exempt = (
            "step\tplane\taction\tdelta\tstatus\tnote\n"
            "open-census\tgate\tscan\t0\tpassed\ttier_exempt=M2\n"
        )
        blockers_exempt = evaluate_delivery_steps_zero_open(bad_tier_exempt)
        self.assertTrue(
            blockers_exempt,
            "evaluate_delivery_steps_zero_open must reject tier_exempt bypass claims",
        )


if __name__ == "__main__":
    unittest.main()

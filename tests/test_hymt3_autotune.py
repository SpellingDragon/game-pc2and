"""01-defaults 01.3：并发数自动评估——按行/秒取优、平局取小、超预算停止、probe 异常回基线。

probe 与时钟都是注入的替身，结论不依赖真实耗时，所以同一输入必得同一输出。
测试名按 closure.tsv 冻结，改名 = 重开叶。
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import hymt3_settings  # noqa: E402


class FakeClock:
    """按给定步进推进的单调时钟替身；步进用尽后停在最后一个值。"""

    def __init__(self, steps):
        self.steps = list(steps)
        self.index = 0

    def __call__(self):
        value = self.steps[min(self.index, len(self.steps) - 1)]
        self.index += 1
        return value


def rates(mapping):
    return lambda workers: mapping[workers]


class TestHymt3Autotune(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-autotune-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        hymt3_settings.REMEDIATION.clear()
        self.addCleanup(hymt3_settings.REMEDIATION.clear)

    def test_autotune_prefers_higher_throughput(self):
        probe = rates({8: 10.0, 4: 6.0})
        workers = hymt3_settings.autotune_workers(probe, 8, clock=FakeClock([0, 1, 2, 3]))
        self.assertEqual(8, workers)
        self.assertIn('hymt3 auto-tune: workers=8', ' | '.join(hymt3_settings.REMEDIATION))

    def test_autotune_probe_error_returns_baseline(self):
        def probe(workers):
            raise RuntimeError('llama-server not ready')

        workers = hymt3_settings.autotune_workers(probe, 8, clock=FakeClock([0, 1, 2, 3]))
        self.assertEqual(8, workers)
        recorded = ' | '.join(hymt3_settings.REMEDIATION)
        self.assertIn('auto-tune', recorded)
        self.assertIn('llama-server not ready', recorded)

    def test_autotune_recovers_to_baseline_then_succeeds(self):
        def broken(workers):
            raise RuntimeError('llama-server not ready')

        self.assertEqual(8, hymt3_settings.autotune_workers(broken, 8, clock=FakeClock([0, 1, 2, 3])))
        self.assertIn('auto-tune', ' | '.join(hymt3_settings.REMEDIATION))
        healthy = rates({8: 6.0, 4: 9.0})
        self.assertEqual(4, hymt3_settings.autotune_workers(healthy, 8, clock=FakeClock([0, 1, 2, 3])))
        self.assertEqual(4, hymt3_settings.autotune_workers(healthy, 8, clock=FakeClock([0, 1, 2, 3])))

    def test_tie_goes_to_the_smaller_worker_count(self):
        probe = rates({8: 5.0, 4: 5.0})
        self.assertEqual(4, hymt3_settings.autotune_workers(probe, 8, clock=FakeClock([0, 1, 2, 3])))

    def test_budget_exhaustion_keeps_the_best_result_so_far(self):
        calls = []

        def probe(workers):
            calls.append(workers)
            return 10.0 if workers == 8 else 20.0

        workers = hymt3_settings.autotune_workers(
            probe, 8, budget_s=60.0, clock=FakeClock([0, 120]))
        self.assertEqual(8, workers)
        self.assertEqual([8], calls)
        self.assertIn('budget', ' | '.join(hymt3_settings.REMEDIATION))

    def test_half_baseline_never_drops_below_one(self):
        calls = []

        def probe(workers):
            calls.append(workers)
            return float(workers)

        self.assertEqual(1, hymt3_settings.autotune_workers(probe, 1, clock=FakeClock([0, 1, 2, 3])))
        self.assertEqual([1, 1], calls)

    def test_same_input_gives_the_same_output(self):
        probe = rates({8: 10.0, 4: 6.0})
        results = {hymt3_settings.autotune_workers(probe, 8, clock=FakeClock([0, 1, 2, 3]))
                   for _ in range(10)}
        self.assertEqual({8}, results)

    def test_baseline_workers_stays_within_bounds(self):
        workers = hymt3_settings.baseline_workers()
        self.assertGreaterEqual(workers, 1)
        self.assertLessEqual(workers, 16)


if __name__ == '__main__':
    unittest.main()

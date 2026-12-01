"""Day-1 gate for the symptom anchor (design D5, R33).

The symptom suite is the end-to-end translation of the user request: four
engines, synthetic archive in, override pack out, bytes of the originals
unchanged. It is expected to be red until every engine adapter exists. This
gate exits 0 only while all four named tests are red; a single green test means
the anchor already started passing and the gate no longer describes the
day-1 state, so it must not be reported as a pass.

Exit codes: 0 = all four named tests red, 1 = at least one green,
2 = the suite did not load in the expected shape.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXPECTED = (
    'test_all_engines_roundtrip',
    'test_symptom_original_archive_hash_changed_rejected',
    'test_symptom_unmatched_text_preserved',
    'test_crossread_mismatch_rejected',
)


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


def main():
    try:
        from tests import test_localization_symptom as module
        suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    except Exception as error:  # noqa: BLE001 - the shape check must not crash
        print(f'symptom gate: suite did not load: {error}')
        return 2
    status = {}
    for test in flatten(suite):
        result = unittest.TestResult()
        test(result)
        red = bool(result.failures or result.errors)
        status[test._testMethodName] = 'red' if red else 'green'
    missing = [name for name in EXPECTED if name not in status]
    if missing:
        print('symptom gate: suite shape changed, missing: ' + ', '.join(missing))
        return 2
    for name in EXPECTED:
        print(f'{status[name]:5s} {name}')
    green = [name for name in EXPECTED if status[name] == 'green']
    if green:
        print('symptom gate: anchor no longer red for: ' + ', '.join(green))
        return 1
    print('symptom gate: all four named tests are red (day-1 state)')
    return 0


if __name__ == '__main__':
    sys.exit(main())

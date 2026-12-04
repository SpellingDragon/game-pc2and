"""Day-1 gate for the Studio symptom anchor (design D5/D8, R33).

The symptom suite is the end-to-end translation of the user's words S1-S6:
what options appear after import, what happens when nothing is specified,
whether enabling translation runs unattended, whether an RPG Maker game gets
translated, whether a legacy backend still works, whether the README documents
the Windows GUI. It is red until every domain lands.

Exit codes: 0 = all six named tests red (day-1 / rollback state),
1 = at least one named test already green, 2 = suite did not load as expected.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for entry in (ROOT, ROOT / 'skills' / 'pc2android' / 'scripts'):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

EXPECTED = (
    'test_user_sees_only_applicable_options',
    'test_no_option_means_recommended_default',
    'test_enabled_translation_runs_automatically',
    'test_rpgm_game_gets_translated_end_to_end',
    'test_legacy_backend_without_options_still_works',
    'test_readme_documents_windows_gui',
)


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


class Recorder(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.outcome = {}

    def addSuccess(self, test):
        super().addSuccess(test)
        self.outcome[test._testMethodName] = 'green'

    def addError(self, test, err):
        super().addError(test, err)
        self.outcome[test._testMethodName] = 'red'

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.outcome[test._testMethodName] = 'red'


def main():
    try:
        from tests import test_studio_options_symptom as module
    except Exception as error:  # noqa: BLE001 — any import failure is still "suite did not load"
        print(f'suite did not load: {error!r}')
        return 2
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    names = [test._testMethodName for test in flatten(suite)]
    if sorted(names) != sorted(EXPECTED):
        print(f'unexpected suite shape: {sorted(names)}')
        return 2
    result = unittest.TextTestRunner(stream=open('/dev/null', 'w'), resultclass=Recorder, verbosity=0).run(suite)
    green = [name for name in EXPECTED if result.outcome.get(name) != 'red']
    for name in EXPECTED:
        print(f'{name}: {result.outcome.get(name, "missing")}')
    if green:
        print(f'gate does not describe day-1 state, green tests: {green}')
        return 1
    print('all six symptom tests red (day-1 / rollback state)')
    return 0


if __name__ == '__main__':
    sys.exit(main())

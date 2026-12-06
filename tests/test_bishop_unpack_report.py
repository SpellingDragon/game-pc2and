"""Contract for the Bishop unpack report produced by leaf 02.8.

The report lives outside the repository at
~/.pc2android/analysis/bishop-unpack/02-8-report.md because it describes
reverse-engineering results on the user's installed game.  A missing report
is a named gap: the leaf is not complete and the tests skip with a reason.

Required report lines:

    verdict: six_readable | six_unreadable | selfcheck_blocked | authorization_blocked
    oep_reached: yes | no

`six_readable` may only be claimed after the payload OEP was reached and
sec12 was observed filled; claiming readable without OEP is the failure
path pinned by the negative anchor.
"""

import os
import re
import unittest
from pathlib import Path

REPORT_ENV = 'PC2A_BISHOP_UNPACK_REPORT'
DEFAULT_REPORT = (
    Path.home() / '.pc2android' / 'analysis' / 'bishop-unpack' / '02-8-report.md'
)

VERDICTS = {'six_readable', 'six_unreadable', 'selfcheck_blocked', 'authorization_blocked'}
OEP_VALUES = {'yes', 'no'}

VERDICT_RE = re.compile(r'^verdict:\s*(\S+)\s*$', re.MULTILINE)
OEP_RE = re.compile(r'^oep_reached:\s*(\S+)\s*$', re.MULTILINE)


def load_report(case):
    override = os.environ.get(REPORT_ENV)
    path = Path(override) if override else DEFAULT_REPORT
    if not path.is_file():
        if override:
            case.fail(f'{REPORT_ENV}={path} is not a file')
        case.skipTest(
            f'report missing at {path}: leaf 02.8 not yet complete (named gap)'
        )
    return path.read_text(encoding='utf-8', errors='replace')


class TestBishopUnpackReport(unittest.TestCase):
    def test_bishop_unpack_report_records_verdict(self):
        text = load_report(self)
        verdict = VERDICT_RE.search(text)
        self.assertIsNotNone(verdict, 'report must carry a verdict: line')
        self.assertIn(verdict.group(1), VERDICTS)
        oep = OEP_RE.search(text)
        self.assertIsNotNone(oep, 'report must carry an oep_reached: line')
        self.assertIn(oep.group(1), OEP_VALUES)
        if verdict.group(1) == 'six_readable':
            self.assertEqual(
                oep.group(1), 'yes', 'six_readable requires oep_reached: yes'
            )

    def test_unpack_report_never_claims_beyond_oep(self):
        text = load_report(self)
        verdict = VERDICT_RE.search(text)
        oep = OEP_RE.search(text)
        if verdict and verdict.group(1) == 'six_readable':
            self.assertTrue(
                oep and oep.group(1) == 'yes',
                'six names may only be claimed readable after reaching OEP',
            )


if __name__ == '__main__':
    unittest.main()

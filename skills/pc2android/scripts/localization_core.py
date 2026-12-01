"""Report contract shared by every engine localization adapter.

The adapters run without any engine-side translation hook: they read the
original archives, inject catalog text and write one override artifact (a pack
or a loose scene set) next to the game. Every adapter therefore reports the
same facts (design D6, frozen keys). A missing key is a failed run, not a
warning: the caller stages the game and has no other place to learn that the
injection did not happen.
"""
from pathlib import Path

REPORT_KEYS = (
    'engine',
    'scripts_total',
    'matched',
    'multiline',
    'unmatched',
    'override_path',
    'original_unchanged',
    'encoding',
)
_COUNT_KEYS = ('scripts_total', 'matched', 'multiline', 'unmatched')


def validate_report(report: dict) -> None:
    """Raise KeyError/ValueError unless ``report`` satisfies the D6 schema."""
    if not isinstance(report, dict):
        raise TypeError('localization report must be a dict')
    missing = [key for key in REPORT_KEYS if key not in report]
    if missing:
        raise KeyError(
            'localization report missing keys: ' + ', '.join(missing)
        )
    if not isinstance(report['engine'], str) or not report['engine']:
        raise ValueError('localization report engine must be a non-empty string')
    for key in _COUNT_KEYS:
        value = report[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f'localization report {key} must be a non-negative integer')
    if not isinstance(report['override_path'], str) or not report['override_path']:
        raise ValueError('localization report override_path must be a non-empty string')
    if not Path(report['override_path']).is_absolute():
        raise ValueError('localization report override_path must be absolute (game_root must be absolute)')
    if report['original_unchanged'] is not True:
        raise ValueError('localization report original_unchanged must be True')
    if not isinstance(report['encoding'], str) or not report['encoding']:
        raise ValueError('localization report encoding must be a non-empty string')

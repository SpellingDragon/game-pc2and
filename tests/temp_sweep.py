"""Reap stale ``p2a-*`` temp dirs that killed test runs leave behind.

``mkdtemp`` cleanup only runs on a normal exit; a timeout SIGTERM/SIGKILL
keeps the whole staging clone (2-8 GB per device or localization round
was measured; ~85 GB had accumulated by 2026-12-10). The sweep deletes
``p2a-*`` entries older than ``max_age_hours`` at each harness start —
live runs are younger than the age bound, so a concurrent suite is never
touched, and the next run after any kill reclaims the leak.
"""
import shutil
import tempfile
import time
from pathlib import Path

MAX_AGE_HOURS = 3


def sweep_stale_p2a(prefix='p2a-', max_age_hours=MAX_AGE_HOURS):
    """Delete ``prefix`` entries under the system temp dir older than the bound."""
    root = Path(tempfile.gettempdir())
    cutoff = time.time() - max_age_hours * 3600
    removed = 0
    for entry in root.glob(f'{prefix}*'):
        try:
            if entry.stat().st_mtime >= cutoff:
                continue
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
            removed += 1
        except OSError:
            continue
    return removed

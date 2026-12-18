import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)

PATCH_FUNCTIONS = (
    'patch_crysirror_qlie_config',
    'patch_crysirror_qlie_position_semantics',
    'patch_crysirror_qlie_button_dispatch',
    'patch_crysirror_qlie_input_thread',
    'patch_crysirror_qlie_system_cleanup',
    'patch_crysirror_qlie_sound_fallback',
    'patch_crysirror_qlie_collision_placeholder',
    'patch_crysirror_qlie_external_values',
    'patch_crysirror_qlie_presentation',
    'patch_crysirror_qlie_save_restore',
    'patch_crysirror_qlie_pacing',
    'patch_crysirror_qlie_determinism',
    'patch_crysirror_snapshot_nesting',
    'patch_crysirror_audio',
    'patch_crysirror_qlie_final_sync',
)


def write_baseline_tree(root):
    source = Path(root) / 'crysirror'
    (source / 'crates/crysirror-mobile').mkdir(parents=True, exist_ok=True)
    (source / 'Cargo.toml').write_text('[workspace]\n', encoding='utf-8')
    for relative, markers in pc2android.CRYSIRROR_FORK_BASELINE.items():
        path = source / Path(relative).parent
        path.mkdir(parents=True, exist_ok=True)
        (source / relative).write_text('\n'.join(markers) + '\n', encoding='utf-8')
    return source


def tree_digest(root):
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(Path(root).rglob('*'))
        if path.is_file()
    }


class CrySirrorPreparationTests(unittest.TestCase):
    def test_fresh_clone_passes_fork_baseline(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            home = Path(temporary)
            target = home / 'crysirror'

            def fake_clone(command, env=None, cwd=None):
                self.assertIn('clone', command)
                self.assertIn('--depth', command)
                self.assertIn(pc2android.CRYSIRROR_REPOSITORY, command)
                write_baseline_tree(home)

            with mock.patch.object(pc2android, 'TOOLCHAIN_HOME', home), \
                    mock.patch.dict(os.environ, {'CRYSIRROR_SOURCE': ''}), \
                    mock.patch.object(pc2android.shutil, 'which', return_value='/usr/bin/git'), \
                    mock.patch.object(pc2android, 'run', side_effect=fake_clone):
                for _ in range(2):
                    shutil.rmtree(target, ignore_errors=True)
                    source = pc2android.ensure_crysirror_source()
                    self.assertEqual(source, target.resolve())
                    before = tree_digest(source)
                    result = pc2android.verify_crysirror_fork_baseline(source)
                    self.assertEqual(
                        result['anchor_count'],
                        sum(len(v) for v in pc2android.CRYSIRROR_FORK_BASELINE.values()))
                    self.assertEqual(before, tree_digest(source))

    def test_ensure_rejects_stale_baseline_tree(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            source = write_baseline_tree(temporary)
            render = source / 'crates/crysirror-qlie/src/adapter/render.rs'
            text = render.read_text(encoding='utf-8')
            render.write_text(
                text.replace('QLIE l2 permits an empty thumb\n', ''), encoding='utf-8')
            before = tree_digest(source)
            with mock.patch.object(pc2android, 'find_crysirror_source', return_value=source), \
                    mock.patch.object(pc2android, 'refresh_crysirror_source', return_value=False), \
                    mock.patch.object(pc2android, 'remove_legacy_translation_patch'):
                with self.assertRaises(RuntimeError) as raised:
                    pc2android.ensure_crysirror_source()
            message = str(raised.exception)
            self.assertIn('crates/crysirror-qlie/src/adapter/render.rs', message)
            self.assertIn('QLIE l2 permits an empty thumb', message)
            self.assertEqual(before, tree_digest(source))

    def test_managed_copy_refreshes_from_fork(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / 'home'
            managed = home / 'crysirror'
            (managed / '.git').mkdir(parents=True)
            calls = []

            def fake_run(command, env=None, cwd=None):
                calls.append([str(part) for part in command])

            with mock.patch.object(pc2android, 'TOOLCHAIN_HOME', home), \
                    mock.patch.object(pc2android.shutil, 'which', return_value='/usr/bin/git'), \
                    mock.patch.object(pc2android, 'run', side_effect=fake_run), \
                    mock.patch.object(
                        pc2android.subprocess, 'check_output',
                        side_effect=['https://github.com/xmoezzz/CrySirror.git\n',
                                     'old-head\n', 'fork-head\n']):
                self.assertTrue(pc2android.refresh_crysirror_source(managed))
            self.assertIn(['/usr/bin/git', '-C', str(managed.resolve()), 'remote', 'set-url',
                           'origin', pc2android.CRYSIRROR_REPOSITORY], calls)
            self.assertIn(['/usr/bin/git', '-C', str(managed.resolve()), 'fetch', '--depth', '1',
                           'origin'], calls)
            self.assertIn(['/usr/bin/git', '-C', str(managed.resolve()), 'reset', '--hard',
                           'FETCH_HEAD'], calls)

    def test_local_origin_copy_is_repointed_at_the_fork(self):
        """自动副本的 origin 为本地树路径时也重指向 fork（否则拉不到 fork main）。"""
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / 'home'
            managed = home / 'crysirror'
            (managed / '.git').mkdir(parents=True)
            calls = []

            def fake_run(command, env=None, cwd=None):
                calls.append([str(part) for part in command])

            with mock.patch.object(pc2android, 'TOOLCHAIN_HOME', home), \
                    mock.patch.object(pc2android.shutil, 'which', return_value='/usr/bin/git'), \
                    mock.patch.object(pc2android, 'run', side_effect=fake_run), \
                    mock.patch.object(
                        pc2android.subprocess, 'check_output',
                        side_effect=['/Users/dev/crysirror\n', 'old-head\n', 'fork-head\n']):
                self.assertTrue(pc2android.refresh_crysirror_source(managed))
            self.assertIn(['/usr/bin/git', '-C', str(managed.resolve()), 'remote', 'set-url',
                           'origin', pc2android.CRYSIRROR_REPOSITORY], calls)

    def test_explicit_source_checkout_is_not_refreshed(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / 'home'
            external = Path(temporary) / 'external'
            (external / '.git').mkdir(parents=True)
            with mock.patch.object(pc2android, 'TOOLCHAIN_HOME', home), \
                    mock.patch.object(pc2android, 'run') as run:
                self.assertFalse(pc2android.refresh_crysirror_source(external))
            run.assert_not_called()

    def test_source_notice_describes_merged_baseline_markers(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            source = write_baseline_tree(temporary)
            bar = source / 'crates/crysirror-qlie/src/adapter/objects/bar.rs'
            bar.write_text(
                bar.read_text(encoding='utf-8') + pc2android.QLIE_CONFIG_POSITION_MARKER + '\n',
                encoding='utf-8')
            licenses = Path(temporary) / 'licenses'
            licenses.mkdir()

            def fake_git(command, **kwargs):
                args = tuple(command[3:])
                values = {
                    ('remote', 'get-url', 'fork'): '',
                    ('remote', 'get-url', 'origin'): 'https://github.com/xmoezzz/CrySirror.git',
                    ('rev-parse', 'HEAD'): 'a' * 40,
                    ('branch', '--show-current'): 'main',
                    ('log', '-1', '--format=%s'): 'upstream',
                    ('status', '--porcelain'): '',
                }
                return values[args]

            with mock.patch.object(pc2android.subprocess, 'check_output', side_effect=fake_git):
                pc2android.write_crysirror_source_notice(source, licenses)
            notice = (licenses / 'CRYIRROR-SOURCE.txt').read_text(encoding='utf-8')
            self.assertIn('crates/crysirror-qlie/src/adapter/render.rs', notice)
            self.assertIn('QLIE scrollbar thumb is optional', notice)
            self.assertIn('crates/crysirror-qlie/src/adapter/objects/bar.rs', notice)
            self.assertIn('current animated layer position', notice)
            self.assertIn('https://github.com/xmoezzz/CrySirror/pull/22', notice)


class TestCrysirrorForkBaseline(unittest.TestCase):
    def test_verify_crysirror_fork_baseline_accepts_merged_and_rejects_stale(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            source = write_baseline_tree(temporary)
            before = tree_digest(source)
            result = pc2android.verify_crysirror_fork_baseline(source)
            self.assertEqual(str(source), result['source'])
            self.assertEqual(sorted(pc2android.CRYSIRROR_FORK_BASELINE), result['files'])
            self.assertEqual(
                sum(len(v) for v in pc2android.CRYSIRROR_FORK_BASELINE.values()),
                result['anchor_count'])
            self.assertEqual(before, tree_digest(source))

            stale = write_baseline_tree(Path(temporary) / 'stale')
            render = stale / 'crates/crysirror-qlie/src/adapter/render.rs'
            render.write_text(
                render.read_text(encoding='utf-8').replace(
                    'static HIT_COVERAGE_BYTES: AtomicU64 = AtomicU64::new(0);', 'removed'),
                encoding='utf-8')
            stale_before = tree_digest(stale)
            with self.assertRaises(RuntimeError) as raised:
                pc2android.verify_crysirror_fork_baseline(stale)
            message = str(raised.exception)
            self.assertIn('crates/crysirror-qlie/src/adapter/render.rs', message)
            self.assertIn('static HIT_COVERAGE_BYTES: AtomicU64 = AtomicU64::new(0);', message)
            self.assertIn('SpellingDragon/CrySirror', message)
            self.assertEqual(stale_before, tree_digest(stale))

            missing = write_baseline_tree(Path(temporary) / 'missing')
            (missing / 'crates/crysirror-audio/src/pcm_output.rs').unlink()
            with self.assertRaises(RuntimeError) as raised:
                pc2android.verify_crysirror_fork_baseline(missing)
            self.assertIn('crates/crysirror-audio/src/pcm_output.rs', str(raised.exception))

            real = Path('/Users/pengweiye/.pc2android/crysirror')
            if (real / 'crates/crysirror-qlie').is_dir():
                anchor_digest = {
                    relative: hashlib.sha256((real / relative).read_bytes()).hexdigest()
                    for relative in pc2android.CRYSIRROR_FORK_BASELINE
                }
                real_result = pc2android.verify_crysirror_fork_baseline(real)
                self.assertEqual(
                    sorted(pc2android.CRYSIRROR_FORK_BASELINE), real_result['files'])
                after = {
                    relative: hashlib.sha256((real / relative).read_bytes()).hexdigest()
                    for relative in pc2android.CRYSIRROR_FORK_BASELINE
                }
                self.assertEqual(anchor_digest, after)

            for name in PATCH_FUNCTIONS:
                self.assertFalse(hasattr(pc2android, name), name)


class LegacyTranslationPatchTests(unittest.TestCase):
    def test_cached_engine_translation_patch_is_reverted(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / 'crysirror'
            message = source / 'crates/crysirror-qlie/src/adapter/message.rs'
            adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
            message.parent.mkdir(parents=True)
            message.write_text(pc2android.LEGACY_QLIE_TRANSLATION_MARKER, encoding='utf-8')
            adapter.write_text('patched adapter', encoding='utf-8')
            base = {
                'crates/crysirror-qlie/src/adapter/message.rs': b'base message',
                'crates/crysirror-qlie/src/adapter.rs': b'base adapter',
            }

            def base_file(command):
                relative = command[-1].split('HEAD:', 1)[1]
                return base[relative]

            with mock.patch.object(pc2android.subprocess, 'check_output', side_effect=base_file):
                pc2android.remove_legacy_translation_patch(source)
            self.assertEqual(message.read_bytes(), b'base message')
            self.assertEqual(adapter.read_bytes(), b'base adapter')
            self.assertTrue(any('legacy engine-side QLIE translation patch' in item for item in pc2android.REMEDIATION))

    def test_clean_source_does_not_touch_git(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / 'crysirror'
            message = source / 'crates/crysirror-qlie/src/adapter/message.rs'
            message.parent.mkdir(parents=True)
            message.write_text('clean message', encoding='utf-8')
            with mock.patch.object(pc2android.subprocess, 'check_output') as check:
                pc2android.remove_legacy_translation_patch(source)
            check.assert_not_called()


if __name__ == '__main__':
    unittest.main()

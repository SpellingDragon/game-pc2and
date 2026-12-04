"""Stage checkpoints: skip finished stages, invalidate on identity changes.

The WebView wiring is exercised end to end with the staging/build/verify steps
mocked, so a resumed run must not call the builder again; changing a game file
or passing ``--fresh`` must.
"""
import argparse
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import pipeline_state  # noqa: E402
from tests import fixtures_rpgm  # noqa: E402
from tests.test_studio_options_symptom import pc2android  # noqa: E402


class TestPipelineState(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-state-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.source = self.tmp / 'game'
        self.source.mkdir()
        (self.source / 'data.json').write_text('{}', encoding='utf-8')
        self.out = self.tmp / 'out'
        self.out.mkdir()
        self.artifact = self.tmp / 'artifact.bin'
        self.artifact.write_bytes(b'payload')
        self.order = ('one', 'two')

    def open(self, options='opt', fresh=False):
        return pipeline_state.PipelineState.open(
            self.out, self.source, options, fresh=fresh)

    def test_skip_requires_predecessor_and_artifacts(self):
        state = self.open()
        self.assertFalse(state.can_skip(self.order, 'two', 'fp', [self.artifact]))
        state.complete(self.order, 'one', 'fp', [self.artifact])
        self.assertFalse(state.can_skip(self.order, 'two', 'fp', [self.artifact]))
        state.complete(self.order, 'two', 'fp', [self.artifact])
        reopened = self.open()
        self.assertTrue(reopened.can_skip(self.order, 'one', 'fp', [self.artifact]))
        self.assertTrue(reopened.can_skip(self.order, 'two', 'fp', [self.artifact]))
        self.artifact.unlink()
        self.assertFalse(self.open().can_skip(self.order, 'one', 'fp', [self.artifact]))

    def test_artifact_size_change_invalidates(self):
        state = self.open()
        state.complete(self.order, 'one', 'fp', [self.artifact])
        self.artifact.write_bytes(b'payload plus more')
        self.assertFalse(self.open().can_skip(self.order, 'one', 'fp', [self.artifact]))

    def test_completing_earlier_stage_truncates_later(self):
        state = self.open()
        state.complete(self.order, 'one', 'fp', [self.artifact])
        state.complete(self.order, 'two', 'fp', [self.artifact])
        state.complete(self.order, 'one', 'fp', [self.artifact])
        reopened = self.open()
        self.assertTrue(reopened.can_skip(self.order, 'one', 'fp', [self.artifact]))
        self.assertFalse(reopened.can_skip(self.order, 'two', 'fp', [self.artifact]))

    def test_option_or_source_change_resets(self):
        state = self.open(options='A')
        state.complete(self.order, 'one', 'fp', [self.artifact])
        self.assertFalse(self.open(options='B').resumed)
        self.assertTrue(self.open(options='A').resumed)
        (self.source / 'data.json').write_text('{"x": 1}', encoding='utf-8')
        self.assertFalse(self.open(options='A').resumed)

    def test_fresh_discards_the_record(self):
        state = self.open()
        state.complete(self.order, 'one', 'fp', [self.artifact])
        state.save()
        self.assertTrue(self.open().resumed)
        self.assertFalse(self.open(fresh=True).resumed)
        self.assertFalse(self.open(fresh=True).path.exists())

    def test_options_fingerprint_ignores_volatile_switches(self):
        base = argparse.Namespace(out=Path('a'), dry_run=False, keep_work=False,
                                  fresh=False, preflight=False, name='x', cheat=False)
        same = argparse.Namespace(out=Path('b'), dry_run=True, keep_work=True,
                                  fresh=True, preflight=True, name='x', cheat=False)
        changed = argparse.Namespace(out=Path('a'), dry_run=False, keep_work=False,
                                     fresh=False, preflight=False, name='x', cheat=True)
        self.assertEqual(pipeline_state.options_fingerprint(base),
                         pipeline_state.options_fingerprint(same))
        self.assertNotEqual(pipeline_state.options_fingerprint(base),
                            pipeline_state.options_fingerprint(changed))


class TestWebviewResume(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-resume-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = fixtures_rpgm.write_assets(self.tmp / 'game')

    def args(self, **overrides):
        values = dict(
            source=self.game, out=self.tmp / 'out', engine='auto', name='x',
            application_id='com.example.x', dry_run=False, keep_work=True,
            fresh=False, cheat=False, preflight=False, export_workbook=None,
            localization_source='none',
        )
        values.update(overrides)
        return argparse.Namespace(**values)

    def run_pipeline(self, module, args, build_calls, fail_build=False):
        def fake_build(args, workdir, engine):
            build_calls.append(engine)
            if fail_build:
                raise RuntimeError('gradle exploded')
            apk = Path(workdir) / 'app/build/outputs/apk/debug/app-debug.apk'
            apk.parent.mkdir(parents=True, exist_ok=True)
            apk.write_bytes(b'apk')
            return apk

        def fake_project(workdir, args, engine):
            manifest = Path(workdir) / 'app/src/main/AndroidManifest.xml'
            manifest.parent.mkdir(parents=True, exist_ok=True)
            manifest.write_text('<manifest/>', encoding='utf-8')

        with mock.patch.object(module, 'build', side_effect=fake_build), \
                mock.patch.object(module, 'write_project', side_effect=fake_project), \
                mock.patch.object(module, 'verify'), \
                mock.patch.object(module, 'copy_common',
                                  side_effect=lambda source, target: Path(target).mkdir(parents=True, exist_ok=True)), \
                contextlib.redirect_stdout(io.StringIO()):
            module.run_pipeline(args)

    def test_resume_skips_build_until_inputs_change(self):
        module = pc2android()
        builds = []
        self.run_pipeline(module, self.args(), builds)
        self.assertEqual(['rmmv'], builds)
        builds.clear()
        # Same game and options: prepare/translate/build are all reused.
        self.run_pipeline(module, self.args(), builds)
        self.assertEqual([], builds)
        # Editing a game file invalidates the identity and rebuilds.
        map_file = self.game / 'data' / 'Map001.json'
        map_file.write_text(map_file.read_text(encoding='utf-8') + '\n', encoding='utf-8')
        self.run_pipeline(module, self.args(), builds)
        self.assertEqual(['rmmv'], builds)
        builds.clear()
        # --fresh forces a rebuild even with an unchanged tree.
        self.run_pipeline(module, self.args(fresh=True), builds)
        self.assertEqual(['rmmv'], builds)

    def test_failed_build_resumes_from_the_build_stage(self):
        module = pc2android()
        builds = []
        with self.assertRaises(RuntimeError):
            self.run_pipeline(module, self.args(), builds, fail_build=True)
        self.assertEqual(['rmmv'], builds)
        builds.clear()
        self.run_pipeline(module, self.args(), builds)
        self.assertEqual(['rmmv'], builds)
        self.assertEqual(1, len(builds))


if __name__ == '__main__':
    unittest.main()

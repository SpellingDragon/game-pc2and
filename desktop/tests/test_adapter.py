"""Contract tests for the Studio adapter, using a fake backend executable."""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
LAUNCH = HERE.parent / 'Launch.py'

FAKE_BACKEND = r'''
import hashlib
import json
import os
import pathlib
import sys
import time

CONTRACT = int(os.environ.get('FAKE_CONTRACT', '1'))
STUDIO_CONTRACT_VERSION = CONTRACT


def studio_inspect(source):
    path = pathlib.Path(source).resolve()
    problems = []
    if os.environ.get('FAKE_PROBLEM') == '1':
        problems.append('fake problem: missing game executable')
    info = {'contract': CONTRACT, 'source': str(path), 'engine': 'rmmz',
            'name': 'FakeGame', 'application_id': 'com.example.fake', 'problems': problems}
    if os.environ.get('FAKE_NO_TOOLCHAIN') == '1':
        info['requires_toolchain'] = False
    return info


def studio_layout(out):
    out = pathlib.Path(out).resolve()
    return {'contract': CONTRACT, 'work_dirs': [str(out / '.android-port-work'),
            str(out / '.crysirror-work')], 'cache': str(out / '.android-port-cache')}


def studio_result(out):
    out = pathlib.Path(out).resolve()
    apks = sorted(p for p in out.glob('*.apk') if p.is_file() and not p.is_symlink())
    apk = apks[0] if len(apks) == 1 else None
    sha = hashlib.sha256(apk.read_bytes()).hexdigest() if apk else None
    if sha and os.environ.get('FAKE_BAD_SHA') == '1':
        sha = '0' * 64
    reports = [str(p) for p in out.iterdir() if p.is_dir() and p.name.endswith('-preflight')]
    return {'contract': CONTRACT, 'out': str(out), 'apk': str(apk) if apk else None,
            'apk_count': len(apks), 'sha256': sha, 'reports': reports,
            'work_dirs': [str(out / '.android-port-work')], 'cache': str(out / '.android-port-cache')}


def ensure_toolchain(need_browser=True, need_gradle=True):
    if os.environ.get('FAKE_NO_TOOLCHAIN') == '1':
        raise RuntimeError('ensure_toolchain must not be called for this engine')
    return {'sdk': '/fake/sdk', 'java_home': '/fake/java', 'gradle': '/fake/gradle',
            'browser': '/fake/browser'}


def main():
    argv = sys.argv[1:]
    marker = os.environ.get('FAKE_ARGV_FILE')
    if marker:
        pathlib.Path(marker).write_text(json.dumps(argv), encoding='utf-8')
    if '--dry-run' in argv:
        print('Dry run complete', flush=True)
        return 0
    if '--fake-hang' in argv:
        marker = os.environ.get('STUDIO_CANCEL_FILE')
        while marker and not pathlib.Path(marker).exists():
            time.sleep(0.1)
        return 130
    if '--fake-no-apk' in argv:
        return 0
    name = 'FakeGame-Fake.apk'
    pathlib.Path(name).write_bytes(b'fake apk payload\n')
    if '--fake-multi-apk' in argv:
        pathlib.Path('Second.apk').write_bytes(b'second\n')
    report = pathlib.Path('FakeGame-preflight')
    report.mkdir(exist_ok=True)
    (report / 'report.txt').write_text('preflight report\n', encoding='utf-8')
    print('APK=' + name, flush=True)
    print('SHA256=' + hashlib.sha256(pathlib.Path(name).read_bytes()).hexdigest(), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
'''


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix='pc2studio-test-'))
        self.backend = self.root / 'fake_backend.py'
        self.backend.write_text(FAKE_BACKEND, encoding='utf-8')
        self.source = self.root / '游戏 源'
        self.source.mkdir()
        (self.source / 'Game.exe').write_bytes(b'MZ')
        self.dest = self.root / '导出 APK'
        self.env = dict(os.environ, HOME=str(self.root / 'home'), USERPROFILE=str(self.root / 'home'))
        (self.root / 'home').mkdir()
        self.env.pop('STUDIO_CANCEL_FILE', None)
        self.env.pop('FAKE_PROBLEM', None)
        self.env.pop('FAKE_BAD_SHA', None)
        self.env.pop('FAKE_CONTRACT', None)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_adapter(self, *flags, env=None):
        command = [sys.executable, '-u', str(LAUNCH), str(self.backend), str(self.source), str(self.dest), *flags]
        return subprocess.run(command, text=True, capture_output=True, env=env or self.env, timeout=60)

    def test_success_exports_and_reports(self):
        result = self.run_adapter()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        exported = self.dest / 'FakeGame-Fake.apk'
        self.assertEqual(exported.read_bytes(), b'fake apk payload\n')
        reports = list(self.dest.glob('PC2Android-reports-*/FakeGame-preflight/report.txt'))
        self.assertEqual(len(reports), 1)
        line = [entry for entry in result.stdout.splitlines() if entry.startswith('STUDIO_RESULT ')][-1]
        payload = json.loads(line[len('STUDIO_RESULT '):])
        self.assertEqual(payload['status'], 'exported')
        self.assertEqual(payload['sha256'], hashlib.sha256(exported.read_bytes()).hexdigest())
        self.assertFalse(payload['retained'])

    def test_one_command_arguments(self):
        marker = self.root / 'argv.json'
        env = dict(self.env, FAKE_ARGV_FILE=str(marker))
        result = self.run_adapter(env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = json.loads(marker.read_text(encoding='utf-8'))
        self.assertEqual(argv[0], str(self.source.resolve()))
        self.assertNotIn('--source', argv)

    def test_advanced_arguments(self):
        marker = self.root / 'argv.json'
        env = dict(self.env, FAKE_ARGV_FILE=str(marker))
        result = self.run_adapter('--keep-work', '--cheat', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = json.loads(marker.read_text(encoding='utf-8'))
        self.assertIn('--source', argv)
        self.assertIn('--engine', argv)
        self.assertIn('--cheat', argv)
        self.assertEqual(argv[argv.index('--engine') + 1], 'rmmz')

    def test_contract_toolchain_flag_is_respected(self):
        marker = self.root / 'argv.json'
        env = dict(self.env, FAKE_ARGV_FILE=str(marker), FAKE_NO_TOOLCHAIN='1')
        result = self.run_adapter('--keep-work', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = json.loads(marker.read_text(encoding='utf-8'))
        self.assertNotIn('--preflight', argv)
        self.assertNotIn('--java-home', argv)

    def test_missing_apk_is_a_named_error(self):
        result = self.run_adapter('--fake-no-apk')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('expected exactly one', result.stderr)

    def test_multiple_apk_is_a_named_error(self):
        result = self.run_adapter('--fake-multi-apk')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('expected exactly one', result.stderr)

    def test_sha_mismatch_is_a_named_error(self):
        env = dict(self.env, FAKE_BAD_SHA='1')
        result = self.run_adapter(env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('SHA-256 mismatch', result.stderr)

    def test_inspect_problem_blocks_build(self):
        env = dict(self.env, FAKE_PROBLEM='1')
        result = self.run_adapter(env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('fake problem', result.stderr)

    def test_contract_mismatch_blocks_build(self):
        env = dict(self.env, FAKE_CONTRACT='99')
        result = self.run_adapter(env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('contract', result.stderr.lower())

    def test_cancel_before_start(self):
        marker = self.root / 'cancel.flag'
        marker.write_text('cancel', encoding='ascii')
        env = dict(self.env, STUDIO_CANCEL_FILE=str(marker))
        result = self.run_adapter(env=env)
        self.assertEqual(result.returncode, 130, result.stderr)
        self.assertIn('STUDIO_EVENT', result.stdout)

    def test_dry_run_has_no_export(self):
        result = self.run_adapter('--dry-run')
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads([l for l in result.stdout.splitlines() if l.startswith('STUDIO_RESULT ')][-1][len('STUDIO_RESULT '):])
        self.assertEqual(payload['status'], 'dry-run')
        self.assertFalse(any(self.dest.glob('*.apk')))


if __name__ == '__main__':
    unittest.main()

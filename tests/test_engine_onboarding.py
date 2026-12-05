"""unsupported-engines 直译锚（用户视角端到端）。

症状（S1/S3/S8）：`~/Downloads` 下的黑教室、巢作龙、新说魔法少女、七人 The Motion、cabi 五个游戏被 `detect_engine`
判为 `unknown`。本文件是验收矩阵第一行：夹具级识别锚首日必须红着（规划期
2026-12-05 落档，实现前运行结果为 FAIL）；真机锚按 `PC2A_DEVICE_TEST` 三态门控。

真机锚的判定面（05.5 巢作龙，其余引擎仍为未实现的桩）：构建 → 安装 → 启动 → 截图 → runtime-evidence。
Aoi 适配器不认领标题任务（`crates/crysirror-aoi/src/adapter.rs` 明确「the title frame is a native
task ... so this adapter does not claim it」），引擎侧也没有 logcat 通道（宿主用 TextView 显示状态，
Rust 侧 `log` 无 Android logger）。因此「到达标题」只能按可观测量断言：宿主状态层从显示转为隐藏
（= `phase: running`，见 `crates/crysirror-desktop/src/app/embedded.rs:505`）、进程存活、
前台 Activity 属本包、屏幕为真实渲染输出（非黑、非纯色、与启动前不同）。不得声称观察到了标题任务。
"""
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills' / 'pc2android' / 'scripts' / 'pc2android.py'
ACCEPTANCE = ROOT / 'tests' / 'engine_acceptance'
VALIDATE = Path.home() / '.qoder/skills/openspec-multilevel-planning/scripts/validate.sh'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pc2android = load_module('pc2android_engine_onboarding', SCRIPT)
runtime_evidence = load_module('pc2android_runtime_evidence', ACCEPTANCE / 'runtime_evidence.py')
frames = load_module('pc2android_frame_probe', ACCEPTANCE / 'run_probe.py')

# cabi（用户称 NekoPack）为非脚本化引擎，依 S8 以逻辑移植形态接入（域 08）。
GAMES = (
    # (引擎, 真实游戏目录名, 最小夹具特征文件)
    ('bishop', '黑教室', ('bsxx.ini', 'data/Graphics.bsa')),
    ('aoi', '巢作龙', ('AGS.dll', 'ani.vfs')),
    ('srpgstudio', '新说魔法少女', ('data.dts', 'runtime.rts')),
    ('artemis', '七人', ('root.pfs',)),
    ('prison', 'cabi-被隔离的人们-解压', ('system/system.dat', 'pic/black.tad')),
)

AOI_GAME = Path(os.environ.get('PC2A_AOI_GAME') or (Path.home() / 'Downloads' / '巢作龙' / '解压'))
AOI_NAME = 'Dragon'
AOI_PACKAGE = 'com.pc2android.dragon'
AOI_ACTIVITY = f'{AOI_PACKAGE}/org.crysirror.player.MainActivity'
# 宿主状态层（MainActivity 的 TextView）只显示这四种非运行态文案；其余任何文案都是引擎的
# anyhow 错误原文（`embedded.rs` 把 `{e:#}` 写进 status.message），必须原样上抛而不是吞掉。
BENIGN_STATUS = ('loading game data', 'waiting for display')


def status_failure(texts):
    for text in texts:
        lowered = text.lower()
        if lowered.startswith(BENIGN_STATUS) or lowered in ('paused', 'stopped'):
            continue
        return text
    return None


def build_fixture(root, engine):
    for name in next(files for key, _, files in GAMES if key == engine):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'')
    return root


def tree_stamp(root):
    """Cheap top-level fingerprint: the build must not rewrite the game directory."""
    return sorted(
        (entry.name, entry.stat().st_size, entry.stat().st_mtime_ns)
        for entry in Path(root).iterdir()
    )


def evidence_dir():
    """PC2A_EVIDENCE_DIR wins so a run can archive its screenshots; otherwise a temp dir.

    Evidence is kept on purpose: a red run has to be diagnosable from its screenshot and logcat.
    """
    configured = os.environ.get('PC2A_EVIDENCE_DIR')
    path = Path(configured) if configured else Path(tempfile.mkdtemp(prefix='p2a-aoi-device-'))
    path.mkdir(parents=True, exist_ok=True)
    return path


def adb_prefix(adb):
    serial = os.environ.get('PC2A_DEVICE_SERIAL')
    return [adb] + (['-s', serial] if serial else [])


class Device:
    """One adb entry point so every device command shares the timeout and the failure text."""

    def __init__(self, test, adb):
        self.test = test
        self.prefix = adb_prefix(adb)

    def run(self, *arguments, check=True, timeout=180):
        result = subprocess.run(self.prefix + list(arguments), capture_output=True, text=True, timeout=timeout)
        if check and result.returncode != 0:
            self.test.fail(f'adb {" ".join(arguments)} 失败（exit {result.returncode}）：{result.stderr.strip()[-500:]}')
        return result

    def shell(self, *arguments, **options):
        return self.run('shell', *arguments, **options)

    def pid(self):
        match = re.search(r'\d+', self.shell('pidof', AOI_PACKAGE, check=False).stdout or '')
        return int(match.group()) if match else 0

    def focus(self):
        output = self.shell('dumpsys', 'window', check=False).stdout
        match = re.search(r'mCurrentFocus=([^\n]*)', output)
        return match.group(1).strip() if match else ''

    def ui_hierarchy(self):
        self.shell('uiautomator', 'dump', '/sdcard/pc2android-ui.xml', check=False, timeout=120)
        return self.shell('cat', '/sdcard/pc2android-ui.xml', check=False, timeout=60).stdout

    def ui_texts(self, hierarchy=None):
        dump = self.ui_hierarchy() if hierarchy is None else hierarchy
        return [text.strip() for text in re.findall(r'text="([^"]*)"', dump) if text.strip()]

    def screenshot(self, path):
        result = subprocess.run(self.prefix + ['exec-out', 'screencap', '-p'], capture_output=True, timeout=120)
        self.test.assertEqual(0, result.returncode, 'adb screencap 失败')
        self.test.assertGreater(len(result.stdout), 1024, 'adb screencap 输出过小，不是完整屏幕')
        path.write_bytes(result.stdout)
        return path


def snapshot_source(evidence):
    """Archive the working tree the build compiles: patches are written in place, so tar after them.

    `runtime_evidence.py` documents the binding: source is the tree after `ensure_crysirror_source`
    wrote its patches, not `git archive HEAD`. Calling it here (the CLI calls it again inside the
    build, idempotently) puts the patched bytes in the archive and keeps the archive older than the
    APK, which `validate.sh runtime-evidence` checks.
    """
    source = Path(pc2android.ensure_crysirror_source())
    archive = evidence / 'crysirror-source.tar'
    command = ['tar']
    if sys.platform == 'darwin':
        command.append('--no-mac-metadata')
    command += ['--exclude', './.git', '--exclude', './target', '-C', str(source), '-cf', str(archive), '.']
    subprocess.run(command, check=True, timeout=1800, env={**os.environ, 'COPYFILE_DISABLE': '1'})
    listing = subprocess.check_output(['tar', '-tf', str(archive)], text=True, timeout=300)
    return source, archive, listing


def build_aoi_apk(game, evidence, log):
    out = evidence / 'build'
    out.mkdir(parents=True, exist_ok=True)
    # --fresh: a checkpointed APK from an earlier run would predate this run's source archive,
    # and runtime-evidence must bind the APK this run actually built.
    command = [sys.executable, str(SCRIPT), '--engine', 'crysirror', '--source', str(game),
               '--out', str(out), '--name', AOI_NAME, '--application-id', AOI_PACKAGE, '--fresh']
    result = subprocess.run(command, capture_output=True, text=True, timeout=5400)
    log.write_text(f'$ {" ".join(command)}\n\n[stdout]\n{result.stdout}\n[stderr]\n{result.stderr}\n',
                   encoding='utf-8')
    return result, out


def locate_apk(result, out):
    for line in result.stdout.splitlines():
        if line.startswith('APK='):
            return Path(line.split('=', 1)[1].strip())
    candidate = out / f'{AOI_NAME}-CrySirror.apk'
    return candidate if candidate.is_file() else None


def distinct_colours(image, budget=4000):
    width, height, bpp, data = image
    step = max(1, (width * height) // budget)
    seen = set()
    for index in range(0, width * height, step):
        offset = index * bpp
        seen.add(data[offset:offset + 3])
    return len(seen)


class TestEngineOnboarding(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-engines-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_detect_recognises_supported_engines(self):
        for engine, _, _ in GAMES:
            with self.subTest(engine=engine):
                fixture = build_fixture(self.tmp / engine, engine)
                self.assertEqual('crysirror', pc2android.detect_engine(fixture))

    def test_unknown_tree_stays_unknown(self):
        (self.tmp / 'readme.txt').write_text('not a game', encoding='utf-8')
        self.assertEqual('unknown', pc2android.detect_engine(self.tmp))

    def test_game_root_descends_to_engine_root(self):
        wrapped = self.tmp / '下载' / '解压'
        build_fixture(wrapped / '游戏', 'bishop')
        self.assertEqual((wrapped / '游戏').resolve(), pc2android.game_root(wrapped))

    def _online_adb(self):
        if not os.environ.get('PC2A_DEVICE_TEST'):
            self.skipTest('PC2A_DEVICE_TEST 未设置：真机锚跳过')
        adb = shutil.which('adb')
        if adb is None:
            self.fail('PC2A_DEVICE_TEST=1 但找不到 adb：有门缺设备是 Fatal，不是 Skip')
        devices = subprocess.run([adb, 'devices'], capture_output=True, text=True, check=True).stdout
        if '\tdevice' not in devices:
            self.fail('PC2A_DEVICE_TEST=1 但 adb devices 无在线设备：有门缺设备是 Fatal')
        return adb

    def _device_test(self, engine):
        self._online_adb()
        self.fail('真机锚尚未实现（05.4、05.8–05.10）：需构建 APK、安装、启动到标题并登记 runtime-evidence.tsv')

    def _await_foreground(self, device, evidence, deadline_seconds=180):
        deadline = time.time() + deadline_seconds
        focus = ''
        while time.time() < deadline:
            focus = device.focus()
            if AOI_PACKAGE in focus:
                return
            time.sleep(2)
        device.screenshot(evidence / 'screen-foreground-failure.png')
        self.fail(f'等待 {AOI_PACKAGE} 成为前台 Activity 超时，当前焦点：{focus or "无"}')

    def _observe_state(self, device, evidence, deadline_seconds=600):
        """Classify the host state from the device alone; never raises for a product verdict.

        The host keeps a status TextView for every non-running phase (loading, waiting_surface,
        paused) and shows the engine's error text for `phase: failed`; only `running` hides it
        (`embedded.rs:505`, `MainActivity.java` poll). Two consecutive hierarchies of our package
        holding a bare SurfaceView and no text therefore mean running. `Stopped` is terminal: the
        runtime only reports it after the VM sessions halted (`vm_sessions_halted`).
        """
        deadline = time.time() + deadline_seconds
        seen = []
        quiet = 0
        while time.time() < deadline:
            if device.pid() == 0:
                time.sleep(2)
                continue
            hierarchy = device.ui_hierarchy()
            texts = device.ui_texts(hierarchy)
            failure = status_failure(texts)
            if failure:
                (evidence / 'status-failure.txt').write_text(failure, encoding='utf-8')
                return 'failed', failure
            if texts and any(text.lower() == 'stopped' for text in texts):
                (evidence / 'status-texts.txt').write_text('\n'.join(texts), encoding='utf-8')
                return 'stopped', '宿主报告 Stopped：VM 会话已 halted，没有可观察的标题帧'
            if texts:
                seen = texts
                quiet = 0
            elif f'package="{AOI_PACKAGE}"' in hierarchy and 'android.view.SurfaceView' in hierarchy:
                quiet += 1
                if quiet >= 2:
                    (evidence / 'status-texts.txt').write_text(
                        '\n'.join(seen) or '（未捕获到加载态文本：首帧界面已是 running）', encoding='utf-8')
                    return 'running', '宿主状态层已收起'
            else:
                quiet = 0
            time.sleep(3)
        return 'timeout', f'等待运行态超时；最后一次状态文本：{seen[-1] if seen else "未观察到状态文本"}'

    def _capture_logcat(self, device, pid, evidence):
        excerpt = device.run('logcat', '-d', f'--pid={pid}', check=False, timeout=180).stdout
        (evidence / 'logcat.txt').write_text(excerpt[-200000:], encoding='utf-8')
        crash = device.run('logcat', '-d', '-b', 'crash', check=False, timeout=120).stdout
        (evidence / 'logcat-crash.txt').write_text(crash[-100000:], encoding='utf-8')
        self.assertNotIn('FATAL EXCEPTION', excerpt, '本进程 logcat 出现 FATAL EXCEPTION')
        self.assertNotIn(f'Process: {AOI_PACKAGE}', crash, '崩溃缓冲区有本应用记录')

    def _pull_installed(self, device, evidence):
        paths = device.shell('pm', 'path', AOI_PACKAGE).stdout
        candidates = [line.split(':', 1)[1].strip() for line in paths.splitlines() if line.startswith('package:')]
        base = next((path for path in candidates if path.endswith('base.apk')), None)
        self.assertIsNotNone(base, f'pm path 未返回 base.apk：{paths}')
        target = evidence / 'installed-base.apk'
        device.run('pull', base, str(target), timeout=900)
        self.assertTrue(target.is_file(), '未取回设备上的 base.apk')
        return target

    def _assert_rendered(self, evidence):
        before = (evidence / 'screen-before.png').read_bytes()
        title = (evidence / 'title.png').read_bytes()
        self.assertNotEqual(hashlib.sha256(before).hexdigest(), hashlib.sha256(title).hexdigest(),
                            '启动后截图与启动前完全相同：屏幕没有切换到播放器')
        image = frames.read_png(str(evidence / 'title.png'))
        mean = frames.frame_mean(image)
        self.assertGreater(mean, frames.BLACK_MEAN, f'截图为黑帧（mean={mean:.2f}）')
        colours = distinct_colours(image)
        self.assertGreaterEqual(colours, 32, f'截图只有 {colours} 种颜色：是纯色填充，不是渲染输出')
        return image, mean, colours

    def _aoi_device_test(self):
        """05.5：巢作龙 APK 真机到标题（可断言的部分见模块 docstring）。"""
        adb = self._online_adb()
        game = AOI_GAME
        if not game.is_dir():
            self.fail(f'Aoi 真机锚需要真实游戏目录：{game}（PC2A_AOI_GAME 可覆盖）')
        self.assertEqual('crysirror', pc2android.detect_engine(game),
                         '生产 detect_engine 没有把巢作龙路由到 crysirror')
        evidence = evidence_dir()
        before = tree_stamp(game)
        source, archive, listing = snapshot_source(evidence)
        self.assertIn('crates/crysirror-aoi/src/adapter.rs', listing,
                      f'源码归档 {archive} 不含 Aoi 适配器：CRYSIRROR_SOURCE={source} 不是本次构建的树')
        result, out = build_aoi_apk(game, evidence, evidence / 'build.log')
        self.assertEqual(0, result.returncode,
                         f'APK 构建失败（完整日志 {evidence / "build.log"}）：\n'
                         f'{result.stdout[-1500:]}\n{result.stderr[-1500:]}')
        apk = locate_apk(result, out)
        self.assertIsNotNone(apk, f'构建日志没有 APK= 行，且 {out} 下没有 {AOI_NAME}-CrySirror.apk')
        self.assertTrue(apk.is_file(), f'构建产物不存在：{apk}')
        device = Device(self, adb)
        install = device.run('install', '-r', str(apk), timeout=1800)
        self.assertIn('Success', install.stdout, f'adb install 未返回 Success：{install.stdout}')
        # Wipe the prior run's extracted game so the boot proves this APK's assets, not a leftover.
        device.shell('pm', 'clear', AOI_PACKAGE, check=False)
        device.shell('am', 'force-stop', AOI_PACKAGE, check=False)
        device.screenshot(evidence / 'screen-before.png')
        started = time.time()
        device.shell('am', 'start', '-W', '-n', AOI_ACTIVITY, timeout=300)
        self._await_foreground(device, evidence)
        verdict, detail = self._observe_state(device, evidence)
        device.screenshot(evidence / 'title.png')
        time.sleep(3)
        device.screenshot(evidence / 'title-after.png')
        pid = device.pid()
        self.assertTrue(pid, '会话结束后进程已退出，无法保留 logcat')
        self._capture_logcat(device, pid, evidence)
        # Bind the evidence before the symptom assert: a red run still has to prove which
        # build and which installed bytes it judged.
        installed = self._pull_installed(device, evidence)
        manifest = evidence / 'runtime-evidence.tsv'
        self.assertEqual(0, runtime_evidence.build_manifest(
            str(archive), str(apk), str(installed), str(manifest)), 'runtime-evidence 绑定失败')
        validation = subprocess.run(['bash', str(VALIDATE), 'runtime-evidence', str(manifest)],
                                    capture_output=True, text=True)
        self.assertEqual(0, validation.returncode,
                         f'validate.sh runtime-evidence 失败：\n{validation.stdout[-800:]}')
        self.assertEqual(before, tree_stamp(game), '构建改写了游戏目录（只允许写 --out）')
        self.assertEqual('running', verdict, f'未能确认运行态：{detail}')
        image, mean, colours = self._assert_rendered(evidence)
        print(f'\nAoi 真机证据：{evidence}\n'
              f'  APK={apk} sha256={runtime_evidence.sha256_file(str(apk))}\n'
              f'  source={archive}\n  installed={installed}\n  manifest={manifest}\n'
              f'  screencap={image[0]}x{image[1]} mean={mean:.1f} colours={colours} '
              f'boot+assert={time.time() - started:.0f}s')

    def test_bishop_apk_reaches_title(self):
        self._device_test('bishop')

    def test_aoi_apk_reaches_title(self):
        self._aoi_device_test()

    def test_srpgstudio_apk_reaches_title(self):
        self._device_test('srpgstudio')

    def test_artemis_apk_reaches_title(self):
        self._device_test('artemis')

    def test_prison_apk_reaches_title(self):
        self._device_test('prison')

    def _assert_gate_without_adb_is_fatal(self, name):
        env = {'PC2A_DEVICE_TEST': '1', 'PATH': '/nonexistent'}
        result = subprocess.run(
            [sys.executable, '-m', 'unittest', f'tests.test_engine_onboarding.TestEngineOnboarding.{name}'],
            capture_output=True, text=True, env=env, cwd=ROOT)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('找不到 adb', result.stderr)

    def test_device_test_gate_without_device_is_fatal(self):
        self._assert_gate_without_adb_is_fatal('test_bishop_apk_reaches_title')

    def test_aoi_device_gate_without_adb_is_fatal(self):
        # 同一三态门也守 Aoi 真机锚：有门缺设备是 Fatal，且发生在构建之前
        self._assert_gate_without_adb_is_fatal('test_aoi_apk_reaches_title')

    def test_runtime_evidence_hash_mismatch_rejected(self):
        manifest = self.tmp / 'runtime-evidence.tsv'
        manifest.write_text(
            'kind\tpath\tsha256\nsource\t%s\t%s\nartifact\t%s\t%s\ninstalled\t%s\t%s\n'
            % (self.tmp, 'a' * 64, self.tmp / 'a.apk', 'b' * 64, self.tmp / 'i.apk', 'c' * 64),
            encoding='utf-8')
        import subprocess
        result = subprocess.run(
            ['bash', str(Path.home() / '.qoder/skills/openspec-multilevel-planning/scripts/validate.sh'),
             'runtime-evidence', str(manifest)],
            capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)


if __name__ == '__main__':
    unittest.main()

"""unsupported-engines 直译锚（用户视角端到端）。

症状（S1/S3/S8）：`~/Downloads` 下的黑教室、巢作龙、新说魔法少女、七人 The Motion、cabi 五个游戏被 `detect_engine`
判为 `unknown`。本文件是验收矩阵第一行：夹具级识别锚首日必须红着（规划期
2026-12-05 落档，实现前运行结果为 FAIL）；真机锚按 `PC2A_DEVICE_TEST` 三态门控。

真机锚的判定面（05.4、05.5、05.8–05.10，五引擎共用同一管线）：构建 → 安装 → 启动 → 截图 →
runtime-evidence。引擎侧没有 logcat 通道（宿主用 TextView 显示状态，Rust 侧 `log` 无 Android
logger），所以每台的可观察态只有两种合法形态：宿主状态层收起（`phase: running`，见
`crates/crysirror-desktop/src/app/embedded.rs:505`）且屏幕为真实渲染输出（非黑、非纯色、与启动前
不同），或宿主把引擎错误原文写进状态层（`phase: failed`，`{e:#}`）且文本命中该适配器文档化的
具名停点。`ENGINE_SPECS` 的期望值逐条由适配器代码与 `docs/validation/*.md` 推出并在此写死，
上机只做核对；现象与期望不符时保持红，不放宽断言。Aoi 适配器不认领标题任务
（`crates/crysirror-aoi/src/adapter.rs` 明确「the title frame is a native task ... so this adapter
does not claim it」），故 05.5 仍只断言可观察的运行帧，五台均不得声称观察到了标题任务。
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
from xml.etree import ElementTree
import unittest
from pathlib import Path
from tests.temp_sweep import sweep_stale_p2a  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills' / 'pc2android' / 'scripts' / 'pc2android.py'
ACCEPTANCE = ROOT / 'tests' / 'engine_acceptance'
def _resolve_validate_sh():
    env = os.environ.get('PC2A_VALIDATE_SH')
    if env and Path(env).is_file():
        return Path(env)
    skills = Path.home() / '.qoder' / 'skills'
    for candidate in [skills / 'openspec-multilevel-planning' / 'scripts' / 'validate.sh',
                      *sorted(skills.glob('openspec-multilevel-planning*/scripts/validate.sh'))]:
        if candidate.is_file():
            return candidate
    return skills / 'openspec-multilevel-planning' / 'scripts' / 'validate.sh'


VALIDATE = _resolve_validate_sh()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pc2android = load_module('pc2android_engine_onboarding', SCRIPT)
runtime_evidence = load_module('pc2android_runtime_evidence', ACCEPTANCE / 'runtime_evidence.py')
frames = load_module('pc2android_frame_probe', ACCEPTANCE / 'run_probe.py')
crysirror_pad = load_module('pc2android_pad_registry',
                            ROOT / 'skills' / 'pc2android' / 'scripts' / 'crysirror_pad.py')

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
# 宿主虚拟键盘的按钮标签是合法 UI（Java 的 PAD_LABELS 与共享登记表双向钉住），
# 不是适配器失败文本；状态读取按登记表过滤，否则 "CTRL" 会被当成 boot 失败。
PAD_LABELS = frozenset(label for (_id, label, _code, _bit) in crysirror_pad.PAD_KEYS) | {'KEY'}


class EngineSpec:
    """One APK anchor: build identity plus the state its adapter and docs make it owe.

    `expectation` is `'stop'` (the host reports the failure and the text carries one of
    `markers`, a stop the validation document names) or `'running'` (the session keeps
    running, which the anchor only accepts together with a real rendered frame).
    """

    def __init__(self, key, name, package, game, adapter, expectation, markers=(), citation='', frame='required', observe=600):
        self.key = key
        self.name = name
        self.package = package
        self.game = game
        self.adapter = adapter
        self.expectation = expectation
        self.markers = markers
        self.citation = citation
        self.frame = frame
        self.observe = observe


def game_dir(env, default):
    return Path(os.environ.get(env) or (Path.home() / 'Downloads' / default))


# 期望值来源（写死在测试里，先于上机裁定）：
# bishop — docs/validation/bishop.md §行为 2026-12-06：`boot.lua` 跑到第 30 行，首个
#   `LoadExScript`（单元 `ScrollBar`）因 15 个 BSA 中确无其体而具名失败
#   （SATD-bishop-script-registry），整局无标题画面、无脚本记录、无玩法。
# srpgstudio — crates/crysirror-srpgstudio/src/adapter.rs 模块文档与 `present`：boot 交出一帧
#   边界后停泊在 `VmYield::WaitForInput`，该停点只在 Rust `log::error!` 里，Android 宿主无
#   logcat 通道，故设备上不存在具名停点文本；停泊态没有绘制工作，黑帧即其诚实输出（2026-12-06
#   实测 mean=0.00）→ 只断言 running + 进程存活 + 无崩溃，不要求渲染帧。事件驱动已可绘制的
#   引擎（prison）仍要求真帧。
# artemis — 能力补齐波逐门关闭：87d6e268 时停在 `persist`（docs/validation/artemis.md:201），
#   07.10 后停在 `var system="fullscreen"`。每个未关之门都是具名 `Open` 契约失败，宿主
#   status.message 携其原文；因此设备锚钉住的不变量是「宿主呈现的是适配器的具名契约失败，
#   而非静默 running」，具体门名由引擎侧 gated 测试（07.10/07.11…）钉住。若整段 boot 全通
#   使该不变量消失，本锚须翻转 running+真帧，届时按当时文档改写（不得沿用本条）。
# prison — crates/crysirror-prison/src/adapter.rs `step_inner`：每 tick 先绘 `DAY   %d` HUD
#   （`0x24e33`）再提交一帧，然后等输入；无具名失败停点 → running + 真帧。
ENGINE_SPECS = {
    'bishop': EngineSpec(
        'bishop', 'Bishop', 'com.pc2android.bishop',
        game_dir('PC2A_BISHOP_GAME', '黑教室/解压/黒の教室'),
        'crates/crysirror-bishop/src/adapter.rs',
        'stop', ('LoadExScript',),
        'docs/validation/bishop.md §行为：boot.lua:30 LoadExScript `ScrollBar` has no readable body',
        observe=1800,
    ),
    'srpgstudio': EngineSpec(
        'srpgstudio', 'SRPGStudio', 'com.pc2android.srpgstudio',
        game_dir('PC2A_SRPGSTUDIO_GAME', '新说魔法少女/L2217/L2217/新説魔法少女'),
        'crates/crysirror-srpgstudio/src/adapter.rs',
        'running', (),
        'crates/crysirror-srpgstudio/src/adapter.rs present(): parks at WaitForInput, no frame work (black frame is its honest output)',
        frame='any',
    ),
    'artemis': EngineSpec(
        'artemis', 'Artemis', 'com.pc2android.artemis',
        game_dir('PC2A_ARTEMIS_GAME', '七人/解压/夜這いする七人の孕女 The Motion'),
        'crates/crysirror-artemis/src/adapter.rs',
        'stop', ('is Open', 'is unsupported'),
        'docs/validation/artemis.md：boot 停在具名契约（07.13 后为 item 50 `save is unsupported`；更早为 persist/var/scetween 的 Open）',
    ),
    'prison': EngineSpec(
        'prison', 'Prison', 'com.pc2android.prison',
        game_dir('PC2A_PRISON_GAME', 'cabi-被隔离的人们-解压/M/07'),
        'crates/crysirror-prison/src/adapter.rs',
        'running', (),
        'crates/crysirror-prison/src/adapter.rs step_inner(): DAY   %d HUD + one frame per tick',
    ),
}


def host_texts(texts):
    """Drop the host keypad's button labels from a UI-text sample.

    The pad is part of the player UI but carries no host state; leaving its
    labels in makes `status_failure` read "CTRL" as a boot failure and keeps
    the running-quiet detector from ever going quiet.
    """
    return [text for text in texts if text not in PAD_LABELS]


def status_failure(texts):
    for text in host_texts(texts):
        lowered = text.lower()
        if lowered.startswith(BENIGN_STATUS) or lowered in ('paused', 'stopped'):
            continue
        return text
    return None


def observe_state(device, evidence, deadline_seconds=600, quiet_needed=20):
    """Classify the host state from the device alone; never raises for a product verdict.

    The host keeps a status TextView for every non-running phase (loading, waiting_surface,
    paused) and shows the engine's error text for `phase: failed`; only `running` hides it
    (`embedded.rs:505`, `MainActivity.java` poll). The phase turns `running` when the surface
    attaches, *before* the first VM tick, and a session's boot (volume index, script load)
    runs inside that tick: a failure can land tens of seconds after the text disappears.
    `running` is therefore only reported after `quiet_needed` consecutive polls without text
    (60 s at 3 s), otherwise the 2026-12-06 Artemis run reports running while the boot had
    already failed. `Stopped` is terminal: the runtime only reports it after the VM sessions
    halted (`vm_sessions_halted`).
    """
    deadline = time.time() + deadline_seconds
    seen = []
    quiet = 0
    last_reclaim = 0.0
    while time.time() < deadline:
        if device.pid() == 0:
            time.sleep(2)
            continue
        if device.package not in device.focus():
            # Another app (e.g. a parallel session's test build) can steal
            # focus; the dump only sees the active window, so reclaim ours
            # instead of counting a sample we cannot read.
            if time.time() - last_reclaim >= 15:
                device.shell('am', 'start', '-n',
                             f'{device.package}/org.crysirror.player.MainActivity', check=False)
                last_reclaim = time.time()
            time.sleep(2)
            continue
        hierarchy = device.ui_hierarchy()
        texts = host_texts(device.ui_texts(hierarchy))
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
        elif f'package="{device.package}"' in hierarchy and 'android.view.SurfaceView' in hierarchy:
            quiet += 1
            if quiet >= quiet_needed:
                (evidence / 'status-texts.txt').write_text(
                    '\n'.join(seen) or '（未捕获到加载态文本：首帧界面已是 running）', encoding='utf-8')
                return 'running', f'宿主状态层已收起：{quiet_needed} 次连续轮询（{quiet_needed * 3}s）无状态文本'
        else:
            quiet = 0
        time.sleep(3)
    return 'timeout', f'等待运行态超时；最后一次状态文本：{seen[-1] if seen else "未观察到状态文本"}'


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


def evidence_dir(engine='aoi'):
    """PC2A_EVIDENCE_DIR wins so a run can archive its screenshots; otherwise a temp dir.

    Evidence is kept on purpose: a red run has to be diagnosable from its screenshot and logcat.
    """
    configured = os.environ.get('PC2A_EVIDENCE_DIR')
    path = Path(configured) if configured else Path(tempfile.mkdtemp(prefix=f'p2a-{engine}-device-'))
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_out(evidence):
    """PC2A_BUILD_DIR shares one Gradle/native cache across engines; default stays per-run.

    The APKs are told apart by `--name`, and every run passes `--fresh`, so a shared
    directory cannot leak an earlier engine's artifact into this run's evidence.
    """
    configured = os.environ.get('PC2A_BUILD_DIR')
    path = (Path(configured) if configured else evidence) / 'build'
    path.mkdir(parents=True, exist_ok=True)
    return path


def adb_prefix(adb):
    serial = os.environ.get('PC2A_DEVICE_SERIAL')
    return [adb] + (['-s', serial] if serial else [])


class Device:
    """One adb entry point so every device command shares the timeout and the failure text."""

    def __init__(self, test, adb, package):
        self.test = test
        self.prefix = adb_prefix(adb)
        self.package = package

    def run(self, *arguments, check=True, timeout=180):
        result = subprocess.run(self.prefix + list(arguments), capture_output=True, text=True, timeout=timeout)
        if check and result.returncode != 0:
            self.test.fail(f'adb {" ".join(arguments)} 失败（exit {result.returncode}）：{result.stderr.strip()[-500:]}')
        return result

    def shell(self, *arguments, **options):
        return self.run('shell', *arguments, **options)

    def pid(self):
        match = re.search(r'\d+', self.shell('pidof', self.package, check=False).stdout or '')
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
        texts = []
        try:
            root = ElementTree.fromstring(dump.encode('utf-8'))
        except ElementTree.ParseError:
            root = None
        if root is not None:
            for node in root.iter('node'):
                if node.get('package') != self.package:
                    continue
                text = (node.get('text') or '').strip()
                if text:
                    texts.append(text)
            return texts
        # The dumper single-quotes an attribute whose value contains a double
        # quote (a VM message with `"file"` does), so a naive text="..." regex
        # reads those messages as empty.
        for node in re.findall(r'<node [^>]*>', dump):
            text = re.search(r'text="([^"]*)"', node) or re.search(r"text='([^']*)'", node)
            package = re.search(r'package="([^"]*)"', node) or re.search(r"package='([^']*)'", node)
            value = text.group(1).strip() if text else ''
            owner = package.group(1) if package else ''
            if value and owner == self.package:
                texts.append(value)
        return texts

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


def build_apk(name, package, game, evidence, log):
    out = build_out(evidence)
    # --fresh: a checkpointed APK from an earlier run would predate this run's source archive,
    # and runtime-evidence must bind the APK this run actually built.
    command = [sys.executable, str(SCRIPT), '--engine', 'crysirror', '--source', str(game),
               '--out', str(out), '--name', name, '--application-id', package, '--fresh']
    result = subprocess.run(command, capture_output=True, text=True, timeout=5400)
    log.write_text(f'$ {" ".join(command)}\n\n[stdout]\n{result.stdout}\n[stderr]\n{result.stderr}\n',
                   encoding='utf-8')
    return result, out


def locate_apk(result, out, name):
    for line in result.stdout.splitlines():
        if line.startswith('APK='):
            return Path(line.split('=', 1)[1].strip())
    candidate = out / f'{name}-CrySirror.apk'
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

    def _engine_device_test(self, key):
        """05.4、05.8–05.10：四台 APK 的可观察态锚；期望值来自 `ENGINE_SPECS` 的文档/代码推导。"""
        spec = ENGINE_SPECS[key]
        adb = self._online_adb()
        game = spec.game
        if not game.is_dir():
            self.fail(f'{spec.key} 真机锚需要真实游戏目录：{game}（PC2A_{key.upper()}_GAME 可覆盖）')
        self.assertEqual('crysirror', pc2android.detect_engine(game),
                         f'生产 detect_engine 没有把 {spec.key} 路由到 crysirror')
        evidence = evidence_dir(spec.key)
        before = tree_stamp(game)
        source, archive, listing = snapshot_source(evidence)
        self.assertIn(spec.adapter, listing,
                      f'源码归档 {archive} 不含 {spec.key} 适配器：CRYSIRROR_SOURCE={source} 不是本次构建的树')
        result, out = build_apk(spec.name, spec.package, game, evidence, evidence / 'build.log')
        self.assertEqual(0, result.returncode,
                         f'APK 构建失败（完整日志 {evidence / "build.log"}）：\n'
                         f'{result.stdout[-1500:]}\n{result.stderr[-1500:]}')
        apk = locate_apk(result, out, spec.name)
        self.assertIsNotNone(apk, f'构建日志没有 APK= 行，且 {out} 下没有 {spec.name}-CrySirror.apk')
        self.assertTrue(apk.is_file(), f'构建产物不存在：{apk}')
        device = Device(self, adb, spec.package)
        install = device.run('install', '-r', str(apk), timeout=5400)
        self.assertIn('Success', install.stdout, f'adb install 未返回 Success：{install.stdout}')
        # Wipe the prior run's extracted game so the boot proves this APK's assets, not a leftover.
        device.shell('pm', 'clear', spec.package, check=False)
        device.shell('am', 'force-stop', spec.package, check=False)
        # A sibling engine's session from an earlier run can hold the foreground
        # and swallow this launch; stop the family (this project's own test
        # builds) except the package under test.
        siblings = device.shell('pm', 'list', 'packages', 'com.pc2android.', check=False).stdout
        for line in siblings.splitlines():
            name = line.strip().removeprefix('package:')
            if name and name != spec.package:
                device.shell('am', 'force-stop', name, check=False)
        device.screenshot(evidence / 'screen-before.png')
        started = time.time()
        activity = f'{spec.package}/org.crysirror.player.MainActivity'
        device.shell('am', 'start', '-W', '-n', activity, timeout=300)
        self._await_foreground(device, evidence)
        verdict, detail = self._observe_state(device, evidence, deadline_seconds=spec.observe)
        device.screenshot(evidence / 'title.png')
        time.sleep(3)
        device.screenshot(evidence / 'title-after.png')
        pid = device.pid()
        self.assertTrue(pid, '会话结束后进程已退出，无法保留 logcat')
        self._capture_logcat(device, pid, evidence, started)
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
        observed = self._assert_expected_state(spec, verdict, detail, evidence)
        print(f'\n{spec.key} 真机证据：{evidence}\n'
              f'  APK={apk} sha256={runtime_evidence.sha256_file(str(apk))}\n'
              f'  source={archive}\n  installed={installed}\n  manifest={manifest}\n'
              f'  verdict={verdict} {observed} '
              f'boot+assert={time.time() - started:.0f}s')

    def _assert_expected_state(self, spec, verdict, detail, evidence):
        """Check the state the docs made this engine owe; a mismatch stays red.

        `'stop'` needs the host to report the failure with the named stop in the text the
        user can read (status layer or, if a logger ever exists, logcat); `'running'` needs
        the hidden status layer plus a real rendered frame. Anything else fails with the
        document the expectation came from.
        """
        if spec.expectation == 'running':
            self.assertEqual('running', verdict,
                             f'{spec.key} 期望 running（{spec.citation}），实得 {verdict}：{detail}；'
                             f'证据 {evidence}（该停点无主机可见文本时，不得以日志/诊断充作具名停点）')
            if spec.frame == 'any':
                return 'frame=not-required (documented no-draw state)'
            image, mean, colours = self._assert_rendered(evidence)
            return f'frame={image[0]}x{image[1]} mean={mean:.1f} colours={colours}'
        self.assertIn(verdict, ('failed', 'stopped'),
                      f'{spec.key} 期望宿主报出具名停点（{spec.citation}），实得 {verdict}：{detail}；'
                      f'证据 {evidence}')
        texts = []
        for name in ('status-failure.txt', 'logcat.txt'):
            path = evidence / name
            if path.is_file():
                texts.append(path.read_text(encoding='utf-8', errors='replace'))
        observed = '\n'.join(texts)
        marker = next((m for m in spec.markers if m in observed), None)
        self.assertIsNotNone(
            marker,
            f'{spec.key} 的宿主文本未命中文档化停点 {spec.markers}（{spec.citation}）；'
            f'实际文本：{observed[-800:] or "（空）"}；证据 {evidence}')
        return f'stop={marker}'

    def _await_foreground(self, device, evidence, deadline_seconds=180):
        deadline = time.time() + deadline_seconds
        focus = ''
        while time.time() < deadline:
            focus = device.focus()
            if device.package in focus:
                return
            time.sleep(2)
        device.screenshot(evidence / 'screen-foreground-failure.png')
        self.fail(f'等待 {device.package} 成为前台 Activity 超时，当前焦点：{focus or "无"}')

    def _observe_state(self, device, evidence, deadline_seconds=600, quiet_needed=20):
        """Delegate to the module-level classifier the delivery harness shares."""
        return observe_state(device, evidence, deadline_seconds=deadline_seconds,
                             quiet_needed=quiet_needed)

    def _capture_logcat(self, device, pid, evidence, started=0.0):
        excerpt = device.run('logcat', '-d', f'--pid={pid}', check=False, timeout=180).stdout
        (evidence / 'logcat.txt').write_text(excerpt[-200000:], encoding='utf-8')
        # The crash buffer is device-wide and cumulative; only entries from this
        # run can verdict the app.
        crash = device.run('logcat', '-d', '-b', 'crash', '-T', f'{started:.0f}.000',
                           check=False, timeout=120).stdout
        (evidence / 'logcat-crash.txt').write_text(crash[-100000:], encoding='utf-8')
        self.assertNotIn('FATAL EXCEPTION', excerpt, '本进程 logcat 出现 FATAL EXCEPTION')
        self.assertNotIn(f'Process: {device.package}', crash, '崩溃缓冲区有本应用记录')

    def _pull_installed(self, device, evidence):
        paths = device.shell('pm', 'path', device.package).stdout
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
        colours = distinct_colours(image)
        width, height, bpp, data = image
        step = max(1, (width * height) // 4000)
        lit = sum(1 for index in range(0, width * height, step)
                  if sum(data[index * bpp:index * bpp + 3]) > 30)
        lit_fraction = lit / max(1, len(range(0, width * height, step)))
        # A frame is rendered when it is not black, or when it carries a small
        # but real drawn area (a HUD line on a black canvas is honest output:
        # prison draws DAY n as white text over black).
        self.assertTrue(mean > frames.BLACK_MEAN or (colours >= 2 and lit_fraction >= 0.0002),
                        f'截图为纯黑无绘制（mean={mean:.2f} colours={colours} lit={lit_fraction:.5f}）')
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
        result, out = build_apk(AOI_NAME, AOI_PACKAGE, game, evidence, evidence / 'build.log')
        self.assertEqual(0, result.returncode,
                         f'APK 构建失败（完整日志 {evidence / "build.log"}）：\n'
                         f'{result.stdout[-1500:]}\n{result.stderr[-1500:]}')
        apk = locate_apk(result, out, AOI_NAME)
        self.assertIsNotNone(apk, f'构建日志没有 APK= 行，且 {out} 下没有 {AOI_NAME}-CrySirror.apk')
        self.assertTrue(apk.is_file(), f'构建产物不存在：{apk}')
        device = Device(self, adb, AOI_PACKAGE)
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
        self._capture_logcat(device, pid, evidence, started)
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
        self._engine_device_test('bishop')

    def test_aoi_apk_reaches_title(self):
        self._aoi_device_test()

    def test_srpgstudio_apk_reaches_title(self):
        self._engine_device_test('srpgstudio')

    def test_artemis_apk_reaches_title(self):
        self._engine_device_test('artemis')

    def test_prison_apk_reaches_title(self):
        self._engine_device_test('prison')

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


def setUpModule():
    # Reclaim p2a-* staging clones that killed runs left behind (temp_sweep).
    from tests.temp_sweep import sweep_stale_p2a
    sweep_stale_p2a()

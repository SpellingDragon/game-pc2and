"""05.12 互动路径交付验收（D11 / owner 2026-12-06 裁定：标题截图不是交付）。

owner 的裁定：只有按交付流程（`skills/pc2android/README.md`「验收与证据」「交付门槛」）
通过互动路径验收的构建才算「接入完成」；05.4/05.5/05.8–05.10 的冒烟锚只是内部验证件。

本文件对五引擎逐台串行执行：构建（`CRYSIRROR_SOURCE`=集成树）→安装→启动→标题截图→
按该游戏实际菜单逐步操作（进入场景/首句、存/读、快存/快读、回溯、自动、跳过、设置、
回标题、选项、翻页、转场）→每步截图与操作日志。判据是**可见状态发生预期变化且无失败
文本/FATAL**；适配器的具名停点（状态层文本）即红并记录停点原文。

证据（每台一个目录，默认 `/tmp/p2a-delivery-<engine>/`，`PC2A_DELIVERY_DIR` 可覆盖）：
- `delivery-evidence.tsv`：source/artifact/installed 的 sha256 与日期（绑定本次构建）；
- `delivery-steps.tsv`：逐步 action/change/ambient/state/detail（可复跑的判定原始数据）；
- `title.png` 与每步 `NN-<step>-before/after.png`；
- `menu.md`：该台实际观察到的菜单结构（截图名 + 屏幕坐标 + 文本），无界面时写明观察
  方式与 delta，供修复叶重定坐标。

与既有锚的分工：本文件不重复 05.4–05.10 的可观察态断言，只在 `title` 步复用同一
`observe_state`（导入自 `test_engine_onboarding`）判定宿主状态；冒烟锚绿而本文件红是
预期形态（`⊘ 以冒烟绿冒充交付`）。交互步骤坐标/文本一律来自 `menu.md` 的实测，未观察到的
界面不以盲坐标冒充（`action=None` → 具名失败；该台确实不呈现的界面声明 `absent`），防止
动画噪声被当成「过了」。

`PC2A_DEVICE_TEST` 三态门控沿用：未设置 → skip；设置但无 adb/设备 → fail（有门缺设备
是 Fatal，不是 Skip）。设备串行：测试启动前 force-stop 同族包，结束时卸载本包释放设备
空间；构建产物在绑定 sha 之后删除（证据只留 tsv/log/截图）。

## 四面口径（owner 2026-12-08 裁定）

README「验收与证据」把交付路径收成四面：**控制面**（方向/确认/取消及其余映射键各操作
一次）、**菜单面**（打开菜单完成一项，优先存/读）、**翻译面**（标题、菜单文案、场景内
文本各抽一处）、**游玩面**（从标题进入后跨过一个场景）。每一步带 `plane` 标注；
`delivery-steps.tsv` 的列与顺序不动，`detail` 列以 `[plane]` 前缀标出（sha 绑定与
`runtime-evidence.tsv` 不变）。一次按压只算一步：同一按压覆盖多面时 `plane` 以逗号并记
（Aoi 的 `choice`、Pasture 的 `page`、Bishop 的 `control-enter`）。

`gap` 是第四种状态（既有 `absent` 之外）：路径内该面存在但**本台不可达或本台键位表没有
消费方**，按具名缺口记录、不计为通过、也不阻断后续步。它与 `action=None` 的 `failed`
分工不变：`failed` 仍是「该画出界面而没画」，`gap` 是「该面按本台实际键位/剧情不可达」。
缺口步仍按一次（证据留 change/ambient 实数），只是状态记 `gap`。

键位面只有一条路：`MainActivity.keyMask` 把 ENTER/SPACE/DPAD_*/TAB/SHIFT/CTRL/ESCAPE
映到共享 `buttons` 位（ENTER=bit0、SPACE=bit1、LEFT=bit2、RIGHT=bit3、UP=bit4、
DOWN=bit5、TAB=bit6、SHIFT=bit11、CTRL=bit12、ESCAPE=bit19），触摸落
`MOUSE_LEFT`(bit16)，BACK/Menu 脉冲落 `MOUSE_RIGHT`(bit17)；`adb shell input keyevent`
的码因此是 19/20/21/22（方向）、66（ENTER）、111（ESCAPE）、113（CTRL）、4（BACK）。
每台的 `control-*` 步按该引擎自己的键位表（Aoi 的 AGS 位表、Pasture 的 `POLL_SITES`、
SRPG 的 `input_key_mask`、Artemis 的 `KEY_BINDINGS`、Bishop 的 `title_scene`）决定
「断言可见变化」还是「具名无变化缺口」；键到不了引擎与键到了但无消费方分开写清。

翻译面 logcat 通道（宿主已定稿，`skills/pc2android/README.md`「设备可读翻译通道」）：
`crysirror-mobile` 在 `Native.initialize` 安装 android_logger（tag `P2ATranslation`，只放行
`crysirror_runtime::translation`），`crysirror-runtime/src/translation.rs` 的
`Override::note_match` 把逐 key 首命中写成 `translation: matched {key}`（`LOG_BUDGET` 1024
键上限）并经该 tag 进 logcat；`MainActivity` 的 status 轮询读 `Status.translation`，计数
变化时写同 tag 一行 `matched=<n> missed=<n> missing_glyphs=<n>`（未挂载表的会话不写行）。
翻译面因此按这两类行断言「引擎前缀键命中、`missing_glyphs=0`」，有 `expect` 的面按本面
记录判命中；会话级 `missed` 总数只随证据回报、不作否决（运行时只报总量不报逐 key miss，
表外文本本来就合法 miss，attempt4 matched=3654 missed=5481 不阻塞本面判定）。两类行都探不到
就记具名缺口并归档观测点 before/after 截图与像素差，**不以像素差冒充译文落位**
（`⊘ 以像素差冒充翻译通过`）。Aoi/Pasture 的标题是位图（README「五引擎翻译面口径」
D5），替代观测点写「标题后首屏」。

译文挂载（2026-12-08 设备轮实测翻译面 0/3：构建没挂 `pc2android-l10n.tsv`）走 09.4 的
构建路径：设了 `PC2A_L10N_FACES`（`test_localization_delivery` 的 faces JSON）时把游戏树
克隆成译文源（`--export-table` 导出 → 三个面 target 按 key 填表 → 克隆树根留 workbook），
构建加 `--localization-engine <engine>` + `--localization-source workbook`；未设时翻译面
三处记具名缺口并写明「本次构建没有挂载 pc2android-l10n.tsv」，不假绿。

logcat 只读本次会话窗口：先 `pidof <package>` 取本进程（`--pid=`），取不到才退到本次
`am start` 的时刻（`-T`）。tag 缓冲自开机累积，全量读会把上一轮（20:35 Aoi）的 matched
当成本轮的（`⊘ 拿旧行的 matched 凑翻译面`）。

skip 的 `input keyevent 113` 在同一时刻注入 down/up，引擎的释放边沿吃不到；harness 改
`('longkey', 113)`（`input keyevent --longpress 113`，多注入一个带 `FLAG_LONG_PRESS` 的
down）。引擎侧释放边沿锁存是另一单修复，两侧同时到位才算修好（双保险）。
"""
import base64
import hashlib
import json
from tests.temp_sweep import sweep_stale_p2a  # noqa: E402
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from xml.etree import ElementTree

from tests.test_engine_onboarding import (
    AOI_GAME,
    Device,
    ENGINE_SPECS,
    SCRIPT,
    build_apk,
    build_out,
    frames,
    load_module,
    locate_apk,
    observe_state,
    pc2android,
    runtime_evidence,
    snapshot_source,
    host_texts,
    status_failure,
    tree_stamp,
)

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

# 09.4 译文构建的同一套面表解析/克隆/填表（只导入，不改该文件）：交付 harness 与
# 09.4 门必须读同一份 faces 契约，否则两条构建路径译的不是同一批行。
from tests.test_localization_delivery import (  # noqa: E402
    apply_faces,
    clone_game,
    load_faces,
    three_faces,
)
import localization_table  # noqa: E402
import crysirror_pad  # noqa: E402
import render_evidence  # noqa: E402
import qlie_localization  # noqa: E402
# 09.1e 的 bsxx.dat 只读解析（首个 0x1d 站点、描述符 6/7）：Bishop 存档夹具的 pc 与
# 变量数必须来自被测游戏的同一份容器，harness 不写死 0x37b35/168。
import bishop_localization  # noqa: E402
rgss_evidence_tool = load_module(
    'pc2android_rgss_runtime_evidence', ROOT / 'tools' / 'rgss3_runtime_evidence.py')
from tests.test_engine_onboarding import VALIDATE  # noqa: E402
ACTIVITY = '{package}/org.crysirror.player.MainActivity'
DATE = time.strftime('%Y-%m-%d')
# Gap between the taps of one `('taps', ...)` action: each press must be sampled as its
# own down edge by the running frame loop, and a menu must redraw its next control (the
# DATA row -> action button -> confirmation chain) before the next press lands.
TAP_GAP = 0.8
# 09.4 faces JSON（operator 的 /tmp 文件）：设了才把译文挂载进这次构建。
FACES_ENV = 'PC2A_L10N_FACES'
# 09.4 写进克隆树根的表名；`localization_table.find_table` 按 .tsv 后缀扫描，构建据此填译文。
WORKBOOK_NAME = 'pc2android-l10n-workbook.tsv'
# 未设 faces 时翻译面三处的具名缺口：原因在构建，不在探针（探针仍会读，命中照常判过）。
NO_MOUNT = (f'{FACES_ENV} 未设置：本次构建按普通路径构建，没有挂载 '
            f'{localization_table.OVERRIDE_NAME}（09.4 的 --localization-engine + '
            '--localization-source workbook 构建），翻译面不可观测')
# 一行文本自身的墨量就是「推进一行」这一步的全部可见变化，所以下限跟着这次构建真正
# 渲染的那一行走：未译日文行实测 0.0058（/tmp/p2a-delivery-pasture/03-first_line-after.png），
# 挂 09.4 workbook 后同一动作画的是更短的中文行，实测 0.0022（attempt4：5628 px，
# 文本带 x 420–681、y 821–850，ambient 0.0000）。0.0015 在实测值下留抗锯齿余量、
# 又远高于实测 ambient；未挂表构建仍用 0.004，旧断言不因此减弱。HYMT3 全表构建与
# workbook 面表构建一样在运行时挂 pc2android-l10n.tsv（译文行），按挂表档取 0.0015。
LINE_DELTA = 0.0015 if (os.environ.get(FACES_ENV)
                        or os.environ.get('PC2A_L10N_HYMT3')) else 0.004
# SRPG 画布 640x480 在 2400x1080 会话里按 2.25 倍铺满 1440x1080（x=480..1920），
# 行级文本变化只占整帧约 0.3%：2026-12-15 地图层真实绘制后的设备实测行推进
# change=0.002986、ambient=0.0000（旧黑屏底实测 0.0035）；通用 0.004 档会把真
# 推进判红。SRPG 的行级档取 0.002，留出实测余量，理由与 LINE_DELTA 同型
# （行级内容变化的单一来源，按画布分档）。
SRPG_LINE_DELTA = 0.002


class Step:
    """One delivery-path step: an observed action plus the change it must produce.

    `action` is `('tap', x, y)` / `('key', code)` / `('longkey', code)` /
    `('text', label)` / `('taps', [(x, y), ...])` / `('seq', [action, ...])` in
    **device pixels** (the host maps viewport points into the VM canvas, so device
    coordinates are what the user actually touches). `('longkey', code)` is
    `input keyevent --longpress <code>`: the plain pair injects down/up at one
    instant and a release-edge consumer never samples the hold (the 2026-12-08
    skip step), while the long-press form adds a `FLAG_LONG_PRESS` down between.
    `('taps', ...)` presses its points in order, `TAP_GAP` seconds apart, for a menu that
    only reveals the next control after the previous press; `('seq', ...)` runs its
    sub-actions in order, `TAP_GAP` apart, for a step that must mix a key with presses
    (Aoi's save window return). The before/after pair still brackets the whole sequence.
    `None` means the menu that would carry this step was never observed for this title:
    the step fails by name instead of tapping blind.

    `plane` is the owner's four-plane tag (`control` / `menu` / `translation` / `play`,
    comma-joined when one press serves two), `context` says whether the press lands on
    the title or in-game, `gap` turns the step into a named gap (unreachable or no
    consumer: recorded, never counted as passed), `note` is appended to a passing step's
    detail, `translate` names a translation observation point (no input; the log probe
    decides the state), and `expect` names that point's own pool record (`#seg:<offset>`):
    a matched key is `<engine>:<fingerprint>#seg:<offset>`, where the fingerprint is the
    extraction digest (it moves with the build) and the offset is the game's own text
    record, so the suffix is the part that identifies the face.
    """

    def __init__(self, sid, label, action, settle=4.0, min_delta=0.01, ambient_factor=3.0,
                 absent='', plane='menu', context='', gap='', note='', translate='', expect='',
                 log_probe=(), log_scope='step', counters=False, bg_edges=False,
                 counters_hold=False, story_hold=False, story_band=None,
                 audio_probe=False, check=None):
        self.sid = sid
        self.label = label
        self.action = action
        self.settle = settle
        self.min_delta = min_delta
        # Multiplier on the measured idle ambient delta; default 3 keeps the
        # historical threshold while small visible sprite moves (SRPG's animated
        # 64x64 menu cursor) can lower it explicitly.
        self.ambient_factor = ambient_factor
        self.absent = absent
        self.plane = plane
        self.context = context
        self.gap = gap
        self.note = note
        self.translate = translate
        self.expect = expect
        self.audio_probe = audio_probe
        # Device-side verdict for a press whose effect is a store, not a pixel edge
        # (Bishop's rewritten save writes `bishop/rewrite/no###` without redrawing):
        # the callable reads the device file and returns (ok, detail); the frame
        # delta stays recorded as evidence only.
        self.check = check
        # Substrings that must all appear on one adapter logcat line inside this
        # step's window: an animated scene's frame delta cannot separate a small
        # visibility toggle from its own motion, so the state edge is read from
        # the adapter's named line instead (artemis `P2AVisibility`, 2026-12-09).
        self.log_probe = tuple(log_probe)
        # `run` reads the whole session's logcat: a time-driven scene can cross
        # the observed content edge before this step's own window opens.
        self.log_scope = log_scope
        # `counters`: the verdict is the P2ATranslation counters moving inside
        # this step's window. With the story idle (no auto-advance; measured
        # 2026-12-09: counters frozen for 10 s), movement after the press is
        # press-caused content progress — the only stable edge for this engine
        # (its click waits complete through the Lua CLICK path, not the native
        # `@` arm).
        self.counters = counters
        self.counters_hold = counters_hold
        self.story_hold = story_hold
        self.story_band = story_band
        # `bg_edges`: the run-window log must name the step's own target sheet
        # (the string form, e.g. `bg17a`) and show at least two distinct
        # `image/bg/...` sheets. `True` keeps the older "any two sheets" form
        # for engines whose crossing target is not a single named sheet.
        # A loose "any two" check would accept boot-logo → first-scene draws
        # without ever reaching the intended crossing (`bg18a` → `bg17a`).
        self.bg_edges = bg_edges


def menu_steps(**actions):
    """The leaf's fixed capability list; a step without an observed action stays `None`.

    Declaring `absent=` is reserved for a capability the *title* demonstrably
    does not have (observed menu without that entry), not for an adapter that never drew
    a menu: an undrawn menu is a defect, not a missing game feature.
    """
    ordered = (
        ('enter', '进入（开始/继续/新游戏）'),
        ('first_line', '进入场景/首句'),
        ('save', '存'),
        ('load', '读'),
        ('quicksave', '快存'),
        ('quickload', '快读'),
        ('backlog', '回溯'),
        ('auto', '自动'),
        ('skip', '跳过'),
        ('config', '设置'),
        ('return_title', '回标题'),
        ('choice', '选项'),
        ('page', '翻页'),
        ('transition', '转场'),
    )
    return [Step(sid, label, actions.get(sid)) for sid, label in ordered]


# The Android key codes that actually reach an `InputFrame`: `MainActivity.keyMask`
# maps exactly these to shared `buttons` bits (ENTER=1, SPACE=2, DPAD_LEFT=4,
# DPAD_RIGHT=8, DPAD_UP=16, DPAD_DOWN=32, TAB=64, SHIFT=2048, CTRL=4096,
# ESCAPE=1<<19); BACK/Menu is the `MOUSE_RIGHT` pulse (`onBackPressed`).
KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT = 19, 20, 21, 22
KEY_ENTER, KEY_ESCAPE, KEY_CTRL, KEY_BACK = 66, 111, 113, 4


def key_command(code, longpress=False):
    """`adb shell` arguments for one key event; `--longpress` adds the held form.

    `input keyevent <code>` injects down and up at the same uptime, so a consumer
    that only samples the pressed mask once per frame never sees the hold (Pasture's
    skip reads the Ctrl release edge, delivery-steps.tsv change 0.0000). The
    long-press form injects a second ACTION_DOWN carrying `FLAG_LONG_PRESS` between
    them. Whether that spans a frame is for the device round to measure (not
    measured here); the engine-side release-edge latch is the other half of the
    2026-12-08 fix.
    """
    command = ['input', 'keyevent']
    if longpress:
        command.append('--longpress')
    command.append(str(code))
    return command


# 验收的控制面必须走真实用户可达的输入面：触屏手机的键只来自宿主虚拟键盘
# （README「输入面」）。PC2A_PAD_INPUT=1 时 `_act` 把 pad 覆盖的键改成点按
# 键盘坐标（`input tap`），长按形态在同一坐标按住（`input swipe x y x y ms`）；
# BACK 是系统导航键（每台 Android 设备都有），保持 keyevent 注入。默认关闭是
# 为了让保持注入语义的诊断/单测路径原样可跑——验收命令显式带 =1。
PAD_ENV = 'PC2A_PAD_INPUT'
PAD_HOLD_MS = 800
PAD_BUTTON_LABELS = frozenset(label for (_id, label, _code, _bit) in crysirror_pad.PAD_KEYS)
PAD_LABEL_BY_ID = {key_id: label for (key_id, label, _code, _bit) in crysirror_pad.PAD_KEYS}


def pad_button(code):
    """虚拟键盘上承载该 KeyEvent 的按钮 id；pad 无此键返回 None（如 BACK）。"""
    return next((row[0] for row in crysirror_pad.PAD_KEYS if row[2] == code), None)


def pad_press(device, code, held=False):
    """在宿主虚拟键盘上点按/按住一个键；返回动作文本，pad 无此键返回 None。

    坐标由 `crysirror_pad.pad_geometry` 按当前屏幕尺寸算出，Java 那边由
    `tests/test_crysirror_host_input.py` 钉住同一组整数，两边漂移即红。
    若宿主按 `input-profile.json` 在 `touch` 模式下默认收起键盘（只显 `KEY` 手柄），
    首次需要键盘按键时通过真实用户长按 `KEY` 手柄展开键盘；若裁剪后的键集不含该键，
    返回 None 回退到 keyevent 而不点空白区。
    """
    button = pad_button(code)
    if button is None:
        return None
    size = getattr(device, 'pad_size', None)
    if size is None:
        output = device.shell('wm', 'size', check=False).stdout or ''
        match = re.search(r'(\d+)x(\d+)', output)
        size = (int(match.group(1)), int(match.group(2))) if match else None
        device.pad_size = size
    if size is None:
        raise LookupError(f'虚拟键盘按点不可得：wm size 无输出（{output.strip()!r}）')
    visible_labels = getattr(device, 'pad_visible_labels', None)
    if not isinstance(visible_labels, (set, frozenset)):
        visible_labels = None
    if visible_labels is None and callable(getattr(device, 'ui_texts', None)):
        texts = device.ui_texts()
        if isinstance(texts, (list, tuple, set, frozenset)):
            text_set = set(texts)
            visible_labels = frozenset(text_set & PAD_BUTTON_LABELS)
            if not visible_labels and 'KEY' in text_set:
                hx, hy = crysirror_pad.pad_tap('handle', *size)
                device.shell('input', 'swipe', str(hx), str(hy), str(hx), str(hy), str(PAD_HOLD_MS))
                time.sleep(0.4)
                refreshed = device.ui_texts()
                if isinstance(refreshed, (list, tuple, set, frozenset)):
                    visible_labels = frozenset(set(refreshed) & PAD_BUTTON_LABELS)
            device.pad_visible_labels = visible_labels
    if visible_labels is not None and PAD_LABEL_BY_ID[button] not in visible_labels:
        return None
    x, y = crysirror_pad.pad_tap(button, *size)
    if held:
        device.shell('input', 'swipe', str(x), str(y), str(x), str(y), str(PAD_HOLD_MS))
        return f'pad-hold {button} {x},{y}'
    device.shell('input', 'tap', str(x), str(y))
    return f'pad-tap {button} {x},{y}'


def control_step(name, action, reason='', context='标题', min_delta=0.01, note='',
                 log_probe=(), counters=False, bg_edges=False, ambient_factor=3.0):
    """One control-plane press: an asserted visible change or a named no-change gap.

    `reason` makes it a gap (the engine's own key table has no row for the key, or the
    key reaches the engine with no consumer); `note` names what the press is expected to
    do when it is asserted. Both carry `context` so the evidence says whether the press
    landed on the title or in-game.
    """
    step = Step(f'control-{name}', f'控制面 {name}', action,
                min_delta=min_delta, ambient_factor=ambient_factor, plane='control',
                context=context, log_probe=log_probe, counters=counters, bg_edges=bg_edges)
    step.gap = f'{context}：{reason}' if reason else ''
    step.note = note
    return step


def translation_step(sid, point, reason='', expect=''):
    """One translation observation point: screenshots plus the logcat status probe.

    No input. `reason` marks a point the log cannot prove (a bitmap title, or a declared
    substitute observation point); the probe still runs, so a build that grows a log
    outlet is tested rather than assumed. `expect` is the face's own pool record
    (`#seg:<offset>`): the probe names whether that record matched, so a miss is
    attributed to the face it belongs to instead of hiding behind another face's hit.
    """
    step = Step(sid, f'翻译面 {point}', ('probe',), settle=0.0, min_delta=0.0,
                plane='translation', expect=expect)
    step.translate = point
    step.gap = reason
    return step


def audio_step(sid='audio-playback', label='音频面 实机非静音核验', context='游玩'):
    """Fifth delivery plane: real-device non-silent audio track verification."""
    return Step(sid, label, ('probe',), settle=0.0, min_delta=0.0,
                plane='audio', context=context, audio_probe=True)


def insert_before(steps, sid, extra):
    """The same list with `extra` placed immediately before the step `sid`."""
    index = next(index for index, step in enumerate(steps) if step.sid == sid)
    return steps[:index] + list(extra) + steps[index:]


def insert_after(steps, sid, extra):
    """The same list with `extra` placed immediately after the step `sid`."""
    index = 1 + next(index for index, step in enumerate(steps) if step.sid == sid)
    return steps[:index] + list(extra) + steps[index:]


def pasture_menu_steps():
    """Pasture: intro page, DATA save/load, skip, settings, return title and the page boundary.

    A single text line is a real visible change but smaller than the generic
    1% step threshold; `first_line` gets `LINE_DELTA` (still above the measured
    0.0000 ambient noise). See ``/tmp/p2a-delivery-pasture/03-first_line-after.png``.
    The save/load DATA swaps keep the generic 1% (the measured bar-strip and
    list swap is 0.0112/0.0163 over 0.0000 ambient).

    Geometry from design sections 08.17/08.19 and the recovered hit models in
    ``crates/crysirror-pasture/src/{title,game,settings}.rs``. Rows: band
    x in [204, 1076], row i centre y = 193 + 80i +-40 (ROW_LEFT/ROW_RIGHT/
    ROW_Y/ROW_STEP/ROW_HALF, title.rs:565-575); an occupied row's delete strip
    starts at x 1043, so row presses use x 640. Target is record 3
    (`prison_003.sav`, the crate roundtrip test's slot); row 0 is skipped: it
    is `-AUTOSAVE-`, an empty autosave row enables only the close action
    (`0x423ab6`) and `advance_day` rewrites it. An empty numbered row's body
    press itself raises the state-4 confirmation (`0x423a9c`) and its action
    slots are [0,0,3], so the 存档 button has no hit box there and save taps
    the confirmation yes directly (every run starts from `pm clear`, so
    record 3 is empty and the state-5 overwrite branch cannot occur).
    Confirmations land on the selected row, yes j=0 centre (880, row y)
    (CONFIRM_X/CONFIRM_HALF, title.rs:620-626). The occupied row's load action
    is direction-independent (`0x423aed`): action j=1 centre (563 + 205, 605)
    (ACTION_X/ACTION_STEP/ACTION_TOP/ACTION_BOTTOM, title.rs:610-618), then the
    state-6 confirmation yes.

    Canvas 1280x720 (title.rs CANVAS, RECT `0x776f0`) maps to the 2400x1080
    device frame at 1.5x centred: device = (canvas_x*1.5 + 240,
    canvas_y*1.5), floored like the verified taps (2050, 694 from canvas
    (1207, 463)). Verified by the existing taps: enter (1740, 357) = canvas
    (1000, 238) on title item 0, and command-bar slot 4 (2050, 694) inside
    the bar strip x 1168..1246 (game.rs HIT_LEFT/HIT_RIGHT/HIT_Y/STEP).
    Derived centres:
      row 3            (640, 433)  -> (1200, 650)
      confirm yes j=0  (880, 433)  -> (1560, 650)
      action load j=1  (768, 605)  -> (1392, 908)
      close button     (1048, 121) -> (1812, 182)  (CLOSE_BOX, title.rs:631)
      slot 5           (1207, 545) -> (2050, 817)  (HIT_Y + STEP*5)
      slider 0 plus    (945, 270)  -> (1657, 405)  (SLIDER_PLUS_X, SLIDER_Y)
      settings right   (952, 556)  -> (1668, 834)  (BUTTON_X + BUTTON_STEP)
      settings left    (752, 556)  -> (1368, 834)  (BUTTON_X)

    save: command-bar slot 4 -> row 3 -> confirm yes; the record write
    (`0x430a90`) keeps the DATA screen open (the adapter only refreshes it),
    so load first closes the screen, reopens DATA through slot 4, presses the
    now-occupied row 3 -> 读档 j=1 -> confirm yes; state 6 (`0x423f3c`) copies
    the record back and returns to the game screen (`0x40856a`). The close
    press is not optional: a command-bar tap under the open screen misses
    every DATA rectangle and would fall through to the script page. The
    direction word is never toggled; the in-game entry stores Save only
    (`0x42a2b8`).

    The load step also carries the navigation the later steps need, because
    the confirmed load drops the presented page (`load_into_game` replaces
    ``Story``; a record carries no page — port decision, README) and the
    in-game settings screen is the only recovered game -> title route
    (destination 0, `0x2f4e1`-`0x2f4f9`). Its tail: command-bar slot 5 opens
    the settings screen (the sixth arm tests hover word 6 and stores screen
    state `0x15` @ `0x42a3aa`; game.rs:36-41/158-181), the bottom-right
    button arms the confirmation (`0x2f61c`, game mode only @ `0x2f2ee`;
    settings.rs:358-398), the bottom-left button confirms, and the port
    enters the title (``Screens::enter_title``, adapter.rs:1164-1201; the
    native fade is the deferred transition render). Title item 0 (1740, 357)
    then starts a campaign — the autosave record is still empty because the
    save target is record 3 — and presents the intro page's first line.

    skip: the scripted page's confirmation mask reads the Ctrl key-up bytes
    (`0x38f47`-`0x38f69`, adapter.rs:228-236) and the native Ctrl key-up also
    fills the revealed count to the line length (`0x438f0b`-`0x438f3f`, 08.19
    row 4). ``input keyevent 113`` is KEYCODE_CTRL_LEFT; the player template's
    keyMask lands it on host bit 12 (``buttons::CTRL``), the same mapping
    Aoi's steps use. The port presents whole lines, so one release advances
    one line: line 1 -> line 2 of the same box `first_line` measured (0.0058
    change over 0.0000 ambient, delivery-steps.tsv), so the step takes
    `LINE_DELTA`. Named host dependency: Pasture confirms on the
    release edge, which ``InputMap`` derives as ``previous_down & !down``
    (input.rs:175-182) — the host's pressed mask alone is not the confirm, so
    a tick must sample the Ctrl hold between the Android onKeyDown/onKeyUp
    commands; a keyevent pair that never spans a frame shows change 0.0000
    and this threshold reports it red instead of passing.

    The 2026-12-08 device round measured exactly that: the plain pair's down/up
    land in one instant and the release edge never fires. The step therefore
    presses the held form `('longkey', 113)` (``input keyevent --longpress``),
    and the engine-side release-edge latch (separate fix) is the other half;
    either half alone is not claimed as a pass.

    config: command-bar slot 5 stores game screen state `0x15` (`0x42a3aa`)
    and the settings body owns the frame (update `0x42ec50`, draw `0x42f7a0`;
    settings.rs:2-4). Canvas (1207, 135 + 82*5 = 545) -> device (2050, 817).
    The draw queues only the three volume values (settings.rs:428-456); the
    container art is the crate README's known difference, so the visible
    change is the six-icon bar strip leaving the frame — the strip the save
    pair measured at 0.0112, which is why the generic 1% stays (the delta is
    named as the bar strip, not a full-frame swap). The second press is
    slider 0's `+` (centre x 945, row y 270, half 20; settings.rs:93-103): it
    steps one VOLUME_STEP (10) through the ``v < 100`` guard
    (settings.rs:304-337) and re-applies the shared-mixer gains; the value
    text is black (DATA_TEXT_COLOR) on the black game frame, so that press
    adds no visible delta of its own.

    return_title: the game-mode settings bottom-right button arms the
    confirmation and the left button confirms state 2 / destination 0
    (`0x2f4e1`-`0x2f4f9`; settings.rs:358-398). Geometry BUTTON_X +
    BUTTON_STEP*b with half-width 96 and band y [521, 591]
    (settings.rs:109-118): right (952, 556) -> (1668, 834), left (752, 556)
    -> (1368, 834). The step runs on the settings screen left open by
    `config` (the same window dependency Aoi's return_title has); the port
    stores screen mode 1 and clears the title object
    (`0x40818f`-`0x408206`), and the title frame is the visible change.

    choice: absent. Kinds 6-9 decode as 2-5 label records (story.rs:303-311) and
    the hit rows are measured, but each option dispatches through a
    hard-coded per-page action (`0x4897b0`...) whose table is unrecovered, the
    intro chain carries no 6-9 record (08.19 row 7) and ``Story::open_menu``
    has no caller in the delivered path. The title presents no choice screen to
    this path (menu.md: 无菜单), so the step is a named absence instead of blind
    coordinates; an absence never blocks the steps after it.

    page: the boundary test ``cmp ...,0x16`` (`0x438f6f`) calls the page
    scheduler `0x4315a0` on the current page base (08.19 row 8;
    story.rs:40-50), and the intro base `0x488a78` is a measured row: se 7
    through `0x315e9`, transition 1, page ends (story.rs:703-722). No
    page-back input exists. From the title left by `return_title`, item 0
    (1740, 357) starts the campaign (line 1), two presses on (1200, 540)
    reach line 2 and then the boundary dispatch, which clears the page. The
    composite delta is dominated by the campaign re-entry (title frame ->
    game), so the generic 1% stays and the boundary is named here rather
    than isolated in the pixel fraction.

    transition: None. Page rows write the transition word and its overlay
    quad (measured 1 and `0x10`; story.rs:640-650/703-746); the port records
    them and the renderer/fade families stay the named deferred step (08.19
    row 9). Transitions have no trigger input of their own — they gate or
    dismiss clicks — so the recorded transition 1 rides inside `page`'s
    SceneEnd instead of a step.

    The four named absences are 08.19 rows 1-3: quicksave/quickload and
    backlog (the story object keeps only the current name/line/choice
    pointers; the line-pointer word has exactly 8 references and no ring
    buffer), and auto (the line advance is exclusively the confirm mask —
    no mode flag, timer or per-tick counter, and no key/button to toggle
    one).
    """
    steps = menu_steps(
        enter=('tap', 1740, 357),
        first_line=('tap', 1200, 540),
        save=('taps', [(2050, 694), (1200, 650), (1560, 650)]),
        load=('taps', [(1812, 182), (2050, 694), (1200, 650), (1392, 908),
                       (1560, 650)]),
        skip=('longkey', 113),
        config=('taps', [(2050, 817), (1657, 405), (1657, 502)]),
        return_title=('taps', [(1668, 834), (1368, 834)]),
        choice=('taps', [(1200, 540)] * 7),
        page=('taps', [(1740, 357), (1200, 540), (1200, 540)]),
    )
    for step in steps:
        if step.sid in ('first_line', 'skip'):
            step.min_delta = LINE_DELTA
        elif step.sid in ('quicksave', 'quickload'):
            step.absent = (
                '原生无快存/快读：窗口过程仅轮询三修饰键与三鼠标键，无 F5/F9 '
                '键源（game.rs 文档；08 域矩阵）')
        elif step.sid == 'backlog':
            step.absent = (
                '原生无回溯：故事对象 0xC4CF388 只存当前名/行/选项指针，行指针字 '
                '0xc4cf39c 恰 8 处引用（1 写 7 读）无环形缓冲；故事体 '
                '0x436bd0–0x439130 不读滚轮/右键字节（08.19 行 2）')
        elif step.sid == 'auto':
            step.absent = (
                '原生无自动模式：行推进仅为确认掩码 0x438f47–0x438f69（Ctrl 键起 '
                '0x4a3d8a/b、左按 0x4a3ff1、键锁存 0x4a3df5），无模式字/计时器/'
                '逐帧计数，窗口过程无开关按键（08.19 行 3）')
    return steps


def pasture_steps():
    """Pasture's four-plane path: the pointer-only control plane, then the DATA screen.

    Pasture's key table is the program's poll inventory (`input.rs` `POLL_SITES`, 15
    rows: VK 0x01/0x02/0x04 and 0xa0–0xa5), not a Win32 translation: a key without a row
    is never read by the game. The port then declares the delivery frame's own five bits
    (`input::DELIVERY_KEYS`, 52646dc5) so the phone's D-pad and ESC reach a named
    consumer instead of being refused. The control plane therefore reads:

      up/down/left/right — asserted visible-change steps. The press reaches the title's
                  selection word (`0xc4cf5a0` through `TitleScreen::navigate`) via the
                  delivery keys `input::DELIVERY_KEYS` (52646dc5) sampled outside the native
                  pointer gate (da483f28). attempt4/5 recorded these as static gaps while the
                  keys never reached the engine; that history is a step note now. Like every
                  asserted step, the measured change is compared with the ambient value: below
                  the threshold the step fails and carries the measured number.
      enter       — the confirm key of this key table is VK 0x01 (LButton), delivered by
                  touch (`MOUSE_LEFT`); the press is a tap on the script page and the
                  measured one-line draw is its assertion.
      escape      — pressed in-game on the item box, never on the title: the title has no
                  cancel consumer (the facing screens are DATA, settings and the item
                  box), while the box takes the delivery frame's ESC bit as its back flag
                  (`game::ItemScreen::update`'s `back`, `input::escape_pressed`) and leaves
                  unconditionally (`0x4154db`'s right press is the native fallback, the ESC
                  bit is the port's own). The press is an asserted visible change: the
                  908x533 panel (game.rs PANEL, 186,90..1094,623 client) leaves the frame
                  and the game frame with its command bar returns.
      cancel      — BACK (keyevent 4) pulses `MOUSE_RIGHT` through the host's
                  `OnBackInvokedCallback` (8246b8f) and lands on the item box, whose
                  `right_pressed` path with no hovered cell closes it (`0x4154db`) — the
                  same box segment as `escape`, a different native close path. The box is
                  opened again for this second cancel, and the panel leaving the frame is
                  the assertion. The title has no cancel consumer (the facing screens are
                  DATA, settings and the item box): that is a note, not a red.

    Translation plane: `pic/title.tad` is a bitmap (D5), so the title point observes the
    substitute first screen after `enter` (`#seg:56e48`); the menu point is the item box's
    title (`#seg:75178`, `game::TITLE_POOL_ID` = 0x75178, a pool record the table replaces),
    observed on the box that `item_box` opens; the scene point is the script line `first_line`
    advanced (`#seg:56e80`). Each point names its own record (`expect`), so a miss lands on its
    own face. With a table mounted each point is a verdict step: the face's own record matched
    plus `missing_glyphs=0` is a pass (the live pixel delta is information only), a miss or a
    missing glyph is a failure; without the table the build cannot be observed and the point
    stays the named `PC2A_L10N_FACES` gap.

    Play plane: `page` crosses the page boundary (`0x438f6f` -> `0x4315a0`), which is this
    title's scene-segment switch, so that press is tagged `menu,play`.

    Command bar (2026-12-09 owner round): the six slots are 委托/物品/网络/技能/数据/选项
    (0..5). Slot 1 is the existing `item-box` step, slot 4 the `save`/`load` pair and slot 5
    `config`; the block after `page` adds slot 0 (委托 open/close) and asserts slots 2
    (网络) and 3 (技能). All three press the adapter's named `Open` today — pressing slot 0
    on a real player froze the whole game and the 委托 screen is being implemented, while
    slots 2/3 keep the native screen states 6/7 unrecovered and the game halts there — so
    those steps red by design until the adapter lands and are never written off as
    `absent`/`gap`: the native screens exist, the adapter does not. Slot 0 is 委托, not a
    history/log bar: `pasture_menu_steps`'s `backlog` absence (the story object keeps only
    the current pointers, no ring buffer) stays as it is and is unrelated to the bar.
    Geometry: device x 2050 is the proven icon column (slot 1's item tap (2050,326)); the
    slot centres use the owner's approximate device y 155/262/370/477/585/690 for slots
    0..5, so this block taps 155/370/477 and leaves the existing 326/694/817 presses alone.
    """
    # 方向四键曾是静态缺口（attempt4/5：键在指针门前被跳过，两跑实测 0 像素）。52646dc5 的
    # DELIVERY_KEYS 与 da483f28 的越门采样+锁存落地后，四键改为断言步：按压照做一次，
    # change 与 ambient 动态比较，低于阈值即 failed 并带实测数；旧机理只留一行注记。
    arrows = ('历史缺口（attempt4/5）：修复前方向键在原生指针门（0x25bb5）前被跳过、'
              '选中飘带不入帧，实测 0 像素按静态 gap 记；现为断言步——52646dc5 的 '
              'DELIVERY_KEYS + da483f28 的越门采样与锁存已落地，低于阈值记 failed 并带实测数')
    steps = insert_before(pasture_menu_steps(), 'enter', [
        control_step('up', ('key', KEY_UP), note=arrows, min_delta=0.003),
        control_step('down', ('key', KEY_DOWN), note=arrows, min_delta=0.003),
        control_step('left', ('key', KEY_LEFT), note=arrows, min_delta=0.003),
        control_step('right', ('key', KEY_RIGHT), note=arrows, min_delta=0.003),
    ])
    # 标题是位图（D5）→ 替代观测点是 enter 之后的首屏（#seg:56e48）；挂表构建上按本面
    # 记录判定，不伪造标题译文。
    steps = insert_after(steps, 'enter', [
        translation_step('translate-title', '标题后首屏', expect='#seg:56e48'),
    ])
    # 剧情页链（docs/native-api/pasture.md §16.2 的实测页面表）：intro(2 行) ->
    # briefing(5 行) -> prologue(1 行) -> prologue tail(4 行) -> rest screen(6 行 +
    # 三选一) -> 选项分支页 0x488e38 的文本行 -> 页状态归零、bar_gate=1 → 命令条入帧。
    # 每次左按（tap 1200,540）确认一行；页边界调 0x315a0 调度并记录效果。
    walk = ('tap', 1200, 540)

    def walk_step(sid, label, taps, note, min_delta=LINE_DELTA):
        return Step(sid, label, ('taps', [(1200, 540)] * taps), min_delta=min_delta,
                    context='游戏内', plane='menu', note=note)

    story_briefing = walk_step(
        'story-briefing', '菜单面 剧情页链（briefing 5 行 → prologue 首行）', 5,
        'briefing 页 [0x01, 0x00 x5, 0x16]（docs/native-api/pasture.md §16.2）：'
        '5 次确认走完 5 行到边界，0x488340 行（transition 0x0f）走 prologue gate 载入 '
        '0x488ad8 首行')
    story_prologue = walk_step(
        'story-prologue', '菜单面 剧情页链（prologue → tail 首行）', 1,
        'prologue 页 [0x01, 0x00, 0x16] 一次确认到边界；0x488ad8 行 Load 0x488ec8 '
        '（prologue tail）并写屏幕态 0/hover 0')
    story_tail = walk_step(
        'story-tail', '菜单面 剧情页链（tail 4 行 → rest screen 首行）', 4,
        'prologue tail 页 [0x01, 0x00 x4, 0x16] 四次确认走完 4 行到边界；0x488ec8 行写 '
        'transition 0x10 → rest screen 页 0x488100 首行上屏')
    choice_step = next(step for step in steps if step.sid == 'choice')
    choice_step.min_delta = LINE_DELTA
    choice_step.context = '游戏内'
    choice_step.note = (
        'rest screen 页 0x488100 [0x01, 0x00, 0x01, 0x00 x3, 0x01, 0x00 x2, 0x07 x3, 0x00 x2, '
        '0x16] 前 6 行确认后呈现三选项（关于病原体/关于感染者/可以了。）；第 7 次确认落在'
        '第三行 (1200,540)=画布 (640,360)，在 0x07 行带 y 305..375 内 → select_choice(2) '
        '经 TUTORIAL_ANSWERS[2]=0x488e38 分支 answer_choice 载入该页首行'
        '（story.rs TUTORIAL_ANSWERS/answer_choice，§16.2 rest screen 行）')
    story_rest = walk_step(
        'story-rest', '菜单面 剧情页链（选项分支页 → 命令条闸门打开）', 7,
        '选项分支页 0x488e38 的文本行逐次确认到页末；页状态归零、enter_game 的 bar_gate=1 '
        '（0x408381/0x408578）→ command_bar_gate (script_state==0) 打开，游戏屏命令条六图标'
        '入帧（gap 7 次确认后整屏变化）', min_delta=0.01)
    item_box = Step('item-box', '菜单面 物品箱（开箱）', ('tap', 2050, 326),
                    context='游戏内', min_delta=0.01,
                    note='命令条槽 1 的点击分派 0x42a1d1 存屏幕态 5 → 物品箱体 0x415280；'
                         '面板 908x533 客户区（game.rs PANEL）整块换掉游戏帧；'
                         '槽 1 设备像素 (2050,326)（09.4 run4 实证）')
    translate_menu = translation_step('translate-menu', '菜单文案', expect='#seg:75178')
    steps = insert_after(steps, 'first_line', [
        translation_step('translate-scene', '场景内文本', expect='#seg:56e80'),
        control_step('enter', ('tap', 1200, 540), context='游戏内', min_delta=LINE_DELTA,
                     note='本台键位表的确认 = VK 0x01（LButton），触摸投递：'
                          '一按推进一行（未译行实测 0.0058、挂表后的中文行 0.0019，'
                          'ambient 均 0.0000）；intro 边界调 0x488a78 行并播 se 7'),
        story_briefing, story_prologue, story_tail, story_rest,
        item_box, translate_menu,
        control_step('escape', ('key', KEY_ESCAPE), context='游戏内',
                     note='ESC 在物品箱上：ItemScreen::update 的 back 旗标走 '
                          'input::escape_pressed（ESC 位）即关箱（game.rs：back 无条件'
                          ' close；0x4154db 的右键是原生回退，ESC 位由端口自绑）→ '
                          '面板离帧、游戏帧与命令条回来'),
        # ESC 关箱后重开一次，给 cancel 的右键路径一个打开的箱面（BACK 只在这一段有消费方）。
        Step('item-box-reopen', '菜单面 物品箱（重开：BACK 取消断言）', ('tap', 2050, 326),
             context='游戏内', min_delta=0.01,
             note='第二次开箱：escape 与 cancel 是同一物品箱段的两条取消路径，各需一次开箱'),
        control_step('cancel', ('key', KEY_BACK), context='游戏内',
                     note='BACK（keyevent 4）→ 宿主 OnBackInvokedCallback 投 MOUSE_RIGHT '
                          '脉冲（8246b8f）；物品箱 update 的 hover==0 && right_pressed 走原生 '
                          '0x4154db 关箱（game.rs：ESC 走 back 旗标，右键仍守 hover 守卫）→ '
                          '面板离帧即断言；标题无取消消费方（面向屏为 DATA/设置/物品箱），'
                          '只在标题侧记注记、不判红'),
    ])
    for step in steps:
        if step.sid == 'page':
            step.plane = 'menu,play'
            step.note = ('场景切换（play 面）：0x438f6f 的边界测试调 0x4315a0 清当前页，'
                         '即本台的场景段切换；页为 intro 边界后 briefing 首行')
    # 该台无独立转场界面：转场记录 1 随 page 帧呈现（story.rs:703-722），不单列步骤。
    transition = next(step for step in steps if step.sid == 'transition')
    transition.absent = (
        '该台无独立转场界面；转场记录 1 随 page 帧内呈现（story.rs:703-722），'
        '场景段切换由 page 面覆盖，不单列步骤')
    # 命令条六槽矩阵（2026-12-09 owner 核验）：槽 1 = item-box 步、槽 4 = save/load 对、
    # 槽 5 = config 步已覆盖；这里补槽 0（委托开/关）与槽 2/3（网络/技能）。槽 0/2/3 都
    # 撞适配器的具名 Open：真机按槽 0 曾整局冻住（委托屏上游在途），槽 2/3 的原生屏态
    # 6/7 未回收、落地前游戏同样停住——三步按断言步判红，绝不记 absent/gap：原生屏在，
    # 缺的是适配器。块置于 page 的 SceneEnd 之后（page 清页后会话回到游戏屏/命令条）；表
    # 尾放置让首红不把前序四面的既证挡成 blocked。坐标依据见 `pasture_steps` 文档串：
    # 图标列设备 x 2050，槽心按适配器恢复几何 y 202/326/448/571/694/817（槽 0..5；
    # item 326、存读 694、设置 817 均已设备实证）；既有 item-box (2050,326)、save/load (2050,694) 与 config
    # (2050,817) 的按压保持不动。槽 0 是委托，不是历史回溯：backlog 的缺席（故事对象
    # 只存当前指针、无环形缓冲）与命令条无关，保持原样。
    commissions = Step(
        'command-commissions', '菜单面 委托（命令条槽 0：开）', ('tap', 2050, 202),
        context='游戏内',
        note='命令条槽 0 = 委托屏（原生屏）。2026-12-09 owner 核验：真机按首个图标即撞'
             '适配器的具名 Open、整局冻住——委托屏实现上游在途。落地前本步按红，不记 '
             'absent/gap：原生屏在，缺的是适配器。判据：委托屏整帧替换游戏帧与命令条'
             '（整屏，取 1%）。矩阵：槽 1 = item-box 步、槽 4 = save/load 对、槽 5 = '
             'config 步；本块补槽 0 与槽 2/3。随后 command-commissions-close 用 BACK 关屏'
             '（ESC 是备选），槽 2/3 要回到命令条上按')
    commissions_close = Step(
        'command-commissions-close', '菜单面 委托（命令条槽 0：关）', ('key', KEY_BACK),
        context='游戏内',
        note='关委托屏：BACK（keyevent 4）投 MOUSE_RIGHT 脉冲（宿主 OnBackInvokedCallback，'
             '8246b8f），与 item-box 的 control-cancel 同一右键路径；适配器实现若只吃 '
             'ESC(111，ESCAPE 位) 则改这一步的 action。判据：委托屏离帧、游戏帧与命令条'
             '回来（整帧，取 1%）——槽 2/3 的按压必须落在命令条上')
    network = Step(
        'command-network', '菜单面 网络（命令条槽 2：原生屏待 Open 落地）',
        ('tap', 2050, 448), context='游戏内',
        note='命令条槽 2 = 网络屏（原生屏态 6，适配器已实现：8 解锁字/5 服务标签/关闭盒+'
             '右键）。判据：网络屏整帧替换游戏帧（整屏，取 1%）。坐标：图标列设备 x 2050、'
             '槽 2 槽心 y 448（适配器几何 135+82*2 的 1.5 倍，与已实证的槽 1/4/5 同心列）')
    skills = Step(
        'command-skills', '菜单面 技能（命令条槽 3：原生屏待 Open 落地）',
        ('tap', 2050, 571), context='游戏内',
        note='命令条槽 3 = 技能页（原生屏态 7，适配器已实现：9 行静态表/图标/关闭盒+右键）。'
             '判据：技能页整帧替换游戏帧（整屏，取 1%）。坐标：图标列设备 x 2050、槽 3 '
             '槽心 y 571（适配器几何 135+82*3 的 1.5 倍）')
    network_close = Step(
        'command-network-close', '菜单面 网络（槽 2：关）', ('key', KEY_BACK),
        context='游戏内',
        note='网络屏关闭路径=关闭盒/任意右键（0x41a6f5 族同构）；BACK→MOUSE_RIGHT 脉冲关屏。'
             '2026-12-09 设备轮：未关屏时随后的技能槽按压被网络屏吞掉（change=0.0000），'
             '本步为技能槽清场')
    skills_close = Step(
        'command-skills-close', '菜单面 技能（槽 3：关）', ('key', KEY_BACK),
        context='游戏内',
        note='技能页关闭盒/右键双路径（0x41f5f0 族）；BACK 关屏使会话停在剧情屏')
    steps += [commissions, commissions_close, network, network_close, skills, skills_close]

    # 四面契约·菜单与模态浮层闭环（远端 df7afa5 口径的 harness 落地）：空白非穿透
    # 与占用槽覆盖确认。确认步把对话框留在屏上，供人工审图抓取。
    modal_occupied = Step(
        'modal-occupied-slot', '菜单面 占用槽 → 保存动作（SaveOverwrite 嵌套确认留证）',
        ('seq', [('tap', 1200, 650), ('tap', 1085, 908)]),
        min_delta=0.001, settle=2.0, plane='menu')
    modal_occupied.note = (
        '存窗由 save 步留在屏上；占用行点击（(1200,650)=逻辑 (640,433)，row3 行带内）'
        '出现动作条（保存 ACTION_X 563，y 570..640）；点保存动作 (1085,908) 置 '
        'DataDialog::SaveOverwrite（0x424060 分支）——after 截图即嵌套覆盖确认框，交人工审图')
    modal_confirm = Step(
        'modal-confirm-write', '菜单面 确认覆盖（内联确认写盘）',
        ('tap', 1560, 650), min_delta=0.001, settle=2.0, plane='menu')
    modal_confirm.note = (
        '对话框确认钮 (1560,650)=逻辑 (880,433)：CONFIRM_X 880、行 y±19 内，index 0 = '
        'confirm() 写盘（save_overwrite 分支）；after 为写后帧（写后窗仍开），与上一帧的'
        '确认框差异即证据')
    modal_blank = Step(
        'modal-blank-nonpassthrough', '菜单面 浮层空白非穿透（窗内空白按压不推进对白）',
        ('tap', 1200, 180),
        counters=True, counters_hold=True, story_hold=True,
        story_band=(250, 520, 1400, 1000), settle=2.0, plane='menu')
    modal_blank.note = (
        '窗开→窗开的前后对比：写后窗已留屏（前一帧即开窗帧），点窗内标题带的空白处 '
        '(1200,180)=逻辑 (640,120)，不落在槽位/动作/关闭钮上；剧情带前后差必须 <0.004'
        '（穿透=红）。窗的进离不在本步发生，带区只含窗与剧情同态帧')
    steps += [modal_occupied, modal_confirm, modal_blank]
    steps.append(audio_step())
    order = [
        'control-up', 'control-down', 'control-left', 'control-right',
        'enter', 'translate-title', 'first_line', 'translate-scene', 'control-enter',
        'story-briefing', 'story-prologue', 'story-tail', 'choice', 'story-rest',
        'item-box', 'translate-menu', 'control-escape', 'item-box-reopen', 'control-cancel',
        'command-commissions', 'command-commissions-close', 'command-network',
        'command-network-close', 'command-skills', 'command-skills-close',
        'save', 'modal-occupied-slot', 'modal-confirm-write', 'modal-blank-nonpassthrough',
        'load', 'config', 'return_title', 'page', 'skip',
        'quicksave', 'quickload', 'backlog', 'auto', 'transition', 'audio-playback',
    ]
    by = {step.sid: step for step in steps}
    steps = [by[sid] for sid in order]
    return steps


def aoi_menu_steps():
    """Aoi's menu session: the Office c-bar save/load round trip and the re-entry.

    The menu plane runs in a second session (``aoi_steps`` restarts the app after
    the control/translation/play session). The first session hands the scene to
    ``open01`` (1390 units, closing with the movie the adapter stops on), and the
    adapter only runs the Office poll once the script machine is halted
    (``adapter.rs:389-410``); the prologue script does not end on this path, so
    the c-bar keys cannot be reached there. ``choice`` takes the one exit the
    delivered path offers: the OP window's second option ``0x1a0`` is its
    ``0x06`` pair, ``_AgsTaskFreeChildAll`` returns the Office scene
    (``docs/native-api/aoi.md:774-780``) and the window leaves the frame. That
    pro00 OP scene -> Office segment switch is also the play plane's one
    crossing, so the press is tagged ``menu,play``.

    Geometry. The 640x480 canvas sits in the 2400x1080 frame at 2.25x centred
    (drawn content spans device x 480..1920, y 0..1080): device = canvas*2.25
    + (480, 0), reverse-checked by the existing title/OP taps; every tap below
    is in device pixels. The Office c bar is created by ``0x41f1ac``:
    ``ofc_c00`` 64x128 at (0,0), ``ofc_c02`` 81x62 at (0,128), ``ofc_c03``
    82x62 at (0,190) (``native.rs`` ``OfficeTask::start``; sizes
    ``docs/native-api/aoi.md`` §Office button bar). ``0x41fc80`` hit-tests the
    stacked extents with the ``0x1403`` trigger (``OfficeTask::poll``):
      c02 save key  canvas (40, 159) -> (570, 358)   (GameSave(1))
      c03 load key  canvas (41, 221) -> (572, 497)   (GameSave(0))
      c00 system    canvas (32,  64) -> (552, 144)   (SystemWnd)

    Save. ``GameSave(1)`` places ten 30x96 slot sprites at
    ``(0x142, 0x2a + i*0x2b)`` (``0x421f23``); slot 0 is canvas
    (322..352, 42..138), centre (337, 90) -> device (1238, 203). The key ids
    0x14/0x15/0x16 are not decoded, so the adapter model is
    select-then-confirm: the first press selects slot 0, the second confirms it
    (``SaveTask::tick``), writes the live ground block to
    ``dragon.sav/dragon00.dat`` and keeps the window open
    (``SaveTick::Saved`` -> ``WaitForInput``). The full-screen ``sav_c00`` swap
    is the step's visible change (generic 1%).

    Window return. Only ``_AgsKeyTrg & 0x1002`` (right button or Esc) closes
    the window (``SaveTask::tick``; ``SAVE_RETURN_MASK``), so ``window-return``
    presses the player template's Ctrl (key 113, host bit12 -> AGS bit12 = Esc)
    once as its own step: ``save`` opens the window and ``window-return`` closes
    it, open/close each exactly once.

    Load. ``ofc_c03`` opens ``GameSave(0)``; slot 0 is now occupied, the first
    press selects it and stages its block, the second press confirms; the load
    (``0x4228af``, ``apply_save_load``) copies the ``0x44450`` block back, frees
    the child tree, re-runs ``GameStart(0)`` and allocates a fresh Office
    (``vm.rs:1077-1130``), so the window disappears (full-screen swap again,
    generic 1%). The load is the last pressing step: with a loaded ground the
    Office second frame may open its own first line, and the path has no
    decoded exit from that window back to the c bar.

    Settings and return title. ``ofc_c00`` opens the Office-mode ``SystemWnd``
    (``OfficeHit::Key(SystemWnd)``, ``vm.rs:999-1010``); the window paints the
    640x480 ``sys_a00`` over the whole canvas (full-frame swap, 1%).
    ``sys_c01`` is the 「要返回标题画面吗？」 exit (``SystemExit::TitleExit``,
    ``native.rs:1622``). ``SystemWndTask::open`` stacks the three 222x135
    ``sys_c*`` surfaces from (0, 0) in creation order, so sys_c00 is y 0..135,
    sys_c01 y 135..270, sys_c02 y 270..405; centre of sys_c01 (111, 202.5) ->
    device (730, 456). One press is the confirmed question (the ``0x420630``
    yes/no box is collapsed to the button press), and ``SystemTick::ReturnTitle``
    (``vm.rs:965``) frees the office and re-enters the title chain
    (``Machine::return_to_title``, ``vm.rs:1132``): a full-frame title paint.

    Re-entry. ``menu-reentry`` is the old verified ``choice`` sequence: the
    title item ``tit_a01`` (560, 170) starts a new game (``GameStart(-1)``
    resets the ground block), then the OP window's ``不看`` row (1200, 891) ends
    pro00 and returns the Office, so the net frame is title -> Office
    (full-frame, 1%). The saved slot still lives on disk, so the load after the
    re-entry is the round trip's read half.

    The remaining menu items are this path's named limits: ``page`` needs an
    open LogWnd (the log window is opened and closed in the first session and no
    later verified tap reopens it), ``transition`` has no input trigger of its
    own (the title/office init's ``0xb`` effect is the title scroll tint ramp),
    and quicksave/quickload/auto/skip are the 03.19/03.20 source-level absences.
    """
    steps = [
        Step('menu-enter', '菜单面 重入（标题 tit_a01）', ('tap', 727, 688),
             min_delta=0.01, plane='menu', context='标题',
             note='第二趟标题的 tit_a01 左按：条目按 iph meta 绘制与绑定（submit_button_entry '
                  '返回 (m.x,m.y,width,height)，panel.bind 同一矩形），设备实测「重新开始」框中心 '
                  '(727,688)=画布 (110,306) 在命中带内且 0x1403 触发 → GameStart(-1) 重置 ground '
                  '块并开 pro00/Office；标题层撤除、Office 帧与 OP 窗进入画面（整帧换段，取通行 1%）'),
        Step('choice', '菜单面 选项（不看：回 Office）', ('tap', 1200, 891),
             min_delta=0.001, plane='menu,play', context='游戏内',
             note='OP 窗的「不看」选项行（canvas 320,396；MessageTask::hit_option 的模型行 '
                  'x 16..624、y 384..408）：0x1a0 的 0x06 对结束 pro00，'
                  '_AgsTaskFreeChildAll 回 Office 场景，OP 窗离帧（'
                  'fourplane-attempt4 实测 0.0023：前后帧核验=「要看这段OP吗？」询问窗整窗离帧、'
                  'Office 场景与 c-bar 保留；ambient 0.0000，静态估 0.003 偏高，取 0.001）。'
                  '游玩面的一次场景段切换：pro00 OP 场景 → Office 场景段'),
        Step('save', '菜单面 存（Office c02 → slot 0）',
             ('taps', [(1700, 943), (1555, 142), (1555, 142)]),
             min_delta=0.01, plane='menu', context='游戏内',
             note='ofc_c02 的 0x1403 命中（c-bar 精灵按 iph meta 落位：SAVE 椭圆设备实测中心 '
                  '(1700,943)）→ GameSave(1)；slot 0 行带 (0x142, 0x2a+i*0x2b) 步长 0x2b → '
                  '画布中心 (478,63)=设备 (1555,142)，首按选中、次按确认（SaveTask::tick 的 '
                  'select-then-confirm），写 dragon.sav/dragon00.dat 并保持窗口'
                  '（SaveTick::Saved -> WaitForInput）→ 满屏 sav_c00 换帧（取 1%）'),
        Step('window-return', '菜单面 关存窗（Ctrl = AGS Esc）', ('longkey', KEY_CTRL),
             min_delta=0.01, plane='menu', context='游戏内',
             note='SaveTask 只在 _AgsKeyTrg & 0x1002（右键/Esc）返回；CTRL 落 host bit12 → '
                  'AGS bit12 = Esc → 窗口精灵离帧、Office 帧回来（整帧，取 1%）。'
                  '长按形态让 down 跨帧（2026-12-08 实测零时长对同帧 down/up）'),
        Step('config', '菜单面 设置（Office c00 → SystemWnd）', ('tap', 1880, 1010),
             min_delta=0.01, plane='menu', context='游戏内',
             note='ofc_c00 的 0x1403 命中（SYS 圆形精灵设备实测中心 (1880,1010)）→ Office 模式的 '
                  'SystemWnd（vm.rs:999-1010）；sys_a00 满 640x480 画布（整帧，取 1%）'),
        Step('return_title', '菜单面 回标题（sys_c01）', ('tap', 860, 990),
             min_delta=0.01, plane='menu', context='游戏内',
             note='sys_c01「返回标题界面」按钮设备实测中心 (860,990)；Office 模式的 '
                  'SystemTick::ReturnTitle（vm.rs:965）→ Machine::return_to_title '
                  '（vm.rs:1132）重入标题链，整帧标题绘制'),
        Step('menu-reentry', '菜单面 重入（回标题后：tit_a01 + 不看）',
             ('seq', [('tap', 727, 688), ('tap', 1200, 891)]),
             min_delta=0.01, plane='menu', context='标题',
             note='回标题后的重入：tit_a01 (727,688) 起新局（GameStart(-1) 重置 ground），'
                  '0.8 s 后 OP 窗的「不看」行结束 pro00 → Office；净帧是标题 → Office '
                  '（整帧，取 1%）。存档仍在磁盘，随后的 load 是往返的读半'),
        Step('load-window', '菜单面 读窗（Office c03）', ('tap', 1645, 1020),
             min_delta=0.01, plane='menu', context='游戏内',
             note='ofc_c03 的 0x1403 命中（LOAD 椭圆设备实测中心 (1645,1020)）→ GameSave(0)；'
                  'slot 0 已占用，读窗开（sav 满屏帧，与存窗同形取 1%）——读窗开出且槽位列出，'
                  '是载入可交互的第一步证据'),
        Step('load', '菜单面 读（slot 0 选中+确认）',
             ('taps', [(1555, 142), (1555, 142)]),
             min_delta=0.01, plane='menu', context='游戏内',
             note='窗口已开：首按选中并 stage 文件块、次按确认 → 0x4228af（apply_save_load）'
                  '复制 0x44450 块、释放子任务树、重跑 GameStart(0) 并新建 Office'
                  '（vm.rs:1077-1130）→ 窗口离帧（对读窗帧整窗，取 1%）。载入恢复到与存档'
                  '同画面，故基线=读窗帧：fourplane-attempt5 三按合步净差 0.0000 恰是'
                  '「恢复到同帧」而非无效——合步判据无法区分两者，拆步后各按窗帧判'),
    ]
    page = Step('page', '翻页', None, plane='menu')
    page.absent = (
        '原游戏 LogWnd 的轮询只读单行滚动箭头 0x10/0x20（native.rs LogWnd::tick 的 AGS 键字），'
        '没有独立翻页键位；PAGE_UP/PAGE_DOWN 是适配器对 log_a03 的映射，且本路径日志窗的'
        '历史行数低于 LOG_VISIBLE_LINES=20（页步 clamp 在 0），原游戏不呈现独立翻页面')
    transition = Step('transition', '转场', None, plane='menu')
    transition.absent = (
        '原游戏没有独立转场界面：_AgsTerritoryChangeEffect(0xb,0xffff) 由标题/Office 的 init '
        '安装（0x409d92/0x41f1ac），渲染为标题滚动段的 tint ramp（Transition）；它没有输入'
        '触发点，随 return_title 重入的标题链呈现，不单列步骤')
    quicksave = Step('quicksave', '快存', None, plane='menu')
    quickload = Step('quickload', '快读', None, plane='menu')
    auto = Step('auto', '自动', None, plane='menu')
    skip = Step('skip', '跳过', None, plane='menu')
    steps += [quicksave, quickload, auto, skip, page, transition]
    for step in steps:
        if step.sid in ('quicksave', 'quickload'):
            step.absent = (
                '原生无快存/快读：0x421b10 分派点仅标题 +0x08 与 Office '
                'work+0x34/38；352 脚本无存读引用（03.19 矩阵）')
        elif step.sid == 'auto':
            step.absent = (
                '原生无自动模式：0x407dd0 消息轮询只读 ground 块与 '
                '_AgsKeyTrg/_AgsKeyCnt/_AgsKeyWheel，无帧时钟/自动字段；'
                'ground+7 是文本速度档（0x408816，帧模 1/2/5/8），352 脚本'
                '无自动 UI 串（03.20「No auto-advance mode exists」）')
        elif step.sid == 'skip':
            step.absent = (
                '原生无独立跳过状态：0x408484–0x4084aa 的跳过即按住 '
                'Ctrl(0x2000)/右键(0x2) 逐窗关闭，无倍率/计时器/界面；'
                '适配器把该掩码并入 MessageTask::confirmed，无状态机可观察'
                '（03.20 skip）')
    return steps


def aoi_steps():
    """Aoi's four-plane path: title keys, the OP window, one scene crossing, the c bar.

    Control plane, from the AGS bit table (``docs/native-api/aoi.md`` §Input bit
    table: bit0 LButton, bit1 RButton, bits4..7 UP/DOWN/LEFT/RIGHT, bit10 Enter,
    bit12 Esc, bit16.. F1...) and the host mapping (``MainActivity.keyMask``:
    ENTER=1, DPAD_LEFT/RIGHT=1<<2/1<<3, DPAD_UP/DOWN=1<<4/1<<5, CTRL=1<<12,
    ESCAPE=1<<19):

      up/down   — DPAD_UP/DOWN land host bits 4/5 = AGS bits4/5 = VK_UP/DOWN; the
                  title poll (``native.rs`` ``TitleTask::tick`` Poll branch)
                  hit-tests the pointer over the decoded panel extents and reads
                  the ``0x1403`` trigger mask (bits 0/1/10/12), so no direction
                  bit has a consumer and the bitmap title has no movable
                  highlight: pressed once as a named no-change gap.
      left/right— DPAD_LEFT/RIGHT land host bits2/3; the AGS table reads
                  directions only on bits4..7 and ``ags_button_bits`` moves only
                  MOUSE_LEFT (``vm.rs:3135-3137``), so the key never becomes an
                  AGS direction: named gap, pressed once.
      escape    — ESCAPE (111) lands host bit19 = AGS bit19 = F4, outside both
                  ``0x1403`` and ``0x1002``: pressed in-game with the OP window
                  open, no consumer, named gap. The AGS cancel is bit12 = Esc,
                  pressed by ``control-cancel``.
      enter     — ENTER lands host bit0 = VK_LBUTTON, inside the ``0x1403``
                  confirm mask. With the OP window open and the pointer off its
                  option rows (the backlog tap leaves it at canvas (596,324),
                  above the y 360..408 rows), the window closes with the default
                  index 0 (``0x402ff1`` clamps ``_AgsTaskCchildMsg``), which
                  resumes pro00 at 0x18e (看), and ``0x38`` opens
                  ``open.box/open01.txt``: open01's first MessageWnd is one
                  scene-segment switch (pro00 OP scene -> open01 scene). The
                  device has no scene log (logcat carries only
                  ``P2ATranslation``), so the step's criterion is the live
                  text-strip swap; min_delta 0.003 (the measured first-line draw
                  was 0.0051 over 0.0000 ambient).
      cancel    — CTRL lands host bit12 = AGS bit12 = Esc; the MessageWnd's
                  confirm reads ``cnt & 0x1002`` (the held mask,
                  ``native.rs:2310-2314``), so the press is the held form
                  ``('longkey', 113)``: open01's first window leaves the frame.

    Translation plane, from the 09.4 face map (``/tmp/p2a-l10n-faces-aoi.json``,
    ``PC2A_L10N_FACES``): the title and the Office/DATA art are bitmaps
    (``tit_a00.iph``, ``sav_*``/``sys_*``), so W5-L10N14 lets the title and menu
    faces stand on substitute records of the same OP screen — title
    ``aoi:pro00.txt#48`` (「要看这段ＯＰ吗？」), menu ``aoi:pro00.txt#47``
    (「不观看」) — while the scene face is the text record
    ``aoi:pro00.txt#46``. The delivery steps carry the same ``expect`` records
    (the suffix is the game's own text record), so each point is judged on its
    own record; with a table mounted a match plus ``missing_glyphs=0`` passes,
    and without one the point stays the named ``PC2A_L10N_FACES`` gap.

    Play plane: ``choice`` in the menu session is the one scene crossing, tagged
    ``menu,play`` — the OP window's 不看 row ends pro00 (0x1a0 -> its 0x06 pair)
    and returns the Office scene. The control plane's ENTER confirm is a visible
    assertion, not the play step: it opens open01, and the session restarts
    before that story continues. Why a second session: the first session ends in
    open01's MessageWnd, and the Office c-bar save/load the menu plane needs
    cannot be reached while a script window owns the frame (the adapter only
    polls the Office once the script machine is halted), so ``session-restart``
    (force-stop + am start) takes a second title; the save mount lives under
    ``files/`` and survives. 09.4's navigate waits 75 s for the title
    (``navigate`` in the face map), so the restart settle is 90 s.
    """
    title_key = (
        '标题菜单是位图面板（tit_a01..a05.iph 的 UiPanel 命中带），轮询段 '
        '0x40a1a9 只读指针 + 0x1403 触发掩码（native.rs TitleTask::tick 的 Poll '
        '分支），没有光标字或高亮行：方向键到得了 AGS 位表，但没有消费方')
    enter = Step('enter', '菜单面 进入（标题 tit_a01）', ('tap', 727, 688),
                 min_delta=0.01, plane='menu', context='标题',
                 note='标题条目 tit_a01 按 iph meta 绘制并绑定同一矩形（submit_button_entry / '
                      'panel.bind）：设备实测「重新开始」框中心 (727,688)=画布 (110,306) 的左按 '
                      '落在命中带内且 0x1403 触发 → GameStart 三帧链（begin_new_game → pro00 '
                      '→ Office）；标题层撤除、Office 640x480 帧与 pro00 的 OP 提示窗进入画面'
                      '（整帧换段，取通行 1%）')
    title_point = translation_step('translate-title', '标题后首屏', expect='#48')
    title_point.note = (
        '标题是位图（tit_a00.iph 天空 + tit_a01..a05.iph 菜单项），09.4 面表按 '
        'W5-L10N14 以 OP 提示窗首条正文行 aoi:pro00.txt#48 替代；本点按该记录的命中判定')
    scene_point = translation_step('translate-scene', '场景内文本', expect='#46')
    scene_point.note = (
        '场景内文本 = OP 窗的文本面记录 aoi:pro00.txt#46；本面是文本面，不是替代观测')
    menu_point = translation_step('translate-menu', '菜单文案', expect='#47')
    menu_point.note = (
        'Office c-bar/GameSave 是位图（ofc_c*/sav_* 无池串），09.4 面表按 W5-L10N14 以 '
        'OP 窗第二条选项行 aoi:pro00.txt#47（「不观看」）替代')
    backlog = Step('backlog', '菜单面 回溯（LogWnd 开）', ('tap', 1821, 729),
                   min_delta=0.0004, plane='menu', context='游戏内',
                   note='MessageWnd 的日志键命中带 canvas (552..640, 312..336) → device '
                        '(1821,729)；LogWnd 重发布会话历史行（native.rs LogWnd::open/'
                        'republish）；fourplane-attempt1 实测 0.0016（静态估 0.003 偏高）；'
                        'HYMT3 全表构建首屏只有 1 行历史时设备实测 change=0.0008'
                        '（ambient 0.0000，LogWnd 首行墨迹带），窄文本带取 0.0004 下限')
    backlog_close = Step('backlog-close', '菜单面 回溯（LogWnd 关）', ('longkey', KEY_CTRL),
                         min_delta=0.0004, plane='menu', context='游戏内',
                         note='LogWnd 的 0x1002 返回掩码（native.rs LogWnd::tick）← CTRL '
                              'host bit12 = AGS bit12 Esc；单行 LogWnd 离帧实测 0.0008'
                              '（ambient 0.0000），取 0.0004 下限；长按形态让 down 跨帧'
                              '（2026-12-08 实测零时长对同帧 down/up）')
    enter_key = control_step('enter', ('key', KEY_ENTER), context='游戏内', min_delta=0.003,
                             note='ENTER 落 host bit0 → AGS bit0 = VK_LBUTTON ⊂ 0x1403：确认 OP '
                                  '提示窗；指针停在日志键画布 (596,324)，高于选项行 y 360..408，'
                                  '0x402ff1 的默认索引 0 把 pro00 恢复到 0x18e（看），0x38 打开 '
                                  'open.box/open01.txt，首个 open01 MessageWnd 是可见变化'
                                  '（文本带换段）；play 面的一次跨段由第二趟会话的 choice 承担')
    cancel = control_step('cancel', ('longkey', KEY_CTRL), context='游戏内', min_delta=0.003,
                          note='CTRL 落 host bit12 → AGS bit12 = Esc；MessageWnd::confirmed 读 '
                               'cnt & 0x1002（按住掩码，native.rs:2310-2314）→ 关 open01 的'
                               '首窗。用 --longpress 让 down 跨帧（2026-12-08 实测零时长对'
                               '同帧 down/up）')
    restart = Step('session-restart', '菜单面 重启会话（第二趟标题）', ('restart',),
                   settle=90.0, min_delta=0.01,
                   note='本会话做控制面与翻译面（OP 窗确认进 open01）；存/读窗口要求 Office '
                        '轮询在跑（open01 的 script 未 halt，adapter.rs:389-410 不进 '
                        'office_step），故 force-stop + am start 取第二趟标题；存档挂载在 '
                        'files/ 下。09.4 面表的 navigate 以 75 s 等标题，取 90 s 余量')
    steps = [
        control_step('up', ('key', KEY_UP), min_delta=0.0005,
                     note=('Port-declared 标题键盘选择（PORT_TITLE_BACK = UP/LEFT 行）：'
                           'UP 移选一行，选框 > SELECT 随选中行移动（共享文本面，'
                           'TITLE_MARKER_VISUAL_ID；aoi_title_arrows_move_the_menu_'
                           'selection 与 aoi_title_selection_marker_follows_the_arrows 钉住）')),
        control_step('down', ('key', KEY_DOWN), min_delta=0.0005,
                     note='PORT_TITLE_FORWARD（DOWN/RIGHT 行）：DOWN 移选一行并重绘 > SELECT 选框（TITLE_MARKER_VISUAL_ID）'),
        control_step('left', ('key', KEY_LEFT), min_delta=0.0005,
                     note=('LEFT 落 AGS bit6（a58a286a 位表修正）；PORT_TITLE_BACK 含该行，'
                           '移选一行并重绘 > SELECT 选框（TITLE_MARKER_VISUAL_ID）')),
        control_step('right', ('key', KEY_RIGHT), min_delta=0.0005,
                     note='RIGHT 落 AGS bit7；PORT_TITLE_FORWARD 含该行，移选一行并重绘 > SELECT 选框（TITLE_MARKER_VISUAL_ID）'),
        enter,
        title_point,
        scene_point,
        menu_point,
        backlog,
        backlog_close,
        enter_key,
        cancel,
        restart,
    ]
    steps += aoi_menu_steps()

    # 四面契约·菜单与模态浮层闭环（远端 df7afa5 口径的 harness 落地）：空白非穿透
    # 与占用槽覆盖确认。确认步把对话框留在屏上，供人工审图抓取。
    modal_blank = Step(
        'modal-blank-nonpassthrough', '菜单面 浮层空白非穿透（窗内空白按压不推进对白）',
        ('seq', [('tap', 1700, 943), ('tap', 1200, 300), ('longkey', KEY_CTRL)]),
        counters=True, counters_hold=True, story_hold=True,
        story_band=(100, 700, 2300, 1050), settle=2.0, plane='menu')
    modal_blank.note = (
        '存档窗打开后点窗内空白区，底层剧情帧保持（穿透=红）；长按 CTRL 以 0x1002 返回掩码'
        '关上浮层。空白点取窗内上部 (1200,300)=画布 (320,133)，不落在槽位/按钮/页签上；'
        'c02 的 SAVE 精灵中心 (1700,943) 开窗')
    modal_window = Step(
        'modal-save-window', '菜单面 存窗打开（槽位缩略图=写后即时刷新证据）',
        ('tap', 1700, 943), min_delta=0.001, settle=2.0, plane='menu')
    modal_window.note = (
        '存窗打开后槽位应显示 save 步写入的缩略图/摘要（空槽当帧刷新的可审证据）；'
        'after 截图交审图，窗保持打开供下一步')
    modal_escape = Step(
        'control-escape', '控制面 ESC 关存窗（AGS Esc 行在位表内）', ('key', KEY_ESCAPE),
        min_delta=0.01, settle=2.0, plane='control', context='游戏内')
    modal_escape.note = (
        'ESC 落 host bit19 → AGS bit12 = Esc 行（a58a286a 的键表映射）；存窗只认 '
        '_AgsKeyTrg & 0x1002（含 bit12）：上一段留下的存窗被 ESC 关闭，窗口精灵离帧回 '
        'Office（aoi_escape_closes_the_save_window 钉住）')
    modal_occupied = Step(
        'modal-occupied-slot', '菜单面 占用槽直写（本引擎无覆盖对话框，留证）',
        ('seq', [('tap', 1700, 943), ('tap', 1555, 142), ('tap', 1555, 142)]),
        min_delta=0.01, settle=2.0, plane='menu')
    modal_occupied.note = (
        'c02 重开存窗，slot 0（已占用，save 步写入）首按选中、次按直写：SaveTask 的 '
        'select-then-confirm 没有覆盖对话框（引擎自身的表单语义，无嵌套确认面）；'
        'after=写后窗口帧，两帧交审图，行为类别（直覆）由审图确认')
    order = [step.sid for step in steps]
    at = order.index('window-return') + 1
    modal_dismiss = Step(
        'modal-dismiss-window', '菜单面 关存窗（写后离开浮层）', ('longkey', KEY_CTRL),
        min_delta=0.01, settle=2.0, plane='menu')
    modal_dismiss.note = (
        '写后窗口留在屏上（上一步止于开窗帧），长按 CTRL 以 0x1002 返回掩码关窗：窗口离帧回 '
        'Office，after=剧情帧')
    steps[at:at] = [modal_blank, modal_window, modal_escape, modal_occupied, modal_dismiss]
    return insert_before(steps, 'load', [audio_step()])


# ---- Bishop 重写存档夹具（设备轮前置；主机侧只读构造） -----------------------

# 夹具是适配器自己的 schema-1 SessionSnapshot，不是原生存档容器
# （`save.rs:158-167`、295-358）：`magic | schema | payload_len | FNV-1a | JSON`，
# 信封字段依次 8/4/4/4 字节。
BISHOP_SAVE_MAGIC = b'BSXSAVE1'
BISHOP_SAVE_SCHEMA = 1
BISHOP_SAVE_HEADER = 20
# 恢复把变量表与程序自己的描述符 6/7 表对齐（`vm.rs:922-928`，script.rs:88-103）。
BISHOP_VARIABLE_DESCRIPTOR = 6
# 参数寄存器数（`vm.rs:424` 的 SCRIPT_ARGUMENT_REGISTERS）。
BISHOP_ARGUMENT_REGISTERS = 4
# 标题「读取」列首个存在的槽（`save.rs:272-281`、400-411）。
BISHOP_SAVE_SLOT = 1
# 设备侧路径：state_dir = files/saves/<游戏目录名>（模板 MainActivity.java:436），
# 打包游戏解到 games/bundled（:191），DiskVfs 把 Save 挂载根在
# <state_dir>/<adapter>/<game>/save（vfs.rs:258-291），客户端 game 名是计划里
# 的固定值 local-installed（detect.rs:410-421）。
BISHOP_SAVE_PATH = ('files/saves/bundled/bishop/local-installed/save/'
                    f'bishop/rewrite/no{BISHOP_SAVE_SLOT:03}')


def bishop_fnv1a(payload):
    """FNV-1a 32 over the payload, the checksum `save::decode_session` verifies."""
    value = 0x811C9DC5
    for byte in payload:
        value ^= byte
        value = (value * 0x01000193) & 0xFFFFFFFF
    return value


def bishop_save_bytes(game):
    """One schema-1 rewritten save built from the game's own script container.

    The four machine facts come from the shipped `data/bsxx.dat`, read-only:

    - `pc` = the program's first `0x1d` site as a code-block offset
      (`script.rs:516-521`; retail pc 0x37b35 inside `L00_001_replay_begin`,
      `docs/native-api/bishop.md:577`, 595) — the same declared-text anchor
      `Machine::begin_declared_game_text` uses (`vm.rs:1180-1224`), so the tick
      after the load executes that `0x1d` and draws `#msg:0` (`vm.rs:1989-2046`);
    - `variables` = the descriptor 6/7 entry count (168 on the reference copy,
      `script.rs:88-103`), every cell unset — the restore requires the count to
      equal the freshly booted program's table (`vm.rs:922-928`);
    - `registers` = the four argument registers (`vm.rs:424`, 929-934);
    - `label`/`label_name` = null together, the one case the restore accepts
      without a label (`vm.rs:949-972`); `game_execution` must be true for a
      Game-scene save (`entry.rs:228-232`).

    A game tree without the container or without a `0x1d` site fails by name
    instead of shipping a guessed pc. Returns the envelope bytes and the facts
    the evidence line records.
    """
    script = Path(game) / 'data' / 'bsxx.dat'
    if not script.is_file():
        raise RuntimeError(f'Bishop 存档夹具需要 {script}（只读解析首个 0x1d 站点与变量表）')
    blob = script.read_bytes()
    sites = bishop_localization.message_site_offsets(blob)
    if not sites:
        raise RuntimeError('Bishop bsxx.dat 没有 0x1d 站点：存档夹具无 pc 可放')
    code_offset = struct.unpack_from('<I', blob, bishop_localization.CODE_OFFSET_FIELD)[0]
    index = bishop_localization.DESCRIPTOR_BASE + 8 * BISHOP_VARIABLE_DESCRIPTOR
    variables = struct.unpack_from('<I', blob, index + 4)[0] // 4
    pc = sites[0] - code_offset
    snapshot = {
        'schema': BISHOP_SAVE_SCHEMA,
        'saved_at_ms': 0,
        'scene': 'game',
        'title_cursor': 0,
        'machine': {
            'pc': pc,
            'label': None,
            'label_name': None,
            'variables': [None] * variables,
            'registers': [None] * BISHOP_ARGUMENT_REGISTERS,
            'engine': None,
            'return_stack': [],
            'condition': None,
            'game_execution': True,
            'text_started': True,
            'message': None,
            'message_wait': False,
        },
    }
    payload = json.dumps(snapshot, separators=(',', ':')).encode('utf-8')
    envelope = (BISHOP_SAVE_MAGIC
                + struct.pack('<III', BISHOP_SAVE_SCHEMA, len(payload), bishop_fnv1a(payload))
                + payload)
    return envelope, {'pc': pc, 'variables': variables}


def bishop_decode_save(blob):
    """`save::decode_session` 的校验面，逐条在主机侧复算（信封先于载荷）。

    载荷字段集按 serde 的 `deny_unknown_fields` 契约写死：缺一个字段就是本夹具
    不合法，不得交给设备再按具名诊断兜底。
    """
    if len(blob) < BISHOP_SAVE_HEADER:
        raise ValueError(f'Bishop 存档 {len(blob)} B，短于 {BISHOP_SAVE_HEADER} B 信封')
    if blob[:8] != BISHOP_SAVE_MAGIC:
        raise ValueError(f'Bishop 存档 magic {blob[:8]!r} 不是 {BISHOP_SAVE_MAGIC!r}')
    schema, length, checksum = struct.unpack_from('<III', blob, 8)
    if schema != BISHOP_SAVE_SCHEMA:
        raise ValueError(f'Bishop 存档 schema {schema} != {BISHOP_SAVE_SCHEMA}')
    payload = blob[BISHOP_SAVE_HEADER:]
    if length != len(payload):
        raise ValueError(f'Bishop 存档 payload 长度 {length} != {len(payload)}')
    if checksum != bishop_fnv1a(payload):
        raise ValueError(f'Bishop 存档校验和 0x{checksum:08x} != 0x{bishop_fnv1a(payload):08x}')
    snapshot = json.loads(payload.decode('utf-8'))
    if not isinstance(snapshot, dict) or snapshot.get('schema') != BISHOP_SAVE_SCHEMA:
        raise ValueError('Bishop 存档载荷不是 schema-1 快照')
    machine = snapshot.get('machine')
    if not isinstance(machine, dict):
        raise ValueError('Bishop 存档 machine 段缺失')
    fields = {'pc', 'label', 'label_name', 'variables', 'registers', 'engine',
              'return_stack', 'condition', 'game_execution', 'text_started',
              'message', 'message_wait'}
    missing = fields - set(machine)
    if missing:
        raise ValueError(f'Bishop 存档 machine 缺字段 {sorted(missing)}')
    return snapshot


def bishop_write_fixture(device, spec, evidence):
    """Write the rewritten save into the installed app's Save mount and verify it.

    `run-as` works because the delivery build is `assembleDebug` (debuggable). The
    bytes are read back through `sha256sum`, so a truncated base64 pipeline or a
    missing parent directory fails here by name instead of surfacing later as the
    title's named "no rewritten save" diagnostic.
    """
    payload, info = bishop_save_bytes(spec['game'])
    (evidence / 'bishop-rewrite-no001.bin').write_bytes(payload)
    package = spec['package']
    device.shell('run-as', package, 'mkdir', '-p', BISHOP_SAVE_PATH.rsplit('/', 1)[0],
                 check=False)
    encoded = base64.b64encode(payload).decode('ascii')
    device.shell(f'run-as {package} sh -c "echo {encoded} | base64 -d > {BISHOP_SAVE_PATH}"',
                 check=False)
    digest = hashlib.sha256(payload).hexdigest()
    listed = device.shell('run-as', package, 'sha256sum', BISHOP_SAVE_PATH, check=False).stdout
    if digest not in listed:
        raise RuntimeError(f'存档夹具写入 {BISHOP_SAVE_PATH} 后校验失败（期望 {digest}）：'
                           f'{listed.strip() or "sha256sum 无输出"}')
    return (f'{BISHOP_SAVE_PATH} {len(payload)}B sha256={digest} pc=0x{info["pc"]:x} '
            f'variables={info["variables"]}')


def bishop_check_rewrite_slot(slot):
    """Device check for a store-only step: read `bishop/rewrite/no###` back and decode it.

    The rewritten save writes the schema-1 envelope (`BSXSAVE1 | schema | len |
    FNV-1a | JSON`) without redrawing the frame; the device file is the verdict
    evidence. Returns (ok, detail) for the harness step `check` hook.
    """
    def check(device, evidence):
        rel = (f'files/saves/bundled/bishop/local-installed/save/'
               f'bishop/rewrite/no{slot:03}')
        result = subprocess.run(
            device.prefix + ['exec-out', 'run-as', device.package, 'cat', rel],
            capture_output=True, timeout=120)
        if result.returncode != 0 or not result.stdout:
            return False, (f'{rel} 不存在或读取失败（exit {result.returncode}，'
                           f'{result.stderr.decode("utf-8", "replace").strip()[-200:]}）')
        blob = result.stdout
        (evidence / f'bishop-rewrite-no{slot:03}.bin').write_bytes(blob)
        try:
            snapshot = bishop_decode_save(blob)
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as error:
            return False, f'{rel} 信封/载荷校验失败：{error}'
        machine = snapshot['machine']
        if snapshot.get('scene') != 'game' or not machine.get('game_execution'):
            return False, (f'{rel} 场景/执行策略不符：scene={snapshot.get("scene")} '
                           f'game_execution={machine.get("game_execution")}')
        return True, (f'{rel} {len(blob)}B 信封校验通过（schema={snapshot["schema"]} '
                      f'pc=0x{machine["pc"]:x} message_wait={machine["message_wait"]}）')
    return check


def bishop_steps():
    """Bishop: the rewritten title's four planes, the rewritten save and the scene crossing.

    The shipped tree is the rewrite (02.10g/h, 02.10.9, 02.10.10), so nothing here
    claims a retail title: the boot chain reaches the `0x37` entry-body handoff and
    `Scene::Title` (`entry.rs:111-124`), `TitleMenu` draws `title_base.bsg` plus the
    six captions through the shared `TextRun` surface (`title_scene.rs:121-158`,
    453-511), 开始 enters `Game` at `prologue` (`entry.rs:149-160`), 读取 lists and
    loads the first rewritten save (`title_scene.rs:300-328`, `adapter.rs:188-204`),
    and a stop in `Game` becomes a visible `Blocked` diagnostic (`adapter.rs:307-323`).
    Every step is a key, never a tap: pointer hit-testing is not established
    (`title_scene.rs:23-25`), so no coordinate may be invented.

    Control plane — the title menu consumes exactly `buttons::{UP, DOWN, ENTER,
    ESCAPE}` (`title_scene.rs:27-31`, 242-290), and the host template maps
    DPAD_UP/DOWN, ENTER and ESCAPE to those bits (`skills/pc2android/templates/
    crysirror-host/app/src/main/java/org/crysirror/player/MainActivity.java:504`):

      up      — cursor 0 → 5 (cyclic, `title_scene.rs:257-259`). Asserted: the
                highlight colour and the `▶ ` prefix move between two 320x40 canvas
                rows drawn at 32 px. Static size: two rows' glyph ink plus the one
                marker move ≈ 3.8k canvas px × 1.98 (the 1.40625 canvas→2400x1080
                scale squared) ≈ 7.5k of 2.592M device px ≈ 0.0029. The device round measured
                **0.0012** (fourplane-attempt1b), so the step takes a 0.001 floor
                over the 0.0000 ambient; the static estimate was high by ~2.4x.
      down    — cursor 5 → 0, the same row move and the same floor.
      left/right — no row in the title key set → named no-change gaps, pressed once.
      cancel  — the menu's cancel is ESCAPE itself (`title_scene.rs:283-287`);
                CTRL reaches the InputFrame (host bit12) but has no title row, so
                this is a named no-change gap pressed once instead of repeating ESCAPE.
      escape  — ESCAPE resets the cursor, clears the diagnostic and drops a listed
                slot (`title_scene.rs:283-287`). Asserted on the frame `load-list`
                leaves behind (cursor 1, the listed-slot diagnostic drawn): the net
                change is that line leaving plus the highlight back on 开始.
      enter   — 开始 confirmed: `start_game` enters `prologue` and the title layers
                are removed (`entry.rs:149-160`, `title_scene.rs:332-354`). The
                press completes the 开始 item, so it carries `control,menu`; the
                first Game tick then draws L07_001's first line.

    Menu plane — 读取 is the one implemented item besides 开始 (`title_scene.rs:
    121-158`): the first confirm lists the first rewritten slot and draws its
    diagnostic (`title_scene.rs:300-328`), the second loads it through boot.lua's
    own `RestoreCommonData` helper (`adapter.rs:188-204`), removes the title
    layers and hands the scene to `Game` (`entry.rs:212-255`); the restored
    machine's next tick executes the `0x1d` at the saved pc (`vm.rs:1989-2046`).
    `load-list` is the listing that gives `control-escape` a diagnostic to clear;
    `load` is the completed item (title frame → Game frame). Both are key-only.

    The fixture. The title has no save item and the Game scene has no save caller
    (`adapter.rs:158-180` is the script binding; only 读取 reaches the store), so
    the harness writes one schema-1 `SessionSnapshot` itself (`save.rs:158-167`,
    295-358) into the client Save mount with `run-as`, built from the game's own
    `data/bsxx.dat` (see `bishop_save_bytes`). That reuses the declared-text anchor
    the engine itself starts from, and the one the 09.4 device run proved: four
    ENTERs from the title displayed `#msg:0/1/2` (run2b, 2026-12-08, matched=3
    missed=7 missing_glyphs=0). Corrupt-fixture behaviour is the crate's own
    anchors (`bishop_rewritten_save_corrupt_is_refused_by_name`), not a device
    step: a corrupt slot only draws a named title diagnostic.

    Play plane — 开始 runs `prologue` under the Game-scene execution policy
    (`entry.rs:149-160`, `vm.rs:1152-1168`): the retail flow crosses `main` →
    `morning` → `L07_001`'s seven pool lines (36939–36945) → `L02_000`'s first line
    (pool 8808) — one scene crossing, the read-only census gate's own record
    (`tests/vm.rs:6101-6253`; `docs/validation/bishop.md:140-165`). The tick after
    开始 draws L07_001's first line and waits; six confirms advance lines 2–7 and the
    seventh crosses into L02_000, so the play step is one `seq` of seven ENTERs
    (one press per line, `TAP_GAP` apart) bracketed as one visible change of one
    text line (the 896x140 band at 28 px: ≈0.005–0.009 when the whole line changes,
    hence the 0.003 floor). The device has no per-line outlet — logcat carries only
    the `P2ATranslation` tag and the mounted table fills three keys, the canvas is a
    SurfaceView with no accessibility nodes and the engine writes no logcat — so the
    crossing's identity is pinned by the crate gate and this step asserts the live
    line change (the same shape as Pasture's `page`).

    Why a second title. 开始 and 读取 are both title items and both leave `Title`,
    and the scene manager has no return-to-title route (`entry.rs:78-87`), so one
    session cannot carry control+play and the save face. `session-restart` is one
    `am force-stop` + `am start`; the Save mount lives under `files/`, so the
    fixture survives. 09.4 run2b measured 102 s end to end with 48 s of fixed
    navigation sleeps (`boot+navigate+assert=102s`), so boot+assert is ≈54 s — the
    settle takes 120 s and the device round trims it to the measured value.

    Translation plane — the captions are the adapter's own string table and the
    `bsxx.dat` pool has zero exact matches for them (`title_scene.rs:18-22`), so
    标题 and 菜单文案 cannot carry an l10n key. 09.4's W5-L10N14 gap rule lets each
    stand on a substitute record from the same screen: 标题 → `#msg:1`, 菜单文案 →
    `#msg:2`, 场景内文本 → `#msg:0` (the bishop face map of 09.4 run2b, matched=3).
    Each point names its own record, so a miss lands on its own face and the gap
    face never drops a third of the gate (`skills/pc2android/README.md:69-71`).

    The remaining menu items are the rewrite's declared limits, not undrawn
    surfaces (`menu_steps`' contract): 设置/博物馆/开场/退出 are `ItemStatus::Disabled`
    and answer with a visible named diagnostic (`title_scene.rs:126-157`, 273-281);
    every step below names why its surface is unreachable on this path.
    """

    def absent_step(sid, label, reason, plane='menu'):
        step = Step(sid, label, None, plane=plane)
        step.absent = reason
        return step

    enter = control_step('enter', ('key', KEY_ENTER), min_delta=0.01,
                         note='开始确认：start_game 进 prologue（entry.rs:149-160），标题层移除'
                              '（title_scene.rs:332-354）；首个 Game tick 画出 L07_001 首行。'
                              '标题→Game 是整帧替换（背景层离帧），取通行 1%')
    enter.plane = 'control,menu'
    play = Step(
        'play-scene', '游玩面 跨场景（L07_001 → L02_000）',
        ('seq', [('key', KEY_ENTER)] * 7), min_delta=0.0015,
        note='开始 的下一 tick 画 L07_001 池 36939；六次确认推进到 36945，第七次跨入 '
             'L02_000 池 8808（crate 只读门控 tests/vm.rs:6101-6253、'
             'docs/validation/bishop.md:158-165）→ 一次场景切换。设备无逐行出口（logcat 只有 '
             'P2ATranslation 且本次表只填三键；画面是 SurfaceView 无无障碍节点；引擎不写 '
             'logcat）→ 本步断言一行的可见变化；**attempt1c 实测 0.0023**（静态估 '
             '0.005–0.009 偏高），取 0.0015 下限；跨段身份由 crate 门控钉住')
    play.plane = 'play'
    load = Step(
        'load', '菜单面 读取（载入 no001）',
        ('seq', [('key', KEY_UP), ('key', KEY_ENTER), ('key', KEY_ENTER)]),
        min_delta=0.01,
        note='关闭设置后标题 cursor=2；UP 到 读取（1）→ 首确认列首个槽（save.rs:400-411，'
             '诊断行）→ 次确认经 boot.lua 的 RestoreCommonData 载入 no001（adapter.rs:332）'
             '→ 标题层撤除、scene=Game，下一 tick 在恢复的 pc 执行 0x1d → msg:0'
             '（vm.rs:1989-2046）。夹具由 harness 用 run-as 写入（bishop_save_bytes）；'
             '标题→Game 整帧替换，取通行 1%')
    advance_one = Step('advance-msg-1', '读档后消息推进（msg:0 → msg:1）',
                       ('key', KEY_ENTER), min_delta=0.001,
                       note='确认推进一行：message_wait 分支消费确认键（vm.rs:1356-1363），'
                            '下一个 0x1d 画出 msg:1（vm.rs:1989-2046）；HYMT3 挂表行的行级'
                            '设备实测 change=0.0014（threshold 取 0.001 下限，ambient 0.0000）')
    advance_two = Step('advance-msg-2', '读档后消息推进（msg:1 → msg:2）',
                       ('key', KEY_ENTER), min_delta=0.001,
                       note='同上：msg:1 → msg:2 的可见变化；行级阈值同 advance-msg-1（0.001）')
    advance_line = Step(
        'advance-line', '游玩面 继续推进（L02_000 第 2 行）',
        ('key', KEY_ENTER), min_delta=0.0015,
        note='L02_000 共 8 行 / 421 注（docs/validation/bishop.md:165、tests/vm.rs:7835）；'
             '再确认一次画第 2 行，历史行数到 9 → 随后 TAB 的 backlog 可见 8 行页、'
             'PAGE_UP 翻页有第二页可翻（BACKLOG_PAGE_LINES=8，vm.rs:797）')
    backlog = Step(
        'backlog', '菜单面 回溯（TAB 开）', ('key', 61), min_delta=0.001,
        note='vm.rs Machine::tick_ui：TAB（host bit6 ← 模板 keyMask 的 TAB=61）在 history '
             '非空时 open_backlog 画 BACKLOG_VISUAL_ID 文本页（最新 8 行 + header）；'
             'history=9 行 → 页显示第 2..9 行')
    page = Step(
        'page', '菜单面 翻页（PAGE_UP 回溯上一页）', ('key', 92), min_delta=0.001,
        note='tick_ui 的 backlog 分支：PAGE_UP（host bit23 ← 模板 keyMask 的 PAGE_UP=92）把 '
             'backlog_scroll + BACKLOG_PAGE_LINES(8) 限在 len-1=8 → 重发布第 1..2 行'
             '（vm.rs:2216-2225）→ 页内容整体更换')
    backlog_close = Step(
        'backlog-close', '菜单面 回溯（ESC 关）', ('key', KEY_ESCAPE), min_delta=0.001,
        note='tick_ui：backlog 打开时 ESC 走 close_backlog（RemoveVisual BACKLOG_VISUAL_ID），'
             '游戏帧回来')
    save = Step(
        'save', '菜单面 存（游戏内 SHIFT 写 slot 0）', ('key', 59), min_delta=0.01,
        check=bishop_check_rewrite_slot(0), context='游戏内',
        note='adapter.rs tick_game：IN_GAME_SAVE_KEY|SHIFT（host bit11 ← 模板 keyMask 的 '
             'SHIFT_LEFT=59）调 save_session(slot 0) → call_save_helper(StoreCommon) → '
             'write_session 写 bishop/rewrite/no000（schema-1 信封 + FNV-1a）；无重绘，'
             '判据为设备侧回读 no000 并复算信封（check）')
    skip = Step(
        'skip', '菜单面 跳过（CTRL 开）', ('key', KEY_CTRL), min_delta=0.001,
        note='tick_ui：CTRL 置 skip=!skip 并 draw_status（AUTO_STATUS_VISUAL_ID 状态行）；'
             'message_wait 分支对 automatic 消费等待行（vm.rs:2116-2127）→ 状态行出现且'
             '下一行上屏（随后逐帧续推，下步读档恢复存点）')
    in_game_load = Step(
        'in-game-load', '菜单面 读（游戏内 PAGE_DOWN 读 slot 0）', ('key', 93),
        min_delta=0.0015,
        note='adapter.rs tick_game：!backlog_open 时 PAGE_DOWN（host bit24 ← 模板 keyMask 的 '
             'PAGE_DOWN=93）调 load_session(0) → 读 bishop/rewrite/no000 信封并把机器恢复到'
             '存点（L02_000 第 2 行）→ 画面回存点')
    return_title = Step(
        'return_title', '菜单面 回标题（BACK = MOUSE_RIGHT）', ('key', KEY_BACK),
        min_delta=0.01,
        note='adapter.rs tick_game：IN_GAME_MENU_KEY = MOUSE_RIGHT（BACK 的宿主脉冲）→ '
             'BishopVm::return_to_title（SceneManager::return_to_title + clear_game_visuals'
             ' + stop_all_audio，adapter.rs:415-430）→ 标题帧（整帧）')
    config = Step(
        'config', '菜单面 设置（标题 设置 → ConfigOverlay）',
        ('seq', [('key', KEY_DOWN), ('key', KEY_DOWN), ('key', KEY_ENTER)]),
        min_delta=0.01, context='标题',
        note='标题菜单 cursor 0→1→2（DOWN x2）到 设置（title_scene.rs MENU[2]）→ ENTER '
             'ConfigOverlay::open+draw（设置页 header/rows/提示，CONFIG_VISUAL_BASE）'
             '→ 覆盖层入帧（整帧变化）')
    config_close = Step(
        'config-close', '菜单面 关设置（ESC 提交并关闭）', ('key', KEY_ESCAPE),
        min_delta=0.01, context='标题',
        note='ConfigOverlay::tick：ESC 调 close（写 bishop/config/settings.json）并返回 true '
             '→ TitleMenu 清除 overlay（title_scene.rs:420-431）→ 标题帧回来（cursor 2）')
    steps = [
        control_step('up', ('key', KEY_UP), min_delta=0.001,
                     note='光标 0→5（环形）：高亮与 ▶ 标记换行（title_scene.rs:257-259）。'
                          '设备实测 0.0012，取 0.001 下限（ambient 0.0000）'),
        control_step('cancel', ('key', KEY_CTRL), min_delta=0.001,
                     note='CTRL 取消（title_scene.rs:481-487：与 ESCAPE 同分支——光标复位 0、'
                          '清诊断、丢所列槽）；光标 5→0 的移动是可见变化（0.001 下限）'),
        control_step('down', ('key', KEY_DOWN), min_delta=0.001,
                     note='光标 0→1：同一行移动（title_scene.rs:257-262），阈值同 up'),
        control_step('right', ('key', KEY_RIGHT), min_delta=0.001,
                     note='RIGHT 与 DOWN 同分支（next）：光标 1→2 移选一行（title_scene.rs:'
                          '257-262），阈值同 up'),
        control_step('left', ('key', KEY_LEFT), min_delta=0.001,
                     note='LEFT 与 UP 同分支（previous）：光标 2→1 移选一行（title_scene.rs:'
                          '257-262），阈值同 up'),
        Step('load-list', '菜单面 读取（列首个槽）',
             ('key', KEY_ENTER), min_delta=0.0015,
             note='cursor=1 的 读取 首确认列首个槽：first_session_slot 扫 no000..no026'
                  '（save.rs:400-411），本跑预置 no001 → 诊断行列出槽位（title_scene.rs:'
                  '300-328）→ 诊断行入帧即变化'),
        control_step('escape', ('key', KEY_ESCAPE), min_delta=0.003,
                     note='取消：光标 1→0、诊断行清除、所列槽丢弃（title_scene.rs:283-287）；'
                          '观测帧是 load-list 留下的列表态，净变化 = 诊断行离帧 + 高亮回开始'),
        enter,
        play,
        advance_line,
        backlog,
        page,
        backlog_close,
        save,
        skip,
        in_game_load,
        return_title,
        config,
        config_close,
        load,
        translation_step('translate-scene', '场景内文本', expect='#msg:0'),
        advance_one,
        translation_step('translate-title', '标题', expect='#msg:1'),
        advance_two,
        translation_step('translate-menu', '菜单文案', expect='#msg:2'),
        Step('quicksave', '快存', None),
        Step('quickload', '快读', None),
        absent_step('auto', '自动',
                    'Android 宿主模板 MainActivity.keyMask 的 12 键表（ENTER/SPACE/DPAD*/TAB/'
                    'PAGE_UP/PAGE_DOWN/SHIFT/CTRL/ESCAPE）没有 KEY_A 位；重写层 auto 只认 '
                    'buttons::KEY_A（vm.rs tick_ui:2198），设备输入面不可投递 → 本台输入面'
                    '不呈现自动开关；引擎实现由 cargo 锚 bishop_text_ui_consumes_backlog_'
                    'auto_and_skip（tests/playable_loop_bishop.py）钉住'),
        absent_step('choice', '选项',
                    '原游戏全程序 86 个 0x33 select 站点全在 43 个 *_select 剧情体'
                    '（bishop_bsxx_title_menu_is_not_script_provided 实测，tests/vm.rs:'
                    '4672-4684）；title 体 6 条指令 [0x38,0x12x4,0x37] 无 select；本交付'
                    '路径（title → L07_001 → L02_000 开场与 fixture 首 0x1d 站点）未进入'
                    '任何 *_select 剧情体 → 本路径不呈现选项界面'),
        absent_step('transition', '转场',
                    '重写 Game 流程不排演任何解码转场：0x28 掩码指令（mask_move/'
                    'mask_morning）与 0x26 留作记录 no-op，流程在 0x37 自定义地图交接前'
                    '没有转场面（adapter.rs PLAYABLE_GAPS transition=Absent）'),
        absent_step('modal-overlay', 'modal-overlay',
                    '重写存档是即时 schema-1 存储（Shift/F5 存、PageDown/F9 读，无原生存档'
                    '对话框，SATD-bishop-save-body）：没有存档确认浮层；标题 ConfigOverlay/'
                    'MuseumView 在菜单面自持模态输入（adapter.rs PLAYABLE_GAPS '
                    'modal-overlay=Absent）'),
    ]
    for step in steps:
        if step.sid == 'quicksave':
            step.absent = ('无快存：重写存档只经游戏内 SHIFT/F5 slot 0 与标题 读取'
                           '（adapter.rs:188-204、332），没有独立快存键位或槽位；原生 '
                           'OutputData 契约未回收（SATD-bishop-save-body）')
        elif step.sid == 'quickload':
            step.absent = ('无快读：读档只有标题 读取（首确认列首个槽、次确认载入）与游戏内 '
                           'PAGE_DOWN/F9 读 slot 0（adapter.rs:400-404）；没有独立快读入口')
    steps.append(audio_step())
    return steps


def artemis_check_quicksave_slot(slot=64):
    """Device check for Artemis' direct quicksave (`conf.dlg_qsave=1` skips the modal).

    Retail's `config_default` sets `conf.dlg_qsave = 1`
    (`system/ui/config.lua:820`, config_dialogreset `no or 1`), so
    `dialog("qsave")` short-circuits (`system/ui/dialog.lua:38-42`: dlg==1
    returns 1 without drawing the modal) and `dialog_exit("qsave")` runs
    `sv.quicksave()` synchronously: `system/save.asb` saves `save_0064.dat`
    (qsavehead 63 + quick 1) with `scr`/`log`/`btn` records in a BOWS
    container. No modal and no frame change exist on this path, so the client
    Save mount file is the verdict evidence. Returns (ok, detail) for the
    harness step `check` hook.
    """
    rel = (f'files/saves/bundled/artemis/local-installed/save/savedata/'
           f'save_{slot:04d}.dat')

    def check(device, evidence):
        result = subprocess.run(
            device.prefix + ['exec-out', 'run-as', device.package, 'cat', rel],
            capture_output=True, timeout=120)
        if result.returncode != 0 or not result.stdout:
            return False, (f'{rel} 不存在或读取失败（exit {result.returncode}，'
                           f'{result.stderr.decode("utf-8", "replace").strip()[-200:]}）')
        blob = result.stdout
        if len(blob) < 12 or blob[:4] != b'BOWS':
            return False, f'{rel} 不是 BOWS 槽容器（头 4 字节 {blob[:4]!r}）'
        version, size = struct.unpack_from('<II', blob, 4)
        try:
            import zlib
            payload = zlib.decompress(blob[12:])
        except Exception as error:  # zlib.error
            return False, f'{rel} zlib 负载无法解压：{error}'
        if len(payload) != size:
            return False, f'{rel} 负载长度 {len(payload)} 与头部 {size} 不符'
        try:
            count = struct.unpack_from('<I', payload, 0)[0]
            at = 4
            names = {}
            for _ in range(count):
                nlen = struct.unpack_from('<I', payload, at)[0]
                at += 4
                name = payload[at:at + nlen].decode('utf-8')
                at += nlen
                vlen = struct.unpack_from('<I', payload, at)[0]
                at += 4
                names[name] = payload[at:at + vlen]
                at += vlen
        except (struct.error, UnicodeDecodeError) as error:
            return False, f'{rel} 记录段解析失败：{error}'
        missing = [name for name in ('scr', 'log', 'btn') if not names.get(name)]
        if missing:
            return False, (f'{rel} 缺少非空记录 {missing}（sv.save 未在 onSave 里持久化'
                           '场景表）')
        return True, (f'{rel} {len(blob)}B BOWS v{version} 记录 {count} 条'
                      f'（scr={len(names["scr"])}B log={len(names["log"])}B '
                      f'btn={len(names["btn"])}B；conf.dlg_qsave=1 无模态、画面不变）')
    return check


def artemis_steps():
    """Artemis: the clickable title's four planes, the click2 chain and its bg17a cut.

    The engine reaches a drawn title (bitmap panel + script text) and the title
    answers the pointer: the crate probe drives the whole five-segment pump on
    retail data (`docs/validation/artemis-title-interaction.md` §14.4) — hover
    (`rollover` -> `btn_over` sets `btn.cursor`/`btn.group`, button.lua:225-227),
    press -> `lyevent click` -> `btn_click` -> `title_click` -> `title_start(1)`
    -> `jump game_start` — and `game_start`'s `reset2` reads `init.start_script`
    (`00_pro`, csv_android.tbl:20; title.lua:313-355), whose `@` click loop
    draws one story line per press (§17.5: twelve presses, 63 TextRuns, 86
    sprite uploads). The device carries no scene log (logcat only has
    `P2ATranslation`), so every criterion below is a live frame change plus a
    record naming the script item it draws.

    Control plane. The host template maps ENTER(66)/DPAD(19-22)/ESCAPE(111) to
    the shared `ENTER`/`LEFT`/`RIGHT`/`UP`/`DOWN`/`ESCAPE` bits and BACK(4) to
    one `MOUSE_RIGHT` pulse (`MainActivity.keyMask`/`pulseBack`, template
    lines 504-523/583); `host_map::KEY_BINDINGS` binds the same bits to
    VK_RETURN(13)/VK_LEFT..DOWN(37-40)/VK_ESCAPE(27)/VK_RBUTTON(2). The keys
    reach the engine; what consumes them is the title's own key table
    (`csv.advkey.def`, csv_android.tbl:228-278) and the title Lua:

      up/down/left/right — named no-change gaps, pressed once on the title. The
                  title buttons are pointer panels (`csvbtn3` draws `file=`
                  sprites and hits their `clip` extents, button.lua:63-106);
                  the ui branch of `setonpush_calllua` acts only through
                  `btn.group & btn.cursor & scr.btnfunc[...]` (a pointer hover
                  fills them, keyconfig.lua:161/442-450) or a registered
                  `btn[name].key[...]` row, and `ui_title`'s only key row is
                  `exit/EXIT` (csv_android.tbl:597) while `title_cursor`'s body
                  is commented out (title.lua:115-116): no direction bit has a
                  consumer on this screen. In-game the same keys do have rows
                  (`37=QSAVE`, `38=SBACK`, `39=QLOAD`, `40=CLICK`), but QSAVE/
                  QLOAD jump to `ui.asb`'s `qsave`/`qload` labels and the
                  container's label table holds neither (asb_dump: title*,
                  game_start, msgoff, sceneback, go_exit, go_title...), so
                  pressing them in-game would be a named jump failure, not an
                  assertion. Pressed on the title: gaps, never counted passed.
      enter       — asserted in-game, not on the title: the title's ui branch
                  resolves ENTER to `CLICK`, but the click handler needs the
                  pointer-set `btn.cursor` (keyconfig.lua:161), so the verified
                  start is the `enter` tap below. In the click2 chain the `@`
                  wait (handler 0x15c320) only holds while `buttons_pressed ==
                  0` (vm.rs:2408-2417): one press completes it and the main
                  loop draws the next 00_pro line. The press carries
                  `control,menu`: it advances the first line the menu face
                  (below) names.
      escape      — asserted in-game: ESC(27)'s adv row is `MWOFF`
                  (csv_android.tbl:232) -> `adv_msgoff` -> `jump ui.asb
                  label=msgoff` (adv.lua:191), and that label is `syshide`
                  (message layer 1.80 off, keyconfig.lua:501-530) -> `exkey
                  btn=MWCLICK` -> `sysshow` -> return (ui.asb 139-143): the
                  press hides the message window and waits for the MWCLICK
                  press `control-cancel` delivers.
      cancel      — asserted in-game: BACK is one `MOUSE_RIGHT` pulse
                  (template pulseBack), i.e. VK_RBUTTON(2), whose adv row is
                  the same `MWOFF` (csv_android.tbl:270) and which is in
                  `MWCLICK` (csv_android.tbl:302) — the dismiss press `exkey`
                  waits for, so `sysshow` puts the window back. The two steps
                  are one hide/show pair on the window the play step leaves
                  visible. On the title both keys are `ui=EXIT` ->
                  `title_exitcheck` -> `adv_exit` -> `jump ui.asb label=exit`
                  (title.lua:175-182, adv.lua:189), and the container has no
                  `exit` label — a named jump failure, so both presses are
                  in-game only.

    Menu plane. The engine has no menu screen of its own (the title buttons are
    the menu): `enter` taps the one item this path completes, 开始. `ui_title`
    rows carry `file=`, `clip` and `x/y/w/h` only (csv_android.tbl:582-598) and
    the `.ast` pool holds no UI string, so the title and menu faces stand on
    substitute records of the same screen per W5-L10N14 (the 09.4 face map
    `/tmp/p2a-l10n-faces-artemis.json`): title -> `script/00_pro.ast#974:1`,
    menu -> `#977:1`, the second and third 00_pro body lines the two presses
    below draw; the scene face is the first line `#971:1`. Each point names its
    own record, so a miss lands on its own face and the gap face never drops a
    third of the gate.

    Play plane. `play-scene` crosses the clicked-in story's first scene cut:
    00_pro's 251-item `ast` table pairs each stage-direction block with one
    `text` record, and item 15 — after the station's fourteen lines — is
    `{"msgoff"} x2 + {"fg" mode=-1} + {"bg" file="bg17a"}`: the station (bg18a,
    bgm_03) cuts to bg17a with the message window taken off
    and re-shown for the line that follows. The engine model carries no
    per-segment diagnostic (diagnostics() reports labels/frame/layers/
    image_misses only) and 00_pro carries no `scenestart`/`sceneend` marker, so
    the crossing's identity is the ast item and its live criterion is the
    background swap (1% floor: a bg change repaints the frame). Item 1 is on
    screen after `enter`, item 2 after `control-enter`, item 3 after
    `advance-line`, so item 15 is twelve more presses in one `seq`. The crate
    probe pressed twelve times on retail data with every stop
    `click2:141..391:input` (§17.5), so the depth is two presses past the
    measured point; a contract failure inside the seq surfaces as the named
    stop text the judge already reads.

    Menu plane. `config`/`config-close` open and close the title's conf screen
    through `csvbtn3` pointer hits; `config-messkip` sets `conf.messkip=1` on
    page 2 (the `adv.lua:237` skip gate); `enter` taps `bt_start`; the body
    keys and tool-bar taps below drive the click2 chain, the direct quicksave
    (LEFT; retail's `config_dialogreset` sets `conf.dlg_qsave=1`, so
    `dialog("qsave")` returns 1 without a modal and `sv.quicksave()` writes
    `save_0064.dat` — no frame change, verified on the client Save mount — and
    the quickload dialog (RIGHT; `conf.dlg_qload=0`), the TAB/SHIFT
    save/load screens and slot 1 (`conf.dlg_save=1` skips the save
    confirmation, `conf.dlg_load=0` shows the load dialog), PAGE_UP backlog,
    the message-window menu's auto/skip (the first `bt_menu` tap after auto is
    consumed by `stopbyclick`), and the save screen's `bt_title` return.
    `return_title` resets the boot script, so `reenter`
    taps `bt_start` again and presses ENTER three times (the first press lands
    inside `game_start`'s `wait time=1000`) to reach 00_pro block 3-4 with
    `log.stack >= 2` before the last actionable step. `control-up` (SBACK
    sceneback) is that last actionable step: retail's `sceneback.lua:162`
    preview tween completes at once (csv has no `sceneback_time`), its
    `sback_delay` -> `quickjump(no,"sback")` (`quickjump.lua:218,254-260,283`)
    rewrites `btn.name="adv"` and truncates `log.stack` while `flg.ui={}`
    stays on the UI key-capture branch (`keyconfig.lua:264-290`), so ESC and
    the `bt_exit` screen button both miss `btn["adv"].key` and
    `sback_view(true)` reads nil — no state-changing press may follow it.
    choice (00_pro has no `select` command), page (the window paginates itself
    through `rt2`; PAGE_UP/PAGE_DOWN's adv rows are BACKLOG/CLICK, not a
    paginator) and transition (script `uitrans`/`trans` tags enter no input
    surface) are named absent; nothing here is a gap.
    """
    title_key = (
        '标题是位图按钮面板（ui_title 只有 file=/clip 精灵，csv_android.tbl:582-598）：'
        'ui 键路由只经指针悬停填好的 btn.cursor/btn.group + scr.btnfunc'
        '（keyconfig.lua:161、442-450）或 btn[name].key 行，而 ttl1 的键行只有 '
        'exit/EXIT（csv_android.tbl:597），title_cursor 的激活体被注释'
        '（title.lua:115-116）')
    config_close = Step(
        'config-close', '菜单面 关 conf（close_ui → title_init 重建标题按钮）',
        ('tap', 1911, 1012),
        log_probe=('P2ALyc', 'file=pa/ui/title/start'), settle=4.0,
        plane='menu', context='标题',
        note='conf 的 bt_end（csv.ui_config1：sy.9 = 1058,634,112x82，中心 (1114,675) → '
             '(1114*1.5+240, 675*1.5) = (1911, 1012)）exec="close_ui"：adv.lua:108 的 '
             'close_ui 在标题上走 ReturnStack + fn.push("uic",{close, title_init})——title_init '
             '重建 500.bt.* 按钮集并 jump title1_next；开屏日志边沿 = 标题 start 按钮层重出')
    enter = Step(
        'enter', '菜单面 进入（标题 bt_start）', ('tap', 850, 991),
        min_delta=0.01, plane='menu', context='标题',
        note='标题按钮 bt_start（csv_android.tbl:586：339,628,136x66，画布中心 '
             '407,661）的左按：指针在命中带内且 0x1403 触发 → lyevent click → '
             'btn_click → title_click → title_start(1)（title.lua:122-153、291-310）→ '
             'jump game_start（ui.asb 234）→ reset2 读 00_pro（title.lua:313-355）→ '
             '首屏 = 站前 bg18a + bgm_03 + 第一条正文。1280x720 画布按 '
             'Viewport::fit 落 2400x1080 设备帧（1.5 倍、x 偏 240）：'
             '(339+68)*1.5+240=850、(628+33)*1.5=991。标题→Game 是整帧换段，取 1%')
    scene_point = translation_step('translate-scene', '场景内文本', expect='#971:1')
    scene_point.note = (
        '场景内文本 = 00_pro 第一条正文 script/00_pro.ast#971:1（reset2 读 '
        'init.start_script="00_pro"，csv_android.tbl:20）；本面是文本面，不是替代观测')
    enter_key = control_step(
        'enter', ('until', ('key', KEY_ENTER), 90, 2.0), context='游戏内', min_delta=0.003,
        counters=True,
        note='ENTER 落 host bit0 = 共享 ENTER（MainActivity.keyMask:504-511，'
             'KEY_BINDINGS 的 VK_RETURN=13）→ setonpush_calllua 的 adv 行 CLICK → '
             'adv_click（adv.lua:188）；click2 的 `@`（handler 0x15c320）只在 '
             'buttons_pressed==0 时等（vm.rs:2408-2417），一按完成它、主循环画出下一条 '
             '00_pro 正文（#971:1 → #974:1）。标题上 ENTER 没有消费方：ui 分支的 '
             'CLICK 需要指针悬停填好的 btn.cursor（keyconfig.lua:161），所以开始由 '
             'enter 的 tap 承担，本步在游戏内。一行文本带取 0.003')
    enter_key.plane = 'control,menu'
    title_point = translation_step('translate-title', '标题后首屏', expect='#974:1')
    title_point.note = (
        '标题是位图（title/bg + bt_* 精灵），09.4 面表按 W5-L10N14 以同屏第二条正文 '
        'artemis:script/00_pro.ast#974:1 替代观测（第 1 次按压后上屏）；本点按该记录的'
        '命中判定')
    menu_point = translation_step('translate-menu', '菜单文案', expect='#977:1')
    menu_point.note = (
        '菜单面未达且无池键：ui_title/ui_backlog/存档与 config 各界面在 csv_android.tbl '
        '里同为位图按钮（file=+clip），系统界面无 .ast 文本 → 09.4 面表按 W5-L10N14 以 '
        '同屏第三条正文 artemis:script/00_pro.ast#977:1 替代（第 2 次按压后上屏）')
    play = Step(
        'play-scene', '游玩面 跨场景（00_pro 站前 bg18a → bg17a）',
        ('seq', [('key', KEY_ENTER)] * 12), settle=4.0, min_delta=0.01,
        plane='play', context='游戏内',
        bg_edges='bg17a',
        note='00_pro 的 251 个 ast 项一项一正文；第 15 项是 '
             '{"msgoff"}x2 + {"fg" mode=-1} + {"bg" file="bg17a"}：站前场景'
             '（bg18a、bgm_03）切到 bg17a，消息窗先离帧再为新正文上屏。'
             '首屏=第 1 项、control-enter 后=第 2 项起时间驱动内容自行推进（2026-12-09 起'
             '到第 15 项再按 12 次（seq，TAP_GAP 间隔）。引擎模型没有逐段诊断'
             '（diagnostics 只报 labels/frame/layers/image_misses），00_pro 也不含 '
             'scenestart/sceneend 标记，故跨段身份由 ast 项钉住、判据取背景整帧更换'
             '（取 1%）；crate 探针在零售数据上按 12 次、每次停在 click2 的 input'
             '（§17.5，63 TextRun/86 精灵），本步比实测点深两次，seq 内契约失败会以'
             '具名停点文本进判据')
    escape = control_step(
        'escape', ('key', KEY_ESCAPE), context='游戏内', min_delta=0.003,
        log_probe=('P2AScetween', 'type=hide'),
        note='ESC(27) 的 adv 行是 MWOFF（csv_android.tbl:232）→ adv_msgoff → jump '
             'ui.asb label=msgoff（adv.lua:191）；该标签是 syshide（消息层 1.80 隐藏，'
             'keyconfig.lua:501-530）→ exkey btn=MWCLICK → sysshow → return'
             '（ui.asb:139-143）→ 按压后消息窗离帧、等一次 MWCLICK 按压。标题上 ESC 是 '
             'ui=EXIT → title_exitcheck → adv_exit → jump ui.asb label=exit'
             '（title.lua:175-182、adv.lua:189），而容器没有 exit 标签（asb_dump 的'
             '标签表）→ 该键只在游戏内按')
    cancel = control_step(
        'cancel', ('key', KEY_BACK), context='游戏内', min_delta=0.003,
        log_probe=('P2AScetween', 'type=show'),
        note='BACK（keyevent 4）→ 宿主一次 MOUSE_RIGHT 脉冲（模板 pulseBack）→ '
             'VK_RBUTTON(2)：adv 行同为 MWOFF → jump ui.asb label=msgoff'
             '（csv_android.tbl:270、adv.lua:191），且 2 在 MWCLICK 列表里'
             '（csv_android.tbl:302）→ 这正是 exkey 等的那次按压，sysshow 把消息窗放回'
             '（ui.asb:139-143）；与 control-escape 构成一次藏/现对，观测窗由 play 步'
             '留下。标题上 BACK 同为 ui=EXIT（无 exit 标签）→ 只在游戏内按')
    config = Step(
        'config', '菜单面 设置（标题 bt_config → conf 页开屏，日志边沿判据）',
        ('tap', 1419, 992),
        log_probe=('P2ALyc', 'file=pa/ui/conf/btn01'), settle=8.0, plane='menu', context='标题',
        note='bt_config（csv_android.tbl:589：706,628,160x67，画布中心 (786,661)）→ '
             '(786*1.5+240, 661*1.5) = (1419, 992)：title_click 的 bt_config 分支 '
             'se_ok()+adv_config() → open_ui(\'conf\')；conf 是瞬态屏——fn.pop 的 [return] '
             '随即回标题（artemis_conf_round_trip 钉住往返），2s settle 帧必回标题同态，'
             '故判据取开屏日志边沿（conf 层集 500.bt.* 建屏行），帧差只作记录')
    config_messkip = Step(
        'config-messkip', '菜单面 设置页 2 打开消息跳过（messkip=1）',
        ('taps', [(861, 1012), (1430, 436)]), min_delta=0.01, settle=4.0,
        plane='menu', context='标题',
        note='conf 页签 page2（csv.ui_config1 bt_page02：358,634,112x82 中心 (414,675)→'
             '(861,1012)）切到 ui_config2；bt_2001（conf/btn02 com=toggle def=messkip p1=1，'
             '677,261,232x60 中心 (793,291)→(1430,436)）置 conf.messkip=1（config.lua '
             'config_click/config_toggle）：后续 skipmode_start 的 conf.messkip == 1 门槛'
             '打开（adv.lua:237、autoskip.lua:174）')
    control_down = control_step(
        'down', ('key', KEY_DOWN), context='游戏内', min_delta=0.001,
        note='DPAD_DOWN → VK 40（advkey.def 40 adv=CLICK）→ adv_click 置 flg.exclick=124 → '
             'click2 的 @ 等待（handler 0x15c320）被按压释放 → 下一条 00_pro 正文上屏')
    control_left = control_step(
        'left', ('key', KEY_LEFT), context='游戏内', min_delta=0.001,
        note='DPAD_LEFT → VK 37（KEY_BINDINGS 37=LEFT；advkey.def 37 adv=QSAVE）→ adv_qsave：'
             'sv.makepoint()（takess）+ call_ui("qsave") → dialog("qsave")；但 retail '
             'config_default 的 config_dialogreset（config.lua:810-825）置 conf.dlg_qsave=1，'
             'dialog_main 读到 dlg==1 直接返回 1、不建模态（dialog.lua:38-42）→ '
             'dialog_exit("qsave") 立即 sv.quicksave() → system/save.asb save 标签写 '
             'save_0064.dat（qsavehead=63 + quick 1，BOWS 槽，含 scr/log/btn records）到 '
             'ClientStorage Mount::Save → 画面无变化（2026-12-15 真机实测 change=0.0000、'
             'ambient=0.0000；同轮探针 save_0064.dat 落盘 7KB）→ 判据取设备侧 BOWS 槽核验'
             '（artemis_check_quicksave_slot）')
    control_left.plane = 'control,menu'
    control_left.check = artemis_check_quicksave_slot(64)
    control_right = control_step(
        'right', ('key', KEY_RIGHT), context='游戏内', min_delta=0.001,
        note='DPAD_RIGHT → VK 39（advkey.def 39 adv=QLOAD）→ adv_qload：quickloadCheck() 见'
             '刚写的快存 → call_ui("qload") → dialog("qload") 模态窗入帧')
    quickload = Step(
        'quickload', '菜单面 快读确认（模态 bt_yes）', ('tap', 1042, 580),
        min_delta=0.001, plane='menu', context='游玩',
        note='模态 bt_yes 左按 → dialog_exit("qload") → sv.quickload() → ui.asb load 标签读回'
             '容器 → load_next click2 恢复快存时正文 → 模态窗离帧')
    save = Step(
        'save', '菜单面 存（TAB=F7 存档屏 → 槽 1 直接落盘）',
        ('seq', [('key', 61), ('tap', 685, 408)]),
        min_delta=0.01, plane='menu', context='游玩',
        note='TAB（61）→ 宿主 surrogate F7(118)（SURROGATE_KEYS）→ adv_save → open_ui(\'save\') '
             '→ ui_save（save.lua save_init）；bt_save01（137,177,320x190 中心 (297,272)→'
             '(685,408)）空槽 → dialog(\'save\')；retail 默认 conf.dlg_save=1（config.lua:812）'
             '→ dialog_main 直接返回 1、无模态 → dialog_exit(\'save\') → sv.saveclick() → '
             'system/save.asb save 标签写 save_0001.dat 到 ClientStorage Mount::Save → '
             'savenext saveload_reload() 重绘存档屏（槽 1 NEW+日期），整屏对游戏帧变化；'
             '默认配置无确认模态，故不点 bt_yes（2026-12-15 真机探针实测槽 1 直接落盘）')
    load = Step(
        'load', '菜单面 读（关存档屏 → SHIFT=F8 读档屏）',
        ('seq', [('tap', 1911, 1012), ('key', 59)]),
        min_delta=0.003, plane='menu', context='游玩',
        note='bt_ret（save/back 1058,634,112x82 中心 (1114,675)→(1911,1012)，exec=close_ui，'
             'key=EXIT）关存档屏回游戏；SHIFT（59）→ 宿主 surrogate F8(119) → adv_load → '
             'open_ui(\'load\') → ui_load 读档屏入帧。存/读两屏共用同套深蓝底图，整帧差只落在'
             'UI 差异区：2026-12-15 真机实测 change=0.0057、ambient=0.0000，14888 个差异像素'
             '（0.57%）集中在标题 SAVE→LOAD 图标字（y 37–215）、页签 A/Q 按钮（x 1810–1948）'
             '与右下 back 亮态（y 950–1057）——三处均为真实状态变化但占屏 <1%，故取 0.003'
             '（实测值一半左右，仍远高于 0.0000 ambient）')
    load_slot = Step(
        'load-slot', '菜单面 读（槽 1 → 确认 → 载入）', ('taps', [(685, 408), (1042, 580)]),
        min_delta=0.01, plane='menu', context='游玩',
        note='bt_save01（已存槽 → isSaveFile 真）→ sv.loadfile + dialog(\'load\') 模态 → '
             'bt_yes → dialog_exit("load") → sv.loadclick() → 读档回到已存正文（ui.asb load / '
             'load_next click2），读档屏离帧')
    backlog = Step(
        'backlog', '菜单面 回溯（PAGE_UP = VK_PRIOR = BACKLOG）', ('key', 92),
        min_delta=0.01, plane='menu', context='游玩',
        note='PAGE_UP（92）→ host bit23=buttons::PAGE_UP → KEY_BINDINGS 33 VK_PRIOR（advkey.def '
             '33 adv=BACKLOG）→ adv_backlog → open_ui(\'blog\') → ui_backlog（blog/bg + '
             'btn01..03 条）整屏入帧')
    backlog_close = Step(
        'backlog-close', '菜单面 关回溯（bt_exit）', ('tap', 1913, 1005),
        min_delta=0.01, plane='menu', context='游玩',
        note='ui_backlog bt_exit（blog/close 1083,638,64x64 中心 (1115,670)→(1913,1005)，'
             'exec=close_ui key=EXIT）→ 回游戏帧')
    auto = Step(
        'auto', '菜单面 自动（工具条 bt_menu → 菜单 bt_auto）',
        ('taps', [(2102, 851), (2054, 671)]), min_delta=0.001, settle=0.5,
        counters=True, plane='menu', context='游玩',
        note='消息窗工具条 bt_menu（ui_adv：1201,535,80x64 中心 (1241,567)→(2102,851)）→ '
             'adv_menu → open_ui(\'menu\', true) → ui_menu；bt_auto（1137,424,144x47 中心 '
             '(1209,447)→(2054,671)）→ menu_click bt_auto → menu_autoskip("auto") → '
             'menu_close → adv_auto → adv_autostart → automode_start（automode tag + exec '
             'command=automode mode=1；Machine::advance_auto_modes 释放 @ 等待）→ 正文自动推进')
    skip = Step(
        'skip', '菜单面 跳过（停自动 → 工具条 bt_menu → 菜单 bt_skip → PAGE_UP 停表）',
        ('seq', [('taps', [(2102, 851), (2102, 851), (2054, 742)]), ('key', 92)]),
        min_delta=0.001, settle=1.0,
        counters=True, plane='menu', context='游玩',
        note='前一步 auto 让 automode 处于 engaged：首按 bt_menu 的 key1 推送进 setonpush_calllua '
             '的 `flg.automode` 分支（autoskip.lua:235 autoskip_stopkey(true)）只发 exec '
             'automode mode=0 并 return，不派发按钮 exec（stopbyclick 语义，2026-12-15 真机'
             '实测首按只停自动、菜单不开）→ 第二按同一 bt_menu 才开 ui_menu（open_ui(\'menu\', '
             'true)）→ bt_skip（1137,471,144x47 中心 (1209,494)→(2054,742)）→ menu_autoskip('
             '\'skip\') → menu_close → adv_skipstart → autoskip_check（非选择/非 skipmode/'
             '非 automode）→ conf.messkip==1（config-messkip 已置）→ skipmode_start → exec '
             'command=skip mode=1 → 正文快速推进（真机探针 ~50 行/秒），计数器在此窗内增长；'
             'TAP_GAP 0.8s 后 PAGE_UP（92）的推送命中 setonpush_calllua 顶部 `flg.skipmode` '
             '分支 → autoskip_stopkey() 置 flg.skipstop → 下一 clickPrepare 的 autoskip_keystop '
             '停 skipmode 并回到 click wait（不再开 ui_menu），使下一步的 before 静止对 '
             'ambient=0.0000')
    return_title = Step(
        'return_title', '菜单面 回标题（存档屏 bt_title → 确认 → reset 回标题）',
        ('seq', [('key', 61), ('tap', 1740, 1012), ('tap', 1042, 580)]),
        settle=6.0, min_delta=0.01, plane='menu', context='游玩',
        note='skip 步尾部 PAGE_UP 已停 skipmode 并停在 click wait（静止，ambient=0.0000）；'
             'TAB（61→surrogate F7）→ adv_save → 存档屏；bt_title（save/back 944,634,112x82 '
             '中心 (1000,675)→(1740,1012)）→ adv_title → call_ui("title") → dialog("title") '
             '模态（conf.dlg_title=0）；bt_yes → sv.go_title() → jump ui.asb go_title'
             '（alldelete/saving/syssave/reset）→ reset 重跑 system/first.iet 的 '
             'system_starting(systemreset)→title_init 回标题帧（整屏）；6s settle 留足 boot '
             'Lua 重载/字体与 title_cache 重建，供后续 reenter 点 bt_start')
    reenter = Step(
        'reenter', '菜单面 回标题后重新进入（bt_start + 三次确认到第 3 行以上）',
        ('seq', [('tap', 850, 991), ('key', KEY_ENTER), ('key', KEY_ENTER), ('key', KEY_ENTER)]),
        min_delta=0.01, plane='menu', context='标题→游戏内',
        note='return_title 的 reset→title_init 已把标题按钮（500.bt.*、btn.name="ttl1"、'
             'flg.ui={}）重建，重新点 bt_start（csv_android.tbl:586：339,628,136x66，'
             '画布中心 (407,661) 按 1.5 倍 + x 偏 240 → (850,991)，与 enter 同坐标）→ '
             'title_click → title_start(1) → jump game_start（ui.asb 234）→ reset2 读 '
             '00_pro 首行；随后三次 ENTER（KEY_BINDINGS 13=ENTER → advkey.def 13 adv=CLICK '
             '→ adv_click → click2 的 @ 释放）：game_start 的 uitrans 1000 + wait time=1000 '
             '吃掉首按，三次按压保证落到 00_pro 第 3 行以上、log.stack ≥2 行（sbck_init 的 '
             'max>1 门槛与预览上一行所需）；标题→游戏整帧换段取 1%')
    sceneback = control_step(
        'up', ('key', KEY_UP), context='游戏内', min_delta=0.003,
        note='DPAD_UP → VK 38（KEY_BINDINGS 38=UP；advkey.def 38 adv=SBACK）→ adv_s_back → '
             'call_ui(\'sceneback\', true) → jump ui.asb label=sceneback → sbck_init（log.stack '
             '>1 时 csv.ui_sback 建屏，sback_view 画预览行）→ 场景回退屏入帧：消息窗把上一行 '
             '写回（场景回退预览紫字，2026-12-15 重排后真机实测 change=0.0075、ambient=0.0000，'
             '差异框 650,881–1442,921 共 18713 px 只在消息文本带）——csv.ui_sback 没有整屏'
             '背景项（仅 delay/bt_voice/bt_exit 三个 mw 按钮），且 [1]="pc/ui/"'
             '（csv_android.tbl:617）的 pc/ui/mw 不在 Android 包（root.pfs* 只有 '
             'pa/ui/mw.png；原生 lyc 0x166f90 缺项建空图层，logcat 三行具名 warning）→ '
             '一行文本带取 0.003。'
             '其后零售脚本 sback_delay（sceneback.lua:168-181）→ quickjump(no,"sback")：'
             'time=0 预览 tween 立即完成即 init_adv_btn()（quickjump.lua:218）把 btn.name '
             '改成 "adv"，quickjump.lua:254-260 从 no 起截断 log.stack，且只有 flag=="ui" '
             '才清 flg.ui（quickjump.lua:283）→ flg.ui={} 残留 UI 键捕获分支，'
             'keyconfig.lua:264-290 按 btn[btn.name].key[name] 查键全空（btn["adv"] 无 '
             'EXIT 行），sbck_close 的 sback_view(true) 读 log.stack[max] 为 nil → '
             'ESC 与 bt_exit 都无法关闭回退屏（2026-12-15 真机左按 (1969,1047) 实测 '
             'change=0.0000）。因此本步放在所有其它游戏内步骤之后（reenter 之后、absent '
             '之前），此后不再有按键步骤')
    steps = [
        config,
        config_messkip,
        config_close,
        enter,
        scene_point,
        enter_key,
        title_point,
        menu_point,
        play,
        escape,
        cancel,
        control_down,
        control_left,
        control_right,
        quickload,
        save,
        load,
        load_slot,
        backlog,
        backlog_close,
        auto,
        skip,
        return_title,
        reenter,
        sceneback,
        Step('choice', '选项', None, plane='menu'),
        Step('page', '翻页', None, plane='menu'),
        Step('transition', '转场', None, plane='menu'),
    ]
    absent = {
        'choice': ('00_pro.ast 67,567 B 的 251 个 ast 项没有 select 命令（提取计数 0）'
                   '（原说明：本段无选项）；系统选择模型 tags.select 只在其它剧本出现 → 本交付'
                   '路径不呈现选项界面'),
        'page': ('原游戏没有独立翻页键：消息行按 mw 版面自动分页（rt2 断行，'
                 'system/adv/message.lua:166-168）；PAGE_UP=33/PAGE_DOWN=34 的 adv 行是 '
                 'BACKLOG/CLICK（csv_android.tbl:274-275），不经分页器'
                 '（adapter.rs PLAYABLE_GAPS page=Absent）'),
        'transition': ('本路径转场由脚本 uitrans/trans 标签发布（game_start 的 uitrans '
                       '0="1000"、msgoff 的 trans fade=100）：画面过渡不入输入面，输入跳过由'
                       '同一帧的 click/键推送经 Machine::advance_transition 消费 → 无独立输入'
                       '步骤可列'),
    }
    for sid, reason in absent.items():
        step = next(step for step in steps if step.sid == sid)
        step.absent = reason
    steps.append(audio_step())
    return steps


def srpgstudio_steps():
    """SRPG Studio 实机互动路径（2026-12-15 真实素材渲染修复后）。

    标题背景由场景表 `titleback` → `runtime.rts` PoolSet A slot 11 record 0
    「风景」真实 640x480 JPEG 绘制；标题菜单选择光标由 `root.queryUI
    ('menu_selectCursor')` → PoolSet C slot 10 record 0「手型光标」真实绘制，
    空闲带约 0.0007 帧差微动画，上下移动一行改变新旧两行光标区约 0.0013，
    方向步取 min_delta=0.0009、ambient_factor=1.2（实测 0.0013 > 1.2×0.0007）。
    设置项「環境」打开设置屏（default_window → data.dts group 15 record 0
    「青ウインドウ改」真实窗口图片，音量滑条 100%/75%/50%/25%/0%）：设置屏内
    左右键移动音量光标（可见变化），ESCAPE（引擎 BTN2 取消，input_key_mask 5）
    关闭设置回标题，索引仍停在「環境」（实测行 2），UP×2 回到「最初から始める」
    后 ENTER 进入新游戏。安装起始地图后 adapter 打开 map state 0，事件场景
    MapLayer.drawMapSet 绘制 runtime.rts set A slot 0 的 32x32 地图芯片、unit
    chip 与对白文本，不再是黑底。CTRL（keyevent 113）不在引擎 0..=5 键位表中，
    按 absent 记录；其余深游菜单不在“标题 + 开场事件首场景”验收点位，也按
    absent 具名记录（不再以 gap 挂起后放行）。
    """
    def cursor_step(sid, label, action, context, note, settle=1.2):
        step = Step(sid, label, action, settle=settle, min_delta=0.0009,
                    ambient_factor=1.2, plane='control', context=context, note=note)
        return step

    up = cursor_step(
        'control-up', '控制面 up（标题选择光标）', ('key', KEY_UP), '标题',
        '标题滚动条选择光标 menu_selectCursor（手型光标 64x64）随 UP 从行 0'
        '「最初から始める」绕到行 3「結束する」，空闲微动画约 0.0007、移动改变两行'
        '光标区约 0.0013，取 min_delta=0.0009 / ambient_factor=1.2')
    down = cursor_step(
        'control-down', '控制面 down（标题选择光标）', ('key', KEY_DOWN), '标题',
        '手型光标 menu_selectCursor 随 DOWN 从行 3 绕回行 0「最初から始める」，同样 0.0013 可见移动')
    title_point = translation_step(
        'translate-title', '标题', expect='#cmd:0:1')
    title_point.note = (
        '标题帧三条命令标签由 #cmd:0:x 抽面覆盖；设备实测同帧提交 '
        'srpgstudio:data.dts#cmd:0:9/2/1 且命中本面 #cmd:0:1')
    menu_point = translation_step(
        'translate-menu', '菜单文案', expect='#cmd:0:2')
    menu_point.note = (
        '菜单=标题滚动条（CommandLayoutType.TITLE）；同帧另一条命令标签 #cmd:0:2 '
        '命中，无存档时 続きから始める Disabled，完成项是 最初から始める')
    config_open = Step(
        'menu-config-open', '菜单面 打开设置（環境）',
        ('seq', [('key', KEY_DOWN), ('key', KEY_DOWN), ('key', KEY_ENTER)]),
        settle=4.0, min_delta=0.02, plane='menu', context='标题',
        note='标题行 0 连续 DOWN 两次到行 2「環境」，ENTER 打开设置屏；真实窗口图片'
             '（data.dts group 15 record 0 青ウインドウ改）与背景/音量滑条同屏显著变化')
    config_right = cursor_step(
        'control-right', '控制面 right（设置音量光标）', ('key', KEY_RIGHT), '设置',
        '设置屏背景音乐音量光标由 100% 移到 75%（手型光标/高亮可见移动，约 0.0013）')
    config_left = cursor_step(
        'control-left', '控制面 left（设置音量光标）', ('key', KEY_LEFT), '设置',
        '设置屏背景音乐音量光标由 75% 移回 100%（同样约 0.0013 可见移动）')
    config_close = Step(
        'control-escape', '控制面 escape（取消关闭设置）', ('key', KEY_ESCAPE),
        settle=4.0, min_delta=0.02, plane='control,menu', context='设置',
        note='ESCAPE 是引擎 BTN2 取消（input_key_mask 5）；设置屏关闭回到标题，'
             '背景/菜单整屏换回（实测索引停在行 2 環境）')
    return_newgame = Step(
        'menu-return-newgame', '菜单面 取消设置后回到 最初から始める',
        ('seq', [('key', KEY_UP), ('key', KEY_UP)]),
        settle=1.2, min_delta=0.0009, ambient_factor=1.2, plane='menu', context='标题',
        note='设置关闭后标题索引仍在行 2「環境」；UP×2 回到行 0「最初から始める」，'
             '手型光标可见移动约 0.0013')
    cancel = Step('control-cancel', '控制面 cancel（CTRL 无引擎行）', None,
                  plane='control', context='标题')
    cancel.absent = (
        'CTRL（keyevent 113）不在引擎 input_key_mask 的 0..=5 行（方向/ENTER/ESCAPE）中，'
        '无消费方；本台取消键为 ESCAPE（BTN2），已由 control-escape 在设置屏验证关闭。')
    enter = control_step(
        'enter', ('key', KEY_ENTER), min_delta=0.01, counters=True,
        note=('索引 0 = 最初から始める：SELECT → openCommand → BLACKOUT → newGame → '
              '起始地图 OP（25x18）安装并打开 map state 0 → 事件场景 0x0A 绘制地图芯片、'
              'unit chip 与首条正文（#rec:b140）；按压效果以翻译计数因果判定（空闲冻结，'
              '按压后匹配计数必增）'))
    enter.plane = 'control,menu'
    enter.settle = 8.0
    play = Step('play-scene', '游玩面 跨场景（正文上再确认，下一行进屏）',
                ('key', KEY_ENTER), min_delta=SRPG_LINE_DELTA, plane='play', settle=2.0)
    play.note = (
        '标题 enter 已把会话带进事件场景 0x0A 并上屏首条正文（#rec:b140）；本步再确认一次，事件消息'
        '确认路径推进到下一行（crate 锚 srpg_story_enter_advances_the_drawn_line；按住'
        '不连推由 srpg_story_held_enter_does_not_advance_the_next_line 钉住），行级'
        '像素变化即判定')
    scene_point = translation_step('translate-scene', '场景内文本', expect='#rec:b140')
    scene_point.note = (
        '场景内文本 = 第一个事件页首条 MessageShow 正文 srpgstudio:data.dts#rec:b140；'
        '事件层上屏后运行时表命中并记 logcat')
    steps = [
        up, down, title_point, menu_point, config_open,
        config_right, config_left, config_close, return_newgame, cancel,
        enter, play, scene_point,
    ]
    outside_point = {
        'save': '本验收点位（标题四项菜单 + 开场事件首个场景）无存档入口；存档属后续地图/战斗深层界面，不在跨场景验收路径。',
        'load': '続きから始める 在无存档时 Disabled，本验收点位不写原生存档；深层读档不在跨场景验收路径。',
        'quicksave': '本验收点位菜单与 input_key_mask（0..=5）无快速存档入口；属深游菜单。',
        'quickload': '本验收点位菜单与 input_key_mask（0..=5）无快速载入入口；属深游菜单。',
        'backlog': '本验收点位无回溯入口（input_key_mask 仅 0..=5，标题四项无历史项）；属深游菜单。',
        'auto': '本验收点位（标题四项菜单 + 开场事件首个场景）无自动模式入口；属深游菜单，不在跨场景验收路径。',
        'skip': '本验收点位无跳过入口（setEventSkipMode 只在 DemoFlowEntry 选键分支，demo 因 root.openMap 答 false 降级为 NotEnter）。',
        'modal-overlay': '本验收点位无覆盖确认/非穿透浮层承载面（无存档槽确认弹窗）；设置屏开关已由 control-escape 验证。',
        'return_title': '本验收点位（开场事件首个场景）无回标题入口；场景栈只到事件场景，属深层界面。',
        'choice': '第一个事件页仅 MessageShow 正文（#rec:b140），无 ChoiceShow 选项界面。',
        'page': '本验收点位无分页界面（标题单列四项无需翻页，设置屏单页）。',
        'transition': '转场由脚本发布（SystemTransition/FadeTransition，scene-title.js），没有独立按键触发点。',
    }
    for sid, reason in outside_point.items():
        step = Step(sid, sid, None, plane='menu')
        step.absent = reason
        steps.append(step)
    # 控制面与重启的具名无变化步按原游戏实证转 absent（原游戏该台无可见出口/无入口，
    # 不是引擎侧缺口）：标题滚动条的方向/取消/CTRL 均无可见落点（menu_selectCursor 图库
    # 构造器空表），session-restart 只复位隐藏的菜单索引。
    for step in steps:
        if step.gap:
            step.absent = step.gap
            step.gap = ''
    steps.append(audio_step())
    return steps


def willplus_steps():
    """WillPlus AdvHD: pointer-driven five-plane delivery path.

    M2 05.8 复核：AdvHD 的标题/菜单/消息窗控件都是指针驱动（message.rs ui_frame 只分派
    onMouseMove/onLButtonDown/onLButtonUp/onRButtonUp/onMouseWheel；方向键不产生菜单
    动作，title 菜单的 GameTitle.ptr.MenuKeyDown 不读键码）。本表动作走真实用户可达的
    指针面（tap）与系统 BACK；坐标取自 final 包真机实测（2400x1080 设备帧，2026-12-15）：
      标题项      はじめから (624,538) コンフィグ (624,715)
      系统屏页签  システム (360,120) テキスト (360,221) サウンド (360,318)
      系统屏按钮  ゲームに戻る (2099,132) タイトルに戻る (2099,828)
      确认窗      はい (1032,426)
      消息窗工具条 クイックセーブ (1065,845) クイックロード (1165,845)
                  セーブ (1270,845) ロード (1400,845) 齿轮 (1730,845)
      存档屏槽位  001 (683,352)
    """
    title_point = translation_step('translate-title', '标题')
    scene_point = translation_step('translate-scene', '场景内文本')
    menu_point = translation_step('translate-menu', '菜单文案')
    for point in (title_point, scene_point, menu_point):
        point.rewrite_probe = True
        point.note = ('WillPlus 译文由构建期回写 WS2 脚本进 Pulltop ARC（build.log 的 wrote N '
                      'localized WS2 scripts 行）；运行时无覆盖表（pc2android-l10n.tsv 仅五引擎）'
                      '→ logcat 无 P2ATranslation 行，判据取本次构建回写证据')
    return [
        Step('control-up', '控制面 指针：标题 コンフィグ', ('tap', 624, 715),
             min_delta=0.01, plane='control', context='标题',
             note='指针左按标题 コンフィグ（onLButtonDown/Up 的指针命中驱动；标题菜单自上而下'
                  'はじめから(624,538)/つづきから(624,624,禁用灰)/コンフィグ(624,715)/'
                  'ギャラリー(624,806)/ゲーム終了(624,898)）→ 系统屏（システム）打开：整屏替换'),
        Step('control-down', '控制面 指针：系统屏 テキスト 页签', ('tap', 360, 221),
             min_delta=0.01, plane='control', context='菜单',
             note='系统屏左侧页签 テキスト（指针命中）→ 页内容切换（文本设定页）'),
        Step('control-left', '控制面 指针：系统屏 サウンド 页签', ('tap', 360, 318),
             min_delta=0.01, plane='control', context='菜单',
             note='系统屏左侧页签 サウンド（指针命中）→ 页内容切换（音量页）'),
        Step('control-right', '控制面 指针：系统屏 システム 页签', ('tap', 360, 120),
             min_delta=0.01, plane='control', context='菜单',
             note='系统屏左侧页签 システム（指针命中）→ 页内容切回系统页'),
        Step('control-escape', '控制面 指针：ゲームに戻る 返回标题', ('tap', 2099, 132),
             min_delta=0.01, plane='control', context='菜单',
             note='系统屏右上 ゲームに戻る（指针命中）→ 关闭系统屏回标题画面（整屏）'),
        title_point,
        Step('control-enter', '控制面 指针：标题 はじめから 进入正篇', ('tap', 624, 538),
             min_delta=0.01, plane='control,menu', context='标题',
             note='标题 はじめから 的左按（onLButtonDown/Up 指针命中 → 标题按钮动作）→ '
                  '进入正篇首幕（标题层撤下、场景与消息窗入帧）'),
        scene_point,
        Step('play-crossing', '游玩面 指针推进跨场景', ('taps', [(1200, 480)] * 4),
             settle=12.0, min_delta=0.01, plane='play', context='游玩',
             note='消息窗上的左按推进对白（ui_frame: 未暂停且无命中时点击推进文本）→ '
                  '四次推进跨入下一场景（海→街→田园，背景整帧更换）；跨入后的背景'
                  '镜头缓移约 10 s 才停（2026-12-15 实测每秒帧差 0.43→0.0002），settle=12 '
                  '取动画停稳帧，后续 ambient 测量不落在动画窗内'),
        Step('control-cancel', '控制面 系统 BACK 脉冲（消息窗消去）', ('key', KEY_BACK),
             min_delta=0.01, plane='control', context='游玩',
             note='BACK → 宿主 MOUSE_RIGHT 脉冲 → ui_frame 的 onRButtonUp：右クリックの動作'
                  '取 メッセージウィンドウ消去，游玩中消息窗隐藏（整屏去框）；标题处右按无动作'),
        Step('save', '菜单面 指针：工具条 セーブ → 槽位 001', ('seq', [
                ('tap', 1200, 480),
                ('tap', 1270, 845),
                ('tap', 683, 352),
            ]),
             min_delta=0.01, plane='menu', context='游玩',
             note='点击消息区恢复消息窗（BACK 消去后），点工具条 セーブ 图标 → 存档屏；'
                  '点槽位 001 直接写入（缩略图 + New + 时间戳出现）'),
        Step('load', '菜单面 指针：存档屏 ロード 页签 → 槽位 001 → はい', ('seq', [
                ('tap', 360, 974),
                ('tap', 683, 352),
                ('tap', 1032, 426),
            ]),
             settle=14.0, min_delta=0.01, plane='menu', context='游玩',
             note='存档屏左下 ロード 页签（360,974）→ 读档屏；点已存槽位 001 弹确认'
                  '「データをロードします よろしいですか？」；はい(1032,426) 载入回到已存台词；'
                  '读档恢复后背景镜头缓移从起点重放约 10 s（与场景进入同一缓移，2026-12-15 '
                  '实测载入 +5s 仍 0.51 帧差、+10s 后 0.0001），settle=14 取停稳帧'),
        Step('config', '菜单面 指针：工具条 设置 图标', ('tap', 1730, 845),
             min_delta=0.01, plane='menu', context='游玩',
             note='消息窗工具条齿轮（設定）图标 → 系统屏（游戏内模式）打开，缩略图为当前场景'),
        menu_point,
        Step('return_title', '菜单面 指针：タイトルに戻る → はい', ('seq', [
                ('tap', 2099, 828),
                ('tap', 1032, 426),
            ]),
             min_delta=0.01, plane='menu', context='菜单',
             note='系统屏右侧 タイトルに戻る → 确认「タイトルに戻ります よろしいですか？」；'
                  'はい(1032,426) → 回到标题画面'),
        audio_step(),
    ]


def qlie_steps():
    """QLIE（催眠遊戯）: pointer-driven five-plane delivery path.

    Title/config/dialog widgets take host pointer taps; device coordinates are
    2400x1080 with the 1280x720 canvas fitted at 1.5x centered
    (240,0)-(2160,1080), measured on 2026-12-18:
      title      CONFIG (1334,915) QUIT (1589,915) START (824,915)
      config     設定リセット (1668,204) RETURN (1974,1008)
      dialog     いいえ (1410,570)
    The title CONFIG entry opens the settings menu (lazy loaded about 9 s); the
    graphic reset button opens the nested 「グラフィック設定を初期状態に戻しますか？」
    modal, いいえ closes it cleanly back to settings, RETURN closes settings to
    the title; title QUIT opens 「ゲームを終了しますか？」 and いいえ returns to the
    title; START enters the story (black transition about 13.5 s, first line by
    15 s). Each pointer press serves both the control-plane pointer mapping and
    the menu/modal closure plane (plane='control,menu').
    """
    title_point = translation_step('translate-title', '标题')
    scene_point = translation_step('translate-scene', '场景内文本')
    menu_point = translation_step('translate-menu', '菜单文案')
    for point in (title_point, scene_point, menu_point):
        point.rewrite_probe = True
        point.note = ('QLIE 译文由构建期回写脚本覆盖包（build.log 的 wrote N localized '
                      'script files into GameData/data8.pack 行）；运行时无覆盖表、logcat 无 '
                      'P2ATranslation 行，判据取本次构建回写证据与设备系统字体实测字形覆盖')
    return [
        Step('control-up', '控制面 指针：标题 CONFIG → 设置屏', ('press', 1334, 915, 300),
             settle=13.0, min_delta=0.05, plane='control,menu', context='标题',
             note='标题 CONFIG 按钮（canvas 730,610 中心锚点→设备 1334,915）打开设置菜单屏；'
                  '设置屏首次懒加载约 9 s（实测 1-7 s 静止标题、8 s 黑过渡、9 s 设置屏）'),
        menu_point,
        Step('control-down', '控制面 指针：设置屏 設定リセット → 确认层', ('press', 1668, 204, 300),
             settle=3.0, min_delta=0.05, plane='control,menu', context='菜单',
             note='设置屏 graphic 设定リセット按钮（InitButton[0] canvas 950,140）打开'
                  '「グラフィック設定を初期状態に戻しますか？」嵌套模态确认层'),
        Step('control-left', '控制面 指针：设置确认 いいえ 取消回设置屏', ('press', 1410, 570, 300),
             settle=3.0, min_delta=0.05, plane='control,menu', context='菜单',
             note='确认层 いいえ（DialogShowAnswer）取消重置回设置屏（模态浮层洁净关闭）'),
        Step('control-right', '控制面 指针：设置屏 RETURN 返回标题', ('press', 1974, 1008, 300),
             settle=3.0, min_delta=0.05, plane='control,menu', context='菜单',
             note='设置屏右下 RETURN（SysButton cancel canvas 1175,660）关闭设置菜单回标题'),
        Step('control-escape', '控制面 指针：标题 QUIT → 退出确认', ('press', 1589, 915, 300),
             settle=3.0, min_delta=0.05, plane='control,menu', context='标题',
             note='标题 QUIT 按钮（canvas 900,610）打开「ゲームを終了しますか？」模态确认层'),
        Step('control-cancel', '控制面 指针：退出确认 いいえ 取消回标题', ('press', 1410, 570, 300),
             settle=3.0, min_delta=0.05, plane='control,menu', context='标题',
             note='确认层 いいえ（canvas 780,380）取消退出回标题（模态浮层洁净关闭）'),
        title_point,
        Step('control-enter', '控制面 指针：标题 START 进入正篇', ('press', 824, 915, 300),
             settle=18.0, min_delta=0.05, plane='control,menu', context='标题',
             note='标题 START（canvas 390,610）进正篇；实测黑屏约 13.5 s 后 15 s 出首句'
                  '（settle=18 取稳定帧）'),
        Step('play-crossing', '游玩面 指针推进对白', ('taps', [(700, 820)] * 3),
             settle=6.0, min_delta=0.004, plane='play', context='游玩',
             note='消息窗文本区左按逐行推进对白（单行实测 0.00944），三次推进跨入下一段对白'),
        scene_point,
        audio_step(),
    ]


def krkr_steps():
    """KiriKiri（膣内の異物）: pointer-driven five-plane delivery path.

    Title menus and in-game tool bar are clickable-map / button regions over the
    800x600 canvas fitted at 1.8x centered (480,0)-(1920,1080); device coordinates
    were measured on 2026-12-18 from the engine's own region masks and scripts:
      title     はじめから (646,88) コンフィグ (646,637) 終了 (646,967)
      config    既読スキップ すべて (1117,302) 既読のみ (930,302) 戻る (1807,1022)
      dialog    はい (1116,593) いいえ (1259,593)
      message   セーブ (940,844) ロード (1113,844) Qセーブ (1273,837)
                 Qロード (1444,837) コンフィグ (1615,837) タイトル (1786,837)
      save/load 槽位 No.1 (642,239) 戻る (1772,1017)
    Config toggles select 既読スキップ (default 既読のみ), a nested save modal
    confirms 「データ1にセーブしますか？」, and the save screen keeps the refreshed
    thumbnail/time stamp. The load screen opens and returns cleanly; its slot
    restore is not exercised because KAGParser.restore is an adapter stop.
    """
    title_point = translation_step('translate-title', '标题')
    scene_point = translation_step('translate-scene', '场景内文本')
    menu_point = translation_step('translate-menu', '菜单文案')
    for point in (title_point, scene_point, menu_point):
        point.rewrite_probe = True
        point.note = ('KiriKiri 译文由构建期回写 KAG 脚本进 XP3 归档（build.log 的 wrote N '
                      'localized KAG scripts into M XP3 archive(s) 行）；运行时无覆盖表、logcat 无 '
                      'P2ATranslation 行，判据取本次构建回写证据与设备系统字体实测字形覆盖')
    return [
        Step('control-up', '控制面 指针：标题 コンフィグ → 设置屏', ('tap', 646, 637),
             settle=2.5, min_delta=0.05, plane='control,menu', context='标题',
             note='标题可点击图 コンフィグ 区域（canvas x23-162,y340-369 中心 92,354 → 设备 646,637）'
                  '打开系统设置屏（config_bg，实测帧差 0.589）'),
        menu_point,
        Step('control-down', '控制面 指针：设置屏 既読スキップ すべて 切换', ('tap', 1117, 302),
             settle=1.5, min_delta=0.002, plane='control,menu', context='菜单',
             note='设置屏 既読スキップ「すべて」区（config_skip_x[1]=305,y155 → 设备 1117,302）'
                  '由默认 既読のみ 切到 すべて 并重绘选中标记（实测帧差 0.0058）'),
        Step('control-left', '控制面 指针：设置屏 既読スキップ 既読のみ 切回', ('tap', 930, 302),
             settle=1.5, min_delta=0.002, plane='control,menu', context='菜单',
             note='设置屏 既読スキップ「既読のみ」区（config_skip_x[0]=201,y155 → 设备 930,302）'
                  '切回 既読のみ（实测帧差 0.0058）'),
        Step('control-right', '控制面 指针：设置屏 戻る 返回标题', ('tap', 1807, 1022),
             settle=2.5, min_delta=0.05, plane='control,menu', context='菜单',
             note='设置屏右下 戻る（config_return [702,550] 区域中心 → 设备 1807,1022）关闭设置屏回标题'),
        Step('control-escape', '控制面 指针：标题 終了 → 退出确认层', ('tap', 646, 967),
             settle=2.5, min_delta=0.01, plane='control,menu', context='标题',
             note='标题可点击图 終了 区域（canvas x23-162,y523-552 中心 92,537 → 设备 646,967）'
                  '打开「終了しますか？」模态确认层（实测帧差 0.0328）'),
        Step('control-cancel', '控制面 指针：退出确认 いいえ 取消回标题', ('tap', 1259, 593),
             settle=2.5, min_delta=0.01, plane='control,menu', context='标题',
             note='确认层 いいえ（设备 1259,593）关闭模态层回标题（实测帧差 0.0328）'),
        title_point,
        Step('control-enter', '控制面 指针：标题 はじめから 进入正篇', ('tap', 646, 88),
             settle=6.0, min_delta=0.05, plane='control,menu', context='标题',
             note='标题可点击图 はじめから 区域（canvas x23-162,y35-64 中心 92,49 → 设备 646,88）'
                  '进入正篇；黑过渡约 3 s 后 4-5 s 出教室场景与消息窗（settle=6 取稳定帧）'),
        Step('play-crossing', '游玩面 指针推进对白/场景', ('taps', [(900, 1000)] * 3),
             settle=4.0, min_delta=0.01, plane='play', context='游玩',
             note='消息窗文本区左按（设备 900,1000）推进对白，三次推进跨入下一段场景（实测帧差 0.143）'),
        scene_point,
        Step('save', '菜单面 指针：工具条 セーブ → 存档屏', ('tap', 940, 844),
             settle=3.0, min_delta=0.05, plane='menu', context='游玩',
             note='消息窗工具条 セーブ（canvas 255,469 → 设备 940,844）打开存档屏（实测帧差 0.597）'),
        Step('save_slot', '菜单面 指针：存档屏 槽位 1 → 确认层', ('tap', 642, 239),
             settle=2.5, min_delta=0.05, plane='menu', context='菜单',
             note='点存档屏槽位 No.1（canvas 90,133 → 设备 642,239）弹出「データ1にセーブしますか？」'
                  '嵌套模态确认层（实测帧差 0.075）'),
        Step('save_yes', '菜单面 指针：存档确认 はい → 写入槽位 1', ('tap', 1116, 593),
             settle=3.5, min_delta=0.05, plane='menu', context='菜单',
             note='确认层 はい（设备 1116,593）写入槽位 1：缩略图刷成当前教室场景、'
                  '时间戳条目出现（实测帧差 0.075）'),
        Step('save_return', '菜单面 指针：存档屏 戻る 返回游玩', ('tap', 1772, 1017),
             settle=2.5, min_delta=0.05, plane='menu', context='菜单',
             note='存档屏右下 戻る（canvas 718,565 → 设备 1772,1017）关闭存档屏洁净退回消息窗场景'),
        Step('load', '菜单面 指针：工具条 ロード → 读档屏', ('tap', 1113, 844),
             settle=3.0, min_delta=0.05, plane='menu', context='游玩',
             note='消息窗工具条 ロード（canvas 351,469 → 设备 1113,844）打开读档屏，'
                  '槽位 1 显示已存缩略图与时间戳（实测帧差 0.597）'),
        Step('load_return', '菜单面 指针：读档屏 戻る 返回游玩', ('tap', 1772, 1017),
             settle=2.5, min_delta=0.05, plane='menu', context='菜单',
             note='读档屏右下 戻る（设备 1772,1017）关闭读档屏洁净退回消息窗场景'
                  '（不点槽位、不触发 KAGParser.restore）'),
        audio_step(),
    ]


# 2026-12-06 实跑观察（证据 `menu.md`）：
# aoi — 启动后是可观察的标题帧（`tit_a00.iph` 顶段天空，720x1080 居中，两侧黑边），
#   屏上无任何菜单文本；中心点按 (1200,540) 前后帧 delta=0.0000（静态帧，ambient 0），
#   `AoiVm::step` 在 `machine.halted()` 后只回 `WaitForInput`，不消费输入。故 `enter`
#   是实测过的无效点击，后续步骤在它失败后 blocked。
#   勘误（2026-12-07，03.11/03.15b）：标题任务与 MessageWnd 已落地，同一 (560,170)/
#   (1200,540) 在当日 18:13 实跑 2/2 绿（`/tmp/p2a-delivery-aoi/delivery-steps.tsv`）；
#   Office 存/读步的坐标与判定见 `aoi_menu_steps`。
# pasture — 见 `menu.md`：只有 `DAY   %d` HUD，无标题/无菜单；点击同样不改变状态。
#   勘误（2026-12-07，08.16/08.17）：旧观察只覆盖当日盲点坐标；标题项 1 与命令条
#   槽 4（title.rs Frame/CommandBar 命中带）已具名通过，save/load 的 DATA 屏几何
#   见 `pasture_menu_steps`（title.rs DataScreen 常量），旧「无菜单」不再适用。
#   08.19：skip（Ctrl 键起）/config（命令条槽 5 + 滑条）/return_title（设置窗右臂确认
#   →目的地 0）/page（0x438f6f 边界→0x4315a0）在 `pasture_menu_steps` 具名动作；
#   choice 具名 absent（该台未呈现选项界面），transition 仍是具名 None（渲染 deferred），
#   backlog/auto 与快存/快读同为具名 absent。
# srpgstudio — 2026-12-06 的「启动即无绘制停泊，交互面不存在（menu.md）」已作废：
#   标题画出来并消费输入（title_draws=4，input_key_mask 0..=5），四面见
#   `srpgstudio_steps`（标题滚动条即菜单，确认=最初から始める 并停在 battle setup 的
#   具名停点；方向/ESC/CTRL 是具名无变化缺口；场景面认第一个事件页首条正文）。
#   artemis 已不同：标题画出来且可点（crate 探针 title_click，
#   artemis-title-interaction.md §14.4），标题按钮即菜单、click2 链一项一正文，
#   四面见 `artemis_steps`（标题上方向键=具名缺口，游戏内 ENTER/ESC/BACK 断言）。
#   bishop 也已不同：02.10g/h 的重写标题菜单
#   （title_scene.rs）把标题与 开始 画到共享文本面，读取 列槽并载入重写存档
#   （02.10.10，`bishop_steps` 的 load 步），开始 后的执行策略把 L07_001 七行推入
#   L02_000（play 步）；其余菜单项与快存/回溯/自动/跳过/设置等仍是具名缺口。
def _resolve_willplus_game(home=None, env=None):
    mapping = os.environ if env is None else env
    explicit = mapping.get('PC2A_WILLPLUS_GAME')
    if explicit:
        return Path(explicit)
    downloads = (Path.home() if home is None else Path(home)) / 'Downloads'
    for candidate in (
        downloads / '九人-jp' / 'Data',
        downloads / '九人-jp',
        downloads / '九人' / 'Data',
        downloads / '九人',
    ):
        if (candidate / 'AdvHD.exe').is_file() and any(candidate.glob('*.arc')):
            return candidate
    for candidate in (downloads / '九人-jp', downloads / '九人'):
        if candidate.is_dir():
            return candidate
    return downloads / '九人-jp'


def _qlie_game_candidate(root):
    """Inner game dir carrying GameData/data*.pack under a wrapper tree."""
    root = Path(root)
    if (root / 'GameData').is_dir() and any((root / 'GameData').glob('data*.pack')):
        return root
    for game_data in sorted(root.rglob('GameData')):
        if game_data.is_dir() and any(game_data.glob('data*.pack')):
            return game_data.parent
    return root


def _resolve_qlie_game(home=None, env=None):
    mapping = os.environ if env is None else env
    explicit = mapping.get('PC2A_QLIE_GAME')
    if explicit:
        return _qlie_game_candidate(Path(explicit))
    downloads = (Path.home() if home is None else Path(home)) / 'Downloads'
    wrapper = downloads / '上老王论坛当老王-催眠游戏'
    for candidate in (wrapper / '解压' / 'zzvc' / '01' / '08' / '08', wrapper):
        if (candidate / 'GameData').is_dir() and any((candidate / 'GameData').glob('data*.pack')):
            return candidate
    if wrapper.is_dir():
        return _qlie_game_candidate(wrapper)
    return wrapper / '解压' / 'zzvc' / '01' / '08' / '08'


def _krkr_game_candidate(root):
    """Inner game dir carrying *.xp3 under a wrapper tree."""
    root = Path(root)
    if any(path.is_file() for path in root.glob('*.xp3')):
        return root
    for archive in sorted(root.rglob('*.xp3')):
        if archive.is_file():
            return archive.parent
    return root


def _resolve_krkr_game(home=None, env=None):
    mapping = os.environ if env is None else env
    explicit = mapping.get('PC2A_KRKR_GAME')
    if explicit:
        return _krkr_game_candidate(Path(explicit))
    downloads = (Path.home() if home is None else Path(home)) / 'Downloads'
    wrapper = downloads / '膣内の異物-解压'
    for candidate in (wrapper / 'app', wrapper):
        if any(path.is_file() for path in candidate.glob('*.xp3')):
            return candidate
    if wrapper.is_dir():
        return _krkr_game_candidate(wrapper)
    return wrapper / 'app'


# QLIE title composite alternate: Script\Title\Back.b is one ABMP container whose
# abdata13 section holds compressed animation metadata and abimage10 members carry
# the layer images (Back JPEG plus Chara/Logo nested PNGs and Black/Copyright PNG).
# render_evidence.qlie_expected_assets picks only the Back JPEG; the engine draws the
# metadata-timed composite of those members. The helper rebuilds that composite at
# 160x90 RGB from the container itself as an alternate of the same title-background
# expectation (match threshold unchanged).
_QLIE_LAYER_TAGS = ('ablayer15', 'ablayer16', 'ablayer17', 'ablayer18',
                    'ablayer20', 'ablayer21', 'ablayer22', 'ablayer23', 'ablayer24')
_QLIE_LAYER_STRIDES = {
    'ablayer15': 92, 'ablayer16': 145, 'ablayer17': 162, 'ablayer18': 162,
    'ablayer20': 440, 'ablayer21': 440, 'ablayer22': 440, 'ablayer23': 440,
    'ablayer24': 440,
}
_QLIE_MOTION_TAGS = ('abmotion10', 'abmotion11', 'abmotion12')


class _QlieMetaReader:
    def __init__(self, data):
        self.data = data
        self.at = 0

    def take(self, size):
        chunk = self.data[self.at:self.at + size]
        if len(chunk) != size:
            raise ValueError(f'qlie metadata truncated at {self.at}+{size}')
        self.at += size
        return chunk

    def byte(self):
        return self.take(1)[0]

    def word(self):
        return struct.unpack('<H', self.take(2))[0]

    def u32(self):
        return struct.unpack('<I', self.take(4))[0]

    def text(self):
        return self.take(self.word()).decode('cp932', errors='replace')

    def tag(self):
        return self.take(16).split(b'\0', 1)[0].decode('utf-8', errors='replace')


def _qlie_compact_key(raw):
    if len(raw) != 162:
        raise ValueError(f'qlie compact key length {len(raw)} != 162')
    short = lambda at: struct.unpack_from('<h', raw, at)[0]  # noqa: E731
    wide = lambda at: struct.unpack_from('<i', raw, at)[0]  # noqa: E731

    def native(value):
        if 32700 <= value <= 32715:
            return value - 32700 + 0x10000000
        if 32720 <= value <= 32735:
            return value - 32720 + 0x10000100
        return value

    def image(value):
        return value - 200 + 0x10000000 if 200 <= value <= 215 else value

    def alpha(value):
        if 256 <= value <= 271:
            return value - 256 + 0x10000000
        if 276 <= value <= 291:
            return value - 276 + 0x10000100
        return value

    def color(value):
        if 0x1000000 <= value <= 0x100000f:
            return value - 0x1000000 + 0x10000000
        if 16777236 <= value <= 16777251:
            return value - 16777236 + 0x10000100
        return value

    values = [0] * 115
    values[0] = wide(0)
    for dst, src in [(1, 4), (2, 5), (3, 145), (4, 148), (5, 146), (6, 149),
                     (7, 62), (8, 63), (11, 60), (12, 61), (18, 45), (19, 46),
                     (30, 161), (31, 48), (32, 49), (43, 76), (44, 147), (45, 51),
                     (46, 59), (51, 58), (52, 52), (15, 47), (16, 50)]:
        values[dst] = raw[src]
    values[9] = image(raw[6])
    values[10] = image(raw[7])
    for dst, src in [(20, 8), (21, 10), (22, 12), (23, 14), (24, 64), (25, 66),
                     (26, 68), (27, 70), (33, 24), (34, 26), (36, 28), (37, 30),
                     (38, 150), (39, 72), (40, 74), (41, 34), (42, 32), (53, 137),
                     (54, 139), (55, 141), (56, 143)]:
        values[dst] = native(short(src))
    for dst, src in [(13, 16), (14, 20), (35, 77)]:
        values[dst] = native(wide(src))
    values[28] = short(133)
    values[29] = short(135)
    values[47] = color(wide(36))
    values[48] = color(wide(40))
    values[49] = alpha(short(53))
    values[50] = alpha(short(55))
    for index in range(4):
        src = 81 + 12 * index
        for offset in range(4):
            values[57 + 8 * index + offset] = raw[src + offset]
            values[61 + 8 * index + offset] = native(short(src + 4 + 2 * offset))
        values[89 + index] = short(152 + 2 * index)
    values[94] = 6
    values[95] = 62
    values[96] = 3
    values[103] = 50
    values[105] = 100
    values[106] = 255
    return values


def _qlie_upgrade_legacy_layer(tag, raw):
    width = {'ablayer15': 92, 'ablayer16': 145, 'ablayer17': 162}[tag]
    if len(raw) != width:
        raise ValueError(f'qlie {tag} frame length {len(raw)} != {width}')
    padded = bytearray(162)
    padded[:width] = raw

    def put_short(at, value):
        struct.pack_into('<h', padded, at, value)

    if tag == 'ablayer15':
        for selector, x_at, y_at in [(47, 129, 131), (50, 133, 135)]:
            anchor = padded[selector]
            padded[selector] = 0
            put_short(x_at, 50 * (anchor % 3))
            put_short(y_at, 50 * (anchor // 3))
        for src, dst in [(53, 137), (54, 139), (55, 141), (56, 143)]:
            put_short(dst, padded[src])
        for offset in (84, 96, 108, 120):
            padded[offset] = 100
    if tag != 'ablayer17':
        put_short(150, 100)
        for offset in (152, 154, 156, 158):
            put_short(offset, -1)
    alpha = padded[44]
    second = padded[57]
    put_short(53, alpha)
    put_short(55, second)

    def expression(value):
        return value - 30000 + 32700 if 30000 <= value < 30100 else value

    for offset in (8, 10, 12, 14, 24, 26, 28, 30, 150, 72, 74, 34):
        value = struct.unpack_from('<h', padded, offset)[0]
        put_short(offset, expression(value))
    for offset in (16, 20, 77):
        value = struct.unpack_from('<i', padded, offset)[0]
        struct.pack_into('<i', padded, offset, expression(value))
    if padded[4] == 18:
        padded[7] = 255
        padded[62] = 0
        padded[63] = 100
    key = _qlie_compact_key(bytes(padded))
    key[103] = 50
    key[105] = 100
    key[106] = 255
    if key[1] & 0xff in (3, 4, 7, 13, 18, 19):
        key[97] = key[10]
        key[10] = 0
    flags = key[94]
    key[94] = (3 if flags & 1 else 0) | (4 if flags & 2 else 0) | (8 if flags & 4 else 0)
    return key


def _qlie_finish_layer_frames(tag, channel, frames):
    if tag == 'ablayer15' and channel == 1 and all(
            key[36] == 0 and key[37] == 0 for key in frames):
        for key in frames:
            key[36] = 100
            key[37] = 100
    if tag not in ('ablayer15', 'ablayer16', 'ablayer17', 'ablayer18',
                   'ablayer20', 'ablayer21', 'ablayer22', 'ablayer23'):
        return
    generator = False
    for key in frames:
        kind = key[1] & 0xff
        if kind in (20, 21) or generator:
            key[107], key[108], key[109], key[110] = key[20], key[21], key[22], key[51]
            key[111], key[112], key[113], key[114] = key[24], key[25], key[26], key[27]
            key[104], key[105], key[106] = key[18], key[19], 0
            if key[94] & 4:
                key[106] = 0x0f
            if key[94] & 8:
                key[106] = 0xf0
            for index in range(18, 28):
                key[index] = 0
            key[51] = 0
            generator = generator or kind in (20, 21)
        else:
            key[104], key[105], key[106] = 0, 100, 255


def _qlie_parse_animation(data):
    reader = _QlieMetaReader(data)
    name = reader.text()
    version = reader.u32()
    if version > 2:
        raise ValueError(f'qlie animation version {version} is unsupported')
    size = [reader.u32(), reader.u32()]
    depth = reader.u32()
    if version == 1:
        reader.u32()
        reader.u32()
    meta = reader.text()
    external = [0.0] * 32
    scale = [1.0] * 32
    for line in meta.splitlines():
        line = line.strip()
        if not line.startswith('*value['):
            continue
        rest = line[len('*value['):]
        index, rest = rest.split(']', 1)
        if not rest.startswith('='):
            continue
        index = int(index.strip())
        fields = [field.strip() for field in rest[1:].split(',')]
        default = float(fields[0])
        factor = float(fields[2]) if len(fields) > 2 and fields[2] else 1.0
        if index < 32:
            external[index] = default
            scale[index] = factor
    count = reader.byte()
    motions = []
    for _ in range(count):
        tag = reader.tag()
        if tag not in _QLIE_MOTION_TAGS:
            raise ValueError(f'qlie motion tag {tag!r} is unsupported')
        if tag != 'abmotion10':
            reader.u32()
        motion_name = reader.text()
        duration = None
        if tag != 'abmotion10':
            reader.u32()
            duration = reader.u32()
        if tag == 'abmotion12':
            reader.u32()
        layer_count = reader.byte()
        layers = []
        for _ in range(layer_count):
            layer_tag = reader.tag()
            layer_name = reader.text()
            enabled = reader.byte() != 0
            frame_count = reader.byte() if layer_tag in _QLIE_LAYER_TAGS else reader.u32()
            channel = reader.byte()
            stride = _QLIE_LAYER_STRIDES.get(layer_tag)
            if stride is None and layer_tag == 'ablayer25':
                stride = reader.u32()
            if stride not in (162, 440, 460):
                raise ValueError(f'qlie layer {layer_tag!r} stride {stride} is unsupported')
            frames = []
            for _ in range(frame_count):
                raw = reader.take(stride)
                if layer_tag in ('ablayer15', 'ablayer16', 'ablayer17'):
                    values = _qlie_upgrade_legacy_layer(layer_tag, raw)
                elif stride == 162:
                    values = _qlie_compact_key(raw)
                else:
                    values = [0] * 115
                    words = struct.unpack('<%di' % (stride // 4), raw)
                    values[:len(words)] = list(words)
                if stride < 460 and layer_tag not in (
                        'ablayer15', 'ablayer16', 'ablayer17', 'ablayer24'):
                    if layer_tag == 'ablayer20':
                        values[94], values[95], values[96] = 6, 62, 3
                    if layer_tag != 'ablayer23' and (values[1] & 0xff) in (
                            3, 4, 7, 13, 18, 19):
                        values[97] = values[10]
                        values[10] = 0
                    if layer_tag != 'ablayer23':
                        old = values[94]
                        values[94] = ((3 if old & 1 else 0)
                                      | (4 if old & 2 else 0)
                                      | (8 if old & 4 else 0))
                    if (values[1] & 0xff) in (20, 21):
                        values[103] = 50
                frames.append(values)
            if stride < 460:
                _qlie_finish_layer_frames(layer_tag, channel, frames)
            layers.append({
                'tag': layer_tag, 'name': layer_name, 'enabled': enabled,
                'channel': channel, 'frames': frames,
            })
        motions.append({'name': motion_name, 'duration': duration, 'layers': layers})
    if reader.at != len(data):
        raise ValueError(f'qlie metadata trailing bytes at {reader.at}/{len(data)}')
    return {'name': name, 'size': size, 'depth': depth, 'external': external,
            'scale': scale, 'motions': motions}


def _qlie_abmp_animation_payload(raw):
    at = 16
    total = len(raw)
    while at < total:
        tag = raw[at:at + 16].split(b'\0', 1)[0]
        at += 16
        if tag.startswith(b'abdata'):
            size = struct.unpack_from('<I', raw, at)[0]
            return raw[at + 4:at + 4 + size]
        count = raw[at]
        at += 1
        for _ in range(count):
            subtag = raw[at:at + 16].split(b'\0', 1)[0]
            at += 16
            name_len = struct.unpack_from('<H', raw, at)[0]
            at += 2 + name_len
            if subtag in (b'absnddat11', b'abimgdat11', b'abimgdat13', b'abimgdat14'):
                hash_len = struct.unpack_from('<H', raw, at)[0]
                at += 2 + hash_len
            at += 1
            if subtag == b'abimgdat14':
                at += 76
            if subtag == b'abimgdat13':
                at += 12
            size = struct.unpack_from('<I', raw, at)[0]
            at += 4 + size
    raise ValueError('qlie ABMP container has no abdata payload')


def _qlie_abmp_members(blob):
    members = {}
    for record in render_evidence._qlie_abmp_images(blob):
        if record['kind'] == 6 and record['bytes']:
            for sub in render_evidence._qlie_abmp_images(record['bytes']):
                if sub['kind'] in (1, 2, 3) and sub['bytes']:
                    members.setdefault(record['name'].lower(), sub['bytes'])
        elif record['kind'] in (1, 2, 3) and record['bytes']:
            members.setdefault(record['name'].lower(), record['bytes'])
    return members


def _qlie_animation_value(value, external):
    if 0x10000000 <= value <= 0x1000001f:
        return external[value - 0x10000000]
    if 0x10000100 <= value <= 0x1000011f:
        return float(value - 0x10000100) + 1.0
    return float(value)


def _qlie_title_alternate(game_dir):
    root, _packs, _resources, locators, _bounds = render_evidence._qlie_scan(game_dir)
    key_material = render_evidence._qlie_key_material(root)
    candidates = render_evidence._qlie_title_candidates(locators)
    if not candidates:
        raise ValueError('qlie: no title candidate locator')
    locator = candidates[0]
    if locator['pack'] is not None:
        raw = render_evidence._qlie_entry_payload(
            locator['pack'], locator['entry'], locator['seed'],
            locator['entries'], key_material)
    else:
        raw = Path(locator['path']).read_bytes()
    if raw[:4] != b'abmp':
        raise ValueError('qlie: title candidate is not an ABMP container')
    meta_payload = _qlie_abmp_animation_payload(raw)
    meta_size = struct.unpack_from('<I', meta_payload, 8)[0]
    animation = _qlie_parse_animation(
        qlie_localization._decompress(meta_payload, meta_size))
    members = _qlie_abmp_members(raw)
    back = members.get('back')
    if back is None or not animation['motions']:
        raise ValueError('qlie: ABMP title container has no Back member/motion')
    motion = next(
        (item for item in animation['motions']
         if any(layer['name'].lower() == 'back' for layer in item['layers'])),
        animation['motions'][0])
    anim_w, anim_h = animation['size']
    external = [animation['external'][i] * animation['scale'][i] for i in range(32)]
    back_decoded = render_evidence.decode_image(back)
    width, height, bpp, pixels = back_decoded['image']
    canvas = [[0.0, 0.0, 0.0] for _ in range(width * height)]
    for y in range(height):
        for x in range(width):
            sx = x
            sy = y
            offset = (sy * width + sx) * bpp
            canvas[y * width + x] = [
                float(pixels[offset]), float(pixels[offset + 1]), float(pixels[offset + 2])]
    settle_time = 10000
    for layer in motion['layers']:
        if not layer['enabled'] or layer['name'].lower() == 'back':
            continue
        frame = None
        for item in layer['frames']:
            if item[0] <= settle_time:
                frame = item
        if frame is None and layer['frames']:
            frame = layer['frames'][0]
        if frame is None or (frame[1] & 0xff) == 0:
            continue
        member = members.get(layer['name'].lower())
        if not member:
            continue
        decoded = render_evidence.decode_image(member)
        iw, ih, ibpp, idata = decoded['image']
        pos_x = _qlie_animation_value(frame[33], external)
        pos_y = _qlie_animation_value(frame[34], external)
        scale_x = _qlie_animation_value(frame[36], external) / 100.0
        scale_y = _qlie_animation_value(frame[37], external) / 100.0
        anchor_x = int(round(iw * _qlie_animation_value(frame[28], external) / 100.0))
        anchor_y = int(round(ih * _qlie_animation_value(frame[29], external) / 100.0))
        left = pos_x - anchor_x * scale_x
        top = pos_y - anchor_y * scale_y
        alpha_layer = _qlie_animation_value(frame[49], external) / 255.0
        if alpha_layer <= 0 or scale_x <= 0 or scale_y <= 0:
            continue
        for ty in range(height):
            cy = (ty + 0.5) * anim_h / height
            if cy < top or cy >= top + ih * scale_y:
                continue
            for tx in range(width):
                cx = (tx + 0.5) * anim_w / width
                if cx < left or cx >= left + iw * scale_x:
                    continue
                ux = int((cx - left) / scale_x)
                uy = int((cy - top) / scale_y)
                if ux < 0 or ux >= iw or uy < 0 or uy >= ih:
                    continue
                offset = (uy * iw + ux) * ibpp
                alpha = (idata[offset + 3] / 255.0 * alpha_layer) if ibpp == 4 else alpha_layer
                if alpha <= 0:
                    continue
                pixel = canvas[ty * width + tx]
                pixel[0] = pixel[0] * (1 - alpha) + idata[offset] * alpha
                pixel[1] = pixel[1] * (1 - alpha) + idata[offset + 1] * alpha
                pixel[2] = pixel[2] * (1 - alpha) + idata[offset + 2] * alpha
    rgb = bytes(max(0, min(255, int(round(value)))) for pixel in canvas for value in pixel)
    return render_evidence._encode_png_rgb(width, height, rgb)


def _attach_qlie_title_alternate(expected_assets, game_dir):
    spec = (expected_assets or {}).get('assets', {}).get('title-background')
    if not isinstance(spec, dict):
        return None
    try:
        alternate = _qlie_title_alternate(game_dir)
    except (render_evidence.RenderEvidenceError, ValueError, struct.error,
            KeyError, OSError, RuntimeError) as error:
        print(f'  [qlie] title composite alternate unavailable: {error}', flush=True)
        return None
    if alternate:
        spec.setdefault('alternates', []).append(alternate)
    return alternate


def rgss_steps(engine):
    """RGSS1/2/3 五平面步骤构造：真机样本坐标/通道未实测处记具名缺口。"""
    reason = f'{engine} 真机样本坐标与键位尚未实测（合成夹具仅覆盖统一 TSV 证据链）'
    translation_reason = f'{engine} 运行时翻译通道尚未实测（合成夹具阶段）'
    steps = [
        control_step('up', None, reason=reason),
        control_step('down', None, reason=reason),
        control_step('left', None, reason=reason),
        control_step('right', None, reason=reason),
        control_step('escape', None, reason=reason),
        control_step('enter', None, reason=reason),
        control_step('cancel', None, reason=reason),
        Step('menu-open', '菜单面 RGSS 标题菜单', None, plane='menu',
             context='标题', gap=f'{engine} 真机标题菜单坐标尚未实测'),
        translation_step('translate-title', '标题', reason=translation_reason),
        translation_step('translate-menu', '菜单文案', reason=translation_reason),
        translation_step('translate-scene', '场景内文本', reason=translation_reason),
        Step('play-crossing', '游玩面 RGSS 场景切换', None, plane='play',
             context='游玩', gap=f'{engine} 真机场景切换尚未实测'),
        audio_step(),
    ]
    return steps


RGSS_DELIVERY_SPEC = {
    'rgss1': {
        'name': 'RGSS1',
        'package': 'com.pc2android.rgss1',
        'engine': 'rgss1',
        'archive': 'Game.rgssad',
        'data_suffix': '.rxdata',
        'steps': rgss_steps('rgss1'),
    },
    'rgss2': {
        'name': 'RGSS2',
        'package': 'com.pc2android.rgss2',
        'engine': 'rgss2',
        'archive': 'Game.rgss2a',
        'data_suffix': '.rvdata',
        'steps': rgss_steps('rgss2'),
    },
    'rgss3': {
        'name': 'RGSS3',
        'package': 'com.pc2android.rgss3',
        'engine': 'rgss3',
        'archive': 'Game.rgss3a',
        'data_suffix': '.rvdata2',
        'steps': rgss_steps('rgss3'),
    },
}


def rgss_delivery_evidence(engine, source, artifact, out_dir, **kwargs):
    """RGSS 统一 TSV 证据产出：委托 tools/rgss3_runtime_evidence.py 统一写入器。"""
    if engine not in RGSS_DELIVERY_SPEC:
        raise ValueError(f'unknown RGSS delivery engine: {engine}')
    return rgss_evidence_tool.write_unified_tsv_evidence(
        source=source, artifact=artifact, out_dir=out_dir, engine=engine, **kwargs)


def rgss_delivery_gate(engine, out_dir, artifact_sha=None, source=None):
    """RGSS 统一 TSV 门禁辅助：runtime-evidence + 帧/资源 TSV 绑定校验。"""
    if engine not in RGSS_DELIVERY_SPEC:
        raise ValueError(f'unknown RGSS delivery engine: {engine}')
    return rgss_evidence_tool.verify_unified_tsv_evidence(
        out_dir, engine, artifact_sha=artifact_sha, game_dir=source)


def _load_godot_backend():
    global _godot_backend_module
    if _godot_backend_module is None:
        _godot_backend_module = load_module(
            'pc2android_godot_backend_module', SCRIPTS / 'godot_backend.py')
    return _godot_backend_module


_godot_backend_module = None


def godot_steps():
    reason = 'godot 真机样本坐标与键位尚未实测（合成夹具仅覆盖统一 TSV 证据链）'
    translation_reason = 'godot 运行时翻译通道尚未实测（合成夹具阶段）'
    steps = [
        control_step('up', None, reason=reason),
        control_step('down', None, reason=reason),
        control_step('left', None, reason=reason),
        control_step('right', None, reason=reason),
        control_step('escape', None, reason=reason),
        control_step('enter', None, reason=reason),
        control_step('cancel', None, reason=reason),
        Step('menu-open', '菜单面 Godot 标题菜单', None, plane='menu',
             context='标题', gap='godot 真机标题菜单坐标尚未实测'),
        translation_step('translate-title', '标题', reason=translation_reason),
        translation_step('translate-menu', '菜单文案', reason=translation_reason),
        translation_step('translate-scene', '场景内文本', reason=translation_reason),
        Step('play-crossing', '游玩面 Godot 场景切换', None, plane='play',
             context='游玩', gap='godot 真机场景切换尚未实测'),
        audio_step(),
    ]
    return steps


GODOT_DELIVERY_SPEC = {
    'godot': {
        'name': 'Godot',
        'engine': 'godot',
        'steps': godot_steps(),
    },
}


def godot_delivery_evidence(source, artifact, out_dir, **kwargs):
    backend = _load_godot_backend().GodotBackend()
    return backend.write_unified_evidence(
        source=source, artifact=artifact, out_dir=out_dir, **kwargs)


def godot_delivery_gate(out_dir, artifact_sha=None, source=None):
    backend = _load_godot_backend().GodotBackend()
    return backend.verify_unified_evidence(
        out_dir, artifact_sha=artifact_sha, source=source)


def webview_steps(engine):
    reason = f'{engine} 真机样本坐标与键位尚未实测（合成夹具仅覆盖统一 TSV 证据链）'
    translation_reason = f'{engine} 运行时翻译通道尚未实测（合成夹具阶段）'
    return [
        control_step('up', None, reason=reason),
        control_step('down', None, reason=reason),
        control_step('left', None, reason=reason),
        control_step('right', None, reason=reason),
        control_step('escape', None, reason=reason),
        control_step('enter', None, reason=reason),
        control_step('cancel', None, reason=reason),
        Step('menu-open', f'菜单面 {engine} 标题菜单', None, plane='menu',
             context='标题', gap=f'{engine} 真机标题菜单坐标尚未实测'),
        translation_step('translate-title', '标题', reason=translation_reason),
        translation_step('translate-menu', '菜单文案', reason=translation_reason),
        translation_step('translate-scene', '场景内文本', reason=translation_reason),
        Step('play-crossing', f'游玩面 {engine} 场景切换', None, plane='play',
             context='游玩', gap=f'{engine} 真机场景切换尚未实测'),
        audio_step(),
    ]


WEBVIEW_DELIVERY_SPEC = {
    'rmmv': {
        'name': 'RPG Maker MV',
        'engine': 'rmmv',
        'steps': webview_steps('rmmv'),
    },
    'rmmz': {
        'name': 'RPG Maker MZ',
        'engine': 'rmmz',
        'steps': webview_steps('rmmz'),
    },
    'electron': {
        'name': 'Electron',
        'engine': 'electron',
        'steps': webview_steps('electron'),
    },
}

WEBVIEW_RUNTIME_COLUMNS = (
    'engine', 'source_sha', 'artifact_sha', 'installed_sha',
    'audio', 'engine_gaps', 'verdict', 'notes',
)


def _webview_source_digest(source):
    path = Path(source).expanduser().resolve()
    digest = hashlib.sha256()
    if path.is_file():
        digest.update(path.name.encode('utf-8'))
        digest.update(b'\x00')
        with path.open('rb') as handle:
            for block in iter(lambda: handle.read(1 << 20), b''):
                digest.update(block)
        return digest.hexdigest().lower()
    if not path.is_dir():
        raise RuntimeError(f'WebView source not found: {path}')
    for current, directories, files in os.walk(path):
        directories[:] = sorted(
            name for name in directories
            if not name.startswith('.') and name not in ('__pycache__', 'node_modules')
        )
        cur = Path(current)
        for name in sorted(files):
            item = cur / name
            if item.is_symlink() or not item.is_file():
                continue
            rel = item.relative_to(path).as_posix()
            digest.update(rel.encode('utf-8'))
            digest.update(b'\x00')
            with item.open('rb') as handle:
                for block in iter(lambda: handle.read(1 << 20), b''):
                    digest.update(block)
            digest.update(b'\n')
    return digest.hexdigest().lower()


def _webview_synthetic_play_png(width=18, height=12):
    rgb = bytearray()
    for y in range(height):
        for x in range(width):
            rgb.extend((
                24 + ((x * 210) // max(1, width - 1)),
                220 - ((y * 180) // max(1, height - 1)),
                45 + (((x + y * 2) % 3) * 90),
            ))
    return render_evidence._encode_png_rgb(width, height, bytes(rgb))


def _webview_resolve_frame_captures(out_dir, engine, frames):
    captures = []
    for entry in frames:
        if isinstance(entry, dict):
            step = str(entry.get('step') or '').strip()
            frame_ref = entry.get('frame') or entry.get('path')
        else:
            step, frame_ref = entry
            step = str(step).strip()
        if not step or not frame_ref:
            raise RuntimeError(f'{engine}: malformed frame capture entry {entry!r}')
        frame_path = Path(frame_ref)
        if not frame_path.is_absolute():
            frame_path = out_dir / frame_path
        if not frame_path.is_file():
            raise RuntimeError(f'{engine}: frame capture missing: {frame_path}')
        captures.append((step, frame_path))
    return captures


def _webview_build_frame_rows(stage_dir, out_dir, engine, assets, frames):
    generated_files = []
    if frames is None:
        title_spec = (assets.get('assets') or {}).get('title-background')
        if not title_spec or not title_spec.get('bytes'):
            raise RuntimeError(f'{engine}: derived title-background bytes missing')
        title_path = stage_dir / f'{engine}-title.png'
        title_path.write_bytes(title_spec['bytes'])
        play_path = stage_dir / f'{engine}-play-after.png'
        play_path.write_bytes(_webview_synthetic_play_png())
        captures = [('title', title_path), ('play-scene', play_path)]
        generated_files.extend([title_path, play_path])
    else:
        captures = _webview_resolve_frame_captures(out_dir, engine, frames)
    rows = []
    out_resolved = out_dir.resolve()
    stage_resolved = stage_dir.resolve()
    for step, frame_path in captures:
        verdict, score, _detail = render_evidence.evaluate_frame(
            engine, step, frame_path, expected=assets)
        asset_name = (
            render_evidence.title_asset_name(assets, engine)
            if step == 'title' else 'visible'
        )
        parent_resolved = frame_path.parent.resolve()
        if parent_resolved == stage_resolved:
            rel_name = frame_path.name
        elif parent_resolved == out_resolved:
            rel_name = frame_path.name
            staged_copy = stage_dir / frame_path.name
            if not staged_copy.exists():
                shutil.copy2(frame_path, staged_copy)
        else:
            rel_name = str(frame_path)
        rows.append({
            'engine': engine,
            'step': step,
            'frame': rel_name,
            'sha256': render_evidence.sha256_file(frame_path),
            'asset': asset_name,
            'score': round(float(score), 4),
            'verdict': verdict,
        })
    return rows, generated_files


def _format_webview_runtime_manifest(existing_path, row_dict):
    existing = []
    target = Path(existing_path)
    if target.is_file():
        lines = [line for line in target.read_text(encoding='utf-8').splitlines() if line.strip()]
        for line in lines[1:]:
            cols = line.split('\t')
            if cols and cols[0].strip() != row_dict['engine']:
                existing.append(line)
    row_line = '\t'.join(str(row_dict[col]) for col in WEBVIEW_RUNTIME_COLUMNS)
    return '\n'.join(['\t'.join(WEBVIEW_RUNTIME_COLUMNS), *existing, row_line]) + '\n'


def _atomic_write_bytes(target, payload):
    target = Path(target)
    tmp = target.with_name(f'.{target.name}.{os.getpid()}.tmp')
    try:
        tmp.write_bytes(payload)
        os.replace(tmp, target)
    except Exception:
        if tmp.exists():
            tmp.unlink()
        raise
    return target


def _write_webview_runtime_manifest(path, row_dict):
    target = Path(path)
    content = _format_webview_runtime_manifest(target, row_dict)
    return _atomic_write_bytes(target, content.encode('utf-8'))


def _parse_webview_runtime_manifest(manifest_path, engine):
    if not manifest_path.is_file():
        return False, [], False
    lines = [line for line in manifest_path.read_text(encoding='utf-8').splitlines() if line.strip()]
    if not lines:
        return True, [], False
    header = tuple(col.strip() for col in lines[0].split('\t'))
    header_ok = header == WEBVIEW_RUNTIME_COLUMNS
    matches = []
    for line in lines[1:]:
        cols = line.split('\t')
        if cols and cols[0].strip() == engine:
            matches.append(cols)
    return True, matches, header_ok


def _webview_runtime_row(manifest_path, engine):
    exists, matches, header_ok = _parse_webview_runtime_manifest(manifest_path, engine)
    if not exists or not header_ok or len(matches) != 1:
        return None
    return matches[0]


def webview_delivery_evidence(engine, source, artifact, out_dir, *,
                              installed_sha=None, frames=None,
                              observations=None, audio=None,
                              engine_gaps=None, verdict=None, notes=None,
                              allow_synthetic_frames=False):
    if engine not in WEBVIEW_DELIVERY_SPEC:
        raise ValueError(f'unknown WebView delivery engine: {engine}')
    source_root = Path(source)
    artifact_path = Path(artifact)
    if not artifact_path.is_file():
        raise RuntimeError(f'artifact missing: {artifact_path}')
    if installed_sha is None or not str(installed_sha).strip():
        raise RuntimeError(
            'installed_sha is required: pass the measured installed base.apk sha256')
    installed = str(installed_sha).lower().strip()
    if not render_evidence.SHA256_RE.match(installed):
        raise RuntimeError(f'installed_sha expects 64-hex SHA-256: {installed!r}')
    synthetic = bool(allow_synthetic_frames)
    if frames is None and not synthetic:
        raise RuntimeError(
            'frames require real frame captures; '
            'allow_synthetic_frames=True is for no-device synthetic fixtures only')
    if synthetic:
        if audio is None:
            audio = 'non-silent'
        if engine_gaps is None:
            engine_gaps = 0
    audio_value = str(audio).strip() if audio is not None else 'unverified'
    if audio_value not in ('non-silent', 'silent', 'unverified'):
        raise RuntimeError(f'invalid audio observation: {audio_value!r}')
    if engine_gaps is None:
        engine_gaps_value = 'unverified'
    else:
        try:
            gaps_int = int(engine_gaps)
        except (TypeError, ValueError) as exc:
            raise RuntimeError(f'invalid engine_gaps: {engine_gaps!r}') from exc
        if gaps_int < 0:
            raise RuntimeError(f'invalid engine_gaps: {gaps_int}')
        engine_gaps_value = gaps_int
    if observations and not isinstance(observations, dict):
        raise RuntimeError('observations should be a mapping')
    if verdict is not None and verdict not in ('pass', 'fail'):
        raise RuntimeError(f'invalid verdict: {verdict!r}')
    out = Path(out_dir)
    if frames is not None:
        _webview_resolve_frame_captures(out, engine, frames)
    try:
        assets = render_evidence.expected_assets(engine, source_root)
        resources = render_evidence.derive_expected_resources(engine, source_root)
    except render_evidence.RenderEvidenceError as exc:
        raise RuntimeError(f'{engine} evidence derivation failed: {exc}') from exc
    source_sha = _webview_source_digest(source_root)
    artifact_sha = render_evidence.sha256_file(artifact_path)

    with tempfile.TemporaryDirectory(prefix=f'webview-ev-{engine}-') as stage_tmp:
        stage = Path(stage_tmp)
        try:
            frame_rows, generated_files = _webview_build_frame_rows(
                stage, out, engine, assets, frames)
            stage_frames_manifest = render_evidence.write_frames_manifest(
                stage / f'delivery-frames-{engine}.tsv', frame_rows,
                engine=engine, artifact_sha=artifact_sha)
            audio_records = (
                [{'non_silent': True, 'open_error': ''}]
                if audio_value == 'non-silent' else []
            )
            observations_doc = {
                'frames': frame_rows,
                'audio': {'records': audio_records, 'errors': []},
                'translation': (
                    [{'step': 'translate-title', 'state': 'passed',
                      'counts': {'matched': 1, 'missed': 0, 'missing_glyphs': 0}}]
                    if synthetic else []
                ),
                'video': [],
                'substitutions': [],
            }
            if observations:
                for key, value in observations.items():
                    if key in ('frames', 'audio'):
                        continue
                    observations_doc[key] = value
            resource_rows, inventory_source = render_evidence.build_resource_manifest_rows(
                engine, resources, observations_doc)
            if inventory_source != 'derived':
                raise RuntimeError(
                    f"expected inventory_source='derived' for {engine}, got {inventory_source!r}")
            stage_resources_manifest = render_evidence.write_resources_manifest(
                stage / f'delivery-resources-{engine}.tsv', resource_rows,
                engine=engine, artifact_sha=artifact_sha,
                inventory_source=inventory_source)
            frame_errors = render_evidence.verify_frames_manifest(
                stage_frames_manifest, engine, artifact_sha=artifact_sha)
            resource_errors = render_evidence.verify_resource_manifest(
                stage_resources_manifest, engine, artifact_sha=artifact_sha,
                game_dir=source_root)
        except render_evidence.RenderEvidenceError as exc:
            raise RuntimeError(f'{engine} unified evidence failed: {exc}') from exc
        blockers = list(frame_errors) + list(resource_errors)
        if installed != artifact_sha:
            blockers.append(f'sha-mismatch:{engine}:{artifact_sha}!={installed}')
        if engine_gaps_value != 0:
            blockers.append(f'nonzero-engine-gap:{engine}:{engine_gaps_value}')
        if audio_value != 'non-silent':
            blockers.append(f'audio-not-verified:{engine}:{audio_value}')
        if verdict is None:
            verdict_value = 'pass' if not blockers else 'fail'
        elif verdict == 'pass' and blockers:
            raise RuntimeError(
                'refusing verdict=pass with failing checks: ' + '; '.join(blockers))
        else:
            verdict_value = verdict
        if notes is None:
            inventory = resources.get('inventory') or {}
            counts = ','.join(
                f"{kind}={int((inventory.get(kind) or {}).get('count', 0))}"
                for kind in ('image', 'audio', 'video', 'font'))
            notes = f'unified-tsv derived({counts})'
        notes_text = str(notes).replace('\t', ' ').replace('\n', ' ').strip()
        if synthetic and 'synthetic_fixture' not in notes_text:
            notes_text = (f'{notes_text};synthetic_fixture'
                          if notes_text else 'synthetic_fixture')
        runtime_content = _format_webview_runtime_manifest(
            out / 'runtime-evidence.tsv',
            {
                'engine': engine,
                'source_sha': source_sha,
                'artifact_sha': artifact_sha,
                'installed_sha': installed,
                'audio': audio_value,
                'engine_gaps': engine_gaps_value,
                'verdict': verdict_value,
                'notes': notes_text,
            })
        frames_bytes = stage_frames_manifest.read_bytes()
        resources_bytes = stage_resources_manifest.read_bytes()
        generated_payloads = [(path.name, path.read_bytes()) for path in generated_files]

        out.mkdir(parents=True, exist_ok=True)
        for name, payload in generated_payloads:
            _atomic_write_bytes(out / name, payload)
        frames_manifest = _atomic_write_bytes(
            out / f'delivery-frames-{engine}.tsv', frames_bytes)
        resources_manifest = _atomic_write_bytes(
            out / f'delivery-resources-{engine}.tsv', resources_bytes)
        runtime_path = _atomic_write_bytes(
            out / 'runtime-evidence.tsv', runtime_content.encode('utf-8'))

    return {
        'engine': engine,
        'source_sha': source_sha,
        'artifact_sha': artifact_sha,
        'installed_sha': installed,
        'verdict': verdict_value,
        'blockers': blockers,
        'frames_manifest': str(frames_manifest),
        'resources_manifest': str(resources_manifest),
        'runtime_manifest': str(runtime_path),
    }


def webview_delivery_gate(engine, out_dir, artifact_sha=None, source=None):
    if engine not in WEBVIEW_DELIVERY_SPEC:
        raise ValueError(f'unknown WebView delivery engine: {engine}')
    base = Path(out_dir)
    manifest = base / 'runtime-evidence.tsv'
    blockers = []
    exists, rows, header_ok = _parse_webview_runtime_manifest(manifest, engine)
    if not exists:
        blockers.append(f'missing-runtime-evidence:{engine}')
    else:
        if not header_ok:
            blockers.append(f'malformed-runtime-evidence:{engine}:header')
        if not rows:
            blockers.append(f'engine-not-bound:{engine}')
        else:
            if len(rows) > 1:
                blockers.append(f'duplicate-runtime-evidence:{engine}')
            expected_src = _webview_source_digest(source) if source is not None else None
            for row in rows:
                if len(row) < len(WEBVIEW_RUNTIME_COLUMNS):
                    blockers.append(f'malformed-runtime-evidence:{engine}')
                    continue
                src_sha = row[1].strip().lower()
                if not render_evidence.SHA256_RE.match(src_sha):
                    blockers.append(f'malformed-runtime-evidence:{engine}:source_sha')
                if expected_src is not None and src_sha != expected_src:
                    blockers.append(f'source-sha-mismatch:{engine}:{src_sha}!={expected_src}')
                art_sha = row[2].strip().lower()
                inst_sha = row[3].strip().lower()
                if not render_evidence.SHA256_RE.match(art_sha):
                    blockers.append(f'malformed-runtime-evidence:{engine}:artifact_sha')
                if not render_evidence.SHA256_RE.match(inst_sha):
                    blockers.append(f'malformed-runtime-evidence:{engine}:installed_sha')
                if art_sha != inst_sha:
                    blockers.append(f'sha-mismatch:{engine}:{art_sha}!={inst_sha}')
                if artifact_sha is not None and art_sha != str(artifact_sha).lower():
                    blockers.append(
                        f'runtime-artifact-sha-mismatch:{engine}:{art_sha}!={str(artifact_sha).lower()}')
                if row[4].strip() != 'non-silent':
                    blockers.append(f'audio-not-verified:{engine}:{row[4].strip()}')
                if row[5].strip() != '0':
                    blockers.append(f'nonzero-engine-gap:{engine}:{row[5].strip()}')
                if row[6].strip() != 'pass':
                    blockers.append(f'verdict-not-pass:{engine}:{row[6].strip()}')
    blockers.extend(pc2android.evaluate_render_evidence_bound(manifest, engine, base))
    blockers.extend(pc2android.evaluate_resource_evidence_bound(
        manifest, engine, base, game_dir=source))
    deduped = []
    for item in blockers:
        if item not in deduped:
            deduped.append(item)
    return deduped


DELIVERY = {
    'aoi': {
        'name': 'Dragon',
        'package': 'com.pc2android.dragon',
        'game': AOI_GAME,
        'adapter': 'crates/crysirror-aoi/src/adapter.rs',
        'observe': 600,
        # 标题帧 = `tit_a00.iph` 顶段天空（720x1080 居中，静态）。
        'title': 'frame',
        'steps': aoi_steps(),
    },
    'pasture': {
        'name': '被隔离的人们',
        'package': 'com.pc2android.prison',
        'game': ENGINE_SPECS['prison'].game,
        'adapter': 'crates/crysirror-pasture/src/adapter.rs',
        'observe': ENGINE_SPECS['prison'].observe,
        # 08.14 draws the title (pic\title.tad, five items at y=238+85i, hit
        # x in [902,1152]); the first item starts the campaign (begin_day).
        'title': 'frame',
        'steps': pasture_steps(),
    },
    'srpgstudio': {
        'name': '新説魔法少女',
        'package': 'com.pc2android.srpgstudio',
        'game': ENGINE_SPECS['srpgstudio'].game,
        'adapter': 'crates/crysirror-srpgstudio/src/adapter.rs',
        'observe': ENGINE_SPECS['srpgstudio'].observe,
        'title': 'frame',
        'steps': srpgstudio_steps(),
    },
    'artemis': {
        'name': '七人の孕女',
        'package': 'com.pc2android.artemis',
        'game': ENGINE_SPECS['artemis'].game,
        'adapter': 'crates/crysirror-artemis/src/adapter.rs',
        'observe': ENGINE_SPECS['artemis'].observe,
        'title': 'frame',
        'steps': artemis_steps(),
    },
    'bishop': {
        'name': '黒の教室',
        'package': 'com.pc2android.bishop',
        'game': ENGINE_SPECS['bishop'].game,
        'adapter': 'crates/crysirror-bishop/src/adapter.rs',
        'observe': ENGINE_SPECS['bishop'].observe,
        'title': 'frame',
        # 标题 读取 列首个槽：设备上先由 harness 用 run-as 写入 schema-1 夹具
        # （`bishop_save_bytes`），不新增游戏数据、不改被测包。
        'fixture': bishop_write_fixture,
        'steps': bishop_steps(),
    },
    'willplus': {
        'name': '九人',
        'package': 'com.pc2android.willplus',
        'game': _resolve_willplus_game(),
        'adapter': 'crates/crysirror-willplus/src/adapter.rs',
        'observe': 600,
        'title': 'frame',
        'steps': willplus_steps(),
    },
    'qlie': {
        'name': '上老王论坛当老王-催眠游戏',
        'package': 'com.pc2android.qlie',
        'game': _resolve_qlie_game(),
        'adapter': 'crates/crysirror-qlie/src/adapter.rs',
        'observe': 900,
        'title': 'frame',
        'steps': qlie_steps(),
    },
    'krkr': {
        'name': '膣内の異物',
        'package': 'com.pc2android.krkr',
        'game': _resolve_krkr_game(),
        'adapter': 'crates/crysirror-krkr/src/adapter.rs',
        'observe': 900,
        'title': 'frame',
        'steps': krkr_steps(),
    },
}


def delivery_evidence(engine):
    """Evidence directory per engine; the default is the one the run reports.

    `/tmp` (not `tempfile.gettempdir()`, which is the per-user TMPDIR on macOS) so the
    archived path in the completion report and the path a fix leaf reopens agree.
    """
    path = Path(os.environ.get('PC2A_DELIVERY_DIR') or f'/tmp/p2a-delivery-{engine}')
    path.mkdir(parents=True, exist_ok=True)
    return path


def preserved_source(evidence, apk_path, test):
    """预构建件复用其构建轮的 source 归档。

    runtime-evidence 要求归档 mtime 早于产物；预构建轮重打 tar 会把同轮产物
    误判为「过时件」。复用只在证据链实证时成立：证据目录记录的 artifact 摘要
    必须等于本件，否则具名失败，不猜来源、不补时间戳。
    """
    record = evidence / 'delivery-evidence.tsv'
    archive = evidence / 'crysirror-source.tar'
    test.assertTrue(record.is_file(),
                    f'预构建件缺少构建轮证据目录（{record} 不存在）：无法绑定 source；'
                    '请把 PC2A_DELIVERY_DIR 指向原构建轮证据目录，或轮内重建')
    rows = [line.split('\t') for line in
            record.read_text(encoding='utf-8').splitlines()[1:] if line]
    recorded = {row[0]: row[2] for row in rows if len(row) >= 3}
    test.assertEqual(recorded.get('artifact'), sha256(apk_path),
                     f'预构建件 sha256 与 {record} 记录的构建产物不符：该证据目录属于别的产物')
    test.assertTrue(archive.is_file(), f'构建轮证据缺 source 归档：{archive}')
    listing = subprocess.check_output(['tar', '-tf', str(archive)], text=True, timeout=300)
    return Path(pc2android.ensure_crysirror_source()), archive, listing


def l10n_faces(path, engine):
    """The three face slots from the operator's 09.4 face map.

    Reuses `test_localization_delivery`'s parser (title/menu/scene; a gap face stands
    on its `substitute`), so the delivery build and the 09.4 gate translate the same
    rows. A map without this engine fails by name: quietly building an untranslated
    APK would turn the translation plane into an unobservable zero.
    """
    document = load_faces(path)
    spec = document.get(engine)
    if not isinstance(spec, dict):
        raise ValueError(f'{path} 没有 {engine} 的面条目：{FACES_ENV} 必须是 09.4 faces JSON')
    return three_faces(engine, spec)


def l10n_export_command(source, engine, exported):
    """`--export-table` call: read the originals, write the template outside the tree."""
    return [sys.executable, str(SCRIPT), '--engine', 'crysirror', '--source', str(source),
            '--localization-engine', engine, '--export-table', str(exported)]


def l10n_build_command(name, package, source, out, engine):
    """`build_apk`'s command plus the 09.4 translation pair.

    `test_engine_onboarding.build_apk` carries no localization flags and that module
    is out of this task's write scope, so only the translated build needs this copy;
    the plain build keeps calling `build_apk` unchanged.
    """
    return [sys.executable, str(SCRIPT), '--engine', 'crysirror', '--source', str(source),
            '--out', str(out), '--name', name, '--application-id', package,
            '--localization-engine', engine, '--localization-source', 'workbook', '--fresh']


def hymt3_build_command(name, package, source, out, engine):
    """正式机翻路线：全表经本地 Hy-MT3 1.8B 翻译，构建期写覆盖产物。

    （owner 口径 2026-12-10：正式 pc2and 自动化流程翻译与打包。）与 workbook
    路线的区别只是 `--localization-source hymt3`——不再需要预先填好的面表，
    三处观测点由机器译文覆盖；`--localization-engine` 与 hymt3 对五引擎放行。
    """
    cmd = [sys.executable, str(SCRIPT), '--engine', 'crysirror', '--source', str(source),
           '--out', str(out), '--name', name, '--application-id', package,
           '--localization-source', 'hymt3', '--fresh']
    # willplus 与 qlie 由游戏目录布局自动识别，不传 --localization-engine
    if engine not in ('willplus', 'qlie'):
        cmd.extend(['--localization-engine', engine])
    hymt3_cache = os.environ.get('PC2A_HYMT3_CACHE')
    if hymt3_cache:
        cmd.extend(['--hymt3-cache', hymt3_cache])
    return cmd


def hymt3_build_apk(name, package, source, evidence, log, engine):
    """The formal machine-translation build; same log and out shape."""
    out = build_out(evidence)
    command = hymt3_build_command(name, package, source, out, engine)
    result = subprocess.run(command, capture_output=True, text=True, timeout=21600)
    log.write_text(f'$ {" ".join(command)}\n\n[stdout]\n{result.stdout}\n[stderr]\n{result.stderr}\n',
                   encoding='utf-8')
    return result, out


def mount_l10n_source(game, work, engine, faces_path, log):
    """Clone the game and fill the three face targets where the build finds them.

    Mirrors the 09.4 workbook path: export the standard table from a clone (the
    original game tree is never written; the harness compares its stamp after the
    build), fill the three targets by key, and leave the filled table at the clone
    root as `pc2android-l10n-workbook.tsv`, which `localization_table.find_table`
    picks up by suffix. Returns the clone to build from and the filled faces.
    """
    faces = l10n_faces(faces_path, engine)
    clone = Path(clone_game(game, work))
    exported = work.parent / f'{work.name}-export.tsv'
    command = l10n_export_command(clone, engine, exported)
    result = subprocess.run(command, capture_output=True, text=True, timeout=1800)
    log.write_text(f'$ {" ".join(command)}\n\n[stdout]\n{result.stdout}\n[stderr]\n{result.stderr}\n',
                   encoding='utf-8')
    if result.returncode != 0:
        raise RuntimeError(f'--export-table 失败（exit {result.returncode}，日志 {log}）：'
                           f'{result.stderr.strip()[-800:]}')
    table = localization_table.read_table(exported)
    apply_faces(table, faces)
    localization_table.write_table(clone / WORKBOOK_NAME, table)
    return clone, faces


def build_l10n_apk(name, package, source, evidence, log, engine):
    """The 09.4 workbook build; same log and out shape as `build_apk`."""
    out = build_out(evidence)
    command = l10n_build_command(name, package, source, out, engine)
    result = subprocess.run(command, capture_output=True, text=True, timeout=5400)
    log.write_text(f'$ {" ".join(command)}\n\n[stdout]\n{result.stdout}\n[stderr]\n{result.stderr}\n',
                   encoding='utf-8')
    return result, out


TRANSLATION_TAG = 'P2ATranslation'
# `MainActivity` 的 status 轮询在计数变化时写这一行（tag `P2ATranslation`，未挂载表不写）。
TRANSLATION_COUNTS = re.compile(r'matched=(\d+) missed=(\d+) missing_glyphs=(\d+)')
# 运行时逐 key 首命中行，经 `crysirror-mobile` 的 android_logger 落同一 tag。
TRANSLATION_KEY = re.compile(r'translation: matched (\S+)')
# 构建期回写路线（运行时无覆盖表、logcat 无 P2ATranslation 行）：每条重写路线
# 以 build.log 的真实回写行 + 设备系统字体实测字形覆盖作为翻译面判据。
REWRITE_EVIDENCE = {
    'willplus': (
        re.compile(r'wrote (\d+) localized WS2 scripts across (\d+) Pulltop ARC files'),
        'wrote {0} localized WS2 scripts across {1} Pulltop ARC files（本次构建 build.log：译文在构建期回写 '
        'WS2 进 ARC，运行时无覆盖表、logcat 无 P2ATranslation 行）',
    ),
    'qlie': (
        re.compile(r'wrote (\d+) localized script files into (\S+) \((\d+) bytes\)'),
        'wrote {0} localized script files into {1} ({2} bytes)（本次构建 build.log：译文在构建期回写 '
        'QLIE 脚本进覆盖包，运行时无覆盖表、logcat 无 P2ATranslation 行）',
    ),
    'krkr': (
        re.compile(r'wrote (\d+) localized KAG scripts into (\d+) XP3 archive\(s\)'),
        'wrote {0} localized KAG scripts into {1} XP3 archive(s)（本次构建 build.log：译文在构建期回写 '
        'KAG 脚本进 XP3 归档，运行时无覆盖表、logcat 无 P2ATranslation 行）',
    ),
}


def logcat_window(pid, started):
    """The logcat arguments that bound a read to this run, never the whole buffer.

    The tag buffer accumulates from boot, so an unfiltered `logcat -d -s` can answer
    with an earlier session's lines: the 2026-12-08 round read matched=3 from 20:35
    Aoi lines while this run's session had none. The pid is the strongest bound (the
    `am start` after `pm clear` is a new process, so no line predates it); the run
    start timestamp is the fallback when the process has no pid (restart/crash).
    A missing `started` is a caller bug and fails by name instead of reading all.
    """
    arguments = ['-d']
    if pid:
        arguments.append(f'--pid={pid}')
    elif started is None:
        raise ValueError('logcat_window 缺本次 run 的启动时刻：拒绝读全量缓冲')
    else:
        arguments += ['-T', f'{started:.0f}.000']
    return arguments + ['-s', TRANSLATION_TAG]


def last_translation_counts(device):
    """The latest `P2ATranslation` counter tuple in the live session's log."""
    pid = device.pid()
    if not pid:
        return None
    output = device.run('logcat', '-d', f'--pid={pid}', check=False, timeout=120).stdout
    last = None
    for line in output.splitlines():
        match = TRANSLATION_COUNTS.search(line)
        if match:
            last = tuple(int(value) for value in match.groups())
    return last


def translation_status(device, started):
    """Translation counters and matched keys in this run's window, or `None`.

    Two `P2ATranslation` line kinds carry the whole surface: `MainActivity` polls
    `{"op":"status"}` and, when the counters move, writes `matched=<n> missed=<n>
    missing_glyphs=<n>` (the last such line is the current total); `crysirror-mobile`
    installs an Android logger on the same tag, so the runtime's
    `translation: matched <key>` first-hit lines (`crysirror-runtime/src/translation.rs`,
    budget 1024) arrive as well. The read is bounded to `pidof <package>`, else to
    `started` (`logcat_window`), so a previous session's lines cannot pass this one.
    No line means no table was mounted (or the host predates the wiring): counts stay
    `None`, never a zero, and keys stay empty, never assumed.
    """
    output = device.run('logcat', *logcat_window(device.pid(), started),
                        check=False, timeout=180).stdout
    matched = []
    counts = None
    for line in output.splitlines():
        if TRANSLATION_TAG not in line:
            continue
        key = TRANSLATION_KEY.search(line)
        if key is not None:
            matched.append(key.group(1))
            continue
        found = TRANSLATION_COUNTS.search(line)
        if found is not None:
            counts = dict(zip(('matched', 'missed', 'missing_glyphs'),
                              (int(value) for value in found.groups())))
    if counts is None and not matched:
        return None
    return {'matched': matched, 'counts': counts}


ANDROID_SYSTEM_FONTS = (
    '/system/fonts/NotoSansCJK-Regular.ttc',
    '/system/fonts/Roboto-Regular.ttf',
)


def _unescape_table_cell(cell):
    """Undo `localization_table._escape` (matches crysirror-runtime/src/translation.rs)."""
    out = []
    idx = 0
    length = len(cell)
    while idx < length:
        ch = cell[idx]
        if ch == '\\' and idx + 1 < length:
            nxt = cell[idx + 1]
            if nxt == 't':
                out.append('\t')
                idx += 2
                continue
            if nxt == 'r':
                out.append('\r')
                idx += 2
                continue
            if nxt == 'n':
                out.append('\n')
                idx += 2
                continue
            if nxt == '\\':
                out.append('\\')
                idx += 2
                continue
        out.append(ch)
        idx += 1
    return ''.join(out)


def _parse_sfnt_face0_cmap(font_path):
    """Return Unicode codepoints mapped to non-zero glyph IDs in SFNT/TTC face 0.

    Matches CrySirror Android's `TextSystem::add_font` (face_index=0) and
    `crysirror-runtime/src/translation.rs::missing_glyphs` (`glyph_id != 0`).
    """
    data = Path(font_path).read_bytes()
    if len(data) < 12:
        raise ValueError(f'font too short: {font_path}')
    offset = 0
    if data[:4] == b'ttcf':
        if len(data) < 16:
            raise ValueError(f'truncated TTC header: {font_path}')
        num_fonts = struct.unpack_from('>I', data, 8)[0]
        if num_fonts == 0:
            raise ValueError(f'empty TTC: {font_path}')
        offset = struct.unpack_from('>I', data, 12)[0]
    _sfnt_ver, num_tables = struct.unpack_from('>IH', data, offset)
    cmap_off = None
    for idx in range(num_tables):
        tag, _chk, toff, _tlen = struct.unpack_from('>4sIII', data, offset + 12 + idx * 16)
        if tag == b'cmap':
            cmap_off = toff
            break
    if cmap_off is None:
        raise ValueError(f'font missing cmap table: {font_path}')
    _ver, num_sub = struct.unpack_from('>HH', data, cmap_off)
    chosen = None
    for idx in range(num_sub):
        pid, eid, soff = struct.unpack_from('>HHI', data, cmap_off + 4 + idx * 8)
        sub = cmap_off + soff
        fmt = struct.unpack_from('>H', data, sub)[0]
        if fmt == 12 and ((pid == 3 and eid == 10) or pid == 0):
            chosen = (12, sub)
            break
        if fmt == 4 and ((pid == 3 and eid == 1) or pid == 0) and chosen is None:
            chosen = (4, sub)
    if chosen is None:
        raise ValueError(f'font missing Unicode format 4/12 cmap: {font_path}')
    covered = set()
    fmt, sub = chosen
    if fmt == 12:
        ngroups = struct.unpack_from('>I', data, sub + 12)[0]
        for idx in range(ngroups):
            start_c, end_c, start_gid = struct.unpack_from('>III', data, sub + 16 + idx * 12)
            for cp in range(start_c, end_c + 1):
                if start_gid + (cp - start_c) != 0:
                    covered.add(cp)
    else:
        seg_count = struct.unpack_from('>H', data, sub + 6)[0] // 2
        end_off = sub + 14
        start_off = end_off + 2 * seg_count + 2
        delta_off = start_off + 2 * seg_count
        range_off = delta_off + 2 * seg_count
        for idx in range(seg_count):
            end_c = struct.unpack_from('>H', data, end_off + 2 * idx)[0]
            start_c = struct.unpack_from('>H', data, start_off + 2 * idx)[0]
            delta = struct.unpack_from('>h', data, delta_off + 2 * idx)[0]
            ro = struct.unpack_from('>H', data, range_off + 2 * idx)[0]
            if start_c == 0xFFFF and end_c == 0xFFFF:
                continue
            for cp in range(start_c, end_c + 1):
                if ro == 0:
                    gid = (cp + delta) & 0xFFFF
                else:
                    idx_off = range_off + 2 * idx + ro + 2 * (cp - start_c)
                    gid = struct.unpack_from('>H', data, idx_off)[0]
                    if gid != 0:
                        gid = (gid + delta) & 0xFFFF
                if gid != 0:
                    covered.add(cp)
    return covered


def _audit_rewrite_missing_glyphs(device, evidence, build_log_text):
    """Audit real glyph coverage of build-time rewritten translations against device font.

    For engines like WillPlus that rewrite localized scripts directly into game archives
    at build time (without mounting runtime `pc2android-l10n.tsv`), CrySirror Android
    renders text with `crysirror_launch::detect::system_font()` (first present in
    `ANDROID_SYSTEM_FONTS`, face index 0). Pull that real font from `device` and check
    every non-whitespace, non-control character in the build's dumped `*.table.tsv`.
    """
    cache = getattr(device, '_rewrite_glyph_audit_cache', None)
    if cache is not None:
        return cache

    table_path = None
    table_match = re.search(r'\[table\]\s+wrote\s+(.+?\.table\.tsv)', build_log_text)
    if table_match:
        candidate = Path(table_match.group(1).strip())
        if candidate.is_file():
            table_path = candidate
    if table_path is None:
        for directory in (evidence / 'build', evidence):
            if directory.is_dir():
                found = sorted(directory.glob('*.table.tsv'))
                if found:
                    table_path = found[0]
                    break
    if table_path is None:
        result = (None, '未找到构建期译文表 *.table.tsv，无法核验设备字形覆盖')
        setattr(device, '_rewrite_glyph_audit_cache', result)
        return result

    local_font = evidence / '.device-system-font.bin'
    remote_used = None
    for remote in ANDROID_SYSTEM_FONTS:
        if local_font.exists():
            local_font.unlink(missing_ok=True)
        pulled = device.run('pull', remote, str(local_font), check=False, timeout=180)
        if getattr(pulled, 'returncode', 1) == 0 and local_font.is_file() and local_font.stat().st_size > 0:
            remote_used = remote
            break
    if remote_used is None:
        result = (None, f'未能从设备拉取 Android 默认系统字体（{", ".join(ANDROID_SYSTEM_FONTS)}）')
        setattr(device, '_rewrite_glyph_audit_cache', result)
        return result
    try:
        covered = _parse_sfnt_face0_cmap(local_font)
    except (OSError, ValueError, struct.error) as exc:
        result = (None, f'设备字体 {remote_used} cmap 解析失败：{exc}')
        setattr(device, '_rewrite_glyph_audit_cache', result)
        return result
    finally:
        local_font.unlink(missing_ok=True)

    rows = 0
    missing_occ = 0
    missing_samples = []
    seen_missing = set()
    for line in table_path.read_text(encoding='utf-8').splitlines()[1:]:
        cols = line.split('\t')
        if len(cols) < 3:
            continue
        target = _unescape_table_cell(cols[2])
        if not target:
            continue
        rows += 1
        for ch in target:
            cp = ord(ch)
            if ch.isspace() or cp < 0x20 or (0x7F <= cp <= 0x9F):
                continue
            if cp not in covered:
                missing_occ += 1
                if ch not in seen_missing:
                    seen_missing.add(ch)
                    if len(missing_samples) < 8:
                        missing_samples.append(f'{ch}(U+{cp:04X})')
    if rows == 0:
        result = (None, f'构建期译文表 {table_path.name} 无有效译文行')
        setattr(device, '_rewrite_glyph_audit_cache', result)
        return result
    counts = {'matched': rows, 'missed': 0, 'missing_glyphs': missing_occ}
    summary = (f'设备系统字体 {remote_used}（face 0，{len(covered)} 码位）实测核验 '
               f'{table_path.name} 共 {rows} 行译文：missing_glyphs={missing_occ}')
    if missing_samples:
        summary += f'（缺字样本：{", ".join(missing_samples)}）'
    result = (counts, summary)
    setattr(device, '_rewrite_glyph_audit_cache', result)
    return result


AUDIO_OPEN_ERROR = re.compile(
    r'(?:audio|sound|bgm|voice|\bse\b)[^\n]*(?:Open:|is Open|not connected|SubsetStatus::Pending|failed)',
    re.IGNORECASE,
)
AUDIO_PLAY_SIGNAL = re.compile(
    r'(?:PlayAudio|AudioTrack|crysirror_audio|audio_flinger|OPENSL|AAudio|Oboe)',
    re.IGNORECASE,
)
AUDIO_FLINGER_TOKENS = ('active', 'yes', 'music', 'track', 'aaudio', 'oboe', 'pcm', 'fast', 'mixer')


def _flinger_has_active_track(flinger, pid, package):
    pid_re = re.compile(rf'(?<!\d){re.escape(str(pid))}(?!\d)') if pid else None
    for line in flinger.splitlines():
        low = line.lower()
        if pid_re and pid_re.search(line) and any(tok in low for tok in AUDIO_FLINGER_TOKENS):
            return True
        if package and package in line and any(tok in low for tok in AUDIO_FLINGER_TOKENS):
            return True
        if (re.search(r'tracks?\s+of\s+which\s+[1-9]\d*\s+are\s+active', low)
                or re.search(r'active\s+tracks\s*:\s*[1-9]\d*', low)
                or re.search(r'\b[1-9]\d*\s+active\s+tracks\b', low)):
            return True
    return False


def audio_probe_records(device, package, started):
    """Collect real-device audio playback records for `pc2android.evaluate_audio_plane_evidence`."""
    pid = device.pid()
    flinger = device.shell('dumpsys', 'media.audio_flinger', check=False, timeout=60).stdout or ''
    log_args = ['-d', f'--pid={pid}'] if pid else ['-d', '-T', f'{started:.0f}.000']
    logs = device.run('logcat', *log_args, check=False, timeout=60).stdout or ''
    open_errors = []
    for line in logs.splitlines():
        if AUDIO_OPEN_ERROR.search(line):
            open_errors.append(line.strip()[:120])
    active_track = _flinger_has_active_track(flinger, pid, package)
    if not active_track:
        for line in logs.splitlines():
            if AUDIO_PLAY_SIGNAL.search(line) and 'error' not in line.lower() and 'fail' not in line.lower():
                active_track = True
                break
    if open_errors:
        return [{'non_silent': active_track, 'open_error': err} for err in open_errors]
    if active_track:
        return [{'non_silent': True, 'open_error': ''}]
    return [{'non_silent': False, 'open_error': ''}]


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def frame_delta(before, after, budget=20000):
    """Fraction of sampled pixels whose RGB moved more than 24 in total.

    Sampling keeps a 2400x1080 pair cheap; the threshold ignores codec-level noise and
    the sampled fraction is the number the tsv records, not a yes/no.
    """
    width_a, height_a, bpp_a, data_a = frames.read_png(str(before))
    width_b, height_b, bpp_b, data_b = frames.read_png(str(after))
    if (width_a, height_a) != (width_b, height_b):
        return 1.0
    step = max(1, (width_a * height_a) // budget)
    moved = 0
    total = 0
    for index in range(0, width_a * height_a, step):
        offset = index * bpp_a
        total += 1
        other = index * bpp_b
        if (abs(data_a[offset] - data_b[other])
                + abs(data_a[offset + 1] - data_b[other + 1])
                + abs(data_a[offset + 2] - data_b[other + 2])) > 24:
            moved += 1
    return moved / max(1, total)


def rendered(image, mask_rects=()):
    """A drawn frame: not black, or a small real drawn area over black (a HUD line).

    Same criterion as the smoke anchors (`test_engine_onboarding._assert_rendered`), reused
    here because delivery still requires something visible; the extra menu steps are what
    a smoke run never proves. `mask_rects` excludes the host keypad's own pixels: the pad
    is default-visible and would otherwise turn a black game frame into a false pass.
    """
    width, height, bpp, data = image
    mean = frames.frame_mean(image) if not mask_rects else 0.0
    seen = set()
    step = max(1, (width * height) // 4000)
    lit = 0
    total = 0
    channel_sum = 0
    for index in range(0, width * height, step):
        offset = index * bpp
        x, y = index % width, index // width
        if any(x0 <= x < x1 and y0 <= y < y1 for (x0, y0, x1, y1) in mask_rects):
            continue
        total += 1
        pixel = data[offset:offset + 3]
        seen.add(pixel)
        channel_sum += sum(pixel)
        if sum(pixel) > 30:
            lit += 1
    if mask_rects:
        mean = channel_sum / (3 * max(1, total))
    lit_fraction = lit / max(1, total)
    return mean, len(seen), lit_fraction, (mean > frames.BLACK_MEAN
                                           or (len(seen) >= 2 and lit_fraction >= 0.0002))


def region_delta(before, after, rect, budget=8000):
    """frame_delta restricted to one rectangle (x0, y0, x1, y1) in image pixels.

    The modal non-passthrough gate compares the dialogue band before entering
    an overlay and after leaving it: the story line must be the same one. The
    band keeps overlay chrome (menus, bars) out of the number.
    """
    width_a, height_a, bpp_a, data_a = frames.read_png(str(before))
    width_b, height_b, bpp_b, data_b = frames.read_png(str(after))
    if (width_a, height_a) != (width_b, height_b):
        return 1.0
    x0, y0, x1, y1 = rect
    x1 = min(x1, width_a)
    y1 = min(y1, height_a)
    sample = max(1, ((x1 - x0) * (y1 - y0)) // budget)
    moved = 0
    total = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            index = y * width_a + x
            if index % sample:
                continue
            offset = index * bpp_a
            other = index * bpp_b
            total += 1
            if abs(data_a[offset] - data_b[other]) + abs(data_a[offset+1] - data_b[other+1]) \
                    + abs(data_a[offset+2] - data_b[other+2]) > 24:
                moved += 1
    return moved / max(1, total)

def text_bounds(device, label):
    """Centre of an accessibility node whose text contains `label`, or None.

    The game canvas is a SurfaceView (no accessibility nodes); this path exists for host
    layers (status/pause UI) and must not be used to "find" a game menu. `None` keeps the
    step honest: the caller fails by name instead of substituting a coordinate.
    """
    hierarchy = device.ui_hierarchy()
    try:
        root = ElementTree.fromstring(hierarchy.encode('utf-8'))
    except ElementTree.ParseError:
        return None
    for node in root.iter('node'):
        if node.get('package') != device.package:
            continue
        text = (node.get('text') or '').strip()
        if label not in text:
            continue
        match = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds') or '')
        if match:
            left, top, right, bottom = (int(value) for value in match.groups())
            return (left + right) // 2, (top + bottom) // 2
    return None


class TestDeliveryPath(unittest.TestCase):
    """One test per engine; the five are run one after another (one device, one APK)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-delivery-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _online_adb(self):
        if not os.environ.get('PC2A_DEVICE_TEST'):
            self.skipTest('PC2A_DEVICE_TEST 未设置：交付路径验收跳过')
        adb = shutil.which('adb')
        if adb is None:
            self.fail('PC2A_DEVICE_TEST=1 但找不到 adb：有门缺设备是 Fatal，不是 Skip')
        devices = subprocess.run([adb, 'devices'], capture_output=True, text=True, check=True).stdout
        if '\tdevice' not in devices:
            self.fail('PC2A_DEVICE_TEST=1 但 adb devices 无在线设备：有门缺设备是 Fatal')
        return adb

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

    def _pull_installed(self, device, evidence):
        paths = device.shell('pm', 'path', device.package).stdout
        candidates = [line.split(':', 1)[1].strip() for line in paths.splitlines()
                      if line.startswith('package:')]
        base = next((path for path in candidates if path.endswith('base.apk')), None)
        self.assertIsNotNone(base, f'pm path 未返回 base.apk：{paths}')
        target = evidence / 'installed-base.apk'
        device.run('pull', base, str(target), timeout=1800)
        self.assertTrue(target.is_file(), '未取回设备上的 base.apk')
        return target

    def _capture_crash(self, device, evidence, started):
        pid = device.pid()
        excerpt = ''
        if pid:
            excerpt = device.run('logcat', '-d', f'--pid={pid}', check=False, timeout=180).stdout
            (evidence / 'logcat.txt').write_text(excerpt[-200000:], encoding='utf-8')
        crash = device.run('logcat', '-d', '-b', 'crash', '-T', f'{started:.0f}.000',
                           check=False, timeout=120).stdout
        (evidence / 'logcat-crash.txt').write_text(crash[-100000:], encoding='utf-8')
        self.assertNotIn('FATAL EXCEPTION', excerpt, '本进程 logcat 出现 FATAL EXCEPTION')
        self.assertNotIn(f'Process: {device.package}', crash, '崩溃缓冲区有本应用记录')

    def _act(self, device, action):
        """Perform one observed action; returns the human-readable action text."""
        kind = action[0]
        if kind == 'tap':
            x, y = action[1], action[2]
            device.shell('input', 'tap', str(x), str(y))
            return f'tap {x},{y}'
        if kind == 'taps':
            points = action[1]
            texts = []
            for index, (x, y) in enumerate(points):
                if index:
                    time.sleep(TAP_GAP)
                device.shell('input', 'tap', str(x), str(y))
                texts.append(f'{x},{y}')
            return 'taps ' + ' '.join(texts)
        if kind == 'seq':
            texts = []
            for index, sub in enumerate(action[1]):
                if index:
                    time.sleep(TAP_GAP)
                texts.append(self._act(device, sub))
            return 'seq ' + ' + '.join(texts)
        if kind == 'press':
            x, y = action[1], action[2]
            duration = action[3] if len(action) > 3 else 300
            device.shell('input', 'swipe', str(x), str(y), str(x), str(y), str(duration))
            return f'press {x},{y} {duration}ms'
        if kind == 'key':
            if os.environ.get(PAD_ENV):
                pressed = pad_press(device, action[1])
                if pressed:
                    return pressed
            device.shell(*key_command(action[1]))
            return f'keyevent {action[1]}'
        if kind == 'longkey':
            if os.environ.get(PAD_ENV):
                pressed = pad_press(device, action[1], held=True)
                if pressed:
                    return pressed
            device.shell(*key_command(action[1], longpress=True))
            return f'keyevent --longpress {action[1]}'
        if kind == 'text':
            bounds = text_bounds(device, action[1])
            if bounds is None:
                raise LookupError(f'uiautomator 中找不到文本 {action[1]!r} 的可点击节点')
            device.shell('input', 'tap', str(bounds[0]), str(bounds[1]))
            return f'tap-text {action[1]} {bounds[0]},{bounds[1]}'
        if kind == 'restart':
            # 一台一次标题：Bishop 的 开始 与 读取 都在标题上、都会离开标题，场景管理器
            # 没有回标题入口（entry.rs:78-87），同一会话做不完两趟。force-stop + am start
            # 起第二趟；存档挂载在 files/ 下，夹具（bishop_write_fixture 写入）保留。
            device.shell('am', 'force-stop', device.package, check=False)
            device.pad_visible_labels = None
            time.sleep(1.0)
            device.shell('am', 'start', '-W', '-n',
                         ACTIVITY.format(package=device.package), check=False, timeout=300)
            return 'restart (force-stop + am start)'
        raise ValueError(f'未知动作 {action!r}')

    def _title_step(self, device, evidence, boot, spec_title, spec_title_note='',
                    engine='', assets=None, frame_rows=None):
        """Title = a running session with a drawn frame that differs from pre-launch.

        Not a pass for "we got somewhere": the menu steps below are the acceptance. A
        documented black frame or a named stop (Bishop) fails here with its own text,
        which is the honest delivery verdict. Since the material render-evidence gate,
        "drawn" is not enough: srpgstudio's title must match the scene table
        `titleback` asset (`runtime.rts` PoolSet A slot 11 record 0), and every other
        engine's title must at least be visible (not 98% near-black with a few text
        lines, the archived r4_02_title paper pass).
        """
        path = evidence / 'title.png'
        device.screenshot(path)
        image = frames.read_png(str(path))
        mask = (crysirror_pad.pad_rects(image[0], image[1])
                if os.environ.get(PAD_ENV) else ())
        stats = render_evidence.frame_stats(path, mask_rects=mask)
        asset_name = render_evidence.title_asset_name(assets, engine)
        asset_verdict, asset_score, asset_detail = render_evidence.evaluate_frame(
            engine, 'title', path, assets or {}, mask_rects=mask)
        row = {
            'engine': engine,
            'step': 'title',
            'frame': path.name,
            'sha256': sha256(path),
            'asset': asset_name,
            'score': asset_score,
            'verdict': 'failed',
        }
        if frame_rows is not None:
            frame_rows.append(row)

        def failed(message):
            return 'failed', message, ''

        if boot[0] != 'running':
            return failed(f'启动未进入运行态：{boot[0]}：{boot[1]}')
        if spec_title == 'none':
            # A boot frame is not a title screen: the observed HUD-only screen means the
            # player cannot reach any menu, which is the delivery verdict, not a soft pass.
            return failed(spec_title_note)
        before = (evidence / 'screen-before.png').read_bytes()
        if hashlib.sha256(before).hexdigest() == hashlib.sha256(path.read_bytes()).hexdigest():
            return failed('启动后截图与启动前完全相同：没有切到播放器画面')
        mean, colours, lit, drawn = rendered(image, mask_rects=mask)
        detail = (f'{image[0]}x{image[1]} mean={mean:.1f} colours={colours} lit={lit:.5f} '
                  f'dark={stats["dark_fraction"]:.4f}')
        if not drawn:
            return failed(f'标题帧为纯黑无绘制（{detail}）')
        if asset_verdict != 'passed':
            return failed(f'标题帧素材级渲染证据未过（{asset_detail}）；旧判据 {detail}')
        row['verdict'] = 'passed'
        return ('passed', '标题帧已绘制且无失败文本且素材级渲染证据通过',
                f'{detail}；{asset_detail}')

    def _ensure_foreground(self, device, package):
        """Re-assert our activity when another app stole the focus mid-run.

        A foreign session's app replacing our package made the 2026-12-08 Pasture
        r5 enter step read frames that were never ours. One `am start` re-asserts
        focus; a second miss is reported so the caller can mark the step as
        environment interference instead of a product failure.
        """
        for attempt in (1, 2):
            top = device.shell('dumpsys', 'activity', 'activities', check=False).stdout
            if f'{package}/' in top and 'topResumedActivity' in top:
                resumed = next((line for line in top.splitlines()
                                if 'topResumedActivity' in line), '')
                if package in resumed:
                    return True
            device.shell('am', 'start', '-W', '-n', ACTIVITY.format(package=package), check=False, timeout=120)
            time.sleep(2.0)
        return False

    def _press(self, device, spec, step, evidence, name, engine='', frame_rows=None):
        """Bracket one step's action with the before/after screenshots.

        Returns the raw numbers the tsv records (change/ambient as formatted strings plus
        their floats), the post-action failure text and whether the session survived. The
        verdict is `_judge`'s; a gap step keeps these numbers without being judged.
        Frame stats/sha256 are recorded for the material render-evidence manifest; the
        pad overlay is masked out of the near-black fraction when the pad is active.
        """
        before1 = evidence / f'{name}-before1.png'
        before2 = evidence / f'{name}-before2.png'
        after = evidence / f'{name}-after.png'
        device.screenshot(before1)
        # 会话朝向以截图为准：`wm size` 报自然朝向（竖屏 1080x2400），游戏会话是
        # 横屏 2400x1080，虚拟键盘画在会话全屏视图上——按 wm size 点会落错格。
        device.pad_size = tuple(frames.read_png(str(before1))[:2])
        mask_rects = (crysirror_pad.pad_rects(device.pad_size[0], device.pad_size[1])
                      if os.environ.get(PAD_ENV) else ())
        time.sleep(1.0)
        device.screenshot(before2)
        started = time.time()
        counters_before = last_translation_counts(device) if step.counters else None
        action = step.action
        if isinstance(action, tuple) and action and action[0] == 'until':
            # Time-driven content (a Motion engine's animations) auto-advances
            # between presses, so a fixed press count drifts run to run. The
            # `until` form presses the sub-action up to `attempts` times and
            # stops as soon as every `log_probe` substring appears on one
            # adapter line inside this step's window.
            _, sub, attempts = action[:3]
            gap = action[3] if len(action) > 3 else 1.5
            for _ in range(int(attempts)):
                self._act(device, sub)
                time.sleep(gap)
                output = device.run('logcat', *logcat_window(device.pid(), started),
                                    check=False, timeout=180).stdout
                if step.log_probe and any(
                        all(needle in line for needle in step.log_probe)
                        for line in output.splitlines()):
                    break
            action = f'until:{sub[0]}x{attempts}@{gap}'
        else:
            action = self._act(device, step.action)
        time.sleep(step.settle)
        device.screenshot(after)
        ambient_value = frame_delta(before1, before2)
        change_value = frame_delta(before2, after)
        band_change = (region_delta(before2, after, step.story_band)
                       if getattr(step, 'story_band', None) else None)
        before_stats = render_evidence.frame_stats(before2, mask_rects=mask_rects)
        after_stats = render_evidence.frame_stats(after, mask_rects=mask_rects)
        before_sha = sha256(before2)
        after_sha = sha256(after)
        requires_change = not (step.gap or step.counters or step.log_probe
                               or step.bg_edges or getattr(step, 'story_hold', False)
                               or step.check is not None)
        change_zero = (before_sha == after_sha) or (change_value < 1e-6)
        if frame_rows is not None and engine:
            is_play_step = 'play' in [p.strip() for p in step.plane.split(',')]
            after_step_name = (
                f'play-{step.sid}'
                if is_play_step and not step.sid.startswith('play')
                else step.sid
            )
            frame_rows.append({
                'engine': engine, 'step': step.sid, 'frame': before2.name,
                'sha256': before_sha, 'asset': 'visible',
                'score': round(1.0 - before_stats['dark_fraction'], 4),
                'verdict': 'passed' if before_stats['visible'] else 'failed',
            })
            after_verdict = 'passed'
            if not after_stats['visible'] or (requires_change and change_zero):
                after_verdict = 'failed'
            frame_rows.append({
                'engine': engine, 'step': after_step_name, 'frame': after.name,
                'sha256': after_sha, 'asset': 'visible',
                'score': round(1.0 - after_stats['dark_fraction'], 4),
                'verdict': after_verdict,
            })
        log = ''
        if step.bg_edges:
            output = device.run('logcat', *logcat_window(device.pid(),
                                getattr(self, 'run_started', started)),
                                check=False, timeout=180).stdout
            files = set()
            for line in output.splitlines():
                if 'P2ALyc' in line and 'file=' in line:
                    name = line.split('file=', 1)[1].strip()
                    if '/bg/' in name or name.startswith('bg/'):
                        files.add(name)
            log = '|'.join(sorted(files))
        if step.log_probe:
            since = getattr(self, 'run_started', started) \
                if step.log_scope == 'run' else started
            output = device.run('logcat', *logcat_window(device.pid(), since),
                                check=False, timeout=180).stdout
            hits = [line for line in output.splitlines()
                    if all(needle in line for needle in step.log_probe)]
            log = hits[-1] if hits else ''
        return {
            'action': action,
            'counters_before': counters_before,
            'counters_after': last_translation_counts(device) if step.counters else None,
            'ambient_value': ambient_value,
            'change_value': change_value,
            'band_change': band_change,
            'ambient': f'{ambient_value:.4f}',
            'change': f'{change_value:.4f}',
            'failure': status_failure(device.ui_texts()),
            'alive': device.pid() != 0 and spec['package'] in device.focus(),
            'log': log,
            'before_sha': before_sha,
            'after_sha': after_sha,
            'before_stats': before_stats,
            'after_stats': after_stats,
            'after_near_black': after_stats['near_black'],
            'after_near_uniform': after_stats['near_uniform'],
            'change_zero': change_zero,
            'requires_change': requires_change,
        }

    def _judge(self, step, numbers):
        """The pass/fail verdict for one pressed step (never for a gap)."""
        threshold = max(step.min_delta, getattr(step, 'ambient_factor', 3.0) * numbers['ambient_value'])
        if numbers['failure']:
            return 'failed', f'适配器具名停点：{numbers["failure"]}'
        if numbers.get('after_near_black'):
            stats = numbers.get('after_stats') or {}
            return ('failed',
                    f'操作后画面近黑（dark_fraction={stats.get("dark_fraction", "?")} '
                    f'lit_fraction={stats.get("lit_fraction", "?")}）：'
                    '素材级渲染证据不通过')
        if numbers.get('after_near_uniform'):
            return 'failed', '操作后画面近乎均匀（纯色帧）：素材级渲染证据不通过'
        if step.bg_edges:
            sheets = [name for name in numbers.get('log', '').split('|') if name]
            wanted = '' if step.bg_edges is True else str(step.bg_edges)
            if len(sheets) < 2:
                return ('failed',
                        f'整轮日志仅见 {len(sheets)} 个背景 sheet（{numbers.get("log") or "无"}）：'
                        '标题进入后未跨场景')
            if wanted and not any(wanted in name for name in sheets):
                return ('failed',
                        f'背景 sheet 见 {sheets[:4]}，但没有 {wanted}：'
                        '未到达步骤指定的跨场景')
            return ('passed',
                    f'标题进入后跨场景（目标 {wanted or "背景边沿"}）：本轮背景 sheet = {sheets[:4]}')
        if getattr(step, 'story_hold', False):
            band = numbers.get('band_change')
            if band is None:
                return 'failed', '对白带区域差未计算（story_band 缺失）'
            before = numbers.get('counters_before')
            after = numbers.get('counters_after')
            detail = (f'对白带前后差 change={band:.4f}（阈值 {LINE_DELTA}；'
                      f'浮层计数只作旁证 before={before} after={after}）')
            if band >= LINE_DELTA:
                return ('failed',
                        f'浮层未拦住按压：进出浮层前后对白带不一致 {detail}'
                        '（对白前进=红，空白区不得驱动剧情）')
            return ('passed', f'浮层空白非穿透：进出浮层对白一致 {detail}')
        if step.counters:
            before = numbers.get('counters_before')
            after = numbers.get('counters_after')
            if before is None or after is None:
                return 'failed', '翻译计数行不可读（P2ATranslation），按压效果不可观测'
            if getattr(step, 'counters_hold', False):
                if sum(after) > sum(before):
                    return ('failed',
                            f'浮层未拦住按压：底层剧情前进 before={before} after={after}'
                            '（穿透=红，浮层空白区域不得驱动对白）')
                return ('passed',
                        f'浮层空白非穿透：计数保持 before={before} after={after}'
                        '（底层对白未推进）')
            if sum(after) <= sum(before):
                return ('failed',
                        f'按压后翻译计数未动：before={before} after={after}'
                        '（空闲窗实测冻结，未动=按压未被剧情消费）')
            return ('passed',
                    f'按压被剧情消费：计数 before={before} → after={after}'
                    f'（空闲窗冻结，增量即本按压推进的内容）')
        if step.log_probe:
            if not numbers.get('log'):
                return ('failed',
                        f'按压后日志窗内无 {"+".join(step.log_probe)} 行'
                        f'（change={numbers["change_value"]:.4f} 只作记录：动画场景帧差'
                        '无法区分小面积可见性切换）')
            return ('passed',
                    f'日志边沿命中：{numbers["log"].split("crysirror_artemis: ")[-1][:120]}'
                    f'（change={numbers["change_value"]:.4f} 只作记录）')
        if numbers.get('before_sha') and numbers.get('after_sha') \
                and numbers['before_sha'] == numbers['after_sha']:
            return 'failed', '前后截图 sha256 相同：可见状态未变化'
        if numbers.get('change_zero'):
            return 'failed', (f'前后帧变化像素为 0（change={numbers["change_value"]:.4f}）：'
                              '可见状态未变化')
        if numbers['change_value'] < threshold:
            return 'failed', (f'可见状态未按预期变化：change={numbers["change_value"]:.4f} '
                              f'threshold={threshold:.4f}')
        if not numbers['alive']:
            return 'failed', '操作后进程退出/失去前台'
        detail = '可见状态已按预期变化且无失败文本'
        if step.note:
            detail = f'{detail}；{step.note}'
        return 'passed', detail

    def _translation_point(self, device, key, step, evidence, name, started=None, mount='',
                           frame_rows=None, resource_observations=None):
        """One translation observation point: archived frames plus the log probe.

        A pass needs the log to carry the engine's own key (prefix `<engine>:`) with an
        empty glyph count; when the step names `expect`, the key that must be present is
        that face's own record, so another face's hit cannot stand in for it. The
        session-level `missed` total is evidence only: `translation.rs` counts misses
        without naming them, so the matched set is the only per-key evidence (the rule
        `test_localization_delivery.translation_face_failure` already holds), and a miss
        of table-external text (a speaker name, a version string) must not veto a face
        that matched its own record.
        The read is bounded to this run's window
        (`translation_status`), never the whole tag buffer. Anything the log cannot
        prove stays a named gap: the archived before/after pair and its delta are
        evidence that the frame is live, never evidence that the translation landed.
        `mount` names why this build carries no table (an unset `PC2A_L10N_FACES`);
        it is joined with the step's own gap reason so the evidence names every cause.
        """
        before = evidence / f'{name}-before.png'
        after = evidence / f'{name}-after.png'
        device.screenshot(before)
        time.sleep(1.0)
        device.screenshot(after)
        moved = frame_delta(before, after)
        if frame_rows is not None:
            for label, frame_path in (('before', before), ('after', after)):
                stats = render_evidence.frame_stats(frame_path)
                frame_rows.append({
                    'engine': key, 'step': step.sid, 'frame': frame_path.name,
                    'sha256': sha256(frame_path), 'asset': 'visible',
                    'score': round(1.0 - stats['dark_fraction'], 4),
                    'verdict': 'passed' if stats['visible'] else 'failed',
                })
        shots = f'{before.name}/{after.name}'
        probe = translation_status(device, started)
        def observe(state, counts_value):
            if resource_observations is not None:
                resource_observations.append({
                    'step': step.sid, 'state': state, 'counts': counts_value})
            return state

        if probe is None and getattr(step, 'rewrite_probe', False):
            build_log = evidence / 'build.log'
            text = (build_log.read_text(encoding='utf-8', errors='replace')
                    if build_log.is_file() else '')
            rewrite = REWRITE_EVIDENCE.get(key)
            wrote = rewrite[0].search(text) if rewrite is not None else None
            if wrote and int(wrote.group(1)) > 0:
                rewrite_counts, glyph_summary = _audit_rewrite_missing_glyphs(
                    device, evidence, text)
                if rewrite_counts is None or rewrite_counts['missing_glyphs'] > 0:
                    observe('failed', rewrite_counts)
                    return ('failed',
                            f'构建期回写译文已验证写入（{rewrite[1].format(*wrote.groups())}），'
                            f'但设备字形覆盖核验未通过：'
                            f'{glyph_summary}；观测点「{step.translate}」({shots}，live-delta={moved:.4f})',
                            'observe', f'{moved:.4f}', '-')
                observe('passed', rewrite_counts)
                return ('passed',
                        f'构建期回写译文：{rewrite[1].format(*wrote.groups())}；{glyph_summary}；'
                        f'观测点「{step.translate}」的 before/after 已归档（{shots}，live-delta={moved:.4f}），'
                        '判据取构建产物回写证据与设备系统字体实测字形覆盖，不拿像素差冒充译文落位',
                        'observe', f'{moved:.4f}', '-')
            observe('gap', None)
            return ('gap',
                    f'构建日志无 WS2 回写行（{build_log}）：译文是否进包不可证 → 翻译面不可观测；'
                    f'观测点「{step.translate}」的 before/after 已归档（{shots}，live-delta={moved:.4f}）',
                    'observe', f'{moved:.4f}', '-')
        if probe is None:
            reason = '；'.join(value for value in (step.gap, mount) if value) or (
                'logcat 无 P2ATranslation 行：宿主的计数行（matched/missed/missing_glyphs）'
                '与运行时逐 key 首命中行都不可读 → 翻译面不可观测')
            observe('gap', None)
            return ('gap',
                    f'{reason}；观测点「{step.translate}」的 before/after 已归档'
                    f'（{shots}，live-delta={moved:.4f}），像素差只证明画面在动，'
                    '不冒充译文落位',
                    'observe', f'{moved:.4f}', '-')
        hits = [value for value in probe['matched'] if value.startswith(f'{key}:')]
        own = [value for value in hits if step.expect and value.endswith(step.expect)]
        counts = probe['counts']
        shown = (f"matched={counts['matched']} missed={counts['missed']} "
                 f"missing_glyphs={counts['missing_glyphs']}" if counts else
                 'matched=? missed=? missing_glyphs=?（计数行缺失）')
        face = ''
        if step.expect:
            face = f'，本面 key {step.expect} ' + ('已命中' if own else '未命中')
        detail = (f'logcat 翻译计数：{shown}，其中引擎前缀命中 {len(hits)} 个'
                  f'（{", ".join(hits[:3]) or "无"}）{face}（{shots}，live-delta={moved:.4f}）')
        if step.gap:
            observe('gap', counts)
            return 'gap', f'{step.gap}；{detail}', 'observe', f'{moved:.4f}', '-'
        if counts is None:
            observe('gap', None)
            return ('gap', f'{detail}；计数行缺失，missed/missing_glyphs 不可观测，'
                           '不以「未报告」当零', 'observe', f'{moved:.4f}', '-')
        requirement = f'本面 key {step.expect} 命中' if step.expect else '引擎前缀键命中'
        if not hits or counts['missing_glyphs'] or (step.expect and not own):
            observe('failed', counts)
            return ('failed', f'{detail}；观测点「{step.translate}」要求{requirement}、'
                              'missing_glyphs=0（会话级 missed 只入证据，不否决本面）',
                    'observe', f'{moved:.4f}', '-')
        observe('passed', counts)
        return ('passed', f'{detail}；观测点「{step.translate}」译文落位且无缺字',
                'observe', f'{moved:.4f}', '-')

    def _run_delivery(self, key):
        spec = DELIVERY[key]
        adb = self._online_adb()
        game = spec['game']
        if not game.is_dir():
            self.fail(f'{key} 交付验收需要真实游戏目录：{game}')
        self.assertEqual('crysirror', pc2android.detect_engine(game),
                         f'生产 detect_engine 没有把 {key} 路由到 crysirror')
        evidence = delivery_evidence(key)
        before_tree = tree_stamp(game)
        mount = NO_MOUNT
        prebuilt = (os.environ.get(f'PC2A_DELIVERY_APK_{key.upper()}')
                    or os.environ.get('PC2A_DELIVERY_APK'))
        faces_path = os.environ.get(FACES_ENV)
        if faces_path and os.environ.get('PC2A_L10N_HYMT3'):
            self.fail(f'{FACES_ENV} 与 PC2A_L10N_HYMT3 互斥：预填面表与全表机翻只能选一条')
        if prebuilt:
            source, archive, listing = preserved_source(evidence, Path(prebuilt), self)
        else:
            source, archive, listing = snapshot_source(evidence)
        self.assertIn(spec['adapter'], listing,
                      f'源码归档 {archive} 不含 {spec["adapter"]}：CRYSIRROR_SOURCE={source} 不是本次构建的树')
        if prebuilt:
            # 产物合一：正式 pc2and 构建直接进四平面——验收与交付是同一件
            # 产物（owner 口径 2026-12-10）。作废构建分支但保留源码归档：
            # 归档证明本次验收所依据的树，APK= 行按预构建件落盘。
            apk_path = Path(prebuilt)
            self.assertTrue(apk_path.is_file(), f'PC2A_DELIVERY_APK 不存在：{apk_path}')
            apk = apk_path
            mount = f'PC2A_DELIVERY_APK={apk_path}（预构建正式件，未在本次轮内构建）'
            print(f'prebuilt artifact: {apk}')
            result = None
            out = apk.parent
        elif faces_path:
            # 09.4 译文构建：克隆树里放填好的标准表，构建命令带 --localization-engine /
            # --localization-source workbook；挂在克隆上，原始游戏树零改写（末尾树戳比对）。
            try:
                build_source, faces = mount_l10n_source(
                    game, self.tmp / f'{key}-l10n-source', key, Path(faces_path),
                    evidence / 'export.log')
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
                self.fail(f'{FACES_ENV}={faces_path} 的译文挂载准备失败：{error}')
            result, out = build_l10n_apk(spec['name'], spec['package'], build_source,
                                         evidence, evidence / 'build.log', key)
            self.assertEqual(
                0, result.returncode,
                f'译文版 APK 构建失败（完整日志 {evidence / "build.log"}）：\n'
                f'{result.stdout[-1500:]}\n{result.stderr[-1500:]}')
            self.assertIn(f'wrote {len(faces)} translated row(s) into '
                          f'{localization_table.OVERRIDE_NAME}', result.stdout,
                          '构建日志没有写出三行覆盖产物：译文没进包，翻译面仍不可观测')
            mount = ''
        elif os.environ.get('PC2A_L10N_HYMT3'):
            # 正式机翻构建（全表 Hy-MT3 1.8B）：原始游戏树只读，覆盖产物随包，
            # 三处观测点的源行在表内自然被译（不是预先填好的面表）。
            result, out = hymt3_build_apk(spec['name'], spec['package'], game,
                                          evidence, evidence / 'build.log', key)
            self.assertEqual(
                0, result.returncode,
                f'机翻 APK 构建失败（完整日志 {evidence / "build.log"}）：\n'
                f'{result.stdout[-1500:]}\n{result.stderr[-1500:]}')
            wrote = re.search(rf'wrote (\d+) translated row\(s\) into '
                              rf'{re.escape(localization_table.OVERRIDE_NAME)}',
                              result.stdout)
            if wrote is None:
                wrote = re.search(
                    rf'prepared \w+ override pack {re.escape(localization_table.OVERRIDE_NAME)} '
                    rf'\((\d+) translated catalog sources\)', result.stdout)
            if wrote is None and key in REWRITE_EVIDENCE:
                wrote = REWRITE_EVIDENCE[key][0].search(result.stdout)
            self.assertIsNotNone(wrote,
                                 '构建日志没有写出机翻覆盖产物：译文没进包，翻译面仍不可观测')
            self.assertGreater(int(wrote.group(1)), 0, '机翻覆盖产物 0 行')
            mount = f'PC2A_L10N_HYMT3=1（全表机翻，{wrote.group(1)} 行覆盖产物）'
        else:
            result, out = build_apk(spec['name'], spec['package'], game, evidence,
                                    evidence / 'build.log')
            self.assertEqual(0, result.returncode,
                             f'APK 构建失败（完整日志 {evidence / "build.log"}）：\n'
                             f'{result.stdout[-1500:]}\n{result.stderr[-1500:]}')
        if result is not None:
            apk = locate_apk(result, out, spec['name'])
            self.assertIsNotNone(apk, f'构建日志没有 APK= 行，且 {out} 下没有 {spec["name"]}-CrySirror.apk')
            self.assertTrue(apk.is_file(), f'构建产物不存在：{apk}')
        artifact_sha = sha256(apk)
        try:
            expected_assets = render_evidence.expected_assets(key, game)
        except render_evidence.RenderEvidenceError as error:
            self.fail(f'{key} 期望素材推导失败：{error}')
        if key == 'qlie':
            _attach_qlie_title_alternate(expected_assets, game)
        try:
            expected_resources = render_evidence.derive_expected_resources(key, game)
        except render_evidence.RenderEvidenceError as error:
            self.fail(f'{key} 期望资源清单推导失败：{error}')
        device = Device(self, adb, spec['package'])
        # One device, one run: uninstall on the way out (owner budget: the emulator is 31G).
        self.addCleanup(device.shell, 'pm', 'uninstall', spec['package'], check=False)
        install = device.run('install', '-r', str(apk), timeout=5400)
        self.assertIn('Success', install.stdout, f'adb install 未返回 Success：{install.stdout}')
        device.shell('pm', 'clear', spec['package'], check=False)
        device.shell('am', 'force-stop', spec['package'], check=False)
        siblings = device.shell('pm', 'list', 'packages', 'com.pc2android.', check=False).stdout
        for line in siblings.splitlines():
            name = line.strip().removeprefix('package:')
            if name and name != spec['package']:
                device.shell('am', 'force-stop', name, check=False)
        fixture = spec.get('fixture')
        if fixture is not None:
            # 夹具必须先于第一次 am start 落盘（pm clear 已清过 files/），标题 读取 才能
            # 列出槽位；写入失败按名上抛，不让后面的 load 步把「没有存档」当环境噪声。
            try:
                fixture_note = fixture(device, spec, evidence)
            except (OSError, RuntimeError, ValueError) as error:
                self.fail(f'{key} 存档夹具写入失败：{error}')
            (evidence / 'fixture.txt').write_text(fixture_note + '\n', encoding='utf-8')
            print(f'  [{key}] fixture: {fixture_note}', flush=True)
        device.screenshot(evidence / 'screen-before.png')
        started = time.time()
        self.run_started = started
        device.shell('am', 'start', '-W', '-n', ACTIVITY.format(package=spec['package']), timeout=300)
        self._await_foreground(device, evidence)
        boot = observe_state(device, evidence, deadline_seconds=spec['observe'])

        rows = ['step\taction\tchange\tambient\tstate\tdetail']
        first_failure = ''
        blocked_by = ''
        passed = 0
        states = {}
        frame_rows = []
        frames_path = evidence / f'delivery-frames-{key}.tsv'
        resources_path = evidence / f'delivery-resources-{key}.tsv'
        resource_observations = {
            'frames': frame_rows,
            'audio': None,
            'translation': [],
            'video': [],
            'substitutions': [],
        }
        steps = [Step('title', '标题帧', None, settle=0.0, plane='title')] + spec['steps']
        for index, step in enumerate(steps, 1):
            name = f'{index:02d}-{step.sid}'
            change = ambient = '-'
            if not self._ensure_foreground(device, spec['package']):
                state = 'interference'
                action = 'interference'
                detail = ('环境干扰：另一应用抢走焦点，重拉前台失败'
                          f'（证据 {evidence}/logcat.txt）')
            elif step.sid == 'title':
                state, detail, extra = self._title_step(
                    device, evidence, boot, spec['title'], spec.get('title_note', ''),
                    engine=key, assets=expected_assets, frame_rows=frame_rows)
                action = 'observe'
                if extra:
                    detail = f'{detail} ({extra})'
            elif step.absent:
                state, detail, action = 'absent', step.absent, 'absent'
            elif step.translate:
                state, detail, action, change, ambient = self._translation_point(
                    device, key, step, evidence, name, started=started, mount=mount,
                    frame_rows=frame_rows,
                    resource_observations=resource_observations['translation'])
            elif step.audio_probe:
                records = audio_probe_records(device, spec['package'], started)
                audio_errors = pc2android.evaluate_audio_plane_evidence(records)
                resource_observations['audio'] = {
                    'records': records, 'errors': audio_errors}
                action = 'audio-probe'
                if audio_errors:
                    state = 'failed'
                    detail = f'音频面核验失败：{"; ".join(audio_errors)}'
                else:
                    state = 'passed'
                    detail = f'音频面非静音核验通过（records={len(records)}）'
            elif step.gap:
                # A named gap is a verdict about this build, not a reason to skip the
                # evidence: the press is still made once, its numbers are still recorded,
                # and the step is never counted as passed.
                state, detail = 'gap', step.gap
                if step.action is None:
                    action = 'none'
                elif blocked_by:
                    action = 'skipped'
                    detail = f'{detail}（前序 {blocked_by} 失败后不再按压）'
                else:
                    try:
                        numbers = self._press(device, spec, step, evidence, name,
                                              engine=key, frame_rows=frame_rows)
                    except LookupError as error:
                        state, detail, action = 'failed', str(error), repr(step.action)
                    else:
                        action = numbers['action']
                        change, ambient = numbers['change'], numbers['ambient']
            elif blocked_by:
                state, detail, action = 'blocked', f'{blocked_by} 失败后不可达', 'blocked'
            elif step.action is None:
                state, detail, action = 'failed', '该台未呈现此界面（menu.md：无菜单），不盲点坐标凑绿', 'none'
            else:
                try:
                    numbers = self._press(device, spec, step, evidence, name,
                                          engine=key, frame_rows=frame_rows)
                except LookupError as error:
                    state, detail, action = 'failed', str(error), repr(step.action)
                else:
                    action = numbers['action']
                    change, ambient = numbers['change'], numbers['ambient']
                    if step.check is not None:
                        if numbers['failure']:
                            state, detail = 'failed', f'适配器具名停点：{numbers["failure"]}'
                        elif numbers.get('after_near_black'):
                            stats = numbers.get('after_stats') or {}
                            state, detail = (
                                'failed',
                                f'操作后画面近黑（dark_fraction={stats.get("dark_fraction", "?")} '
                                f'lit_fraction={stats.get("lit_fraction", "?")}）：素材级渲染证据不通过',
                            )
                        elif numbers.get('after_near_uniform'):
                            state, detail = 'failed', '操作后画面近乎均匀（纯色帧）：素材级渲染证据不通过'
                        else:
                            ok, check_detail = step.check(device, evidence)
                            if ok:
                                state = 'passed'
                                detail = (f'设备核验通过：{check_detail}；'
                                          f'change={numbers["change"]} '
                                          f'ambient={numbers["ambient"]} 只作记录')
                            else:
                                state, detail = 'failed', f'设备核验失败：{check_detail}'
                    else:
                        state, detail = self._judge(step, numbers)
            states[step.sid] = state
            rows.append('\t'.join((step.sid, action, change, ambient, state,
                                   f'[{step.plane}] {detail}')))
            if state == 'passed':
                passed += 1
            elif state == 'failed' and not first_failure:
                first_failure = f'{step.sid}: {detail}'
                blocked_by = step.sid
            print(f'  [{key}] {step.plane}/{step.sid}: {state} — {detail}', flush=True)

        try:
            render_evidence.write_frames_manifest(
                frames_path, frame_rows, engine=key, artifact_sha=artifact_sha)
        except render_evidence.RenderEvidenceError as error:
            self.fail(f'{key} 渲染帧证据清单写入失败：{error}')
        frame_blockers = render_evidence.verify_frames_manifest(
            frames_path, key, artifact_sha=artifact_sha)
        if frame_blockers and not first_failure:
            first_failure = f'frames: {frame_blockers[0]}'

        try:
            resource_rows, inventory_source = render_evidence.build_resource_manifest_rows(
                key, expected_resources, resource_observations)
            render_evidence.write_resources_manifest(
                resources_path, resource_rows, engine=key,
                artifact_sha=artifact_sha, inventory_source=inventory_source)
        except render_evidence.RenderEvidenceError as error:
            self.fail(f'{key} 资源清单证据写入失败：{error}')
        resource_blockers = render_evidence.verify_resource_manifest(
            resources_path, key, artifact_sha=artifact_sha, game_dir=game,
            expected_resources=expected_resources)
        if resource_blockers and not first_failure:
            first_failure = f'resources: {resource_blockers[0]}'

        steps_tsv = '\n'.join(rows) + '\n'
        (evidence / 'delivery-steps.tsv').write_text(steps_tsv, encoding='utf-8')
        zero_open_blockers = pc2android.evaluate_delivery_steps_zero_open(steps_tsv)
        device.screenshot(evidence / 'final.png')
        self._capture_crash(device, evidence, started)
        installed = self._pull_installed(device, evidence)
        manifest = evidence / 'runtime-evidence.tsv'
        self.assertEqual(0, runtime_evidence.build_manifest(
            str(archive), str(apk), str(installed), str(manifest)), 'runtime-evidence 绑定失败')
        validation = subprocess.run(['bash', str(VALIDATE), 'runtime-evidence', str(manifest)],
                                    capture_output=True, text=True)
        self.assertEqual(0, validation.returncode,
                         f'validate.sh runtime-evidence 失败：\n{validation.stdout[-800:]}')
        digests = {'source': sha256(archive), 'artifact': sha256(apk), 'installed': sha256(installed)}
        (evidence / 'delivery-evidence.tsv').write_text(
            'kind\tpath\tsha256\tdate\n'
            + ''.join(f'{kind}\t{path}\t{digests[kind]}\t{DATE}\n'
                      for kind, path in (('source', archive), ('artifact', apk),
                                         ('installed', installed))),
            encoding='utf-8')
        self.assertEqual(before_tree, tree_stamp(game), '构建改写了游戏目录（只允许写 --out）')
        applicable = [step for step in spec['steps'] if not step.absent]
        absent = [step.sid for step in spec['steps'] if step.absent]
        gaps = [step.sid for step in applicable if states.get(step.sid) == 'gap']
        total = len(applicable) + 1  # the title frame is a step of its own
        planes = {}
        for step in applicable:
            for plane in step.plane.split(','):
                covered = planes.setdefault(plane, [0, 0])
                covered[1] += 1
                if states.get(step.sid) == 'passed':
                    covered[0] += 1
        tally = ','.join(f'{plane}:{covered[0]}/{covered[1]}'
                         for plane, covered in planes.items())
        line = (f'delivery_path={key}:{passed}/{total}:'
                f'{first_failure or "none"}'
                + (f' absent={",".join(absent)}' if absent else '')
                + f' planes={tally}'
                + (f' gaps={",".join(gaps)}' if gaps else ''))
        print(f'\n{line}\n  evidence={evidence}', flush=True)
        # 证据只留 tsv/log/截图：绑定 sha 之后删掉多 GB 的 APK 与源码 tar（sha 已入 tsv）。
        # PC2A_KEEP_ARTIFACTS=1 保留 APK/tar：验收通过后要把这件绑定 sha 的产物交付出去
        # （重建非逐字节复现，交付包必须是本场验收过的这一件）。
        if not os.environ.get('PC2A_KEEP_ARTIFACTS'):
            for artifact in (apk, installed, archive):
                artifact.unlink(missing_ok=True)
        if first_failure:
            self.fail(f'{key} 交付路径未过：{passed}/{total}；首个失败 {first_failure}；证据 {evidence}')
        if zero_open_blockers and not os.environ.get('PC2A_ALLOW_BASELINE_GAPS'):
            self.fail(
                f'{key} 零 M1 具名 Open 硬门禁阻断（共 {len(zero_open_blockers)} 项引擎侧缺口）：'
                f'{"; ".join(zero_open_blockers[:5])}；证据 {evidence}'
            )
        if frame_blockers:
            self.fail(
                f'{key} 素材级渲染证据阻断（共 {len(frame_blockers)} 项）：'
                f'{"; ".join(frame_blockers[:5])}；证据 {evidence}'
            )
        if resource_blockers:
            self.fail(
                f'{key} 资源清单证据阻断（共 {len(resource_blockers)} 项）：'
                f'{"; ".join(resource_blockers[:5])}；证据 {evidence}'
            )

    def test_aoi_delivery_path(self):
        self._run_delivery('aoi')

    def test_pasture_delivery_path(self):
        self._run_delivery('pasture')

    def test_srpgstudio_delivery_path(self):
        self._run_delivery('srpgstudio')

    def test_artemis_delivery_path(self):
        self._run_delivery('artemis')

    def test_bishop_delivery_path(self):
        self._run_delivery('bishop')

    def test_willplus_delivery_path(self):
        self._run_delivery('willplus')

    def test_qlie_delivery_path(self):
        self._run_delivery('qlie')

    def test_krkr_delivery_path(self):
        self._run_delivery('krkr')


class TestDeliveryPlanes(unittest.TestCase):
    """Host-side checks for the four-plane shape: no device, no build, no adb.

    These do not stand in for the device run; they pin the owner's four-plane contract on
    the step tables, so a later edit cannot quietly drop a plane, a control key, a
    translation point or the reason behind a named gap.
    """

    CONTROL = ('control-up', 'control-down', 'control-left', 'control-right',
               'control-escape', 'control-enter', 'control-cancel')

    class _FakeDevice:
        def __init__(self, logcat='', pid=0):
            self.logcat = logcat
            self.process = pid
            self.calls = []

        def pid(self):
            return self.process

        def run(self, *arguments, **options):
            self.calls.append(arguments)
            return type('Result', (), {'stdout': self.logcat, 'returncode': 0})()

    # 本次 run 的启动时刻；`logcat_window` 的 `-T` 回退分支取它。
    STARTED = 1767225600

    def status(self, logcat, pid=0):
        return translation_status(self._FakeDevice(logcat, pid), self.STARTED)

    def test_every_engine_covers_the_four_planes(self):
        self.assertEqual(
            {'aoi', 'pasture', 'srpgstudio', 'artemis', 'bishop', 'willplus', 'qlie', 'krkr'},
            set(DELIVERY.keys()),
            '五平面交付必须覆盖全部八台 CrySirror 引擎',
        )
        for key, spec in DELIVERY.items():
            with self.subTest(engine=key):
                steps = spec['steps']
                planes = {plane for step in steps for plane in step.plane.split(',')}
                self.assertEqual({'control', 'menu', 'translation', 'play', 'audio'}, planes,
                                 f'{key} 缺面：{sorted(planes)}')
                control = {step.sid for step in steps if 'control' in step.plane}
                self.assertEqual(set(self.CONTROL), control, f'{key} 控制面键位不全')
                translation = [step for step in steps if 'translation' in step.plane]
                self.assertEqual(3, len(translation), f'{key} 翻译面观测点不是三处')
                text = ' '.join(step.label + step.gap + step.translate for step in translation)
                for point in ('菜单文案', '场景内文本'):
                    self.assertIn(point, text, f'{key} 翻译面缺「{point}」')
                self.assertTrue('标题后首屏' in text or '标题' in text,
                                f'{key} 翻译面缺标题观测点')
                play = [step for step in steps if 'play' in step.plane]
                self.assertEqual(1, len(play), f'{key} 游玩面不是一次场景切换')
                audio = [step for step in steps if 'audio' in step.plane]
                self.assertEqual(1, len(audio), f'{key} 音频面不是一次实机非静音核验')

    def test_rgss_delivery_specs_and_unified_tsv_evidence(self):
        self.assertEqual({'rgss1', 'rgss2', 'rgss3'}, set(RGSS_DELIVERY_SPEC.keys()))
        for engine, spec in RGSS_DELIVERY_SPEC.items():
            with self.subTest(engine=engine):
                self.assertEqual(spec['engine'], engine)
                self.assertTrue(spec['data_suffix'].startswith('.'))
                steps = spec['steps']
                planes = {plane for step in steps for plane in step.plane.split(',')}
                self.assertEqual(
                    {'control', 'menu', 'translation', 'play', 'audio'}, planes)
                control = {step.sid for step in steps if 'control' in step.plane}
                self.assertEqual(set(self.CONTROL), control)
                translation = [step for step in steps if 'translation' in step.plane]
                self.assertEqual(3, len(translation))
                text = ' '.join(
                    step.label + step.gap + step.translate for step in translation)
                for point in ('菜单文案', '场景内文本', '标题'):
                    self.assertIn(point, text)
                self.assertEqual(1, len([step for step in steps if 'play' in step.plane]))
                self.assertEqual(1, len([step for step in steps if 'audio' in step.plane]))
                ids = [step.sid for step in steps]
                self.assertEqual(len(ids), len(set(ids)))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root / 'rgss3-fixture'
            (game / 'Data').mkdir(parents=True)
            (game / 'Graphics' / 'Titles1').mkdir(parents=True)
            (game / 'Audio' / 'BGM').mkdir(parents=True)
            (game / 'Data' / 'notes.txt').write_text('non-media', encoding='utf-8')
            (game / 'Game.ini').write_text('[Game]\r\n', encoding='utf-8')
            rgb = bytearray()
            for y in range(12):
                for x in range(16):
                    rgb.extend((
                        (x * 255) // 15,
                        (y * 255) // 11,
                        40 + ((x + y) % 2) * 180,
                    ))
            (game / 'Graphics' / 'Titles1' / 'title.png').write_bytes(
                render_evidence._encode_png_rgb(16, 12, bytes(rgb)))
            (game / 'Audio' / 'BGM' / 'theme.ogg').write_bytes(b'OggS' + b'\x00' * 20)
            artifact = root / 'rgss3.apk'
            artifact.write_bytes(b'rgss3-artifact')
            sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
            ev_dir = root / 'evidence'
            written = rgss_delivery_evidence(
                'rgss3', game, artifact, ev_dir,
                installed_sha=sha, allow_synthetic_frames=True)
            self.assertEqual(written['artifact_sha'], sha)
            self.assertTrue((ev_dir / 'delivery-frames-rgss3.tsv').is_file())
            self.assertTrue((ev_dir / 'delivery-resources-rgss3.tsv').is_file())
            self.assertTrue((ev_dir / 'runtime-evidence.tsv').is_file())
            self.assertEqual(rgss_delivery_gate('rgss3', ev_dir, sha, game), [])
            self.assertEqual(
                render_evidence.verify_frames_manifest(
                    ev_dir / 'delivery-frames-rgss3.tsv', 'rgss3', artifact_sha=sha), [])
            self.assertEqual(
                render_evidence.verify_resource_manifest(
                    ev_dir / 'delivery-resources-rgss3.tsv', 'rgss3',
                    artifact_sha=sha, game_dir=game), [])
            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(
                    ev_dir / 'runtime-evidence.tsv', 'rgss3', ev_dir), [])
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(
                    ev_dir / 'runtime-evidence.tsv', 'rgss3', ev_dir, game_dir=game), [])

    def test_godot_delivery_spec_and_unified_tsv_evidence(self):
        self.assertEqual({'godot'}, set(GODOT_DELIVERY_SPEC.keys()))
        spec = GODOT_DELIVERY_SPEC['godot']
        self.assertEqual(spec['engine'], 'godot')
        steps = spec['steps']
        planes = {plane for step in steps for plane in step.plane.split(',')}
        self.assertEqual(
            {'control', 'menu', 'translation', 'play', 'audio'}, planes)
        control = {step.sid for step in steps if 'control' in step.plane}
        self.assertEqual(set(self.CONTROL), control)
        translation = [step for step in steps if 'translation' in step.plane]
        self.assertEqual(3, len(translation))
        text = ' '.join(
            step.label + step.gap + step.translate for step in translation)
        for point in ('菜单文案', '场景内文本', '标题'):
            self.assertIn(point, text)
        self.assertEqual(1, len([step for step in steps if 'play' in step.plane]))
        self.assertEqual(1, len([step for step in steps if 'audio' in step.plane]))
        ids = [step.sid for step in steps]
        self.assertEqual(len(ids), len(set(ids)))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root / 'godot-fixture'
            (game / 'art').mkdir(parents=True)
            (game / 'audio').mkdir()
            (game / 'fonts').mkdir()
            (game / 'project.godot').write_text(
                'config_version=4\n\n'
                '[application]\n'
                'config/name="GodotFixture"\n'
                'run/main_scene="res://main.tscn"\n'
                'config/features=PoolStringArray("3.5", "GLES2")\n'
                'config/icon="res://art/title.png"\n'
                'boot_splash/image="res://art/title.png"\n',
                encoding='utf-8')
            (game / 'main.tscn').write_text(
                '[gd_scene format=2]\n', encoding='utf-8')
            (game / 'main.gd').write_text('extends Node\n', encoding='utf-8')
            rgb = bytearray()
            for y in range(12):
                for x in range(16):
                    rgb.extend((
                        (x * 255) // 15,
                        (y * 255) // 11,
                        40 + ((x + y) % 2) * 180,
                    ))
            (game / 'art' / 'title.png').write_bytes(
                render_evidence._encode_png_rgb(16, 12, bytes(rgb)))
            (game / 'audio' / 'theme.ogg').write_bytes(b'OggS' + b'\x00' * 20)
            (game / 'fonts' / 'ui.ttf').write_bytes(
                b'\x00\x01\x00\x00' + b'\x00' * 32)
            artifact = root / 'GodotProbe.apk'
            artifact.write_bytes(b'godot-unified-artifact')
            sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
            ev_dir = root / 'evidence'
            written = godot_delivery_evidence(
                game, artifact, ev_dir, installed_sha=sha,
                allow_synthetic_frames=True)
            self.assertEqual(written['verdict'], 'pass', written['blockers'])
            self.assertEqual(written['artifact_sha'], sha)
            self.assertTrue((ev_dir / 'delivery-frames-godot.tsv').is_file())
            self.assertTrue((ev_dir / 'delivery-resources-godot.tsv').is_file())
            self.assertTrue((ev_dir / 'runtime-evidence.tsv').is_file())
            self.assertEqual(godot_delivery_gate(ev_dir, sha, game), [])
            self.assertEqual(
                render_evidence.verify_frames_manifest(
                    ev_dir / 'delivery-frames-godot.tsv', 'godot',
                    artifact_sha=sha), [])
            self.assertEqual(
                render_evidence.verify_resource_manifest(
                    ev_dir / 'delivery-resources-godot.tsv', 'godot',
                    artifact_sha=sha, game_dir=game), [])
            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(
                    ev_dir / 'runtime-evidence.tsv', 'godot', ev_dir), [])
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(
                    ev_dir / 'runtime-evidence.tsv', 'godot', ev_dir,
                    game_dir=game), [])
            no_frames_dir = root / 'evidence-no-frames'
            with self.assertRaises(RuntimeError):
                godot_delivery_evidence(
                    game, artifact, no_frames_dir, installed_sha=sha)
            self.assertFalse((no_frames_dir / 'delivery-frames-godot.tsv').exists())
            self.assertFalse((no_frames_dir / 'runtime-evidence.tsv').exists())

    def test_webview_delivery_spec_and_unified_tsv_evidence(self):
        self.assertEqual({'rmmv', 'rmmz', 'electron'}, set(WEBVIEW_DELIVERY_SPEC.keys()))
        for engine, spec in WEBVIEW_DELIVERY_SPEC.items():
            self.assertEqual(spec['engine'], engine)
            steps = spec['steps']
            planes = {plane for step in steps for plane in step.plane.split(',')}
            self.assertEqual(
                {'control', 'menu', 'translation', 'play', 'audio'}, planes, engine)
            control = {step.sid for step in steps if 'control' in step.plane}
            self.assertEqual(set(self.CONTROL), control, engine)
            translation = [step for step in steps if 'translation' in step.plane]
            self.assertEqual(3, len(translation), engine)
            text = ' '.join(
                step.label + step.gap + step.translate for step in translation)
            for point in ('菜单文案', '场景内文本', '标题'):
                self.assertIn(point, text, engine)
            self.assertEqual(1, len([step for step in steps if 'play' in step.plane]), engine)
            self.assertEqual(1, len([step for step in steps if 'audio' in step.plane]), engine)
            ids = [step.sid for step in steps]
            self.assertEqual(len(ids), len(set(ids)), engine)

        def make_png(seed):
            rgb = bytearray()
            for y in range(12):
                for x in range(16):
                    rgb.extend((
                        (x * 255) // 15,
                        (y * 255) // 11,
                        (seed + ((x + y) % 2) * 180) % 256,
                    ))
            return render_evidence._encode_png_rgb(16, 12, bytes(rgb))

        def encrypt_rpgm(raw, key_hex):
            key = bytes.fromhex(key_hex)
            head = bytes(raw[i] ^ key[i] for i in range(16))
            return b'RPGMV\x00\x00\x00\x00\x03\x01\x00\x00\x00\x00\x00' + head + raw[16:]

        def write_asar(path, files):
            path.parent.mkdir(parents=True, exist_ok=True)
            tree = {}
            payload = bytearray()
            for name in sorted(files):
                data = files[name]
                if isinstance(data, str):
                    data = data.encode('utf-8')
                elif isinstance(data, dict):
                    data = json.dumps(data).encode('utf-8')
                parts = name.split('/')
                node = tree
                for part in parts[:-1]:
                    node = node.setdefault(part, {'files': {}})['files']
                node[parts[-1]] = {'size': len(data), 'offset': str(len(payload))}
                payload.extend(data)
            header_json = json.dumps({'files': tree}, separators=(',', ':')).encode('utf-8')
            pad = (4 - (len(header_json) % 4)) % 4
            header_pickle = struct.pack('<II', 4 + len(header_json) + pad, len(header_json)) + header_json + b'\x00' * pad
            size_pickle = struct.pack('<II', 4, len(header_pickle))
            path.write_bytes(size_pickle + header_pickle + bytes(payload))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key_hex = '0123456789abcdef0123456789abcdef'

            rmmv = root / 'rmmv-fixture'
            for sub in ('www/data', 'www/js', 'www/img/titles1', 'www/audio/bgm', 'www/fonts'):
                (rmmv / sub).mkdir(parents=True)
            (rmmv / 'www/index.html').write_text('<html></html>', encoding='utf-8')
            (rmmv / 'www/js/rpg_core.js').write_text('// mv\n', encoding='utf-8')
            (rmmv / 'www/data/System.json').write_text(json.dumps({
                'gameTitle': 'MVFixture', 'title1Name': 'Castle',
                'hasEncryptedImages': True, 'encryptionKey': key_hex,
            }), encoding='utf-8')
            (rmmv / 'www/img/titles1/Castle.rpgmvp').write_bytes(encrypt_rpgm(make_png(20), key_hex))
            (rmmv / 'www/audio/bgm/theme.rpgmvo').write_bytes(b'RPGMV' + b'\x00' * 32)
            (rmmv / 'www/fonts/game.ttf').write_bytes(b'\x00\x01\x00\x00' + b'\x00' * 32)

            rmmz = root / 'rmmz-fixture'
            for sub in ('data', 'js', 'img/titles1', 'audio/bgm', 'fonts'):
                (rmmz / sub).mkdir(parents=True)
            (rmmz / 'index.html').write_text('<html></html>', encoding='utf-8')
            (rmmz / 'js/rmmz_core.js').write_text('// mz\n', encoding='utf-8')
            (rmmz / 'data/System.json').write_text(json.dumps({
                'gameTitle': 'MZFixture', 'title1Name': 'TitleBg',
                'hasEncryptedImages': True, 'encryptionKey': key_hex,
            }), encoding='utf-8')
            (rmmz / 'img/titles1/TitleBg.png_').write_bytes(encrypt_rpgm(make_png(60), key_hex))
            (rmmz / 'audio/bgm/theme.ogg_').write_bytes(b'RPGMV' + b'\x00' * 32)
            (rmmz / 'fonts/game.woff2').write_bytes(b'wOF2' + b'\x00' * 32)

            electron = root / 'electron-fixture'
            write_asar(electron / 'resources/app.asar', {
                'package.json': {'name': 'elec-fixture', 'main': 'main.js'},
                'main.js': "win.loadFile('index.html');\n",
                'index.html': '<html><body><img src="assets/title.png"></body></html>',
                'assets/title.png': make_png(100),
                'assets/bgm.ogg': b'OggS' + b'\x00' * 24,
                'assets/ui.ttf': b'\x00\x01\x00\x00' + b'\x00' * 32,
            })

            for engine, game in (('rmmv', rmmv), ('rmmz', rmmz), ('electron', electron)):
                artifact = root / f'{engine}-probe.apk'
                artifact.write_bytes(f'{engine}-unified-artifact'.encode('utf-8'))
                sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
                ev_dir = root / f'evidence-{engine}'
                written = webview_delivery_evidence(
                    engine, game, artifact, ev_dir,
                    installed_sha=sha, allow_synthetic_frames=True)
                self.assertEqual(written['verdict'], 'pass', (engine, written['blockers']))
                self.assertEqual(written['artifact_sha'], sha)
                self.assertIn(
                    'synthetic_fixture',
                    (ev_dir / 'runtime-evidence.tsv').read_text(encoding='utf-8'))
                self.assertEqual(webview_delivery_gate(engine, ev_dir, sha, game), [], engine)
                self.assertEqual(
                    pc2android.evaluate_render_evidence_bound(
                        ev_dir / 'runtime-evidence.tsv', engine, ev_dir), [], engine)
                self.assertEqual(
                    pc2android.evaluate_resource_evidence_bound(
                        ev_dir / 'runtime-evidence.tsv', engine, ev_dir, game_dir=game), [], engine)
                no_frames_dir = root / f'no-frames-{engine}'
                with self.assertRaises(RuntimeError):
                    webview_delivery_evidence(engine, game, artifact, no_frames_dir, installed_sha=sha)
                self.assertFalse(no_frames_dir.exists())
                missing_frame_dir = root / f'missing-frame-{engine}'
                with self.assertRaises(RuntimeError):
                    webview_delivery_evidence(
                        engine, game, artifact, missing_frame_dir,
                        installed_sha=sha,
                        frames=[('title', root / f'nonexistent-{engine}.png')])
                self.assertFalse(missing_frame_dir.exists())
                bad_sha_dir = root / f'bad-sha-{engine}'
                with self.assertRaises(RuntimeError):
                    webview_delivery_evidence(
                        engine, game, artifact, bad_sha_dir,
                        installed_sha='bad', allow_synthetic_frames=True)
                self.assertFalse(bad_sha_dir.exists())
                mismatch_dir = root / f'mismatch-pass-{engine}'
                with self.assertRaises(RuntimeError):
                    webview_delivery_evidence(
                        engine, game, artifact, mismatch_dir,
                        installed_sha='0' * 64, verdict='pass',
                        allow_synthetic_frames=True)
                self.assertFalse(mismatch_dir.exists())

                # Failed write against an existing evidence dir preserves prior files untouched.
                prior_snapshot = {
                    p.relative_to(ev_dir).as_posix(): p.read_bytes()
                    for p in sorted(ev_dir.rglob('*')) if p.is_file()
                }
                with self.assertRaises(RuntimeError):
                    webview_delivery_evidence(
                        engine, game, artifact, ev_dir,
                        installed_sha='0' * 64, verdict='pass',
                        allow_synthetic_frames=True)
                with self.assertRaises(RuntimeError):
                    webview_delivery_evidence(
                        engine, game, artifact, ev_dir,
                        installed_sha=sha,
                        frames=[('title', root / f'still-missing-{engine}.png')])
                after_snapshot = {
                    p.relative_to(ev_dir).as_posix(): p.read_bytes()
                    for p in sorted(ev_dir.rglob('*')) if p.is_file()
                }
                self.assertEqual(prior_snapshot, after_snapshot, engine)
                self.assertEqual(webview_delivery_gate(engine, ev_dir, sha, game), [], engine)

                # Tampered runtime-evidence.tsv header or duplicate engine rows block gate.
                runtime_tsv = ev_dir / 'runtime-evidence.tsv'
                saved_runtime = runtime_tsv.read_text(encoding='utf-8')
                runtime_lines = saved_runtime.splitlines()
                runtime_tsv.write_text(
                    '\n'.join(['engine\tbad_col\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes',
                               *runtime_lines[1:]]) + '\n',
                    encoding='utf-8')
                header_blockers = webview_delivery_gate(engine, ev_dir, sha, game)
                self.assertTrue(
                    any(f'malformed-runtime-evidence:{engine}:header' in b for b in header_blockers),
                    header_blockers)

                dup_fail_row = f'{engine}\t{"a" * 64}\t{sha}\t{sha}\tsilent\t1\tfail\tdup'
                runtime_tsv.write_text(
                    saved_runtime + dup_fail_row + '\n', encoding='utf-8')
                dup_blockers = webview_delivery_gate(engine, ev_dir, sha, game)
                self.assertTrue(
                    any(f'duplicate-runtime-evidence:{engine}' in b for b in dup_blockers),
                    dup_blockers)
                runtime_tsv.write_text(saved_runtime, encoding='utf-8')
                self.assertEqual(webview_delivery_gate(engine, ev_dir, sha, game), [], engine)


    def test_audio_probe_and_zero_open_gate_block_silence_and_gaps(self):
        class _AudioDevice:
            def __init__(self, flinger, logs, pid=4242):
                self._flinger = flinger
                self._logs = logs
                self._pid = pid
                self.calls = []

            def pid(self):
                return self._pid

            def run(self, *arguments, **options):
                self.calls.append(arguments)
                if arguments[:2] == ('shell', 'dumpsys'):
                    out = self._flinger
                elif arguments and arguments[0] == 'logcat':
                    out = self._logs
                else:
                    raise AssertionError(f'dumpsys must run via shell, got: {arguments!r}')
                return type('Result', (), {'stdout': out, 'returncode': 0})()

            def shell(self, *arguments, **options):
                return self.run('shell', *arguments, **options)

        silent_dev = _AudioDevice('Active tracks: 0\n', 'boot ok\n')
        self.assertTrue(pc2android.evaluate_audio_plane_evidence(
            audio_probe_records(silent_dev, 'com.pc2android.willplus', self.STARTED)))
        self.assertIn(('shell', 'dumpsys', 'media.audio_flinger'), silent_dev.calls)
        paused_dev = _AudioDevice('1 Tracks of which 0 are active\n  0x3 no 4242 3 00000001\n', 'boot ok\n')
        self.assertTrue(pc2android.evaluate_audio_plane_evidence(
            audio_probe_records(paused_dev, 'com.pc2android.willplus', self.STARTED)))
        open_err_dev = _AudioDevice('Active tracks: 1\n', 'audio: Open: sound table\n')
        self.assertTrue(pc2android.evaluate_audio_plane_evidence(
            audio_probe_records(open_err_dev, 'com.pc2android.willplus', self.STARTED)))
        se_err_dev = _AudioDevice('Active tracks: 1\n', 'se: Open: missing sound\n')
        self.assertTrue(pc2android.evaluate_audio_plane_evidence(
            audio_probe_records(se_err_dev, 'com.pc2android.willplus', self.STARTED)))
        active_dev = _AudioDevice('  4242 active music PCM track\n', 'PlayAudio ch=0\n')
        self.assertEqual([], pc2android.evaluate_audio_plane_evidence(
            audio_probe_records(active_dev, 'com.pc2android.willplus', self.STARTED)))
        self.assertIn(('shell', 'dumpsys', 'media.audio_flinger'), active_dev.calls)
        oboe_dev = _AudioDevice('  pid=4242 oboe fast mixer\n', 'user session release failed\n')
        self.assertEqual([], pc2android.evaluate_audio_plane_evidence(
            audio_probe_records(oboe_dev, 'com.pc2android.willplus', self.STARTED)))
        aosp_active_dev = _AudioDevice('Output thread (MIXER)\n  1 Tracks of which 1 are active\n', 'boot ok\n')
        self.assertEqual([], pc2android.evaluate_audio_plane_evidence(
            audio_probe_records(aosp_active_dev, 'com.pc2android.willplus', self.STARTED)))
        log_only_dev = _AudioDevice('Active tracks: 0\n', 'AAudioStream_requestStart OK\n')
        self.assertEqual([], pc2android.evaluate_audio_plane_evidence(
            audio_probe_records(log_only_dev, 'com.pc2android.willplus', self.STARTED)))
        gap_tsv = 'step\taction\tchange\tambient\tstate\tdetail\nsave\tnone\t-\t-\tgap\t[menu] unimplemented\n'
        self.assertTrue(pc2android.evaluate_delivery_steps_zero_open(gap_tsv))
        absent_tsv = 'step\taction\tchange\tambient\tstate\tdetail\nquicksave\tabsent\t-\t-\tabsent\t[menu] no native qs\n'
        self.assertEqual([], pc2android.evaluate_delivery_steps_zero_open(absent_tsv))

    def test_gaps_carry_a_named_reason(self):
        for key, spec in DELIVERY.items():
            for step in spec['steps']:
                if not step.gap:
                    continue
                with self.subTest(engine=key, step=step.sid):
                    self.assertGreaterEqual(len(step.gap.strip()), 20,
                                            f'{key}/{step.sid} 的缺口没有具名原因')

    def test_step_ids_are_unique(self):
        for key, spec in DELIVERY.items():
            with self.subTest(engine=key):
                ids = [step.sid for step in spec['steps']]
                self.assertEqual(len(ids), len(set(ids)), f'{key} 步 id 重复：{ids}')

    def test_absent_steps_are_never_counted_as_gaps(self):
        for key, spec in DELIVERY.items():
            for step in spec['steps']:
                if step.absent:
                    with self.subTest(engine=key, step=step.sid):
                        self.assertEqual('', step.gap, 'absent 与 gap 不能同置')

    def test_translation_status_reads_only_what_the_log_carries(self):
        self.assertIsNone(self.status('01-01 00:00:00.000 I/x: boot\n'))
        parsed = self.status(
            '12-08 13:53:05.100 I/P2ATranslation( 4242): matched=3 missed=0 missing_glyphs=0\n'
            '12-08 13:53:05.200 I/P2ATranslation( 4242): translation: matched aoi:title:1\n'
            '12-08 13:53:05.300 I/P2ATranslation( 4242): translation: matched aoi:line:2\n')
        self.assertEqual(['aoi:title:1', 'aoi:line:2'], parsed['matched'])
        self.assertEqual({'matched': 3, 'missed': 0, 'missing_glyphs': 0}, parsed['counts'])
        latest = self.status(
            'I/P2ATranslation( 1): matched=3 missed=0 missing_glyphs=0\n'
            'I/P2ATranslation( 1): matched=4 missed=1 missing_glyphs=2\n')
        self.assertEqual({'matched': 4, 'missed': 1, 'missing_glyphs': 2}, latest['counts'],
                         '计数行取最后一条：宿主只在计数变化时写行')
        keys_only = self.status('I/P2ATranslation( 1): translation: matched aoi:x:1\n')
        self.assertEqual(['aoi:x:1'], keys_only['matched'])
        self.assertIsNone(keys_only['counts'], '没有计数行时不能把「未报告」当零')
        self.assertIsNone(self.status('I/othertag( 1): matched=9 missed=9 missing_glyphs=9\n'),
                          '别的 tag 的计数行不算翻译计数')

    def test_translation_probe_reads_only_this_run_window(self):
        self.assertEqual(['-d', '--pid=4242', '-s', TRANSLATION_TAG],
                         logcat_window(4242, self.STARTED),
                         '拿到 pid 时以本进程为窗口，缓冲里上一轮的行读不到')
        self.assertEqual(['-d', '-T', f'{self.STARTED}.000', '-s', TRANSLATION_TAG],
                         logcat_window(0, self.STARTED),
                         '没有 pid（重启/崩溃）时退到本次启动时刻')
        with self.assertRaises(ValueError):
            logcat_window(0, None)  # 调用方漏传启动时刻：具名失败，不读全量缓冲
        device = self._FakeDevice('', 4242)
        translation_status(device, self.STARTED)
        self.assertEqual(('logcat', '-d', '--pid=4242', '-s', TRANSLATION_TAG), device.calls[0],
                         '探针必须把窗口带进 adb logcat，而不是自己读全量再过滤')

    def _faces_json(self, directory):
        path = Path(directory) / 'faces.json'
        path.write_text(json.dumps({'aoi': {
            'title': {'gap': '标题菜单是 tit_a01..a04.iph 位图，无文本面',
                      'observation': '标题后首屏 MessageWnd 提示窗',
                      'substitute': {'key': 'aoi:sav:1', 'target': '存档'}},
            'menu': {'key': 'aoi:menu:1', 'target': '菜单'},
            'scene': {'key': 'aoi:line:1', 'target': '场景文本'},
        }}, ensure_ascii=False), encoding='utf-8')
        return path

    def test_translation_faces_parse_the_three_slots(self):
        work = Path(tempfile.mkdtemp(prefix='p2a-faces-'))
        self.addCleanup(shutil.rmtree, work, True)
        path = self._faces_json(work)
        faces = l10n_faces(path, 'aoi')
        self.assertEqual(['title', 'menu', 'scene'], [face['face'] for face in faces])
        self.assertEqual(['aoi:sav:1', 'aoi:menu:1', 'aoi:line:1'],
                         [face['key'] for face in faces], '缺口面以 substitute 的 key 占位')
        self.assertEqual(['存档', '菜单', '场景文本'], [face['target'] for face in faces])
        with self.assertRaises(ValueError):
            l10n_faces(path, 'bishop')  # 缺条目须具名失败，不静默构建无译文版

    def test_translation_build_carries_the_workbook_pair(self):
        command = l10n_build_command('AoI', 'com.pc2android.l10n.aoi', Path('/tmp/game'),
                                     Path('/tmp/out'), 'aoi')
        self.assertEqual('aoi', command[command.index('--localization-engine') + 1])
        self.assertEqual('workbook', command[command.index('--localization-source') + 1],
                         '09.4 译文构建就是 --localization-engine + --localization-source workbook')
        self.assertIn('--fresh', command)
        exported = l10n_export_command(Path('/tmp/clone'), 'aoi', Path('/tmp/export.tsv'))
        self.assertEqual('/tmp/export.tsv', exported[exported.index('--export-table') + 1],
                         '标准表导出到游戏树外：目录内目标会被发现器当译文源')

    def test_hymt3_build_command_uses_the_model_route(self):
        command = hymt3_build_command('Dragon', 'com.pc2android.dragon',
                                      Path('/tmp/game'), Path('/tmp/out'), 'aoi')
        self.assertEqual('aoi', command[command.index('--localization-engine') + 1])
        self.assertEqual('hymt3', command[command.index('--localization-source') + 1],
                         '正式机翻构建：hymt3 路线，无需预填面表')
        self.assertIn('--fresh', command)
        self.assertNotIn('workbook', command)

    def test_willplus_default_path_resolves_jp_and_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jp_data = root / 'Downloads' / '九人-jp' / 'Data'
            jp_data.mkdir(parents=True)
            (jp_data / 'AdvHD.exe').write_bytes(b'MZ')
            (jp_data / 'SysGraphic.arc').write_bytes(b'')
            self.assertEqual(jp_data, _resolve_willplus_game(home=root, env={}))
            self.assertEqual(
                Path('/custom/willplus'),
                _resolve_willplus_game(home=root, env={'PC2A_WILLPLUS_GAME': '/custom/willplus'}),
            )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = root / 'Downloads' / '九人'
            legacy.mkdir(parents=True)
            (legacy / 'AdvHD.exe').write_bytes(b'MZ')
            (legacy / 'Chip1.arc').write_bytes(b'')
            self.assertEqual(legacy, _resolve_willplus_game(home=root, env={}))

    def test_qlie_and_krkr_default_paths_resolve_inner_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wrapper = root / 'Downloads' / '上老王论坛当老王-催眠游戏'
            inner = wrapper / '解压' / 'zzvc' / '01' / '08' / '08'
            (inner / 'GameData').mkdir(parents=True)
            (inner / 'GameData' / 'data0.pack').write_bytes(b'')
            self.assertEqual(inner, _resolve_qlie_game(home=root, env={}))
            self.assertEqual(
                Path('/custom/qlie'),
                _resolve_qlie_game(home=root, env={'PC2A_QLIE_GAME': '/custom/qlie'}),
            )
            self.assertEqual(
                inner,
                _resolve_qlie_game(home=root, env={'PC2A_QLIE_GAME': str(wrapper)}),
                '显式给外层包装目录时下探到承载 GameData/data*.pack 的真实游戏根',
            )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wrapper = root / 'Downloads' / '膣内の異物-解压'
            inner = wrapper / 'app'
            inner.mkdir(parents=True)
            (inner / 'data.xp3').write_bytes(b'')
            self.assertEqual(inner, _resolve_krkr_game(home=root, env={}))
            self.assertEqual(
                Path('/custom/krkr'),
                _resolve_krkr_game(home=root, env={'PC2A_KRKR_GAME': '/custom/krkr'}),
            )
            self.assertEqual(
                inner,
                _resolve_krkr_game(home=root, env={'PC2A_KRKR_GAME': str(wrapper)}),
                '显式给外层包装目录时下探到承载 *.xp3 的真实游戏根',
            )

    def test_mount_l10n_source_fills_the_clone_table(self):
        from unittest import mock

        work = Path(tempfile.mkdtemp(prefix='p2a-mount-'))
        self.addCleanup(shutil.rmtree, work, True)
        faces_path = self._faces_json(work)
        clone = work / 'clone'
        clone.mkdir()
        sources = {'aoi:sav:1': 'セーブ', 'aoi:menu:1': 'メニュー', 'aoi:line:1': 'セリフ'}
        calls = []

        def fake_run(command, **options):
            calls.append(command)
            destination = Path(command[command.index('--export-table') + 1])
            localization_table.write_table(destination, localization_table.LocalizationTable(
                engine='aoi',
                entries=[localization_table.TableEntry(key, text)
                         for key, text in sources.items()]))
            return mock.Mock(returncode=0, stdout='', stderr='')

        with mock.patch(f'{__name__}.clone_game', return_value=clone) as cloned, \
                mock.patch(f'{__name__}.subprocess.run', side_effect=fake_run):
            built, faces = mount_l10n_source(Path('/tmp/game'), work / 'mount', 'aoi',
                                             faces_path, work / 'export.log')
        self.assertEqual(clone, built)
        cloned.assert_called_once_with(Path('/tmp/game'), work / 'mount')
        self.assertEqual(3, len(faces))
        filled = localization_table.read_table(clone / WORKBOOK_NAME)
        self.assertEqual(3, filled.filled_count(), '三处 target 必须落进克隆树里的表')
        self.assertEqual(['存档', '菜单', '场景文本'], [entry.target for entry in filled.entries])
        self.assertNotIn(str(clone), calls[0][calls[0].index('--export-table') + 1],
                         '--export-table 目标不得落在克隆树内')

    def test_skip_step_presses_the_held_form(self):
        from unittest import mock

        self.assertEqual(['input', 'keyevent', '--longpress', '113'],
                         key_command(KEY_CTRL, longpress=True))
        self.assertEqual(['input', 'keyevent', '66'], key_command(KEY_ENTER),
                         '普通按键保持零时长对：全局改键会动其它步的语义')
        skip = next(step for step in pasture_steps() if step.sid == 'skip')
        self.assertEqual(('longkey', KEY_CTRL), skip.action,
                         'skip 必须走长按形态：零时长 down/up 同帧，释放边沿消费不到')
        device = mock.Mock()
        self.assertEqual('keyevent --longpress 113',
                         TestDeliveryPath._act(None, device, skip.action))
        device.shell.assert_called_once_with('input', 'keyevent', '--longpress', '113')

    def test_pad_labels_are_not_host_state_text(self):
        """键盘按钮标签（UP/CTRL/KEY…）不是宿主状态文本：不判失败也不计静默。"""
        self.assertEqual(['adapter stopped: x'],
                         host_texts(['UP', 'CTRL', 'KEY', 'adapter stopped: x']))
        self.assertEqual([], host_texts(['UP', 'ESC', 'OK']),
                         '仅剩键盘标签时必须为空：running 静默判据靠它归零')
        self.assertEqual('adapter stopped: x',
                         status_failure(['UP', 'adapter stopped: x']),
                         'status_failure 对每个调用点都滤键盘标签（步骤级判定直接读原始文本）')

    def test_pad_channel_presses_the_on_screen_keypad(self):
        """验收输入面：PC2A_PAD_INPUT=1 时按 pad 坐标点按，BACK 保持系统键注入。"""
        from unittest import mock

        device = mock.Mock()
        device.pad_size = None
        device.shell.return_value = mock.Mock(stdout='Physical size: 2400x1080\n')
        with mock.patch.dict(os.environ, {PAD_ENV: '1'}):
            self.assertEqual('pad-tap ok 2182,999',
                             TestDeliveryPath._act(None, device, ('key', KEY_ENTER)))
            device.shell.assert_called_with('input', 'tap', '2182', '999')
            self.assertEqual('pad-tap esc 2303,999',
                             TestDeliveryPath._act(None, device, ('key', KEY_ESCAPE)))
            self.assertEqual('pad-hold ctrl 96,80',
                             TestDeliveryPath._act(None, device, ('longkey', KEY_CTRL)))
            device.shell.assert_called_with('input', 'swipe', '96', '80', '96', '80', '800')
            self.assertEqual('keyevent 4',
                             TestDeliveryPath._act(None, device, ('key', KEY_BACK)),
                             'BACK 是系统导航键，pad 无此键位，保持注入')

    def test_pad_channel_expands_collapsed_touch_pad_and_falls_back_for_pruned_keys(self):
        """touch 模式默认收起时，PC2A_PAD_INPUT=1 长按 KEY 展开键盘；未挂载键回退 keyevent。"""
        from unittest import mock

        device = mock.Mock()
        device.pad_size = (2400, 1080)
        device.pad_visible_labels = None
        device.ui_texts.side_effect = [
            ['KEY'],
            ['KEY', 'OK', 'ESC', 'CTRL'],
        ]
        with mock.patch.dict(os.environ, {PAD_ENV: '1'}), mock.patch.object(time, 'sleep'):
            self.assertEqual('pad-tap ok 2182,999',
                             TestDeliveryPath._act(None, device, ('key', KEY_ENTER)))
            self.assertEqual([
                mock.call('input', 'swipe', '2314', '69', '2314', '69', '800'),
                mock.call('input', 'tap', '2182', '999'),
            ], device.shell.call_args_list)
            self.assertEqual('keyevent 19',
                             TestDeliveryPath._act(None, device, ('key', KEY_UP)),
                             '裁剪掉的方向键不在展开后的键集中，应回退 keyevent 而非点空白区')
            device.shell.assert_called_with('input', 'keyevent', '19')

    def test_pad_overlay_does_not_make_a_black_frame_drawn(self):
        """键盘默认可见且发光：标题帧「已绘制」判定必须剔除 pad 矩形。"""
        width, height, bpp = 2400, 1080, 4
        rects = crysirror_pad.pad_rects(width, height)
        self.assertTrue(
            any(x0 <= 100 < x1 and y0 <= 850 < y1 for (x0, y0, x1, y1) in rects),
            '左下十字键区应覆盖 (100,850)：金值几何变化时这条先红')
        data = bytearray(width * height * bpp)

        def paint(rows):
            for y in rows:
                for x in range(width):
                    offset = (y * width + x) * bpp
                    data[offset:offset + 3] = bytes((235, 235, 235))

        for y in range(830, 927):       # 左键格整块：发光但游戏黑
            for x in range(48, 145):
                offset = (y * width + x) * bpp
                data[offset:offset + 3] = bytes((235, 235, 235))
        image = (width, height, bpp, bytes(data))
        _, _, _, drawn = rendered(image, mask_rects=rects)
        self.assertFalse(drawn, '键盘发光不得把黑帧判成已绘制')
        _, _, _, drawn = rendered(image)
        self.assertTrue(drawn, '未遮蔽时同一帧当然算「有绘制」——对照证明遮蔽在起作用')
        paint(range(500, 560))          # 游戏自己的中部绘制带
        image = (width, height, bpp, bytes(data))
        _, _, _, drawn = rendered(image, mask_rects=rects)
        self.assertTrue(drawn, '剔除键盘后真实绘制带仍要判已绘制')

    def test_pasture_line_steps_share_one_tiered_threshold(self):
        """`LINE_DELTA` 是行级阈值的唯一来源，并按挂表分档（92b4469）。

        `first_line`、`skip`、`control-enter` 画的是同一行文本，三者必须拿同一个对象：
        `==` 分不出同值字面量，`is` 才是「消费这一来源」。分档在干净解释器里按环境变量
        复算，不拿本进程的 import 结果自证（module 的常量在 import 时就定了）。
        """
        line = [step for step in pasture_steps() if step.min_delta is LINE_DELTA]
        self.assertEqual({'control-enter', 'first_line', 'skip', 'story-briefing',
                          'story-prologue', 'story-tail', 'choice'},
                         {step.sid for step in line},
                         '行级阈值覆盖画一行文本的步（翻译观测点是 0.0，不算行级）')
        for step in line:
            self.assertIs(LINE_DELTA, step.min_delta,
                          f'{step.sid} 必须消费 LINE_DELTA 这单一来源，不是同值字面量')
        for mounted, expected in ((None, '0.004'), ('/tmp/p2a-faces.json', '0.0015'),
                                  ('hymt3', '0.0015')):
            env = dict(os.environ)
            env.pop(FACES_ENV, None)
            env.pop('PC2A_L10N_HYMT3', None)
            if mounted == 'hymt3':
                env['PC2A_L10N_HYMT3'] = '1'
            elif mounted is not None:
                env[FACES_ENV] = mounted
            tier = subprocess.run(
                [sys.executable, '-c',
                 'from tests.test_delivery_path import LINE_DELTA; print(LINE_DELTA)'],
                cwd=str(ROOT), env=env, capture_output=True, text=True)
            self.assertEqual(0, tier.returncode, tier.stderr[-500:])
            self.assertEqual(expected, tier.stdout.strip(),
                             f'{FACES_ENV}={mounted} 的阈值分档不是 {expected}')

    def test_pasture_opens_the_item_box_before_the_menu_point(self):
        """菜单面的池记录 75178 属物品箱：先开箱、再观测，两条取消各关一次。

        attempt4 的菜单观测点落在 DATA 屏（适配器自有 TextRun，不在表内），`#seg:75178`
        因此未命中；开箱一步用 09.4 run4 实测的设备像素 (2050,326)，观测帧因此是物品箱
        标题帧。ESC 走 back 旗标关箱，BACK 走原生右键路径 0x4154db 关箱：同一物品箱段的
        两条取消路径，各需一次开箱，标题上的无消费方只作注记。
        """
        steps = pasture_steps()
        order = [step.sid for step in steps]
        box = steps[order.index('item-box')]
        self.assertEqual(('tap', 2050, 326), box.action, '开箱坐标是 09.4 run4 的设备像素')
        self.assertEqual('游戏内', box.context, '开箱发生在游戏内，不是标题')
        self.assertLess(order.index('item-box'), order.index('translate-menu'),
                        '观测点必须在开箱之后')
        self.assertLess(order.index('translate-menu'), order.index('control-escape'),
                        '关箱在观测之后，否则观测帧是游戏帧')
        self.assertLess(order.index('control-escape'), order.index('item-box-reopen'),
                        'ESC 关箱后为重开：cancel 需要打开的箱面')
        self.assertLess(order.index('item-box-reopen'), order.index('control-cancel'),
                        'BACK 断言在第二次开箱之后')
        self.assertLess(order.index('control-cancel'), order.index('save'),
                        '关箱后 DATA 步才从游戏屏打开')
        escape = steps[order.index('control-escape')]
        self.assertEqual(('key', KEY_ESCAPE), escape.action)
        self.assertEqual('', escape.gap, 'ESC 在物品箱上有消费方：是可见变化断言，不是缺口')
        self.assertEqual('游戏内', escape.context, '按压落点写清是游戏内')
        points = {step.sid: step.expect for step in steps if 'translation' in step.plane}
        self.assertEqual({'translate-title': '#seg:56e48', 'translate-scene': '#seg:56e80',
                          'translate-menu': '#seg:75178'}, points, '三处观测点各认自己的池记录')

    class _Shots:
        """Screenshot stub: the verdict never reads the archived frames back."""

        def screenshot(self, path):
            Path(path).write_bytes(b'stub')

    def translation_point(self, step, probe, name='01-translate-title', mount='', engine='aoi'):
        """`_translation_point` with the log probe and the pixel delta stubbed."""
        from unittest import mock

        work = Path(tempfile.mkdtemp(prefix='p2a-planes-'))
        self.addCleanup(shutil.rmtree, work, True)
        with mock.patch(f'{__name__}.frame_delta', return_value=0.0042), \
                mock.patch(f'{__name__}.translation_status', return_value=probe):
            return TestDeliveryPath._translation_point(
                None, self._Shots(), engine, step, work, name, mount=mount)

    def test_translation_point_never_passes_without_the_log(self):
        point = self.translation_point

        bitmap = translation_step('translate-title', '标题后首屏', '位图标题：以「标题后首屏」替代')
        state, detail, action, change, ambient = point(bitmap, None)
        self.assertEqual('gap', state, '无 logcat 出口时翻译面必须是缺口，不能是 passed')
        self.assertIn('像素差只证明画面在动', detail)
        self.assertEqual('observe', action)
        self.assertEqual('0.0042', change)
        self.assertEqual('-', ambient)
        self.assertEqual('gap', point(bitmap, {'matched': ['aoi:sav:1'],
                                               'counts': {'matched': 1, 'missed': 0,
                                                          'missing_glyphs': 0}})[0],
                         '位图观测点即使 logcat 有行也不能算通过')
        self.assertEqual('gap', point(bitmap, {'matched': ['aoi:sav:1'],
                                               'counts': {'matched': 1, 'missed': 1,
                                                          'missing_glyphs': 0}})[0],
                         '位图观测点保持缺口，missed 只入证据，不算通过也不改判')
        self.assertEqual('gap', point(bitmap, {'matched': ['aoi:sav:1'], 'counts': None})[0],
                         '没有计数行时不能把「未报告」当零')
        scene = translation_step('translate-scene', '场景内文本')
        counts = {'matched': 1, 'missed': 0, 'missing_glyphs': 0}
        self.assertEqual('failed', point(scene, {'matched': [], 'counts': counts})[0],
                         '引擎前缀键未命中必须是 failed')
        missed = point(scene, {'matched': ['aoi:line:1'], 'counts': dict(counts, missed=1)})
        self.assertEqual('passed', missed[0],
                         '会话级 missed 非零不否决本面命中：总量只入证据')
        self.assertIn('missed=1', missed[1], 'missed 总数仍随 detail 进证据')
        self.assertEqual('failed', point(scene, {'matched': ['aoi:line:1'],
                                                 'counts': dict(counts, missing_glyphs=1)})[0],
                         'missing_glyphs 非零必须是 failed')
        self.assertEqual('passed', point(scene, {'matched': ['aoi:line:1'], 'counts': counts},
                                          '02-translate-scene')[0])
        # 带本面 key 的观测点：别的面命中不能顶替，本面记录命中才算（`expect` 的尾段是
        # 游戏自己的池记录，前缀是抽取指纹）。
        pinned = translation_step('translate-menu', '菜单文案', expect='#seg:75178')
        self.assertEqual('failed', point(pinned, {'matched': ['aoi:x#seg:56e80'],
                                                 'counts': counts})[0],
                         '本面 key 未命中必须 failed：别面命中不能顶替本面')
        self.assertEqual('passed', point(pinned, {'matched': ['aoi:x#seg:75178'],
                                                 'counts': counts})[0])

    def test_session_missed_total_is_evidence_never_a_veto(self):
        """全局 missed 是会话总量：只入证据，不否决本面命中（09.4 口径）。

        attempt4 的 matched=3654 missed=5481 不阻塞菜单面：运行时只报总量、不报逐 key
        miss，表外文本（人名、版本串）本来就合法 miss。本面判据只认该面 expect key 在
        matched 且 `missing_glyphs=0`；缺表/探不到行仍走具名 gap，未命中仍 failed。
        """
        counts = {'matched': 3654, 'missed': 5481, 'missing_glyphs': 0}
        menu = translation_step('translate-menu', '菜单文案', expect='#seg:75178')
        state, detail, *_ = self.translation_point(
            menu, {'matched': ['aoi:x#seg:75178'], 'counts': counts})
        self.assertEqual('passed', state,
                         '本面 key 命中 + missing_glyphs=0 即通过，全局 missed 不否决')
        self.assertIn('missed=5481', detail, '总量随 verdict 进 tsv 证据')
        self.assertIn('本面 key #seg:75178 已命中', detail)
        self.assertEqual('failed', self.translation_point(
            menu, {'matched': ['aoi:x#seg:56e80'], 'counts': counts})[0],
                         '别面命中仍不能顶替本面记录')
        self.assertEqual('failed', self.translation_point(
            menu, {'matched': ['aoi:x#seg:75178'],
                   'counts': dict(counts, missing_glyphs=1)})[0],
                         'missing_glyphs 非零仍是 failed')
        line = translation_step('translate-scene', '场景内文本')
        self.assertEqual('passed', self.translation_point(
            line, {'matched': ['aoi:line:1'], 'counts': counts})[0],
                         '无 expect 的观测点按引擎前缀键命中判通过')

    def test_pasture_choice_is_the_rest_screen_three_option_group(self):
        """rest screen 页确实呈现三选项（关于病原体/关于感染者/可以了。）：choice 是断言步。

        docs/native-api/pasture.md §16.2 把 rest screen（0x488100）列为含 0x07 x3 的
        15 记录页，story.rs TUTORIAL_ANSWERS 的第三个答案 0x488e38 载入分支页；旧版的
        「该台未呈现此界面」缺席陈述已不成立（选中第三行的 7-tap 序列在模拟器上实测
        选项屏呈现并载入分支页）。反例：absent 与 gap 不能同置，absent 步不进面统计；
        transition 的独立界面缺席保持原样。
        """
        steps = pasture_steps()
        choice = next(step for step in steps if step.sid == 'choice')
        self.assertEqual(('taps', [(1200, 540)] * 7), choice.action,
                         '前 6 次确认推到选项屏，第 7 次落第三行「可以了。」')
        self.assertEqual('', choice.gap, 'choice 是断言步，不是缺口')
        self.assertEqual('', choice.absent, 'choice 已实证呈现，不能再记 absent')
        self.assertEqual('游戏内', choice.context)
        self.assertIs(LINE_DELTA, choice.min_delta, '行级对照取 LINE_DELTA')
        for word in ('0x488100', 'TUTORIAL_ANSWERS', '0x488e38', '0x07'):
            self.assertIn(word, choice.note, f'choice 理由须点名 {word}')
        transition = next(step for step in steps if step.sid == 'transition')
        self.assertTrue(transition.absent.startswith('该台无独立转场界面'),
                        f'transition 的缺席必须点名该台无独立界面：{transition.absent!r}')
        self.assertIn('story.rs:703-722', transition.absent,
                      '理由须引该台实测（转场记录 1 随 page 帧呈现）')
        self.assertGreaterEqual(len(transition.absent.strip()), 20)
        applicable = [step.sid for step in DELIVERY['pasture']['steps'] if not step.absent]
        self.assertIn('choice', applicable, 'choice 是断言步，进面统计')
        self.assertNotIn('transition', applicable, 'absent 步不进面统计：不计通过也不计红')
        for sid in ('quicksave', 'quickload', 'backlog', 'auto'):
            self.assertTrue(next(step for step in steps if step.sid == sid).absent,
                            f'{sid} 保持原生缺席')

    def test_pasture_arrows_are_asserted_steps(self):
        """方向四键改为断言步：gap 清空，实测低于阈值即 failed 并带数（不再是静态缺口）。

        attempt4/5 的静态 gap 是因为修复前键在指针门前被跳过；52646dc5 + da483f28 落地后
        没有理由再跳过断言。反例：0.004 < 0.010 的实测必须判 failed 且带 0.0040。
        """
        steps = {step.sid: step for step in pasture_steps()}
        for sid, code in (('control-up', KEY_UP), ('control-down', KEY_DOWN),
                          ('control-left', KEY_LEFT), ('control-right', KEY_RIGHT)):
            with self.subTest(step=sid):
                step = steps[sid]
                self.assertEqual('', step.gap, '方向键不再是具名缺口：低于阈值要判红')
                self.assertEqual(('key', code), step.action)
                self.assertEqual('control', step.plane)
                self.assertEqual(0.003, step.min_delta,
                                 '阈值按 EV36 预计帧差 ~0.54% 取 0.003：低于通行 1%，'
                                 '仍按 max(min_delta, 3×ambient) 与实测比较')
                self.assertIn('52646dc5', step.note, '历史机理留作注记')
                self.assertIn('da483f28', step.note)
        numbers = {'failure': None, 'alive': True, 'ambient_value': 0.0,
                   'change_value': 0.002, 'change': '0.0020', 'ambient': '0.0000'}
        state, detail = TestDeliveryPath._judge(None, steps['control-up'], numbers)
        self.assertEqual('failed', state, '断言步低于阈值必须红，不得退化为 gap')
        self.assertIn('0.0020', detail, '失败带实测数，不写静态缺口文本')

    def test_pasture_translation_points_are_judged_on_their_own_records(self):
        """挂表构建上三处翻译点是判定步：本面记录命中 + 零缺字即通过。

        反例：未挂表 → 具名 gap（绝不 passed）；别面记录命中不能顶替本面 → failed。
        """
        points = {step.sid: step for step in pasture_steps() if 'translation' in step.plane}
        expected = {'translate-title': '#seg:56e48', 'translate-scene': '#seg:56e80',
                    'translate-menu': '#seg:75178'}
        self.assertEqual(set(expected), set(points), '翻译面仍是三处')
        counts = {'matched': 9, 'missed': 5481, 'missing_glyphs': 0}
        for sid, expect in expected.items():
            with self.subTest(step=sid):
                step = points[sid]
                self.assertEqual('', step.gap, '挂表时翻译点是判定步，不是缺口')
                self.assertEqual(expect, step.expect, '每面认自己的池记录')
                state, detail, *_ = self.translation_point(
                    step, {'matched': [f'pasture:x{expect}'], 'counts': counts},
                    engine='pasture')
                self.assertEqual('passed', state, f'{sid} 本面记录命中应通过')
                self.assertIn('missing_glyphs=0', detail)
        state, detail, *_ = self.translation_point(
            points['translate-title'], None, mount=NO_MOUNT, engine='pasture')
        self.assertEqual('gap', state, '无译文构建记具名缺口，不把「没挂表」当通过')
        self.assertIn(FACES_ENV, detail)
        state, *_ = self.translation_point(
            points['translate-menu'], {'matched': ['pasture:x#seg:56e80'], 'counts': counts},
            engine='pasture')
        self.assertEqual('failed', state, '别面命中不能顶替本面记录')

    def test_pasture_cancel_is_asserted_on_the_item_box(self):
        """BACK 投 MOUSE_RIGHT 脉冲，在物品箱内走 0x4154db 关箱：可见变化断言。

        反例：0.001 < 0.010 的实测必须判 failed 并带数；标题无消费方只入注记，不改判。
        """
        steps = pasture_steps()
        order = [step.sid for step in steps]
        cancel = steps[order.index('control-cancel')]
        self.assertEqual(('key', KEY_BACK), cancel.action, 'BACK 是 keyevent 4')
        self.assertEqual('', cancel.gap, '物品箱有右键消费方：断言可见变化，不是缺口')
        self.assertEqual('游戏内', cancel.context)
        self.assertIn('0x4154db', cancel.note, '理由点名原生右键关箱路径')
        self.assertIn('8246b8f', cancel.note, '宿主脉冲接线随注记')
        self.assertLess(order.index('item-box-reopen'), order.index('control-cancel'),
                        '断言要有一个打开的箱面')
        numbers = {'failure': None, 'alive': True, 'ambient_value': 0.0,
                   'change_value': 0.001, 'change': '0.0010', 'ambient': '0.0000'}
        state, detail = TestDeliveryPath._judge(None, cancel, numbers)
        self.assertEqual('failed', state, '断言步低于阈值必须红，不得退化为 gap')
        self.assertIn('0.0010', detail)

    # ---- Pasture：命令条六槽矩阵（槽 0 委托开/关，槽 2/3 原生屏按红）----

    #: 命令条三槽的动作契约：图标列 x 2050、槽心 y 202/448/571（适配器几何：HIT_Y=135+STEP=82 的 1.5 倍；326/694/817 已实证）。
    COMMAND_BAR = {'command-commissions': ('tap', 2050, 202),
                   'command-network': ('tap', 2050, 448),
                   'command-skills': ('tap', 2050, 571)}
    COMMAND_BAR_SLOTS = (('command-commissions', '委托'), ('command-network', '网络'),
                         ('command-skills', '技能'))

    def command_bar_violations(self, steps):
        """命令条三槽的断言面：返回违规清单，空表 = 三步都是菜单面游戏内的断言步。

        槽 0（委托）/2（网络）/3（技能）都是该台命令条上的原生屏，缺的只是适配器里的
        分派（`Open`：槽 0 的委托屏上游在途，槽 2/3 的原生屏态 6/7 未回收）：把它们记成
        `absent`（「该台没有」）或 `gap`（「本台不可达」）就是把适配器缺口洗成游戏缺口，
        正是 2026-12-09 owner 抓到的假绿形态。返回清单而非直接断言，好让反例用例证明本
        检查不是空转。
        """
        problems = []
        by = {step.sid: step for step in steps}
        for sid, slot in self.COMMAND_BAR_SLOTS:
            step = by.get(sid)
            if step is None:
                problems.append(f'缺 {sid}：命令条槽没有按')
                continue
            if step.absent:
                problems.append(f'{sid} 记 absent：{slot}屏是原生屏，不得按缺席洗净')
            if step.gap:
                problems.append(f'{sid} 记 gap：适配器 Open 未落地不得按本台缺口洗净')
            if step.action is None:
                problems.append(f'{sid} 没有动作：action=None 的失败骨架不算按过')
            if step.plane != 'menu':
                problems.append(f'{sid} 不在菜单面：{step.plane!r}')
            if step.context != '游戏内':
                problems.append(f'{sid} 的 context 不是游戏内：{step.context!r}')
            if step.min_delta <= 0:
                problems.append(f'{sid} 不是断言步：min_delta={step.min_delta!r}')
            if slot not in step.note:
                problems.append(f'{sid} 的注记没点名 {slot}：{step.note!r}')
            # The note must say WHERE the gap stood: the adapter's pending `Open`
            # (before the screen landed) or the fact that it is implemented now —
            # either way the verdict stays "the game has the screen".
            if 'Open' not in step.note and '已实现' not in step.note:
                problems.append(f'{sid} 的注记没说清 Open 状态：{step.note!r}')
        return problems

    def test_pasture_command_bar_matrix_is_asserted_on_the_game_screen(self):
        """命令条六槽矩阵：槽 1/4/5 由既有步覆盖，槽 0/2/3 在游戏屏按断言步。

        反例（2026-12-09 owner 核验的假绿）：四面证据全过，真机按命令条首个图标（槽 0，
        委托）却整局冻住——harness 从未按过槽 0/2/3，还把槽 0 想成日志屏。本用例要求表里
        真有这三步：菜单面、游戏内、带点名 委托/网络/技能 与 Open 的注记、坐标同列
        x 2050 的槽心；块在 page 的 SceneEnd 之后（表尾：首红不挡前序证据），槽 1/4/5 的
        覆盖写进注记，「原生无回溯」的缺席仍钉在故事对象上、不被命令条顶替。
        """
        steps = pasture_steps()
        by = {step.sid: step for step in steps}
        order = [step.sid for step in steps]
        self.assertEqual([], self.command_bar_violations(steps),
                         '命令条三槽必须是菜单面游戏内的断言步，不得记 absent/gap')
        for sid, action in self.COMMAND_BAR.items():
            self.assertEqual(action, by[sid].action,
                             f'{sid} 的坐标按图标列 x 2050 + 适配器几何的槽心 y')
        block = ('command-commissions', 'command-commissions-close',
                 'command-network', 'command-skills')
        self.assertEqual(list(block),
                         [sid for sid in order if sid in block],
                         '命令条块顺序：槽 0 开 → 关 → 槽 2 → 槽 3')
        self.assertLess(order.index('story-rest'), order.index('command-commissions'),
                        '命令条块在 story-rest 打开命令条闸门之后按（command_bar_gate）')
        self.assertLess(order.index('command-skills-close'), order.index('save'),
                        '命令条块在 DATA 屏（save）之前按：块尾 BACK 回到命令条屏')
        close = by['command-commissions-close']
        self.assertEqual(('key', KEY_BACK), close.action, '关委托屏用 BACK（右键脉冲）')
        self.assertEqual('menu', close.plane, '关闭步属菜单面：控制面键位表不因它加行')
        for covered in ('item-box', 'save', 'config'):
            self.assertIn(covered, by['command-commissions'].note,
                          f'矩阵注记必须点名既有步覆盖的槽：{covered}')
        backlog = by['backlog']
        self.assertTrue(backlog.absent and '故事对象' in backlog.absent,
                        '「原生无回溯」缺席仍按故事对象判：命令条槽 0 是委托，不是历史回溯')

    def test_pasture_command_bar_honesty_pin_is_a_real_check(self):
        """变异守卫：槽 0/2/3 任一置 absent 或 gap，检查必须报违规。

        反例形态：absent 写「原生无此屏」、gap 写「本台不可达」——两者都把适配器的 Open
        缺口洗成游戏缺口。真表为空、每种变异非空，才证明上一条用例的绿不是空转；抽掉
        注记、抽掉动作、改面或删掉整步同样算「没按」，检查也要报。
        """
        self.assertEqual([], self.command_bar_violations(pasture_steps()), '真表必须零违规')
        for sid, _ in self.COMMAND_BAR_SLOTS:
            for field in ('absent', 'gap'):
                with self.subTest(step=sid, field=field):
                    steps = pasture_steps()
                    setattr(next(step for step in steps if step.sid == sid), field,
                            '原生无此屏' if field == 'absent' else '本台不可达')
                    self.assertTrue(self.command_bar_violations(steps),
                                    f'{sid} 置 {field} 后检查仍为空：诚实性检查在空转')
        steps = pasture_steps()
        next(step for step in steps if step.sid == 'command-network').note = '网络屏'
        self.assertTrue(self.command_bar_violations(steps), '注记不点名 Open 的步不合格')
        steps = pasture_steps()
        next(step for step in steps if step.sid == 'command-skills').action = None
        self.assertTrue(self.command_bar_violations(steps), 'action=None 的 failed 骨架不合格')
        steps = pasture_steps()
        next(step for step in steps if step.sid == 'command-commissions').plane = 'control'
        self.assertTrue(self.command_bar_violations(steps), '不在菜单面的步不合格')
        steps = [step for step in pasture_steps() if step.sid != 'command-commissions']
        self.assertTrue(self.command_bar_violations(steps), '缺步同样是「没按」')

    # ---- Aoi：AGS 键面、Office c-bar 存读往返、pro00 跨段与三面译文 ----

    def test_aoi_control_presses_are_the_ags_key_table(self):
        """控制面：四方向/ESC 是断言步（端口声明选框/存窗关闭），ENTER 可见变化，cancel 按住 Ctrl。

        反例：把方向改回缺口（选框已可见）、把 ESC 换回标题无消费缺口、把 control-enter
        改成缺口、把 cancel 换回零时长对，本用例即红。标题轮询本身只读指针 + 0x1403，
        键盘选择是端口声明层（PORT_TITLE_FORWARD/BACK，选框 TITLE_MARKER_VISUAL_ID）。
        """
        steps = {step.sid: step for step in aoi_steps()}
        for sid, code in (('control-up', KEY_UP), ('control-down', KEY_DOWN),
                          ('control-left', KEY_LEFT), ('control-right', KEY_RIGHT)):
            with self.subTest(step=sid):
                step = steps[sid]
                self.assertEqual(('key', code), step.action)
                self.assertEqual('', step.gap, f'{sid} 已有可见消费方')
                self.assertEqual('标题', step.context)
                self.assertEqual(0.0005, step.min_delta,
                                 '选框移动实测 0.0008（ambient 0.0000），档取 0.0005')
                self.assertIn('SELECT', step.note)
        escape = steps['control-escape']
        self.assertEqual(('key', KEY_ESCAPE), escape.action,
                         'ESC 在模态链里关闭上一段留下的存窗')
        self.assertEqual('', escape.gap)
        self.assertEqual('游戏内', escape.context)
        self.assertIn('0x1002', escape.note)
        enter = steps['control-enter']
        self.assertEqual(('key', KEY_ENTER), enter.action)
        self.assertEqual('control', enter.plane, 'play 面由第二趟会话的 choice 承担')
        self.assertEqual('', enter.gap)
        self.assertEqual(0.003, enter.min_delta)
        self.assertIn('0x1403', enter.note)
        self.assertIn('0x18e', enter.note)
        cancel = steps['control-cancel']
        self.assertEqual(('longkey', KEY_CTRL), cancel.action,
                         '取消读 MessageWnd 的按住掩码 cnt，必须用长按形态')
        self.assertEqual('', cancel.gap)
        self.assertEqual('游戏内', cancel.context)
        self.assertIn('0x1002', cancel.note)

    def test_aoi_save_load_round_trip_stays_wired(self):
        """菜单面完成项 = Office c-bar 存 → 关窗 → 设置/回标题 → 重入 → 读，动作不是 None。

        反例：把 save/load 的动作改回 None（旧版 menu_steps 的形态）本用例即红；设备像素
        坐标锁在 2.25x + (480,0) 的换算上。
        """
        steps = aoi_steps()
        by = {step.sid: step for step in steps}
        order = [step.sid for step in steps]
        save = by['save']
        self.assertEqual(('taps', [(1700, 943), (1555, 142), (1555, 142)]), save.action,
                         'c02 SAVE 精灵设备实测中心 (1700,943)；slot 0 行带 (0x142,0x2a) 中心 '
                         '画布 (478,63)→设备 (1555,142)')
        self.assertEqual('', save.gap)
        self.assertEqual(0.01, save.min_delta)
        self.assertIn('ofc_c02', save.note)
        self.assertEqual(('longkey', KEY_CTRL), by['window-return'].action,
                         '存窗的 0x1002 返回由独立关窗步承担（长按让 down 跨帧），开/关各一次')
        load_window = by['load-window']
        self.assertEqual(('tap', 1645, 1020), load_window.action)
        self.assertEqual('', load_window.gap)
        self.assertIn('ofc_c03', load_window.note)
        load = by['load']
        self.assertEqual(('taps', [(1555, 142), (1555, 142)]), load.action,
                         '读窗帧为基线：选槽+确认两步对「开着的窗」判定离帧，'
                         '不与载入后的同画面净差混淆')
        self.assertEqual('', load.gap)
        self.assertIn('0x4228af', load.note)
        self.assertLess(order.index('save'), order.index('window-return'))
        self.assertLess(order.index('window-return'), order.index('config'))
        self.assertLess(order.index('config'), order.index('return_title'))
        self.assertLess(order.index('return_title'), order.index('menu-reentry'))
        self.assertLess(order.index('menu-reentry'), order.index('load-window'))
        self.assertLess(order.index('load-window'), order.index('load'))
        pressing = [step.sid for step in steps if step.action is not None and not step.absent]
        self.assertEqual('load', pressing[-1],
                         'load 仍是该会话的最后一个剧情按压步')
        self.assertEqual(
            ['modal-blank-nonpassthrough', 'modal-save-window', 'control-escape',
             'modal-occupied-slot', 'modal-dismiss-window'],
            order[order.index('window-return') + 1:order.index('window-return') + 6],
            '模态链紧跟存窗会话：非穿透→开窗留证→ESC 关窗（控面）→占用槽直写（菜单面），'
            '此时脚本未 halt、Office 轮询在跑，存窗才真正可开')
        self.assertNotIn('save', [step.sid for step in steps if step.absent])
        self.assertNotIn('load', [step.sid for step in steps if step.absent])

    def test_aoi_play_crossing_is_the_prologue_exit(self):
        """游玩面：OP 窗的「不看」以 0x1a0 的 0x06 对结束 pro00，回 Office 场景段。

        反例：低于阈值必须红（带实测数），不得退化为 gap；choice 必须带 menu,play 两个
        平面，并在第二趟标题进入之后、存窗之前。
        """
        steps = aoi_steps()
        order = [step.sid for step in steps]
        play = [step for step in steps if 'play' in step.plane]
        self.assertEqual(['choice'], [step.sid for step in play],
                         '游玩面是一次场景切换：pro00 OP 场景 → Office 场景段')
        choice = play[0]
        self.assertEqual(('tap', 1200, 891), choice.action, '不看 选项行的设备像素')
        self.assertEqual('menu,play', choice.plane, '同一次按压覆盖菜单与游玩两面')
        self.assertEqual('', choice.gap)
        self.assertEqual(0.001, choice.min_delta,
                         'fourplane-attempt4 实测 0.0023（OP 询问窗整窗离帧），'
                         'ambient 0.0000，取 0.001')
        self.assertLess(order.index('menu-enter'), order.index('choice'),
                        '第二趟标题进入后才有 OP 窗')
        self.assertLess(order.index('choice'), order.index('save'),
                        '跨段回 Office 后才开 c-bar 存窗')
        self.assertIn('0x1a0', choice.note)
        self.assertIn('0x06', choice.note)
        self.assertIn('_AgsTaskFreeChildAll', choice.note)
        numbers = {'failure': None, 'alive': True, 'ambient_value': 0.0,
                   'change_value': 0.0004, 'change': '0.0004', 'ambient': '0.0000'}
        state, detail = TestDeliveryPath._judge(None, choice, numbers)
        self.assertEqual('failed', state, '断言步低于阈值必须红，不得退化为 gap')
        self.assertIn('0.0004', detail)

    def test_aoi_translation_points_are_judged_on_their_own_records(self):
        """挂表构建上三处翻译点是判定步：本面记录命中 + 零缺字即通过。

        09.4 面表（W5-L10N14）把位图标题/菜单面按替代记录 #48/#47 占位，场景面是文本记录
        #46；反例：未挂表 → 具名 gap（绝不 passed）；别面记录命中不能顶替本面 → failed；
        missing_glyphs 非零 → failed。
        """
        work = Path(tempfile.mkdtemp(prefix='p2a-aoi-faces-'))
        self.addCleanup(shutil.rmtree, work, True)
        faces_path = Path(work) / 'faces.json'
        faces_path.write_text(json.dumps({'aoi': {
            'title': {'gap': '标题是位图：tit_a00.iph 天空帧 + tit_a01..a04.iph 菜单项',
                      'observation': '标题后首屏第一条文本行（OP 提示窗的正文行）',
                      'substitute': {'key': 'aoi:pro00.txt#48',
                                     'target': '　要看这段ＯＰ吗？'}},
            'menu': {'gap': '存档/设置界面为位图（sav_c00/sys_a00 满屏精灵）',
                     'observation': '同一首屏第二条选项行（OP 提示窗的「不看」）',
                     'substitute': {'key': 'aoi:pro00.txt#47', 'target': '不观看'}},
            'scene': {'key': 'aoi:pro00.txt#46', 'target': '观看'},
        }}, ensure_ascii=False), encoding='utf-8')
        faces = l10n_faces(faces_path, 'aoi')
        self.assertEqual(['title', 'menu', 'scene'], [face['face'] for face in faces])
        self.assertEqual(['aoi:pro00.txt#48', 'aoi:pro00.txt#47', 'aoi:pro00.txt#46'],
                         [face['key'] for face in faces], '缺口面以 substitute 的 key 占位')
        self.assertTrue(faces[0]['gap'] and faces[1]['gap'])
        self.assertFalse(faces[2]['gap'])
        points = {step.sid: step for step in aoi_steps() if 'translation' in step.plane}
        expected = {'translate-title': '#48', 'translate-scene': '#46',
                    'translate-menu': '#47'}
        self.assertEqual(set(expected), set(points), '翻译面仍是三处')
        counts = {'matched': 3, 'missed': 5481, 'missing_glyphs': 0}
        for sid, expect in expected.items():
            with self.subTest(step=sid):
                step = points[sid]
                self.assertEqual('', step.gap, '挂表时翻译点是判定步，不是缺口')
                self.assertEqual(expect, step.expect, '每面认自己的记录')
                state, detail, *_ = self.translation_point(
                    step, {'matched': [f'aoi:x{expect}'], 'counts': counts})
                self.assertEqual('passed', state, f'{sid} 本面记录命中应通过')
                self.assertIn('missing_glyphs=0', detail)
        self.assertEqual('failed', self.translation_point(
            points['translate-title'], {'matched': ['aoi:x#46'], 'counts': counts})[0],
            '别面记录命中不能顶替标题面的 #48')
        self.assertEqual('failed', self.translation_point(
            points['translate-scene'], {'matched': ['aoi:x#46'],
                                        'counts': dict(counts, missing_glyphs=1)})[0],
            '缺字必须 failed')
        state, detail, *_ = self.translation_point(
            points['translate-scene'], None, mount=NO_MOUNT)
        self.assertEqual('gap', state, '无译文构建记具名缺口，不把「没挂表」当通过')
        self.assertIn(FACES_ENV, detail)

    # ---- Bishop：重写标题的键面、存档夹具与跨段步（主机侧钉住设备步法） ----

    def _bishop_game(self, directory):
        """A synthetic game tree carrying the two facts the save fixture reads.

        The container comes from the 09.1e fixture builder (one `0x1d` site at code
        offset 1); descriptor 6/7 is patched to a five-name variable table so the
        fixture's count derivation is exercised instead of reading a zero.
        """
        from tests.test_bishop_localization import build_bsxx, message_site_code

        first, _, _ = message_site_code()
        blob = bytearray(build_bsxx(['「一行目」'], first))
        struct.pack_into('<I', blob,
                         bishop_localization.DESCRIPTOR_BASE + 8 * 6 + 4, 4 * 5)
        game = Path(directory) / 'game'
        (game / 'data').mkdir(parents=True)
        (game / 'data' / 'bsxx.dat').write_bytes(bytes(blob))
        return game

    def test_bishop_title_presses_are_the_menu_key_set(self):
        """控制面：四方向 + CTRL 取消 + ESC + ENTER 全部是重写标题键面的断言步。

        反例：把任一断言键改回 gap 或换成 tap，本用例即红（title_scene.rs:27-31 的
        键表含 UP/DOWN/LEFT/RIGHT/ENTER/ESCAPE/CTRL，CTRL 与 ESCAPE 同走取消分支）。
        """
        steps = {step.sid: step for step in bishop_steps()}
        for sid, code, floor in (('control-up', KEY_UP, 0.001),
                                 ('control-cancel', KEY_CTRL, 0.001),
                                 ('control-down', KEY_DOWN, 0.001),
                                 ('control-right', KEY_RIGHT, 0.001),
                                 ('control-left', KEY_LEFT, 0.001),
                                 ('control-escape', KEY_ESCAPE, 0.003),
                                 ('control-enter', KEY_ENTER, 0.01)):
            with self.subTest(step=sid):
                step = steps[sid]
                self.assertEqual(('key', code), step.action)
                self.assertEqual('', step.gap, f'{sid} 是断言步，不是缺口')
                self.assertEqual(floor, step.min_delta)
                self.assertIn('title_scene.rs', step.note, '断言理由须引重写标题的键面')
        self.assertIn('menu', steps['control-enter'].plane.split(','),
                      '开始 同一次按压完成菜单项')
        for step in bishop_steps():
            if not step.action:
                continue
            with self.subTest(step=step.sid):
                self.assertIn(step.action[0], ('key', 'seq', 'restart', 'probe'))
                self.assertNotIn("'tap'", repr(step.action),
                                 f'{step.sid} 用了未证实的指针坐标')

    def test_bishop_save_fixture_carries_the_envelope_and_the_machine_facts(self):
        """夹具合法：信封四段 + schema-1 快照；机器事实取自游戏自己的 bsxx.dat。

        反例（逐条按名失败，等价 save.rs 的 decode 校验）：截断、改 magic、改
        schema、改载荷一字节（校验和）都必须 raise，不得把坏夹具交给设备。
        """
        work = Path(tempfile.mkdtemp(prefix='p2a-bishop-save-'))
        self.addCleanup(shutil.rmtree, work, True)
        game = self._bishop_game(work)
        payload, info = bishop_save_bytes(game)
        self.assertEqual(b'BSXSAVE1', payload[:8])
        schema, length, checksum = struct.unpack_from('<III', payload, 8)
        self.assertEqual(1, schema)
        self.assertEqual(len(payload) - 20, length)
        body = payload[20:]
        self.assertEqual(bishop_fnv1a(body), checksum, 'FNV-1a 32 覆盖载荷')
        snapshot = bishop_decode_save(payload)
        machine = snapshot['machine']
        self.assertEqual('game', snapshot['scene'])
        self.assertTrue(machine['game_execution'], 'Game 场景存档必须带执行策略')
        self.assertEqual([None] * 5, machine['variables'], '变量数取描述符 6/7 表')
        self.assertEqual([None] * 4, machine['registers'], '参数寄存器恒为 4')
        self.assertEqual(1, machine['pc'], 'pc = 首个 0x1d 站点 - 代码块偏移')
        self.assertEqual(info['pc'], machine['pc'])
        self.assertIsNone(machine['label'])
        self.assertIsNone(machine['label_name'])
        self.assertIsNone(machine['message'])
        self.assertFalse(machine['message_wait'])
        broken = bytearray(payload)
        struct.pack_into('<I', broken, 8, 2)
        for mutant, word in ((payload[:-4], '长度'), (b'BSXSAVE2' + payload[8:], 'magic'),
                             (bytes(broken), 'schema'),
                             (payload[:25] + bytes([payload[25] ^ 0xFF]) + payload[26:],
                              '校验和')):
            with self.subTest(word=word):
                with self.assertRaisesRegex(ValueError, word):
                    bishop_decode_save(mutant)

    def test_bishop_title_load_is_a_wired_key_sequence(self):
        """菜单面完成项 = 标题 读取 载入，且是键序列 + run-as 夹具，不是 None。

        反例：把 load 的动作改回 None（旧版 13 步全 None 的形态）本用例即红。
        """
        steps = {step.sid: step for step in bishop_steps()}
        load = steps['load']
        self.assertIsNotNone(load.action, '读档步承载菜单面完成项，不能是 None')
        self.assertEqual('seq', load.action[0])
        self.assertEqual(['key', 'key', 'key'], [sub[0] for sub in load.action[1]],
                         '标题没有已证指针：列槽与载入必须全靠键位')
        self.assertEqual([KEY_UP, KEY_ENTER, KEY_ENTER],
                         [sub[1] for sub in load.action[1]],
                         '关设置后 cursor=2：UP 到 读取、首确认列槽、次确认载入')
        self.assertEqual('', load.gap)
        self.assertIn('save.rs', load.note)
        order = [step.sid for step in bishop_steps()]
        self.assertLess(order.index('load-list'), order.index('control-escape'),
                        '列槽态要被 escape 的清诊断步观测')
        self.assertLess(order.index('config-close'), order.index('load'),
                        '设置覆层关闭后才做载入（cursor 2 → UP 到 读取）')
        self.assertIs(bishop_write_fixture, DELIVERY['bishop']['fixture'],
                      '夹具写入必须挂在 DELIVERY 上，由 _run_delivery 在 am start 前调用')
        self.assertTrue(BISHOP_SAVE_PATH.endswith('bishop/rewrite/no001'),
                        '槽位路径必须指向适配器自己的 rewrite 目录')

    def test_bishop_play_step_walks_the_seven_lines_to_the_crossing(self):
        """游玩面：开始 后七次确认把 L07_001 的七行推到 L02_000 首行（一次跨段）。

        反例：低于阈值必须红（带实测数），不得退化为 gap；步序必须在 开始 之后。
        """
        steps = bishop_steps()
        order = [step.sid for step in steps]
        play = [step for step in steps if 'play' in step.plane]
        self.assertEqual(1, len(play), '游玩面是一次场景切换')
        step = play[0]
        self.assertEqual(('seq', [('key', KEY_ENTER)] * 7), step.action,
                         'L07_001 七行之后第七次确认跨入 L02_000 首行')
        self.assertLess(order.index('control-enter'), order.index(step.sid),
                        '跨段在 开始 进入 Game 之后')
        self.assertIn('36939', step.note, '理由引 L07_001 首个池记录')
        self.assertIn('8808', step.note, '理由引 L02_000 首个池记录')
        self.assertEqual(0.0015, step.min_delta)
        numbers = {'failure': None, 'alive': True, 'ambient_value': 0.0,
                   'change_value': 0.001, 'change': '0.0010', 'ambient': '0.0000'}
        state, detail = TestDeliveryPath._judge(None, step, numbers)
        self.assertEqual('failed', state, '断言步低于阈值必须红，不得退化为 gap')
        self.assertIn('0.0010', detail, '失败带实测数')

    # ---- Artemis：标题按钮=菜单、click2 三行译文面与 bg17a 跨段（主机侧钉住设备步法） ----

    def test_artemis_translation_points_are_the_click2_lines(self):
        """三处译文面 = 00_pro 前三条正文；title/menu 按 W5-L10N14 站替代记录。

        09.4 面表（`/tmp/p2a-l10n-faces-artemis.json`）：title/menu 是无池键的位图面，
        分别以 `script/00_pro.ast#974:1`、`#977:1`（第 1/2 次按压后上屏的第二/三条正文）
        替代；scene 是文本面 `#971:1`。反例：把 title 的 expect 换成 #971:1（本面记录未
        命中）→ failed；别面记录不能顶替；未挂表 → 具名 gap（绝不 passed）。
        """
        work = Path(tempfile.mkdtemp(prefix='p2a-artemis-faces-'))
        self.addCleanup(shutil.rmtree, work, True)
        faces_path = Path(work) / 'faces.json'
        faces_path.write_text(json.dumps({'artemis': {
            'title': {'gap': '标题面无池键：title/bg 与 start/load/config 五项按钮在 '
                             'csv.ui_title 里只有 file= 精灵、clip 与坐标',
                      'observation': '标题后首屏（title_start -> readScriptStart("00_pro")）'
                                     'click2 第 1 次点击后上屏的第二条正文',
                      'substitute': {'key': 'artemis:script/00_pro.ast#974:1',
                                     'target': '车站跟前竟一个人也没有'}},
            'menu': {'gap': '菜单面未达且无池键：ui_title、ui_backlog、存档与 config 各界面'
                            '同为位图按钮（file=+clip），系统界面无 .ast 文本',
                     'observation': '同一 click2 循环第 2 次点击后上屏的第三条正文',
                     'substitute': {'key': 'artemis:script/00_pro.ast#977:1',
                                    'target': '听说从港口来的电车一天只有三班'}},
            'scene': {'key': 'artemis:script/00_pro.ast#971:1',
                      'target': '「呼……总算到了。约的地方应该就是这儿吧」'},
        }}, ensure_ascii=False), encoding='utf-8')
        faces = l10n_faces(faces_path, 'artemis')
        self.assertEqual(['title', 'menu', 'scene'], [face['face'] for face in faces])
        self.assertEqual(['artemis:script/00_pro.ast#974:1',
                          'artemis:script/00_pro.ast#977:1',
                          'artemis:script/00_pro.ast#971:1'],
                         [face['key'] for face in faces], '缺口面以 substitute 的 key 占位')
        self.assertTrue(faces[0]['gap'] and faces[1]['gap'])
        self.assertFalse(faces[2]['gap'])
        points = {step.sid: step for step in artemis_steps() if 'translation' in step.plane}
        expected = {'translate-title': '#974:1', 'translate-scene': '#971:1',
                    'translate-menu': '#977:1'}
        self.assertEqual(set(expected), set(points), '翻译面仍是三处')
        for face, sid in zip(faces, ('translate-title', 'translate-menu', 'translate-scene')):
            self.assertTrue(face['key'].endswith(points[sid].expect),
                            f'{sid} 的 expect 必须是面表 key 的尾段（同一份契约）')
        counts = {'matched': 3, 'missed': 5481, 'missing_glyphs': 0}
        for sid, expect in expected.items():
            with self.subTest(step=sid):
                step = points[sid]
                self.assertEqual('', step.gap, '挂表时翻译点是判定步，不是缺口')
                self.assertEqual(expect, step.expect, '每面认自己的记录')
                state, detail, *_ = self.translation_point(
                    step, {'matched': [f'artemis:x{expect}'], 'counts': counts},
                    engine='artemis')
                self.assertEqual('passed', state, f'{sid} 本面记录命中应通过')
                self.assertIn('missing_glyphs=0', detail)
        self.assertEqual('failed', self.translation_point(
            points['translate-title'], {'matched': ['artemis:x#971:1'], 'counts': counts},
            engine='artemis')[0], '别面记录命中不能顶替标题面的 #974:1')
        self.assertEqual('failed', self.translation_point(
            points['translate-scene'], {'matched': ['artemis:x#971:1'],
                                        'counts': dict(counts, missing_glyphs=1)},
            engine='artemis')[0], '缺字必须 failed')
        state, detail, *_ = self.translation_point(
            points['translate-scene'], None, mount=NO_MOUNT, engine='artemis')
        self.assertEqual('gap', state, '无译文构建记具名缺口，不把「没挂表」当通过')
        self.assertIn(FACES_ENV, detail)
        self.assertIn('W5-L10N14', points['translate-title'].note, '替代点须点名面表规则')
        self.assertIn('W5-L10N14', points['translate-menu'].note)
        self.assertIn('#971:1', points['translate-scene'].note, '场景面认 00_pro 首条正文')

    def test_artemis_play_crosses_the_first_scene_cut(self):
        """游玩面：click2 链推到 00_pro 第 15 项——站前 bg18a 切到 bg17a。

        反例：按压次数改成别的、把跨段挪到进入之前、或低于阈值不判红，本用例即红。
        `msgoff`x2 + fg 撤除 + bg 更换是 00_pro 的第一处舞台切换（ast 第 15 项）。
        """
        steps = artemis_steps()
        order = [step.sid for step in steps]
        play = [step for step in steps if 'play' in step.plane]
        self.assertEqual(1, len(play), '游玩面是一次场景切换')
        step = play[0]
        self.assertEqual(('seq', [('key', KEY_ENTER)] * 12), step.action,
                         '12 次按压把 00_pro 推过第 15 项的 bg18a→bg17a 切换（内容时间驱动，按压数是推进量的下界；'
                         '2026-12-09 起判据=整轮日志窗的 `bg17a` lyc 边沿，帧判只作记录）')
        self.assertEqual(0.01, step.min_delta, '背景整帧更换取通行 1%')
        for word in ('bg18a', 'bg17a', 'msgoff', '第 15 项'):
            self.assertIn(word, step.note, f'跨段理由须点名 {word}')
        for before in ('enter', 'control-enter', 'translate-menu'):
            self.assertLess(order.index(before), order.index('play-scene'),
                            f'跨段必须在 {before} 之后')
        self.assertLess(order.index('play-scene'), order.index('control-escape'),
                        '取消对要观测 play 留在屏上的消息窗')
        self.assertEqual('bg17a', step.bg_edges, '游玩面按 bg17a 背景边沿判定')
        # One sheet only = no crossing; two sheets without bg17a (boot logo →
        # first scene) must ALSO be red — only the named target proves the
        # station → bg17a crossing. The frame numbers are recorded, never
        # decide (an animated scene's delta swamps them).
        numbers = {'failure': None, 'alive': True, 'ambient_value': 0.0,
                   'change_value': 0.002, 'change': '0.0020', 'ambient': '0.0000',
                   'log': 'image/bg/bg18a.png'}
        state, detail = TestDeliveryPath._judge(None, step, numbers)
        self.assertEqual('failed', state, '只有标题背景一个 sheet 必须红，不得退化为 gap')
        self.assertIn('未跨场景', detail)
        numbers['log'] = 'image/bg/bg02a.png|image/bg/bg18a.png'
        state, detail = TestDeliveryPath._judge(None, step, numbers)
        self.assertEqual('failed', state,
                         '两个 sheet 但没有 bg17a 必须红（引导 logo→首场景不算跨段）')
        self.assertIn('bg17a', detail)
        numbers['log'] = 'image/bg/bg17a.png|image/bg/bg18a.png'
        state, detail = TestDeliveryPath._judge(None, step, numbers)
        self.assertEqual('passed', state, f'命中 bg17a 且两个背景 sheet 即跨场景：{detail}')

    def test_artemis_control_and_menu_presses_follow_the_key_table(self):
        """控制面：游戏内方向四键各有真消费方（SBACK/CLICK/QSAVE/QLOAD）；ENTER/ESC/BACK 断言；开始=按钮 tap。

        反例：把方向键改回标题无消费缺口、把 control-enter 挪回标题、把 ESC/BACK 换成缺口、
        把开始改成 ENTER（标题的 CLICK 要有指针悬停填好的 btn.cursor）、把存档/读档/回溯/
        自动/跳过/回标题改回 None（旧版具名 gap），本用例即红。
        """
        steps = {step.sid: step for step in artemis_steps()}
        for sid, code, word in (('control-up', KEY_UP, 'SBACK'),
                                ('control-down', KEY_DOWN, 'CLICK'),
                                ('control-left', KEY_LEFT, 'QSAVE'),
                                ('control-right', KEY_RIGHT, 'QLOAD')):
            with self.subTest(step=sid):
                step = steps[sid]
                self.assertEqual(('key', code), step.action)
                self.assertEqual('', step.gap, f'{sid} 的 advkey 行有消费方：断言步')
                self.assertIn('control', step.plane.split(','), f'{sid} 是控制面')
                self.assertEqual('游戏内', step.context)
                self.assertIn(word, step.note, f'{sid} 的理由须点名 advkey 动作 {word}')
        self.assertEqual('control,menu', steps['control-left'].plane,
                         'LEFT=QSAVE 同一按压缩覆盖控制面与菜单面（快存）')
        self.assertIsNotNone(steps['control-left'].check,
                             'conf.dlg_qsave=1 无模态无画面变化：判据取 BOWS 槽设备核验')
        for word in ('dlg_qsave', 'conf.dlg_qsave=1', 'save_0064'):
            self.assertIn(word, steps['control-left'].note,
                          f'control-left 的直接快存理由须点名 {word}')
        self.assertNotIn('quicksave', steps,
                         '默认 conf.dlg_qsave=1 不经模态：快存由 control-left 设备核验承载')
        enter = steps['control-enter']
        self.assertEqual(('until', ('key', KEY_ENTER), 90, 2.0), enter.action,
                         '动画段内单按无边沿：循环按压至 click-wait 消费')
        self.assertEqual('', enter.gap, 'click2 的 @ 收一次按压：断言步不是缺口')
        self.assertEqual('游戏内', enter.context, 'ENTER 的消费方在游戏内，不在标题')
        self.assertEqual('control,menu', enter.plane, '同一次按压推进菜单面的首句')
        self.assertEqual(0.003, enter.min_delta)
        for word in ('0x15c320', 'buttons_pressed==0', 'adv_click'):
            self.assertIn(word, enter.note, f'ENTER 理由须点名 {word}')
        escape = steps['control-escape']
        cancel = steps['control-cancel']
        self.assertEqual(('key', KEY_ESCAPE), escape.action)
        self.assertEqual('游戏内', escape.context)
        self.assertEqual('', escape.gap, 'MWOFF 有消费方：断言可见变化')
        self.assertEqual(('key', KEY_BACK), cancel.action, 'BACK 是 keyevent 4')
        self.assertEqual('游戏内', cancel.context)
        self.assertEqual('', cancel.gap, 'BACK 是 exkey 等的 MWCLICK 按压：断言')
        for step in (escape, cancel):
            self.assertIn('msgoff', step.note, '两条取消都落 ui.asb 的 msgoff 标签')
            self.assertIn('MWCLICK', step.note)
        start = steps['enter']
        self.assertEqual(('tap', 850, 991), start.action,
                         'bt_start 画布中心 407,661 按 1.5x + x240 落设备像素')
        self.assertEqual('', start.gap, '标题按钮是本路径完成的菜单项')
        self.assertEqual('标题', start.context)
        self.assertIn('407,661', start.note)
        self.assertIn('1.5', start.note)
        self.assertIn('240', start.note)
        for sid in ('quickload', 'save', 'load', 'load-slot', 'backlog',
                    'backlog-close', 'auto', 'skip', 'return_title', 'reenter',
                    'config-messkip'):
            with self.subTest(step=sid):
                step = steps[sid]
                self.assertIsNotNone(step.action, f'{sid} 是实动作，不是 None')
                self.assertEqual('', step.gap, f'{sid} 有真实消费方：断言步')
                self.assertEqual('', step.absent, f'{sid} 已实证可达，不是 absent')
        self.assertEqual(('seq', [('key', 61), ('tap', 1740, 1012),
                                  ('tap', 1042, 580)]), steps['return_title'].action,
                         'skip 已停表 → TAB 存档屏 → bt_title → 模态 bt_yes（不再带停表 PAGE_UP）')
        self.assertGreaterEqual(steps['return_title'].settle, 6.0,
                                'return_title 的 reset 要重跑 boot/title_init，settle 留足重建时间')
        reenter = steps['reenter']
        self.assertEqual(('seq', [('tap', 850, 991), ('key', KEY_ENTER),
                                  ('key', KEY_ENTER), ('key', KEY_ENTER)]), reenter.action,
                         '回标题后重新点 bt_start（850,991）再确认 3 次：game_start 的 '
                         'wait time=1000 吃掉首按，堆栈须 ≥2 行供 sbck_init 预览上一行')
        self.assertEqual('', reenter.gap, 'reenter 是实动作，不是缺口')
        self.assertEqual('menu', reenter.plane,
                         'reenter 是菜单面；控制面七个 sid 由 CONTROL 全集钉住')
        for word in ('bt_start', '850,991', 'game_start', 'wait time=1000', 'log.stack ≥2'):
            self.assertIn(word, reenter.note, f'reenter 的理由须点名 {word}')
        order = [step.sid for step in artemis_steps()]
        self.assertLess(order.index('return_title'), order.index('reenter'),
                        'reenter 必须在 return_title 之后')
        self.assertLess(order.index('reenter'), order.index('control-up'),
                        'sceneback 必须在 reenter（健康态）之后')
        actionable = [step.sid for step in artemis_steps()
                      if step.action and step.action[0] in
                      ('tap', 'taps', 'key', 'longkey', 'seq', 'until', 'text', 'restart')]
        self.assertEqual('control-up', actionable[-1],
                         'sceneback 之后不得再有按键步骤：sback_delay→quickjump 改 btn.name 并'
                         '残留 flg.ui，ESC 与 bt_exit 都关不掉回退屏')
        self.assertNotIn('sceneback-close', steps,
                         'sceneback-close 不是原游戏必需菜单能力，且该零售数据下锁死退出面')
        sceneback = steps['control-up']
        for word in ('SBACK', 'ui.asb label=sceneback', 'sbck_init', 'sback_view',
                     'sback_delay', 'quickjump(no,"sback")', 'quickjump.lua:218',
                     'quickjump.lua:254-260', 'quickjump.lua:283', 'btn.name',
                     'keyconfig.lua:264-290', 'flg.ui', 'log.stack[max]',
                     '放在所有其它游戏内步骤之后'):
            self.assertIn(word, sceneback.note,
                          f'control-up 的 sceneback 理由须点名 {word}（锁死退出的零售根因）')
        self.assertEqual(('key', 92), steps['backlog'].action)
        self.assertEqual(('key', 61), steps['save'].action[1][0],
                         'save 首动作 TAB = surrogate F7(SAVE)')
        self.assertEqual(2, len(steps['save'].action[1]),
                         'conf.dlg_save=1 跳过确认模态：槽 1 按后即落盘，不再点 bt_yes')
        self.assertIn('dlg_save=1', steps['save'].note)
        self.assertEqual(('key', 59), steps['load'].action[1][1],
                         'load 第二动作 SHIFT = surrogate F8(LOAD)')
        self.assertEqual(('seq', [('taps', [(2102, 851), (2102, 851), (2054, 742)]),
                                  ('key', 92)]),
                         steps['skip'].action,
                         'auto 后首按 bt_menu 被 stopbyclick 消费停自动，次按开 ui_menu，第三按 '
                         'bt_skip 起跳过，尾按 PAGE_UP 停 skipmode 使下一步静止')
        self.assertIn('stopbyclick', steps['skip'].note)
        self.assertIn('autoskip_keystop', steps['skip'].note)
        # `advance-line` was dropped (2026-12-09): the menu substitute is the
        # `#977` record, which the time-driven prologue draws on its own
        # (translate-menu judges it from logcat), so a fixed press carrier
        # only added drift-sensitive verdicts.
        self.assertNotIn('advance-line', steps)

    # ---- SRPG Studio：标题滚动条键面、newGame 停点与标题/菜单/首条正文三面 ----

    def test_srpgstudio_control_surface_uses_real_cursor_and_config(self):
        """控制面：方向键在标题移动真实手型光标、左右键在设置屏移动音量光标、ESC 取消关闭设置。

        反例：把方向/左右/ESC 退回具名 gap（旧黑屏无光标时代），或把 CTRL 写成断言步。
        """
        steps = {step.sid: step for step in srpgstudio_steps()}
        for sid, code in (('control-up', KEY_UP), ('control-down', KEY_DOWN)):
            with self.subTest(step=sid):
                step = steps[sid]
                self.assertEqual(('key', code), step.action)
                self.assertEqual('', step.gap)
                self.assertEqual('标题', step.context)
                self.assertAlmostEqual(0.0009, step.min_delta)
                self.assertAlmostEqual(1.2, step.ambient_factor)
                self.assertIn('手型光标', step.note, '可见光标素材 menu_selectCursor 必须点名')
        for sid, code in (('control-right', KEY_RIGHT), ('control-left', KEY_LEFT)):
            with self.subTest(step=sid):
                step = steps[sid]
                self.assertEqual(('key', code), step.action)
                self.assertEqual('', step.gap)
                self.assertEqual('设置', step.context)
                self.assertAlmostEqual(0.0009, step.min_delta)
                self.assertAlmostEqual(1.2, step.ambient_factor)
                self.assertIn('音量', step.note)
        escape = steps['control-escape']
        self.assertEqual(('key', KEY_ESCAPE), escape.action)
        self.assertEqual('', escape.gap)
        self.assertEqual('设置', escape.context)
        self.assertEqual('control,menu', escape.plane)
        for word in ('input_key_mask', 'BTN2', '取消'):
            self.assertIn(word, escape.note)
        cancel = steps['control-cancel']
        self.assertIsNone(cancel.action)
        self.assertEqual('', cancel.gap)
        self.assertTrue(cancel.absent)
        for word in ('CTRL', 'input_key_mask', 'ESCAPE'):
            self.assertIn(word, cancel.absent)
        enter = steps['control-enter']
        self.assertEqual(('key', KEY_ENTER), enter.action)
        self.assertEqual('', enter.gap)
        self.assertEqual('control,menu', enter.plane)
        self.assertEqual('标题', enter.context)
        self.assertTrue(enter.counters, '确认按计数因果判定（空闲冻结，按压后匹配计数必增）')
        self.assertGreaterEqual(enter.settle, 8.0)
        for word in ('最初から始める', 'newGame', '#rec:b140'):
            self.assertIn(word, enter.note)
        for step in srpgstudio_steps():
            if not step.action or step.action[0] == 'probe':
                continue
            with self.subTest(step=step.sid):
                if step.action[0] == 'seq':
                    self.assertTrue(all(sub[0] in ('key', 'restart')
                                        for sub in step.action[1]))
                else:
                    self.assertIn(step.action[0], ('key', 'restart'),
                                  'SRPG 只按键：标题滚动条的指针命中未证')
                self.assertNotIn("'tap'", repr(step.action))

    def test_srpgstudio_config_flow_returns_to_newgame_without_restart(self):
        """设置闭环：标题 DOWN×2+ENTER 开设置，左右移音量，ESC 关闭，UP×2 回新游戏，无需重启。

        反例：把步骤顺序打乱、把重启塞回步骤表、或把设置打开退回 gap。
        """
        steps = srpgstudio_steps()
        by = {step.sid: step for step in steps}
        order = [step.sid for step in steps]
        self.assertNotIn('session-restart', order)
        self.assertTrue(all(not step.gap for step in steps),
                        '渲染修复后步骤表零 gap（可达步断言或 absent 具名）')
        self.assertEqual(
            ('seq', [('key', KEY_DOWN), ('key', KEY_DOWN), ('key', KEY_ENTER)]),
            by['menu-config-open'].action)
        self.assertEqual(
            ('seq', [('key', KEY_UP), ('key', KEY_UP)]),
            by['menu-return-newgame'].action)
        for before, after in (
                ('control-up', 'control-down'), ('translate-menu', 'menu-config-open'),
                ('menu-config-open', 'control-right'), ('control-right', 'control-left'),
                ('control-left', 'control-escape'),
                ('control-escape', 'menu-return-newgame'),
                ('menu-return-newgame', 'control-enter'),
                ('control-enter', 'play-scene'), ('play-scene', 'translate-scene')):
            self.assertLess(order.index(before), order.index(after),
                            f'{before} 必须早于 {after}')
        cfg = by['menu-config-open']
        self.assertEqual('', cfg.gap)
        self.assertEqual('menu', cfg.plane)
        self.assertIn('青ウインドウ改', cfg.note)

    def test_srpgstudio_menu_capabilities_absent_not_gap(self):
        """深游菜单在验收点位不可达按 absent 具名记录（非 gap），首句与设置已覆盖不再重复。"""
        by = {step.sid: step for step in srpgstudio_steps()}
        for sid in ('save', 'load', 'quicksave', 'quickload', 'backlog', 'auto', 'skip',
                    'modal-overlay', 'return_title', 'choice', 'page', 'transition'):
            with self.subTest(step=sid):
                step = by[sid]
                self.assertIsNone(step.action, f'{sid} 不盲点坐标凑绿')
                self.assertTrue(step.absent, f'{sid} 必须有具名 absent 理由')
                self.assertEqual('', step.gap, 'absent 与 gap 不能同置')
                self.assertGreaterEqual(len(step.absent.strip()), 20)
        self.assertNotIn('first_line', by, '首句已由 translate-scene/play-scene 覆盖')
        self.assertNotIn('config', by, '设置已由 menu-config-open/control-escape 覆盖')

    def test_srpgstudio_play_crossing_is_the_title_to_battle_setup_handover(self):
        """游玩面：标题 enter 把会话带进事件场景 0x0A 并上屏首条正文（#rec:b140 设备
        命中），play-scene 再确认一次判定下一行的屏上推进（crate 锚
        srpg_story_enter_advances_the_drawn_line / ..._held_enter_does_not_...）。

        反例：把 play 记成观察而非按压、把行级阈值换掉、或从注释里删掉推进锚名。
        """
        steps = srpgstudio_steps()
        play = [step for step in steps if 'play' in step.plane]
        self.assertEqual(1, len(play), '游玩面是一场戏：首句已入场景，再推一行')
        step = play[0]
        self.assertEqual(('key', KEY_ENTER), step.action,
                         '游玩面按压确认键：事件消息的确认路径推进下一行')
        self.assertFalse(step.gap)
        self.assertIs(step.min_delta, SRPG_LINE_DELTA)
        for word in ('#rec:b140', 'srpg_story_enter_advances_the_drawn_line',
                     'srpg_story_held_enter_does_not_advance_the_next_line'):
            self.assertIn(word, step.note, f'跨段注释须点名 {word}')

    # ---- 素材级渲染证据（素材匹配 + 近黑/重复帧拦截） ----

    @staticmethod
    def _write_rgb_png(path, width, height, rows):
        def chunk(tag, payload):
            body = tag + payload
            return (struct.pack('>I', len(payload)) + body
                    + struct.pack('>I', zlib.crc32(body) & 0xffffffff))

        raw = b''.join(b'\x00' + bytes(row) for row in rows)
        Path(path).write_bytes(
            b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 6))
            + chunk(b'IEND', b''))

    @staticmethod
    def _pattern_rows(width, height):
        rows = []
        for y in range(height):
            row = bytearray()
            for x in range(width):
                row.extend(((x * 255) // max(1, width - 1),
                            (y * 255) // max(1, height - 1),
                            40 + (((x // 4) + (y // 4)) % 2) * 180))
            rows.append(row)
        return rows

    @staticmethod
    def _title_frame_rows(width, height, asset_rows=None, text=False):
        rows = [bytearray(width * 3) for _ in range(height)]
        if asset_rows is not None:
            aw = len(asset_rows[0]) // 3
            ah = len(asset_rows)
            x0, y0, x1, y1 = render_evidence.fit_region((width, height), (aw, ah))
            for y in range(y0, y1):
                ay = min(ah - 1, (y - y0) * ah // (y1 - y0))
                for x in range(x0, x1):
                    ax = min(aw - 1, (x - x0) * aw // (x1 - x0))
                    off = ax * 3
                    rows[y][x * 3:x * 3 + 3] = asset_rows[ay][off:off + 3]
        if text:
            for line in range(4):
                y = height // 4 + line * 18
                for x in range(width // 3, width // 3 + width // 3, 2):
                    for dy in range(2):
                        if 0 <= y + dy < height:
                            o = x * 3
                            rows[y + dy][o:o + 3] = b'\xe6\xe6\xe6'
        return rows

    class _ScreenshotDevice:
        def __init__(self, payload):
            self.payload = payload

        def screenshot(self, path):
            Path(path).write_bytes(self.payload)

    def test_srpgstudio_step_table_gaps_are_blocked_by_zero_open_gate(self):
        steps = srpgstudio_steps()
        gap_sids = [step.sid for step in steps if step.gap]
        self.assertEqual([], gap_sids, '渲染修复后步骤表不得再以 gap 挂起')
        rows = ['step\taction\tchange\tambient\tstate\tdetail']
        for step in steps:
            status = 'absent' if step.absent else 'passed'
            note = (step.absent or 'ok').replace('\n', ' ')[:160]
            rows.append(f'{step.sid}\t-\t0.0000\t0.0000\t{status}\t[menu] {note}')
        self.assertEqual([], pc2android.evaluate_delivery_steps_zero_open('\n'.join(rows) + '\n'))
        # The gate still blocks any engine gap row (negative anchor stays alive).
        bad = rows + ['save\t-\t0.0000\t0.0000\tgap\t[menu] engine gap']
        self.assertTrue(pc2android.evaluate_delivery_steps_zero_open('\n'.join(bad) + '\n'))

    def test_title_step_uses_asset_matching_when_expectation_exists(self):
        from unittest import mock

        work = Path(tempfile.mkdtemp(prefix='p2a-render-title-'))
        self.addCleanup(shutil.rmtree, work, True)
        asset_rows = self._pattern_rows(64, 48)
        asset_path = work / 'asset.png'
        self._write_rgb_png(asset_path, 64, 48, asset_rows)
        assets = {
            'engine': 'srpgstudio', 'status': 'available',
            'assets': {'title-background': {
                'step': 'title', 'name': '风景', 'kind': 'png', 'size': (64, 48),
                'bytes': asset_path.read_bytes(), 'required': True}},
        }
        self._write_rgb_png(work / 'screen-before.png', 8, 8,
                            [bytearray(8 * 3) for _ in range(8)])
        black_text = work / 'black-text.png'
        self._write_rgb_png(black_text, 480, 216,
                            self._title_frame_rows(480, 216, text=True))
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(PAD_ENV, None)
            rows = []
            state, detail, _extra = TestDeliveryPath._title_step(
                None, self._ScreenshotDevice(black_text.read_bytes()), work,
                ('running', ''), 'frame', engine='srpgstudio', assets=assets,
                frame_rows=rows)
            self.assertEqual('failed', state, '黑底+四行文字必须被素材匹配判红')
            self.assertIn('title-background', detail)
            self.assertEqual('failed', rows[-1]['verdict'])
            good = work / 'asset-frame.png'
            self._write_rgb_png(
                good, 480, 216,
                self._title_frame_rows(480, 216, asset_rows=asset_rows, text=True))
            rows = []
            state, detail, _extra = TestDeliveryPath._title_step(
                None, self._ScreenshotDevice(good.read_bytes()), work,
                ('running', ''), 'frame', engine='srpgstudio', assets=assets,
                frame_rows=rows)
            self.assertEqual('passed', state, f'贴入素材的标题帧应通过：{detail}')
            self.assertEqual('passed', rows[-1]['verdict'])
            self.assertEqual('title-background', rows[-1]['asset'])
            rows = []
            state, detail, _extra = TestDeliveryPath._title_step(
                None, self._ScreenshotDevice(black_text.read_bytes()), work,
                ('running', ''), 'frame', engine='aoi',
                assets={'engine': 'aoi', 'status': 'unavailable', 'assets': {}},
                frame_rows=rows)
            self.assertEqual('failed', state, '无素材期望的引擎近黑帧同样不得通过')
            self.assertEqual('failed', rows[-1]['verdict'])
            image = frames.read_png(str(black_text))
            _mean, _colours, _lit, old_drawn = rendered(image)
            self.assertTrue(old_drawn, '旧 rendered() 会误放黑底文字帧（本门禁即堵此漏洞）')

    def test_judge_rejects_near_black_and_repeated_frames(self):
        step = Step('control-up', 'x', ('key', KEY_UP), min_delta=0.003,
                    plane='control')
        numbers = {'failure': None, 'alive': True, 'ambient_value': 0.0,
                   'change_value': 0.01, 'change': '0.0100', 'ambient': '0.0000',
                   'after_near_black': True,
                   'after_stats': {'dark_fraction': 0.99, 'lit_fraction': 0.01}}
        state, detail = TestDeliveryPath._judge(None, step, numbers)
        self.assertEqual('failed', state)
        self.assertIn('近黑', detail)
        numbers = {'failure': None, 'alive': True, 'ambient_value': 0.0,
                   'change_value': 0.01, 'change': '0.0100', 'ambient': '0.0000',
                   'after_near_black': False, 'after_near_uniform': False,
                   'before_sha': 'a' * 64, 'after_sha': 'a' * 64, 'change_zero': True}
        state, detail = TestDeliveryPath._judge(None, step, numbers)
        self.assertEqual('failed', state)
        self.assertIn('sha256', detail)
        numbers['after_sha'] = 'b' * 64
        state, detail = TestDeliveryPath._judge(None, step, numbers)
        self.assertEqual('failed', state)
        self.assertIn('变化像素为 0', detail)
        numbers['change_zero'] = False
        state, detail = TestDeliveryPath._judge(None, step, numbers)
        self.assertEqual('passed', state)

    def test_press_device_check_allows_unchanged_visible_frame_but_rejects_near_black(self):
        from unittest import mock
        work = Path(tempfile.mkdtemp(prefix='p2a-press-check-'))
        self.addCleanup(shutil.rmtree, work, ignore_errors=True)
        visible_rows = self._title_frame_rows(64, 48, text=True)
        for y in range(48):
            for x in range(64):
                visible_rows[y][x * 3:(x + 1) * 3] = bytes(
                    ((x * 7 + 40) % 256, (y * 9 + 60) % 256, ((x + y) * 5 + 80) % 256))
        visible_png = work / 'visible.png'
        self._write_rgb_png(visible_png, 64, 48, visible_rows)
        black_png = work / 'black.png'
        self._write_rgb_png(black_png, 64, 48, [bytearray(64 * 3) for _ in range(48)])

        class _FakeDev:
            def __init__(self, payloads):
                self._payloads = list(payloads)
                self._idx = 0
                self.pad_size = None
            def screenshot(self, path):
                data = self._payloads[min(self._idx, len(self._payloads) - 1)]
                self._idx += 1
                Path(path).write_bytes(data)
            def ui_texts(self):
                return []
            def pid(self):
                return 123
            def focus(self):
                return 'com.pc2android.bishop'

        step = Step('save', '存', ('key', 59), settle=0.0,
                    check=lambda _d, _e: (True, 'ok'))
        spec = {'package': 'com.pc2android.bishop'}
        harness = object.__new__(TestDeliveryPath)
        with mock.patch.object(TestDeliveryPath, '_act', return_value='key:59'), \
             mock.patch.object(time, 'sleep', return_value=None), \
             mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(PAD_ENV, None)
            rows = []
            nums = TestDeliveryPath._press(
                harness, _FakeDev([visible_png.read_bytes()] * 3), spec, step,
                work, '15-save', engine='bishop', frame_rows=rows)
            self.assertFalse(nums['requires_change'])
            self.assertEqual(['passed', 'passed'], [r['verdict'] for r in rows])

            rows_black = []
            nums_black = TestDeliveryPath._press(
                harness, _FakeDev([visible_png.read_bytes(), visible_png.read_bytes(),
                                   black_png.read_bytes()]),
                spec, step, work, '15-save-black', engine='bishop', frame_rows=rows_black)
            self.assertTrue(nums_black['after_near_black'])
            self.assertEqual(['passed', 'failed'], [r['verdict'] for r in rows_black])

    def test_rewrite_probe_audits_device_font_missing_glyphs(self):
        """WillPlus 构建期回写翻译面：必须用设备系统字体真实核验译文字形覆盖，绝不写假零。"""
        from unittest import mock

        def _minimal_ttf(codepoints):
            cps = sorted(set(codepoints))
            # Build a minimal valid SFNT with a single Format 4 Unicode cmap subtable.
            segs = []
            for cp in cps:
                if segs and cp == segs[-1][1] + 1:
                    segs[-1][1] = cp
                else:
                    segs.append([cp, cp])
            segs.append([0xFFFF, 0xFFFF])
            seg_count = len(segs)
            end_codes = b''.join(struct.pack('>H', s[1]) for s in segs)
            start_codes = b''.join(struct.pack('>H', s[0]) for s in segs)
            deltas = []
            gid = 1
            for s, e in segs:
                if s == 0xFFFF:
                    deltas.append(1)
                else:
                    deltas.append((gid - s) & 0xFFFF)
                    gid += (e - s + 1)
            id_delta = b''.join(struct.pack('>H', d) for d in deltas)
            id_range = b'\x00\x00' * seg_count
            subtable_body = (
                struct.pack('>HHHHHH', 4, 14 + 2 + 8 * seg_count, 0, seg_count * 2, 2, 0)
                + struct.pack('>H', 0)
                + end_codes + b'\x00\x00' + start_codes + id_delta + id_range
            )
            cmap = struct.pack('>HH', 0, 1) + struct.pack('>HHI', 3, 1, 12) + subtable_body
            offset = 12 + 16
            header = struct.pack('>IHHHH', 0x00010000, 1, 16, 0, 0)
            entry = struct.pack('>4sIII', b'cmap', 0, offset, len(cmap))
            return header + entry + cmap

        work = Path(tempfile.mkdtemp(prefix='p2a-rewrite-glyph-'))
        self.addCleanup(shutil.rmtree, work, ignore_errors=True)
        font_bytes = _minimal_ttf([ord(c) for c in '就算烂嘴皮子。'])
        (work / 'build').mkdir()
        table = work / 'build' / '九人.table.tsv'
        table.write_text(
            'key\tsource\ttarget\tcontext\tterms\n'
            'willplus:Rio.arc#0\t原\t就算烂嘴皮子。\t\t\n',
            encoding='utf-8')
        (work / 'build.log').write_text(
            f'[table] wrote {table}\n'
            '[remediation] wrote 188 localized WS2 scripts across 13 Pulltop ARC files\n',
            encoding='utf-8')

        visible_rows = self._title_frame_rows(32, 24, text=True)
        for y in range(24):
            for x in range(32):
                visible_rows[y][x * 3:(x + 1) * 3] = bytes(
                    ((x * 11 + 30) % 256, (y * 13 + 50) % 256, ((x + y) * 7 + 70) % 256))
        visible_png = work / 'vis.png'
        self._write_rgb_png(visible_png, 32, 24, visible_rows)
        png_bytes = visible_png.read_bytes()

        class _FakeDevice:
            def __init__(self, font_payload):
                self._font_payload = font_payload
            def screenshot(self, path):
                Path(path).write_bytes(png_bytes)
            def pid(self):
                return 100
            def run(self, *args, **kwargs):
                if args and args[0] == 'pull' and self._font_payload is not None:
                    Path(args[2]).write_bytes(self._font_payload)
                    return mock.Mock(returncode=0, stdout='', stderr='')
                return mock.Mock(returncode=1, stdout='', stderr='absent')

        step = Step('translate-scene', '翻译面', None, plane='translation', translate='场景内文本')
        step.rewrite_probe = True
        harness = object.__new__(TestDeliveryPath)
        with mock.patch.object(time, 'sleep', return_value=None):
            # Positive: every translated character is covered by device font face 0.
            obs_ok = []
            state, detail, *_ = TestDeliveryPath._translation_point(
                harness, _FakeDevice(font_bytes), 'willplus', step, work, '09-ok',
                started=1.0, resource_observations=obs_ok)
            self.assertEqual('passed', state, detail)
            self.assertEqual(0, obs_ok[0]['counts']['missing_glyphs'])
            self.assertEqual(1, obs_ok[0]['counts']['matched'])

            # Negative: uncovered character triggers real missing_glyphs > 0 failure.
            table.write_text(
                'key\tsource\ttarget\tcontext\tterms\n'
                'willplus:Rio.arc#0\t原\t就算\uE000\t\t\n',
                encoding='utf-8')
            obs_miss = []
            state_m, detail_m, *_ = TestDeliveryPath._translation_point(
                harness, _FakeDevice(font_bytes), 'willplus', step, work, '09-miss',
                started=1.0, resource_observations=obs_miss)
            self.assertEqual('failed', state_m, detail_m)
            self.assertEqual(1, obs_miss[0]['counts']['missing_glyphs'])

            # Negative: missing device font cannot pass.
            obs_nofont = []
            state_nf, detail_nf, *_ = TestDeliveryPath._translation_point(
                harness, _FakeDevice(None), 'willplus', step, work, '09-nofont',
                started=1.0, resource_observations=obs_nofont)
            self.assertEqual('failed', state_nf, detail_nf)
            self.assertIsNone(obs_nofont[0]['counts'])

    def test_play_plane_step_with_non_play_sid_emits_play_frame_row(self):
        """pasture(page)/aoi(choice) 属 menu,play 平面，帧清单的 after 帧须带 play- 前缀且受 duplicate-of-title 校验。"""
        from unittest import mock

        work = Path(tempfile.mkdtemp(prefix='p2a-play-sid-'))
        self.addCleanup(shutil.rmtree, work, ignore_errors=True)
        rows1 = self._title_frame_rows(32, 24, text=True)
        rows2 = self._title_frame_rows(32, 24, text=True)
        for y in range(24):
            for x in range(32):
                rows1[y][x * 3:(x + 1) * 3] = bytes(((x * 7 + 30) % 256, (y * 9 + 50) % 256, 120))
                rows2[y][x * 3:(x + 1) * 3] = bytes(((x * 13 + 90) % 256, (y * 5 + 110) % 256, 200))
        title_png = work / 'title.png'
        after_png = work / 'after_src.png'
        self._write_rgb_png(title_png, 32, 24, rows1)
        self._write_rgb_png(after_png, 32, 24, rows2)

        class _FakeDev:
            def __init__(self, payloads):
                self._payloads = list(payloads)
                self._idx = 0
                self.pad_size = None
            def screenshot(self, path):
                Path(path).write_bytes(self._payloads[min(self._idx, len(self._payloads) - 1)])
                self._idx += 1
            def ui_texts(self):
                return []
            def pid(self):
                return 99
            def focus(self):
                return 'com.pc2android.prison'

        step = Step('page', '场景切页', ('tap', 100, 100), settle=0.0, plane='menu,play')
        harness = object.__new__(TestDeliveryPath)
        frame_rows = [{
            'engine': 'pasture', 'step': 'title', 'frame': 'title.png',
            'sha256': sha256(title_png), 'asset': 'title-background',
            'score': 0.8, 'verdict': 'passed',
        }]
        with mock.patch.object(TestDeliveryPath, '_act', return_value='tap 100,100'), \
             mock.patch.object(time, 'sleep', return_value=None):
            TestDeliveryPath._press(
                harness, _FakeDev([title_png.read_bytes(), title_png.read_bytes(), after_png.read_bytes()]),
                {'package': 'com.pc2android.prison'}, step, work, '34-page',
                engine='pasture', frame_rows=frame_rows)
        self.assertEqual(['title', 'page', 'play-page'], [r['step'] for r in frame_rows])
        manifest = work / 'delivery-frames-pasture.tsv'
        render_evidence.write_frames_manifest(manifest, frame_rows, engine='pasture', artifact_sha='a' * 64)
        self.assertEqual([], render_evidence.verify_frames_manifest(manifest, 'pasture', artifact_sha='a' * 64))


def setUpModule():
    # Reclaim p2a-* staging clones that killed runs left behind (temp_sweep).
    from tests.temp_sweep import sweep_stale_p2a
    sweep_stale_p2a()

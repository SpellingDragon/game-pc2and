"""WillPlus (AdvHD) 可玩闭环：指针驱动标题/菜单口径复核（M2 05.8）。

M2 设备复核发现交付 harness 的 willplus `control-*` 步用 `input keyevent`
方向键探测标题，零变化。脚本侧证据（Script.arc / LegacyGame.lua）：标题菜单
`GameTitle.ptr.MenuKeyDown`（openTitle 内定义）不读键码且无返回值，方向键
不会移动标题菜单光标；标题/菜单光标由 `onMouseMove`/`onLButtonDown`/
`onLButtonUp` 的指针命中驱动。本文件：
- 正锚 `test_willplus_pointer_driven_menu_responds`：`ui_frame` 把指针移动
  与左键命中路由到 Lua 指针回调，并在真实 `Machine::ui_frame` 上以 cargo
  测试证明暂停菜单收到 onMouseMove/onLButtonDown/onLButtonUp；
- 负锚 `test_willplus_rejects_key_only_harness_gap`：`ui_frame` 只消费
  指针/滚轮位、不分派键回调，keyevent 方向键的零变化是 harness 侧口径缺口
  （key-only probe），不是菜单缺点。
"""
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ENV = 'CRYSIRROR_SOURCE'
MESSAGE_RS = Path('crates') / 'crysirror-willplus' / 'src' / 'message.rs'
POINTER_TEST = 'message::tests::pointer_frames_drive_paused_menu_handlers'
KEY_ONLY_TEST = 'message::tests::key_only_frame_dispatches_no_menu_handler'
POINTER_BUTTONS = {'MOUSE_LEFT', 'MOUSE_RIGHT', 'WHEEL_UP', 'WHEEL_DOWN'}
POINTER_CALLBACKS = ('onMouseMove', 'onLButtonDown', 'onLButtonUp', 'onRButtonUp', 'onMouseWheel')


def crysirror_root():
    env = os.environ.get(SOURCE_ENV)
    if env:
        return Path(env)
    for candidate in (Path.home() / '.pc2android' / 'crysirror', REPO_ROOT.parent / 'crysirror'):
        if (candidate / 'crates' / 'crysirror-willplus').is_dir():
            return candidate
    raise unittest.SkipTest(f'{SOURCE_ENV} unavailable for M2 willplus playable loop check')


def extract_rust_fn_body(source_text, fn_name):
    """Rust `fn fn_name(...) { ... }` 正文（花括号配平，与 glyph control guard 同款）。"""
    match = re.search(rf'\bfn\s+{re.escape(fn_name)}\b', source_text)
    if not match:
        return ''
    start = source_text.find('{', match.end())
    if start < 0:
        return ''
    depth = 0
    for index in range(start, len(source_text)):
        ch = source_text[index]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return source_text[start:index + 1]
    return ''


def run_willplus_cargo_test(root, test_filter):
    cargo = shutil.which('cargo')
    if cargo is None:
        raise AssertionError('cargo unavailable for willplus playable loop check')
    return subprocess.run(
        [cargo, 'test', '--release', '-p', 'crysirror-willplus', '--lib', test_filter, '--', '--exact'],
        cwd=str(root), capture_output=True, text=True,
    )


class TestPlayableLoopWillplus(unittest.TestCase):
    def test_willplus_pointer_driven_menu_responds(self):
        root = crysirror_root()
        message_rs = root / MESSAGE_RS
        self.assertTrue(message_rs.is_file(), f'missing {message_rs}')
        source = message_rs.read_text(encoding='utf-8')
        ui_frame = extract_rust_fn_body(source, 'ui_frame')
        self.assertTrue(ui_frame, 'message.rs::ui_frame not found')
        for callback in POINTER_CALLBACKS:
            self.assertIn(f'"{callback}"', ui_frame,
                          f'ui_frame routes pointer/wheel input to {callback}')
        self.assertIn('input.pointer_x', ui_frame)
        self.assertIn('input.pointer_y', ui_frame)
        self.assertIn('buttons::MOUSE_LEFT', ui_frame)
        self.assertRegex(ui_frame, r'\.hit\(&target,\s*pointer\[0\],\s*pointer\[1\]',
                         'ui_frame hit-tests the pointer against the topmost set')
        contract = source.split('fn ui_frame', 1)[0]
        self.assertIn('pointer-driven', contract,
                      'message.rs module contract declares the pointer-driven menu input')
        proc = run_willplus_cargo_test(root, POINTER_TEST)
        self.assertEqual(proc.returncode, 0,
                         f'pointer-driven ui_frame cargo test failed:\n{proc.stdout}\n{proc.stderr}')
        self.assertIn('test result: ok.', proc.stdout)
        self.assertIn('1 passed; 0 failed', proc.stdout)

    def test_willplus_rejects_key_only_harness_gap(self):
        root = crysirror_root()
        message_rs = root / MESSAGE_RS
        self.assertTrue(message_rs.is_file(), f'missing {message_rs}')
        source = message_rs.read_text(encoding='utf-8')
        ui_frame = extract_rust_fn_body(source, 'ui_frame')
        self.assertTrue(ui_frame, 'message.rs::ui_frame not found')
        consumed = set(re.findall(r'buttons::([A-Z0-9_]+)', ui_frame))
        self.assertEqual(
            consumed, POINTER_BUTTONS,
            'ui_frame consumes only pointer/wheel buttons: keyevent direction keys (buttons::UP etc.) '
            f'never move the title/menu cursor, got {sorted(consumed)}',
        )
        self.assertNotIn('onKeyDown', ui_frame, 'ui_frame dispatches no onKeyDown callback')
        self.assertNotIn('LUA_KEYCODE_', source, 'message.rs synthesizes no script key codes')
        contract = source.split('fn ui_frame', 1)[0]
        for phrase in ('pointer-driven', 'direction keys', 'key-only', 'harness-side gap'):
            self.assertIn(phrase, contract,
                          f'message.rs module contract pins the pointer-driven ruling ({phrase!r})')
        proc = run_willplus_cargo_test(root, KEY_ONLY_TEST)
        self.assertEqual(proc.returncode, 0,
                         f'key-only ui_frame cargo test failed:\n{proc.stdout}\n{proc.stderr}')
        self.assertIn('test result: ok.', proc.stdout)
        self.assertIn('1 passed; 0 failed', proc.stdout)


if __name__ == '__main__':
    unittest.main()

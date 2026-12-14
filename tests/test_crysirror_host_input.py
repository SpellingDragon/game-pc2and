import importlib.util
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / 'skills/pc2android/templates/crysirror-host/app/src/main/java/org/crysirror/player/MainActivity.java'
PAD = ROOT / 'skills/pc2android/scripts/crysirror_pad.py'

ANDROID_KEY_CODES = {
    'KEYCODE_DPAD_UP': 19, 'KEYCODE_DPAD_DOWN': 20, 'KEYCODE_DPAD_LEFT': 21,
    'KEYCODE_DPAD_RIGHT': 22, 'KEYCODE_ENTER': 66, 'KEYCODE_ESCAPE': 111,
    'KEYCODE_CTRL_LEFT': 113, 'KEYCODE_SHIFT_LEFT': 59, 'KEYCODE_SPACE': 62,
    'KEYCODE_TAB': 61, 'KEYCODE_PAGE_UP': 92, 'KEYCODE_PAGE_DOWN': 93,
}


def load_pad():
    spec = importlib.util.spec_from_file_location('crysirror_pad', PAD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def java_key_masks(text):
    block = text.split('long keyMask', 1)[1].split('onKeyDown', 1)[0]
    masks = {}
    pending = []
    for line in block.splitlines():
        case = re.search(r'case KeyEvent\.(KEYCODE_\w+):', line)
        if case:
            pending.append(case.group(1))
        ret = re.search(r'return\s+([^;]+);', line)
        if ret:
            value = eval(re.sub(r'(\d+)L', r'\1', ret.group(1).strip()), {'__builtins__': {}})
            for name in pending:
                masks[name] = value
            pending = []
    return masks


def java_pad_ids(text):
    block = text.split('PAD_IDS = {', 1)[1].split('};', 1)[0]
    return re.findall(r'"(\w+)"', block)


def java_pad_key_codes(text):
    block = text.split('PAD_KEY_CODES = {', 1)[1].split('};', 1)[0]
    return re.findall(r'KeyEvent\.(KEYCODE_\w+)', block)


def java_pad_labels(text):
    block = text.split('PAD_LABELS = {', 1)[1].split('};', 1)[0]
    return re.findall(r'"(\w+)"', block)


class CrySirrorHostInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = HOST.read_text(encoding='utf-8')

    def test_scroll_events_use_generic_motion_callback(self):
        touch = self.text.split('view.setOnTouchListener', 1)[1].split('JSONObject init', 1)[0]
        self.assertNotIn('ACTION_SCROLL', touch)
        generic = self.text.split('onGenericMotionEvent', 1)[1].split('long keyMask', 1)[0]
        self.assertIn('MotionEvent.ACTION_SCROLL', generic)
        self.assertIn('vertical > 0 ? 1L << 47 : 1L << 48', generic)
        self.assertEqual(generic.count('command(object("op", "input"'), 2)

    def test_page_keys_use_page_bits_instead_of_wheel_bits(self):
        keys = self.text.split('long keyMask', 1)[1].split('onKeyDown', 1)[0]
        self.assertIn('KEYCODE_PAGE_UP: return 1L << 23', keys)
        self.assertIn('KEYCODE_PAGE_DOWN: return 1L << 24', keys)
        self.assertNotIn('KEYCODE_PAGE_UP: return 1L << 47', keys)
        self.assertNotIn('KEYCODE_PAGE_DOWN: return 1L << 48', keys)


class CrySirrorHostPadTests(unittest.TestCase):
    """On-screen keypad: real-user key reachability on touch-only phones."""

    @classmethod
    def setUpClass(cls):
        cls.text = HOST.read_text(encoding='utf-8')
        cls.pad = load_pad()

    def test_pad_carries_exactly_the_keymask_bits(self):
        masks = java_key_masks(self.text)
        codes = java_pad_key_codes(self.text)
        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual({masks[code] for code in codes if masks[code]},
                         {mask for mask in masks.values() if mask})

    def test_pad_press_reuses_the_hardware_key_path(self):
        press = self.text.split('void padPress', 1)[1].split('void releasePadKeys', 1)[0]
        self.assertIn('setKey(key, pressed)', press)
        down = self.text.split('onKeyDown', 1)[1].split('onKeyUp', 1)[0]
        self.assertIn('setKey(key, true)', down)
        up = self.text.split('onKeyUp', 1)[1].split('void setKey', 1)[0]
        self.assertIn('setKey(key, false)', up)
        shared = self.text.split('void setKey', 1)[1].split('// On-screen keypad', 1)[0]
        self.assertIn('long mask = keyMask(key)', shared)
        self.assertEqual(shared.count('command(object("op", "input"'), 1)

    def test_pad_tap_sends_press_and_release_frames(self):
        build = self.text.split('void buildPad', 1)[1].split('void padPress', 1)[0]
        self.assertIn('MotionEvent.ACTION_DOWN', build)
        self.assertIn('padPress(keyCode, true)', build)
        self.assertIn('MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL', build)
        self.assertIn('padPress(keyCode, false)', build)

    def test_hidden_pad_releases_the_bits_it_holds(self):
        toggle = self.text.split('void togglePad', 1)[1].split('void layoutPad', 1)[0]
        self.assertIn('releasePadKeys()', toggle)
        self.assertIn('setVisibility(show ? View.VISIBLE : View.GONE)', toggle)
        release = self.text.split('void releasePadKeys', 1)[1].split('void togglePad', 1)[0]
        self.assertIn('down &= ~held', release)
        self.assertIn('command(object("op", "input"', release)

    def test_pad_defaults_visible_and_adapts_to_input_profile(self):
        parser = self.text.split('static PadConfig parsePadConfig', 1)[1].split('void buildPad', 1)[0]
        self.assertIn('Arrays.fill(enabled, true);', parser)
        self.assertIn('boolean visible = true;', parser)
        self.assertIn('boolean handle = true;', parser)
        self.assertIn('float alpha = 0.35f;', parser)
        self.assertIn('float handleAlpha = 0.35f;', parser)
        self.assertIn('root.optJSONObject("pad")', parser)
        build = self.text.split('void buildPad', 1)[1].split('void padPress', 1)[0]
        self.assertIn('parsePadConfig(readAssetText(ASSET_INPUT_PROFILE))', build)
        self.assertIn('if (!config.visible && !config.handle)', build)
        self.assertIn('button.setVisibility(padEnabled[index] ? View.VISIBLE : View.GONE)', build)
        self.assertIn('padPanel.setAlpha(padAlpha)', build)
        self.assertIn('padPanel.setVisibility(config.visible ? View.VISIBLE : View.GONE)', build)
        self.assertIn('padHandle.setAlpha(config.visible ? padAlpha : padHandleCollapsedAlpha)', build)
        self.assertIn('padHandle.setVisibility(config.handle ? View.VISIBLE : View.GONE)', build)
        self.assertIn('setOnLongClickListener', build)
        toggle = self.text.split('void togglePad', 1)[1].split('void layoutPad', 1)[0]
        self.assertIn('padLayer.requestLayout()', toggle)

    def test_python_registry_tracks_the_java_key_table(self):
        ids = java_pad_ids(self.text)
        codes = java_pad_key_codes(self.text)
        masks = java_key_masks(self.text)
        self.assertEqual(ids, [key_id for key_id, _, _, _ in self.pad.PAD_KEYS])
        self.assertEqual([ANDROID_KEY_CODES[code] for code in codes],
                         [code for _, _, code, _ in self.pad.PAD_KEYS])
        self.assertEqual([masks[code].bit_length() - 1 for code in codes],
                         [bit for _, _, _, bit in self.pad.PAD_KEYS])
        self.assertEqual(java_pad_labels(self.text),
                         [label for _, label, _, _ in self.pad.PAD_KEYS])

    def test_geometry_formula_is_shared_with_the_java_layout(self):
        for statement in ('int unit = 9 * m / 100;', 'int gap = unit / 4;',
                          'int mx = 2 * w / 100;', 'int my = 3 * h / 100;',
                          'int handleSide = 7 * m / 100;'):
            self.assertIn(statement, self.text)

    def test_pad_geometry_is_deterministic_at_2400x1080(self):
        self.assertEqual({
            'up': (217, 757), 'down': (217, 999), 'left': (96, 878), 'right': (338, 878),
            'ok': (2182, 999), 'esc': (2303, 999),
            'ctrl': (96, 80), 'shift': (217, 80), 'space': (338, 80),
            'tab': (459, 80), 'pgup': (580, 80), 'pgdn': (701, 80),
            'handle': (2314, 69),
        }, self.pad.pad_geometry(2400, 1080))
        self.assertEqual((2182, 999), self.pad.pad_tap('ok', 2400, 1080))
        self.assertEqual((96, 878), self.pad.pad_tap('left', 2400, 1080))


if __name__ == '__main__':
    unittest.main()

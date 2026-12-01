import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / 'skills/pc2android/templates/crysirror-host/app/src/main/java/org/crysirror/player/MainActivity.java'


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


if __name__ == '__main__':
    unittest.main()

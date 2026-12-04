"""Think-leak detector: commentary appended by the model must be rejected.

False positives cost a retry, so weak signals never decide alone and every
marker is reverse-checked against the source text.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import think_leak  # noqa: E402


class TestThinkLeak(unittest.TestCase):

    def test_clean_translation_passes(self):
        result = think_leak.detect('你好，今天天气不错。', 'こんにちは、いい天気ですね。')
        self.assertFalse(result.leaked)

    def test_note_line_after_translation_leaks(self):
        result = think_leak.detect('你好。\n注：此句按口语处理。', 'こんにちは。')
        self.assertTrue(result.leaked)
        self.assertEqual(('注',), result.markers)

    def test_source_reverse_check_keeps_legitimate_notes(self):
        # The game text itself shows "注：" so the translated line may keep it.
        result = think_leak.detect('注：这是系统提示', '注：これはシステム通知です')
        self.assertFalse(result.leaked)

    def test_single_weak_phrase_is_tolerated(self):
        result = think_leak.detect('以上是今天的安排。', '今日の予定は以上です。')
        self.assertFalse(result.leaked)

    def test_two_weak_phrases_leak(self):
        result = think_leak.detect('你好。希望对你有帮助，如需调整请告诉我。', 'こんにちは。')
        self.assertTrue(result.leaked)

    def test_english_commentary_leaks(self):
        result = think_leak.detect('Hello.\nNote: kept the tone casual.', 'こんにちは。')
        self.assertTrue(result.leaked)


if __name__ == '__main__':
    unittest.main()

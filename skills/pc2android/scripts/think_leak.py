"""Detect a model's own commentary leaking into a translation.

Same philosophy as TiMiHOKGameTranslator's detector, rewritten for this
pipeline with the standard library only: false positives cost an extra
request, false negatives are caught by the retry policy, so a weak signal
never decides on its own. Every marker is reverse-checked against the source
text, because game dialogue may legitimately contain words like ``注``.
"""
import re
from typing import NamedTuple

# A line that starts with one of these followed by a colon is self-commentary.
_STRONG = (
    '注', '备注', '译注', '翻译说明',
    'note', "translator's note", 'tl note',
    'nota', 'hinweis', 'remarque', 'примечание', 'ملاحظة', 'ghi chú',
)

# Self-commentary phrases that only matter when two of them (or a strong
# marker) appear; a single one may be part of a legitimate sentence.
_WEAK = (
    '以上是', '以上为该', '希望对你有帮助', '希望对您有帮助', '如需调整', '如果需要调整',
    '如果你需要', '如果你希望', '建议改成', '修正后译文', '以下是译文', '译文如下',
    '翻译如下', '更贴近原文', '更自然一些',
    '译文严格遵循', '仅保留用户可见', '仅展示用户可见', '按原json结构', '提示：仅展示',
    '注意：输出仅包含',
    'this translation', 'i hope this', 'feel free to', 'let me know', 'let me explain',
    'the translation is', 'revised translation', 'here is the translation', 'as requested',
)


class LeakResult(NamedTuple):
    leaked: bool
    score: int
    markers: tuple


def detect(target, source_text=''):
    """Return whether ``target`` leaks commentary about its own translation."""
    text = (target or '').strip()
    if not text:
        return LeakResult(False, 0, ())
    source = (source_text or '').lower()
    lowered = text.lower()
    hits = []
    score = 0
    for marker in _STRONG:
        if marker.lower() in source:
            continue
        if re.search(r'(?:^\s*|[（(]\s*)' + re.escape(marker) + r'\s*[:：]', lowered, re.MULTILINE):
            hits.append(marker)
            score += 2
    for phrase in _WEAK:
        if phrase.lower() in source:
            continue
        if phrase.lower() in lowered:
            hits.append(phrase)
            score += 1
    return LeakResult(score >= 2, score, tuple(hits))


__all__ = ['LeakResult', 'detect']

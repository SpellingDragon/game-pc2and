"""Glossary bootstrap strategies: rules, frequency candidates, model cleaning.

``rules`` keeps the historical high-precision channels: speaker labels
(``【…】``) translated one by one, names with ``さん`` and a small fixed
list. ``hybrid`` adds document-frequency n-gram candidates and asks the model
to keep game-specific terms and give one translation per term in a single
batched pass. Candidate generation is deterministic; cleaning is one request.
"""
import json
import re

STRATEGIES = ('rules', 'hybrid')
DEFAULT_STRATEGY = 'rules'
TOP_K = 150
CLEAN_CHUNK = 40

_RUN = re.compile(r'[\u3040-\u30ff\u3400-\u9fff\u30fb\u30fc]{2,}')
_KANJI_KATAKANA = re.compile(r'[\u30a0-\u30ff\u3400-\u9fff]')
_PARTICLES = frozenset(
    'のにはがをとでもへやかねよなだわぞぜさしすてたきくうつぬふむゆるれらりるせるさせる'
    'からまでよりなどのでのにけどけれどながらたりしたいないますですってという')
_LABEL = re.compile(r'【([^】]{1,20})】')
_NAME = re.compile(r'(?:^|[「『、。！？\s])([\u3040-\u30ff\u3400-\u9fff]{2,6})さん')


def _labels(rows):
    labels = []
    for source in rows:
        for label in _LABEL.findall(source):
            if label not in labels:
                labels.append(label)
    return ['【' + label + '】' for label in labels[:24]]


def _names(rows):
    names = []
    for source in rows:
        for match in _NAME.finditer(source):
            name = match.group(1)
            if len(name) > 4 or re.search(
                    r'[をにはがとでものへからまでよりってというなやかねよさしてたりくうすつぬふむゆる]',
                    name):
                continue
            if name not in names:
                names.append(name)
    return names[:24]


def normalize_labels(text):
    text = text.translate(str.maketrans('０１２３４５６７８９', '0123456789'))
    for source, target in (
        ('男子', '男生'), ('女子', '女生'), ('男性教師', '男教师'),
        ('女性教師', '女教师'), ('図書委員', '图书委员'), ('数学教師', '数学老师'),
    ):
        text = text.replace(source, target)
    return text


def _rules_glossary(rows, translate_label):
    glossary = []
    for label in _labels(rows):
        try:
            target = translate_label(label)
        except Exception:  # noqa: BLE001 — one label must not abort the bootstrap
            target = ''
        target = normalize_labels(target or label)
        glossary.append((label, target or label))
    family = {
        '父さん': '爸爸', '母さん': '妈妈', 'お父さん': '爸爸', 'お母さん': '妈妈',
        '姉さん': '姐姐', 'お姉さん': '姐姐', '兄さん': '哥哥', 'お兄さん': '哥哥',
        '弟さん': '弟弟', '妹さん': '妹妹', '親御さん': '家长', 'みんなさん': '各位',
    }
    roles = {'先生', '教師', '作者', '大人', '方々', 'みんな', 'あなた', '私', '僕', '俺', '君'}
    for name in _names(rows):
        term = name + 'さん'
        glossary.append((term, family.get(term, name + '同学' if name not in roles else name)))
    glossary.extend({
        '若旦那': '小少爷', '多分': '大概', 'たぶん': '大概', 'きっと': '一定',
        'やはり': '果然', 'やっぱり': '果然', '本当に': '真的', 'すごく': '非常',
        'ちょっと': '稍微', 'ずっと': '一直', 'もっと': '更加', '全然': '完全',
    }.items())
    return glossary


def frequency_candidates(rows, top_k=TOP_K):
    """Document-frequency n-grams filtered to term-like strings.

    Returns ``[(candidate, document_frequency)]`` sorted by score. A candidate
    is a 2–6 character run containing kanji or katakana with non-particle
    boundaries and at least two distinct source rows.
    """
    counts = {}
    for source in rows:
        seen = set()
        for run in _RUN.findall(source):
            for length in range(2, min(6, len(run)) + 1):
                for start in range(0, len(run) - length + 1):
                    candidate = run[start:start + length]
                    if candidate in seen:
                        continue
                    # Grammatical particles never belong to a term: reject
                    # them anywhere in the candidate, not only at the edges.
                    if any(char in _PARTICLES for char in candidate):
                        continue
                    if not _KANJI_KATAKANA.search(candidate):
                        continue
                    seen.add(candidate)
                    counts[candidate] = counts.get(candidate, 0) + 1
    pool = sorted(
        ((candidate, count) for candidate, count in counts.items() if count >= 2),
        key=lambda item: (-item[1], -len(item[0]), item[0]))[:400]
    # Drop fragments whose longer container is at least as frequent (for
    # example the tail of a full name); the cleaning pass sees stable terms.
    kept = [
        (candidate, count) for candidate, count in pool
        if not any(candidate != other and candidate in other and other_count >= count
                   for other, other_count in pool)
    ]
    return kept[:top_k]


def clean_with_model(candidates, request, language, chunk=CLEAN_CHUNK):
    """Keep/translate candidates with one batched structured request per chunk."""
    entries = [f'{source}（{count} 次）' for source, count in candidates]
    kept = []
    for start in range(0, len(entries), chunk):
        block = entries[start:start + chunk]
        prompt = (
            f'以下是游戏文本中的候选术语（每行一条，括号内为出现次数）。只保留游戏专有名词、'
            f'人名/称谓、地名或需要固定译法的词；普通动词/形容词/副词、日常名词、'
            f'助词或片段、截断片段、问候语一律 keep=false。按重要性保留，最多 150 条。'
            f'为保留项给出{language}译名。输出 JSON 数组，元素为 '
            f'{{"source": "...", "target": "...", "keep": true}}，不要解释。\n'
            + '\n'.join(block))
        schema = {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'source': {'type': 'string'},
                    'target': {'type': 'string'},
                    'keep': {'type': 'boolean'},
                },
                'required': ['source', 'target', 'keep'],
            },
        }
        data = json.loads(request(prompt, 2048, schema))
        for item in data:
            source = str(item.get('source', '')).strip()
            target = str(item.get('target', '')).strip()
            if item.get('keep') and source and target:
                kept.append((source, target))
    known = {source for source, _ in candidates}
    return [(source, target) for source, target in kept if source in known]


def build(rows, strategy, translate_label, request, language):
    """Return ``(glossary, metadata)`` for one bootstrap pass."""
    strategy = strategy if strategy in STRATEGIES else DEFAULT_STRATEGY
    glossary = _rules_glossary(rows, translate_label)
    meta = {'strategy': strategy, 'rules': len(glossary), 'candidates': 0, 'kept': 0}
    if strategy == 'hybrid':
        candidates = [
            (source, count) for source, count in frequency_candidates(rows)
            if source not in {term for term, _ in glossary}
        ]
        meta['candidates'] = len(candidates)
        if candidates:
            kept = clean_with_model(candidates, request, language)
            meta['kept'] = len(kept)
            known = {term for term, _ in glossary}
            glossary.extend((source, target) for source, target in kept
                            if source not in known)
    seen = set()
    deduped = []
    for source, target in glossary:
        if source and target and source not in seen:
            seen.add(source)
            deduped.append((source, target))
    return deduped[:240], meta



PROPER_NOUN_STOPLIST = frozenset({
    '自分', '状態', '時間', '本当', '同じ', '感じ', '見え', '持ち', '気持ち', '今日',
    '最高', '彼女', '完全', '身体', '瞬間', '言葉', '普通', '全部', '一番', '最後',
    '最初', '名前', '理由', '意味', '大丈夫', '無理', '可能', '必要', '多分', '全部',
})


def _is_kanji_only(text):
    import re
    return bool(re.fullmatch(r'[\u3400-\u9fff]+', text))


def is_hint_term(source):
    """Return True when a glossary source is a proper noun suitable for prompting."""
    if not source:
        return False
    if source.startswith('【') or source.endswith('さん'):
        return True
    if source in PROPER_NOUN_STOPLIST:
        return False
    import re
    if re.search(r'[\u30a0-\u30ff]', source):
        return len(source) >= 3
    if _is_kanji_only(source):
        return 2 <= len(source) <= 6
    return False


def hint_terms(terms):
    return [(source, target) for source, target in terms if is_hint_term(source)]

__all__ = ['DEFAULT_STRATEGY', 'STRATEGIES', 'build', 'clean_with_model',
           'frequency_candidates', 'hint_terms', 'is_hint_term', 'normalize_labels']

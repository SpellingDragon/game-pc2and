"""Glossary bootstrap strategies: rules, frequency candidates, model cleaning.

``rules`` keeps the historical high-precision channels: speaker labels
(``【…】``) translated one by one, names with ``さん`` and a small fixed
list. ``hybrid`` adds local-specificity term candidates and asks the model
to keep game-specific terms and give one translation per term in a single
batched pass. Candidate generation is deterministic; cleaning is one request.
"""
import bisect
import json
import math
import re

STRATEGIES = ('rules', 'hybrid')
DEFAULT_STRATEGY = 'rules'

# Single-source contract constants: every consumer (pipeline cache identity,
# evaluation tooling, tests) reads them from here instead of repeating values.
MAX_NGRAM = 14
HINT_MAX_KANJI_LEN = 14
MAX_CANDIDATES = 150
TOP_K = MAX_CANDIDATES
CACHE_IDENTITY = 'glossary=hybrid-v2'
CLEAN_CHUNK = 40

# Single-character baseline: ``CHAR_ALPHA`` is the Laplace prior weight and the
# block bounds keep the cross-block estimates stable on both tiny and very large
# inputs. ``BLOCK_MIN_ROWS`` is the row count below which every corpus-level
# estimate here (block uniformity, dispersion, coverage and the score spread) is
# sample noise, so those paths degrade to neutral or to a structural-only rule.
CHAR_ALPHA = 0.5
BLOCK_MIN = 4
BLOCK_MAX = 24
BLOCK_ROWS_PER_BLOCK = 8
BLOCK_MIN_ROWS = 40
NEUTRAL_UNIFORMITY = 0.5

_RUN = re.compile(r'[\u3040-\u30ff\u3400-\u9fff\u30fb\u30fc]{2,}')
_KANJI_KATAKANA = re.compile(r'[\u30a1-\u30fa\u30fd-\u30ff\u3400-\u9fff]')
# Characters the single-character baseline profiles: kana, CJK ideographs, the
# two CJK connectors and latin alphanumerics. Punctuation is excluded on
# purpose — it carries no term signal and would only flatten the distribution.
_BASELINE_CHAR = re.compile(r'[\u3040-\u30ff\u3400-\u9fff\u30fb\u30fc0-9A-Za-z]')
_PARTICLES = frozenset(
    'のにはがをとでもへやかねよなだわぞぜさしすてたきくうつぬふむゆるれらりるせるさせる'
    'からまでよりなどのでのにけどけれどながらたりしたいないますですってという')
# A term may not start or end with a grammatical particle or a connector: those
# are sentence glue, so an edge hit means the string is a slice of a longer
# phrase. The connector characters are only barred at the edges — inside a proper
# noun they are legitimate joiners (``天狗の回廊``, ``・`` in katakana names).
_EDGE_BANNED = _PARTICLES | frozenset('・ー')
_CONNECTORS = frozenset('の・ー')
# Sentence-final / conjugational runs that mark a verb phrase rather than a name.
# Their presence anywhere inside the candidate means the string straddles a
# predicate, so it is a slice of a sentence and not a term.
_INNER_BANNED = ('ている', 'てる', 'ておく', 'ます', 'です', 'けど', 'けれど',
                 'から', 'まで', 'ので', 'のに', 'した', 'しない', 'ない',
                 'って', 'という', 'ながら', 'ました', 'でした', 'でしょう', 'ですか')
# Latin/space channel: whole regions of latin words plus the token limits that
# keep multi-word proper nouns (``Silver Crown``) without admitting sentences.
_LATIN_REGION = re.compile(r"[A-Za-z][A-Za-z0-9'\u2019-]*(?:[ \t\u3000]+[A-Za-z][A-Za-z0-9'\u2019-]*)*")
_LATIN_ONLY = re.compile(r"[A-Za-z][A-Za-z0-9'\u2019 -]*")
_LATIN_MIN_TOKENS = 1
_LATIN_MAX_TOKENS = 4
_LATIN_MIN_LENGTH = 3
_LATIN_STOPWORDS = frozenset("""
a an the and or but if then than that this these those of to in on at by for with
from as is are was were be been being it its he she they we you i me him her them
us my your his their our not no do does did have has had will would can could
should may might must there here what which who whom whose when where why how all
any both each few more most other some such only own same so too very just also
into over under between during before after above below up down out off again
further once while because until against about around without within
""".split())
_LABEL = re.compile(r'【([^】]{1,20})】')
_NAME = re.compile(r'(?:^|[「『、。！？\s])([\u3040-\u30ff\u3400-\u9fff]{2,6})さん')

# Specificity screening. Short runs (2-6 chars) need a linear share of rows
# (``DF_FLOOR_RATIO``) so incidental everyday words in a 25k-row script cannot
# flood the candidate pool. Longer runs (``>= LONG_TERM_LEN``) occupy an
# exponentially sparser space, so a sublinear capped floor lets true 7-14 char
# proper nouns enter screening even in large scripts. ``COHESION_FLOOR`` is the
# minimum normalised pointwise mutual information of the weakest split.
# ``ENTROPY_FLOOR`` is the adjacency entropy (bits) under which one side is
# effectively locked and the candidate is a slice of a longer string.
DF_FLOOR_RATIO = 0.005
DF_FLOOR_MIN = 2
LONG_TERM_LEN = 7
LONG_DF_FLOOR_SCALE = 0.08
LONG_DF_FLOOR_CAP = 16
COHESION_FLOOR = 0.4
ENTROPY_MIN_DF = 4
ENTROPY_FLOOR = 0.15
PARASITE_RATIO = 0.25
# A string that shows up in a large share of all rows is background vocabulary,
# not a name; the ramp keeps ordinary recurring nouns untouched and only bites
# once a candidate covers a noticeable slice of the whole script.
GENERIC_LOW = 0.05
GENERIC_HIGH = 0.20
WEIGHT_COHESION = 0.40
WEIGHT_RARITY = 0.25
WEIGHT_LENGTH = 0.10
WEIGHT_BURST = 0.15
WEIGHT_SHAPE = 0.10
WEIGHT_GENERIC = 0.20
SPECIFICITY_FLOOR = 0.30
SPECIFICITY_RATIO = 0.45
NEUTRAL_BURST = 0.5
_SENTINELS = ('^', '$')
_SLOT_CHARS = frozenset('「『【（("\'')
_CASE_PARTICLES = frozenset('はがをにへとでもやのからまでより')


def _rarity_spread(char_info, char_tf):
    """Character surprise values ordered, with the text volume below each one.

    A plain vocabulary percentile would be dominated by one-off characters, so
    the weight of every character here is how much of the text it accounts for.
    """
    items = sorted(char_info.items(), key=lambda item: item[1])
    infos = [info for _char, info in items]
    cumulative = []
    running = 0
    for char, _info in items:
        running += char_tf[char]
        cumulative.append(running)
    return infos, cumulative, running


def _rarity(candidate, char_info, spread):
    """Share of the text written with characters more common than these.

    The mean self-information of the component characters expressed as the
    fraction of the corpus whose characters have lower self-information (i.e.
    are more common / less surprising than the candidate's average). A rare
    name therefore approaches ``1.0`` while everyday words stay low. Using a
    share instead of raw bits keeps the measure comparable across script sizes.
    """
    infos, cumulative, total = spread
    values = [char_info[char] for char in candidate if char in char_info]
    if not values or not total:
        return 0.0
    mean = sum(values) / len(values)
    index = bisect.bisect_left(infos, mean)
    return (cumulative[index - 1] if index else 0) / total


def _clamp(value, low=0.0, high=1.0):
    return low if value < low else high if value > high else value


def _generic(document_frequency, row_count):
    """How much of the whole script the candidate covers, in ``[0, 1]``.

    Everyday vocabulary saturates a script: it turns up in a large share of all
    rows, so no local measurement can tell it apart from a recurring name. The
    ramp leaves ordinary recurring nouns alone and only reacts once a candidate
    covers a noticeable slice of the text. Below ``BLOCK_MIN_ROWS`` rows the share
    is dominated by the sample size rather than the vocabulary, so it stays
    neutral.
    """
    if row_count < BLOCK_MIN_ROWS:
        return 0.0
    share = document_frequency / row_count
    return _clamp((share - GENERIC_LOW) / (GENERIC_HIGH - GENERIC_LOW))


def _entropy(counter):
    """Shannon entropy in bits of a context distribution."""
    total = sum(counter.values())
    if not total:
        return 0.0
    return -sum((count / total) * math.log2(count / total) for count in counter.values() if count)


def _split_points(candidate):
    """``(left, right)`` pairs a min-cut may fall between.

    A CJK/kana run has no delimiters, so every interior offset is a candidate
    cut. A latin phrase is space-separated tokens, so only token boundaries are:
    cutting mid-token would compare a stem against a stem and report a cohesion
    the phrase never had.
    """
    if _LATIN_ONLY.fullmatch(candidate):
        return [(candidate[:index], candidate[index + 1:])
                for index, char in enumerate(candidate) if char == ' ']
    return [(candidate[:index], candidate[index:]) for index in range(1, len(candidate))]


def _cohesion(candidate, counts, char_df, row_count):
    """Normalised PMI of the weakest internal split (min-cut).

    ``df(c) * N / (df(left) * df(right))`` compares how often the whole string
    occurs against how often the two halves would meet by chance. The minimum
    over all split points is the weakest link, so a candidate only scores high
    when *every* cut is a genuine binding. Normalising by ``-log2(df(c)/N)``
    keeps the value comparable across frequency bands.
    """
    df = counts.get(candidate, 0)
    if not df:
        return 0.0
    if _LATIN_ONLY.fullmatch(candidate) and ' ' not in candidate:
        # A single latin word is an atomic token with no inter-token boundary to
        # splice accidentally; it still faces rarity, entropy and burstiness.
        return 1.0
    denominator = -math.log2(df / row_count)
    if denominator <= 0:
        return 0.0
    weakest = None
    for left, right in _split_points(candidate):
        if not left or not right:
            continue
        left_df = char_df.get(left, 0) if len(left) == 1 else counts.get(left, 0)
        right_df = char_df.get(right, 0) if len(right) == 1 else counts.get(right, 0)
        if not left_df or not right_df:
            continue
        pmi = math.log2(df * row_count / (left_df * right_df)) / denominator
        if weakest is None or pmi < weakest:
            weakest = pmi
    return 0.0 if weakest is None else _clamp(weakest, -1.0, 1.0)


def _burst(row_indexes, row_count):
    """How concentrated a candidate is over sequential blocks, in ``[0, 1]``.

    A game script puts its content nouns in a few scenes and its everyday words
    everywhere, so ``1 - presence`` (the share of blocks the candidate never
    reaches) is the discriminating part; the coefficient of variation of the
    per-block counts only sharpens it for candidates that touch every block.
    Below ``BLOCK_MIN_ROWS`` rows the split is too fine to mean anything, so the
    value degrades to neutral instead of guessing.
    """
    if row_count < BLOCK_MIN_ROWS:
        return NEUTRAL_BURST
    blocks = _block_count(row_count)
    per_block = [0] * blocks
    for index in row_indexes:
        per_block[index * blocks // row_count] += 1
    mean = len(row_indexes) / blocks
    presence = sum(1 for value in per_block if value) / blocks
    if not mean:
        return 0.0
    variance = sum((value - mean) ** 2 for value in per_block) / blocks
    variation = math.sqrt(variance) / mean
    return _clamp((1 - presence) * (0.75 + 0.25 * min(1.0, variation)))


def _shape(candidate, lefts, rights):
    """Glyph and slot evidence that a string names something, in ``[0, 1]``.

    Katakana runs, inner connectors, TitleCase latin and long kanji compounds are
    proper-noun shapes; a left neighbour that opens a quote or a label is where a
    game script puts names, and case particles on the right are noun-position
    evidence. Each cue is weak on its own, hence the small weight in the
    composite and the saturating sum here.
    """
    evidence = 0.0
    if any('\u30a0' <= char <= '\u30ff' for char in candidate):
        evidence += 0.35
    if any(char in _CONNECTORS for char in candidate):
        evidence += 0.25
    if len(candidate) >= 5:
        evidence += 0.20
    if candidate[:1].isascii() and candidate[:1].isupper():
        evidence += 0.35
    total = sum(lefts.values()) + sum(rights.values())
    if total:
        quoted = sum(count for char, count in lefts.items() if char in _SLOT_CHARS)
        particles = sum(count for char, count in rights.items() if char in _CASE_PARTICLES)
        evidence += 0.30 * min(1.0, (quoted + particles) / total)
    return _clamp(evidence)



def _block_count(row_count):
    """Number of sequential blocks for the cross-block statistics."""
    return min(BLOCK_MAX, max(BLOCK_MIN, row_count // BLOCK_ROWS_PER_BLOCK))


def unigram_baseline(rows):
    """Return the in-project single-character frequency baseline for ``rows``.

    Only the given ``rows`` are measured: no external lexicon, no cached state.
    The result is the background distribution the multi-character candidates are
    scored against —

    ``char_tf``           total occurrences of the character,
    ``char_df``           rows containing the character,
    ``char_prob``         Laplace-smoothed probability,
    ``char_self_info``    ``-log2(char_prob)``: how surprising the character is,
    ``char_uniformity``   how evenly the character covers the sequential blocks
                          (neutral ``0.5`` below ``BLOCK_MIN_ROWS`` rows).

    A single character is never a term by itself, so nothing here is emitted as
    a candidate; the profile only supplies the background for longer strings.
    """
    total_chars = 0
    char_tf = {}
    char_df = {}
    for source in rows:
        seen = set()
        for char in source:
            if not _BASELINE_CHAR.match(char):
                continue
            total_chars += 1
            char_tf[char] = char_tf.get(char, 0) + 1
            seen.add(char)
        for char in seen:
            char_df[char] = char_df.get(char, 0) + 1
    vocab = len(char_tf)
    if not total_chars or not vocab:
        return {'total_chars': 0, 'char_tf': {}, 'char_df': {}, 'char_prob': {},
                'char_self_info': {}, 'char_uniformity': {}}
    denominator = total_chars + CHAR_ALPHA * vocab
    char_prob = {char: (count + CHAR_ALPHA) / denominator for char, count in char_tf.items()}
    char_self_info = {char: -math.log2(prob) for char, prob in char_prob.items()}
    char_uniformity = _char_uniformity(rows, char_tf)
    return {'total_chars': total_chars, 'char_tf': char_tf, 'char_df': char_df,
            'char_prob': char_prob, 'char_self_info': char_self_info,
            'char_uniformity': char_uniformity}


def _char_uniformity(rows, char_tf):
    """Coverage-weighted evenness of every character across sequential blocks.

    ``presence * 1 / (1 + cv)``: ``1.0`` means the character shows up in every
    block with an even count, values near ``0`` mean it is concentrated in a few
    blocks. Below ``BLOCK_MIN_ROWS`` rows the block split is too fine to say
    anything, so the estimate degrades to the neutral value instead of guessing.
    """
    if len(rows) < BLOCK_MIN_ROWS:
        return {char: NEUTRAL_UNIFORMITY for char in char_tf}
    blocks = _block_count(len(rows))
    spans = [index * blocks // len(rows) for index in range(len(rows))]
    counts = {char: [0] * blocks for char in char_tf}
    for source, span in zip(rows, spans):
        row_chars = {}
        for char in source:
            if char in counts:
                row_chars[char] = row_chars.get(char, 0) + 1
        for char, count in row_chars.items():
            counts[char][span] += count
    uniformity = {}
    for char, per_block in counts.items():
        mean = char_tf[char] / blocks
        variance = sum((value - mean) ** 2 for value in per_block) / blocks
        deviation = math.sqrt(variance)
        presence = sum(1 for value in per_block if value) / blocks
        uniformity[char] = presence / (1 + deviation / mean) if mean else 0.0
    return uniformity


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


def _cjk_term_like(candidate):
    """Return True when a CJK/kana string has term shape.

    Edges must not be glue, connectors are licensed only *inside* the string and
    never doubled, sentence-final runs are refused outright, and at least one
    kanji or katakana character is required so pure hiragana phrases never
    qualify.
    """
    if not _KANJI_KATAKANA.search(candidate):
        return False
    if candidate[0] in _EDGE_BANNED or candidate[-1] in _EDGE_BANNED:
        return False
    if any(candidate[index] in _CONNECTORS and candidate[index + 1] in _CONNECTORS
           for index in range(len(candidate) - 1)):
        return False
    if any(piece in candidate for piece in _INNER_BANNED):
        return False
    return True


def _latin_windows(source):
    """Yield ``(phrase, left, right)`` for every latin token phrase of ``source``.

    A phrase is 1 to 4 whitespace-separated tokens (3..``MAX_NGRAM`` characters),
    must carry an upper-case letter as proper-noun shape, and may not begin or end
    with a common English function word — those edges are exactly where a window
    slid across a sentence boundary. Left and right neighbours skip the spaces
    that separate tokens and fall back to the adjacent punctuation character or a
    begin/end-of-row sentinel, so a latin name in running text keeps a varied
    context distribution instead of a locked "space on both sides".
    """
    length = len(source)
    for match in _LATIN_REGION.finditer(source):
        tokens = match.group(0).split()[:_MAX_LATIN_TOKENS]
        index = match.start()
        while index > 0 and source[index - 1].isspace():
            index -= 1
        leading = source[index - 1] if index > 0 else _SENTINELS[0]
        index = match.end()
        while index < length and source[index].isspace():
            index += 1
        trailing = source[index] if index < length else _SENTINELS[1]
        for start in range(len(tokens)):
            for count in range(_LATIN_MIN_TOKENS, _LATIN_MAX_TOKENS + 1):
                window = tokens[start:start + count]
                if len(window) != count:
                    break
                phrase = ' '.join(window)
                if not _LATIN_MIN_LENGTH <= len(phrase) <= MAX_NGRAM:
                    continue
                if window[0].lower() in _LATIN_STOPWORDS:
                    continue
                if window[-1].lower() in _LATIN_STOPWORDS:
                    continue
                if not any(char.isupper() for char in phrase):
                    continue
                left = tokens[start - 1] if start else leading
                tail = start + count
                right = tokens[tail] if tail < len(tokens) else trailing
                yield phrase, left, right


_MAX_RUN_CHARS = 2048
_MAX_LATIN_TOKENS = 256


def _latin_raw_phrases(source):
    """Yield every 1..4-token latin span up to ``MAX_NGRAM`` chars for cohesion DF."""
    for match in _LATIN_REGION.finditer(source):
        tokens = match.group(0).split()[:_MAX_LATIN_TOKENS]
        for start in range(len(tokens)):
            for count in range(_LATIN_MIN_TOKENS, _LATIN_MAX_TOKENS + 1):
                window = tokens[start:start + count]
                if len(window) != count:
                    break
                phrase = ' '.join(window)
                if len(phrase) > MAX_NGRAM:
                    break
                yield phrase


def _substring_counts(rows):
    """Document frequency of every admissible substring/phrase of ``rows``.

    Every CJK/kana substring from 2 to ``MAX_NGRAM`` characters and every raw
    1..4-token latin span up to ``MAX_NGRAM`` characters is counted, including
    strings that later fail candidate filters: ``_cohesion`` needs their DF at
    split points (e.g. ``Sword of``, ``of Light``, ``Dr``).
    """
    counts = {}
    for source in rows:
        seen = set()
        for match in _RUN.finditer(source):
            run = match.group(0)[:_MAX_RUN_CHARS]
            length = len(run)
            for start in range(length):
                stop = min(MAX_NGRAM, length - start)
                for span in range(2, stop + 1):
                    piece = run[start:start + span]
                    if piece in seen:
                        continue
                    seen.add(piece)
                    counts[piece] = counts.get(piece, 0) + 1
        for phrase in _latin_raw_phrases(source):
            if phrase in seen:
                continue
            seen.add(phrase)
            counts[phrase] = counts.get(phrase, 0) + 1
    return counts


def _candidate_evidence(rows, wanted):
    """Row sets and left/right context counters for every candidate in ``wanted``."""
    rows_of = {candidate: set() for candidate in wanted}
    lefts = {candidate: {} for candidate in wanted}
    rights = {candidate: {} for candidate in wanted}
    for index, source in enumerate(rows):
        source_len = len(source)
        for match in _RUN.finditer(source):
            base = match.start()
            run = match.group(0)[:_MAX_RUN_CHARS]
            length = len(run)
            for start in range(length):
                stop = min(MAX_NGRAM, length - start)
                for span in range(2, stop + 1):
                    piece = run[start:start + span]
                    if piece not in wanted:
                        continue
                    rows_of[piece].add(index)
                    left_pos = base + start - 1
                    right_pos = base + start + span
                    left = source[left_pos] if left_pos >= 0 else _SENTINELS[0]
                    right = source[right_pos] if right_pos < source_len else _SENTINELS[1]
                    lefts[piece][left] = lefts[piece].get(left, 0) + 1
                    rights[piece][right] = rights[piece].get(right, 0) + 1
        for phrase, left, right in _latin_windows(source):
            if phrase not in wanted:
                continue
            rows_of[phrase].add(index)
            lefts[phrase][left] = lefts[phrase].get(left, 0) + 1
            rights[phrase][right] = rights[phrase].get(right, 0) + 1
    return rows_of, lefts, rights


def _drop_parasites(order, rows_of):
    """Keep a short string only when enough of its rows are its own.

    A substring whose every row also carries a longer kept candidate is a slice
    of that candidate, not a term of its own; a substring that also stands alone
    (a family name used on its own) survives next to its longer compound. The
    rule is applied uniformly, including inside ``の`` compounds, so a connector
    never grants a fragment an exemption.
    """
    kept = []
    for candidate in order:
        own = rows_of[candidate]
        absorbed = set()
        for other, other_rows in kept:
            if len(other) > len(candidate) and candidate in other:
                absorbed |= other_rows
        independent = len(own - absorbed) if absorbed else len(own)
        if independent < 2 and independent < PARASITE_RATIO * len(own):
            continue
        kept.append((candidate, own))
    return kept


def _latin_term_like(candidate):
    if not _LATIN_MIN_LENGTH <= len(candidate) <= MAX_NGRAM:
        return False
    if not _LATIN_ONLY.fullmatch(candidate):
        return False
    tokens = candidate.split()
    if not _LATIN_MIN_TOKENS <= len(tokens) <= _LATIN_MAX_TOKENS:
        return False
    if tokens[0].lower() in _LATIN_STOPWORDS or tokens[-1].lower() in _LATIN_STOPWORDS:
        return False
    return any(char.isupper() for char in candidate)


def _is_candidate(candidate):
    if not 2 <= len(candidate) <= MAX_NGRAM:
        return False
    return _latin_term_like(candidate) or _cjk_term_like(candidate)


def _df_floor(candidate_len, row_count):
    if candidate_len >= LONG_TERM_LEN:
        return max(DF_FLOOR_MIN, min(LONG_DF_FLOOR_CAP, math.ceil(LONG_DF_FLOOR_SCALE * math.sqrt(row_count))))
    return max(DF_FLOOR_MIN, math.ceil(DF_FLOOR_RATIO * row_count))


def _discover(rows, top_k=TOP_K):
    row_count = len(rows)
    if not row_count:
        return [], unigram_baseline(rows), 0
    baseline = unigram_baseline(rows)
    if not baseline['char_tf']:
        return [], baseline, 0
    char_df = baseline['char_df']
    char_info = baseline['char_self_info']
    spread = _rarity_spread(char_info, baseline['char_tf'])
    counts = _substring_counts(rows)
    short_floor = _df_floor(2, row_count)
    long_floor = _df_floor(LONG_TERM_LEN, row_count)
    pool = [candidate for candidate, count in counts.items()
            if count >= (long_floor if len(candidate) >= LONG_TERM_LEN else short_floor)
            and _is_candidate(candidate)]
    raw_count = len(pool)
    if not pool:
        return [], baseline, 0
    cohesion_floor = COHESION_FLOOR if row_count >= BLOCK_MIN_ROWS else 0.0
    cohesion = {}
    for candidate in pool:
        value = _cohesion(candidate, counts, char_df, row_count)
        if value >= cohesion_floor:
            cohesion[candidate] = value
    if not cohesion:
        return [], baseline, raw_count
    rows_of, lefts, rights = _candidate_evidence(rows, set(cohesion))
    # Filter boundary-locked candidates before parasite pruning so a dead
    # locked sentence never absorbs an independent shorter term inside it.
    boundary_ok = [
        candidate for candidate in cohesion
        if not (counts[candidate] >= ENTROPY_MIN_DF
                and min(_entropy(lefts[candidate]), _entropy(rights[candidate])) < ENTROPY_FLOOR)
    ]
    if not boundary_ok:
        return [], baseline, raw_count
    order = sorted(boundary_ok, key=lambda candidate: (-len(candidate), -counts[candidate], candidate))
    survived = _drop_parasites(order, rows_of)
    scored = []
    for candidate, own in survived:
        left, right = lefts[candidate], rights[candidate]
        df = counts[candidate]
        score = (WEIGHT_COHESION * _clamp(cohesion[candidate])
                 + WEIGHT_RARITY * _rarity(candidate, char_info, spread)
                 + WEIGHT_LENGTH * _clamp((len(candidate) - 2) / (MAX_NGRAM - 2))
                 + WEIGHT_BURST * _burst(own, row_count)
                 + WEIGHT_SHAPE * _shape(candidate, left, right)
                 - WEIGHT_GENERIC * _generic(df, row_count))
        scored.append((score, df, candidate))
    if not scored:
        return [], baseline, raw_count
    scored.sort(key=lambda item: (-item[0], -item[1], -len(item[2]), item[2]))
    if row_count < BLOCK_MIN_ROWS:
        threshold = None
    else:
        threshold = max(SPECIFICITY_FLOOR, scored[0][0] * SPECIFICITY_RATIO)
    ranked = [(candidate, df) for score, df, candidate in scored
              if threshold is None or score >= threshold]
    return ranked[:min(top_k, MAX_CANDIDATES)], baseline, raw_count


def frequency_candidates(rows, top_k=TOP_K):
    """Locally-scored term candidates drawn only from ``rows``."""
    ranked, _baseline, _raw_count = _discover(rows, top_k=top_k)
    return ranked


def clean_with_model(candidates, request, language, chunk=CLEAN_CHUNK):
    """Keep/translate candidates with one batched structured request per chunk."""
    entries = [f'{source}（{count} 次）' for source, count in candidates]
    kept = []
    for start in range(0, len(entries), chunk):
        block = entries[start:start + chunk]
        prompt = (
            f'以下是游戏文本中的候选术语（每行一条，括号内为出现次数）。只保留游戏专有名词、'
            f'人名/称谓、地名或需要固定译法的词。优先剔除：高频日常通用词（几乎每逢对话都出现的'
            f'普通名词、代词与寒暄语）、普通动词/形容词/副词、助词、被更长专名截断的残片与'
            f'首尾残缺的片段、整句或半句。同时出现的更完整专名与其残片只能保留完整者。'
            f'按重要性保留，最多 {MAX_CANDIDATES} 条。'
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
    """Return ``(glossary, metadata)`` for one bootstrap pass.

    Model cleaning is the last, least reliable stage: when it raises, the pass
    keeps the rule layer it already has and reports ``cleaning_failed`` instead of
    discarding the whole bootstrap. The metadata carries the discovery numbers so
    a caller can tell "nothing was found" from "everything was filtered out".
    """
    strategy = strategy if strategy in STRATEGIES else DEFAULT_STRATEGY
    glossary = _rules_glossary(rows, translate_label)
    meta = {'strategy': strategy, 'rules': len(glossary), 'candidates': 0, 'kept': 0}
    if strategy == 'hybrid':
        discovered, profile, raw_count = _discover(rows)
        known = {term for term, _ in glossary}
        candidates = [(source, count) for source, count in discovered if source not in known]
        meta['max_ngram'] = MAX_NGRAM
        meta['unigram_vocab'] = len(profile['char_tf'])
        meta['raw_candidates'] = raw_count
        meta['filtered_candidates'] = len(candidates)
        meta['candidates'] = len(candidates)
        if candidates:
            try:
                kept = clean_with_model(candidates, request, language)
            except Exception:  # noqa: BLE001 — the rule layer must survive a dead cleaner
                meta['cleaning_failed'] = True
                kept = []
            meta['kept'] = len(kept)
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


_KANJI_ONLY = re.compile(r'[\u3400-\u9fff]+')
_KATAKANA = re.compile(r'[\u30a1-\u30fa\u30fd-\u30ff]')


def _is_kanji_only(text):
    return bool(_KANJI_ONLY.fullmatch(text))


def is_hint_term(source):
    """Return True when a glossary source is a proper noun worth pinning a translation to."""
    if not source:
        return False
    if source.startswith('【') or source.endswith('さん'):
        return True
    if source in PROPER_NOUN_STOPLIST:
        return False
    length = len(source)
    if length < 2 or length > HINT_MAX_KANJI_LEN:
        return False
    if source[0] in _CONNECTORS or source[-1] in _CONNECTORS:
        return False
    if any(source[index] in _CONNECTORS and source[index + 1] in _CONNECTORS
           for index in range(length - 1)):
        return False
    if _is_kanji_only(source):
        return True
    if _KATAKANA.search(source):
        return length >= 3
    if _LATIN_ONLY.fullmatch(source):
        return length >= _LATIN_MIN_LENGTH and any(char.isupper() for char in source)
    if any(char in _CONNECTORS for char in source):
        return length >= _LATIN_MIN_LENGTH and bool(_KANJI_KATAKANA.search(source))
    return False


def hint_terms(terms):
    return [(source, target) for source, target in terms if is_hint_term(source)]


__all__ = ['CACHE_IDENTITY', 'CLEAN_CHUNK', 'DEFAULT_STRATEGY', 'HINT_MAX_KANJI_LEN',
           'MAX_CANDIDATES', 'MAX_NGRAM', 'STRATEGIES', 'TOP_K', 'build',
           'clean_with_model', 'frequency_candidates', 'hint_terms', 'is_hint_term',
           'normalize_labels', 'unigram_baseline']

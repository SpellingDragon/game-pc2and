"""Glossary bootstrap strategies: rules, frequency candidates, model cleaning.

``rules`` extracts speaker labels (``【…】``) and translates them one by one
through the model, preserving model output verbatim with no hardcoded term
lists or post-rewrites. ``hybrid`` adds source-language-agnostic
local-specificity term candidates and asks the model to keep game-specific
terms and give one translation per term in a single batched pass. Candidate
generation is deterministic; cleaning is one request.
"""
import bisect
from collections import Counter
import json
import math
import re
import unicodedata

import localization_table

STRATEGIES = ('rules', 'hybrid')
DEFAULT_STRATEGY = 'rules'

# Single-source contract constants: every consumer (pipeline cache identity,
# evaluation tooling, tests) reads them from here instead of repeating values.
MAX_NGRAM = 14
HINT_MAX_KANJI_LEN = 14
MAX_CANDIDATES = 150
TOP_K = MAX_CANDIDATES
CACHE_IDENTITY = 'glossary=hybrid-v5'
CLEAN_CHUNK = 40
CONTEXT_LIMIT = 3
CONTEXT_CLEAN_CHUNK = 10
CONTEXT_WINDOW = 30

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

# Data-driven boundary function-unit thresholds (active when row_count >=
# BLOCK_MIN_ROWS): any character or whitespace-delimited token that saturates
# the script evenly across blocks is barred at candidate edges while still
# allowed inside compound terms. Zero hardcoded per-language stopword lists.
EDGE_FUNC_DF = 0.12
EDGE_FUNC_UNIFORMITY = 0.65
EDGE_UNIFORM_DF = 0.06
EDGE_UNIFORM_UNIFORMITY = 0.75

# Universal non-letter joiners allowed inside compounds, never at edges or
# doubled. Space-delimited token phrases support every non-continuous Unicode
# script (Latin with diacritics, Cyrillic, Hangul, Greek, Arabic, Devanagari…).
_INTERNAL_JOINERS = frozenset('・')
_TOKEN_INNER_PUNCT = frozenset("'\u2019-")
_SPACED_MIN_TOKENS = 1
_SPACED_MAX_TOKENS = 4
_SPACED_MIN_LENGTH = 3
_LABEL = re.compile(r'【([^】]{1,20})】')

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
SAME_SCRIPT_LOCK_RATIO = 0.90
SELF_EXTEND_RATIO = 0.50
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


def _is_baseline_char(char):
    category = unicodedata.category(char)
    return category[0] in ('L', 'N') or char in _INTERNAL_JOINERS


def _is_continuous_char(char):
    return localization_table.is_continuous_script(char)


def _is_spaced_letter(char):
    script = localization_table.char_script(char)
    return script is not None and not localization_table.is_continuous_script(char)


def _is_spaced_token_char(char):
    if _is_spaced_letter(char):
        return True
    category = unicodedata.category(char)
    return category in ('Nd', 'Mn', 'Mc') or char in _TOKEN_INNER_PUNCT


def _is_cased_letter(char):
    return char.lower() != char.upper()


def _has_substantive_letter(text):
    return any(unicodedata.category(char) in ('Lu', 'Ll', 'Lt', 'Lo') for char in text)


def _is_auto_edge_unit(df_ratio, uniformity):
    return (
        (df_ratio >= EDGE_FUNC_DF and uniformity >= EDGE_FUNC_UNIFORMITY)
        or (df_ratio >= EDGE_UNIFORM_DF and uniformity >= EDGE_UNIFORM_UNIFORMITY)
    )


def _is_degenerate_repetition(text):
    chars = [char.casefold() for char in text if not char.isspace()]
    if len(chars) < 2 or len(set(chars)) <= 1:
        return True
    run = 1
    for index in range(1, len(chars)):
        if chars[index] == chars[index - 1]:
            run += 1
            if run >= 3:
                return True
        else:
            run = 1
    if len(chars) >= 4:
        most = Counter(chars).most_common(1)[0][1]
        if most * 3 >= len(chars) * 2:
            return True
    return False


def _is_boundary_locked_fragment(candidate, lefts, rights):
    if _is_spaced_phrase(candidate):
        return False
    for side, edge_char in ((lefts, candidate[0]), (rights, candidate[-1])):
        edge_script = localization_table.char_script(edge_char)
        if edge_script is None:
            continue
        total = sum(side.values())
        if not total:
            continue
        if side.get(edge_char, 0) / total >= SELF_EXTEND_RATIO:
            return True
        top_char, top_count = max(side.items(), key=lambda item: item[1])
        if (
            top_count / total >= SAME_SCRIPT_LOCK_RATIO
            and localization_table.char_script(top_char) == edge_script
        ):
            return True
    return False


def _has_script_run(text, scripts, min_len=2):
    run = 0
    for char in text:
        if localization_table.char_script(char) in scripts:
            run += 1
            if run >= min_len:
                return True
        else:
            run = 0
    return False


def _is_valid_cleaned_target(source, target, language):
    if not target or '\n' in target or '\r' in target:
        return False
    lang_code = localization_table.canonical_language(language)
    if lang_code is None:
        return True
    allowed = localization_table.allowed_scripts_for(lang_code)
    if allowed is not None and localization_table.has_foreign_script(target, lang_code):
        return False
    primary = localization_table.TARGET_PRIMARY_SCRIPTS.get(lang_code)
    secondary = (allowed - primary) if (allowed and primary) else frozenset()
    source_has_secondary = bool(
        secondary and any(localization_table.char_script(char) in secondary for char in source)
    )
    if primary is not None and not localization_table.has_target_script(target, lang_code):
        if not source_has_secondary:
            return False
    if secondary and not source_has_secondary and _has_script_run(target, secondary, min_len=2):
        return False
    return True


def _is_spaced_phrase(candidate):
    if not candidate:
        return False
    has_spaced = False
    for char in candidate:
        if char == ' ':
            continue
        if _is_spaced_letter(char):
            has_spaced = True
        elif not _is_spaced_token_char(char):
            return False
    return has_spaced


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

    Continuous scripts have no whitespace delimiters, so every interior offset
    is a candidate cut. Space-delimited phrases cut only on token boundaries:
    cutting mid-token would compare stems and misreport phrase cohesion.
    """
    if _is_spaced_phrase(candidate):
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
    if _is_spaced_phrase(candidate) and ' ' not in candidate:
        # A single space-delimited word is an atomic token with no inter-token
        # boundary to splice accidentally; it still faces rarity, entropy and
        # burstiness.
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
    """Language-agnostic structural and slot evidence, in ``[0, 1]``."""
    evidence = 0.0
    if any(char in _INTERNAL_JOINERS for char in candidate) or ' ' in candidate:
        evidence += 0.25
    if len(candidate) >= 5:
        evidence += 0.20
    if candidate[:1].isupper():
        evidence += 0.35
    total = sum(lefts.values()) + sum(rights.values())
    if total:
        quoted = sum(count for char, count in lefts.items() if char in _SLOT_CHARS)
        evidence += 0.30 * min(1.0, quoted / total)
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
            if not _is_baseline_char(char):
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


def term_contexts(term, rows, limit=CONTEXT_LIMIT, window=CONTEXT_WINDOW):
    """Context snippets for the first ``limit`` rows containing ``term``, in row (story) order."""
    found = []
    seen = set()
    for row in rows:
        at = row.find(term)
        if at < 0:
            continue
        start = max(0, at - window)
        end = min(len(row), at + len(term) + window)
        snippet = ' '.join(row[start:end].split())
        snippet = ('…' if start else '') + snippet + ('…' if end < len(row) else '')
        if snippet not in seen:
            seen.add(snippet)
            found.append(snippet)
            if len(found) >= limit:
                break
    return found


def context_lines(contexts, indent=''):
    return '\n'.join(f'{indent}{number}. {snippet}'
                     for number, snippet in enumerate(contexts, 1))


def _rules_glossary(rows, translate_label):
    glossary = []
    for label in _labels(rows):
        try:
            target = translate_label(label, term_contexts(label, rows))
        except Exception:  # noqa: BLE001 — one label must not abort the bootstrap
            target = ''
        glossary.append((label, target or label))
    return glossary


_MAX_RUN_CHARS = 2048
_MAX_SPACED_TOKENS = 256


def _iter_continuous_runs(source):
    length = len(source)
    index = 0
    while index < length:
        if _is_continuous_char(source[index]) or source[index] in _INTERNAL_JOINERS:
            end = index + 1
            while end < length and (_is_continuous_char(source[end]) or source[end] in _INTERNAL_JOINERS):
                end += 1
            if end - index >= 2:
                yield index, source[index:min(end, index + _MAX_RUN_CHARS)]
            index = end
        else:
            index += 1


def _iter_spaced_regions(source):
    """Yield ``(tokens, leading, trailing)`` for contiguous spaced-script spans."""
    length = len(source)
    index = 0
    while index < length:
        if not _is_spaced_token_char(source[index]):
            index += 1
            continue
        start = index
        tokens = []
        while index < length and len(tokens) < _MAX_SPACED_TOKENS:
            tok_start = index
            while index < length and _is_spaced_token_char(source[index]):
                index += 1
            raw_tok = source[tok_start:index].strip("'\u2019-")
            if raw_tok and any(_is_spaced_letter(char) for char in raw_tok):
                tokens.append(raw_tok)
            sep_start = index
            while index < length and source[index] in (' ', '\t', '\u3000'):
                index += 1
            if index == sep_start or index >= length or not _is_spaced_token_char(source[index]):
                end = sep_start
                break
        else:
            end = index
        if not tokens:
            continue
        left_idx = start
        while left_idx > 0 and source[left_idx - 1].isspace():
            left_idx -= 1
        leading = source[left_idx - 1] if left_idx > 0 else _SENTINELS[0]
        right_idx = end
        while right_idx < length and source[right_idx].isspace():
            right_idx += 1
        trailing = source[right_idx] if right_idx < length else _SENTINELS[1]
        yield tokens, leading, trailing


def _spaced_windows(source, auto_edge_tokens=frozenset()):
    """Yield ``(phrase, left, right)`` for every spaced-script token phrase."""
    for tokens, leading, trailing in _iter_spaced_regions(source):
        for start in range(len(tokens)):
            for count in range(_SPACED_MIN_TOKENS, _SPACED_MAX_TOKENS + 1):
                window = tokens[start:start + count]
                if len(window) != count:
                    break
                phrase = ' '.join(window)
                if not _SPACED_MIN_LENGTH <= len(phrase) <= MAX_NGRAM:
                    continue
                if window[0].lower() in auto_edge_tokens or window[-1].lower() in auto_edge_tokens:
                    continue
                if any(_is_cased_letter(char) for char in phrase) and not any(char.isupper() for char in phrase):
                    continue
                left = tokens[start - 1] if start else leading
                tail = start + count
                right = tokens[tail] if tail < len(tokens) else trailing
                yield phrase, left, right


def _spaced_raw_phrases(source):
    """Yield every 1..4-token spaced-script span up to ``MAX_NGRAM`` chars."""
    for tokens, _leading, _trailing in _iter_spaced_regions(source):
        for start in range(len(tokens)):
            for count in range(_SPACED_MIN_TOKENS, _SPACED_MAX_TOKENS + 1):
                window = tokens[start:start + count]
                if len(window) != count:
                    break
                phrase = ' '.join(window)
                if len(phrase) > MAX_NGRAM:
                    break
                yield phrase


def _auto_edge_tokens(rows):
    """Data-driven high-coverage uniform edge tokens for space-delimited scripts."""
    row_count = len(rows)
    if row_count < BLOCK_MIN_ROWS:
        return frozenset()
    blocks = _block_count(row_count)
    spans = [index * blocks // row_count for index in range(row_count)]
    tok_tf = {}
    tok_df = {}
    per_block = {}
    for source, span in zip(rows, spans):
        row_toks = {}
        for tokens, _leading, _trailing in _iter_spaced_regions(source):
            for token in tokens:
                key = token.lower()
                row_toks[key] = row_toks.get(key, 0) + 1
        for key, count in row_toks.items():
            tok_tf[key] = tok_tf.get(key, 0) + count
            tok_df[key] = tok_df.get(key, 0) + 1
            buckets = per_block.get(key)
            if buckets is None:
                buckets = [0] * blocks
                per_block[key] = buckets
            buckets[span] += count
    auto = set()
    for key, df in tok_df.items():
        df_ratio = df / row_count
        if df_ratio < min(EDGE_FUNC_DF, EDGE_UNIFORM_DF):
            continue
        buckets = per_block[key]
        mean = tok_tf[key] / blocks
        if not mean:
            continue
        variance = sum((value - mean) ** 2 for value in buckets) / blocks
        presence = sum(1 for value in buckets if value) / blocks
        uniformity = presence / (1 + math.sqrt(variance) / mean)
        if _is_auto_edge_unit(df_ratio, uniformity):
            auto.add(key)
    return frozenset(auto)


def _continuous_term_like(candidate, auto_edge_chars=frozenset()):
    """Language-agnostic structural + data-driven edge guard for continuous scripts."""
    if not 2 <= len(candidate) <= MAX_NGRAM:
        return False
    if candidate[0] in _INTERNAL_JOINERS or candidate[-1] in _INTERNAL_JOINERS:
        return False
    if unicodedata.category(candidate[0]) == 'Lm':
        return False
    if any(candidate[index] in _INTERNAL_JOINERS and candidate[index + 1] in _INTERNAL_JOINERS
           for index in range(len(candidate) - 1)):
        return False
    if not _has_substantive_letter(candidate):
        return False
    if _is_degenerate_repetition(candidate):
        return False
    if candidate[0] in auto_edge_chars or candidate[-1] in auto_edge_chars:
        return False
    return True


def _spaced_term_like(candidate, auto_edge_tokens=frozenset()):
    if not _SPACED_MIN_LENGTH <= len(candidate) <= MAX_NGRAM:
        return False
    if not _is_spaced_phrase(candidate):
        return False
    tokens = candidate.split()
    if not _SPACED_MIN_TOKENS <= len(tokens) <= _SPACED_MAX_TOKENS:
        return False
    if tokens[0].lower() in auto_edge_tokens or tokens[-1].lower() in auto_edge_tokens:
        return False
    if any(_is_cased_letter(char) for char in candidate) and not any(char.isupper() for char in candidate):
        return False
    if _is_degenerate_repetition(candidate):
        return False
    return True


def _is_candidate(candidate, auto_edge_chars=frozenset(), auto_edge_tokens=frozenset()):
    if not 2 <= len(candidate) <= MAX_NGRAM:
        return False
    if _is_spaced_phrase(candidate):
        return _spaced_term_like(candidate, auto_edge_tokens)
    return _continuous_term_like(candidate, auto_edge_chars)


def _substring_counts(rows):
    """Document frequency of every admissible substring/phrase of ``rows``."""
    counts = {}
    for source in rows:
        seen = set()
        for _base, run in _iter_continuous_runs(source):
            length = len(run)
            for start in range(length):
                stop = min(MAX_NGRAM, length - start)
                for span in range(2, stop + 1):
                    piece = run[start:start + span]
                    if piece in seen:
                        continue
                    seen.add(piece)
                    counts[piece] = counts.get(piece, 0) + 1
        for phrase in _spaced_raw_phrases(source):
            if phrase in seen:
                continue
            seen.add(phrase)
            counts[phrase] = counts.get(phrase, 0) + 1
    return counts


def _candidate_evidence(rows, wanted, auto_edge_tokens=frozenset()):
    """Row sets and left/right context counters for every candidate in ``wanted``."""
    rows_of = {candidate: set() for candidate in wanted}
    lefts = {candidate: {} for candidate in wanted}
    rights = {candidate: {} for candidate in wanted}
    for index, source in enumerate(rows):
        source_len = len(source)
        for base, run in _iter_continuous_runs(source):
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
        for phrase, left, right in _spaced_windows(source, auto_edge_tokens):
            if phrase not in wanted:
                continue
            rows_of[phrase].add(index)
            lefts[phrase][left] = lefts[phrase].get(left, 0) + 1
            rights[phrase][right] = rights[phrase].get(right, 0) + 1
    return rows_of, lefts, rights


def _drop_parasites(order, rows_of):
    """Keep a short string only when enough of its rows are its own."""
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
    char_uniformity = baseline['char_uniformity']
    spread = _rarity_spread(char_info, baseline['char_tf'])
    if row_count >= BLOCK_MIN_ROWS:
        auto_edge_chars = frozenset(
            char for char, df in char_df.items()
            if _is_auto_edge_unit(df / row_count, char_uniformity.get(char, 0.0))
        )
        auto_edge_tokens = _auto_edge_tokens(rows)
    else:
        auto_edge_chars = frozenset()
        auto_edge_tokens = frozenset()
    counts = _substring_counts(rows)
    short_floor = _df_floor(2, row_count)
    long_floor = _df_floor(LONG_TERM_LEN, row_count)
    pool = [candidate for candidate, count in counts.items()
            if count >= (long_floor if len(candidate) >= LONG_TERM_LEN else short_floor)
            and _is_candidate(candidate, auto_edge_chars, auto_edge_tokens)]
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
    rows_of, lefts, rights = _candidate_evidence(rows, set(cohesion), auto_edge_tokens)
    # Filter boundary-locked candidates before parasite pruning so a dead
    # locked sentence never absorbs an independent shorter term inside it.
    boundary_ok = [
        candidate for candidate in cohesion
        if not (counts[candidate] >= ENTROPY_MIN_DF
                and (min(_entropy(lefts[candidate]), _entropy(rights[candidate])) < ENTROPY_FLOOR
                     or _is_boundary_locked_fragment(candidate, lefts[candidate], rights[candidate])))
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


def clean_with_model(candidates, request, language, chunk=CLEAN_CHUNK, rows=()):
    """Keep/translate candidates with one batched structured request per chunk."""
    if rows:
        # A 4k-token server slot must hold the prompt and the JSON reply.
        chunk = min(chunk, CONTEXT_CLEAN_CHUNK)
    entries = []
    for source, count in candidates:
        entry = f'{source}（{count} 次）'
        contexts = term_contexts(source, rows)
        if contexts:
            entry += '\n' + context_lines(contexts, '    ')
        entries.append(entry)
    kept = []
    for start in range(0, len(entries), chunk):
        block = entries[start:start + chunk]
        prompt = (
            f'以下是游戏文本中的候选术语（每条以候选词开头，括号内为出现次数；其下缩进的编号行是该词'
            f'在游戏文本中按剧情先后（时间顺序）出现的上下文，仅用于判断词义、指代与译名，不要翻译或输出）。只保留游戏专有名词、'
            f'人名/称谓、地名或需要固定译法的词。优先剔除：高频日常通用词（几乎每逢对话都出现的'
            f'普通名词、代词与寒暄语）、普通动词/形容词/副词、助词、拟声词/拟态词/语气叹词、'
            f'被更长专名截断的残片与首尾残缺的片段、整句或半句。同时出现的更完整专名与其残片只能保留完整者。'
            f'按重要性保留，最多 {MAX_CANDIDATES} 条。'
            f'为保留项给出自然{language}译名（不要把拟声词或残片音译成无意义字母串）。输出 JSON 数组，元素为 '
            f'{{"source": "...", "target": "...", "keep": true}}，不要解释。\n'
            + '\n'.join(block))
        schema = {
            'type': 'array',
            'maxItems': len(block),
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
            if item.get('keep') and source and target and source not in {k for k, _ in kept}:
                kept.append((source, target))
    known = {source for source, _ in candidates}
    return [
        (source, target) for source, target in kept
        if source in known and _is_valid_cleaned_target(source, target, language)
    ]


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
                kept = clean_with_model(candidates, request, language, rows=rows)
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



def is_hint_term(source):
    """Language-agnostic structural and length guard for glossary hints."""
    if not isinstance(source, str) or not source or '\n' in source or '\r' in source:
        return False
    if source.startswith('【') and source.endswith('】'):
        return len(source) >= 3 and bool(source[1:-1].strip())
    length = len(source)
    if length < 2 or length > HINT_MAX_KANJI_LEN:
        return False
    first_cat = unicodedata.category(source[0])
    last_cat = unicodedata.category(source[-1])
    if first_cat[0] in ('P', 'S', 'Z', 'C') or first_cat == 'Lm':
        return False
    if last_cat[0] in ('P', 'S', 'Z', 'C'):
        return False
    if any(
        unicodedata.category(source[index])[0] in ('P', 'S', 'Z')
        and unicodedata.category(source[index + 1])[0] in ('P', 'S', 'Z')
        for index in range(length - 1)
    ):
        return False
    if not _has_substantive_letter(source):
        return False
    if _is_degenerate_repetition(source):
        return False
    letters = [char for char in source if unicodedata.category(char)[0] == 'L']
    if letters and all(_is_cased_letter(char) for char in letters):
        return length >= _SPACED_MIN_LENGTH and any(char.isupper() for char in letters)
    return True


def hint_terms(terms):
    return [(source, target) for source, target in terms if is_hint_term(source)]


__all__ = ['CACHE_IDENTITY', 'CLEAN_CHUNK', 'CONTEXT_CLEAN_CHUNK', 'CONTEXT_LIMIT',
           'CONTEXT_WINDOW', 'DEFAULT_STRATEGY', 'EDGE_FUNC_DF',
           'EDGE_FUNC_UNIFORMITY', 'EDGE_UNIFORM_DF', 'EDGE_UNIFORM_UNIFORMITY',
           'HINT_MAX_KANJI_LEN', 'MAX_CANDIDATES', 'MAX_NGRAM',
           'SAME_SCRIPT_LOCK_RATIO', 'SELF_EXTEND_RATIO', 'STRATEGIES',
           'TOP_K', 'build', 'clean_with_model', 'context_lines', 'frequency_candidates',
           'hint_terms', 'is_hint_term', 'term_contexts', 'unigram_baseline']

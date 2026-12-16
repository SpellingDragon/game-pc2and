"""Offline glossary and translation evaluation against local references.

The tool never runs in the build pipeline and ships no game data. Inputs stay
outside the repository; only aggregate metrics are printable.

- ``--gold``      hand-curated source/target pairs (small, trustworthy).
- ``--reference`` a shipped translation workbook/table; it is a *silver*
  reference (often machine-made), used for statistics and relative A/B, never
  reported as absolute truth.
- ``--sample``    translate a deterministic sample of rows and compare the
  output with the silver reference (character n-gram F1).
"""
import argparse
import json
import sys
import urllib.request
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import glossary  # noqa: E402
import localization_table  # noqa: E402

FUNCTION_CHARS = frozenset('的了是我你他她它在有不也就都而及与这那们着过被把和吗呢吧啊地得之其以为')


def read_gold(path):
    gold = {}
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():
            continue
        cells = line.split('\t')
        if len(cells) < 2:
            continue
        source, target = cells[0].strip(), cells[1].strip()
        if not source or source.lower() in ('source', '原文', '术语'):
            continue
        gold[source] = target
    return gold


def _pc2android():
    import importlib.util
    spec = importlib.util.spec_from_file_location('pc2android_eval', SCRIPT_DIR / 'pc2android.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_reference(path, rows):
    """Return ``{source: target}`` restricted to the table's source rows."""
    path = Path(path)
    if path.suffix.lower() == '.tsv':
        reference = {entry.source: entry.target
                     for entry in localization_table.read_table(path).entries if entry.target}
    else:
        reference = _pc2android().load_translation_workbook(path, include_unchanged=True)
    wanted = set(rows)
    return {source: target for source, target in reference.items() if source in wanted and target}


def _target_grams(text, minimum=2, maximum=4):
    import re
    grams = set()
    for run in re.findall(r'[\u3400-\u9fff\u3040-\u30ffー]{2,}', text):
        for length in range(minimum, min(maximum, len(run)) + 1):
            for start in range(len(run) - length + 1):
                gram = run[start:start + length]
                if len(gram) == 1 and gram in FUNCTION_CHARS:
                    continue
                grams.add(gram)
    return grams


def mine_silver(rows, reference, top_k=glossary.MAX_CANDIDATES):
    """Mine ``source -> target`` term pairs from a silver parallel corpus.

    A target n-gram is accepted when it co-occurs consistently with the source
    term and much more often than in the corpus at large (lift); the resulting
    pairs are tiered by support and consistency.
    """
    pairs = [(source, reference[source]) for source in rows if source in reference]
    if len(pairs) < 20:
        return []
    corpus = Counter()
    for _, target in pairs:
        corpus.update(_target_grams(target))
    total = len(pairs)
    silver = []
    for source, _ in glossary.frequency_candidates(rows, top_k=top_k):
        with_targets = [target for text, target in pairs if source in text]
        support = len(with_targets)
        if support < 5:
            continue
        counts = Counter()
        for target in with_targets:
            counts.update(_target_grams(target))
        best = None
        for gram, count in counts.items():
            if count < 3:
                continue
            consistency = count / support
            if consistency < 0.4:
                continue
            base = corpus[gram] / total
            lift = consistency / max(base, 1e-9)
            if lift < 3:
                continue
            score = consistency * min(1.0, support / 10) * min(1.0, lift / 10)
            if best is None or score > best[0]:
                best = (score, gram, consistency, lift)
        if best is None:
            continue
        _, gram, consistency, lift = best
        tier = 'high' if support >= 10 and consistency >= 0.6 else 'medium'
        silver.append({'source': source, 'target': gram, 'tier': tier,
                       'support': support, 'consistency': round(consistency, 3),
                       'lift': round(lift, 2)})
    return silver


def silver_metrics(glossary_terms, silver):
    final = dict(glossary_terms)
    high = [item for item in silver if item['tier'] == 'high']
    covered = [item for item in high if item['source'] in final]
    exact = [item for item in covered if final[item['source']] == item['target']]
    by_source = {item['source']: item for item in silver}
    matched = [(source, target) for source, target in final.items() if source in by_source]
    exact_matched = sum(1 for source, target in matched if by_source[source]['target'] == target)
    return {
        'silver_high': len(high),
        'silver_high_recall': round(len(covered) / max(len(high), 1), 4),
        'silver_high_accuracy': round(len(exact) / max(len(covered), 1), 4),
        'silver_matched': len(matched),
        'silver_exact_precision': round(exact_matched / max(len(matched), 1), 4),
    }


class ServerRequests:
    def __init__(self, server):
        self.server = server
        self.count = 0

    def __call__(self, prompt, max_tokens, schema=None):
        self.count += 1
        payload = {
            'model': 'hymt3',
            'messages': [{'role': 'user', 'content': prompt}],
            'max_tokens': max_tokens,
            'temperature': 0.7,
            'top_p': 0.6,
            'top_k': 20,
            'repetition_penalty': 1.05,
            'chat_template_kwargs': {'reasoning_effort': 'no_think'},
        }
        if schema is not None:
            payload['response_format'] = {'type': 'json_schema', 'schema': schema}
        request = urllib.request.Request(
            self.server.rstrip('/') + '/v1/chat/completions',
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=600) as response:
            result = json.load(response)
        return result['choices'][0]['message']['content'].strip()


def score(rows, gold, silver, strategy, request):
    candidates = glossary.frequency_candidates(rows)
    candidate_sources = {source for source, _ in candidates}
    gold_sources = set(gold)
    long_candidates = sum(1 for source in candidate_sources if len(source) > 6)
    candidate_precision = round(
        len(gold_sources & candidate_sources) / max(len(candidate_sources), 1), 4)
    long_candidate_ratio = round(long_candidates / max(len(candidate_sources), 1), 4)
    request = request or (lambda prompt, max_tokens, schema=None: '[]')

    def translate_label(label, contexts):
        prompt = f'将以下游戏说话人标签翻译成简体中文，只输出译文，不要解释：\n\n{label}'
        if contexts:
            prompt += (
                '\n\n# 标签上下文（按剧情先后顺序排列，仅用于理解身份与语气，不要翻译或输出）\n'
                + glossary.context_lines(contexts))
        return request(prompt, 128)

    glossary_terms, meta = glossary.build(rows, strategy, translate_label, request, '简体中文')
    final = dict(glossary_terms)
    hits = gold_sources & set(final)
    cleaned = {source: target for source, target in final.items() if source in candidate_sources}
    cleaned_hits = gold_sources & set(cleaned)
    accuracy = sum(1 for source in cleaned_hits if cleaned[source] == gold[source]) / max(
        len(cleaned_hits), 1)
    result = {
        'strategy': strategy,
        'rows': len(rows),
        'gold': len(gold_sources),
        'candidates': len(candidate_sources),
        'candidate_recall': round(len(gold_sources & candidate_sources) / max(len(gold_sources), 1), 4),
        'candidate_precision': candidate_precision,
        'long_candidates': long_candidates,
        'long_candidate_ratio': long_candidate_ratio,
        'cleaned': len(cleaned),
        'cleaned_recall': round(len(cleaned_hits) / max(len(gold_sources), 1), 4),
        'glossary': len(final),
        'glossary_recall': round(len(hits) / max(len(gold_sources), 1), 4),
        'translation_accuracy': round(accuracy, 4),
        'requests': getattr(request, 'count', 0),
        'meta': meta,
    }
    if silver is not None:
        result.update(silver_metrics(glossary_terms, silver))
    return result


def ngram_f1(target, reference, size=2):
    def grams(text):
        text = ''.join(text.split())
        return Counter(text[i:i + size] for i in range(max(0, len(text) - size + 1)))
    left, right = grams(target), grams(reference)
    overlap = sum((left & right).values())
    if not left or not right:
        return 0.0
    precision = overlap / sum(left.values())
    recall = overlap / sum(right.values())
    return 2 * precision * recall / max(precision + recall, 1e-9)


def sample_translation(rows, reference, request, sample=120):
    chosen = [source for source in rows if source in reference]
    if len(chosen) > sample:
        step = len(chosen) / sample
        chosen = [chosen[int(index * step)] for index in range(sample)]
    module = _pc2android()
    scores = []
    exact = 0
    for start in range(0, len(chosen), 8):
        batch = chosen[start:start + 8]
        schema = {'type': 'array', 'items': {'type': 'string'},
                  'minItems': len(batch), 'maxItems': len(batch)}
        data = json.loads(request(module.hymt3_structured_prompt(batch, 'zh-Hans'), 1536, schema))
        for source, target in zip(batch, data):
            expected = reference[source]
            scores.append(ngram_f1(str(target), expected))
            exact += int(str(target).strip() == expected.strip())
    return {
        'sample': len(scores),
        'silver_similarity': round(sum(scores) / max(len(scores), 1), 4),
        'silver_exact': round(exact / max(len(scores), 1), 4),
        'requests': getattr(request, 'count', 0),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--table', type=Path, required=True)
    parser.add_argument('--gold', type=Path, default=None)
    parser.add_argument('--reference', type=Path, default=None)
    parser.add_argument('--strategy', choices=glossary.STRATEGIES, default='hybrid')
    parser.add_argument('--server', default=None)
    parser.add_argument('--sample', type=int, default=0)
    args = parser.parse_args()
    table = localization_table.read_table(args.table)
    rows = table.rows()
    gold = read_gold(args.gold) if args.gold else {}
    reference = read_reference(args.reference, rows) if args.reference else None
    silver = mine_silver(rows, reference) if reference else None
    request = ServerRequests(args.server) if args.server else None
    result = score(rows, gold, silver, args.strategy, request)
    if reference is not None:
        result['reference_coverage'] = f'{len(reference)}/{len(rows)}'
        result['silver_terms'] = len(silver) if silver else 0
        result['silver_high'] = sum(1 for item in silver if item['tier'] == 'high') if silver else 0
    if args.sample and reference:
        if args.server:
            result['sample'] = sample_translation(
                rows, reference, ServerRequests(args.server), args.sample)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

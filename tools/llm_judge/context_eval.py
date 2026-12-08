#!/usr/bin/env python3
"""Generate a context-injection SBS round for a local Hy-MT3 model.

The production prompt is unchanged; this script builds two single-item
translations per source:

* base: no history;
* ctx:  last N preceding source lines from the same script.

Both use the same model, sampling parameters and (optional) term hints, then
the existing SBS harness prepares a blind baseline-vs-context round. Game text
and translations stay outside the repository.
"""
import argparse
import importlib.util
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import localization_table  # noqa: E402
import pc2android  # noqa: E402


def load_judge():
    path = Path(__file__).with_name('judge.py')
    spec = importlib.util.spec_from_file_location('sbs_judge', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_items(round_dir):
    mapping = json.loads(
        (Path(round_dir) / 'private' / 'mapping.json').read_text(encoding='utf-8'))['questions']
    questions = {}
    for line in (Path(round_dir) / 'questions.jsonl').read_text(encoding='utf-8').splitlines():
        if line.strip():
            row = json.loads(line)
            questions[row['question_id']] = row
    items = {}
    for qid, meta in mapping.items():
        item = meta['item_id']
        if item not in items:
            question = questions[qid]
            items[item] = {
                'id': item,
                'source': question['source'],
                'context': question.get('context', ''),
            }
    return [items[key] for key in sorted(items)]


def build_histories(table, items, limit, max_chars=600):
    groups = defaultdict(list)
    histories = {}
    for entry in table.entries:
        prefix = entry.key.rsplit('#', 1)[0] if '#' in entry.key else entry.key
        prior = [value for value in groups[prefix] if value]
        if entry.source and entry.source not in histories:
            window = prior[-limit:] if limit else []
            while window and sum(len(value) + 1 for value in window) > max_chars:
                window.pop(0)
            histories[entry.source] = window
        groups[prefix].append(entry.source)
    return {item['id']: histories.get(item['source'], []) for item in items}


def read_hints(path):
    if not path:
        return []
    terms = []
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        if '\t' in line:
            source, target = line.split('\t', 1)
            if source.strip() and target.strip():
                terms.append((source.strip(), target.strip()))
    return terms


def translate(server, items, histories, terms, workers):
    schema = {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1, 'maxItems': 1}

    def one(pair):
        item, contextual = pair
        history = [pc2android.prepare_hymt3_source(text)
                   for text in histories.get(item['id'], [])] if contextual else []
        prompt = pc2android.hymt3_structured_prompt(
            [pc2android.prepare_hymt3_source(item['source'])], 'zh-Hans', terms, history)
        raw = pc2android.hymt3_request(server, prompt, 1024, schema)
        data = json.loads(raw)
        if len(data) != 1:
            raise RuntimeError(f'HYMT3 context batch length mismatch for {item["id"]}')
        return item['id'], str(data[0])

    tasks = [(item, contextual) for item in items for contextual in (False, True)]
    results = {'base': {}, 'ctx': {}}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(one, task): task for task in tasks}
        for future in futures:
            task = futures[future]
            item = task[0]
            target = future.result()
            results['ctx' if task[1] else 'base'][item['id']] = target[1]
    return results


def main():
    parser = argparse.ArgumentParser(description='Generate context-injection SBS round')
    parser.add_argument('--pilot', type=Path, default=Path.home()/'.pc2android/judge/sbs-pilot-20261205')
    parser.add_argument('--table', type=Path, default=Path.home()/'.pc2android/eval/qingmi/table.tsv')
    parser.add_argument('--history', type=int, default=3)
    parser.add_argument('--hints', type=Path, default=None)
    parser.add_argument('--server', default=None)
    parser.add_argument('--model', type=Path, default=Path.home()/'.pc2android/hymt3/Hy-MT3-1.8B-Q4_K_M.gguf')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--judges', type=int, default=8)
    parser.add_argument('--batch-size', type=int, default=20)
    parser.add_argument('--seed', type=int, default=20261206)
    args = parser.parse_args()

    items = load_items(args.pilot)
    table = localization_table.read_table(args.table)
    histories = build_histories(table, items, args.history)
    missing = [item['id'] for item in items if not histories.get(item['id'])]
    if missing:
        raise SystemExit(f'items without history: {missing[:5]} ({len(missing)})')
    terms = read_hints(args.hints)
    process = None
    if args.server:
        server = args.server
    else:
        server, process = pc2android.start_hymt3_server(
            args.model, args.workers, port=18080, context=32768)
    try:
        results = translate(server, items, histories, terms, args.workers)
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except Exception:
                process.kill()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'items.json').write_text(
        json.dumps({'items': items}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for name in ('base', 'ctx'):
        lines = [f'{item["id"]}\t{results[name][item["id"]]}' for item in items]
        (out / f'{name}.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    judge = load_judge()
    judge.prepare_round(
        items,
        {'base': results['base'], 'ctx': results['ctx']},
        [('base', 'ctx')],
        [f'j{index:02d}' for index in range(1, args.judges + 1)],
        out / 'sbs', item_limit=len(items), batch_size=args.batch_size,
        seed=args.seed, aa_rate=0.05, force=True)
    print(json.dumps({
        'out': str(out), 'items': len(items), 'history': args.history,
        'questions': len(items) * args.judges,
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()

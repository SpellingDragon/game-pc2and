#!/usr/bin/env python3
"""Measure the marginal effect of history length with an SBS round.

For every source item, generate h0/h1/h2/... translations with the last N
preceding source lines. Baseline h0 has no history block. The SBS round uses
adjacent pairs (h0-h1, h1-h2, ...), so each pair answers "does one more history
segment help?" rather than mixing several steps into one comparison.
"""
import argparse
import importlib.util
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(Path(__file__).parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).parent))

import context_eval  # noqa: E402
import localization_table  # noqa: E402
import pc2android  # noqa: E402


def load_judge():
    path = Path(__file__).with_name('judge.py')
    spec = importlib.util.spec_from_file_location('sbs_judge_curve', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parse_histories(text):
    values = [int(part) for part in str(text).split(',') if str(part).strip()]
    if 0 not in values:
        values.insert(0, 0)
    values = sorted(set(values))
    if any(value < 0 for value in values):
        raise ValueError('history values must be non-negative')
    return values


def translate(server, items, histories, values, terms, workers):
    schema = {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1, 'maxItems': 1}

    def request_one(prompt):
        last = None
        for _ in range(3):
            raw = pc2android.clean_hymt3_output(
                pc2android.hymt3_request(server, prompt, 2048, schema))
            try:
                data = json.loads(raw)
            except ValueError as error:
                last = error
                continue
            if len(data) == 1:
                return str(data[0])
            last = RuntimeError('length mismatch')
        raise RuntimeError(f'HYMT3 history request failed: {last}')

    def one(task):
        item, value = task
        history = [pc2android.prepare_hymt3_source(text)
                   for text in histories.get(item['id'], [])[-value:]] if value else []
        prompt = pc2android.hymt3_structured_prompt(
            [pc2android.prepare_hymt3_source(item['source'])], 'zh-Hans', terms, history)
        return value, item['id'], request_one(prompt)

    results = {value: {} for value in values}
    tasks = [(item, value) for item in items for value in values]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, task) for task in tasks]
        for future in futures:
            value, item_id, target = future.result()
            results[value][item_id] = target
    return results


def main():
    parser = argparse.ArgumentParser(description='Measure history-length marginal effect with SBS')
    parser.add_argument('--pilot', type=Path, default=Path.home()/'.pc2android/judge/sbs-pilot-20261205')
    parser.add_argument('--table', type=Path, default=Path.home()/'.pc2android/eval/qingmi/table.tsv')
    parser.add_argument('--histories', default='0,1,2,3,5')
    parser.add_argument('--max-chars', type=int, default=1000)
    parser.add_argument('--hints', type=Path, default=None)
    parser.add_argument('--server', default=None)
    parser.add_argument('--model', type=Path, default=Path.home()/'.pc2android/hymt3/Hy-MT3-1.8B-Q4_K_M.gguf')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--judges', type=int, default=8)
    parser.add_argument('--batch-size', type=int, default=20)
    parser.add_argument('--aa-rate', type=float, default=0.05)
    parser.add_argument('--seed', type=int, default=20261207)
    args = parser.parse_args()

    values = parse_histories(args.histories)
    items = context_eval.load_items(args.pilot)
    table = localization_table.read_table(args.table)
    histories = context_eval.build_histories(table, items, max(values), args.max_chars)
    missing = [item['id'] for item in items if not histories.get(item['id'])]
    if missing:
        raise SystemExit(f'items without history: {missing[:5]} ({len(missing)})')
    terms = context_eval.read_hints(args.hints)
    process = None
    if args.server:
        server = args.server
    else:
        server, process = pc2android.start_hymt3_server(
            args.model, args.workers, port=18080, context=32768)
    try:
        results = translate(server, items, histories, values, terms, args.workers)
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
    systems = {f'h{value}': results[value] for value in values}
    for name, mapping in systems.items():
        lines = [f'{item["id"]}\t{mapping[item["id"]]}' for item in items]
        (out / f'{name}.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    pairs = [(f'h{left}', f'h{right}') for left, right in zip(values, values[1:])]
    judge = load_judge()
    judge.prepare_round(
        items, systems, pairs,
        [f'j{index:02d}' for index in range(1, args.judges + 1)],
        out / 'sbs', item_limit=len(items), batch_size=args.batch_size,
        seed=args.seed, aa_rate=args.aa_rate, force=True)
    print(json.dumps({
        'out': str(out), 'items': len(items), 'histories': values,
        'pairs': pairs, 'questions': len(items) * len(pairs) * args.judges,
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()

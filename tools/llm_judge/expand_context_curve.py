#!/usr/bin/env python3
"""Expand the history-length curve with additional table items.

Reuse the h0/h1/h2/h3/h5 translations already generated for the pilot items,
add new items from the standard table, and prepare a larger SBS round.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (SCRIPTS, Path(__file__).parent):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import context_eval  # noqa: E402
import context_curve_eval  # noqa: E402
import localization_table  # noqa: E402
import pc2android  # noqa: E402


def load_judge():
    path = Path(__file__).with_name('judge.py')
    spec = importlib.util.spec_from_file_location('sbs_judge_expand', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_tsv(path):
    values = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if '\t' in line:
            key, value = line.split('\t', 1)
            values[key] = value
    return values


def main():
    parser = argparse.ArgumentParser(description='Expand history curve sample')
    parser.add_argument('--base-round', type=Path, required=True)
    parser.add_argument('--table', type=Path, default=Path.home()/'.pc2android/eval/qingmi/table.tsv')
    parser.add_argument('--extra', type=int, default=20)
    parser.add_argument('--histories', default='0,1,2,3,5')
    parser.add_argument('--max-chars', type=int, default=1000)
    parser.add_argument('--model', type=Path, default=Path.home()/'.pc2android/hymt3/Hy-MT3-1.8B-Q4_K_M.gguf')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--server', default=None)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--new-only', action='store_true',
                        help='prepare only the newly added items in the SBS round')
    parser.add_argument('--judges', type=int, default=8)
    parser.add_argument('--batch-size', type=int, default=20)
    parser.add_argument('--aa-rate', type=float, default=0.05)
    parser.add_argument('--seed', type=int, default=20261208)
    args = parser.parse_args()

    values = context_curve_eval.parse_histories(args.histories)
    base = Path(args.base_round)
    base_items = json.loads((base/'items.json').read_text(encoding='utf-8'))['items']
    existing_sources = {item['source'] for item in base_items}
    base_translations = {value: read_tsv(base/f'h{value}.tsv') for value in values}
    table = localization_table.read_table(args.table)
    rows = [{'id': f't{index:05d}', 'source': source, 'context': ''}
            for index, source in enumerate(table.rows())]
    histories = context_eval.build_histories(table, rows, max(values), args.max_chars)
    candidates = []
    seen = set()
    for item in rows:
        source = item['source']
        if source in existing_sources or source in seen:
            continue
        if not (10 <= len(source) <= 60) or '\n' in source or '\t' in source:
            continue
        if source.lstrip().startswith('\\'):
            continue
        if len(histories.get(item['id'], [])) < max(values):
            continue
        seen.add(source)
        candidates.append({'id': f'x{len(candidates)+1:03d}', 'source': source, 'context': ''})
        if len(candidates) >= args.extra:
            break
    if len(candidates) < args.extra:
        raise SystemExit(f'only {len(candidates)} extra items found')
    all_items = base_items + candidates
    all_histories = context_eval.build_histories(table, all_items, max(values), args.max_chars)
    process = None
    if args.server:
        server = args.server
    else:
        server, process = pc2android.start_hymt3_server(
            args.model, args.workers, port=18080, context=32768)
    try:
        fresh = context_curve_eval.translate(
            server, candidates, all_histories, values, [], args.workers)
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except Exception:
                process.kill()

    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    prepare_items = candidates if args.new_only else all_items
    (out/'items.json').write_text(
        json.dumps({'items': prepare_items}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    systems = {}
    for value in values:
        merged = dict(base_translations[value])
        merged.update(fresh[value])
        systems[f'h{value}'] = merged
        lines = [f'{item["id"]}\t{merged[item["id"]]}' for item in all_items]
        (out/f'h{value}.tsv').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    pairs = [(f'h{left}', f'h{right}') for left, right in zip(values, values[1:])]
    judge = load_judge()
    prepare_items = candidates if args.new_only else all_items
    prepare_systems = (
        {name: {item['id']: targets[item['id']] for item in candidates}
         for name, targets in systems.items()}
        if args.new_only else systems)
    judge.prepare_round(
        prepare_items, prepare_systems, pairs,
        [f'j{index:02d}' for index in range(1, args.judges+1)],
        out/'sbs', item_limit=len(prepare_items), batch_size=args.batch_size,
        seed=args.seed, aa_rate=args.aa_rate, force=True)
    print(json.dumps({
        'out': str(out), 'items': len(prepare_items), 'extra': len(candidates),
        'histories': values, 'pairs': pairs,
        'questions': len(prepare_items)*len(pairs)*args.judges,
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()

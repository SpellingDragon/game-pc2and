#!/usr/bin/env python3
"""Regroup unanswered SBS questions into larger, fresh batches.

Answered questions keep their existing batch assignment; only unanswered
question IDs move to new ``rNNN`` batches. No answers are changed.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description='Regroup unanswered SBS questions')
    parser.add_argument('--round', type=Path, required=True)
    parser.add_argument('--batch-size', type=int, default=50)
    args = parser.parse_args()

    round_dir = Path(args.round)
    mapping_path = round_dir / 'private' / 'mapping.json'
    data = json.loads(mapping_path.read_text(encoding='utf-8'))
    mapping = data['questions']
    answers = {}
    answers_path = round_dir / 'answers.jsonl'
    if answers_path.exists():
        for line in answers_path.read_text(encoding='utf-8').splitlines():
            if line.strip():
                row = json.loads(line)
                answers[row['question_id']] = row
    by_judge = defaultdict(list)
    for qid, meta in mapping.items():
        if qid not in answers:
            by_judge[meta['judge']].append(qid)
    created = 0
    for judge in sorted(by_judge):
        qids = by_judge[judge]
        for offset in range(0, len(qids), args.batch_size):
            batch = f'r{offset // args.batch_size + 1:03d}'
            chunk = qids[offset:offset + args.batch_size]
            path = round_dir / 'batches' / judge / f'{batch}.json'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({
                'judge': judge, 'batch': batch, 'questions': chunk,
            }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            for qid in chunk:
                mapping[qid]['batch'] = batch
            created += 1
    mapping_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({
        'round': str(round_dir),
        'answered': len(answers),
        'remaining': sum(len(value) for value in by_judge.values()),
        'new_batches': created,
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()

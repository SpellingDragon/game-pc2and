#!/usr/bin/env python3
"""Side-by-side (SBS) pairwise judge harness.

Each question shows exactly two anonymous translations. The answer is one of:

* A = the left translation is better
* B = the right translation is better
* C = tie

The system identity and A/B order live in private/mapping.json. Agents only see
questions and the answer CLI; they never need to load a whole ranking.
"""
import argparse
import fcntl
import json
import os
import random
import shlex
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

CHOICES = {'A', 'B', 'C'}
RUBRIC = (
    '比较左右两段译文。A=左边更好，B=右边更好，C=打平。'
    '综合信、达、雅与游戏上下文；不要因为长度、标点或单个人名单独判优。'
)


def _now():
    return datetime.now(timezone.utc).isoformat()


def _atomic_write(path, text, mode=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(text, encoding='utf-8')
    if mode is not None:
        os.chmod(temporary, mode)
    os.replace(temporary, path)


def _write_json(path, value, mode=None):
    _atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n', mode)


def _write_jsonl(path, rows, mode=None):
    _atomic_write(path, ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows), mode)


def _read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _read_jsonl(path):
    rows = []
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _safe_name(value, what):
    text = str(value)
    if not text or any(char in text for char in '/\\') or text in ('.', '..'):
        raise ValueError(f'invalid {what}: {value!r}')
    return text


def read_items(path):
    data = _read_json(path)
    raw = data.get('items') if isinstance(data, dict) else data
    if not isinstance(raw, list):
        raise ValueError('items must be a list or an object with an items list')
    items = []
    seen = set()
    for row in raw:
        if not isinstance(row, dict):
            raise ValueError('each item must be an object')
        item_id = _safe_name(row.get('id'), 'item id')
        source = str(row.get('source') or '')
        if not source.strip():
            raise ValueError(f'item {item_id} has no source')
        if item_id in seen:
            raise ValueError(f'duplicate item id: {item_id}')
        seen.add(item_id)
        items.append({'id': item_id, 'source': source,
                      'context': str(row.get('context') or '')})
    if not items:
        raise ValueError('no items')
    return items


def read_system(path):
    rows = {}
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():
            continue
        if '\t' not in line:
            raise ValueError(f'{path}: expected id<TAB>target')
        key, target = line.split('\t', 1)
        key = key.strip()
        if key.lower() in ('id', 'key', 'item_id'):
            continue
        if key:
            if not target.strip():
                raise ValueError(f'{path}: empty target for {key}')
            rows[key] = target
    return rows


def parse_pairs(values):
    pairs = []
    seen = set()
    for raw in values:
        for part in str(raw).split(','):
            if not part.strip():
                continue
            if ':' not in part:
                raise ValueError(f'invalid pair: {part!r}')
            left, right = part.split(':', 1)
            pair = (_safe_name(left.strip(), 'system'), _safe_name(right.strip(), 'system'))
            if pair[0] == pair[1]:
                raise ValueError(f'pair must use two different systems: {part!r}')
            if pair not in seen:
                seen.add(pair)
                pairs.append(pair)
    if not pairs:
        raise ValueError('at least one --pair is required')
    return pairs


def parse_judges(value, count):
    if value:
        judges = [part.strip() for part in value.split(',') if part.strip()]
    else:
        judges = [f'j{index:02d}' for index in range(1, count + 1)]
    for judge in judges:
        _safe_name(judge, 'judge id')
    if len(set(judges)) != len(judges):
        raise ValueError('duplicate judge id')
    return judges


def _read_batch(round_dir, judge, batch):
    path = Path(round_dir) / 'batches' / _safe_name(judge, 'judge') / f'{_safe_name(batch, "batch")}.json'
    data = _read_json(path)
    if data.get('judge') != judge or data.get('batch') != batch:
        raise ValueError(f'batch metadata mismatch: {path}')
    return data


def _load_answers(round_dir):
    path = Path(round_dir) / 'answers.jsonl'
    if not path.is_file():
        return {}
    answers = {}
    for row in _read_jsonl(path):
        qid = row.get('question_id')
        if qid in answers:
            raise ValueError(f'duplicate answer: {qid}')
        answers[qid] = row
    return answers


def _load_questions(round_dir):
    return {row['question_id']: row for row in _read_jsonl(Path(round_dir) / 'questions.jsonl')}


def _lock(handle, exclusive=True):
    fcntl.flock(handle, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)


def _interleave(qids, mapping, rng):
    remaining = defaultdict(list)
    for qid in qids:
        remaining[mapping[qid]['item_id']].append(qid)
    for values in remaining.values():
        rng.shuffle(values)
    ordered = []
    previous = None
    while remaining:
        candidates = [item for item in remaining if item != previous]
        if not candidates:
            candidates = list(remaining)
        max_length = max(len(remaining[item]) for item in candidates)
        candidates = [item for item in candidates if len(remaining[item]) == max_length]
        item = rng.choice(candidates)
        ordered.append(remaining[item].pop())
        if not remaining[item]:
            del remaining[item]
        previous = item
    return ordered


def prepare_round(items, systems, pairs, judges, out_dir, *, item_limit=40,
                   batch_size=20, seed=0, aa_rate=0.0, force=False):
    if batch_size <= 0:
        raise ValueError('batch size must be positive')
    if not 0 <= aa_rate <= 1:
        raise ValueError('aa rate must be between 0 and 1')
    missing = {}
    selected = list(items)
    if item_limit and item_limit < len(selected):
        selected = random.Random(seed).sample(selected, item_limit)
    for name in systems:
        absent = [item['id'] for item in selected if item['id'] not in systems[name]]
        if absent:
            missing[name] = absent
    if missing:
        summary = ', '.join(f'{name}: {len(ids)}' for name, ids in sorted(missing.items()))
        raise ValueError(f'systems missing items: {summary}')

    out = Path(out_dir)
    if out.exists() and any(out.iterdir()) and not force:
        raise FileExistsError(f'{out} is not empty; use --force to replace')
    (out / 'private').mkdir(parents=True, exist_ok=True, mode=0o700)
    (out / 'batches').mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    rng.shuffle(selected)
    system_names = sorted(systems)

    questions = []
    mapping = {}
    judge_question_ids = {judge: [] for judge in judges}

    def add_question(judge, item, left_system, right_system, *, pair=None, aa=False):
        qid = f'q{len(questions) + 1:06d}'
        left = systems[left_system][item['id']]
        right = systems[right_system][item['id']]
        questions.append({
            'question_id': qid,
            'source': item['source'],
            'context': item['context'],
            'left': left,
            'right': right,
            'options': {'A': 'left', 'B': 'right', 'C': 'tie'},
            'rubric': RUBRIC,
        })
        mapping[qid] = {
            'item_id': item['id'], 'judge': judge, 'batch': '',
            'left': left_system, 'right': right_system,
            'pair': None if aa else list(pair),
            'aa': aa, 'system': left_system if aa else None,
        }
        judge_question_ids[judge].append(qid)

    for judge in judges:
        for item in selected:
            for first, second in pairs:
                if rng.random() < 0.5:
                    left, right = first, second
                else:
                    left, right = second, first
                add_question(judge, item, left, right, pair=(first, second))
            if aa_rate and rng.random() < aa_rate:
                system = rng.choice(system_names)
                add_question(judge, item, system, system, aa=True)

    for judge, qids in judge_question_ids.items():
        ordered = _interleave(qids, mapping, rng)
        for offset in range(0, len(ordered), batch_size):
            batch = f'b{offset // batch_size + 1:03d}'
            chunk = ordered[offset:offset + batch_size]
            _write_json(out / 'batches' / judge / f'{batch}.json', {
                'judge': judge, 'batch': batch, 'questions': chunk,
            })
            for qid in chunk:
                mapping[qid]['batch'] = batch

    _write_jsonl(out / 'questions.jsonl', questions)
    _write_json(out / 'private' / 'mapping.json', {
        'schema': 1, 'seed': seed, 'pairs': [list(pair) for pair in pairs],
        'questions': mapping,
    }, mode=0o600)
    manifest = {
        'schema': 1,
        'created_at': _now(),
        'seed': seed,
        'items': len(selected),
        'questions': len(questions),
        'judges': judges,
        'batch_size': batch_size,
        'aa_rate': aa_rate,
        'batching': {judge: len(list((out / 'batches' / judge).glob('*.json')))
                     for judge in judges},
        'rubric': RUBRIC,
    }
    _write_json(out / 'manifest.json', manifest)
    return manifest


def next_question(round_dir, judge, batch):
    batch_data = _read_batch(round_dir, judge, batch)
    answers = _load_answers(round_dir)
    questions = _load_questions(round_dir)
    for qid in batch_data['questions']:
        if qid not in answers:
            return {'done': False, **questions[qid]}
    return {'done': True, 'judge': judge, 'batch': batch,
            'answered': len(batch_data['questions'])}


def record_answer(round_dir, judge, batch, question_id, choice):
    choice = str(choice).upper()
    if choice not in CHOICES:
        raise ValueError(f'choice must be A, B or C: {choice!r}')
    batch_data = _read_batch(round_dir, judge, batch)
    if question_id not in batch_data['questions']:
        raise ValueError(f'question {question_id} is not in {judge}/{batch}')
    mapping = _read_json(Path(round_dir) / 'private' / 'mapping.json')['questions']
    meta = mapping.get(question_id)
    if meta is None:
        raise ValueError(f'unknown question: {question_id}')
    if meta['judge'] != judge:
        raise ValueError(f'question {question_id} belongs to {meta["judge"]}')
    if meta['batch'] != batch:
        raise ValueError(f'question {question_id} belongs to batch {meta["batch"]}')

    answers_path = Path(round_dir) / 'answers.jsonl'
    lock_path = Path(round_dir) / 'answers.lock'
    with open(lock_path, 'a+') as lock:
        _lock(lock)
        answers = _load_answers(round_dir)
        if question_id in answers:
            previous = answers[question_id]
            if previous['choice'] == choice:
                return {'accepted': True, 'duplicate': True, 'question_id': question_id,
                        'choice': choice}
            raise ValueError(f'question {question_id} already answered {previous["choice"]}')
        row = {
            'question_id': question_id,
            'judge': judge,
            'batch': batch,
            'choice': choice,
            'answered_at': _now(),
        }
        with open(answers_path, 'a', encoding='utf-8') as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        remaining = sum(1 for qid in batch_data['questions'] if qid not in answers and qid != question_id)
        return {'accepted': True, 'duplicate': False, 'question_id': question_id,
                'choice': choice, 'remaining': remaining}


def _bootstrap(scores_by_item, seed, rounds=1000):
    items = sorted(scores_by_item)
    if not items:
        return None
    generator = random.Random(seed)
    means = []
    for _ in range(rounds):
        sampled = [generator.choice(items) for _ in items]
        values = [value for item in sampled for value in scores_by_item[item]]
        means.append(sum(values) / len(values))
    means.sort()
    return [round(means[int(rounds * 0.025)], 4), round(means[int(rounds * 0.975)], 4)]


def _cohen_kappa(left, right):
    pairs = list(zip(left, right))
    if not pairs:
        return None
    total = len(pairs)
    observed = sum(a == b for a, b in pairs) / total
    categories = set(left) | set(right)
    expected = sum((left.count(category) / total) * (right.count(category) / total)
                   for category in categories)
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)


def collect_round(round_dir, *, allow_partial=False, seed=1):
    round_dir = Path(round_dir)
    mapping = _read_json(round_dir / 'private' / 'mapping.json')['questions']
    answers = _load_answers(round_dir)
    missing = [qid for qid in mapping if qid not in answers]
    extra = [qid for qid in answers if qid not in mapping]
    if extra:
        raise ValueError(f'answers for unknown questions: {extra[:5]}')
    if missing and not allow_partial:
        raise RuntimeError(f'incomplete round: {len(missing)} of {len(mapping)} questions unanswered')

    pair_stats = defaultdict(lambda: {'n': 0, 'wins_a': 0, 'wins_b': 0, 'ties': 0})
    pair_scores = defaultdict(lambda: defaultdict(list))
    judge_stats = defaultdict(lambda: {'n': 0, 'ties': 0, 'left': 0, 'right': 0, 'aa_n': 0})
    aa_total = aa_ties = 0
    regular = 0
    left_choices = right_choices = 0
    agreement_units = defaultdict(list)
    judge_choices = defaultdict(dict)

    for qid, meta in mapping.items():
        answer = answers.get(qid)
        if answer is None:
            continue
        choice = answer['choice']
        judge = meta['judge']
        if meta['aa']:
            aa_total += 1
            judge_stats[judge]['aa_n'] += 1
            if choice == 'C':
                aa_ties += 1
            continue
        judge_stats[judge]['n'] += 1
        regular += 1
        if choice == 'A':
            left_choices += 1
            winner = meta['left']
        elif choice == 'B':
            right_choices += 1
            winner = meta['right']
        else:
            winner = None
        first, second = meta['pair']
        key = f'{first} vs {second}'
        stats = pair_stats[key]
        stats['n'] += 1
        if winner == first:
            stats['wins_a'] += 1
            score = 1.0
            normalized = 'first'
        elif winner == second:
            stats['wins_b'] += 1
            score = 0.0
            normalized = 'second'
        else:
            stats['ties'] += 1
            score = 0.5
            normalized = 'tie'
        pair_scores[key][meta['item_id']].append(score)
        if choice == 'C':
            judge_stats[judge]['ties'] += 1
        elif choice == 'A':
            judge_stats[judge]['left'] += 1
        else:
            judge_stats[judge]['right'] += 1
        unit = (meta['item_id'], key)
        agreement_units[unit].append(normalized)
        judge_choices[judge][unit] = normalized

    pairs = {}
    for key, stats in sorted(pair_stats.items()):
        mean = (stats['wins_a'] + 0.5 * stats['ties']) / stats['n']
        pairs[key] = {
            **stats,
            'mean_first': round(mean, 4),
            'ci95': _bootstrap(pair_scores[key], seed),
        }

    agreement_samples = [values for values in agreement_units.values() if len(values) >= 2]
    agreement_count = agreement_total = 0
    for values in agreement_samples:
        for left_index in range(len(values)):
            for right_index in range(left_index + 1, len(values)):
                agreement_total += 1
                agreement_count += values[left_index] == values[right_index]

    judge_ids = sorted(judge_choices)
    kappas = []
    for left_index, left_judge in enumerate(judge_ids):
        for right_judge in judge_ids[left_index + 1:]:
            common = sorted(set(judge_choices[left_judge]) & set(judge_choices[right_judge]))
            if not common:
                continue
            kappa = _cohen_kappa(
                [judge_choices[left_judge][unit] for unit in common],
                [judge_choices[right_judge][unit] for unit in common])
            if kappa is not None:
                kappas.append((kappa, len(common)))

    total_judge_n = sum(stats['n'] for stats in judge_stats.values())
    result = {
        'schema': 1,
        'coverage': {
            'questions': len(mapping),
            'answered': len(answers),
            'missing': len(missing),
            'extra': len(extra),
            'allow_partial': allow_partial,
        },
        'aa': {
            'n': aa_total,
            'ties': aa_ties,
            'tie_rate': round(aa_ties / aa_total, 4) if aa_total else None,
        },
        'position': {
            'regular_answers': regular,
            'left': left_choices,
            'right': right_choices,
            'left_share': round(left_choices / (left_choices + right_choices), 4)
                          if left_choices + right_choices else None,
        },
        'judges': {
            judge: {
                **stats,
                'tie_rate': round(stats['ties'] / stats['n'], 4) if stats['n'] else None,
            }
            for judge, stats in sorted(judge_stats.items())
        },
        'agreement': {
            'pairwise_agreement': round(agreement_count / agreement_total, 4)
                                  if agreement_total else None,
            'mean_cohen_kappa': round(sum(k * n for k, n in kappas) / sum(n for _, n in kappas), 4)
                                if kappas else None,
            'judge_pairs': len(kappas),
        },
        'pairs': pairs,
        'total_answers': total_judge_n,
    }
    report = [
        '# SBS Judge Report', '',
        f'- Questions: {result["coverage"]["questions"]}',
        f'- Answered: {result["coverage"]["answered"]}',
        f'- Missing: {result["coverage"]["missing"]}',
        f'- A/A tie rate: {result["aa"]["tie_rate"]} ({result["aa"]["ties"]}/{result["aa"]["n"]})',
        f'- Left share on non-ties: {result["position"]["left_share"]}',
        f'- Pairwise agreement: {result["agreement"]["pairwise_agreement"]}',
        f'- Mean Cohen kappa: {result["agreement"]["mean_cohen_kappa"]}', '',
        '## Pairs', '',
        '| Pair | n | first wins | second wins | ties | first mean | 95% CI |',
        '|---|---:|---:|---:|---:|---:|---|',
    ]
    for key, stats in pairs.items():
        report.append(
            f'| {key} | {stats["n"]} | {stats["wins_a"]} | {stats["wins_b"]} | '
            f'{stats["ties"]} | {stats["mean_first"]} | {stats["ci95"]} |')
    report.append('')
    (round_dir / 'results.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (round_dir / 'report.md').write_text('\n'.join(report), encoding='utf-8')
    return result


def brief(round_dir, judge, batch):
    script = shlex.quote(str(Path(__file__).resolve()))
    round_path = shlex.quote(str(Path(round_dir).resolve()))
    interpreter = shlex.quote(sys.executable or 'python3')
    return f'''你是一位独立的翻译评审。请只使用下面的脚本逐题作答，不要读取其他文件：
{interpreter} {script} next --round {round_path} --judge {judge} --batch {batch}

每道题只包含左右两段匿名译文。请选择一个答案：
A = 左边更好；B = 右边更好；C = 打平。
然后提交：
{interpreter} {script} answer --round {round_path} --judge {judge} --batch {batch} --question <question_id> --choice <A|B|C>

重复调用 next 直到它返回 done=true。不要猜测系统身份，不要读 private/ 目录，不要跳题或改题。'''


def build_parser():
    parser = argparse.ArgumentParser(description='SBS pairwise judge harness')
    subparsers = parser.add_subparsers(dest='command', required=True)

    prepare = subparsers.add_parser('prepare')
    prepare.add_argument('--items', type=Path, required=True)
    prepare.add_argument('--system', action='append', default=[], metavar='NAME=TSV')
    prepare.add_argument('--pair', action='append', default=[], metavar='A:B')
    prepare.add_argument('--judges', default=None)
    prepare.add_argument('--judge-count', type=int, default=8)
    prepare.add_argument('--item-limit', type=int, default=40)
    prepare.add_argument('--batch-size', type=int, default=20)
    prepare.add_argument('--seed', type=int, default=20261205)
    prepare.add_argument('--aa-rate', type=float, default=0.05)
    prepare.add_argument('--out', type=Path, required=True)
    prepare.add_argument('--force', action='store_true')

    next_parser = subparsers.add_parser('next')
    next_parser.add_argument('--round', type=Path, required=True)
    next_parser.add_argument('--judge', required=True)
    next_parser.add_argument('--batch', required=True)

    answer = subparsers.add_parser('answer')
    answer.add_argument('--round', type=Path, required=True)
    answer.add_argument('--judge', required=True)
    answer.add_argument('--batch', required=True)
    answer.add_argument('--question', required=True)
    answer.add_argument('--choice', required=True, choices=sorted(CHOICES))

    collect = subparsers.add_parser('collect')
    collect.add_argument('--round', type=Path, required=True)
    collect.add_argument('--allow-partial', action='store_true')

    brief_parser = subparsers.add_parser('brief')
    brief_parser.add_argument('--round', type=Path, required=True)
    brief_parser.add_argument('--judge', required=True)
    brief_parser.add_argument('--batch', required=True)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == 'prepare':
        systems = {}
        for entry in args.system:
            if '=' not in entry:
                raise ValueError('--system must be NAME=TSV')
            name, path = entry.split('=', 1)
            systems[_safe_name(name, 'system')] = read_system(path)
        pairs = parse_pairs(args.pair)
        for name in {name for pair in pairs for name in pair}:
            if name not in systems:
                raise ValueError(f'unknown system in pair: {name}')
        judges = parse_judges(args.judges, args.judge_count)
        manifest = prepare_round(
            read_items(args.items), systems, pairs, judges, args.out,
            item_limit=args.item_limit, batch_size=args.batch_size,
            seed=args.seed, aa_rate=args.aa_rate, force=args.force)
        print(json.dumps({'round': str(args.out), **manifest}, ensure_ascii=False, indent=2))
        return 0
    if args.command == 'next':
        print(json.dumps(next_question(args.round, args.judge, args.batch),
                         ensure_ascii=False, indent=2))
        return 0
    if args.command == 'answer':
        print(json.dumps(record_answer(args.round, args.judge, args.batch,
                                       args.question, args.choice),
                         ensure_ascii=False, indent=2))
        return 0
    if args.command == 'collect':
        result = collect_round(args.round, allow_partial=args.allow_partial)
        print(json.dumps({key: result[key] for key in ('coverage', 'aa', 'position', 'agreement')},
                         ensure_ascii=False, indent=2))
        return 0
    if args.command == 'brief':
        print(brief(args.round, args.judge, args.batch))
        return 0
    return 2


if __name__ == '__main__':
    sys.exit(main())

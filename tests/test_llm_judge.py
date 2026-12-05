import json
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools' / 'llm_judge' / 'judge.py'


def load_judge():
    spec = importlib.util.spec_from_file_location('sbs_judge', TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SBSTest(unittest.TestCase):
    def setUp(self):
        self.judge = load_judge()
        self.tmp = Path(tempfile.mkdtemp(prefix='sbs-judge-'))
        self.addCleanup(lambda: __import__('shutil').rmtree(self.tmp, True))
        self.items = [
            {'id': 'i1', 'source': 'source-one', 'context': 'ctx-one'},
            {'id': 'i2', 'source': 'source-two', 'context': 'ctx-two'},
        ]
        self.systems = {
            'sysA': {'i1': 'alpha-one', 'i2': 'alpha-two'},
            'sysB': {'i1': 'beta-one', 'i2': 'beta-two'},
        }
        self.judges = ['j1', 'j2']

    def prepare(self, name='round', **kwargs):
        out = self.tmp / name
        self.judge.prepare_round(
            self.items, self.systems, [('sysA', 'sysB')], self.judges, out,
            item_limit=2, batch_size=4, seed=11, aa_rate=kwargs.pop('aa_rate', 0.0),
            **kwargs)
        return out

    def questions(self, round_dir):
        rows = self.judge._read_jsonl(round_dir / 'questions.jsonl')
        return {row['question_id']: row for row in rows}

    def mapping(self, round_dir):
        return self.judge._read_json(round_dir / 'private' / 'mapping.json')['questions']

    def test_question_is_sbs_and_hides_systems(self):
        round_dir = self.prepare()
        questions = self.questions(round_dir)
        mapping = self.mapping(round_dir)
        self.assertEqual(4, len(questions))
        raw = (round_dir / 'questions.jsonl').read_text(encoding='utf-8')
        self.assertNotIn('sysA', raw)
        self.assertNotIn('sysB', raw)
        for qid, question in questions.items():
            self.assertEqual({'A': 'left', 'B': 'right', 'C': 'tie'}, question['options'])
            self.assertIn('left', question)
            self.assertIn('right', question)
            self.assertIn('rubric', question)
            self.assertEqual(['sysA', 'sysB'], mapping[qid]['pair'])

    def test_next_and_answer_loop(self):
        round_dir = self.prepare()
        first = self.judge.next_question(round_dir, 'j1', 'b001')
        self.assertFalse(first['done'])
        qid = first['question_id']
        accepted = self.judge.record_answer(round_dir, 'j1', 'b001', qid, 'A')
        self.assertTrue(accepted['accepted'])
        self.assertFalse(accepted['duplicate'])
        duplicate = self.judge.record_answer(round_dir, 'j1', 'b001', qid, 'A')
        self.assertTrue(duplicate['duplicate'])
        with self.assertRaises(ValueError):
            self.judge.record_answer(round_dir, 'j1', 'b001', qid, 'C')
        with self.assertRaises(ValueError):
            self.judge.record_answer(round_dir, 'j1', 'b001', qid, 'D')

    def test_collect_uses_canonical_pair_not_screen_side(self):
        round_dir = self.prepare()
        mapping = self.mapping(round_dir)
        for qid, meta in mapping.items():
            # Always prefer sysA, irrespective of whether it is left or right.
            choice = 'A' if meta['left'] == 'sysA' else 'B'
            self.judge.record_answer(round_dir, meta['judge'], meta['batch'], qid, choice)
        result = self.judge.collect_round(round_dir)
        pair = result['pairs']['sysA vs sysB']
        self.assertEqual(4, pair['n'])
        self.assertEqual(4, pair['wins_a'])
        self.assertEqual(0, pair['wins_b'])
        self.assertEqual(1.0, pair['mean_first'])
        self.assertEqual(1.0, result['agreement']['pairwise_agreement'])
        self.assertNotIn('source-one', json.dumps(result, ensure_ascii=False))
        self.assertNotIn('alpha-one', json.dumps(result, ensure_ascii=False))

    def test_aa_controls_are_excluded_and_counted(self):
        round_dir = self.prepare(name='aa', aa_rate=1.0)
        mapping = self.mapping(round_dir)
        for qid, meta in mapping.items():
            choice = 'C' if meta['aa'] else ('A' if meta['left'] == 'sysA' else 'B')
            self.judge.record_answer(round_dir, meta['judge'], meta['batch'], qid, choice)
        result = self.judge.collect_round(round_dir)
        self.assertEqual(1.0, result['aa']['tie_rate'])
        self.assertEqual(4, result['pairs']['sysA vs sysB']['n'])
        self.assertEqual(4, result['aa']['n'])

    def test_partial_round_requires_opt_in(self):
        round_dir = self.prepare(name='partial')
        mapping = self.mapping(round_dir)
        first = next(iter(mapping))
        meta = mapping[first]
        self.judge.record_answer(round_dir, meta['judge'], meta['batch'], first, 'C')
        with self.assertRaises(RuntimeError):
            self.judge.collect_round(round_dir)
        result = self.judge.collect_round(round_dir, allow_partial=True)
        self.assertEqual(3, result['coverage']['missing'])

    def test_batches_interleave_items(self):
        items = self.items + [{'id': 'i3', 'source': 'source-three', 'context': ''}]
        systems = {
            'sysA': {'i1': 'a1', 'i2': 'a2', 'i3': 'a3'},
            'sysB': {'i1': 'b1', 'i2': 'b2', 'i3': 'b3'},
            'sysC': {'i1': 'c1', 'i2': 'c2', 'i3': 'c3'},
        }
        out = self.tmp / 'interleave'
        self.judge.prepare_round(
            items, systems, [('sysA', 'sysB'), ('sysA', 'sysC')], ['j1'], out,
            item_limit=3, batch_size=6, seed=3, aa_rate=0)
        mapping = self.mapping(out)
        batch = self.judge._read_json(out / 'batches' / 'j1' / 'b001.json')
        item_ids = [mapping[qid]['item_id'] for qid in batch['questions']]
        self.assertEqual(6, len(item_ids))
        for left, right in zip(item_ids, item_ids[1:]):
            self.assertNotEqual(left, right)

    def test_brief_is_minimal_and_has_three_options(self):
        round_dir = self.prepare(name='brief')
        text = self.judge.brief(round_dir, 'j1', 'b001')
        self.assertIn('A = 左边更好', text)
        self.assertIn('B = 右边更好', text)
        self.assertIn('C = 打平', text)
        self.assertNotIn('sysA', text)
        self.assertNotIn('sysB', text)


if __name__ == '__main__':
    unittest.main()

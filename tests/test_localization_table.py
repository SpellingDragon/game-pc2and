"""Standard localization table: TSV interchange, keyed extraction and write-back.

Adapters turn engine assets into one table; provided sources fill target cells
by source (workbook) or by key (standard table); the table is written back by
key with a source check.
"""
import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import localization_adapters  # noqa: E402
import localization_table  # noqa: E402
import qlie_localization  # noqa: E402
from tests import fixtures_rpgm  # noqa: E402
from tests.test_studio_options_symptom import (  # noqa: E402
    make_qlie_game, pc2android, write_xlsx,
)

DUPLICATE = '同じ'


def write_duplicate_game(root):
    game = fixtures_rpgm.write_assets(root)
    map_document = {'events': [{'pages': [{'list': [
        {'code': 101, 'indent': 0, 'parameters': ['', 0, 0, 2]},
        {'code': 401, 'indent': 0, 'parameters': [DUPLICATE]},
        {'code': 401, 'indent': 0, 'parameters': [DUPLICATE]},
    ]}]}]}
    (game / 'data' / 'Map001.json').write_text(
        json.dumps(map_document, ensure_ascii=False), encoding='utf-8')
    return game


def map_texts(game):
    document = json.loads((Path(game) / 'data' / 'Map001.json').read_text(encoding='utf-8'))
    return [command['parameters'][0]
            for command in document['events'][0]['pages'][0]['list']
            if command['code'] == 401]


class TestTableInterchange(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-table-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_tsv_round_trip_escapes_control_characters(self):
        table = localization_table.LocalizationTable(engine='rpgm', entries=[
            localization_table.TableEntry('rpgm:a#0', 'tab\there', 'line\nbreak', 'ctx\\x',
                                          (('甲', 'A'),)),
        ])
        path = localization_table.write_table(self.tmp / 't.tsv', table)
        raw = path.read_text(encoding='utf-8')
        self.assertEqual(2, len(raw.splitlines()))
        restored = localization_table.read_table(path)
        entry = restored.entries[0]
        self.assertEqual(('tab\there', 'line\nbreak', 'ctx\\x', (('甲', 'A'),)),
                         (entry.source, entry.target, entry.context, entry.terms))

    def test_find_table_skips_blank_templates_and_ranks_filled(self):
        game = self.tmp / 'game'
        game.mkdir()
        blank = localization_table.LocalizationTable(entries=[
            localization_table.TableEntry('rpgm:a#0', '甲', '')])
        shallow = localization_table.LocalizationTable(entries=[
            localization_table.TableEntry('rpgm:a#0', '甲', 'A')])
        deep_dir = game / 'patch'
        deep_dir.mkdir()
        deep = localization_table.LocalizationTable(entries=[
            localization_table.TableEntry('rpgm:a#0', '甲', 'A'),
            localization_table.TableEntry('rpgm:a#1', '乙', 'B')])
        localization_table.write_table(game / '模板.tsv', blank)
        localization_table.write_table(game / '浅.tsv', shallow)
        localization_table.write_table(deep_dir / '深.tsv', deep)
        path, table = localization_table.find_table(game)
        self.assertEqual(deep_dir / '深.tsv', path)
        self.assertEqual(2, table.filled_count())

    def test_qlie_extraction_keys_reference_script_lines(self):
        game = self.tmp / 'qlie'
        game.mkdir()
        make_qlie_game(game)
        units = qlie_localization.extract_units(game)
        self.assertEqual(['qlie:scenario\\sample.s#0', 'qlie:scenario\\sample.s#1',
                          'qlie:scenario\\sample.s#2'], [key for key, _ in units])


class TestTableDrivenPipeline(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-table-run-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = write_duplicate_game(self.tmp / 'game')
        self.module = pc2android()

    def extract_table(self):
        adapter = localization_adapters.adapter_for('rmmv')
        return adapter.extract(self.game)

    def test_keys_distinguish_duplicate_sources(self):
        table = self.extract_table()
        keys = [entry.key for entry in table.entries if entry.source == DUPLICATE]
        self.assertEqual(2, len(keys))
        self.assertEqual(2, len(set(keys)))

    def test_plan_fills_by_source_then_standard_table_overrides_by_key(self):
        table = self.extract_table()
        keys = [entry.key for entry in table.entries if entry.source == DUPLICATE]
        provided = localization_table.LocalizationTable(entries=[
            localization_table.TableEntry(keys[0], DUPLICATE, '甲')])
        localization_table.write_table(self.game / '对照.tsv', provided)
        write_xlsx(self.game / '文本对照.xlsx', [(DUPLICATE, '同')])
        plan = self.module.plan_localization(
            self.game, argparse.Namespace(engine='auto', localization_source='auto'))
        self.assertEqual('workbook', plan['route'])
        targets = {entry.key: entry.target for entry in plan['table'].entries
                   if entry.source == DUPLICATE}
        self.assertEqual('甲', targets[keys[0]])
        self.assertEqual('同', targets[keys[1]])

    def test_keyed_apply_writes_per_row_targets_and_rejects_drift(self):
        table = self.extract_table()
        keys = [entry.key for entry in table.entries if entry.source == DUPLICATE]
        table.entries = [entry for entry in table.entries if entry.key in keys]
        table.entries[0].target = '甲'
        table.entries[1].target = '乙'
        staged = shutil.copytree(self.game, self.tmp / 'staged')
        adapter = localization_adapters.adapter_for('rmmv')
        report = adapter.apply(staged, table)
        self.assertEqual(2, report['matched'])
        self.assertEqual(['甲', '乙'], map_texts(staged))
        # A changed game line is never overwritten: the table's source check
        # rejects the drifted unit instead of guessing.
        drifted = shutil.copytree(self.game, self.tmp / 'drifted')
        document = json.loads((drifted / 'data' / 'Map001.json').read_text(encoding='utf-8'))
        document['events'][0]['pages'][0]['list'][1]['parameters'][0] = '別の文'
        (drifted / 'data' / 'Map001.json').write_text(
            json.dumps(document, ensure_ascii=False), encoding='utf-8')
        report = adapter.apply(drifted, table)
        self.assertEqual(['別の文', '乙'], map_texts(drifted))
        self.assertTrue(any('source drift' in item for item in report['remediations']))

    def test_export_table_writes_a_blank_standard_table(self):
        target = self.tmp / 'export.tsv'
        args = self.module.parse_args([
            '--source', str(self.game), '--name', 'x', '--application-id', 'com.example.x',
            '--export-table', str(target)])
        with contextlib.redirect_stdout(io.StringIO()):
            self.module.run_pipeline(args)
        table = localization_table.read_table(target)
        self.assertTrue(table.entries)
        self.assertEqual(0, table.filled_count())
        self.assertTrue(all(entry.key.startswith('rpgm:') for entry in table.entries))

    def test_export_table_rejects_the_game_tree_and_unknown_engines(self):
        args = self.module.parse_args([
            '--source', str(self.game), '--name', 'x', '--application-id', 'com.example.x',
            '--export-table', str(self.game / 'export.tsv')])
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(self.module.LocalizationEngineError):
                self.module.run_pipeline(args)
        self.assertFalse((self.game / 'export.tsv').exists())
        nwjs = self.tmp / 'nwjs'
        nwjs.mkdir()
        (nwjs / 'package.json').write_text('{}', encoding='utf-8')
        (nwjs / 'index.html').write_text('<html></html>', encoding='utf-8')
        args = self.module.parse_args([
            '--source', str(nwjs), '--name', 'x', '--application-id', 'com.example.x',
            '--export-table', str(self.tmp / 'nwjs.tsv')])
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(self.module.LocalizationEngineError):
                self.module.run_pipeline(args)

    def test_webview_run_uses_the_provided_table_end_to_end(self):
        table = self.extract_table()
        keys = [entry.key for entry in table.entries if entry.source == DUPLICATE]
        provided = localization_table.LocalizationTable(entries=[
            localization_table.TableEntry(keys[0], DUPLICATE, '甲'),
            localization_table.TableEntry(keys[1], DUPLICATE, '乙')])
        localization_table.write_table(self.game / '对照.tsv', provided)
        staged = shutil.copytree(self.game, self.tmp / 'staged')
        out = self.tmp / 'out'
        args = argparse.Namespace(
            source=self.game, engine='auto', localization_source='auto',
            target_language='zh-Hans', hymt3_settings={}, out=out, name='冷启动')
        with contextlib.redirect_stdout(io.StringIO()):
            report = self.module.localize_webview_assets(staged, args)
        self.assertEqual('workbook', report['route'])
        self.assertEqual(['甲', '乙'], map_texts(staged))
        dumped = localization_table.read_table(out / '冷启动.table.tsv')
        self.assertEqual({'甲', '乙'}, {entry.target for entry in dumped.entries
                                        if entry.source == DUPLICATE})


if __name__ == '__main__':
    unittest.main()

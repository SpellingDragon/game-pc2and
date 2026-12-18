"""Engine adapters: the engine-neutral translation core and its ingestion seam.

The planner must not know which engine a game uses beyond asking the adapter
for standard rows; a QLIE game without a workbook gets its text from the
scripts and translates through the same local-model entry as RPG Maker.
The CrySirror text engines (Aoi/Pasture/SRPG Studio/Artemis/Bishop) expose a
read-only extraction module and the shared override-artifact writer; an
unknown ``--localization-engine`` value stays unsupported.
"""
import argparse
import contextlib
import hashlib
import io
import shutil
import sys
import tempfile
import types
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
from tests.test_studio_options_symptom import pc2android, script_bytes  # noqa: E402

SCRIPT_NAME = 'scenario\\sample.s'
LINES = ['日本語', 'ABC_123', '^select,手を出す,出さない', '@@label', '   ', 'そのまま', '^command', '\\ans,"x"']
TRANSLATABLE = ['日本語', '手を出す,出さない', 'そのまま']

TEXT_ENGINES = ('aoi', 'pasture', 'srpgstudio', 'artemis', 'bishop')
ENGINE_MODULES = {
    'aoi': 'aoi_localization',
    'pasture': 'pasture_localization',
    'srpgstudio': 'srpgstudio_localization',
    'artemis': 'artemis_localization',
    'bishop': 'bishop_localization',
}
ENGINE_CONTAINERS = {
    'aoi': {'AGS.dll': b'MZ\x90\x00', 'pro00.vfs': b'VF\x00\x01\x00'},
    'pasture': {
        'game.exe': b'MZ\x90\x00',
        'system/system.dat': b'Prison\x00',
        'pic/title.tad': b'\x00\x00\x01\x00',
    },
    'srpgstudio': {'data.dts': b'SDTS\x01\x00\x00\x00', 'runtime.rts': b'RTS\x00'},
    'artemis': {
        'root.pfs': b'pf8\x00\x00\x00\x00',
        'root.pfs.000': b'pf8\x00\x00\x00\x00',
        'root.pfs.001': b'pf8\x00\x00\x00\x00',
        'root.pfs.002': b'pf8\x00\x00\x00\x00',
    },
    'bishop': {
        'bsxx.ini': b'[Script]\x00',
        'data/ch01.bsa': b'BSA\x00',
        'data/bsxx.dat': b'BSXScript 3.3\x00',
    },
}


def hash_tree(root):
    digest = hashlib.sha256()
    for path in sorted(p for p in Path(root).rglob('*') if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode('utf-8'))
        digest.update(path.read_bytes())
    return digest.hexdigest()


class TestQlieExtraction(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-adapters-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_game(self, lines=None):
        game = self.tmp / 'game'
        (game / 'GameData').mkdir(parents=True)
        data = script_bytes(lines or LINES)
        (game / 'GameData' / 'data1.pack').write_bytes(
            qlie_localization.build_override_pack(sorted({SCRIPT_NAME: data}.items())))
        return game

    def test_extract_texts_keeps_text_and_skips_commands_labels_and_ascii(self):
        game = self.make_game()
        texts = qlie_localization.extract_texts(game)
        self.assertEqual(TRANSLATABLE, texts[SCRIPT_NAME])

    def test_plan_extracts_qlie_rows_without_a_workbook(self):
        game = self.make_game()
        module = pc2android()
        args = argparse.Namespace(engine='auto', localization_source='hymt3')
        plan = module.plan_localization(game, args)
        self.assertEqual('hymt3', plan['route'])
        self.assertIsNone(plan['workbook'])
        self.assertEqual(TRANSLATABLE, plan['rows'])

    def test_stage_translates_qlie_without_a_workbook(self):
        game = self.make_game()
        before = hash_tree(game)
        module = pc2android()
        out = self.tmp / 'out'
        out.mkdir()
        args = argparse.Namespace(engine='auto', localization_source='hymt3', out=str(out))
        seen = {}

        def fake_run(source, rows, args, **kwargs):
            seen['rows'] = list(rows)
            return {
                'translations': {'日本語': '中文', '手を出す,出さない': '伸手，不伸手',
                                 'そのまま': '保持'},
                'cache': None, 'workers': 1, 'target_language': 'zh-Hans',
                'model': None, 'report': {'entries': len(rows)},
            }

        staged = self.tmp / 'staged'
        with mock.patch.object(module, 'run_hymt3_translation', side_effect=fake_run), \
                contextlib.redirect_stdout(io.StringIO()):
            result = module.stage_crysirror_game(game, staged, args)
        self.assertEqual(TRANSLATABLE, seen['rows'])
        localization = result['localization']
        self.assertEqual(3, localization['matched_sources'])
        self.assertEqual(1, localization['changed_scripts'])
        self.assertTrue((staged / localization['pack']).is_file())
        self.assertEqual(before, hash_tree(game))

    def test_adapter_registry_derives_capabilities(self):
        module = pc2android()
        adapters = module.localization_adapters
        self.assertEqual(('rpgm', True),
                         (adapters.adapter_for('rmmv').name, adapters.adapter_for('rmmv').can_extract))
        self.assertEqual(('qlie', True),
                         (adapters.adapter_for('crysirror', qlie=True).name,
                          adapters.adapter_for('crysirror', qlie=True).can_extract))
        krkr = adapters.adapter_for('crysirror', localization_engine='krkr')
        self.assertEqual(('krkr', True), (krkr.name, krkr.can_extract))
        pack = adapters.adapter_for('crysirror', localization_engine='reallive')
        self.assertEqual(('reallive', True), (pack.name, pack.can_extract))
        self.assertIsNone(adapters.adapter_for('nwjs'))
        self.assertEqual('qlie', module.ensure_hymt3_engine_supported('crysirror', qlie=True))
        with self.assertRaises(module.LocalizationEngineError):
            module.ensure_hymt3_engine_supported('crysirror', qlie=False)


class TestCrysirrorTextAdapters(unittest.TestCase):
    """09.1：五引擎注册契约——只读抽取面 + 覆盖产物生成，未知引擎不冒充。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-text-adapters-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_root(self, engine):
        root = self.tmp / f'{engine}-game'
        for relative, payload in ENGINE_CONTAINERS[engine].items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        return root

    def test_five_localization_adapters_expose_extract_and_override_apply(self):
        for engine in TEXT_ENGINES:
            adapter = localization_adapters.adapter_for(
                'crysirror', localization_engine=engine)
            self.assertIsNotNone(adapter, engine)
            self.assertEqual(engine, adapter.name)
            self.assertTrue(adapter.can_extract)
            root = self.make_root(engine)
            build = adapter.fingerprint(root)
            self.assertRegex(build, rf'^{engine}:[0-9a-f]{{64}}$')
            module = types.ModuleType(ENGINE_MODULES[engine])
            module.extract_units = (
                lambda game_root, engine=engine: [(f'{engine}:unit#1', 'こんにちは')])
            with mock.patch.dict(sys.modules, {ENGINE_MODULES[engine]: module}):
                table = adapter.extract(root)
            self.assertEqual(engine, table.engine)
            self.assertEqual(build, table.build)
            self.assertEqual([(f'{engine}:unit#1', 'こんにちは')],
                             [(entry.key, entry.source) for entry in table.entries])
            table.entries[0].target = '你好'
            with mock.patch.object(
                    localization_table, 'write_override_artifact',
                    wraps=localization_table.write_override_artifact) as writer:
                report = adapter.apply(root, table)
            writer.assert_called_once()
            self.assertEqual(engine, writer.call_args.kwargs.get('engine'))
            self.assertIs(adapter.fingerprint, writer.call_args.kwargs.get('recompute'))
            self.assertEqual(build, report['build'])
            self.assertEqual(1, report['rows'])
            self.assertEqual(1, report['matched_sources'])
            artifact = root / localization_table.OVERRIDE_NAME
            self.assertEqual(build, localization_table.read_override_artifact(artifact).build)

    def test_unknown_localization_engine_stays_unsupported(self):
        for unknown in ('unity', 'srpg', 'aoi2', 'crysis', ''):
            self.assertIsNone(
                localization_adapters.adapter_for(
                    'crysirror', localization_engine=unknown), unknown)
        # 五引擎名只在 crysirror 容器下成立，不冒充独立引擎。
        self.assertIsNone(
            localization_adapters.adapter_for('aoi', localization_engine='aoi'))
        self.assertIsNone(localization_adapters.adapter_for('nwjs'))
        # 既有 pack 分支与本地化引擎名不受影响。
        self.assertEqual(
            'krkr',
            localization_adapters.adapter_for(
                'crysirror', localization_engine='krkr').name)

    def test_localization_engine_accepts_the_five_crysirror_adapters(self):
        module = pc2android()
        for engine in TEXT_ENGINES:
            root = self.make_root(engine)
            extractor = types.ModuleType(ENGINE_MODULES[engine])
            extractor.extract_units = (
                lambda game_root, engine=engine: [(f'{engine}:unit#1', 'こんにちは')])
            with mock.patch.dict(sys.modules, {ENGINE_MODULES[engine]: extractor}):
                # CLI accepts the name and the plan picks that adapter's extract.
                args = module.parse_args([
                    '--source', str(root), '--engine', 'crysirror',
                    '--localization-engine', engine,
                    '--localization-source', 'hymt3', '--dry-run'])
                self.assertEqual(engine, args.localization_engine, engine)
                plan = module.plan_localization(root, args)
                self.assertEqual(engine, plan['adapter'].name, engine)
                self.assertEqual('hymt3', plan['route'], engine)
                self.assertEqual([f'{engine}:unit#1'],
                                 [entry.key for entry in plan['table'].entries], engine)
                # The dry-run gate reports the same plan without the model chain.
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertTrue(module.gate_dry_run_localization(args, plan), engine)
                self.assertIn('将翻译 1 条', output.getvalue(), engine)
                # --export-table reads the game and writes outside the game root.
                exported = self.tmp / f'{engine}.tsv'
                export_args = module.parse_args([
                    '--source', str(root), '--engine', 'crysirror',
                    '--localization-engine', engine, '--export-table', str(exported)])
                with contextlib.redirect_stdout(io.StringIO()):
                    module.run_pipeline(export_args)
                table = localization_table.read_table(exported)
                self.assertEqual([f'{engine}:unit#1'],
                                 [entry.key for entry in table.entries], engine)
                # A target inside the game tree would be discovered as a table.
                with contextlib.redirect_stdout(io.StringIO()):
                    inside = module.parse_args([
                        '--source', str(root), '--engine', 'crysirror',
                        '--localization-engine', engine,
                        '--export-table', str(root / 'exported.tsv')])
                    with self.assertRaises(module.LocalizationEngineError, msg=engine):
                        module.run_pipeline(inside)
            # The studio payload names the engine and offers the translation option.
            payload = module.studio_inspect(str(root))
            self.assertEqual(engine, payload['localization_engine'], engine)
            self.assertTrue(module.studio_options.translation_capable(
                {'engine': payload['engine'],
                 'localization_engine': payload['localization_engine']}), engine)
            self.assertIn('localization', [option['id'] for option in payload['options']], engine)

    def test_localization_engine_rejects_unknown_adapter_name(self):
        module = pc2android()
        root = self.make_root('aoi')
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            module.parse_args([
                '--source', str(root), '--engine', 'crysirror',
                '--localization-engine', 'unity'])
        args = argparse.Namespace(engine='crysirror', localization_source='none',
                                  localization_engine='unity')
        plan = module.plan_localization(root, args)
        self.assertIsNone(plan['adapter'])
        self.assertEqual('none', plan['route'])
        with self.assertRaises(module.LocalizationEngineError):
            module.ensure_hymt3_engine_supported(
                'crysirror', localization_engine='unity')
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            module.parse_args([
                '--source', str(root), '--engine', 'crysirror',
                '--localization-engine', 'unity',
                '--localization-source', 'hymt3'])
        nwjs_args = module.parse_args([
            '--source', str(root), '--engine', 'nwjs',
            '--localization-source', 'hymt3', '--dry-run'])
        with self.assertRaises(module.LocalizationEngineError):
            module.plan_localization(root, nwjs_args)
        accepted = module.parse_args([
            '--source', str(root), '--engine', 'crysirror',
            '--localization-engine', 'reallive',
            '--localization-source', 'hymt3', '--dry-run'])
        self.assertEqual(('reallive', 'hymt3'),
                         (accepted.localization_engine, accepted.localization_source))

    def test_artemis_fingerprint_discovers_dynamic_pfs_volumes(self):
        adapter = localization_adapters.adapter_for(
            'crysirror', localization_engine='artemis')
        self.assertIsNotNone(adapter)
        digests = {}
        volume_sets = {
            1: ('root.pfs',),
            2: ('root.pfs', 'root.pfs.000'),
            5: ('root.pfs', 'root.pfs.000', 'root.pfs.001',
                'root.pfs.002', 'root.pfs.003'),
        }
        for count, names in volume_sets.items():
            root = self.tmp / f'artemis-{count}'
            root.mkdir()
            for index, name in enumerate(names):
                (root / name).write_bytes(f'pf8\x00vol-{index}'.encode('ascii'))
            before = hash_tree(root)
            first = adapter.fingerprint(root)
            second = localization_adapters._artemis_fingerprint(root)
            self.assertRegex(first, r'^artemis:[0-9a-f]{64}$')
            self.assertEqual(first, second)
            self.assertEqual(before, hash_tree(root))
            (root / 'root.pfs.bak').write_bytes(b'ignored-backup')
            (root / 'root.pfs.patch').write_bytes(b'ignored-non-numeric')
            (root / 'root.pfs.999').mkdir()
            self.assertEqual(first, adapter.fingerprint(root))
            digests[count] = first
        self.assertEqual(3, len(set(digests.values())))
        root_five = self.tmp / 'artemis-5'
        (root_five / 'root.pfs.003').write_bytes(b'pf8\x00mutated-vol-3')
        self.assertNotEqual(digests[5], adapter.fingerprint(root_five))
        numeric_root = self.tmp / 'artemis-numeric-order'
        numeric_root.mkdir()
        (numeric_root / 'root.pfs').write_bytes(b'pf8\x00base')
        (numeric_root / 'root.pfs.10').write_bytes(b'pf8\x00ten')
        (numeric_root / 'root.pfs.2').write_bytes(b'pf8\x00two')
        expected = localization_adapters._containers_digest(
            'artemis', numeric_root, ('root.pfs', 'root.pfs.2', 'root.pfs.10'))
        self.assertEqual(expected, adapter.fingerprint(numeric_root))

    def test_artemis_fingerprint_rejects_missing_pfs(self):
        adapter = localization_adapters.adapter_for(
            'crysirror', localization_engine='artemis')
        empty = self.tmp / 'artemis-empty'
        empty.mkdir()
        with self.assertRaisesRegex(RuntimeError, r'root\.pfs'):
            adapter.fingerprint(empty)
        patch_only = self.tmp / 'artemis-patch-only'
        patch_only.mkdir()
        (patch_only / 'root.pfs.000').write_bytes(b'pf8\x00\x00\x00\x00')
        with self.assertRaisesRegex(RuntimeError, r'root\.pfs'):
            localization_adapters._artemis_fingerprint(patch_only)
        missing = self.tmp / 'artemis-missing-dir'
        with self.assertRaisesRegex(RuntimeError, r'root\.pfs'):
            adapter.fingerprint(missing)

    def test_explicit_krkr_adapter_retains_extract(self):
        explicit = localization_adapters.adapter_for(
            'crysirror', localization_engine='krkr')
        self.assertIsNotNone(explicit)
        self.assertEqual('krkr', explicit.name)
        self.assertTrue(explicit.can_extract)
        self.assertIs(localization_adapters._krkr_extract, explicit.extract)
        self.assertIs(localization_adapters._KRKR, explicit)
        self.assertIs(
            localization_adapters._KRKR,
            localization_adapters._ADAPTERS_BY_NAME['krkr'])
        detected = localization_adapters.adapter_for('crysirror', krkr=True)
        self.assertIs(explicit, detected)
        for pack_engine in ('reallive', 'malie', 'siglus'):
            pack = localization_adapters.adapter_for(
                'crysirror', localization_engine=pack_engine)
            self.assertIsNotNone(pack, pack_engine)
            self.assertEqual(pack_engine, pack.name)
            self.assertTrue(pack.can_extract, pack_engine)

    def test_stage_crysirror_game_writes_the_five_override_artifacts(self):
        module = pc2android()
        for engine in TEXT_ENGINES:
            root = self.make_root(engine)
            before = hash_tree(root)
            extractor = types.ModuleType(ENGINE_MODULES[engine])
            extractor.extract_units = (
                lambda game_root, engine=engine: [(f'{engine}:unit#1', 'こんにちは')])
            (self.tmp / 'out').mkdir(exist_ok=True)
            args = argparse.Namespace(
                engine='crysirror', localization_source='hymt3',
                localization_engine=engine, out=str(self.tmp / 'out'), name='game')

            def fake_run(source, rows, args, **kwargs):
                return {'translations': {'こんにちは': '你好'}, 'cache': None,
                        'workers': 1, 'target_language': 'zh-Hans', 'model': None,
                        'report': {'entries': len(rows)}}

            staged = self.tmp / f'{engine}-staged'
            with mock.patch.dict(sys.modules, {ENGINE_MODULES[engine]: extractor}), \
                    mock.patch.object(module, 'run_hymt3_translation', side_effect=fake_run), \
                    contextlib.redirect_stdout(io.StringIO()):
                result = module.stage_crysirror_game(root, staged, args)
            self.assertEqual(1, result['translations'], engine)
            artifact = staged / localization_table.OVERRIDE_NAME
            table = localization_table.read_override_artifact(artifact)
            self.assertEqual([f'{engine}:unit#1'],
                             [entry.key for entry in table.entries], engine)
            self.assertRegex(table.build, rf'^{engine}:[0-9a-f]{{64}}$', engine)
            self.assertEqual(before, hash_tree(root), engine)


if __name__ == '__main__':
    unittest.main()

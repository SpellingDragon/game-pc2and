"""09.2b：运行时覆盖产物 ``pc2android-l10n.tsv``（标准表同列 + ``build``）。

正锚：override_artifact_roundtrips_and_preserves_archives /
override_language_gate_clears_kana_targets；
负锚：override_artifact_rejects_stale_fingerprint /
override_language_gate_all_rejected_fails_by_name。

覆盖产物是 staged 游戏根下的散文件 TSV（非 JSON），写前后原始树哈希不变；
语言门清空假名残留并记修复；漂移守卫按 ``build`` 指纹重算，不一致即具名
失败且不落产物；同名陈旧产物、异引擎 key 前缀、同 source 双 target 同样
具名失败。夹具全部手工合成，不触碰游戏数据。
"""
import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import localization_adapters  # noqa: E402
import localization_table  # noqa: E402

ARTIFACT = localization_table.OVERRIDE_NAME
CONTAINERS = {
    'aoi': {'pro00.vfs': b'VF\x00\x01\x00'},
    'pasture': {'game.exe': b'MZ\x90\x00'},
    'srpgstudio': {'data.dts': b'SDTS\x01\x00\x00\x00'},
    'artemis': {
        'root.pfs': b'pf8\x00\x00\x00\x00',
        'root.pfs.000': b'pf8\x00\x00\x00\x00',
        'root.pfs.001': b'pf8\x00\x00\x00\x00',
        'root.pfs.002': b'pf8\x00\x00\x00\x00',
    },
    'bishop': {'data/bsxx.dat': b'BSXScript 3.3\x00'},
}


def make_game(tmp, engine):
    root = Path(tmp) / f'{engine}-game'
    for relative, payload in CONTAINERS[engine].items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    (root / 'data').mkdir(parents=True, exist_ok=True)
    (root / 'data' / 'unrelated.bin').write_bytes(b'keep me')
    return root


def hash_tree(root, skip=()):
    skipped = {Path(entry) for entry in skip}
    digest = hashlib.sha256()
    for path in sorted(p for p in Path(root).rglob('*') if p.is_file()):
        if path in skipped:
            continue
        digest.update(path.relative_to(root).as_posix().encode('utf-8'))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def adapter_for(engine):
    adapter = localization_adapters.adapter_for(
        'crysirror', localization_engine=engine)
    if adapter is None:
        raise AssertionError(f'no text adapter registered for {engine}')
    return adapter


def make_table(engine, build, rows):
    entries = []
    for row in rows:
        key, source, target = row[:3]
        context = row[3] if len(row) > 3 else ''
        terms = row[4] if len(row) > 4 else ()
        entries.append(localization_table.TableEntry(
            key, source, target=target, context=context, terms=terms))
    return localization_table.LocalizationTable(
        engine=engine, entries=entries, build=build)


class TestOverrideArtifact(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-l10n-override-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        localization_table.REMEDIATION.clear()
        self.addCleanup(localization_table.REMEDIATION.clear)

    def test_override_artifact_roundtrips_and_preserves_archives(self):
        root = make_game(self.tmp, 'aoi')
        adapter = adapter_for('aoi')
        before = hash_tree(root)
        build = adapter.fingerprint(root)
        table = make_table('aoi', build, [
            ('aoi:pro00.txt#1', 'こんにちは', '你好\t世界', 'op=0x30 @0x12',
             (('勇者', '勇士'),)),
            ('aoi:pro00.txt#2', 'さようなら', '再见\\end\n换行', 'op=0x33 @0x40'),
        ])
        report = adapter.apply(root, table)
        artifact = root / ARTIFACT
        self.assertTrue(artifact.is_file())
        self.assertEqual(before, hash_tree(root, skip=(artifact,)))
        self.assertEqual(build, report['build'])
        self.assertEqual(2, report['rows'])
        self.assertEqual(2, report['matched_sources'])
        self.assertEqual(0, report['language_gate']['rejected'])
        header = artifact.read_text(encoding='utf-8').splitlines()[0]
        self.assertEqual('key\tsource\ttarget\tcontext\tterms\tbuild', header)
        loaded = localization_table.read_override_artifact(artifact)
        self.assertEqual('aoi', loaded.engine)
        self.assertEqual(build, loaded.build)
        self.assertEqual(
            [('aoi:pro00.txt#1', 'こんにちは', '你好\t世界', 'op=0x30 @0x12',
              (('勇者', '勇士'),)),
             ('aoi:pro00.txt#2', 'さようなら', '再见\\end\n换行', 'op=0x33 @0x40', ())],
            [(entry.key, entry.source, entry.target, entry.context, entry.terms)
             for entry in loaded.entries])

    def test_override_language_gate_clears_kana_targets(self):
        root = make_game(self.tmp, 'bishop')
        adapter = adapter_for('bishop')
        build = adapter.fingerprint(root)
        table = make_table('bishop', build, [
            ('bishop:bsxx.dat#msg:1', 'はい', 'はい'),
            ('bishop:bsxx.dat#msg:2', 'いいえ', '好的'),
            ('bishop:bsxx.dat#msg:3', 'おはよう', '早上好ね'),
        ])
        report = adapter.apply(root, table)
        self.assertEqual(2, report['language_gate']['rejected'])
        self.assertEqual('', table.entries[0].target)
        self.assertEqual('', table.entries[2].target)
        self.assertEqual(1, report['rows'])
        loaded = localization_table.read_override_artifact(root / ARTIFACT)
        self.assertEqual([('bishop:bsxx.dat#msg:2', 'いいえ', '好的')],
                         [(entry.key, entry.source, entry.target)
                          for entry in loaded.entries])
        self.assertTrue(any(
            'language gate' in message and '2' in message
            for message in localization_table.REMEDIATION))

    def test_override_artifact_rejects_stale_fingerprint(self):
        root = make_game(self.tmp, 'srpgstudio')
        adapter = adapter_for('srpgstudio')
        build = adapter.fingerprint(root)
        # 表在抽取期生成，其后 staged 树的 data.dts 已不是同一份构建。
        (root / 'data.dts').write_bytes(b'SDTS\x02\x00\x00\x00')
        table = make_table('srpgstudio', build, [
            ('srpgstudio:data.dts#js:1@0', 'こんにちは', '你好'),
        ])
        with self.assertRaisesRegex(RuntimeError, 'fingerprint drift'):
            adapter.apply(root, table)
        self.assertFalse((root / ARTIFACT).exists())

    def test_override_language_gate_all_rejected_fails_by_name(self):
        root = make_game(self.tmp, 'pasture')
        adapter = adapter_for('pasture')
        build = adapter.fingerprint(root)
        table = make_table('pasture', build, [
            ('pasture:abc123#seg:1000', 'そうか', 'そうか'),
            ('pasture:abc123#seg:1010', 'はい', 'はいね'),
        ])
        with self.assertRaisesRegex(RuntimeError, 'language gate'):
            adapter.apply(root, table)
        self.assertFalse((root / ARTIFACT).exists())
        self.assertTrue(any(
            'language gate' in message for message in localization_table.REMEDIATION))

    def test_override_artifact_rejects_stale_same_name_artifact(self):
        root = make_game(self.tmp, 'artemis')
        stale = root / ARTIFACT
        stale.write_text('stale artifact\n', encoding='utf-8')
        adapter = adapter_for('artemis')
        table = make_table('artemis', adapter.fingerprint(root), [
            ('artemis:root.pfs/system\\init.lua#1', 'こんにちは', '你好'),
        ])
        with self.assertRaisesRegex(RuntimeError, 'stale override artifact'):
            adapter.apply(root, table)
        self.assertEqual('stale artifact\n', stale.read_text(encoding='utf-8'))

    def test_override_artifact_requires_the_extraction_fingerprint(self):
        root = make_game(self.tmp, 'bishop')
        adapter = adapter_for('bishop')
        table = make_table('bishop', '', [
            ('bishop:bsxx.dat#msg:1', 'こんにちは', '你好'),
        ])
        with self.assertRaisesRegex(RuntimeError, 'extraction fingerprint'):
            adapter.apply(root, table)
        self.assertFalse((root / ARTIFACT).exists())

    def test_override_artifact_rejects_conflicting_source_targets(self):
        root = make_game(self.tmp, 'bishop')
        adapter = adapter_for('bishop')
        table = make_table('bishop', adapter.fingerprint(root), [
            ('bishop:bsxx.dat#msg:1', 'こんにちは', '你好'),
            ('bishop:bsxx.dat#msg:2', 'こんにちは', '您好'),
        ])
        with self.assertRaisesRegex(RuntimeError, 'two different targets'):
            adapter.apply(root, table)
        self.assertFalse((root / ARTIFACT).exists())

    def test_override_artifact_rejects_foreign_key_prefix(self):
        root = make_game(self.tmp, 'bishop')
        adapter = adapter_for('bishop')
        table = make_table('bishop', adapter.fingerprint(root), [
            ('aoi:pro00.txt#1', 'こんにちは', '你好'),
        ])
        with self.assertRaisesRegex(RuntimeError, 'does not carry the bishop: prefix'):
            adapter.apply(root, table)
        self.assertFalse((root / ARTIFACT).exists())

    def test_override_artifact_skips_untranslated_rows(self):
        root = make_game(self.tmp, 'aoi')
        adapter = adapter_for('aoi')
        table = make_table('aoi', adapter.fingerprint(root), [
            ('aoi:pro00.txt#1', 'こんにちは', '你好'),
            ('aoi:pro00.txt#2', 'さようなら', ''),
        ])
        report = adapter.apply(root, table)
        self.assertEqual(1, report['rows'])
        loaded = localization_table.read_override_artifact(root / ARTIFACT)
        self.assertEqual(['こんにちは'], [entry.source for entry in loaded.entries])

    def test_override_reader_rejects_duplicate_source_targets(self):
        root = make_game(self.tmp, 'bishop')
        artifact = root / ARTIFACT
        artifact.write_text(
            'key\tsource\ttarget\tcontext\tterms\tbuild\n'
            'bishop:bsxx.dat#msg:1\tこんにちは\t你好\t\t\tbishop:' + '0' * 64 + '\n'
            'bishop:bsxx.dat#msg:2\tこんにちは\t您好\t\t\tbishop:' + '0' * 64 + '\n',
            encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'two targets'):
            localization_table.read_override_artifact(artifact)

    def test_override_reader_rejects_mixed_builds(self):
        root = make_game(self.tmp, 'bishop')
        artifact = root / ARTIFACT
        artifact.write_text(
            'key\tsource\ttarget\tcontext\tterms\tbuild\n'
            'bishop:bsxx.dat#msg:1\tこんにちは\t你好\t\t\tbishop:' + '0' * 64 + '\n'
            'bishop:bsxx.dat#msg:2\tさようなら\t再见\t\t\tbishop:' + '1' * 64 + '\n',
            encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'build fingerprints'):
            localization_table.read_override_artifact(artifact)

    def test_archive_writeback_gate_stays_closed_without_evidence(self):
        with self.assertRaisesRegex(RuntimeError, 'closed: no named evidence'):
            localization_adapters.gate_archive_writeback('aoi')
        with self.assertRaisesRegex(RuntimeError, 'does not exist'):
            localization_adapters.gate_archive_writeback(
                'aoi', self.tmp / 'no-such-evidence.tsv')
        # 证据在场也只是第一道门：没有引擎在批准名单上，回写仍然拒绝。
        evidence = self.tmp / 'evidence.tsv'
        evidence.write_text('engine\tunit\naoi\tpro00.txt#1\n', encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'no approved writer'):
            localization_adapters.gate_archive_writeback('aoi', evidence)

    def test_archive_writeback_gate_rejects_unknown_engine_evidence(self):
        evidence = self.tmp / 'foreign-evidence.tsv'
        evidence.write_text(
            'engine\tunit\nwillplus\tgame.exe#seg:1000\n', encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'unknown engine evidence'):
            localization_adapters.gate_archive_writeback('aoi', evidence)
        no_header = self.tmp / 'headerless.tsv'
        no_header.write_text('aoi\tpro00.txt#1\n', encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'engine<TAB>unit'):
            localization_adapters.gate_archive_writeback('aoi', no_header)


if __name__ == '__main__':
    unittest.main()

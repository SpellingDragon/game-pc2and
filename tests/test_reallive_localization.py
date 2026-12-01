"""RealLive localization adapter tests (synthetic Seen fixtures, no game).

The positive anchors run the full path: fixture archive -> extraction -> GBK
injection with jump relocation -> loose override -> text read-back and the
CrySirror reader cross-read.  The negative anchors pin the failure modes the
adapter must refuse: a corrupt scenario, a catalog from another engine, a
stale override built for a different game build, and a corrupt override that
the reader must reject.
"""
import importlib.util
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
TESTS = ROOT / 'tests'
CROSSREAD = TESTS / 'crossread' / 'run_crossread_reallive.sh'
REPORT_KEYS = {
    'engine', 'scripts_total', 'matched', 'multiline',
    'unmatched', 'override_path', 'original_unchanged', 'encoding',
}

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

SPEC = importlib.util.spec_from_file_location(
    'reallive_localization', SCRIPTS / 'reallive_localization.py')
reallive = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reallive)

import fixtures_reallive as fx  # noqa: E402
from localization import LocalizationCatalog  # noqa: E402


def crossread(path):
    from tests import localization_fixtures as _lfx
    _lfx.crossread_gate()
    return subprocess.run(
        ['bash', str(CROSSREAD), str(path)],
        capture_output=True, text=True, check=False)


def scene_texts(scenario_bytes):
    header = reallive._parse_scenario(scenario_bytes)
    char_len = reallive._encoding_tools(header['encoding'])
    elements, jumps, spans = reallive._scan(header['code'], char_len)
    return header, elements, jumps, [
        reallive._unit_text(header['code'], kind, start, end, char_len)
        for kind, start, end in spans
    ]


def extract_texts(game_root):
    """Text units per scene, read back through the adapter's own parser.

    Lives in the tests: only the tests read the whole game as text; production
    localizes the scenario bytes and never needs the decoded view.
    """
    scripts = reallive.extract_scripts(game_root)
    texts = {}
    for number, data in scripts.items():
        header = reallive._parse_scenario(data)
        char_len = reallive._encoding_tools(header['encoding'])
        _, _, spans = reallive._scan(header['code'], char_len)
        texts[number] = [
            reallive._unit_text(header['code'], kind, start, end, char_len).decode(
                header['encoding'], errors='replace')
            for kind, start, end in spans
        ]
    return texts


class RealLiveFixture(unittest.TestCase):
    def make_game(self):
        root = fx.build_game()
        self.addCleanup(shutil.rmtree, root, True)
        self.addCleanup(
            shutil.rmtree, Path(root).parent / (Path(root).name + '.reallive-override'), True)
        return root


class TestMinimalPath(RealLiveFixture):
    def test_reallive_roundtrip(self):
        root = self.make_game()
        before = fx.hash_tree(root)
        catalog = fx.build_catalog()
        report = reallive.localize_reallive_game(root, catalog)

        self.assertEqual(report['engine'], 'reallive')
        self.assertEqual(report['encoding'], 'gbk')
        self.assertEqual(report['scripts_total'], 3)
        self.assertTrue(report['original_unchanged'])
        self.assertEqual(before, fx.hash_tree(root), 'original game tree changed')

        texts = extract_texts(report['override_path'])
        self.assertEqual(set(texts), {1, 2, 3})
        expected = catalog.exact_map()
        read_back = []
        for units in texts.values():
            read_back.extend(units)
        for source, target in expected.items():
            self.assertIn(target, read_back, f'translation missing: {source}')
        allowed = set(expected) | set(expected.values()) | {fx.SCENE_END}
        for unit in read_back:
            self.assertIn(unit, allowed, f'unexpected text in the override: {unit!r}')

        result = crossread(report['override_path'])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_corrupt_seen_rejected(self):
        root = self.make_game()
        fx.corrupt_original(root)
        with self.assertRaises((ValueError, RuntimeError)):
            reallive.localize_reallive_game(root, fx.build_catalog())

    def test_reallive_rerun_idempotent(self):
        root = self.make_game()
        catalog = fx.build_catalog()
        first = reallive.localize_reallive_game(root, catalog)
        first_tree = fx.hash_tree(first['override_path'])
        second = reallive.localize_reallive_game(root, catalog)
        self.assertEqual(first['override_path'], second['override_path'])
        self.assertEqual(first_tree, fx.hash_tree(second['override_path']))
        self.assertEqual(first, second)


class TestExtract(RealLiveFixture):
    def test_reallive_extract_preserves_unmatched_bytes(self):
        root = self.make_game()
        original = reallive.extract_scripts(root)
        self.assertEqual(sorted(original), [1, 2, 3])
        archive = fx.find_archive(root).read_bytes()
        for number, scenario in original.items():
            offset = int.from_bytes(archive[number * 8:number * 8 + 4], 'little')
            length = int.from_bytes(archive[number * 8 + 4:number * 8 + 8], 'little')
            self.assertEqual(scenario, archive[offset:offset + length])

        partial = fx.build_catalog(partial=True)
        changed, stats = reallive.apply_catalog(original, partial)
        self.assertEqual(sorted(changed), [2], 'a scene with leftover text was rewritten')
        self.assertEqual(original[1], reallive.extract_scripts(root)[1])
        self.assertEqual(original[3], reallive.extract_scripts(root)[3])
        # A skipped scene applies nothing, so every one of its units stays
        # source -- including the unit the partial catalog could translate.
        # The rewritten scene carries all five text units of scene 2 plus its
        # re-encoded scene terminator.
        self.assertEqual(len(fx.SCENE_ONE) + len(fx.SCENE_THREE), 5)
        changed_header = reallive._parse_scenario(changed[2])
        _, _, changed_units = reallive._scan(
            changed_header['code'], reallive._char_len_gbk)
        self.assertEqual(len(changed_units), len(fx.SCENE_TWO_OPTIONS) + 4)

        # Scene 2 is fully covered: instructions stay byte-identical apart from
        # the relocated jump fields, and only text units are re-encoded.
        old_header = reallive._parse_scenario(original[2])
        old_elements, old_jumps, old_spans = reallive._scan(old_header['code'])
        new_header = reallive._parse_scenario(changed[2])
        new_elements, new_jumps, _ = reallive._scan(new_header['code'], reallive._char_len_gbk)
        self.assertEqual(len(old_elements), len(new_elements))
        self.assertEqual(len(old_jumps), len(new_jumps))
        old_fields = {}
        for field, _ in old_jumps:
            for index, (_, start, end) in enumerate(old_elements):
                if start <= field < end:
                    old_fields[field] = (index, field - start)
                    break
        new_fields = {
            new_elements[index][1] + delta for index, delta in old_fields.values()
        }
        for index, (old, new) in enumerate(zip(old_elements, new_elements)):
            if any(old[1] <= start < old[2] for _, start, end in old_spans):
                continue
            before = bytearray(old_header['code'][old[1]:old[2]])
            after = bytearray(new_header['code'][new[1]:new[2]])
            for field in old_fields:
                if old[1] <= field < old[2]:
                    offset = field - old[1]
                    before[offset:offset + 4] = b'\x00' * 4
            for field in new_fields:
                if new[1] <= field < new[2]:
                    offset = field - new[1]
                    after[offset:offset + 4] = b'\x00' * 4
            self.assertEqual(before, after, f'non-text element {index} changed')
        self.assertIn(fx.SCENE_END.encode('gbk'), new_header['code'])
        self.assertNotIn(fx.SCENE_END.encode('cp932'), new_header['code'])

    def test_reallive_unmatched_text_preserved(self):
        # Text-level twin of the byte anchor above: a partial catalog must not
        # leak translations into scenes it cannot cover, and untouched scenes
        # must read back exactly.
        root = self.make_game()
        report = reallive.localize_reallive_game(root, fx.build_catalog(partial=True))
        original = extract_texts(root)
        self.assertEqual(
            original[3], [fx.SCENE_THREE[0][0], fx.SCENE_THREE[1][0], fx.SCENE_END])
        self.assertEqual(original[1][2], fx.SCENE_ONE[2][0])

        override = extract_texts(report['override_path'])
        self.assertEqual(set(override), {2})
        expected = fx.build_catalog(partial=True).exact_map()
        allowed = set(expected.values()) | {fx.SCENE_END}
        for unit in override[2]:
            self.assertIn(unit, allowed)
        self.assertEqual(report['matched'], 5)
        self.assertEqual(report['unmatched'], 1)


class TestApply(RealLiveFixture):
    def test_reallive_apply_catalog_roundtrip(self):
        root = self.make_game()
        scripts = reallive.extract_scripts(root)
        catalog = fx.build_catalog()
        changed, stats = reallive.apply_catalog(scripts, catalog)
        expected = catalog.exact_map()
        self.assertEqual(stats['matched_sources'], len(expected))
        self.assertEqual(len(changed), 3)

        for number, scenario in changed.items():
            header = reallive._parse_scenario(scenario)
            code = header['code']
            elements, jumps, spans = reallive._scan(code, reallive._char_len_gbk)
            texts = [
                reallive._unit_text(code, kind, start, end, reallive._char_len_gbk)
                .decode('gbk')
                for kind, start, end in spans
            ]
            translated = [text for text in texts if text in expected.values()]
            self.assertTrue(translated, f'scene {number} carries no translation')
            self.assertIn(fx.SCENE_END, texts, 'scene terminator was not re-encoded')

        # Every jump keeps pointing at the same element it pointed at before.
        old_header = reallive._parse_scenario(scripts[2])
        old_elements, old_jumps, _ = reallive._scan(old_header['code'])
        new_header = reallive._parse_scenario(changed[2])
        new_elements, new_jumps, _ = reallive._scan(new_header['code'], reallive._char_len_gbk)
        self.assertEqual(len(old_elements), len(new_elements))
        old_starts = [start for kind, start, end in old_elements]
        new_starts = [start for kind, start, end in new_elements]
        self.assertGreaterEqual(len(old_jumps), 2)
        self.assertEqual(len(old_jumps), len(new_jumps))
        relocated = 0
        for (_, old_target), (_, new_target) in zip(old_jumps, new_jumps):
            self.assertIn(old_target, old_starts)
            self.assertEqual(new_target, new_starts[old_starts.index(old_target)])
            relocated += old_target != new_target
        self.assertGreater(relocated, 0, 'jumps were not relocated')

    def test_reallive_apply_rejects_bad_catalog(self):
        root = self.make_game()
        scripts = reallive.extract_scripts(root)
        foreign = LocalizationCatalog.from_exact_map({'「おはよう」': '「早上好」'}, 'qlie')
        with self.assertRaises(RuntimeError):
            reallive.apply_catalog(scripts, foreign)
        broken = dict(scripts)
        broken[1] = b'\x00' * 64
        with self.assertRaises(RuntimeError):
            reallive.apply_catalog(broken, fx.build_catalog())


class TestOverridePack(RealLiveFixture):
    def test_reallive_override_pack_crossread(self):
        root = self.make_game()
        scripts = reallive.extract_scripts(root)
        changed, _ = reallive.apply_catalog(scripts, fx.build_catalog())
        override = reallive.build_override_pack(changed, root)
        self.assertEqual(override, Path(root).parent / (Path(root).name + '.reallive-override'))
        for number in changed:
            self.assertTrue((override / f'SEEN{number:04d}.TXT').is_file())
        manifest = reallive._read_manifest(override)
        self.assertEqual([scene['number'] for scene in manifest['scenes']], sorted(changed))
        self.assertEqual(manifest['encoding'], 'gbk')

        result = crossread(override)
        self.assertEqual(result.returncode, 0, result.stderr)
        fx.corrupt_override(override)
        broken = crossread(override)
        self.assertNotEqual(broken.returncode, 0, 'a corrupt override was accepted')


class TestEntry(RealLiveFixture):
    def test_reallive_report_schema_complete(self):
        root = self.make_game()
        before = fx.hash_tree(root)
        report = reallive.localize_reallive_game(root, fx.build_catalog())
        self.assertEqual(set(report), REPORT_KEYS)
        self.assertEqual(report['encoding'], 'gbk')
        self.assertEqual(report['engine'], 'reallive')
        self.assertIs(report['original_unchanged'], True)
        self.assertEqual(report['scripts_total'], 3)
        self.assertEqual(report['matched'], 10)
        self.assertEqual(report['unmatched'], 0)
        self.assertEqual(report['multiline'], 0)
        self.assertTrue(Path(report['override_path']).is_dir())
        self.assertEqual(before, fx.hash_tree(root))

    def test_reallive_original_hash_changed_rejected(self):
        root = self.make_game()
        catalog = fx.build_catalog()
        reallive.localize_reallive_game(root, catalog)

        # A different but still valid build must be refused, not mixed.
        archive = fx.find_archive(root)
        data = bytearray(archive.read_bytes())
        scene_at = int.from_bytes(data[8:12], 'little')
        dramatis_at = int.from_bytes(data[scene_at + 0x14:scene_at + 0x18], 'little')
        self.assertGreater(dramatis_at, 0)
        data[scene_at + dramatis_at + 8] ^= 0x01
        archive.write_bytes(bytes(data))
        with self.assertRaises(ValueError):
            reallive.localize_reallive_game(root, catalog)

        fx.corrupt_original(root)
        with self.assertRaises((ValueError, RuntimeError)):
            reallive.localize_reallive_game(root, catalog)


if __name__ == '__main__':
    unittest.main()

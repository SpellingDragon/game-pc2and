"""KiriKiri localization adapter tests (01-krkr leaves 01.1-01.5).

Positive anchors cross-read every generated pack with CrySirror's XP3 reader;
negative anchors name the failure they reject. The fixture authors its own XP3
bytes, so no test passes by reading what the writer wrote.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import krkr_localization as krkr
from tests import fixtures_krkr as fixture
from tests import localization_fixtures as fx

CROSSREAD = ROOT / 'tests/crossread/run_crossread.sh'
PACK_SUFFIX = '-loc.xp3'
REPORT_KEYS = {
    'engine',
    'scripts_total',
    'matched',
    'multiline',
    'unmatched',
    'override_path',
    'original_unchanged',
    'encoding',
}


def matching_sources(mapping):
    """Catalog sources that occur as a whole line: the matchable subset."""
    lines = {line for script in fixture.SCRIPT_TEXT.values() for line in script}
    return {source for source in mapping if source in lines}


def multiline_sources(mapping):
    """Catalog units whose target spans lines and therefore cannot be injected."""
    return {
        source for source, target in mapping.items()
        if target and source != target and ('\r' in target or '\n' in target)
    }


def translated_text(lines, mapping):
    """The whole script text the line-based injector must produce for ``lines``."""
    usable = {
        source: target for source, target in mapping.items()
        if target and source != target and '\r' not in target and '\n' not in target
    }
    return '\r\n'.join(usable.get(line, line) for line in lines) + '\r\n'


def pack_entries():
    """UTF-8 BOM entries the override writer must reproduce byte for byte."""
    return [
        (name, b'\xef\xbb\xbf' + translated_text(lines, fixture.CATALOG_FULL).encode('utf-8'))
        for name, lines in sorted(fixture.SCRIPT_TEXT.items())
    ]


def crossread(path):
    fx.crossread_gate()
    return subprocess.run(
        ['bash', str(CROSSREAD), 'krkr', str(path)],
        capture_output=True,
        text=True,
        timeout=900,
    )


class TestMinimalPath(unittest.TestCase):
    def test_krkr_roundtrip(self):
        game_root = fx.build_fixture_game('krkr')
        catalog = fx.build_catalog('krkr')
        before = fx.hash_tree(game_root)
        report = krkr.localize_krkr_game(game_root, catalog)
        fx.assert_report_schema(report)
        from localization_core import REPORT_KEYS
        self.assertEqual(set(report), set(REPORT_KEYS))
        fx.assert_translated(game_root, report, catalog)
        fx.assert_unmatched_preserved(game_root, report)
        self.assertEqual(before, fx.hash_tree(game_root))
        self.assertTrue(report['original_unchanged'])
        self.assertEqual(report['encoding'], 'utf-8-bom')
        override = game_root / report['override_path']
        self.assertEqual(override.name, f'{game_root.name}-loc.xp3')
        self.assertEqual(fx.run_crossread('krkr', override), 0)

    def test_corrupt_xp3_rejected(self):
        game_root = fx.build_fixture_game('krkr')
        fx.corrupt_original(game_root)
        with self.assertRaises((RuntimeError, ValueError)):
            fx.localize('krkr', game_root, fx.build_catalog('krkr'))

    def test_krkr_rerun_idempotent(self):
        game_root = fx.build_fixture_game('krkr')
        catalog = fx.build_catalog('krkr')
        first = fx.localize('krkr', game_root, catalog)
        first_bytes = (game_root / first['override_path']).read_bytes()
        second = fx.localize('krkr', game_root, catalog)
        second_bytes = (game_root / second['override_path']).read_bytes()
        self.assertEqual(first, second)
        self.assertEqual(first_bytes, second_bytes)
        self.assertEqual(first_bytes, (game_root / first['override_path']).read_bytes())


class TestExtract(unittest.TestCase):
    def test_krkr_extract_preserves_unmatched_bytes(self):
        game_root = fx.build_fixture_game('krkr')
        scripts = krkr.extract_scripts(game_root)
        self.assertEqual(sorted(scripts), sorted(fixture.SCRIPT_TEXT))
        for name, lines in fixture.SCRIPT_TEXT.items():
            self.assertEqual(scripts[name], fixture.script_entry_bytes(name))
            self.assertEqual(krkr.decode_script(scripts[name]).splitlines(), list(lines))

        # Control codes and tag-only lines stay inside their own line: the split
        # boundary is the newline, never a tag.
        prologue = krkr.decode_script(scripts['scenario\\prologue.ks']).splitlines()
        self.assertEqual(prologue[0], '*start')
        self.assertEqual(prologue[2], '[r]')
        self.assertEqual(prologue[3], '彼女は[r]微笑んだ。')
        self.assertIn('@click', krkr.decode_script(scripts['scenario\\branch.ks']).splitlines())

        encoded_root = Path(tempfile.mkdtemp(prefix='krkr-encodings-'))
        self.addCleanup(shutil.rmtree, encoded_root, ignore_errors=True)
        fixture.build_encoded(encoded_root)
        encoded = krkr.extract_scripts(encoded_root)
        self.assertEqual(sorted(encoded), sorted(fixture.ENCODED_SCRIPTS))
        self.assertEqual(
            sorted(set(fixture.ENCODED_SCRIPTS.values())),
            ['shift_jis', 'utf-16le', 'utf-8', 'utf-8-bom'],
        )
        for name in fixture.ENCODED_SCRIPTS:
            payload = encoded[name]
            self.assertEqual(payload, fixture.encoded_script_bytes(name))
            self.assertEqual(
                krkr.decode_script(payload).splitlines(),
                list(fixture.ENCODING_LINES),
            )

    def test_krkr_unmatched_text_preserved(self):
        # A rewritten script keeps its own encoding family, so every unmatched
        # text unit must reappear in the override pack as its exact bytes.
        game_root = fx.build_fixture_game('krkr')
        catalog = fx.build_catalog('krkr')
        report = fx.localize('krkr', game_root, catalog)
        fx.assert_unmatched_preserved(game_root, report)
        self.assertEqual(
            report['matched'], len(matching_sources(fixture.CATALOG_FULL)))

        packed = krkr.read_archive(game_root / report['override_path'])
        mapping = fixture.CATALOG_FULL
        for name in ('scenario\\dialogue.ks', 'scenario\\route.ks'):
            self.assertEqual(packed[name], fixture.rewritten_bytes(name, mapping))

        utf8_payload = packed['scenario\\dialogue.ks']
        self.assertFalse(utf8_payload.startswith(b'\xef\xbb\xbf'))
        self.assertIn('你好，世界。'.encode('utf-8'), utf8_payload)
        self.assertIn('これは未訳の行です'.encode('utf-8'), utf8_payload)
        self.assertIn('そのままの行'.encode('utf-8'), utf8_payload)

        utf16_payload = packed['scenario\\route.ks']
        self.assertTrue(utf16_payload.startswith(b'\xff\xfe'))
        self.assertIn('早上好'.encode('utf-16-le'), utf16_payload)
        self.assertIn('そのままの行'.encode('utf-16-le'), utf16_payload)
        self.assertNotIn('そのままの行'.encode('utf-8'), utf16_payload)

        # A cp932 script with an untranslated unit cannot be re-encoded
        # without transcoding that unit's bytes, so it is skipped whole.
        skipped_root = fx.build_fixture_game('krkr')
        skipped = fx.localize(
            'krkr', skipped_root, fx.build_catalog('krkr', partial=True))
        skipped_pack = krkr.read_archive(
            skipped_root / skipped['override_path'])
        self.assertEqual(sorted(skipped_pack), ['scenario\\dialogue.ks'])
        self.assertIn(
            '彼女は[r]微笑んだ。'.encode('cp932'),
            krkr.extract_scripts(skipped_root)['scenario\\prologue.ks'],
        )

    def test_krkr_cross_encoding_partial_file_skipped(self):
        # cp932 cannot carry the translation: a cp932 script with any
        # untranslated text unit is skipped whole, never re-encoded.
        game_root = fx.build_fixture_game('krkr')
        catalog = fx.build_catalog('krkr', partial=True)
        report = fx.localize('krkr', game_root, catalog)
        sources = matching_sources(fixture.CATALOG_PARTIAL)
        self.assertEqual(report['matched'], len(sources))

        packed = krkr.read_archive(game_root / report['override_path'])
        self.assertEqual(sorted(packed), ['scenario\\dialogue.ks'])
        original = krkr.extract_scripts(game_root)
        self.assertIn(
            '彼女は[r]微笑んだ。'.encode('cp932'),
            original['scenario\\prologue.ks'],
        )

        units = fixture.text_units()
        hits = {
            name: sum(1 for line in lines
                      if line in sources and fixture.is_text_unit(line))
            for name, lines in fixture.SCRIPT_TEXT.items()
        }
        # The skipped cp932 script counts every unit (its matched unit was not
        # written either); untouched scripts count all their units; the
        # rewritten UTF-8 script counts only the units it left alone.
        expected = (
            units['scenario\\prologue.ks']
            + units['scenario\\branch.ks']
            + units['scenario\\dialogue.ks'] - hits['scenario\\dialogue.ks']
            + units['scenario\\route.ks']
        )
        self.assertEqual(report['unmatched'], expected)


class TestApply(unittest.TestCase):
    def test_krkr_apply_catalog_roundtrip(self):
        game_root = fx.build_fixture_game('krkr')
        scripts = krkr.extract_scripts(game_root)
        before = dict(scripts)
        changed, stats = krkr.apply_catalog(scripts, fx.build_catalog('krkr'))
        mapping = fixture.CATALOG_FULL

        self.assertEqual(sorted(changed), sorted(fixture.SCRIPT_TEXT))
        self.assertEqual(scripts, before)
        for name, lines in fixture.SCRIPT_TEXT.items():
            self.assertEqual(
                krkr.decode_script(scripts[name]),
                '\r\n'.join(lines) + '\r\n',
            )

        prologue = changed['scenario\\prologue.ks']
        expected = translated_text(fixture.SCRIPT_TEXT['scenario\\prologue.ks'], mapping)
        self.assertTrue(prologue.startswith(b'\xef\xbb\xbf'))
        self.assertEqual(prologue, b'\xef\xbb\xbf' + expected.encode('utf-8'))
        self.assertEqual(
            changed['scenario\\branch.ks'],
            b'\xef\xbb\xbf' + translated_text(
                fixture.SCRIPT_TEXT['scenario\\branch.ks'], mapping).encode('utf-8'),
        )
        # Same-encoding sources keep their own family and BOM state.
        self.assertEqual(
            changed['scenario\\dialogue.ks'],
            fixture.rewritten_bytes('scenario\\dialogue.ks', mapping),
        )
        self.assertFalse(
            changed['scenario\\dialogue.ks'].startswith(b'\xef\xbb\xbf'))
        self.assertEqual(
            changed['scenario\\route.ks'],
            fixture.rewritten_bytes('scenario\\route.ks', mapping),
        )
        self.assertTrue(changed['scenario\\route.ks'].startswith(b'\xff\xfe'))
        text = prologue[3:].decode('utf-8')
        self.assertIn('你好，世界。', text)
        self.assertIn('她[r]微微笑了。', text)
        self.assertIn('[r]', text.splitlines()[2])
        self.assertNotIn('晚安', text)
        self.assertEqual(
            len(text.splitlines()),
            len(fixture.SCRIPT_TEXT['scenario\\prologue.ks']),
        )

        matching = matching_sources(mapping)
        replaced = sum(
            1 for lines in fixture.SCRIPT_TEXT.values() for line in lines
            if line in matching
        )
        self.assertEqual(stats['scripts'], len(fixture.SCRIPT_TEXT))
        self.assertEqual(len(changed), len(fixture.SCRIPT_TEXT))
        self.assertEqual(stats['matched_sources'], len(matching))
        self.assertEqual(stats['multiline_sources'], len(multiline_sources(mapping)))
        # Every replaced line is visible in the artifact: count the lines that
        # differ from the fixture source, one script at a time.
        changed_lines = 0
        for name, payload in changed.items():
            before = fixture.SCRIPT_TEXT[name]
            after = krkr.decode_script(payload).splitlines()
            self.assertEqual(len(after), len(before))
            changed_lines += sum(1 for old, new in zip(before, after) if old != new)
        self.assertEqual(changed_lines, replaced)

    def test_krkr_bomless_utf16le_keeps_its_family(self):
        # decode_auto's second bucket: UTF-16LE without a BOM, recognised by
        # its zero high bytes, must stay UTF-16LE and stay BOM-less.
        root = Path(tempfile.mkdtemp(prefix='krkr-nobom-'))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        fixture.build_bomless_utf16(root)
        scripts = krkr.extract_scripts(root)
        self.assertEqual(sorted(scripts), [fixture.BOMLESS_NAME])
        self.assertEqual(
            krkr.decode_script(scripts[fixture.BOMLESS_NAME]).splitlines(),
            list(fixture.BOMLESS_LINES),
        )
        changed, _ = krkr.apply_catalog(scripts, fx.build_catalog('krkr'))
        payload = changed[fixture.BOMLESS_NAME]
        self.assertFalse(payload.startswith(b'\xff\xfe'))
        self.assertEqual(
            payload,
            fixture.rewrite_bytes(
                fixture.BOMLESS_LINES, 'utf-16le', fixture.CATALOG_FULL, bom=False),
        )
        self.assertIn('そのままの行'.encode('utf-16-le'), payload)

    def test_krkr_apply_rejects_bad_catalog(self):
        from localization import LocalizationCatalog

        scripts = {
            'scenario\\prologue.ks': fixture.script_bytes(
                fixture.SCRIPT_TEXT['scenario\\prologue.ks']),
        }
        catalog = LocalizationCatalog.from_exact_map({'こんにちは、世界。': '你好，世界。'}, 'qlie')
        with self.assertRaisesRegex(RuntimeError, 'received a qlie catalog'):
            krkr.apply_catalog(scripts, catalog)


class TestOverridePack(unittest.TestCase):
    def test_krkr_override_pack_crossread(self):
        game_root = fx.build_fixture_game('krkr')
        before = fx.hash_tree(game_root)
        entries = pack_entries()
        path = krkr.build_override_pack(entries, game_root)

        self.assertEqual(krkr.OVERRIDE_SUFFIX, PACK_SUFFIX)
        self.assertEqual(path, game_root / f'{game_root.name}{PACK_SUFFIX}')
        self.assertEqual(path.name, f'{game_root.name}-loc.xp3')
        self.assertEqual(krkr.read_archive(path), dict(entries))
        self.assertEqual(before, fx.hash_tree(game_root))

        result = crossread(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        reported = [
            line.split(' ', 1)[1].rsplit(' ', 1)
            for line in result.stdout.splitlines() if line.strip()
        ]
        self.assertEqual(
            sorted(name.replace('\\', '/') for name, _ in reported),
            sorted(name.replace('\\', '/') for name, _ in entries),
        )
        self.assertEqual(
            sorted(int(size) for _, size in reported),
            sorted(len(payload) for _, payload in entries),
        )

        fixture.corrupt_override(path)
        self.assertNotEqual(crossread(path).returncode, 0)


class TestEntry(unittest.TestCase):
    def test_krkr_report_schema_complete(self):
        game_root = fx.build_fixture_game('krkr')
        catalog = fx.build_catalog('krkr')
        report = krkr.localize_krkr_game(game_root, catalog)
        fx.assert_report_schema(report)
        from localization_core import REPORT_KEYS as FROZEN_KEYS
        self.assertEqual(set(report), set(FROZEN_KEYS))
        self.assertEqual(set(report), REPORT_KEYS)

        matching = matching_sources(fixture.CATALOG_FULL)
        self.assertEqual(report['engine'], 'krkr')
        self.assertEqual(report['scripts_total'], len(fixture.SCRIPT_TEXT))
        self.assertEqual(report['matched'], len(matching))
        self.assertEqual(report['multiline'], len(multiline_sources(fixture.CATALOG_FULL)))
        replaced_units = sum(
            1 for lines in fixture.SCRIPT_TEXT.values() for line in lines
            if line in matching and fixture.is_text_unit(line)
        )
        self.assertEqual(
            report['unmatched'], sum(fixture.text_units().values()) - replaced_units)
        self.assertEqual(report['encoding'], fixture.EXPECTED_ENCODING)
        self.assertTrue(report['original_unchanged'])
        self.assertEqual(Path(report['override_path']).name, f'{game_root.name}{PACK_SUFFIX}')
        self.assertTrue(Path(report['override_path']).is_absolute())
        self.assertTrue((game_root / report['override_path']).is_file())

        # Bind the count to the artifact: matched is the number of distinct
        # catalog sources that actually changed in the override pack.
        original = fixture.read_scripts(game_root / fixture.ORIGINAL_ARCHIVE)
        packed = fixture.read_scripts(game_root / report['override_path'])
        changed_sources = {
            before
            for name, text in original.items()
            for before, after in zip(text.splitlines(), packed[name].splitlines())
            if before != after
        }
        self.assertEqual(report['matched'], len(changed_sources))

    def test_krkr_original_hash_changed_rejected(self):
        truncated = fx.build_fixture_game('krkr')
        fx.corrupt_original(truncated)
        with self.assertRaises((ValueError, RuntimeError)):
            fx.localize('krkr', truncated, fx.build_catalog('krkr'))

        game_root = fx.build_fixture_game('krkr')
        original = Path(game_root) / fixture.ORIGINAL_ARCHIVE
        write = krkr.build_override_pack

        def tampering(entries, root):
            path = write(entries, root)
            original.write_bytes(original.read_bytes() + b'tampered')
            return path

        with unittest.mock.patch.object(krkr, 'build_override_pack', tampering):
            with self.assertRaisesRegex(RuntimeError, 'modified the original game files'):
                fx.localize('krkr', game_root, fx.build_catalog('krkr'))
        self.assertEqual(write, krkr.build_override_pack)


if __name__ == '__main__':
    unittest.main()

"""RealLive/Malie/Siglus localization unification tests (leaf 03.1 and 03.3).

Positive and negative anchors run against self-authored synthetic game roots in
the real RealLive, Malie and Siglus container formats. The fixtures own their
bytes, the production modules parse them without mocks, and the read-back
checks use independent fixture readers where the format provides one.
"""
import argparse
import hashlib
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import localization_adapters  # noqa: E402
import localization_table  # noqa: E402
import malie_localization  # noqa: E402
import open_census  # noqa: E402
import pc2android  # noqa: E402
import reallive_localization  # noqa: E402
import render_evidence  # noqa: E402
import siglus_localization  # noqa: E402
import studio_options  # noqa: E402
from tests import fixtures_malie, fixtures_reallive, fixtures_siglus  # noqa: E402

ENGINES = ('reallive', 'malie', 'siglus')
MODULES = {
    'reallive': reallive_localization,
    'malie': malie_localization,
    'siglus': siglus_localization,
}
BUILDERS = {
    'reallive': fixtures_reallive.build,
    'malie': fixtures_malie.build,
    'siglus': fixtures_siglus.build,
}
ARCHIVES = {
    'reallive': fixtures_reallive.ARCHIVE_NAME,
    'malie': fixtures_malie.ORIGINAL_ARCHIVE,
    'siglus': fixtures_siglus.ORIGINAL_ARCHIVE,
}
TARGETS = {
    'reallive': dict(fixtures_reallive.CATALOG_FULL),
    'malie': {
        'こんにちは、世界。': '你好，世界。',
        '「今日はいい天気ですね」': '「今天天气真不错呢」',
        '二行目の': '第二行的',
        '続きの文です。': '接着的句子。',
        '終わり。': '结束。',
        '別の台詞です。': '别的台词。',
    },
    'siglus': {
        'こんにちは': '你好',
        '\\n制御コード行\\n': '\\n控制码行\\n',
        'そのまま': '保持原样',
        '複数行の原文': '多行原文',
        '二番目のシーン': '第二个场景',
        '置換対象': '替换目标',
        '置換されない行': '未替换的行',
    },
}

WAV_BYTES = b'RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00' + b'\x00' * 24
OGG_BYTES = b'OggS' + b'\x00' * 24
MPG_BYTES = b'\x00\x00\x01\xba' + b'\x00' * 24
TTF_BYTES = b'\x00\x01\x00\x00' + b'\x00' * 24
T3_CENSUS_ENGINES = (
    'aoi', 'pasture', 'srpgstudio', 'artemis', 'bishop', 'willplus',
    'qlie', 'krkr', 'reallive', 'malie', 'siglus',
)
T3_RESOURCE_COUNTS = {
    'reallive': {'image': 2, 'audio': 2, 'video': 1, 'font': 1, 'text': 1},
    'malie': {'image': 2, 'audio': 1, 'video': 1, 'font': 1, 'text': 0},
    'siglus': {'image': 2, 'audio': 2, 'video': 1, 'font': 1, 'text': 0},
}
T3_TITLE_RESOURCES = {
    'reallive': 'image/title.png',
    'malie': 'extra.pack:data/image/title.png',
    'siglus': 'g00/title.png',
}


def png_bytes(width=64, height=48, seed=0):
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            rows.extend((
                (x * 7 + y * 3 + seed) % 256,
                (x * 5 + y * 11 + seed * 3) % 256,
                (x * 2 + y * 13 + 40 + seed) % 256,
            ))

    def chunk(tag, payload):
        body = tag + payload
        return (struct.pack('>I', len(payload)) + body
                + struct.pack('>I', zlib.crc32(body) & 0xFFFFFFFF))

    return (
        b'\x89PNG\r\n\x1a\n'
        + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
        + chunk(b'IDAT', zlib.compress(bytes(rows), 1))
        + chunk(b'IEND', b'')
    )


def bmp_bytes(width=64, height=48, bpp=24, top_down=False, seed=0,
              compression=0, pixel_offset=None):
    pixel_bytes = bpp // 8
    stride = ((width * pixel_bytes + 3) // 4) * 4
    rows = []
    for y in range(height):
        row = bytearray(stride)
        for x in range(width):
            red = (x * 7 + y * 3 + seed) % 256
            green = (x * 5 + y * 11 + seed * 3) % 256
            blue = (x * 2 + y * 13 + 40 + seed) % 256
            at = x * pixel_bytes
            row[at:at + 3] = bytes((blue, green, red))
            if pixel_bytes == 4:
                row[at + 3] = 255
        rows.append(bytes(row))
    if not top_down:
        rows.reverse()
    dib = struct.pack(
        '<IiiHHIIiiII', 40, width, -height if top_down else height, 1, bpp,
        compression, stride * abs(height), 2835, 2835, 0, 0)
    offset = 54 if pixel_offset is None else pixel_offset
    header = struct.pack(
        '<2sIHHI', b'BM', 14 + 40 + stride * abs(height), 0, 0, offset)
    return header + dib + b''.join(rows)


def tree_hashes(root):
    root = Path(root)
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob('*'))
        if path.is_file()
    }


def tree_digest(hashes):
    lines = '\n'.join(f'{name}\t{digest}' for name, digest in sorted(hashes.items()))
    return hashlib.sha256(lines.encode('utf-8')).hexdigest()


class TestT3L10nUnification(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-t3-l10n-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.serial = 0

    def make_game(self, engine):
        self.serial += 1
        root = self.tmp / f'{engine}-src-{self.serial}' / f'{engine}-game-{self.serial}'
        root.mkdir(parents=True)
        BUILDERS[engine](root)
        self.add_t3_media(engine, root)
        return root

    def add_t3_media(self, engine, root):
        """Add minimal real-format media assets for resource derivation."""
        if engine == 'reallive':
            files = {
                'image/title.png': png_bytes(),
                'image/bg01.g00': b'G00 synthetic background',
                'sound/bgm.ogg': OGG_BYTES,
                'sound/se.wav': WAV_BYTES,
                'movie/op.mpg': MPG_BYTES,
                'font/ui.ttf': TTF_BYTES,
            }
            for relative, payload in files.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(payload)
        elif engine == 'malie':
            (root / 'extra.pack').write_bytes(fixtures_malie._pack([
                ('data/image/title.png', png_bytes()),
                ('data/sound/se.wav', WAV_BYTES),
                ('data/movie/op.ogv', OGG_BYTES),
                ('data/font/ui.ttf', TTF_BYTES),
            ]))
            path = root / 'bg' / 'loose.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(png_bytes(32, 32, seed=5))
        else:
            (root / 'Gameexe.dat').write_bytes(b'GAMEEXE synthetic')
            files = {
                'g00/title.png': png_bytes(),
                'g00/bg01.g00': b'G00 synthetic background',
                'wav/se.wav': WAV_BYTES,
                'bgm/bgm.ogg': OGG_BYTES,
                'mov/op.omv': b'OMV' + b'\x00' * 24,
                'font/ui.ttf': TTF_BYTES,
            }
            for relative, payload in files.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(payload)

    def adapter(self, engine):
        adapter = localization_adapters.adapter_for(
            'crysirror', localization_engine=engine)
        self.assertIsNotNone(adapter, engine)
        self.assertEqual(engine, adapter.name)
        self.assertTrue(adapter.can_extract, engine)
        self.assertIs(adapter, localization_adapters._ADAPTERS_BY_NAME[engine])
        return adapter

    def translated_table(self, engine, extracted):
        mapping = TARGETS[engine]
        entries = []
        for entry in extracted.entries:
            self.assertIn(entry.source, mapping,
                          f'{engine} fixture source lacks a translation: {entry.source!r}')
            entries.append(localization_table.TableEntry(
                entry.key, entry.source, mapping[entry.source]))
        return localization_table.LocalizationTable(
            engine=engine, entries=entries, source_name=extracted.source_name)

    def test_t3_engines_support_extract_units_hymt3_and_studio(self):
        registered = {
            'rpgm', 'rgss3', 'qlie', 'willplus', 'krkr', *ENGINES,
            *localization_adapters.CRYSIRROR_TEXT_ENGINES,
        }
        self.assertTrue(registered <= set(localization_adapters._ADAPTERS_BY_NAME))
        for name, adapter in localization_adapters._ADAPTERS_BY_NAME.items():
            self.assertEqual(name, adapter.name)

        for engine in (*ENGINES, 'krkr'):
            adapter = self.adapter(engine)
            if engine == 'krkr':
                self.assertIs(localization_adapters._KRKR, adapter)
            info = {'engine': 'crysirror', 'localization_engine': engine}
            self.assertTrue(studio_options.translation_capable(info), engine)
            options = studio_options.build_options(info)
            ids = [option['id'] for option in options]
            self.assertIn('localization', ids, engine)
            self.assertIn('target_lang', ids, engine)
            localization_option = next(
                option for option in options if option['id'] == 'localization')
            self.assertEqual(
                ['auto', 'none', 'hymt3'],
                [choice['value'] for choice in localization_option['choices']], engine)
            target_option = next(
                option for option in options if option['id'] == 'target_lang')
            self.assertEqual({'localization': 'hymt3'}, target_option['requires'], engine)

        for engine in ENGINES:
            adapter = self.adapter(engine)
            root = self.make_game(engine)
            before = tree_hashes(root)
            before_digest = tree_digest(before)

            units = MODULES[engine].extract_units(root)
            self.assertTrue(units, engine)
            self.assertEqual(len(units), len({key for key, _ in units}), engine)
            self.assertEqual(units, MODULES[engine].extract_units(root), engine)

            extracted = adapter.extract(root)
            self.assertEqual(engine, extracted.engine)
            self.assertEqual(units, [(entry.key, entry.source) for entry in extracted.entries])
            again = adapter.extract(root)
            self.assertEqual(
                [(entry.key, entry.source) for entry in extracted.entries],
                [(entry.key, entry.source) for entry in again.entries])

            table = self.translated_table(engine, extracted)
            args = argparse.Namespace(
                engine='crysirror', localization_source='hymt3',
                localization_engine=engine)
            plan = pc2android.plan_localization(root, args)
            self.assertEqual('hymt3', plan['route'], engine)
            self.assertIs(adapter, plan['adapter'], engine)
            self.assertEqual(
                [entry.key for entry in extracted.entries],
                [entry.key for entry in plan['table'].entries], engine)

            report = adapter.apply(root, table)
            self.assertEqual(engine, report['engine'])
            self.assertIs(True, report['original_unchanged'])
            self.assertGreater(report['matched'], 0, engine)
            override_path = Path(report['override_path'])
            self.assertTrue(override_path.exists(), engine)

            after = tree_hashes(root)
            self.assertTrue(set(before) <= set(after), engine)
            self.assertEqual(before_digest, tree_digest(
                {name: after[name] for name in before}), engine)
            for name, digest in before.items():
                self.assertEqual(digest, after[name], f'{engine} rewrote {name}')
            added = set(after) - set(before)

            if engine == 'reallive':
                self.assertEqual(set(), added)
                self.assertEqual(
                    root.parent / f'{root.name}.reallive-override', override_path)
                readback = reallive_localization.extract_units(override_path)
                self.assertEqual(
                    set(TARGETS[engine].values()),
                    {text for _, text in readback})
            elif engine == 'malie':
                self.assertEqual({f'{root.name}-loc.pack'}, added)
                self.assertEqual(root / f'{root.name}-loc.pack', override_path)
                scripts = fixtures_malie.read_scripts(override_path)
                self.assertEqual(
                    sorted(scripts), ['data/script/extra.ms', 'data/script/op.ms'])
                combined = '\n'.join(scripts.values())
                for source, target in TARGETS[engine].items():
                    self.assertIn(target, combined)
                    self.assertNotIn(source, combined)
            else:
                self.assertEqual({'Scene-loc.pck'}, added)
                self.assertEqual(root / 'Scene-loc.pck', override_path)
                scenes = fixtures_siglus.read_scene_strings(override_path)
                self.assertEqual(
                    scenes,
                    {'entry': ('你好', '\\n控制码行\\n', '保持原样', '多行原文'),
                     'sub': ('第二个场景', '替换目标', '未替换的行')})

    def test_t3_extract_rejects_corrupt_archive(self):
        for engine in ENGINES:
            module = MODULES[engine]
            adapter = self.adapter(engine)
            empty = self.tmp / f'{engine}-empty'
            empty.mkdir()
            with self.subTest(engine=engine, case='missing'):
                with self.assertRaises((RuntimeError, ValueError)):
                    module.extract_units(empty)
                with self.assertRaises((RuntimeError, ValueError)):
                    adapter.extract(empty)

            truncated = self.make_game(engine)
            archive = truncated / ARCHIVES[engine]
            original = archive.read_bytes()
            archive.write_bytes(original[:16])
            with self.subTest(engine=engine, case='truncated'):
                with self.assertRaises((RuntimeError, ValueError)):
                    module.extract_units(truncated)
                with self.assertRaises((RuntimeError, ValueError)):
                    adapter.extract(truncated)

            broken = self.make_game(engine)
            if engine == 'reallive':
                fixtures_reallive.corrupt_original(broken)
            else:
                payload = bytearray(original)
                if engine == 'malie':
                    payload[:4] = b'XXXX'
                else:
                    payload[:8] = b'NOTPACK!'
                (broken / ARCHIVES[engine]).write_bytes(bytes(payload))
            with self.subTest(engine=engine, case='corrupt-magic'):
                with self.assertRaises((RuntimeError, ValueError)):
                    module.extract_units(broken)
                with self.assertRaises((RuntimeError, ValueError)):
                    adapter.extract(broken)

        for info in (
            {'engine': 'nwjs'},
            {'engine': 'electron'},
            {'engine': 'crysirror'},
            {'engine': 'crysirror', 'localization_engine': 'unity'},
        ):
            self.assertFalse(studio_options.translation_capable(info), info)
            ids = [option['id'] for option in studio_options.build_options(info)]
            self.assertNotIn('localization', ids, info)
            self.assertNotIn('target_lang', ids, info)

    def test_apply_table_rejects_unknown_key_and_source_drift(self):
        for engine in ENGINES:
            root = self.make_game(engine)
            adapter = self.adapter(engine)
            before = tree_digest(tree_hashes(root))
            unknown = localization_table.LocalizationTable(
                engine=engine,
                entries=[localization_table.TableEntry(
                    f'{engine}:missing#0', '存在しない原文', '不存在')])
            with self.assertRaisesRegex(RuntimeError, 'not found'):
                adapter.apply(root, unknown)
            extracted = adapter.extract(root)
            first = extracted.entries[0]
            drift = localization_table.LocalizationTable(
                engine=engine,
                entries=[localization_table.TableEntry(
                    first.key, first.source + '。', '漂移译文')])
            with self.assertRaisesRegex(RuntimeError, 'source drift'):
                adapter.apply(root, drift)
            self.assertEqual(before, tree_digest(tree_hashes(root)))

    def test_t3_staging_override_and_resource_derivation_e2e(self):
        self.assertEqual('reallive', pc2android.TEXT_ENGINE_SIGNATURES.get('RealLive'))
        self.assertEqual('malie', pc2android.TEXT_ENGINE_SIGNATURES.get('Malie'))
        self.assertEqual('siglus', pc2android.TEXT_ENGINE_SIGNATURES.get('Siglus'))
        self.assertEqual(T3_CENSUS_ENGINES, tuple(pc2android.CRYSIRROR_CENSUS_ENGINES))
        self.assertEqual(len(T3_CENSUS_ENGINES), len(pc2android.CRYSIRROR_CENSUS_ENGINES))
        self.assertEqual(T3_CENSUS_ENGINES, tuple(open_census.MANAGED_ENGINES))
        for engine in ENGINES:
            self.assertIn(engine, pc2android.CRYSIRROR_CENSUS_ENGINES)
            self.assertIn(engine, open_census.MANAGED_ENGINES)

        stub = self.tmp / 'crysirror-stub'
        (stub / 'crates').mkdir(parents=True)
        for engine in ENGINES:
            source = self.make_game(engine)
            adapter = self.adapter(engine)
            extracted = adapter.extract(source)
            table = self.translated_table(engine, extracted)
            args = argparse.Namespace(
                localization_engine=engine, localization_source='workbook',
                crysirror_source=str(stub))
            destination = self.tmp / f'{engine}-stage-{self.serial}' / 'game'
            pc2android.REMEDIATION.clear()
            result = pc2android.stage_crysirror_game(
                source, destination, args=args, plan={'route': 'workbook', 'table': table})
            remediation = list(pc2android.REMEDIATION)

            self.assertEqual(engine, result['localization']['engine'], engine)
            self.assertGreater(result['translations'], 0, engine)
            self.assertIs(True, result['localization']['original_unchanged'], engine)
            self.assertFalse(
                any('runtime mount pending' in message for message in remediation), remediation)
            marker = {
                'reallive': 'SEENnnnn.TXT',
                'malie': '*-loc.pack',
                'siglus': 'Scene-loc.pck',
            }[engine]
            self.assertTrue(
                any('installed' in message and marker in message for message in remediation),
                remediation)

            if engine == 'reallive':
                installed = sorted(p.name for p in destination.glob('SEEN*.TXT'))
                self.assertEqual(
                    ['SEEN0001.TXT', 'SEEN0002.TXT', 'SEEN0003.TXT'], installed)
                self.assertTrue((destination / 'override-manifest.json').is_file())
                readback = reallive_localization.extract_units(destination)
                self.assertEqual(
                    set(TARGETS[engine].values()), {text for _key, text in readback})
            elif engine == 'malie':
                packs = sorted(destination.glob('*-loc.pack'))
                self.assertEqual(1, len(packs), packs)
                pack = packs[0]
                payload = pack.read_bytes()
                self.assertGreater(len(payload), 0)
                self.assertEqual(b'LIBP', payload[:4])
                self.assertEqual(Path(result['localization']['override_path']), pack)
                scripts = fixtures_malie.read_scripts(pack)
                combined = '\n'.join(scripts.values())
                for source_text, target_text in TARGETS[engine].items():
                    self.assertIn(target_text, combined, engine)
                    self.assertNotIn(source_text, combined, engine)
            else:
                override = destination / 'Scene-loc.pck'
                self.assertTrue(override.is_file())
                self.assertGreater(override.stat().st_size, 0)
                self.assertEqual(Path(result['localization']['override_path']), override)
                scenes = fixtures_siglus.read_scene_strings(override)
                self.assertEqual(
                    scenes,
                    {'entry': ('你好', '\\n控制码行\\n', '保持原样', '多行原文'),
                     'sub': ('第二个场景', '替换目标', '未替换的行')})
                self.assertEqual(
                    (destination / 'Scene.pck').read_bytes(),
                    (source / 'Scene.pck').read_bytes())

            derived = render_evidence.derive_expected_resources(engine, source)
            self.assertEqual('available', derived['status'], engine)
            self.assertEqual('derived', derived['inventory_source'], engine)
            counts = {
                kind: derived['inventory'][kind]['count']
                for kind in ('image', 'audio', 'video', 'font', 'text')
            }
            self.assertEqual(T3_RESOURCE_COUNTS[engine], counts, engine)
            self.assertGreater(sum(counts.values()), 0, engine)
            self.assertEqual(
                T3_TITLE_RESOURCES[engine],
                derived['key_resources'].get('title-background'), engine)
            self.assertEqual(
                derived, render_evidence.derive_expected_resources(engine, source), engine)

            assets = render_evidence.expected_assets(engine, source)
            self.assertEqual('available', assets['status'], engine)
            title_spec = assets['assets']['title-background']
            self.assertEqual('title', title_spec['step'], engine)
            self.assertEqual((64, 48), title_spec['size'], engine)
            self.assertGreater(len(title_spec['bytes']), 0, engine)

            evidence = self.tmp / f'{engine}-evidence-{self.serial}'
            evidence.mkdir()
            title_frame = evidence / f'{engine}-title.png'
            title_frame.write_bytes(title_spec['bytes'])
            verdict, score, detail = render_evidence.evaluate_frame(
                engine, 'title', title_frame, assets)
            self.assertEqual('passed', verdict, f'{engine}: {detail}')

            artifact_sha = hashlib.sha256(f'{engine}-apk'.encode('utf-8')).hexdigest()
            observations = {
                'frames': [{
                    'engine': engine, 'step': 'title', 'frame': title_frame.name,
                    'sha256': hashlib.sha256(title_frame.read_bytes()).hexdigest(),
                    'asset': 'title-background', 'score': score, 'verdict': 'passed',
                }],
                'audio': {'records': [{'non_silent': True, 'open_error': ''}], 'errors': []},
                'translation': [{'step': 'translate-title', 'state': 'passed',
                                 'counts': {'matched': 1, 'missed': 0, 'missing_glyphs': 0}}],
                'video': [],
                'substitutions': [],
            }
            rows, inventory_source = render_evidence.build_resource_manifest_rows(
                engine, derived, observations)
            self.assertEqual('derived', inventory_source, engine)
            manifest = evidence / f'delivery-resources-{engine}.tsv'
            render_evidence.write_resources_manifest(
                manifest, rows, engine=engine, artifact_sha=artifact_sha,
                inventory_source=inventory_source)
            self.assertEqual(
                [], render_evidence.verify_resource_manifest(
                    manifest, engine, artifact_sha=artifact_sha, game_dir=source),
                engine)

        # 24/32-bit BI_RGB BMP title candidates decode to PNG and match the frame.
        for engine in ENGINES:
            root = self.make_game(engine)
            candidate = {
                'reallive': root / 'image' / 'title_bg.bmp',
                'malie': root / 'bg' / 'title_bg.bmp',
                'siglus': root / 'g00' / 'title_bg.bmp',
            }[engine]
            candidate.parent.mkdir(parents=True, exist_ok=True)
            bottom_up = bmp_bytes(seed=7)
            candidate.write_bytes(bottom_up)
            assets = render_evidence.expected_assets(engine, root)
            title_spec = assets['assets'].get('title-background')
            self.assertIsNotNone(title_spec, engine)
            self.assertEqual('bmp', title_spec['kind'], engine)
            self.assertEqual('title_bg.bmp', title_spec['name'], engine)
            self.assertEqual((64, 48), title_spec['size'], engine)
            self.assertTrue(
                title_spec['bytes'].startswith(b'\x89PNG\r\n\x1a\n'), engine)

            frame = self.tmp / f'{engine}-bmp-title.png'
            frame.write_bytes(title_spec['bytes'])
            verdict, _score, detail = render_evidence.evaluate_frame(
                engine, 'title', frame, assets)
            self.assertEqual('passed', verdict, f'{engine}: {detail}')

            # Top-down (negative height) and 32-bit variants decode the same RGB.
            candidate.write_bytes(bmp_bytes(top_down=True, seed=7))
            top_down_spec = render_evidence.expected_assets(
                engine, root)['assets']['title-background']
            self.assertEqual('bmp', top_down_spec['kind'], engine)
            self.assertEqual((64, 48), top_down_spec['size'], engine)
            self.assertEqual(title_spec['bytes'], top_down_spec['bytes'], engine)

            candidate.write_bytes(bmp_bytes(bpp=32, seed=7))
            wide_spec = render_evidence.expected_assets(
                engine, root)['assets']['title-background']
            self.assertEqual('bmp', wide_spec['kind'], engine)
            self.assertEqual((64, 48), wide_spec['size'], engine)
            self.assertEqual(title_spec['bytes'], wide_spec['bytes'], engine)

            # Malformed BMP candidates are ignored without raising; PNG title wins.
            bad_width = bytearray(bottom_up)
            struct.pack_into('<i', bad_width, 18, -8)
            zero_height = bytearray(bottom_up)
            struct.pack_into('<i', zero_height, 22, 0)
            malformed = {
                'truncated': bottom_up[:len(bottom_up) // 2],
                'short-header': bottom_up[:30],
                'bad-magic': b'XX' + bottom_up[2:],
                'bad-width': bytes(bad_width),
                'zero-height': bytes(zero_height),
                'non-bi-rgb': bmp_bytes(compression=3, seed=7),
                'header-overlap': bmp_bytes(pixel_offset=0, seed=7),
            }
            for label, payload in malformed.items():
                candidate.write_bytes(payload)
                fallback = render_evidence.expected_assets(engine, root)
                spec = fallback['assets'].get('title-background')
                self.assertIsNotNone(spec, f'{engine}:{label}')
                self.assertEqual('png', spec['kind'], f'{engine}:{label}')
                self.assertTrue(
                    spec['name'].endswith('title.png'),
                    f'{engine}:{label}:{spec["name"]}')

            # With no PNG fallback left, a truncated BMP leaves assets empty.
            if engine != 'malie':
                png_title = root / 'g00' / 'title.png' if engine == 'siglus' else (
                    root / 'image' / 'title.png')
                png_title.unlink()
                candidate.write_bytes(bottom_up[:len(bottom_up) // 2])
                lonely = render_evidence.expected_assets(engine, root)
                self.assertEqual({}, lonely['assets'], engine)

    def test_t3_staging_preserves_source_archive_unchanged(self):
        stub = self.tmp / 'crysirror-stub'
        (stub / 'crates').mkdir(parents=True)
        for engine in ENGINES:
            source = self.make_game(engine)
            source_parent_before = sorted(p.name for p in source.parent.iterdir())
            before = tree_hashes(source)
            adapter = self.adapter(engine)
            extracted = adapter.extract(source)
            table = self.translated_table(engine, extracted)
            args = argparse.Namespace(
                localization_engine=engine, localization_source='workbook',
                crysirror_source=str(stub))
            destination = self.tmp / f'{engine}-freeze-stage' / 'game'
            result = pc2android.stage_crysirror_game(
                source, destination, args=args, plan={'route': 'workbook', 'table': table})
            self.assertGreater(result['translations'], 0, engine)
            self.assertEqual(before, tree_hashes(source), f'{engine}: source tree changed')
            self.assertEqual(
                source_parent_before, sorted(p.name for p in source.parent.iterdir()),
                f'{engine}: override artifact leaked beside the source root')
            self.assertIs(True, result['localization']['original_unchanged'], engine)
            if engine == 'reallive':
                self.assertTrue(any(destination.glob('SEEN*.TXT')), engine)
            elif engine == 'malie':
                self.assertTrue(any(destination.glob('*-loc.pack')), engine)
            else:
                self.assertTrue((destination / 'Scene-loc.pck').is_file(), engine)

            empty = self.tmp / f'{engine}-empty-{self.serial}'
            empty.mkdir()
            with self.assertRaises(render_evidence.RenderEvidenceError, msg=f'{engine}:empty'):
                render_evidence.derive_expected_resources(engine, empty)
            with self.assertRaises(
                    render_evidence.RenderEvidenceError, msg=f'{engine}:empty-assets'):
                render_evidence.expected_assets(engine, empty)

            missing = self.tmp / f'{engine}-missing-core-{self.serial}'
            shutil.copytree(source, missing)
            (missing / ARCHIVES[engine]).unlink()
            with self.assertRaises(render_evidence.RenderEvidenceError, msg=f'{engine}:missing'):
                render_evidence.derive_expected_resources(engine, missing)
            with self.assertRaises(
                    render_evidence.RenderEvidenceError, msg=f'{engine}:missing-assets'):
                render_evidence.expected_assets(engine, missing)

            truncated = self.tmp / f'{engine}-truncated-{self.serial}'
            shutil.copytree(source, truncated)
            archive = truncated / ARCHIVES[engine]
            archive.write_bytes(archive.read_bytes()[:16])
            with self.assertRaises(
                    render_evidence.RenderEvidenceError, msg=f'{engine}:truncated'):
                render_evidence.derive_expected_resources(engine, truncated)
            with self.assertRaises(
                    render_evidence.RenderEvidenceError, msg=f'{engine}:truncated-assets'):
                render_evidence.expected_assets(engine, truncated)

            corrupted = self.tmp / f'{engine}-corrupted-{self.serial}'
            shutil.copytree(source, corrupted)
            if engine == 'reallive':
                fixtures_reallive.corrupt_original(corrupted)
            elif engine == 'malie':
                payload = bytearray((corrupted / ARCHIVES[engine]).read_bytes())
                struct.pack_into('<I', payload, 4, 999_999)
                (corrupted / ARCHIVES[engine]).write_bytes(bytes(payload))
            else:
                fixtures_siglus.corrupt_original(corrupted)
            with self.assertRaises(
                    render_evidence.RenderEvidenceError, msg=f'{engine}:corrupted'):
                render_evidence.derive_expected_resources(engine, corrupted)
            with self.assertRaises(
                    render_evidence.RenderEvidenceError, msg=f'{engine}:corrupted-assets'):
                render_evidence.expected_assets(engine, corrupted)

            derived = render_evidence.derive_expected_resources(engine, source)
            artifact_sha = hashlib.sha256(
                f'{engine}-negative-apk'.encode('utf-8')).hexdigest()
            observations = {
                'frames': [],
                'audio': {'records': [{'non_silent': True, 'open_error': ''}], 'errors': []},
                'translation': [{'step': 'translate-title', 'state': 'passed',
                                 'counts': {'matched': 1, 'missed': 0, 'missing_glyphs': 0}}],
                'video': [],
                'substitutions': [],
            }
            rows, inventory_source = render_evidence.build_resource_manifest_rows(
                engine, derived, observations)
            self.assertEqual('derived', inventory_source, engine)
            manifest = self.tmp / f'delivery-resources-negative-{engine}.tsv'
            render_evidence.write_resources_manifest(
                manifest, rows, engine=engine, artifact_sha=artifact_sha,
                inventory_source='unavailable')
            errors = render_evidence.verify_resource_manifest(
                manifest, engine, artifact_sha=artifact_sha, game_dir=source)
            self.assertTrue(errors, engine)
            self.assertIn(
                f'resource-inventory-mismatch:{engine}:'
                f'inventory_source=unavailable(expected-derived)',
                errors, errors)


if __name__ == '__main__':
    unittest.main()

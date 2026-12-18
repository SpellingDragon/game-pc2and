"""Day-1 literal symptom anchors for t1-t3-engine-maturity-unification (leaf 06.3).

Zero-mock end-to-end anchors across all six unification milestones (M1-M6):
1. test_carryover_and_mainline_engines_derive_expected_resources (leaf 06.3 E2E anchor;
   directly invokes pc2android.evaluate_render_evidence_bound)
2. test_qlie_krkr_t3_zero_unadjudicated_open_census
3. test_t3_rgss_godot_adapters_and_studio_options_unified
4. test_nwjs_electron_preflight_native_addon_block_and_engine_tier_catalog
"""
import ast
import contextlib
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for _entry in (ROOT, SCRIPTS):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

import engine_tiers  # noqa: E402
import godot_localization  # noqa: E402
import localization_adapters  # noqa: E402
import localization_table  # noqa: E402
import open_census  # noqa: E402
import pc2android  # noqa: E402
import render_evidence  # noqa: E402
import rgss3_archive  # noqa: E402
import studio_options  # noqa: E402
import webview_preflight  # noqa: E402
from tests import test_render_evidence_gate as reg_fx  # noqa: E402
from tests import test_rgss3_localization as rgss_fx  # noqa: E402
from tests import test_webview_preflight as wv_fx  # noqa: E402

PC2ANDROID_SCRIPT = SCRIPTS / 'pc2android.py'
LOCAL_RMMZ_SAMPLE = Path('/Users/pengweiye/Downloads/影堕')
LOCAL_ELECTRON_SAMPLE = Path('/Users/pengweiye/Downloads/苦甜终末')
ALL_ELEVEN_CRYSIRROR_ENGINES = (
    'aoi', 'pasture', 'srpgstudio', 'artemis', 'bishop', 'willplus',
    'qlie', 'krkr', 'reallive', 'malie', 'siglus',
)
WAV_BYTES = (
    b'RIFF' + struct.pack('<I', 36) + b'WAVEfmt '
    + struct.pack('<IHHIIHH', 16, 1, 1, 22050, 44100, 2, 16)
    + b'data' + struct.pack('<I', 0)
)
OGG_BYTES = b'OggS' + b'\x00' * 32
TTF_BYTES = b'\x00\x01\x00\x00' + b'\x00' * 32


def _make_rgb_rows(width=24, height=16, seed=17):
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            row.extend((
                28 + ((x * 9 + seed * 5) % 210),
                40 + ((y * 13 + seed * 7) % 190),
                52 + (((x + y) * 11 + seed * 3) % 180),
            ))
        rows.append(bytes(row))
    return rows


def _make_png(width=24, height=16, seed=17):
    raw = b''.join(_make_rgb_rows(width, height, seed))
    return render_evidence._encode_png_rgb(width, height, raw)


def _hash_tree(root):
    root = Path(root)
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            result[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def _crysirror_source_root():
    env = os.environ.get('CRYSIRROR_SOURCE')
    if env:
        candidate = Path(env)
        if (candidate / 'crates').is_dir():
            return candidate
    for candidate in (Path.home() / '.pc2android' / 'crysirror', ROOT.parent / 'crysirror'):
        if (candidate / 'crates').is_dir():
            return candidate
    return None


def _write_unified_evidence_bundle(engine, game_dir, ev_dir, artifact_sha):
    ev_dir = Path(ev_dir)
    ev_dir.mkdir(parents=True, exist_ok=True)
    assets = render_evidence.expected_assets(engine, game_dir)
    resources = render_evidence.derive_expected_resources(engine, game_dir)
    title_spec = (assets.get('assets') or {}).get('title-background')
    assert title_spec and title_spec.get('bytes'), f'{engine}: missing title-background bytes'

    title_path = ev_dir / f'{engine}-title.png'
    title_path.write_bytes(title_spec['bytes'])
    play_path = ev_dir / f'{engine}-play-after.png'
    play_path.write_bytes(_make_png(width=32, height=20, seed=91))

    frame_rows = []
    for step, path in (('title', title_path), ('play-after', play_path)):
        verdict, score, _detail = render_evidence.evaluate_frame(
            engine, step, path, expected=assets)
        asset_name = (
            render_evidence.title_asset_name(assets, engine)
            if step == 'title' else 'visible'
        )
        frame_rows.append({
            'engine': engine,
            'step': step,
            'frame': path.name,
            'sha256': render_evidence.sha256_file(path),
            'asset': asset_name,
            'score': round(float(score), 4),
            'verdict': verdict,
        })

    frames_manifest = render_evidence.write_frames_manifest(
        ev_dir / f'delivery-frames-{engine}.tsv',
        frame_rows,
        engine=engine,
        artifact_sha=artifact_sha,
    )
    observations = {
        'frames': frame_rows,
        'audio': {'records': [{'non_silent': True, 'open_error': ''}], 'errors': []},
        'translation': [{'step': 'translate-title', 'state': 'passed',
                         'counts': {'matched': 1, 'missed': 0, 'missing_glyphs': 0}}],
        'video': [],
        'substitutions': [],
    }
    resource_rows, inv_source = render_evidence.build_resource_manifest_rows(
        engine, resources, observations)
    resources_manifest = render_evidence.write_resources_manifest(
        ev_dir / f'delivery-resources-{engine}.tsv',
        resource_rows,
        engine=engine,
        artifact_sha=artifact_sha,
        inventory_source=inv_source,
    )
    runtime_path = ev_dir / 'runtime-evidence.tsv'
    src_sha = hashlib.sha256(f'src-{engine}'.encode('utf-8')).hexdigest()
    runtime_path.write_text(
        'engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes\n'
        f'{engine}\t{src_sha}\t{artifact_sha}\t{artifact_sha}\tnon-silent\t0\tpass\t'
        f'synthetic-unification-fixture\n',
        encoding='utf-8',
    )
    return assets, resources, inv_source, frames_manifest, resources_manifest, runtime_path


class TestEngineMaturityUnification(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-unify-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _build_aoi_fixture(self, dest):
        dest.mkdir(parents=True, exist_ok=True)
        iph = reg_fx._build_aoi_iph(16, 12, _make_rgb_rows(16, 12, seed=11))
        (dest / 'Aoi.vfs').write_bytes(reg_fx._build_aoi_vfs([('tit_a00.iph', iph)]))
        (dest / 'bgm').mkdir()
        (dest / 'bgm' / 'theme.ogg').write_bytes(OGG_BYTES)
        return dest

    def _build_krkr_fixture(self, dest):
        dest.mkdir(parents=True, exist_ok=True)
        title_png = _make_png(24, 16, seed=23)
        (dest / 'data.xp3').write_bytes(reg_fx._build_krkr_xp3([
            ('bgimage/title.png', title_png),
            ('bgm/theme.ogg', OGG_BYTES),
        ]))
        return dest

    def _build_rgss3_fixture(self, dest):
        dest.mkdir(parents=True, exist_ok=True)
        title_png = _make_png(24, 16, seed=31)
        system_rvdata2 = b'\x04\x08' + rgss_fx.enc_object('RPG::System', [
            ('@game_title', rgss_fx.enc_str('TitleDemo')),
            ('@title1_name', rgss_fx.enc_str('TitleBG')),
        ])
        archive = rgss3_archive.build([
            ('Data/System.rvdata2', system_rvdata2),
            ('Graphics/Titles1/TitleBG.png', title_png),
            ('Audio/BGM/Theme.ogg', OGG_BYTES),
        ], version=3)
        (dest / 'Game.rgss3a').write_bytes(archive)
        (dest / 'Game.ini').write_text(
            '[Game]\nRTP=RPGVXAce\nTitle=TitleDemo\n', encoding='utf-8')
        return dest

    def _build_godot_fixture(self, dest):
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'project.godot').write_text(
            'config_version=5\n'
            '[application]\n'
            'config/name="GodotGateDemo"\n'
            'boot_splash/image="res://title.png"\n',
            encoding='utf-8',
        )
        (dest / 'title.png').write_bytes(_make_png(24, 16, seed=41))
        (dest / 'bgm.wav').write_bytes(WAV_BYTES)
        (dest / 'ui.ttf').write_bytes(TTF_BYTES)
        return dest

    def _build_rmmz_fixture(self, dest):
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'package.json').write_text('{"name":"rmmz-demo","main":"index.html"}', encoding='utf-8')
        (dest / 'index.html').write_text('<!doctype html><html><body></body></html>', encoding='utf-8')
        (dest / 'js').mkdir()
        (dest / 'js' / 'rmmz_core.js').write_text('// rmmz', encoding='utf-8')
        (dest / 'data').mkdir()
        (dest / 'data' / 'System.json').write_text(
            json.dumps({'gameTitle': 'DemoMZ', 'title1Name': 'Title1'}), encoding='utf-8')
        (dest / 'img' / 'titles1').mkdir(parents=True)
        (dest / 'img' / 'titles1' / 'Title1.png').write_bytes(_make_png(24, 16, seed=53))
        (dest / 'audio' / 'bgm').mkdir(parents=True)
        (dest / 'audio' / 'bgm' / 'Theme.ogg').write_bytes(OGG_BYTES)
        (dest / 'fonts').mkdir()
        (dest / 'fonts' / 'mplus.ttf').write_bytes(TTF_BYTES)
        return dest

    def _build_electron_fixture(self, dest):
        dest.mkdir(parents=True, exist_ok=True)
        title_png = _make_png(24, 16, seed=67)
        wv_fx.write_asar(dest / 'resources' / 'app.asar', {
            'package.json': json.dumps({'name': 'elec-demo', 'main': 'main.js'}),
            'index.html': '<!doctype html><html><body><img src="assets/title.png"></body></html>',
            'assets/title.png': title_png,
            'assets/bgm.ogg': OGG_BYTES,
            'assets/ui.ttf': TTF_BYTES,
        })
        return dest

    # ------------------------------------------------------------------ Anchor 1 (E2E)
    def test_carryover_and_mainline_engines_derive_expected_resources(self):
        expected_engines = {
            'aoi', 'pasture', 'artemis', 'bishop', 'willplus',
            'srpgstudio', 'qlie', 'krkr',
            'reallive', 'malie', 'siglus',
            'rgss1', 'rgss2', 'rgss3',
            'godot',
            'rmmv', 'rmmz', 'electron', 'nwjs',
        }
        self.assertTrue(
            expected_engines.issubset(set(render_evidence.DERIVED_RESOURCE_ENGINES)),
            sorted(expected_engines - set(render_evidence.DERIVED_RESOURCE_ENGINES)),
        )

        fixtures = (
            ('aoi', self._build_aoi_fixture(self.tmp / 'fx-aoi')),
            ('krkr', self._build_krkr_fixture(self.tmp / 'fx-krkr')),
            ('rgss3', self._build_rgss3_fixture(self.tmp / 'fx-rgss3')),
            ('godot', self._build_godot_fixture(self.tmp / 'fx-godot')),
            ('rmmz', self._build_rmmz_fixture(self.tmp / 'fx-rmmz')),
            ('electron', self._build_electron_fixture(self.tmp / 'fx-electron')),
        )

        bundles = {}
        for engine, game_dir in fixtures:
            with self.subTest(engine=engine):
                artifact_sha = hashlib.sha256(f'apk-{engine}'.encode('utf-8')).hexdigest()
                ev_dir = self.tmp / f'ev-{engine}'
                assets, resources, inv_source, frames_p, resources_p, runtime_p = (
                    _write_unified_evidence_bundle(engine, game_dir, ev_dir, artifact_sha)
                )
                self.assertEqual('available', assets['status'])
                self.assertEqual('derived', inv_source)
                self.assertEqual('derived', resources['inventory_source'])
                self.assertGreater(resources['inventory']['image']['count'], 0)
                self.assertEqual(
                    [],
                    pc2android.evaluate_render_evidence_bound(runtime_p, engine, ev_dir),
                )
                self.assertEqual(
                    [],
                    pc2android.evaluate_resource_evidence_bound(
                        runtime_p, engine, ev_dir, game_dir=game_dir),
                )
                bundles[engine] = (game_dir, ev_dir, frames_p, resources_p, runtime_p)

        # Tampered artifact_sha in frame manifest is rejected by evaluate_render_evidence_bound.
        rmmz_dir, rmmz_ev, rmmz_frames, rmmz_res, rmmz_runtime = bundles['rmmz']
        bad_sha_dir = self.tmp / 'ev-rmmz-bad-sha'
        shutil.copytree(rmmz_ev, bad_sha_dir)
        bad_frames = bad_sha_dir / 'delivery-frames-rmmz.tsv'
        bad_frames.write_text(
            bad_frames.read_text(encoding='utf-8').replace(
                hashlib.sha256(b'apk-rmmz').hexdigest(), '0' * 64),
            encoding='utf-8',
        )
        sha_blockers = pc2android.evaluate_render_evidence_bound(
            bad_sha_dir / 'runtime-evidence.tsv', 'rmmz', bad_sha_dir)
        self.assertTrue(sha_blockers, 'tampered artifact_sha was not rejected')

        # inventory_source=unavailable is rejected by both bound gates.
        bad_inv_dir = self.tmp / 'ev-rmmz-unavailable'
        shutil.copytree(rmmz_ev, bad_inv_dir)
        bad_res = bad_inv_dir / 'delivery-resources-rmmz.tsv'
        bad_res.write_text(
            bad_res.read_text(encoding='utf-8').replace(
                '# inventory_source=derived', '# inventory_source=unavailable'),
            encoding='utf-8',
        )
        self.assertTrue(
            pc2android.evaluate_render_evidence_bound(
                bad_inv_dir / 'runtime-evidence.tsv', 'rmmz', bad_inv_dir),
            'inventory_source=unavailable passed render gate',
        )
        self.assertTrue(
            pc2android.evaluate_resource_evidence_bound(
                bad_inv_dir / 'runtime-evidence.tsv', 'rmmz', bad_inv_dir, game_dir=rmmz_dir),
            'inventory_source=unavailable passed resource gate',
        )

        # Read-only spot checks on real local samples when present on this machine.
        if LOCAL_RMMZ_SAMPLE.is_dir():
            rmmz_assets = render_evidence.expected_assets('rmmz', LOCAL_RMMZ_SAMPLE)
            rmmz_resources = render_evidence.derive_expected_resources('rmmz', LOCAL_RMMZ_SAMPLE)
            self.assertEqual('available', rmmz_assets['status'])
            self.assertEqual('derived', rmmz_resources['inventory_source'])
            self.assertGreater(rmmz_resources['inventory']['image']['count'], 0)
        if LOCAL_ELECTRON_SAMPLE.is_dir():
            elec_assets = render_evidence.expected_assets('electron', LOCAL_ELECTRON_SAMPLE)
            elec_resources = render_evidence.derive_expected_resources('electron', LOCAL_ELECTRON_SAMPLE)
            self.assertEqual('available', elec_assets['status'])
            title_spec = elec_assets['assets']['title-background']
            self.assertTrue(
                title_spec['name'].endswith('Assets/Title_base.png'),
                title_spec['name'],
            )
            self.assertNotIn('AppIcon', title_spec['name'])
            self.assertEqual('webp', title_spec['kind'])
            self.assertEqual('derived', elec_resources['inventory_source'])
            self.assertGreater(elec_resources['inventory']['image']['count'], 0)

    # ------------------------------------------------------------------ Anchor 2
    def test_qlie_krkr_t3_zero_unadjudicated_open_census(self):
        self.assertEqual(ALL_ELEVEN_CRYSIRROR_ENGINES, tuple(pc2android.CRYSIRROR_CENSUS_ENGINES))
        self.assertEqual(ALL_ELEVEN_CRYSIRROR_ENGINES, tuple(open_census.MANAGED_ENGINES))

        crysirror_root = _crysirror_source_root()
        if crysirror_root is None:
            if os.environ.get('PC2ANDROID_CROSSREAD_REQUIRED'):
                self.fail('CrySirror checkout not found at CRYSIRROR_SOURCE or ~/.pc2android/crysirror')
        else:
            total_unadjudicated = 0
            for engine in ALL_ELEVEN_CRYSIRROR_ENGINES:
                with self.subTest(engine=engine):
                    report = open_census.scan_engine(crysirror_root, engine)
                    self.assertTrue(report['exists'], f'missing ledger for {engine}')
                    self.assertEqual([], report['errors'], f'census errors for {engine}: {report["errors"]}')
                    self.assertEqual(0, report['unadjudicated'])
                    self.assertEqual(0, open_census.unadjudicated(report))
                    total_unadjudicated += open_census.unadjudicated(report)
            self.assertEqual(0, total_unadjudicated)

        # Synthetic negative ledgers: Open row and tier_exempt claim both report > 0 unadjudicated.
        fake_root = self.tmp / 'fake-crysirror'
        open_crate = fake_root / 'crates' / 'crysirror-qlie'
        open_crate.mkdir(parents=True)
        (open_crate / 'open-ledger.tsv').write_text(
            'id\tsurface\tnative_status\tcategory\tevidence\n'
            'QLIE-OPEN-1\tFakeSurface\tOpen\tOpen\tcrates/crysirror-qlie/src/lib.rs:1\n',
            encoding='utf-8',
        )
        open_report = open_census.scan_engine(fake_root, 'qlie')
        self.assertGreater(open_census.unadjudicated(open_report), 0)
        self.assertTrue(open_report['errors'])

        exempt_crate = fake_root / 'crates' / 'crysirror-krkr'
        exempt_crate.mkdir(parents=True)
        (exempt_crate / 'open-ledger.tsv').write_text(
            'id\tsurface\tnative_status\tcategory\tevidence\n'
            'KRKR-1\tSurfaceA\tPartial\timplemented\tcrates/crysirror-krkr/src/lib.rs:1\n',
            encoding='utf-8',
        )
        (exempt_crate / 'tier_exempt.tsv').write_text('krkr\n', encoding='utf-8')
        exempt_report = open_census.scan_engine(fake_root, 'krkr')
        self.assertGreater(open_census.unadjudicated(exempt_report), 0)
        self.assertTrue(exempt_report['errors'])

        bad_steps_tsv = (
            'step\tdesc\tx\ty\tstatus\tnote\n'
            'open-census\tcensus\t0\t0\tpassed\tunadjudicated=1;single-layer\n'
            'open-census-exempt\tcensus\t0\t0\tpassed\tunadjudicated=0;tier_exempt\n'
        )
        self.assertEqual(2, len(pc2android.evaluate_delivery_steps_zero_open(bad_steps_tsv)))

        # Legacy parasitic QLIE source patch functions are absent from pc2android.py.
        tree = ast.parse(PC2ANDROID_SCRIPT.read_text(encoding='utf-8'))
        legacy_funcs = [
            node.name for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and 'patch_crysirror_qlie' in node.name
        ]
        self.assertEqual([], legacy_funcs)
        self.assertEqual([], [name for name in dir(pc2android) if 'patch_crysirror_qlie' in name])

        # Artemis fingerprint dynamically discovers 2-volume and 5-volume archive sets.
        art_two = self.tmp / 'artemis-2'
        art_two.mkdir()
        (art_two / 'root.pfs').write_bytes(b'pf8-vol-base')
        (art_two / 'root.pfs.000').write_bytes(b'pf8-vol-000')
        fp_two = localization_adapters._artemis_fingerprint(art_two)
        self.assertRegex(fp_two, r'^artemis:[0-9a-f]{64}$')

        art_five = self.tmp / 'artemis-5'
        art_five.mkdir()
        (art_five / 'root.pfs').write_bytes(b'pf8-vol-base')
        for idx in range(4):
            (art_five / f'root.pfs.{idx:03d}').write_bytes(f'pf8-vol-{idx:03d}'.encode('ascii'))
        fp_five = localization_adapters._artemis_fingerprint(art_five)
        self.assertRegex(fp_five, r'^artemis:[0-9a-f]{64}$')
        self.assertNotEqual(fp_two, fp_five)
        self.assertEqual(fp_five, localization_adapters._artemis_fingerprint(art_five))

    # ------------------------------------------------------------------ Anchor 3
    def test_t3_rgss_godot_adapters_and_studio_options_unified(self):
        for t3 in ('reallive', 'malie', 'siglus'):
            adapter = localization_adapters.adapter_for('crysirror', localization_engine=t3)
            self.assertIsNotNone(adapter)
            self.assertEqual(t3, adapter.name)
            self.assertTrue(adapter.can_extract)
            self.assertEqual(
                t3,
                pc2android.ensure_hymt3_engine_supported('crysirror', localization_engine=t3),
            )
            opt_ids = {
                opt['id'] for opt in studio_options.build_options({
                    'engine': 'crysirror',
                    'localization_engine': t3,
                })
            }
            self.assertIn('localization', opt_ids)
            self.assertIn('target_lang', opt_ids)

        krkr_adapter = localization_adapters.adapter_for('crysirror', localization_engine='krkr')
        self.assertIs(krkr_adapter, localization_adapters._KRKR)
        self.assertTrue(krkr_adapter.can_extract)
        self.assertNotIn('krkr', localization_adapters._PACK)
        self.assertEqual(
            'krkr',
            pc2android.ensure_hymt3_engine_supported('crysirror', localization_engine='krkr'),
        )

        for rgss in ('rgss1', 'rgss2', 'rgss3'):
            adapter = localization_adapters.adapter_for(rgss)
            self.assertIsNotNone(adapter)
            self.assertEqual(rgss, adapter.name)
            self.assertTrue(adapter.can_extract)
            self.assertEqual(rgss, pc2android.ensure_hymt3_engine_supported(rgss))
            opt_ids = {opt['id'] for opt in studio_options.build_options({'engine': rgss})}
            self.assertTrue({'cheat', 'localization', 'target_lang'}.issubset(opt_ids))

        godot_adapter = localization_adapters.adapter_for('godot')
        self.assertIsNotNone(godot_adapter)
        self.assertEqual('godot', godot_adapter.name)
        self.assertTrue(godot_adapter.can_extract)
        self.assertEqual('godot', pc2android.ensure_hymt3_engine_supported('godot'))
        godot_opts = {opt['id'] for opt in studio_options.build_options({'engine': 'godot'})}
        self.assertTrue({'localization', 'target_lang'}.issubset(godot_opts))

        for unsupported in ('nwjs', 'electron', 'windows', 'unknown'):
            with self.subTest(unsupported=unsupported):
                with self.assertRaises(pc2android.LocalizationEngineError):
                    pc2android.ensure_hymt3_engine_supported(unsupported)

        # Zero-mock RGSS1/2/3 extract and apply roundtrip.
        rgss_specs = (
            ('rgss1', 'Game.rgssad', 'Data/Map001.rxdata', 1),
            ('rgss2', 'Game.rgss2a', 'Data/Map001.rvdata', 1),
            ('rgss3', 'Game.rgss3a', 'Data/Map001.rvdata2', 3),
        )
        for engine, archive_name, map_rel, version in rgss_specs:
            with self.subTest(rgss_roundtrip=engine):
                src = self.tmp / f'src-{engine}'
                src.mkdir()
                map_blob = rgss_fx.make_map_rvdata([
                    (401, rgss_fx.enc_array([rgss_fx.enc_str('こんにちは')])),
                ])
                (src / archive_name).write_bytes(
                    rgss3_archive.build([(map_rel, map_blob)], version=version))
                before = _hash_tree(src)
                adapter = localization_adapters.adapter_for(engine)
                table = adapter.extract(src)
                self.assertGreater(len(table.entries), 0)
                filled = table.fill_by_source({'こんにちは': '你好'})
                self.assertEqual(1, filled)
                staged = self.tmp / f'staged-{engine}'
                shutil.copytree(src, staged)
                report = adapter.apply(staged, table)
                self.assertGreater(report['applied'], 0)
                self.assertEqual(before, _hash_tree(src))
                re_extracted = [entry.source for entry in adapter.extract(staged).entries]
                self.assertIn('你好', re_extracted)

        # Zero-mock Godot 3, Godot 4 and Godot C# extract and apply roundtrip.
        godot_cases = (
            ('godot3', 'config_version=4\n[application]\nconfig/name="G3"\n',
             'main.gd', 'extends Node\nfunc _ready():\n\tprint(tr("こんにちは"))\n'),
            ('godot4', 'config_version=5\n[application]\nconfig/name="G4"\n',
             'main.gd', 'extends Node\nfunc _ready():\n\tprint(tr("こんにちは"))\n'),
            ('godot-csharp', 'config_version=5\n[application]\nconfig/name="GCS"\n',
             'Main.cs', 'using Godot;\npublic partial class Main : Node {\n'
                        '  public void Go() { GD.Print(Tr("こんにちは")); }\n}\n'),
        )
        for label, proj_text, code_name, code_text in godot_cases:
            with self.subTest(godot_roundtrip=label):
                src = self.tmp / f'src-{label}'
                src.mkdir()
                (src / 'project.godot').write_text(proj_text, encoding='utf-8')
                (src / code_name).write_text(code_text, encoding='utf-8')
                if label == 'godot-csharp':
                    (src / 'Demo.csproj').write_text(
                        '<Project Sdk="Godot.NET.Sdk/4.3.0"></Project>\n', encoding='utf-8')
                before = _hash_tree(src)
                table = godot_adapter.extract(src)
                self.assertGreater(len(table.entries), 0)
                self.assertGreater(table.fill_by_source({'こんにちは': '你好'}), 0)
                staged = self.tmp / f'staged-{label}'
                shutil.copytree(src, staged)
                report = godot_adapter.apply(staged, table)
                self.assertGreater(report['rows'], 0)
                self.assertTrue(report['registered'])
                self.assertEqual(before, _hash_tree(src))
                po_path = Path(report['po_path'])
                self.assertTrue(po_path.is_file())
                self.assertIn('msgstr "你好"', po_path.read_text(encoding='utf-8'))

    # ------------------------------------------------------------------ Anchor 4
    def test_nwjs_electron_preflight_native_addon_block_and_engine_tier_catalog(self):
        self.assertEqual('generic', webview_preflight.select_webview_preflight_mode('nwjs'))
        self.assertEqual('generic', webview_preflight.select_webview_preflight_mode('electron'))
        self.assertEqual('rpgm', webview_preflight.select_webview_preflight_mode('rmmz'))
        self.assertEqual('rpgm', webview_preflight.select_webview_preflight_mode('rmmv'))

        # Native addon fixtures across NW.js and Electron are blocked end to end.
        bad_cases = []

        nwjs_node = self.tmp / 'bad-nwjs-node'
        nwjs_node.mkdir()
        (nwjs_node / 'package.json').write_text(
            json.dumps({'name': 'nw-bad', 'main': 'index.html', 'dependencies': {'ffi-napi': '^4.0.0'}}),
            encoding='utf-8',
        )
        (nwjs_node / 'index.html').write_text('<html></html>', encoding='utf-8')
        (nwjs_node / 'addon.node').write_bytes(b'\x7fELF-fake-node')
        bad_cases.append(('nwjs', nwjs_node))

        elec_native = self.tmp / 'bad-electron-native'
        elec_native.mkdir()
        wv_fx.write_asar(elec_native / 'resources' / 'app.asar', {
            'package.json': json.dumps({'name': 'el-bad', 'main': 'main.js',
                                        'dependencies': {'greenworks': '^0.14.0'}}),
            'index.html': '<html></html>',
            'native/custom_helper.dll': b'MZ-fake-dll',
        })
        bad_cases.append(('electron', elec_native))

        for engine, fixture in bad_cases:
            with self.subTest(blocked_fixture=fixture.name):
                insp = pc2android.studio_inspect(fixture)
                self.assertEqual(engine, insp['engine'])
                self.assertTrue(insp['native_addons']['blocked'])
                self.assertTrue(insp['problems'])

                out_dir = self.tmp / f'out-{fixture.name}'
                args = pc2android.parse_args([
                    '--source', str(fixture),
                    '--out', str(out_dir),
                    '--dry-run',
                    '--localization-source', 'none',
                ])
                with self.assertRaises(webview_preflight.WebViewNativeAddonError):
                    with contextlib.redirect_stdout(io.StringIO()):
                        pc2android.run_pipeline(args)
                self.assertEqual([], list(out_dir.glob('*.apk')) if out_dir.exists() else [])

                preflight_args = types.SimpleNamespace(source=fixture, browser=None)
                with self.assertRaises(webview_preflight.WebViewNativeAddonError):
                    pc2android.preflight_apk(
                        preflight_args,
                        self.tmp / f'dummy-{fixture.name}.apk',
                        fixture,
                        self.tmp / f'report-{fixture.name}',
                        engine,
                    )

        # Clean single app.asar and multi Data/resources/{base,app}.asar with allowlisted Data/ffmpeg.dll pass.
        clean_single = self.tmp / 'clean-electron-single'
        wv_fx.write_asar(clean_single / 'resources' / 'app.asar', {
            'package.json': json.dumps({'name': 'clean-single', 'main': 'main.js'}),
            'index.html': '<!doctype html><html><head></head><body>OK</body></html>',
        })
        self.assertFalse(webview_preflight.scan_webview_native_addons(clean_single)['blocked'])
        staged_single = self.tmp / 'staged-single'
        pc2android.stage_electron(clean_single, staged_single)
        self.assertTrue((staged_single / 'app.asar' / 'index.html').is_file())

        clean_multi = self.tmp / 'clean-electron-multi'
        (clean_multi / 'Data').mkdir(parents=True)
        (clean_multi / 'Data' / 'ffmpeg.dll').write_bytes(b'MZ-ffmpeg-allowlisted')
        wv_fx.write_asar(clean_multi / 'Data' / 'resources' / 'base.asar', {
            'package.json': json.dumps({'name': 'clean-base', 'main': 'main.js'}),
            'GameMain.html': '<!doctype html><html><head></head><body>OK</body></html>',
        })
        wv_fx.write_asar(clean_multi / 'Data' / 'resources' / 'app.asar', {
            'package.json': json.dumps({'name': 'clean-app', 'main': 'main.js'}),
            'Assets/ui.json': '{}',
        })
        insp_multi = pc2android.studio_inspect(clean_multi)
        self.assertEqual('electron', insp_multi['engine'])
        self.assertFalse(insp_multi['native_addons']['blocked'])
        self.assertEqual([], insp_multi['problems'])
        staged_multi = self.tmp / 'staged-multi'
        pc2android.stage_electron(clean_multi, staged_multi)
        self.assertTrue((staged_multi / 'base.asar' / 'GameMain.html').is_file())
        self.assertTrue((staged_multi / 'app.asar' / 'Assets' / 'ui.json').is_file())
        self.assertFalse((staged_multi / 'Data').exists())

        # --list-engines CLI matches engine_tiers.list_engine_tiers() and L1 passthrough is never Tier 1.
        proc_json = subprocess.run(
            [sys.executable, str(PC2ANDROID_SCRIPT), '--list-engines', '--json'],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(0, proc_json.returncode, proc_json.stderr)
        payload = json.loads(proc_json.stdout)
        expected_payload = json.loads(json.dumps(engine_tiers.list_engine_tiers()))
        self.assertEqual(expected_payload, payload)

        proc_text = subprocess.run(
            [sys.executable, str(PC2ANDROID_SCRIPT), '--list-engines'],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(0, proc_text.returncode, proc_text.stderr)
        for label in ('Tier 1:', 'Tier 2:', 'Tier 3:', 'L0:'):
            self.assertIn(label, proc_text.stdout)

        insp_clean = pc2android.studio_inspect(clean_single)
        self.assertEqual('Tier 2', insp_clean['support_tier']['tier'])

        tier3_entries = engine_tiers.list_engine_tiers('Tier 3')
        self.assertGreater(len(tier3_entries), 0)
        for record in tier3_entries:
            self.assertEqual('Tier 3', record['tier'])
            self.assertNotEqual('Tier 1', record['tier'])
            self.assertEqual('experimental-passthrough', record['maturity'])


if __name__ == '__main__':
    unittest.main()

"""Zero-mock anchors for engine tiers CLI, studio_inspect.support_tier and WebView unified gate (leaf 06.2).

Positive / E2E anchor:
  TestEngineTiers.test_engine_tier_catalog_cli_and_webview_unified_gate
Negative / Failure / Recovery anchor:
  TestEngineTiers.test_l1_passthrough_not_labeled_tier1
Consumer anchor: skills/pc2android/scripts/pc2android.py#studio_inspect
"""
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import engine_tiers  # noqa: E402
import pc2android  # noqa: E402
import render_evidence  # noqa: E402

PC2ANDROID_SCRIPT = SCRIPTS / 'pc2android.py'
LOCAL_RMMZ_SAMPLE = Path('/Users/pengweiye/Downloads/影堕')
LOCAL_ELECTRON_SAMPLE = Path('/Users/pengweiye/Downloads/苦甜终末')


def _make_rgb_bytes(width=16, height=12, seed=40):
    rgb = bytearray()
    for y in range(height):
        for x in range(width):
            rgb.extend((
                (x * 255) // max(1, width - 1),
                (y * 255) // max(1, height - 1),
                (seed + ((x + y) % 2) * 180) % 256,
            ))
    return bytes(rgb)


def _make_png(width=16, height=12, seed=40):
    return render_evidence._encode_png_rgb(
        width, height, _make_rgb_bytes(width, height, seed))


def _make_webp(width=160, height=90, seed=40):
    from PIL import Image
    rgb = _make_rgb_bytes(width, height, seed)
    buf = io.BytesIO()
    Image.frombytes('RGB', (width, height), rgb).save(buf, format='WEBP', quality=90)
    return buf.getvalue()


def _encrypt_rpgm_image(raw, key_hex):
    key = bytes.fromhex(key_hex)
    head = bytes(raw[i] ^ key[i] for i in range(16))
    return b'RPGMV\x00\x00\x00\x00\x03\x01\x00\x00\x00\x00\x00' + head + raw[16:]


def _write_raw_asar(path, tree, payload=b''):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    header_json = json.dumps({'files': tree}, separators=(',', ':')).encode('utf-8')
    pad = (4 - (len(header_json) % 4)) % 4
    header_pickle = (
        struct.pack('<II', 4 + len(header_json) + pad, len(header_json))
        + header_json + b'\x00' * pad
    )
    size_pickle = struct.pack('<II', 4, len(header_pickle))
    path.write_bytes(size_pickle + header_pickle + bytes(payload))


def _write_asar(path, files):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tree = {}
    payload = bytearray()
    for name in sorted(files):
        data = files[name]
        if isinstance(data, str):
            data = data.encode('utf-8')
        elif isinstance(data, dict):
            data = json.dumps(data, separators=(',', ':')).encode('utf-8')
        parts = name.split('/')
        node = tree
        for part in parts[:-1]:
            node = node.setdefault(part, {'files': {}})['files']
        node[parts[-1]] = {'size': len(data), 'offset': str(len(payload))}
        payload.extend(data)
    _write_raw_asar(path, tree, payload)


def _sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().lower()


def _snapshot_tree_stat(root):
    entries = []
    for current, dirs, files in os.walk(root):
        dirs.sort()
        cur = Path(current)
        for name in sorted(files):
            item = cur / name
            if item.is_symlink():
                continue
            try:
                st = item.stat()
            except OSError:
                continue
            entries.append((item.relative_to(root).as_posix(), st.st_size, st.st_mtime_ns))
    return entries


def _write_unified_tsv_bundle(
        engine, game_dir, apk_path, ev_dir, *, installed_sha=None, title_frame_bytes=None):
    ev_dir = Path(ev_dir)
    ev_dir.mkdir(parents=True, exist_ok=True)
    apk_sha = _sha256_file(apk_path)
    inst_sha = installed_sha or apk_sha
    assets = render_evidence.expected_assets(engine, game_dir)
    derived = render_evidence.derive_expected_resources(engine, game_dir)
    title_spec = assets['assets']['title-background']
    title_frame = ev_dir / f'{engine}-title.png'
    title_frame.write_bytes(
        title_frame_bytes if title_frame_bytes is not None else title_spec['bytes'])
    play_frame = ev_dir / f'{engine}-play.png'
    play_frame.write_bytes(_make_png(width=18, height=12, seed=130))
    title_verdict, title_score, _ = render_evidence.evaluate_frame(
        engine, 'title', title_frame, expected=assets)
    play_verdict, play_score, _ = render_evidence.evaluate_frame(
        engine, 'play-scene', play_frame, expected=assets)
    frame_rows = [
        {
            'engine': engine, 'step': 'title', 'frame': title_frame.name,
            'sha256': _sha256_file(title_frame), 'asset': 'title-background',
            'score': round(float(title_score), 4), 'verdict': title_verdict,
        },
        {
            'engine': engine, 'step': 'play-scene', 'frame': play_frame.name,
            'sha256': _sha256_file(play_frame), 'asset': 'visible',
            'score': round(float(play_score), 4), 'verdict': play_verdict,
        },
    ]
    frames_tsv = render_evidence.write_frames_manifest(
        ev_dir / f'delivery-frames-{engine}.tsv', frame_rows,
        engine=engine, artifact_sha=apk_sha)
    observations = {
        'frames': frame_rows,
        'audio': {'records': [{'non_silent': True, 'open_error': ''}], 'errors': []},
        'translation': [{
            'step': 'translate-title', 'state': 'passed',
            'counts': {'matched': 1, 'missed': 0, 'missing_glyphs': 0},
        }],
        'video': [],
        'substitutions': [],
    }
    resource_rows, inv_source = render_evidence.build_resource_manifest_rows(
        engine, derived, observations)
    resources_tsv = render_evidence.write_resources_manifest(
        ev_dir / f'delivery-resources-{engine}.tsv', resource_rows,
        engine=engine, artifact_sha=apk_sha, inventory_source=inv_source)
    manifest = ev_dir / 'runtime-evidence.tsv'
    manifest.write_text(
        'engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\t'
        'engine_gaps\tverdict\tnotes\n'
        f"{engine}\t{'b' * 64}\t{apk_sha}\t{inst_sha}\tnon-silent\t0\tpass\t"
        f'synthetic_fixture\n',
        encoding='utf-8')
    return {
        'assets': assets,
        'derived': derived,
        'inv_source': inv_source,
        'apk_sha': apk_sha,
        'frames_tsv': frames_tsv,
        'resources_tsv': resources_tsv,
        'manifest': manifest,
    }


class TestEngineTiers(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-engine-tiers-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _run_cli(self, *cli_args):
        return subprocess.run(
            [sys.executable, str(PC2ANDROID_SCRIPT), *cli_args],
            capture_output=True, text=True, check=False,
        )

    def _build_rmmv_fixture(self, target, key_hex='0123456789abcdef0123456789abcdef'):
        for sub in ('www/data', 'www/js', 'www/img/titles1', 'www/audio/bgm', 'www/fonts'):
            (target / sub).mkdir(parents=True, exist_ok=True)
        (target / 'www/index.html').write_text('<html></html>', encoding='utf-8')
        (target / 'www/js/rpg_core.js').write_text('// rmmv\n', encoding='utf-8')
        (target / 'www/data/System.json').write_text(json.dumps({
            'gameTitle': 'MVTitle', 'title1Name': 'Castle',
            'hasEncryptedImages': True, 'encryptionKey': key_hex,
        }), encoding='utf-8')
        (target / 'www/img/titles1/Castle.rpgmvp').write_bytes(
            _encrypt_rpgm_image(_make_png(seed=25), key_hex))
        (target / 'www/audio/bgm/theme.rpgmvo').write_bytes(b'RPGMV' + b'\x00' * 24)
        (target / 'www/fonts/game.ttf').write_bytes(b'\x00\x01\x00\x00' + b'\x00' * 32)
        return target

    def _build_rmmz_fixture(self, target, key_hex='abcdef0123456789abcdef0123456789'):
        for sub in ('data', 'js', 'img/titles1', 'audio/bgm', 'fonts'):
            (target / sub).mkdir(parents=True, exist_ok=True)
        (target / 'index.html').write_text('<html></html>', encoding='utf-8')
        (target / 'js/rmmz_core.js').write_text('// rmmz\n', encoding='utf-8')
        (target / 'data/System.json').write_text(json.dumps({
            'gameTitle': 'MZTitle', 'title1Name': 'Title1',
            'hasEncryptedImages': True, 'encryptionKey': key_hex,
        }), encoding='utf-8')
        (target / 'img/titles1/Title1.png_').write_bytes(
            _encrypt_rpgm_image(_make_png(seed=55), key_hex))
        (target / 'audio/bgm/bgm1.ogg_').write_bytes(b'RPGMV' + b'\x00' * 24)
        (target / 'fonts/ui.woff2').write_bytes(b'wOF2' + b'\x00' * 32)
        return target

    def _build_single_asar_electron(self, target):
        _write_asar(target / 'resources/app.asar', {
            'package.json': {'name': 'single-elec', 'main': 'main.js'},
            'main.js': "win.loadFile('dist/index.html');\n",
            'dist/index.html': '<html><body><img src="art/cover.png"></body></html>',
            'dist/art/cover.png': _make_png(seed=80),
            'dist/audio/bgm.ogg': b'OggS' + b'\x00' * 24,
            'dist/fonts/ui.otf': b'OTTO' + b'\x00' * 32,
        })
        return target

    def _build_multi_asar_electron(self, target):
        _write_asar(target / 'Data/resources/base.asar', {
            'package.json': {'name': 'base', 'main': 'base.js'},
            'Assets/title_bg.png': _make_png(seed=110),
            'Assets/Audio/theme.mp3': b'ID3' + b'\x00' * 24,
            'Assets/Fonts/ui.ttf': b'\x00\x01\x00\x00' + b'\x00' * 32,
        })
        _write_asar(target / 'Data/resources/app.asar', {
            'package.json': {'name': 'overlay', 'main': 'electron-main.cjs'},
            'electron-main.cjs': "win.loadFile('GameMain.html');\n",
            'GameMain.html': '<html><head></head><body>__BSE_APP_DIR__</body></html>',
        })
        return target

    def test_engine_tier_catalog_cli_and_webview_unified_gate(self):
        # 1. Direct authoritative catalog check (entry_symbol=list_engine_tiers).
        catalog = engine_tiers.list_engine_tiers()
        self.assertTrue(catalog)
        self.assertEqual({'Tier 1', 'Tier 2', 'Tier 3', 'L0'}, {item['tier'] for item in catalog})
        required_keys = {
            'id', 'name', 'tier', 'maturity', 'backend',
            'localization', 'delivery_gate', 'signatures', 'notes',
        }
        for record in catalog:
            self.assertTrue(required_keys <= set(record.keys()), record)

        # 2. Real CLI subprocess execution without --source.
        text_proc = self._run_cli('--list-engines')
        self.assertEqual(0, text_proc.returncode, text_proc.stderr)
        for header in ('Tier 1:', 'Tier 2:', 'Tier 3:', 'L0:'):
            self.assertIn(header, text_proc.stdout)
        for marker in ('rmmz', 'electron', 'nwjs', 'godot', 'bgi', 'unity', 'webview_native_addon'):
            self.assertIn(marker, text_proc.stdout)

        json_proc = self._run_cli('--list-engines', '--json')
        self.assertEqual(0, json_proc.returncode, json_proc.stderr)
        parsed_all = json.loads(json_proc.stdout)
        self.assertEqual([r['id'] for r in catalog], [r['id'] for r in parsed_all])
        self.assertEqual([r['tier'] for r in catalog], [r['tier'] for r in parsed_all])

        for tier_label in ('Tier 1', 'Tier 2', 'Tier 3', 'L0'):
            filtered = self._run_cli('--list-engines', '--tier', tier_label, '--json')
            self.assertEqual(0, filtered.returncode, filtered.stderr)
            rows = json.loads(filtered.stdout)
            expected = engine_tiers.list_engine_tiers(tier_label)
            self.assertEqual([r['id'] for r in expected], [r['id'] for r in rows])
            self.assertTrue(all(r['tier'] == tier_label for r in rows))

        # 3. studio_inspect.support_tier across Tier 1 / Tier 2 / Tier 3 / L0 fixtures.
        rmmv = self._build_rmmv_fixture(self.tmp / 'rmmv')
        rmmz = self._build_rmmz_fixture(self.tmp / 'rmmz')
        elec_single = self._build_single_asar_electron(self.tmp / 'elec-single')
        elec_multi = self._build_multi_asar_electron(self.tmp / 'elec-multi')

        nwjs = self.tmp / 'nwjs'
        nwjs.mkdir()
        (nwjs / 'package.json').write_text(json.dumps({'name': 'nw'}), encoding='utf-8')
        (nwjs / 'index.html').write_text('<html></html>', encoding='utf-8')

        godot = self.tmp / 'godot'
        godot.mkdir()
        (godot / 'project.godot').write_text(
            'config_version=5\n[application]\nconfig/name="G"\n', encoding='utf-8')

        rgss3 = self.tmp / 'rgss3'
        (rgss3 / 'Data').mkdir(parents=True)
        (rgss3 / 'Game.ini').write_bytes(b'[Game]\r\nLibrary=System\\RGSS301.dll\r\n')
        (rgss3 / 'Game.rgss3a').write_bytes(b'RGSSAD\x03\x00\x00\x00' + bytes(16))

        qlie = self.tmp / 'qlie'
        (qlie / 'GameData').mkdir(parents=True)
        (qlie / 'GameData/data0.pack').write_bytes(b'FilePackVer3.0\x00\x00')

        krkr = self.tmp / 'krkr'
        krkr.mkdir()
        (krkr / 'data.xp3').write_bytes(b'XP3\r\n \n\x1a\x8bg\x01')
        (krkr / 'game.exe').write_bytes(b'MZ' + bytes(16))

        aoi = self.tmp / 'aoi'
        aoi.mkdir()
        (aoi / 'AGS.dll').write_bytes(b'MZ')
        (aoi / 'data.vfs').write_bytes(b'VF')

        reallive = self.tmp / 'reallive'
        reallive.mkdir()
        (reallive / 'Gameexe.ini').write_text('#CAPTION="RL"\n', encoding='utf-8')
        (reallive / 'Seen.txt').write_bytes(b'seen')

        malie = self.tmp / 'malie'
        malie.mkdir()
        (malie / 'malie.ini').write_text('[malie]\n', encoding='utf-8')
        (malie / 'data1.dat').write_bytes(b'malie')

        siglus = self.tmp / 'siglus'
        siglus.mkdir()
        (siglus / 'Gameexe.dat').write_bytes(b'siglus')

        bgi = self.tmp / 'bgi'
        bgi.mkdir()
        (bgi / 'system.arc').write_bytes(b'PackFile')

        win_native = self.tmp / 'win-native'
        win_native.mkdir()
        (win_native / 'Game.exe').write_bytes(b'MZ')

        tier_cases = (
            (rmmv, 'rmmv', 'Tier 1', 'production'),
            (rmmz, 'rmmz', 'Tier 1', 'production'),
            (rgss3, 'rgss3', 'Tier 1', 'production'),
            (godot, 'godot', 'Tier 1', 'production'),
            (qlie, 'qlie', 'Tier 1', 'production'),
            (krkr, 'krkr', 'Tier 1', 'production'),
            (aoi, 'aoi', 'Tier 1', 'production'),
            (elec_single, 'electron', 'Tier 2', 'conditional'),
            (elec_multi, 'electron', 'Tier 2', 'conditional'),
            (nwjs, 'nwjs', 'Tier 2', 'conditional'),
            (reallive, 'reallive', 'Tier 2', 'conditional'),
            (malie, 'malie', 'Tier 2', 'conditional'),
            (siglus, 'siglus', 'Tier 2', 'conditional'),
            (bgi, 'bgi', 'Tier 3', 'experimental-passthrough'),
            (win_native, 'windows', 'L0', 'unsupported'),
        )
        for folder, expected_id, expected_tier, expected_maturity in tier_cases:
            with self.subTest(inspect_tier=folder.name):
                payload = pc2android.studio_inspect(str(folder))
                st = payload['support_tier']
                self.assertEqual(expected_id, st['id'])
                self.assertEqual(expected_tier, st['tier'])
                self.assertEqual(expected_maturity, st['maturity'])

        # 4. Zero-mock WebView unified TSV gate + APK rebind idempotence & old SHA rejection.
        gate_cases = (
            ('rmmv', rmmv, 'img/titles1/Castle.rpgmvp'),
            ('rmmz', rmmz, 'img/titles1/Title1.png_'),
            ('electron', elec_single, 'resources/app.asar!dist/art/cover.png'),
            ('electron', elec_multi, 'Data/resources/base.asar!Assets/title_bg.png'),
        )
        for index, (engine, game_dir, expected_title) in enumerate(gate_cases):
            with self.subTest(unified_gate=f'{engine}-{index}'):
                apk_v1 = self.tmp / f'{engine}-{index}-v1.apk'
                apk_v1.write_bytes(f'{engine}-{index}-v1'.encode('utf-8'))
                ev_dir = self.tmp / f'ev-{engine}-{index}'
                bundle_v1 = _write_unified_tsv_bundle(engine, game_dir, apk_v1, ev_dir)
                self.assertEqual('derived', bundle_v1['inv_source'])
                self.assertEqual(
                    expected_title,
                    bundle_v1['derived']['key_resources']['title-background'])
                self.assertEqual(
                    [],
                    pc2android.evaluate_render_evidence_bound(
                        bundle_v1['manifest'], engine, ev_dir))
                self.assertEqual(
                    [],
                    pc2android.evaluate_resource_evidence_bound(
                        bundle_v1['manifest'], engine, ev_dir, game_dir=game_dir))

                # Rebind to a new APK: old SHA fails, rebound new SHA passes.
                apk_v2 = self.tmp / f'{engine}-{index}-v2.apk'
                apk_v2.write_bytes(f'{engine}-{index}-v2'.encode('utf-8'))
                sha_v2 = _sha256_file(apk_v2)
                self.assertTrue(render_evidence.verify_frames_manifest(
                    bundle_v1['frames_tsv'], engine, artifact_sha=sha_v2))
                self.assertTrue(render_evidence.verify_resource_manifest(
                    bundle_v1['resources_tsv'], engine, artifact_sha=sha_v2, game_dir=game_dir))
                bundle_v2 = _write_unified_tsv_bundle(engine, game_dir, apk_v2, ev_dir)
                self.assertEqual(sha_v2, bundle_v2['apk_sha'])
                self.assertEqual(
                    [],
                    pc2android.evaluate_render_evidence_bound(
                        bundle_v2['manifest'], engine, ev_dir))
                self.assertEqual(
                    [],
                    pc2android.evaluate_resource_evidence_bound(
                        bundle_v2['manifest'], engine, ev_dir, game_dir=game_dir))

        # Duplicate root app.asar next to Data/resources/app.asar deduplicates resources.
        dup_elec = self._build_multi_asar_electron(self.tmp / 'elec-dup-asar')
        _write_asar(dup_elec / 'Data/resources/app.asar', {
            'package.json': {'name': 'overlay', 'main': 'electron-main.cjs'},
            'electron-main.cjs': "win.loadFile('GameMain.html');\n",
            'GameMain.html': '<html><head></head><body>__BSE_APP_DIR__</body></html>',
            'Assets/i18n/fonts/Noto.otf': b'OTTO' + b'\x00' * 32,
        })
        _write_asar(dup_elec / 'app.asar', {
            'package.json': {'name': 'overlay', 'main': 'electron-main.cjs'},
            'electron-main.cjs': "win.loadFile('GameMain.html');\n",
            'GameMain.html': '<html><head></head><body>__BSE_APP_DIR__</body></html>',
            'Assets/i18n/fonts/Noto.otf': b'OTTO' + b'\x00' * 32,
        })
        dup_res = render_evidence.derive_expected_resources('electron', dup_elec)
        self.assertEqual(2, dup_res['inventory']['font']['count'])

        # WebP title image (pseudo-.png & .webp) and AppIcon exclusion checks.
        webp_elec = self.tmp / 'elec-webp-title'
        title_webp = _make_webp(width=160, height=90, seed=42)
        title_png_frame = _make_png(width=160, height=90, seed=42)
        cover_webp = _make_webp(width=180, height=100, seed=99)
        app_icon_png = _make_png(width=200, height=200, seed=15)
        _write_asar(webp_elec / 'Data/resources/base.asar', {
            'package.json': {'name': 'webp-base', 'main': 'base.js'},
            'Assets/Title_base.png': title_webp,
            'Assets/cover.webp': cover_webp,
            'Assets/AppIcon_512x512.png': app_icon_png,
            'Assets/Audio/theme.ogg': b'OggS' + b'\x00' * 24,
            'Assets/Fonts/ui.ttf': b'\x00\x01\x00\x00' + b'\x00' * 32,
        })
        _write_asar(webp_elec / 'Data/resources/app.asar', {
            'package.json': {'name': 'webp-overlay', 'main': 'electron-main.cjs'},
            'electron-main.cjs': "win.loadFile('GameMain.html');\n",
            'GameMain.html': '<html><head></head><body></body></html>',
        })
        webp_assets = render_evidence.expected_assets('electron', webp_elec)
        webp_title = webp_assets['assets']['title-background']
        self.assertTrue(webp_title['name'].endswith('Assets/Title_base.png'), webp_title['name'])
        self.assertNotIn('AppIcon_512x512.png', webp_title['name'])
        self.assertEqual('webp', webp_title['kind'])
        self.assertEqual((160, 90), tuple(webp_title['size']))

        webp_ev = self.tmp / 'ev-elec-webp'
        webp_ev.mkdir(parents=True, exist_ok=True)
        captured_png = webp_ev / 'captured-title.png'
        captured_png.write_bytes(title_png_frame)
        matched = render_evidence.match_asset(captured_png, webp_title['bytes'])
        self.assertTrue(matched['passed'], matched)
        self.assertGreaterEqual(matched['score'], 0.45)

        webp_apk = self.tmp / 'elec-webp-v1.apk'
        webp_apk.write_bytes(b'elec-webp-v1')
        webp_bundle = _write_unified_tsv_bundle(
            'electron', webp_elec, webp_apk, webp_ev,
            title_frame_bytes=title_png_frame)
        self.assertEqual(
            [],
            pc2android.evaluate_render_evidence_bound(
                webp_bundle['manifest'], 'electron', webp_ev))
        self.assertEqual(
            [],
            pc2android.evaluate_resource_evidence_bound(
                webp_bundle['manifest'], 'electron', webp_ev, game_dir=webp_elec))

        # Dedicated .webp title fixtures for Electron and RMMZ.
        elec_webp_only = self.tmp / 'elec-webp-only'
        _write_asar(elec_webp_only / 'resources/app.asar', {
            'package.json': {'name': 'webp-only', 'main': 'main.js'},
            'main.js': "win.loadFile('index.html');\n",
            'index.html': '<html><body></body></html>',
            'img/title.webp': _make_webp(width=128, height=72, seed=77),
            'audio/bgm.ogg': b'OggS' + b'\x00' * 24,
        })
        elec_wo_assets = render_evidence.expected_assets('electron', elec_webp_only)
        elec_wo_title = elec_wo_assets['assets']['title-background']
        self.assertTrue(elec_wo_title['name'].endswith('img/title.webp'), elec_wo_title['name'])
        self.assertEqual('webp', elec_wo_title['kind'])
        self.assertEqual((128, 72), tuple(elec_wo_title['size']))

        rmmz_webp_only = self.tmp / 'rmmz-webp-only'
        for sub in ('data', 'js', 'img/titles1', 'audio/bgm', 'fonts'):
            (rmmz_webp_only / sub).mkdir(parents=True, exist_ok=True)
        (rmmz_webp_only / 'index.html').write_text('<html></html>', encoding='utf-8')
        (rmmz_webp_only / 'js/rmmz_core.js').write_text('// rmmz\n', encoding='utf-8')
        (rmmz_webp_only / 'data/System.json').write_text(json.dumps({
            'gameTitle': 'MZWebP', 'title1Name': 'title', 'hasEncryptedImages': False,
        }), encoding='utf-8')
        (rmmz_webp_only / 'img/titles1/title.webp').write_bytes(
            _make_webp(width=128, height=72, seed=61))
        (rmmz_webp_only / 'audio/bgm/bgm1.ogg').write_bytes(b'OggS' + b'\x00' * 24)
        rmmz_wo_assets = render_evidence.expected_assets('rmmz', rmmz_webp_only)
        rmmz_wo_title = rmmz_wo_assets['assets']['title-background']
        self.assertEqual('img/titles1/title.webp', rmmz_wo_title['name'])
        self.assertEqual('webp', rmmz_wo_title['kind'])
        self.assertEqual((128, 72), tuple(rmmz_wo_title['size']))

        # Word-boundary icon filtering: non-icon words containing "icon" stay selectable.
        non_icon_paths = (
            'Assets/emoticon.png',
            'Assets/emoticon_title.png',
            'Assets/emoticon-bg.png',
            'Assets/title_emoticon.png',
            'Assets/lexicon.png',
            'Assets/rubicon_cover.png',
            'Assets/silicon_valley.png',
            'Data/resources/base.asar!Assets/emoticon.png',
        )
        for sample_path in non_icon_paths:
            with self.subTest(non_icon_path=sample_path):
                self.assertFalse(render_evidence._is_webview_icon_path(sample_path))

        icon_paths = (
            'Assets/AppIcon_512x512.PNG',
            'Assets/appicon.png',
            'Assets/app_icon.png',
            'Assets/app-icon.png',
            'favicon.png',
            'icon.png',
            'icons/logo.png',
            'icon_64.png',
            'game_icon.png',
            'tray-icon.png',
            'Data/resources/base.asar!Assets/AppIcon_512x512.png',
            'Assets/badge_32x32.png',
        )
        for sample_path in icon_paths:
            with self.subTest(icon_path=sample_path):
                self.assertTrue(render_evidence._is_webview_icon_path(sample_path))

        elec_emoticon = self.tmp / 'elec-emoticon-only'
        _write_asar(elec_emoticon / 'resources/app.asar', {
            'package.json': {'name': 'emoticon-only', 'main': 'main.js'},
            'main.js': "win.loadFile('index.html');\n",
            'index.html': '<html><body></body></html>',
            'Assets/emoticon_title.png': _make_png(width=32, height=24, seed=91),
            'audio/bgm.ogg': b'OggS' + b'\x00' * 24,
        })
        emoticon_assets = render_evidence.expected_assets('electron', elec_emoticon)
        self.assertEqual('available', emoticon_assets['status'])
        emoticon_title = emoticon_assets['assets']['title-background']
        self.assertEqual(
            'resources/app.asar!Assets/emoticon_title.png',
            emoticon_title['name'])
        self.assertEqual('png', emoticon_title['kind'])
        self.assertEqual((32, 24), tuple(emoticon_title['size']))

        # 5. Optional read-only verification on local retail samples when present.
        if LOCAL_RMMZ_SAMPLE.is_dir():
            before_rmmz = _snapshot_tree_stat(LOCAL_RMMZ_SAMPLE)
            insp = pc2android.studio_inspect(str(LOCAL_RMMZ_SAMPLE))
            self.assertEqual('rmmz', insp['engine'])
            self.assertEqual('Tier 1', insp['support_tier']['tier'])
            self.assertIn('native_addons', insp)
            self.assertFalse(insp['native_addons']['blocked'], insp['native_addons'])
            self.assertEqual([], insp['problems'])
            ea = render_evidence.expected_assets('rmmz', LOCAL_RMMZ_SAMPLE)
            res = render_evidence.derive_expected_resources('rmmz', LOCAL_RMMZ_SAMPLE)
            self.assertEqual('available', ea['status'])
            self.assertIn('title-background', ea['assets'])
            self.assertEqual('derived', res['inventory_source'])
            self.assertGreater(res['inventory']['image']['count'], 0)
            self.assertGreater(res['inventory']['audio']['count'], 0)
            self.assertEqual(before_rmmz, _snapshot_tree_stat(LOCAL_RMMZ_SAMPLE))

        if LOCAL_ELECTRON_SAMPLE.is_dir():
            before_elec = _snapshot_tree_stat(LOCAL_ELECTRON_SAMPLE)
            insp = pc2android.studio_inspect(str(LOCAL_ELECTRON_SAMPLE))
            self.assertEqual('electron', insp['engine'])
            self.assertEqual('Tier 2', insp['support_tier']['tier'])
            self.assertIn('native_addons', insp)
            self.assertFalse(insp['native_addons']['blocked'], insp['native_addons'])
            self.assertEqual([], insp['problems'])
            ea = render_evidence.expected_assets('electron', LOCAL_ELECTRON_SAMPLE)
            res = render_evidence.derive_expected_resources('electron', LOCAL_ELECTRON_SAMPLE)
            self.assertEqual('available', ea['status'])
            self.assertIn('title-background', ea['assets'])
            local_title = ea['assets']['title-background']
            self.assertTrue(
                local_title['name'].endswith('Assets/Title_base.png'),
                local_title['name'])
            self.assertEqual('webp', local_title['kind'])
            self.assertNotIn('AppIcon_512x512.png', local_title['name'])
            self.assertTrue(
                res['key_resources']['title-background'].endswith('Assets/Title_base.png'),
                res['key_resources']['title-background'])
            self.assertEqual('derived', res['inventory_source'])
            self.assertGreater(res['inventory']['image']['count'], 0)
            self.assertGreater(res['inventory']['audio']['count'], 0)
            self.assertEqual(1, res['inventory']['font']['count'])
            self.assertEqual(before_elec, _snapshot_tree_stat(LOCAL_ELECTRON_SAMPLE))

    def test_l1_passthrough_not_labeled_tier1(self):
        # 1. Every Tier 3 L1 passthrough record stays experimental (not Tier 1/production).
        tier3 = engine_tiers.list_engine_tiers('Tier 3')
        self.assertTrue(tier3)
        for record in tier3:
            self.assertEqual('Tier 3', record['tier'], record)
            self.assertNotEqual('Tier 1', record['tier'], record)
            self.assertNotEqual('production', record['maturity'], record)
            self.assertEqual('none', record['delivery_gate'], record)

        # 2. Every L0 unsupported boundary stays L0/unsupported/blocked (not Tier 1).
        l0 = engine_tiers.list_engine_tiers('L0')
        l0_ids = {record['id'] for record in l0}
        for required_l0 in ('unity', 'unreal', 'gdextension', 'windows',
                            'webview_native_addon', 'unknown'):
            self.assertIn(required_l0, l0_ids)
        for record in l0:
            self.assertEqual('L0', record['tier'], record)
            self.assertEqual('unsupported', record['maturity'], record)
            self.assertEqual('blocked', record['delivery_gate'], record)
            self.assertNotEqual('Tier 1', record['tier'], record)

        # 3. Actual L1 passthrough fixtures inspected via pc2android.studio_inspect.
        bgi = self.tmp / 'l1-bgi'
        bgi.mkdir()
        (bgi / 'system.arc').write_bytes(b'PackFile')
        bgi_payload = pc2android.studio_inspect(str(bgi))
        self.assertEqual('crysirror', bgi_payload['engine'])
        self.assertEqual('Tier 3', bgi_payload['support_tier']['tier'])
        self.assertNotEqual('Tier 1', bgi_payload['support_tier']['tier'])
        self.assertEqual('experimental-passthrough', bgi_payload['support_tier']['maturity'])

        catsys = self.tmp / 'l1-catsystem2'
        catsys.mkdir()
        (catsys / 'scene.int').write_bytes(b'KIF\x00')
        (catsys / 'scene.cst').write_bytes(b'CatScene')
        catsys_payload = pc2android.studio_inspect(str(catsys))
        self.assertEqual('crysirror', catsys_payload['engine'])
        self.assertEqual('Tier 3', catsys_payload['support_tier']['tier'])
        self.assertNotEqual('Tier 1', catsys_payload['support_tier']['tier'])

        # 4. Unknown --tier value is explicitly rejected in both library and CLI.
        with self.assertRaises(ValueError):
            engine_tiers.list_engine_tiers('Tier 99')
        bad_cli = self._run_cli('--list-engines', '--tier', 'Tier 99')
        self.assertNotEqual(0, bad_cli.returncode)
        self.assertIn('unknown engine tier', bad_cli.stderr.lower())

        # 5. WebView unified gate failure & recovery checks.
        rmmz = self._build_rmmz_fixture(self.tmp / 'neg-rmmz')
        apk = self.tmp / 'neg-rmmz.apk'
        apk.write_bytes(b'neg-rmmz-apk')
        ev_dir = self.tmp / 'neg-ev'
        bundle = _write_unified_tsv_bundle('rmmz', rmmz, apk, ev_dir)
        saved_frames = bundle['frames_tsv'].read_text(encoding='utf-8')
        saved_resources = bundle['resources_tsv'].read_text(encoding='utf-8')
        saved_manifest = bundle['manifest'].read_text(encoding='utf-8')

        # Missing frames TSV -> blocked.
        bundle['frames_tsv'].unlink()
        self.assertTrue(
            pc2android.evaluate_render_evidence_bound(bundle['manifest'], 'rmmz', ev_dir))
        bundle['frames_tsv'].write_text(saved_frames, encoding='utf-8')

        # Missing resources TSV -> blocked.
        bundle['resources_tsv'].unlink()
        self.assertTrue(
            pc2android.evaluate_resource_evidence_bound(
                bundle['manifest'], 'rmmz', ev_dir, game_dir=rmmz))
        bundle['resources_tsv'].write_text(saved_resources, encoding='utf-8')

        # Missing runtime-evidence.tsv -> blocked.
        bundle['manifest'].unlink()
        self.assertTrue(
            pc2android.evaluate_render_evidence_bound(bundle['manifest'], 'rmmz', ev_dir))
        bundle['manifest'].write_text(saved_manifest, encoding='utf-8')

        # inventory_source=unavailable -> blocked.
        bundle['resources_tsv'].write_text(
            saved_resources.replace('# inventory_source=derived', '# inventory_source=unavailable'),
            encoding='utf-8')
        self.assertIn(
            'resource-inventory-mismatch:rmmz:inventory_source=unavailable(expected-derived)',
            render_evidence.verify_resource_manifest(
                bundle['resources_tsv'], 'rmmz', artifact_sha=bundle['apk_sha']))
        bundle['resources_tsv'].write_text(saved_resources, encoding='utf-8')

        # artifact_sha tampering -> blocked.
        bundle['frames_tsv'].write_text(
            saved_frames.replace(f"# artifact_sha={bundle['apk_sha']}", f"# artifact_sha={'c' * 64}"),
            encoding='utf-8')
        self.assertTrue(
            pc2android.evaluate_render_evidence_bound(bundle['manifest'], 'rmmz', ev_dir))
        bundle['frames_tsv'].write_text(saved_frames, encoding='utf-8')

        # installed_sha != artifact_sha in runtime-evidence.tsv -> blocked.
        from tests.test_zero_open_gate import evaluate_runtime_evidence_bound
        bundle['manifest'].write_text(
            saved_manifest.replace(
                f"{bundle['apk_sha']}\t{bundle['apk_sha']}",
                f"{bundle['apk_sha']}\t{'d' * 64}"),
            encoding='utf-8')
        mismatch_errs = evaluate_runtime_evidence_bound(bundle['manifest'], 'rmmz')
        self.assertTrue(
            any('sha-mismatch:rmmz:' in err for err in mismatch_errs),
            mismatch_errs)
        bundle['manifest'].write_text(saved_manifest, encoding='utf-8')

        # Recovery: restoring valid manifests passes cleanly again.
        self.assertEqual(
            [], pc2android.evaluate_render_evidence_bound(bundle['manifest'], 'rmmz', ev_dir))
        self.assertEqual(
            [],
            pc2android.evaluate_resource_evidence_bound(
                bundle['manifest'], 'rmmz', ev_dir, game_dir=rmmz))

        # Corrupt System.json & corrupt ASAR raise RenderEvidenceError, then recover once fixed.
        corrupt_rmmz = self.tmp / 'corrupt-rmmz'
        self._build_rmmz_fixture(corrupt_rmmz)
        sys_json = corrupt_rmmz / 'data/System.json'
        good_sys = sys_json.read_text(encoding='utf-8')
        sys_json.write_text('{not valid json', encoding='utf-8')
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('rmmz', corrupt_rmmz)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('rmmz', corrupt_rmmz)
        sys_json.write_text(good_sys, encoding='utf-8')
        self.assertEqual('available', render_evidence.expected_assets('rmmz', corrupt_rmmz)['status'])

        corrupt_elec = self.tmp / 'corrupt-electron'
        (corrupt_elec / 'resources').mkdir(parents=True)
        asar_path = corrupt_elec / 'resources/app.asar'
        asar_path.write_bytes(b'\x04\x00\x00\x00\x99\x00\x00\x00corrupt')
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('electron', corrupt_elec)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('electron', corrupt_elec)

        # Malformed ASAR metadata: non-integer size and non-integer offset raise RenderEvidenceError.
        html_bytes = b'<html><body><img src="title.png"></body></html>'
        pkg_bytes = b'{"name":"bad","main":"index.html"}'
        png_bytes = _make_png(seed=90)
        base_payload = pkg_bytes + html_bytes + png_bytes
        bad_size_dir = self.tmp / 'corrupt-electron-size'
        _write_raw_asar(
            bad_size_dir / 'resources/app.asar',
            {
                'package.json': {'size': len(pkg_bytes), 'offset': '0'},
                'index.html': {'size': len(html_bytes), 'offset': str(len(pkg_bytes))},
                'title.png': {'size': 'not_a_number', 'offset': '13'},
            },
            base_payload,
        )
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('electron', bad_size_dir)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('electron', bad_size_dir)

        bad_offset_dir = self.tmp / 'corrupt-electron-offset'
        _write_raw_asar(
            bad_offset_dir / 'resources/app.asar',
            {
                'package.json': {'size': len(pkg_bytes), 'offset': '0'},
                'index.html': {'size': len(html_bytes), 'offset': str(len(pkg_bytes))},
                'title.png': {'size': 16, 'offset': 'bad_offset'},
            },
            base_payload,
        )
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('electron', bad_offset_dir)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('electron', bad_offset_dir)

        bad_float_size_dir = self.tmp / 'corrupt-electron-float-size'
        _write_raw_asar(
            bad_float_size_dir / 'resources/app.asar',
            {
                'package.json': {'size': len(pkg_bytes), 'offset': '0'},
                'index.html': {'size': len(html_bytes), 'offset': str(len(pkg_bytes))},
                'title.png': {'size': len(png_bytes), 'offset': str(len(pkg_bytes) + len(html_bytes))},
                'extra.txt': {'size': 1.5, 'offset': 0},
            },
            base_payload,
        )
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('electron', bad_float_size_dir)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('electron', bad_float_size_dir)
        with self.assertRaises(pc2android.webview_preflight.WebViewPreflightError):
            pc2android.extract_asar(
                bad_float_size_dir / 'resources/app.asar',
                self.tmp / 'extract-float-size',
            )

        bad_float_offset_dir = self.tmp / 'corrupt-electron-float-offset'
        _write_raw_asar(
            bad_float_offset_dir / 'resources/app.asar',
            {
                'package.json': {'size': len(pkg_bytes), 'offset': '0'},
                'index.html': {'size': len(html_bytes), 'offset': str(len(pkg_bytes))},
                'title.png': {'size': len(png_bytes), 'offset': str(len(pkg_bytes) + len(html_bytes))},
                'extra.txt': {'size': 1, 'offset': 0.5},
            },
            base_payload,
        )
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('electron', bad_float_offset_dir)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('electron', bad_float_offset_dir)
        with self.assertRaises(pc2android.webview_preflight.WebViewPreflightError):
            pc2android.extract_asar(
                bad_float_offset_dir / 'resources/app.asar',
                self.tmp / 'extract-float-offset',
            )

        self._build_single_asar_electron(corrupt_elec)
        self.assertEqual(
            'available', render_evidence.expected_assets('electron', corrupt_elec)['status'])

        # Truncated WebP raises RenderEvidenceError in decode_image and expected_assets.
        corrupt_webp = b'RIFF\x10\x00\x00\x00WEBPVP8 \x00\x00'
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.decode_image(corrupt_webp)
        bad_webp_elec = self.tmp / 'corrupt-webp-electron'
        _write_asar(bad_webp_elec / 'resources/app.asar', {
            'package.json': {'name': 'bad-webp', 'main': 'main.js'},
            'main.js': "win.loadFile('index.html');\n",
            'index.html': '<html><body></body></html>',
            'Assets/Title_base.png': corrupt_webp,
        })
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('electron', bad_webp_elec)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('electron', bad_webp_elec)

        # Icon-only Electron fixture and corrupt title + AppIcon fixture raise RenderEvidenceError.
        icon_only_elec = self.tmp / 'icon-only-electron'
        _write_asar(icon_only_elec / 'resources/app.asar', {
            'package.json': {'name': 'icon-only', 'main': 'main.js'},
            'main.js': "win.loadFile('index.html');\n",
            'index.html': '<html><body></body></html>',
            'Assets/AppIcon_512x512.png': _make_png(width=64, height=64, seed=33),
        })
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('electron', icon_only_elec)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('electron', icon_only_elec)

        corrupt_title_with_icon = self.tmp / 'corrupt-title-with-icon-electron'
        _write_asar(corrupt_title_with_icon / 'resources/app.asar', {
            'package.json': {'name': 'corrupt-title-icon', 'main': 'main.js'},
            'main.js': "win.loadFile('index.html');\n",
            'index.html': '<html><body></body></html>',
            'Assets/Title_base.png': corrupt_webp,
            'Assets/AppIcon_512x512.png': _make_png(width=64, height=64, seed=33),
        })
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('electron', corrupt_title_with_icon)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('electron', corrupt_title_with_icon)


if __name__ == '__main__':
    unittest.main()

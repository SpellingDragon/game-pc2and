"""Godot multi-version (3/4, GDScript/C#, pack and source directory) anchor tests.

Positive anchor: test_godot_v3_v4_csharp_detection_compat_and_touch_overlay
Negative anchor: test_godot_missing_v3_or_dotnet_toolchain_fails_explicitly
Consumer anchor: godot_backend.apply_android_compatibility
"""
import hashlib
import shutil
import struct
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/pc2android/scripts'
sys.path.insert(0, str(SCRIPTS))
import godot_backend as godot
import pc2android  # noqa: F401  (keeps godot_backend import path identical to the main suite)


def pck_header(version, pack_version=2):
    parts = [int(part) for part in version.split('.')]
    while len(parts) < 3:
        parts.append(0)
    return struct.pack('<4sIIII', b'GDPC', pack_version, parts[0], parts[1], parts[2]) + b'\0' * 80


def tree_digest(root):
    root = Path(root)
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob('*') if item.is_file()):
        digest.update(path.relative_to(root).as_posix().encode('utf-8'))
        digest.update(b'\0')
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


class TestGodotMultiVersion(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name).resolve()

    def tearDown(self):
        self.temporary.cleanup()

    def make_project(self, name, config_version, feature_version, feature_array, feature_marker,
                     gd=False, cs=False, csproj=False, extra_section=None):
        project = self.root / name
        project.mkdir(parents=True)
        lines = [
            f'config_version={config_version}',
            '',
            '[application]',
            f'config/name="{name}"',
            'run/main_scene="res://main.tscn"',
            f'config/features={feature_array}("{feature_version}", "{feature_marker}")',
            '',
        ]
        if extra_section:
            lines.extend(extra_section)
            lines.append('')
        (project / 'project.godot').write_text('\n'.join(lines), encoding='utf-8')
        if gd:
            (project / 'main.gd').write_text(
                'extends Node\n\nfunc _ready() -> void:\n\tpass\n', encoding='utf-8')
        if csproj:
            (project / 'Game.csproj').write_text(
                '<Project Sdk="Godot.NET.Sdk/4.7.2">\n</Project>\n', encoding='utf-8')
        if cs:
            (project / 'Main.cs').write_text(
                'public partial class Main : Node { }\n', encoding='utf-8')
        return project

    def test_godot_v3_v4_csharp_detection_compat_and_touch_overlay(self):
        v4_pck_dir = self.root / 'pack_v4'
        v4_pck_dir.mkdir()
        v4_pck = v4_pck_dir / 'game.pck'
        v4_pck.write_bytes(pck_header('4.7.2', 2))

        v4_pack3_dir = self.root / 'pack_v4_fmt3'
        v4_pack3_dir.mkdir()
        v4_pack3 = v4_pack3_dir / 'game.pck'
        v4_pack3.write_bytes(pck_header('4.7.2', 3))

        v3_pck_dir = self.root / 'pack_v3'
        v3_pck_dir.mkdir()
        v3_pck = v3_pck_dir / 'game.pck'
        v3_pck.write_bytes(pck_header('3.5.2', 1))

        v3_exe_dir = self.root / 'embedded_v3'
        v3_exe_dir.mkdir()
        v3_exe = v3_exe_dir / 'game.exe'
        v3_exe.write_bytes(b'MZ' + b'\0' * 126 + pck_header('3.5.2', 1))

        v4_src = self.make_project('v4_src', 5, '4.7', 'PackedStringArray', 'GL Compatibility', gd=True)
        v3_src = self.make_project('v3_src', 4, '3.5', 'PoolStringArray', 'GLES2', gd=True)
        v4_cs = self.make_project('v4_csharp', 5, '4.7', 'PackedStringArray', 'GL Compatibility',
                                  csproj=True, cs=True)
        v3_cs = self.make_project('v3_csharp', 4, '3.5', 'PoolStringArray', 'GLES2', csproj=True)
        mono_src = self.make_project('mono_dir_project', 4, '3.5', 'PoolStringArray', 'GLES2', gd=True)
        (mono_src / '.mono').mkdir()
        dotnet_src = self.make_project(
            'dotnet_section_project', 5, '4.7', 'PackedStringArray', 'GL Compatibility', gd=True,
            extra_section=['[dotnet]', 'project/assembly_name="Game"'])
        mono_section_src = self.make_project(
            'mono_section_project', 4, '3.5', 'PoolStringArray', 'GLES2', gd=True,
            extra_section=['[mono]', 'project/assembly_name="Game"'])

        detected = godot.detect_godot_source(v4_pck)
        self.assertEqual(detected.kind, 'pck')
        self.assertEqual(detected.major_version, 4)
        self.assertEqual(detected.config_version, 5)
        self.assertFalse(detected.is_csharp)
        self.assertEqual(detected.inputs, (v4_pck.resolve(),))
        self.assertEqual(detected.as_dict()['major_version'], 4)
        self.assertEqual(detected.as_dict()['config_version'], 5)
        self.assertIs(detected.as_dict()['is_csharp'], False)

        detected = godot.detect_godot_source(v4_pack3)
        self.assertEqual(detected.kind, 'pck')
        self.assertEqual(detected.major_version, 4)
        self.assertEqual(detected.config_version, 5)

        detected = godot.detect_godot_source(v3_pck)
        self.assertEqual(detected.kind, 'pck')
        self.assertEqual(detected.major_version, 3)
        self.assertEqual(detected.config_version, 4)
        self.assertFalse(detected.is_csharp)

        detected = godot.detect_godot_source(v3_exe)
        self.assertEqual(detected.kind, 'embedded_pck')
        self.assertEqual(detected.major_version, 3)
        self.assertEqual(detected.config_version, 4)

        for path, major, config_version, is_csharp in (
            (v4_src, 4, 5, False),
            (v3_src, 3, 4, False),
            (v4_cs, 4, 5, True),
            (v3_cs, 3, 4, True),
            (mono_src, 3, 4, True),
            (dotnet_src, 4, 5, True),
            (mono_section_src, 3, 4, True),
        ):
            detected = godot.detect_godot_source(path)
            self.assertIsNotNone(detected)
            self.assertEqual(detected.kind, 'source_dir')
            self.assertEqual(detected.major_version, major)
            self.assertEqual(detected.config_version, config_version)
            self.assertEqual(detected.is_csharp, is_csharp)
            self.assertEqual(detected.inputs, (path.resolve(),))

        originals = (v4_src, v3_src, v4_cs, v3_cs, mono_src, dotnet_src, mono_section_src)
        digests = {path: tree_digest(path) for path in originals}
        original_texts = {
            path: (path / 'project.godot').read_text(encoding='utf-8') for path in originals
        }

        staged_v4 = self.root / 'staged_v4'
        staged_v3 = self.root / 'staged_v3'
        shutil.copytree(v4_src, staged_v4)
        shutil.copytree(v3_src, staged_v3)

        template_path = SCRIPTS.parent / 'templates/godot/pc2a_touch_overlay.gd'
        overlay_template = template_path.read_text(encoding='utf-8')
        self.assertIn('extends CanvasLayer', overlay_template)
        self.assertIn('Input.action_press', overlay_template)
        self.assertIn('Input.action_release', overlay_template)
        self.assertIn('InputEventAction', overlay_template)
        for action in ('ui_accept', 'ui_cancel', 'ui_left', 'ui_right', 'ui_up', 'ui_down'):
            self.assertIn(action, overlay_template)

        patches_v4 = godot.apply_android_compatibility(staged_v4, '4.7.2')
        patches_v3 = godot.apply_android_compatibility(staged_v3, '3.5.2')
        self.assertIn('project.godot', patches_v4)
        self.assertIn('pc2a_touch_overlay.gd', patches_v4)
        self.assertIn('project.godot', patches_v3)
        self.assertIn('pc2a_touch_overlay.gd', patches_v3)

        v4_text = (staged_v4 / 'project.godot').read_text(encoding='utf-8')
        v3_text = (staged_v3 / 'project.godot').read_text(encoding='utf-8')
        for expected in (
            'config/quit_on_go_back=false',
            'config/features=PackedStringArray("4.7", "GL Compatibility")',
            'renderer/rendering_method="gl_compatibility"',
            'renderer/rendering_method.mobile="gl_compatibility"',
            'textures/vram_compression/import_etc2_astc=true',
            'pointing/emulate_touch_from_mouse=true',
            '[autoload]',
            'Pc2aTouchOverlay="*res://pc2a_touch_overlay.gd"',
        ):
            self.assertIn(expected, v4_text)
        for forbidden in ('PoolStringArray', 'quality/driver/driver_name', 'vram_compression/import_etc='):
            self.assertNotIn(forbidden, v4_text)

        for expected in (
            'config/quit_on_go_back=false',
            'config/features=PoolStringArray("3.5", "GLES2")',
            'quality/driver/driver_name="GLES2"',
            'quality/driver/driver_name.mobile="GLES2"',
            'vram_compression/import_etc=true',
            'vram_compression/import_etc2=true',
            'pointing/emulate_touch_from_mouse=true',
            'pointing/emulate_mouse_from_touch=true',
            '[autoload]',
            'Pc2aTouchOverlay="*res://pc2a_touch_overlay.gd"',
        ):
            self.assertIn(expected, v3_text)
        for forbidden in ('renderer/rendering_method', 'import_etc2_astc', 'PackedStringArray("3.5"'):
            self.assertNotIn(forbidden, v3_text)

        for staged in (staged_v4, staged_v3):
            overlay = staged / 'pc2a_touch_overlay.gd'
            self.assertTrue(overlay.is_file())
            self.assertEqual(overlay.read_text(encoding='utf-8'), overlay_template)

        self.assertEqual(godot.apply_android_compatibility(staged_v4, '4.7.2'), [])
        self.assertEqual(godot.apply_android_compatibility(staged_v3, '3.5.2'), [])
        v4_after = (staged_v4 / 'project.godot').read_text(encoding='utf-8')
        v3_after = (staged_v3 / 'project.godot').read_text(encoding='utf-8')
        self.assertEqual(v4_after, v4_text)
        self.assertEqual(v3_after, v3_text)
        self.assertEqual(v4_after.count('[autoload]'), 1)
        self.assertEqual(v4_after.count('Pc2aTouchOverlay='), 1)
        self.assertEqual(v3_after.count('[autoload]'), 1)
        self.assertEqual(v3_after.count('Pc2aTouchOverlay='), 1)

        for path in originals:
            self.assertEqual(tree_digest(path), digests[path])
            self.assertEqual(
                (path / 'project.godot').read_text(encoding='utf-8'), original_texts[path])
            self.assertFalse((path / 'pc2a_touch_overlay.gd').exists())
        self.assertNotIn('[autoload]', original_texts[v4_src])
        self.assertNotIn('[autoload]', original_texts[v3_src])

        template_v4 = godot.export_preset_template('4.7.2')
        template_v3 = godot.export_preset_template('3.5.2')
        self.assertEqual(template_v4.name, 'export_presets.cfg')
        self.assertEqual(template_v3.name, 'export_presets_v3.cfg')
        render_kwargs = dict(
            export_path='/tmp/game.apk',
            application_id='com.example.game',
            app_name='Example Game',
            release_template='/tmp/release.apk',
            debug_template='/tmp/debug.apk',
            icon_resource='res://icon.png',
        )
        rendered_v4 = godot.render_export_preset(template_v4, **render_kwargs)
        rendered_v3 = godot.render_export_preset(template_v3, **render_kwargs)
        self.assertIn('PackedStringArray()', rendered_v4)
        self.assertIn('gradle_build/use_gradle_build=false', rendered_v4)
        self.assertIn('dotnet/include_scripts_content=false', rendered_v4)
        self.assertNotIn('custom_build/', rendered_v4)
        self.assertIn('PoolStringArray()', rendered_v3)
        self.assertIn('custom_build/use_custom_build=false', rendered_v3)
        self.assertIn('custom_template/release="/tmp/release.apk"', rendered_v3)
        self.assertIn('custom_template/debug="/tmp/debug.apk"', rendered_v3)
        self.assertIn('architectures/arm64-v8a=true', rendered_v3)
        self.assertIn('package/unique_name="com.example.game"', rendered_v3)
        self.assertIn('package/signed=false', rendered_v3)
        self.assertIn('export_path="/tmp/game.apk"', rendered_v3)
        self.assertNotIn('__EXPORT_PATH__', rendered_v3)
        self.assertNotIn('gradle_build/', rendered_v3)
        self.assertNotIn('dotnet/', rendered_v3)

        self.assertIn('C#', godot.toolchain_label('4.7.2', True))
        self.assertIn('.NET', godot.toolchain_label('4.7.2', True))
        self.assertIn('Mono', godot.toolchain_label('3.5.2', True))
        self.assertIn('Godot 3', godot.toolchain_label('3.5.2', False))
        with mock.patch.object(godot.platform, 'system', return_value='Darwin'):
            self.assertEqual(
                godot.editor_asset_name('4.7.2'), 'Godot_v4.7.2-stable_macos.universal.zip')
            self.assertEqual(
                godot.editor_asset_name('4.7.2', mono=True),
                'Godot_v4.7.2-stable_mono_macos.universal.zip')
            self.assertEqual(
                godot.editor_asset_name('3.5.2'), 'Godot_v3.5.2-stable_osx.universal.zip')
            self.assertEqual(
                godot.editor_asset_name('3.5.2', mono=True),
                'Godot_v3.5.2-stable_mono_osx.universal.zip')
        self.assertEqual(godot.template_dir_name('4.7.2', mono=True), '4.7.2.stable.mono')
        self.assertEqual(godot.template_dir_name('3.5.2', mono=True), '3.5.2.stable.mono')
        self.assertEqual(
            godot.template_archive_name('4.7.2'), 'Godot_v4.7.2-stable_export_templates.tpz')
        self.assertEqual(
            godot.template_archive_name('4.7.2', mono=True),
            'Godot_v4.7.2-stable_mono_export_templates.tpz')
        self.assertEqual(
            godot.template_archive_name('3.5.2', mono=True),
            'Godot_v3.5.2-stable_mono_export_templates.tpz')

        version, notes = godot.reconcile_engine_version('3.5.2', '3.4.0', staged_v3)
        self.assertEqual(version, '3.5.2')
        self.assertTrue(notes)

    def run_offline(self, source, case, which=None):
        home = self.root / f'toolchain-{case}'
        home.mkdir(parents=True, exist_ok=True)
        out = self.root / f'out-{case}'
        commands = []

        def unexpected(*args, **kwargs):
            raise AssertionError('unexpected toolchain/network call before export gate')

        def offline_fetch(url):
            raise OSError('offline test environment')

        def record_command(command, env=None, cwd=None, capture=False):
            commands.append([str(part) for part in command])
            raise AssertionError(f'unexpected command before toolchain gate: {command}')

        dependencies = godot.GodotDependencies(
            run_command=record_command,
            download_file=unexpected,
            extract_archive=unexpected,
            fetch_text=offline_fetch,
            sha256=lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            verify_apk=unexpected,
            record_remediation=lambda message: None,
            ensure_toolchain=unexpected,
            which_tool=which or (lambda name: None),
        )
        backend = godot.GodotBackend(dependencies, toolchain_home=home)
        args = types.SimpleNamespace(
            source=source,
            name='Game',
            application_id='com.example.game',
            out=out,
            sdk=None,
            java_home=None,
            keep_work=False,
        )
        with self.assertRaises(godot.GodotBackendError) as context:
            godot.run_godot_pipeline(args, backend=backend)
        self.assertEqual(list(out.rglob('*.apk')), [])
        self.assertFalse((out / 'Game-Godot.apk').exists())
        return str(context.exception), commands

    def test_godot_missing_v3_or_dotnet_toolchain_fails_explicitly(self):
        v3_src = self.make_project('gate_v3_src', 4, '3.5', 'PoolStringArray', 'GLES2', gd=True)
        v4_cs = self.make_project(
            'gate_v4_csharp', 5, '4.7', 'PackedStringArray', 'GL Compatibility',
            csproj=True, cs=True)
        v3_cs = self.make_project('gate_v3_csharp', 4, '3.5', 'PoolStringArray', 'GLES2', csproj=True)
        originals = (v3_src, v4_cs, v3_cs)
        digests = {path: tree_digest(path) for path in originals}

        message, commands = self.run_offline(v3_src, 'missing-godot3')
        self.assertIn('Godot 3', message)
        self.assertIn('editor', message.lower())
        self.assertIn('templates', message.lower())
        self.assertEqual(commands, [])

        message, commands = self.run_offline(v4_cs, 'missing-dotnet-v4')
        self.assertIn('Godot 4', message)
        self.assertIn('C#', message)
        self.assertIn('.NET', message)
        self.assertIn('dotnet', message)
        self.assertIn('SDK', message)
        self.assertEqual(commands, [])

        message, commands = self.run_offline(v3_cs, 'missing-mono-v3')
        self.assertIn('Godot 3', message)
        self.assertIn('Mono', message)
        self.assertIn('SDK', message)
        self.assertIn('dotnet', message)
        self.assertEqual(commands, [])

        dotnet_which = lambda name: '/usr/bin/dotnet' if name == 'dotnet' else None
        message, commands = self.run_offline(v4_cs, 'missing-dotnet-editor', which=dotnet_which)
        self.assertIn('Godot 4', message)
        self.assertIn('.NET', message)
        self.assertIn('editor', message.lower())
        self.assertIn('templates', message.lower())
        self.assertEqual(commands, [])

        mono_which = lambda name: '/usr/bin/msbuild' if name == 'msbuild' else None
        message, commands = self.run_offline(v3_cs, 'missing-mono-editor', which=mono_which)
        self.assertIn('Godot 3', message)
        self.assertIn('Mono', message)
        self.assertIn('templates', message.lower())
        self.assertEqual(commands, [])

        for path in originals:
            self.assertEqual(tree_digest(path), digests[path])
            self.assertFalse((path / 'pc2a_touch_overlay.gd').exists())


if __name__ == '__main__':
    unittest.main()

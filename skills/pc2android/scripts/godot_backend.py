#!/usr/bin/env python3
"""Godot 3/4 recovery and Android export backend for pc2android.

The backend is intentionally independent from the WebView and CrySirror paths. It
uses pinned gore/GDRE releases, recovers GDScript and C# projects from packs, also
accepts unpacked source project directories, applies the Android compatibility
fixes to a staged copy, and exports a signed arm64 APK with a matching Godot
editor and export templates.
"""
import hashlib
import json
import mmap
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import urllib.request
import xml.etree.ElementTree as ElementTree
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

try:
    from . import pc2android
except ImportError:
    pc2android = sys.modules.get('pc2android') or sys.modules.get('__main__')
    if pc2android is None or not hasattr(pc2android, 'run'):
        import pc2android

try:
    import render_evidence
except ImportError:
    import importlib.util
    _RENDER_EVIDENCE_PATH = Path(__file__).resolve().parent / 'render_evidence.py'
    _RENDER_EVIDENCE_SPEC = importlib.util.spec_from_file_location(
        'pc2android_godot_render_evidence', _RENDER_EVIDENCE_PATH)
    render_evidence = importlib.util.module_from_spec(_RENDER_EVIDENCE_SPEC)
    _RENDER_EVIDENCE_SPEC.loader.exec_module(render_evidence)


GORE_VERSION = '0.5.0'
GDRE_VERSION = '2.7.4'
GODOT_MAJOR = 4
SUPPORTED_GODOT_MAJORS = (3, 4)
CONFIG_VERSION_TO_MAJOR = {4: 3, 5: 4}
MAJOR_TO_CONFIG_VERSION = {3: 4, 4: 5}
TOUCH_OVERLAY_NAME = 'pc2a_touch_overlay.gd'
TOUCH_OVERLAY_AUTOLOAD = 'Pc2aTouchOverlay'
ANDROID_ABI = 'arm64-v8a'
BUILD_TOOLS = '36.0.0'
ANDROID_PLATFORM = '36'
DEBUG_KEYSTORE_ALIAS = 'androiddebugkey'
DEBUG_KEYSTORE_PASSWORD = 'android'

GORE_SHA256 = {
    'macos-arm64': 'db56ca1161f31bcb02e7bb648761e9eafce408fa8b295a7f22b32cfeb53eb2d1',
    'macos-x86_64': '511fa747b2e68fed067429f16ecad2a0a2326c18af3f649340aaa1228f307424',
    'linux-aarch64': '7ae2f9dd2b2991f38905df6359c1fffa55034670771b19630e467886396f6be2',
    'linux-x86_64': 'cf38a4e94a9dee8ee92c69253b168a10e539df416ecf40b06b10f517c4f298ca',
}
GDRE_SHA256 = {
    'macos': 'a148b9509c2826fcc238e81c21005bf3128bdcee1a87c3f79ad943a205aa2170',
    'linux': '3dc4f1244dda62e41e0c952ac00a69e60e07f3b0d5a211164806bf9d41a54758',
}
VERSION_RE = re.compile(
    r'(?<!\d)(\d+)\.(\d+)(?:\.(\d+))?(?:-([A-Za-z][A-Za-z0-9.]*))?'
)
PROJECT_CONFIG_NAMES = ('project.binary', 'project.godot', 'engine.cfg')
FAILED_REPORT_KEYS = (
    'failed',
    'failed_scripts',
    'failed_plugin_cfg_create',
    'failed_gdnative_copy',
)


class GodotBackendError(RuntimeError):
    """A source, recovery, export, or verification contract failed."""


@dataclass(frozen=True)
class PackInfo:
    pack_version: int
    engine_version: str
    offset: int


@dataclass(frozen=True)
class GodotSource:
    source: Path
    inputs: tuple
    kind: str
    base_hint: Optional[Path] = None
    major_version: int = 0
    config_version: int = 0
    is_csharp: bool = False

    @property
    def display_name(self):
        return self.source.stem if self.source.is_file() else self.source.name

    def as_dict(self):
        return {
            'source': str(self.source),
            'inputs': [str(path) for path in self.inputs],
            'kind': self.kind,
            'base_hint': str(self.base_hint) if self.base_hint else None,
            'major_version': self.major_version,
            'config_version': self.config_version,
            'is_csharp': self.is_csharp,
        }


def _default_run_command(command, env=None, cwd=None, capture=False):
    printable = [str(part) for part in command]
    print('+ ' + ' '.join(printable), flush=True)
    if not capture:
        return pc2android.run(printable, env=env, cwd=cwd)
    result = subprocess.run(
        printable,
        check=True,
        env=env,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if result.stdout:
        print(result.stdout, end='' if result.stdout.endswith('\n') else '\n', flush=True)
    return result.stdout


def _default_fetch_text(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'pc2android-godot'})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read().decode('utf-8')


@dataclass
class GodotDependencies:
    run_command: Optional[Callable] = None
    download_file: Optional[Callable] = None
    extract_archive: Optional[Callable] = None
    fetch_text: Optional[Callable] = None
    sha256: Optional[Callable] = None
    verify_apk: Optional[Callable] = None
    record_remediation: Optional[Callable] = None
    ensure_toolchain: Optional[Callable] = None
    which_tool: Optional[Callable] = None
    translate_rows: Optional[Callable] = None

    def __post_init__(self):
        self.run_command = self.run_command or _default_run_command
        self.download_file = self.download_file or pc2android.download_file
        self.extract_archive = self.extract_archive or pc2android.extract_archive
        self.fetch_text = self.fetch_text or _default_fetch_text
        self.sha256 = self.sha256 or pc2android.sha256
        self.verify_apk = self.verify_apk or pc2android.verify
        self.record_remediation = self.record_remediation or pc2android.record_remediation
        self.ensure_toolchain = self.ensure_toolchain or pc2android.ensure_toolchain
        self.which_tool = self.which_tool or shutil.which
        self.translate_rows = self.translate_rows or pc2android.run_hymt3_translation


def _parse_pack_header(data):
    if len(data) < 20:
        return None
    magic, pack_version, major, minor, patch = struct.unpack_from('<4sIIII', data)
    if magic != b'GDPC' or pack_version > 4 or not 3 <= major <= 4:
        return None
    if minor > 99 or patch > 999:
        return None
    return pack_version, f'{major}.{minor}.{patch}'


def _standalone_pack_info(path):
    try:
        with path.open('rb') as source:
            parsed = _parse_pack_header(source.read(20))
    except OSError:
        return None
    if not parsed:
        return None
    return PackInfo(parsed[0], parsed[1], 0)


def _embedded_pack_info(path):
    try:
        if path.stat().st_size < 20:
            return None
        with path.open('rb') as source:
            with mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as data:
                found = None
                offset = 0
                while True:
                    offset = data.find(b'GDPC', offset)
                    if offset < 0:
                        break
                    parsed = _parse_pack_header(data[offset:offset + 20])
                    if parsed:
                        found = PackInfo(parsed[0], parsed[1], offset)
                    offset += 4
                return found
    except (OSError, ValueError):
        return None


def _walk_candidates(root):
    pcks = []
    executables = []
    for current, directories, files in os.walk(root):
        directories[:] = sorted(
            name for name in directories
            if not name.startswith('.') and name not in ('__MACOSX', 'node_modules')
        )
        for name in sorted(files):
            path = Path(current) / name
            lower = name.lower()
            if lower.endswith('.pck') and _standalone_pack_info(path):
                pcks.append(path)
            elif lower.endswith(('.exe', '.x86_64', '.x64')) and _embedded_pack_info(path):
                executables.append(path)
    return pcks, executables


def _pack_info_for_path(path):
    path = Path(path)
    if path.suffix.lower() == '.pck':
        return _standalone_pack_info(path)
    return _embedded_pack_info(path)


def _packed_source_version(inputs, base_hint=None):
    candidates = []
    if base_hint is not None:
        candidates.append(base_hint)
    candidates.extend(inputs)
    for path in candidates:
        info = _pack_info_for_path(path)
        if info is None:
            continue
        major = int(info.engine_version.split('.')[0])
        if major in SUPPORTED_GODOT_MAJORS:
            return major, MAJOR_TO_CONFIG_VERSION[major]
    return 0, 0


def _project_config_text(project):
    project_file = Path(project) / 'project.godot'
    if not project_file.is_file():
        return None
    try:
        return project_file.read_text(encoding='utf-8-sig', errors='replace')
    except OSError:
        return None


def project_config_version(project):
    text = _project_config_text(project)
    if text is None:
        return None
    match = re.search(r'^\s*config_version\s*=\s*(\d+)\s*$', text, re.MULTILINE)
    return int(match.group(1)) if match else None


def project_feature_version(project):
    text = _project_config_text(project)
    if text is None:
        return None
    match = re.search(r'config/features\s*=\s*(?:Packed|Pool)StringArray\(([^)]*)\)', text)
    if not match:
        return None
    feature = re.search(r'"(\d+\.\d+(?:\.\d+)?(?:-[A-Za-z][A-Za-z0-9.]*)?)"', match.group(1))
    if not feature:
        return None
    return parse_engine_version(feature.group(1))


def project_is_csharp(project):
    project = Path(project)
    text = _project_config_text(project)
    if text and re.search(r'^\s*\[(?:dotnet|mono)\]\s*$', text, re.MULTILINE):
        return True
    if (project / '.mono').exists():
        return True
    if any(project.rglob('*.csproj')):
        return True
    if any(project.rglob('*.cs')):
        return True
    return False


def read_project_metadata(project):
    project = Path(project)
    config_version = project_config_version(project)
    feature_version = project_feature_version(project)
    major_version = None
    if config_version is not None:
        if config_version not in CONFIG_VERSION_TO_MAJOR:
            raise GodotBackendError(f'Unsupported Godot project config_version: {config_version}')
        major_version = CONFIG_VERSION_TO_MAJOR[config_version]
    if feature_version is not None:
        feature_major = int(feature_version.split('.')[0])
        if major_version is not None and feature_major != major_version:
            raise GodotBackendError(
                f'Godot project features version {feature_version} does not match config_version {config_version}'
            )
        major_version = feature_major
    if major_version not in SUPPORTED_GODOT_MAJORS:
        return None
    if config_version is None:
        config_version = MAJOR_TO_CONFIG_VERSION[major_version]
    engine_version = feature_version if feature_version else f'{major_version}.0'
    return {
        'config_version': config_version,
        'major_version': major_version,
        'engine_version': engine_version,
        'is_csharp': project_is_csharp(project),
    }


def detect_godot_source(source):
    """Return a GodotSource for a packed source or a source project directory.

    Detection is offline and conservative. A directory holding project.godot is
    treated as a source project that is staged by copying its tree. Sibling PCKs
    are included so patch packs can be merged later. A same-stem PCK is omitted
    when a self-contained executable already contains that base pack.
    """
    source = Path(source).expanduser().resolve()
    base_hint = None
    if source.is_dir() and (source / 'project.godot').is_file():
        try:
            metadata = read_project_metadata(source)
        except GodotBackendError:
            metadata = None
        if metadata is None:
            return None
        return GodotSource(
            source,
            (source,),
            'source_dir',
            None,
            metadata['major_version'],
            metadata['config_version'],
            metadata['is_csharp'],
        )
    if source.is_file():
        if source.suffix.lower() == '.pck':
            if not _standalone_pack_info(source):
                return None
            kind = 'pck'
        else:
            if not _embedded_pack_info(source):
                return None
            kind = 'embedded_pck'
        base_hint = source
        inputs = [source]
        for sibling in sorted(source.parent.glob('*.pck'), key=lambda path: str(path).casefold()):
            if sibling == source or not _standalone_pack_info(sibling):
                continue
            if kind == 'embedded_pck' and sibling.stem.casefold() == source.stem.casefold():
                continue
            inputs.append(sibling.resolve())
    elif source.is_dir():
        pcks, executables = _walk_candidates(source)
        if not pcks and not executables:
            return None
        executable_stems = {path.stem.casefold() for path in executables}
        pcks = [path for path in pcks if path.stem.casefold() not in executable_stems]
        inputs = pcks + executables
        kind = 'directory'
        preferred = [path for path in executables if path.stem.casefold() == source.name.casefold()]
        if len(preferred) == 1:
            base_hint = preferred[0]
        elif len(executables) == 1:
            base_hint = executables[0]
        elif len(inputs) == 1:
            base_hint = inputs[0]
    else:
        return None
    inputs = sorted(set(path.resolve() for path in inputs), key=lambda path: str(path).casefold())
    major_version, config_version = _packed_source_version(inputs, base_hint)
    return GodotSource(
        source, tuple(inputs), kind, base_hint, major_version, config_version, False
    )


def parse_engine_version(value):
    match = VERSION_RE.search(str(value))
    if not match:
        raise GodotBackendError(f'Cannot determine Godot engine version from: {value!r}')
    major, minor, patch, prerelease = match.groups()
    version = f'{major}.{minor}'
    if patch is not None and patch != '0':
        version += f'.{patch}'
    if prerelease:
        version += f'-{prerelease}'
    return version


def parse_gore_info_version(output):
    match = re.search(r'engine\s+version\s+(\d+\.\d+(?:\.\d+)?(?:-[A-Za-z][A-Za-z0-9.]*)?)', str(output), re.I)
    if not match:
        raise GodotBackendError(f'Cannot find Godot engine version in gore info output: {output!r}')
    return parse_engine_version(match.group(1))


def godot_release_tag(version):
    version = parse_engine_version(version)
    return version if '-' in version else version + '-stable'


def template_dir_name(version, mono=False):
    version = parse_engine_version(version)
    if '-' in version:
        number, status = version.split('-', 1)
    else:
        number, status = version, 'stable'
    name = f'{number}.{status}'
    if mono:
        name += '.mono'
    return name


def template_archive_name(version, mono=False):
    tag = godot_release_tag(version)
    return f'Godot_v{tag}{"_mono" if mono else ""}_export_templates.tpz'


def _host_platform():
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == 'darwin':
        return system, ('arm64' if machine in ('arm64', 'aarch64') else 'x86_64')
    if system == 'linux':
        return system, ('aarch64' if machine in ('arm64', 'aarch64') else 'x86_64')
    raise GodotBackendError(
        f'Automatic Godot export is not supported on {platform.system()}. Use macOS or Linux.'
    )


def editor_asset_name(version, mono=False):
    parsed = parse_engine_version(version)
    tag = godot_release_tag(parsed)
    major = int(parsed.split('.')[0])
    system, arch = _host_platform()
    mono_part = 'mono_' if mono else ''
    if major == 3:
        if system == 'darwin':
            return f'Godot_v{tag}_{mono_part}osx.universal.zip'
        suffix = 'x11_64' if mono else 'x11.64'
        return f'Godot_v{tag}_{mono_part}{suffix}.zip'
    if system == 'darwin':
        return f'Godot_v{tag}_{mono_part}macos.universal.zip'
    linux_arch = 'arm64' if arch == 'aarch64' else arch
    if mono:
        return f'Godot_v{tag}_mono_linux_{linux_arch}.zip'
    return f'Godot_v{tag}_linux.{linux_arch}.zip'


def managed_template_dir(home, version, mono=False):
    return Path(home) / 'godot' / 'export_templates' / template_dir_name(version, mono=mono)


def renderer_scope(engine_version):
    """Return the renderer feature label for a Godot engine version."""
    parsed = parse_engine_version(engine_version)
    major = int(parsed.split('.')[0])
    return 'GLES2' if major == 3 else 'GL Compatibility'


def pipeline_scope_texts(engine_version, scope_label):
    """Return the pipeline report and stdout scope strings for the generation."""
    renderer = renderer_scope(engine_version)
    report = f'{scope_label}, {renderer}, arm64-v8a; device preflight not performed'
    stdout = (
        f'{scope_label} {renderer}; build/signature/alignment/content verified; '
        'device preflight not performed'
    )
    return report, stdout


def toolchain_label(version, is_csharp=False):
    parsed = parse_engine_version(version)
    major = int(parsed.split('.')[0])
    if major == 3:
        return 'Godot 3 Mono C# (.NET)' if is_csharp else 'Godot 3 GDScript'
    return 'Godot 4 C# (.NET)' if is_csharp else 'Godot 4 GDScript'


def _file_digest(path, algorithm):
    digest = hashlib.new(algorithm)
    with Path(path).open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_digest(path, algorithm, expected, label):
    actual = _file_digest(path, algorithm)
    if actual.lower() != expected.lower():
        raise GodotBackendError(f'{label} checksum mismatch: expected {expected}, got {actual}')


def _loss_type(entry):
    value = entry.get('loss_type', 0)
    try:
        return int(value)
    except (TypeError, ValueError):
        raise GodotBackendError(f'Invalid GDRE loss_type: {value!r}')


def validate_recovery_report(report, expected_gdre_version=GDRE_VERSION):
    if not isinstance(report, dict):
        raise GodotBackendError('GDRE recovery report is not a JSON object')
    gdre_version = str(report.get('gdre_version', '')).lstrip('v')
    if gdre_version != expected_gdre_version:
        raise GodotBackendError(
            f'Unexpected GDRE report version {gdre_version!r}; expected {expected_gdre_version}'
        )
    version = parse_engine_version(report.get('ver', ''))
    major = int(version.split('.')[0])
    if major not in SUPPORTED_GODOT_MAJORS:
        raise GodotBackendError(f'Only Godot 3.x and 4.x are supported; recovered {version}')
    is_csharp = bool(report.get('mono_detected'))
    for key in ('success', 'decompiled_scripts', *FAILED_REPORT_KEYS):
        if not isinstance(report.get(key), list):
            raise GodotBackendError(f'GDRE recovery report is missing list field: {key}')
    for key in ('not_converted', 'unsupported_types'):
        if not isinstance(report.get(key, []), list):
            raise GodotBackendError(f'GDRE recovery report has invalid list field: {key}')
    for key in FAILED_REPORT_KEYS:
        if report[key]:
            raise GodotBackendError(f'GDRE recovery reported {len(report[key])} {key} item(s)')
    if report.get('had_encryption_error'):
        raise GodotBackendError('GDRE recovery reported an encryption error')
    if report.get('custom_version_detected'):
        raise GodotBackendError('Custom Godot engine builds are not supported by this backend')
    if report.get('uses_double_precision'):
        raise GodotBackendError('Double-precision Godot builds are not supported by this backend')
    if report.get('not_converted', []):
        raise GodotBackendError(f'GDRE recovery left {len(report["not_converted"])} resource(s) unconverted')
    if report.get('unsupported_types', []):
        raise GodotBackendError(f'GDRE recovery reported {len(report["unsupported_types"])} unsupported resource type(s)')
    lossy = [entry for entry in report['success'] if _loss_type(entry) != 0]
    return {
        'engine_version': version,
        'major_version': major,
        'config_version': MAJOR_TO_CONFIG_VERSION[major],
        'is_csharp': is_csharp,
        'scripts': len(report['decompiled_scripts']),
        'resources': len(report['success']),
        'failed': sum(len(report[key]) for key in FAILED_REPORT_KEYS),
        'lossy_imports': len(lossy),
        'not_converted': len(report.get('not_converted', [])),
        'unsupported_types': len(report.get('unsupported_types', [])),
    }


def reconcile_engine_version(pack_version, gdre_version, project):
    pack_version = parse_engine_version(pack_version)
    gdre_version = parse_engine_version(gdre_version)
    if pack_version == gdre_version:
        return pack_version, []
    feature_version = project_feature_version(project)
    if feature_version is None:
        config_version = project_config_version(project)
        if config_version in CONFIG_VERSION_TO_MAJOR:
            config_major = str(CONFIG_VERSION_TO_MAJOR[config_version])
            pack_major = pack_version.split('.')[0]
            gdre_major = gdre_version.split('.')[0]
            if pack_major == gdre_major == config_major:
                return pack_version, [
                    f'GDRE detected {gdre_version}, but pack reports {pack_version} and project '
                    f'config_version implies Godot {config_major}.x; using {pack_version}'
                ]
    pack_line = '.'.join(pack_version.split('.')[:2])
    gdre_line = '.'.join(gdre_version.split('.')[:2])
    feature_line = '.'.join(feature_version.split('.')[:2]) if feature_version else None
    if feature_line == pack_line:
        return pack_version, [
            f'GDRE detected {gdre_version}, but pack/project metadata indicates {pack_version}; using {pack_version}'
        ]
    if feature_line == gdre_line:
        return gdre_version, [
            f'GDRE detected {gdre_version}, but pack metadata indicates {pack_version}; using project-compatible {gdre_version}'
        ]
    raise GodotBackendError(
        f'Godot version mismatch: pack={pack_version}, GDRE={gdre_version}, project={feature_version or "unknown"}'
    )


def _atomic_write_text(path, text):
    path = Path(path)
    temporary = path.with_name(path.name + '.pc2android-tmp')
    temporary.write_text(text, encoding='utf-8')
    os.replace(temporary, path)


def set_project_settings(path, values):
    """Set top-level Godot ConfigFile values while preserving unrelated lines."""
    path = Path(path)
    lines = path.read_text(encoding='utf-8-sig').splitlines(keepends=True)
    newline = '\r\n' if any(line.endswith('\r\n') for line in lines) else '\n'
    sections = {}
    current = None
    for index, line in enumerate(lines):
        match = re.match(r'^\s*\[([^\]]+)\]\s*(?:\r?\n)?$', line)
        if match:
            current = match.group(1)
            sections.setdefault(current, []).append(index)
    changed = False
    for section, entries in values.items():
        indexes = sections.get(section, [])
        if not indexes:
            if lines and lines[-1].strip():
                lines.append(newline)
            lines.append(f'[{section}]{newline}')
            start = len(lines)
            sections[section] = [start - 1]
            indexes = [start - 1]
            current = section
        else:
            current = section
        start = indexes[0] + 1
        end = len(lines)
        if len(indexes) > 1:
            end = indexes[1]
        else:
            for index in range(start, len(lines)):
                if re.match(r'^\s*\[[^\]]+\]\s*(?:\r?\n)?$', lines[index]):
                    end = index
                    break
        for key, value in entries.items():
            pattern = re.compile(rf'^(\s*){re.escape(key)}\s*=')
            replacement = f'{key}={value}{newline}'
            matched = False
            for index in range(start, end):
                if pattern.match(lines[index]):
                    indent = pattern.match(lines[index]).group(1)
                    desired = indent + replacement
                    if lines[index] != desired:
                        lines[index] = desired
                        changed = True
                    matched = True
                    break
            if not matched:
                insert_at = end
                while insert_at > start and not lines[insert_at - 1].strip():
                    insert_at -= 1
                lines.insert(insert_at, replacement)
                changed = True
                end += 1
                for name in sections:
                    sections[name] = [index + (index >= insert_at) for index in sections[name]]
                start = indexes[0] + 1
    if changed:
        _atomic_write_text(path, ''.join(lines))
    return changed


def _indent_width(line):
    prefix = line[:len(line) - len(line.lstrip(' \t'))]
    return len(prefix.expandtabs(4))


def _function_spans(lines):
    spans = []
    signature_re = re.compile(
        r'^(\s*)(?:static\s+)?func\s+([A-Za-z_]\w*)\s*\([^)]*\)\s*(?:->[^:]+)?:\s*(?:#.*)?(?:\r?\n)?$'
    )
    for index, line in enumerate(lines):
        match = signature_re.match(line)
        if not match:
            continue
        indent = len(match.group(1).expandtabs(4))
        end = len(lines)
        for candidate in range(index + 1, len(lines)):
            stripped = lines[candidate].strip()
            if not stripped or stripped.startswith('#'):
                continue
            if _indent_width(lines[candidate]) <= indent:
                end = candidate
                break
        spans.append((index, end, match.group(2), indent))
    return spans


def _insert_android_guard(path, mode):
    path = Path(path)
    original = path.read_text(encoding='utf-8-sig')
    lines = original.splitlines(keepends=True)
    newline = '\r\n' if any(line.endswith('\r\n') for line in lines) else '\n'
    text = ''.join(lines)
    old_dir_match = re.search(r'const\s+OLD_DIR\s*(?::[^=]+)?=\s*"([^"]+)"', text)
    old_dir = old_dir_match.group(1) if old_dir_match else 'user://'
    for start, end, name, indent in _function_spans(lines):
        body = ''.join(lines[start + 1:end])
        if (re.search(r'OS\.has_feature\(\s*["\']android["\']\s*\)', body)
                or re.search(r'OS\.get_name\(\s*\)\s*==\s*["\']Android["\']', body)):
            continue
        if mode == 'loader':
            if 'OS.get_executable_path' not in body:
                continue
            if 'ProjectSettings.load_resource_pack' not in body and '.pck' not in body:
                continue
            guard = ['if OS.has_feature("android") or OS.get_name() == "Android":', 'return']
        else:
            if 'OS.get_executable_path' not in body:
                continue
            if 'base =' not in body and 'save' not in path.name.lower():
                continue
            signature = lines[start]
            returns_value = '->' in signature and not re.search(r'->\s*void\b', signature)
            guard = [
                'if OS.has_feature("android") or OS.get_name() == "Android":',
                f'base = "{old_dir}"',
                'return base' if returns_value else 'return',
            ]
        prefix = lines[start][:len(lines[start]) - len(lines[start].lstrip(' \t'))]
        unit = '\t' if '\t' in prefix else '    '
        inserted = [prefix + unit + line + newline for line in guard]
        lines[start + 1:start + 1] = inserted
        _atomic_write_text(path, ''.join(lines))
        return name
    return None


def apply_android_compatibility(project, engine_version):
    project = Path(project)
    project_file = project / 'project.godot'
    if not project_file.is_file():
        raise GodotBackendError(f'Recovered project is missing {project_file}')
    version = parse_engine_version(engine_version)
    major = int(version.split('.')[0])
    if major not in SUPPORTED_GODOT_MAJORS:
        raise GodotBackendError(f'Unsupported Godot engine version for Android compatibility: {version}')
    feature_version = '.'.join(version.split('.')[:2])
    is_csharp = project_is_csharp(project)
    original_config = _project_config_text(project) or ''
    keeps_csharp = is_csharp or '"C#"' in original_config
    if major == 4:
        features = f'PackedStringArray("{feature_version}", "C#", "GL Compatibility")' \
            if keeps_csharp else f'PackedStringArray("{feature_version}", "GL Compatibility")'
    else:
        features = f'PoolStringArray("{feature_version}", "C#", "GLES2")' \
            if keeps_csharp else f'PoolStringArray("{feature_version}", "GLES2")'
    autoload = {TOUCH_OVERLAY_AUTOLOAD: f'"*res://{TOUCH_OVERLAY_NAME}"'}
    if major == 4:
        values = {
            'application': {
                'config/quit_on_go_back': 'false',
                'config/features': features,
            },
            'rendering': {
                'renderer/rendering_method': '"gl_compatibility"',
                'renderer/rendering_method.mobile': '"gl_compatibility"',
                'textures/vram_compression/import_etc2_astc': 'true',
            },
            'input_devices': {
                'pointing/emulate_touch_from_mouse': 'true',
            },
            'autoload': autoload,
        }
    else:
        values = {
            'application': {
                'config/quit_on_go_back': 'false',
                'config/features': features,
            },
            'rendering': {
                'quality/driver/driver_name': '"GLES2"',
                'quality/driver/driver_name.mobile': '"GLES2"',
                'vram_compression/import_etc': 'true',
                'vram_compression/import_etc2': 'true',
            },
            'input_devices': {
                'pointing/emulate_touch_from_mouse': 'true',
                'pointing/emulate_mouse_from_touch': 'true',
            },
            'autoload': autoload,
        }
        if is_csharp:
            values['mono'] = {'export/include_scripts_content': 'false'}
    changed = set_project_settings(project_file, values)
    patches = ['project.godot'] if changed else []
    overlay_template = _godot_template_dir() / TOUCH_OVERLAY_NAME
    if not overlay_template.is_file():
        raise GodotBackendError(f'Missing Godot touch overlay template: {overlay_template}')
    overlay_text = overlay_template.read_text(encoding='utf-8')
    overlay_target = project / TOUCH_OVERLAY_NAME
    existing_overlay = None
    if overlay_target.is_file():
        try:
            existing_overlay = overlay_target.read_text(encoding='utf-8-sig')
        except OSError:
            existing_overlay = None
    if existing_overlay != overlay_text:
        overlay_target.write_text(overlay_text, encoding='utf-8')
        patches.append(TOUCH_OVERLAY_NAME)
    for path in sorted(project.rglob('*.gd'), key=lambda item: str(item).casefold()):
        name = path.name.lower()
        if name == 'patch_loader.gd':
            function = _insert_android_guard(path, 'loader')
        elif name == 'save_dir.gd':
            function = _insert_android_guard(path, 'save')
        else:
            continue
        if function:
            patches.append(path.relative_to(project).as_posix())
    return patches


def _project_icon(project):
    project_file = Path(project) / 'project.godot'
    text = project_file.read_text(encoding='utf-8-sig')
    match = re.search(r'^config/icon\s*=\s*"res://([^"]+)"', text, re.MULTILINE)
    candidates = []
    if match:
        candidates.append((Path(project) / match.group(1), 'res://' + match.group(1)))
    candidates.append((Path(project) / 'icon.png', 'res://icon.png'))
    for path, resource_path in candidates:
        if path.is_file():
            return resource_path
    return ''


def _config_escape(value):
    return json.dumps(str(value), ensure_ascii=False)[1:-1]


def _godot_template_dir():
    return Path(__file__).resolve().parents[1] / 'templates/godot'


def export_preset_template(engine_version):
    parsed = parse_engine_version(engine_version)
    major = int(parsed.split('.')[0])
    if major == 3:
        name = 'export_presets_v3.cfg'
    elif major == 4:
        name = 'export_presets.cfg'
    else:
        raise GodotBackendError(f'Unsupported Godot major version for export preset: {parsed}')
    return _godot_template_dir() / name


def render_export_preset(template_path, *, export_path, application_id, app_name,
                         release_template, debug_template, icon_resource=''):
    text = Path(template_path).read_text(encoding='utf-8')
    values = {
        '__EXPORT_PATH__': export_path,
        '__APPLICATION_ID__': application_id,
        '__APP_NAME__': app_name,
        '__RELEASE_TEMPLATE__': release_template,
        '__DEBUG_TEMPLATE__': debug_template,
        '__ICON_RESOURCE__': icon_resource,
    }
    for key, value in values.items():
        text = text.replace(key, _config_escape(value))
    return text


def _validate_project_support(project, report):
    project = Path(project)
    native = list(project.rglob('*.gdextension')) + list(project.rglob('*.gdnlib'))
    if native:
        names = ', '.join(path.relative_to(project).as_posix() for path in native[:5])
        raise GodotBackendError(f'GDExtension/GDNative projects are not supported: {names}')
    scripts = list(project.rglob('*.gd'))
    csharp = bool(report.get('mono_detected')) or project_is_csharp(project)
    if not scripts and not csharp:
        raise GodotBackendError('Recovered project contains no GDScript or C# sources')
    return csharp


def _copy_tree(source, destination):
    shutil.copytree(
        source,
        destination,
        dirs_exist_ok=True,
        copy_function=shutil.copy2,
        symlinks=True,
    )


GODOT_ENGINE = 'godot'
GODOT_RUNTIME_COLUMNS = (
    'engine', 'source_sha', 'artifact_sha', 'installed_sha',
    'audio', 'engine_gaps', 'verdict', 'notes',
)


def _godot_evidence_digest(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def godot_source_sha(source):
    """Deterministic SHA-256 over the original Godot source layer (read-only)."""
    path = Path(source).expanduser().resolve()
    info = detect_godot_source(path)
    if info is None:
        raise GodotBackendError(f'Unrecognized Godot source for evidence: {source}')
    root = path if path.is_dir() else path.parent
    files = []
    if info.kind == 'source_dir' and path.is_dir():
        skip = {'.git', '__pycache__', '.godot', '.import', 'node_modules'}
        for current, directories, names in os.walk(path):
            directories[:] = sorted(name for name in directories if name not in skip)
            for name in sorted(names):
                item = Path(current) / name
                if item.is_file():
                    files.append(item)
    else:
        files = list(info.inputs)

    def relative_name(item):
        try:
            return item.relative_to(root).as_posix()
        except ValueError:
            return item.name

    digest = hashlib.sha256()
    seen = set()
    for item in sorted(files, key=relative_name):
        rel = relative_name(item)
        if rel in seen:
            continue
        seen.add(rel)
        digest.update(b'file\0' + rel.encode('utf-8') + b'\0')
        with open(item, 'rb') as handle:
            for block in iter(lambda: handle.read(1 << 20), b''):
                digest.update(block)
        digest.update(b'\0')
    return digest.hexdigest()


def _godot_title_frame_bytes(re, asset_spec):
    raw = bytes((asset_spec or {}).get('bytes') or b'')
    if raw[:8] == re.PNG_MAGIC:
        return raw
    decoded = re.decode_image(raw)
    width, height, bpp, pixels = decoded['image']
    rgb = bytearray(width * height * 3)
    for index in range(width * height):
        offset = index * bpp
        if bpp >= 3:
            rgb[index * 3:index * 3 + 3] = pixels[offset:offset + 3]
        else:
            value = pixels[offset]
            rgb[index * 3:index * 3 + 3] = bytes((value, value, value))
    return re._encode_png_rgb(width, height, bytes(rgb))


def _godot_play_frame_bytes(re, title_size):
    width = max(8, min(48, int(title_size[0]) if title_size else 32))
    height = max(8, min(48, int(title_size[1]) if title_size else 24))
    rgb = bytearray()
    for y in range(height):
        for x in range(width):
            rgb.extend((
                (x * 37 + 20) % 256,
                (y * 53 + 60) % 256,
                ((x + y) * 29 + 90) % 256,
            ))
    return re._encode_png_rgb(width, height, bytes(rgb))


def _normalize_godot_frames(evidence_mod, out, engine, assets, frames):
    asset_spec = (assets.get('assets') or {}).get('title-background') or {}
    entries = []
    if frames is None:
        title_path = out / f'{engine}-title.png'
        title_path.write_bytes(_godot_title_frame_bytes(evidence_mod, asset_spec))
        play_path = out / f'{engine}-play-after.png'
        play_path.write_bytes(_godot_play_frame_bytes(evidence_mod, asset_spec.get('size')))
        entries = [
            {'step': 'title', 'path': title_path, 'asset': 'title-background'},
            {'step': 'play-scene', 'path': play_path, 'asset': 'visible'},
        ]
        return entries
    if isinstance(frames, dict):
        items = list(frames.items())
    else:
        items = []
        for item in frames:
            if isinstance(item, dict):
                items.append((item.get('step') or 'play-scene', item))
            elif isinstance(item, (tuple, list)) and len(item) >= 2:
                items.append((item[0], item[1]))
            else:
                raise GodotBackendError(
                    'frames entries must be (step, path) or dict with step/path')
    for index, (step, spec) in enumerate(items, start=1):
        safe_stage = re.sub(r'[^A-Za-z0-9_.-]+', '-', str(step)).strip('-') or 'frame'
        if isinstance(spec, dict):
            raw = spec.get('bytes')
            path = spec.get('path') or spec.get('frame')
            asset = spec.get('asset')
            raw_name = spec.get('name') or f'{engine}-{safe_stage}.png'
        else:
            raw = None
            path = spec
            asset = None
            raw_name = f'{engine}-{safe_stage}.png'
        if raw is not None:
            local = out / f'{index:02d}-{safe_stage}-{Path(raw_name).name}'
            local.write_bytes(bytes(raw))
        elif isinstance(path, (bytes, bytearray)):
            local = out / f'{index:02d}-{safe_stage}-{engine}.png'
            local.write_bytes(bytes(path))
        else:
            if path is None:
                raise GodotBackendError(f'frame {step} has no path')
            source = Path(path)
            if not source.is_file():
                raise GodotBackendError(f'frame file missing: {source}')
            local = out / f'{index:02d}-{safe_stage}-{source.name}'
            if source.resolve() != local.resolve():
                local.write_bytes(source.read_bytes())
        default_asset = 'title-background' if str(step) == 'title' else 'visible'
        entries.append({
            'step': str(step),
            'path': local,
            'asset': asset or default_asset,
        })
    return entries


def _build_godot_frame_rows(re, out, engine, assets, frames):
    entries = _normalize_godot_frames(re, out, engine, assets, frames)
    rows = []
    for entry in entries:
        step = entry['step']
        path = entry['path']
        try:
            verdict, score, _detail = re.evaluate_frame(engine, step, path, assets)
        except re.RenderEvidenceError as exc:
            raise GodotBackendError(f'godot frame evaluation failed: {exc}') from exc
        rows.append({
            'engine': engine,
            'step': step,
            'frame': path.name,
            'sha256': _godot_evidence_digest(path),
            'asset': entry['asset'],
            'score': score,
            'verdict': verdict,
        })
    if not any(row['step'] == 'title' for row in rows):
        raise GodotBackendError('frames must carry a title step')
    if not any(row['step'].startswith('play') or 'visual' in row['step']
               for row in rows):
        raise GodotBackendError('frames must carry a play/scene or visual step')
    return rows


def _godot_default_observations(frame_rows, audio, synthetic):
    observations = {
        'frames': frame_rows,
        'video': [],
        'substitutions': [],
    }
    if audio in ('non-silent', 'silent'):
        non_silent = audio == 'non-silent'
        observations['audio'] = {
            'records': [{'non_silent': non_silent, 'open_error': ''}],
            'errors': [] if non_silent else ['audio-plane:all-silent-or-open-error'],
        }
    else:
        observations['audio'] = None
    if synthetic:
        observations['translation'] = [{
            'step': 'translate-title',
            'state': 'passed',
            'counts': {'matched': 1, 'missed': 0, 'missing_glyphs': 0},
        }]
    else:
        observations['translation'] = []
    return observations


def _format_godot_runtime_row(row):
    return '\t'.join(str(row.get(column, '')) for column in GODOT_RUNTIME_COLUMNS)


def _write_godot_runtime_evidence(path, row):
    target = Path(path)
    lines = []
    replaced = False
    if target.is_file():
        try:
            existing = target.read_text(encoding='utf-8')
        except OSError as exc:
            raise GodotBackendError(f'cannot read {target}: {exc}') from exc
        for line in existing.splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            cols = line.split('\t')
            if (len(cols) > 1 and cols[0].strip() == 'engine'
                    and cols[1].strip() == 'source_sha'):
                continue
            if cols and cols[0].strip() == row['engine']:
                lines.append(_format_godot_runtime_row(row))
                replaced = True
            else:
                lines.append(line)
    if not replaced:
        lines.append(_format_godot_runtime_row(row))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        '\t'.join(GODOT_RUNTIME_COLUMNS) + '\n' + '\n'.join(lines) + '\n',
        encoding='utf-8')
    return target


def _godot_runtime_row(manifest_path, engine):
    manifest = Path(manifest_path)
    if not manifest.is_file():
        return None
    for line in manifest.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        cols = line.split('\t')
        if (len(cols) > 1 and cols[0].strip() == 'engine'
                and cols[1].strip() == 'source_sha'):
            continue
        if cols and cols[0].strip() == engine:
            return cols
    return None


class GodotBackend:
    def __init__(self, dependencies=None, toolchain_home=None):
        self.dependencies = dependencies or GodotDependencies()
        self.home = Path(toolchain_home or pc2android.TOOLCHAIN_HOME).expanduser().resolve()
        self.log_dir = None
        self._metadata_cache = {}

    def _command(self, stage, command, *, env=None, cwd=None, capture=False, allow_nonzero=False):
        try:
            output = self.dependencies.run_command(
                command, env=env, cwd=cwd, capture=capture
            )
        except subprocess.CalledProcessError as error:
            if self.log_dir and error.output:
                self._write_log(stage, error.output if isinstance(error.output, str) else str(error.output))
            if allow_nonzero and capture and error.output:
                return error.output if isinstance(error.output, str) else str(error.output)
            raise GodotBackendError(f'{stage} failed with exit code {error.returncode}') from error
        except OSError as error:
            raise GodotBackendError(f'{stage} could not start: {error}') from error
        if capture and self.log_dir:
            self._write_log(stage, output or '')
        return output or ''

    def _write_log(self, stage, text):
        if not self.log_dir:
            return
        safe = re.sub(r'[^A-Za-z0-9_.-]+', '-', stage)
        (self.log_dir / f'{safe}.log').write_text(text, encoding='utf-8')

    def _install_pinned_tool(self, kind):
        system, arch = _host_platform()
        if kind == 'gore':
            version = GORE_VERSION
            key = f'macos-{arch}' if system == 'darwin' else f'linux-{arch}'
            archive_name = f'{key}.tar.gz'
            url = f'https://github.com/figurophobia/gore/releases/download/v{version}/{archive_name}'
            expected = GORE_SHA256[key]
            target = self.home / f'gore-v{version}'
            version_args = ['--version']
            version_pattern = re.compile(rf'(?<!\d){re.escape(version)}(?!\d)')
        else:
            version = GDRE_VERSION
            key = 'macos' if system == 'darwin' else 'linux'
            archive_name = f'GDRE_tools-v{version}-{key}.zip'
            url = f'https://github.com/GDRETools/gdsdecomp/releases/download/v{version}/{archive_name}'
            expected = GDRE_SHA256[key]
            target = self.home / f'gdre-v{version}'
            version_args = ['--gdre-version']
            version_pattern = re.compile(rf'(?<!\d){re.escape(version)}(?!\d)')

        def locate(root):
            names = ['gore'] if kind == 'gore' else self._gdre_binary_names(system, arch)
            for name in names:
                matches = sorted(root.rglob(name), key=lambda path: str(path).casefold())
                for match in matches:
                    if match.is_file():
                        return match
            return None

        binary = locate(target) if target.is_dir() else None
        if binary:
            output = self._command(f'{kind}-version', [binary, *version_args], capture=True, allow_nonzero=True)
            if not version_pattern.search(output):
                raise GodotBackendError(f'{kind} tool version mismatch: {output.strip()!r}')
            return binary

        self.home.mkdir(parents=True, exist_ok=True)
        downloads = self.home / 'downloads'
        archive = downloads / archive_name
        self.dependencies.download_file(url, archive)
        _verify_digest(archive, 'sha256', expected, f'{kind} {version}')
        temporary = Path(tempfile.mkdtemp(prefix=f'extract-{kind}-', dir=downloads))
        try:
            self.dependencies.extract_archive(archive, temporary)
            binary = locate(temporary)
            if not binary:
                raise GodotBackendError(f'{kind} archive does not contain the expected binary')
            if target.exists():
                shutil.rmtree(target)
            target.mkdir(parents=True)
            _copy_tree(temporary, target)
            binary = locate(target)
            if not binary:
                raise GodotBackendError(f'{kind} installation did not produce a usable binary')
            binary.chmod(0o755)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
        output = self._command(f'{kind}-version', [binary, *version_args], capture=True, allow_nonzero=True)
        if not version_pattern.search(output):
            raise GodotBackendError(f'{kind} tool version mismatch: {output.strip()!r}')
        self.dependencies.record_remediation(f'installed {kind} {version} at {binary}')
        return binary

    @staticmethod
    def _gdre_binary_names(system, arch):
        if system == 'darwin':
            preferred = 'gdre_tools.arm64' if arch == 'arm64' else 'gdre_tools.x86_64'
            return ['Godot RE Tools', preferred, 'gdre_tools']
        preferred = 'gdre_tools.aarch64' if arch == 'aarch64' else 'gdre_tools.x86_64'
        return [preferred, 'gdre_tools']

    def _godot_metadata(self, version):
        tag = godot_release_tag(version)
        if tag not in self._metadata_cache:
            url = (
                'https://raw.githubusercontent.com/godotengine/godot-builds/'
                f'{tag}/releases/godot-{tag}.json'
            )
            try:
                metadata = json.loads(self.dependencies.fetch_text(url))
            except (OSError, ValueError) as error:
                raise GodotBackendError(f'Cannot fetch Godot {version} release metadata: {error}') from error
            self._metadata_cache[tag] = metadata
        return self._metadata_cache[tag]

    @staticmethod
    def _metadata_checksum(metadata, filename):
        for entry in metadata.get('files', []):
            if entry.get('filename') == filename:
                checksum = str(entry.get('checksum', ''))
                if re.fullmatch(r'[0-9a-fA-F]{128}', checksum):
                    return checksum
        raise GodotBackendError(f'Godot release metadata has no SHA512 for {filename}')

    @staticmethod
    def _find_editor(root):
        root = Path(root)
        for bundle in ('Godot.app', 'Godot_mono.app'):
            mac = root / bundle / 'Contents/MacOS/Godot'
            if mac.is_file():
                return mac
        for path in sorted(root.rglob('Godot*'), key=lambda item: str(item).casefold()):
            if path.is_file() and path.suffix.lower() not in ('.zip', '.tpz', '.dll'):
                return path
        return None

    def _checked_editor(self, binary, version, mono=False):
        output = self._command('godot-version', [binary, '--version'], capture=True)
        reported = parse_engine_version(output)
        reported_mono = '.mono' in output.lower()
        if reported != parse_engine_version(version):
            raise GodotBackendError(
                f'Godot editor version mismatch: expected {version}, got {output.strip()!r}'
            )
        if bool(mono) and not reported_mono:
            raise GodotBackendError(
                f'Godot {version} .NET/Mono editor is required for C# projects; got {output.strip()!r}'
            )
        if not mono and reported_mono:
            raise GodotBackendError(
                f'Godot editor version mismatch: expected non-Mono {version}, got {output.strip()!r}'
            )
        return binary

    def ensure_godot_editor(self, version, mono=False):
        version = parse_engine_version(version)
        target = self.home / 'godot' / 'editors' / (version + ('.mono' if mono else ''))
        binary = self._find_editor(target) if target.is_dir() else None
        if binary:
            return self._checked_editor(binary, version, mono=mono)
        filename = editor_asset_name(version, mono=mono)
        metadata = self._godot_metadata(version)
        expected = self._metadata_checksum(metadata, filename)
        url = f'https://github.com/godotengine/godot-builds/releases/download/{godot_release_tag(version)}/{filename}'
        downloads = self.home / 'downloads'
        downloads.mkdir(parents=True, exist_ok=True)
        archive = downloads / filename
        self.dependencies.download_file(url, archive)
        _verify_digest(archive, 'sha512', expected, f'Godot {version} editor')
        temporary = Path(tempfile.mkdtemp(prefix='extract-godot-editor-', dir=downloads))
        try:
            self.dependencies.extract_archive(archive, temporary)
            binary = self._find_editor(temporary)
            if not binary:
                raise GodotBackendError('Godot editor archive does not contain an editor binary')
            if target.exists():
                shutil.rmtree(target)
            target.mkdir(parents=True)
            _copy_tree(temporary, target)
            binary = self._find_editor(target)
            if not binary:
                raise GodotBackendError('Godot editor installation is incomplete')
            binary.chmod(0o755)
            (binary.parent / '._sc_').write_text('', encoding='utf-8')
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
        binary = self._checked_editor(binary, version, mono=mono)
        self.dependencies.record_remediation(f'installed Godot {version} editor at {binary}')
        return binary

    @staticmethod
    def _valid_templates(directory, version, mono=False):
        directory = Path(directory)
        required = ('version.txt', 'android_release.apk', 'android_debug.apk', 'android_source.zip')
        if not all((directory / name).is_file() for name in required):
            return False
        try:
            reported = (directory / 'version.txt').read_text(encoding='utf-8').strip()
        except OSError:
            return False
        return reported == template_dir_name(version, mono=mono)

    def ensure_godot_templates(self, version, mono=False):
        version = parse_engine_version(version)
        target = managed_template_dir(self.home, version, mono=mono)
        if self._valid_templates(target, version, mono=mono):
            return target
        filename = template_archive_name(version, mono=mono)
        metadata = self._godot_metadata(version)
        expected = self._metadata_checksum(metadata, filename)
        url = f'https://github.com/godotengine/godot-builds/releases/download/{godot_release_tag(version)}/{filename}'
        downloads = self.home / 'downloads'
        downloads.mkdir(parents=True, exist_ok=True)
        archive = downloads / filename
        self.dependencies.download_file(url, archive)
        _verify_digest(archive, 'sha512', expected, f'Godot {version} export templates')
        temporary = Path(tempfile.mkdtemp(prefix='extract-godot-templates-', dir=downloads))
        try:
            self.dependencies.extract_archive(archive, temporary)
            inner = temporary / 'templates'
            source = inner if inner.is_dir() else temporary
            if target.exists():
                shutil.rmtree(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            _copy_tree(source, target)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
        if not self._valid_templates(target, version, mono=mono):
            raise GodotBackendError(f'Godot {version} export templates are incomplete or mismatched')
        self.dependencies.record_remediation(f'installed Godot {version} export templates at {target}')
        return target

    def ensure_csharp_sdk(self, version):
        version = parse_engine_version(version)
        major = int(version.split('.')[0])
        label = toolchain_label(version, True)
        if major == 4:
            dotnet = self.dependencies.which_tool('dotnet')
            if not dotnet:
                raise GodotBackendError(
                    f'{label} toolchain is missing: .NET SDK (dotnet) was not found on PATH; '
                    f'install the .NET SDK to export {label}'
                )
            return {'dotnet': dotnet}
        found = {}
        for name in ('msbuild', 'mono', 'dotnet'):
            path = self.dependencies.which_tool(name)
            if path:
                found[name] = path
        if not found:
            raise GodotBackendError(
                f'{label} toolchain is missing: Mono SDK (msbuild/mono) or dotnet SDK was not found on PATH; '
                f'install the Mono or .NET SDK to export {label}'
            )
        return found

    def ensure_version_toolchain(self, version, is_csharp=False):
        version = parse_engine_version(version)
        major = int(version.split('.')[0])
        if major not in SUPPORTED_GODOT_MAJORS:
            raise GodotBackendError(f'Unsupported Godot engine version: {version}')
        label = toolchain_label(version, is_csharp)
        sdk = self.ensure_csharp_sdk(version) if is_csharp else None
        try:
            editor = self.ensure_godot_editor(version, mono=is_csharp)
            templates = self.ensure_godot_templates(version, mono=is_csharp)
        except GodotBackendError as error:
            if major == 3:
                raise GodotBackendError(
                    f'Godot 3 toolchain is missing for {label}: Godot 3 editor and Godot 3 Android export '
                    f'templates are required ({error})'
                ) from error
            if is_csharp:
                raise GodotBackendError(
                    f'{label} toolchain is missing: Mono/.NET Godot editor and Mono/.NET Android export '
                    f'templates are required ({error})'
                ) from error
            raise
        return {
            'editor': editor,
            'templates': templates,
            'toolchain_label': label,
            'csharp_sdk': sdk,
        }

    def _install_platform_tools(self, sdk):
        sdk = Path(sdk)
        base = 'https://dl.google.com/android/repository/'
        try:
            root = ElementTree.fromstring(self.dependencies.fetch_text(base + 'repository2-3.xml'))
        except (OSError, ElementTree.ParseError) as error:
            raise GodotBackendError(f'Cannot fetch Android repository metadata: {error}') from error
        host_os = 'macosx' if platform.system() == 'Darwin' else 'linux'
        metadata = None
        for package in root.iter():
            if not package.tag.endswith('remotePackage') or package.get('path') != 'platform-tools':
                continue
            for archive in package.iter():
                if not archive.tag.endswith('archive'):
                    continue
                host = next((child.text.strip() for child in archive if child.tag.endswith('host-os')), '')
                if host and host != host_os:
                    continue
                complete = next((child for child in archive if child.tag.endswith('complete')), None)
                if complete is not None:
                    metadata = {child.tag.split('}')[-1]: (child.text or '').strip() for child in complete}
                    break
            if metadata:
                break
        if not metadata:
            raise GodotBackendError('Android repository does not provide platform-tools for this host')
        downloads = self.home / 'downloads'
        archive = downloads / Path(metadata['url']).name
        self.dependencies.download_file(base + metadata['url'], archive)
        if archive.stat().st_size != int(metadata['size']):
            raise GodotBackendError('Android platform-tools download size mismatch')
        if _file_digest(archive, 'sha1') != metadata['checksum'].lower():
            raise GodotBackendError('Android platform-tools download checksum mismatch')
        temporary = Path(tempfile.mkdtemp(prefix='extract-platform-tools-', dir=downloads))
        try:
            self.dependencies.extract_archive(archive, temporary)
            source = temporary / 'platform-tools'
            if not source.is_dir():
                source = temporary
            target = sdk / 'platform-tools'
            if target.exists():
                shutil.rmtree(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            _copy_tree(source, target)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
        adb = target / ('adb.exe' if os.name == 'nt' else 'adb')
        if not adb.is_file():
            raise GodotBackendError('Android platform-tools installation did not produce adb')
        self.dependencies.record_remediation(f'installed Android platform-tools at {target}')
        return target

    def ensure_android_toolchain(self, args):
        sdk = Path(args.sdk).expanduser() if getattr(args, 'sdk', None) else None
        java_home = Path(args.java_home).expanduser() if getattr(args, 'java_home', None) else None

        def valid_sdk(path):
            return bool(path and (path / f'build-tools/{BUILD_TOOLS}/apksigner').is_file()
                        and (path / f'build-tools/{BUILD_TOOLS}/zipalign').is_file()
                        and (path / f'build-tools/{BUILD_TOOLS}/aapt2').is_file()
                        and (path / f'platforms/android-{ANDROID_PLATFORM}/android.jar').is_file())

        def valid_java(path):
            return bool(path and (path / 'bin/java').is_file() and (path / 'bin/keytool').is_file())

        if not valid_sdk(sdk) or not valid_java(java_home):
            toolchain = self.dependencies.ensure_toolchain(need_browser=False, need_gradle=False)
            sdk = sdk if valid_sdk(sdk) else Path(toolchain['sdk'])
            java_home = java_home if valid_java(java_home) else Path(toolchain['java_home'])
        if not valid_sdk(sdk) or not valid_java(java_home):
            raise GodotBackendError('Android SDK build-tools 36.0.0/platform 36 and JDK 17+ are required')
        adb = sdk / 'platform-tools' / ('adb.exe' if os.name == 'nt' else 'adb')
        if not adb.is_file():
            self._install_platform_tools(sdk)
        args.sdk = sdk.resolve()
        args.java_home = java_home.resolve()
        return {'sdk': args.sdk, 'java_home': args.java_home}

    def ensure_debug_keystore(self, java_home):
        keytool = Path(java_home) / 'bin/keytool'
        keystore = self.home / 'godot' / 'debug.keystore'
        if keystore.is_file():
            output = self._command(
                'keystore-check',
                [keytool, '-list', '-keystore', keystore, '-storepass', DEBUG_KEYSTORE_PASSWORD,
                 '-alias', DEBUG_KEYSTORE_ALIAS],
                capture=True,
            )
            if DEBUG_KEYSTORE_ALIAS in output:
                return keystore
            keystore.unlink()
        keystore.parent.mkdir(parents=True, exist_ok=True)
        self._command(
            'keystore-create',
            [keytool, '-genkeypair', '-keystore', keystore, '-storepass', DEBUG_KEYSTORE_PASSWORD,
             '-keypass', DEBUG_KEYSTORE_PASSWORD, '-alias', DEBUG_KEYSTORE_ALIAS,
             '-dname', 'CN=Android Debug,O=Android,C=US', '-keyalg', 'RSA', '-keysize', '2048',
             '-validity', '10000', '-noprompt'],
            capture=True,
        )
        if not keystore.is_file():
            raise GodotBackendError('Debug keystore generation did not produce a keystore')
        self.dependencies.record_remediation(f'created Android debug keystore at {keystore}')
        return keystore

    def _extract_packs(self, source_info, gore, workdir):
        extracted = []
        versions = []
        for index, pack in enumerate(source_info.inputs):
            info = self._command('gore-info', [gore, 'info', pack], capture=True)
            self._write_log(f'gore-info-{index}', info)
            try:
                versions.append(parse_gore_info_version(info))
            except GodotBackendError as error:
                raise GodotBackendError(f'Cannot determine Godot version for {pack}: {error}') from error
            destination = workdir / 'packs' / f'{index:03d}'
            destination.parent.mkdir(parents=True, exist_ok=True)
            output = self._command('gore-extract', [gore, 'extract', pack, '-o', destination], capture=True)
            if re.search(r'files? failed the MD5 check', output, re.I):
                raise GodotBackendError(f'gore reported checksum failures while extracting {pack}')
            if not destination.is_dir() or not any(path.is_file() for path in destination.rglob('*')):
                raise GodotBackendError(f'gore did not extract any files from {pack}')
            extracted.append((pack, destination))
        unique_versions = sorted(set(versions), key=lambda value: tuple(int(part) for part in re.findall(r'\d+', value)))
        if len(unique_versions) != 1:
            raise GodotBackendError(f'Godot packs report different engine versions: {unique_versions}')
        return extracted, unique_versions[0]

    @staticmethod
    def _merge_packs(extracted, merged, base_hint=None):
        bases = []
        for pack, directory in extracted:
            if any((directory / name).is_file() for name in PROJECT_CONFIG_NAMES):
                bases.append((pack, directory))
        if base_hint:
            hinted = [item for item in bases if item[0] == base_hint]
            if len(hinted) != 1:
                raise GodotBackendError(f'Base Godot pack hint has no unique project config: {base_hint}')
            base_pack, base_directory = hinted[0]
        elif len(bases) == 1:
            base_pack, base_directory = bases[0]
        elif len(bases) == 1:
            base_pack, base_directory = bases[0]
        elif bases:
            names = ', '.join(str(item[0]) for item in bases)
            raise GodotBackendError(f'Cannot choose the base Godot pack unambiguously: {names}')
        else:
            raise GodotBackendError('No extracted Godot pack contains project.binary/project.godot/engine.cfg')
        merged.mkdir(parents=True)
        for pack, directory in extracted:
            if directory == base_directory:
                continue
            _copy_tree(directory, merged)
        _copy_tree(base_directory, merged)
        return base_pack

    def _recover_project(self, merged, project, gdre, workdir):
        env = os.environ.copy()
        isolated_home = workdir / 'home'
        isolated_home.mkdir(parents=True)
        env.update({
            'HOME': str(isolated_home),
            'XDG_DATA_HOME': str(isolated_home / '.local/share'),
            'XDG_CONFIG_HOME': str(isolated_home / '.config'),
            'APPDATA': str(isolated_home / 'AppData/Roaming'),
            'LOCALAPPDATA': str(isolated_home / 'AppData/Local'),
        })
        command = [
            gdre,
            '--headless',
            f'--recover={merged}',
            f'--output={project}',
            '--setting=write_json_report=true',
            '--setting=download_plugins=false',
            '--setting=Exporter/GDExtension/make_editor_copy=false',
            '--setting=Recovery/clear_output_dir_except_git_before_full_recovery=false',
        ]
        self._command('gdre-recover', command, env=env, capture=True)
        report_path = project / 'gdre_export.json'
        if not report_path.is_file():
            raise GodotBackendError('GDRE did not produce gdre_export.json')
        try:
            report = json.loads(report_path.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError) as error:
            raise GodotBackendError(f'Cannot parse GDRE recovery report: {error}') from error
        return report, report_path

    def _write_editor_setup(self, project, tools):
        script = Path(project) / 'pc2android_editor_setup.gd'
        values = {
            'export/android/android_sdk_path': str(tools['sdk']),
            'export/android/java_sdk_path': str(tools['java_home']),
            'export/android/debug_keystore': str(tools['keystore']),
            'export/android/debug_keystore_user': DEBUG_KEYSTORE_ALIAS,
            'export/android/debug_keystore_pass': DEBUG_KEYSTORE_PASSWORD,
        }
        lines = ['extends SceneTree', '', 'func _init():']
        for key, value in values.items():
            lines.append(f'\tEditorSettings.set_setting({json.dumps(key)}, {json.dumps(str(value))})')
        lines += ['\tquit()', '']
        script.write_text('\n'.join(lines), encoding='utf-8')
        return script

    @staticmethod
    def _write_license_assets(project, version):
        project = Path(project)
        source = Path(__file__).resolve().parents[1] / 'templates/godot/licenses'
        destination = project / 'licenses'
        destination.mkdir(parents=True, exist_ok=True)
        for path in sorted(source.glob('*.txt')):
            shutil.copy2(path, destination / path.name)
        notice = '\n'.join([
            'game-pc2and Godot backend',
            f'Godot Engine: {version} (MIT)',
            f'gore: {GORE_VERSION} (MIT)',
            f'GDRE Tools: {GDRE_VERSION} (MIT)',
            'Sources:',
            'https://github.com/godotengine/godot',
            'https://github.com/figurophobia/gore',
            'https://github.com/GDRETools/gdsdecomp',
            'Recovered game resources remain subject to the game owner\'s authorization.',
            '',
        ])
        (destination / 'GODOT-SOURCE.txt').write_text(notice, encoding='utf-8')
        return destination

    def _export_unsigned_apk(self, args, project, workdir, tools, version):
        project = Path(project)
        templates = Path(tools['templates'])
        build = workdir / 'build'
        build.mkdir(parents=True)
        unsigned = build / 'godot-unsigned.apk'
        parsed = parse_engine_version(version)
        major = int(parsed.split('.')[0])
        template_path = export_preset_template(parsed)
        preset = render_export_preset(
            template_path,
            export_path=unsigned,
            application_id=args.application_id,
            app_name=args.name,
            release_template=templates / 'android_release.apk',
            debug_template=templates / 'android_debug.apk',
            icon_resource=_project_icon(project),
        )
        (project / 'export_presets.cfg').write_text(preset, encoding='utf-8')
        setup_script = self._write_editor_setup(project, tools)
        env = os.environ.copy()
        env.update({
            'JAVA_HOME': str(tools['java_home']),
            'ANDROID_HOME': str(tools['sdk']),
            'ANDROID_SDK_ROOT': str(tools['sdk']),
            'GODOT_SILENCE_ROOT_WARNING': '1',
        })
        window_flag = '--no-window' if major == 3 else '--headless'
        try:
            self._command(
                'godot-editor-settings',
                [tools['editor'], window_flag, '--editor', '--path', project, '--script',
                 'res://pc2android_editor_setup.gd'],
                env=env,
                capture=True,
            )
        finally:
            setup_script.unlink(missing_ok=True)
        if major == 3:
            self._command(
                'godot-import',
                [tools['editor'], window_flag, '--editor', '--quit', '--path', project],
                env=env,
                capture=True,
            )
            self._command(
                'godot-export-release',
                [tools['editor'], window_flag, '--path', project, '--export', 'Android', unsigned],
                env=env,
                capture=True,
            )
        else:
            self._command(
                'godot-import',
                [tools['editor'], window_flag, '--path', project, '--import'],
                env=env,
                capture=True,
            )
            self._command(
                'godot-export-release',
                [tools['editor'], window_flag, '--path', project, '--export-release', 'Android', unsigned],
                env=env,
                capture=True,
            )
        if not unsigned.is_file() or unsigned.stat().st_size == 0:
            raise GodotBackendError('Godot export reported success but did not produce an APK')
        return unsigned

    @staticmethod
    def _verify_apk_contents(apk, major=None):
        try:
            with zipfile.ZipFile(apk) as archive:
                bad = archive.testzip()
                if bad is not None:
                    raise GodotBackendError(f'APK CRC verification failed: {bad}')
                names = set(archive.namelist())
        except (OSError, zipfile.BadZipFile) as error:
            raise GodotBackendError(f'Invalid APK: {error}') from error
        for library in ('libgodot_android.so', 'libc++_shared.so'):
            required = f'lib/{ANDROID_ABI}/{library}'
            if required not in names:
                raise GodotBackendError(f'Godot APK is missing {required}')
        has_godot4 = any(name.startswith('assets/.godot/exported/') for name in names)
        has_godot3 = (
            'assets/project.binary' in names
            or 'assets/main.pck' in names
            or any(name.startswith('assets/.import/') for name in names)
        )
        if major == 4:
            has_exported = has_godot4
        elif major == 3:
            has_exported = has_godot3
        elif major is None:
            has_exported = has_godot4 or has_godot3
        else:
            raise GodotBackendError(f'Unsupported Godot major version: {major}')
        if not has_exported:
            raise GodotBackendError('Godot APK is missing exported project resources')
        for notice in ('GODOT-SOURCE.txt', 'GORE-MIT.txt', 'GDRE-MIT.txt', 'GODOT-MIT.txt', 'GODOT-COPYRIGHT.txt'):
            required = f'assets/licenses/{notice}'
            if required not in names:
                raise GodotBackendError(f'Godot APK is missing {required}')
        assets = [name for name in names if name.startswith('assets/') and not name.startswith('assets/dexopt/')]
        if not assets:
            raise GodotBackendError('Godot APK is missing bundled assets')
        return len(assets)

    def _copy_recovery_artifacts(self, project, report_path, artifacts):
        artifacts.mkdir(parents=True, exist_ok=True)
        destination = artifacts / 'gdre_export.json'
        shutil.copy2(report_path, destination)
        log = Path(project) / 'gdre_export.log'
        if log.is_file():
            shutil.copy2(log, artifacts / 'gdre_export.log')
        return destination

    def write_unified_evidence(self, source, artifact, out_dir, *,
                               installed_sha=None, frames=None,
                               observations=None, audio=None,
                               engine_gaps=None, verdict=None, notes=None,
                               allow_synthetic_frames=False):
        re = render_evidence
        engine = GODOT_ENGINE
        source_root = Path(source)
        artifact_path = Path(artifact)
        if not artifact_path.is_file():
            raise GodotBackendError(f'artifact layer missing: {artifact_path}')
        if installed_sha is None or not str(installed_sha).strip():
            raise GodotBackendError(
                'installed_sha is required: pass the measured installed base.apk sha256')
        installed = str(installed_sha).lower().strip()
        if not re.SHA256_RE.match(installed):
            raise GodotBackendError(
                f'installed_sha must be a 64-hex SHA-256: {installed!r}')
        synthetic = bool(allow_synthetic_frames)
        if frames is None and not synthetic:
            raise GodotBackendError(
                'frames must be explicitly provided (real frame captures); '
                'allow_synthetic_frames=True is for no-device synthetic fixtures only')
        out = Path(out_dir)
        try:
            assets = re.expected_assets(engine, source_root)
            resources = re.derive_expected_resources(engine, source_root)
        except re.RenderEvidenceError as exc:
            raise GodotBackendError(
                f'godot evidence derivation failed: {exc}') from exc
        source_sha = godot_source_sha(source_root)
        artifact_sha = _godot_evidence_digest(artifact_path)
        if synthetic:
            if audio is None:
                audio = 'non-silent'
            if engine_gaps is None:
                engine_gaps = 0
        audio_value = str(audio).strip() if audio is not None else 'unverified'
        if audio_value not in ('non-silent', 'silent', 'unverified'):
            raise GodotBackendError(f'invalid audio observation: {audio_value!r}')
        if engine_gaps is None:
            engine_gaps_value = 'unverified'
        else:
            try:
                gaps_int = int(engine_gaps)
            except (TypeError, ValueError) as exc:
                raise GodotBackendError(
                    f'invalid engine_gaps: {engine_gaps!r}') from exc
            if gaps_int < 0:
                raise GodotBackendError(f'invalid engine_gaps: {gaps_int}')
            engine_gaps_value = gaps_int
        if observations and not isinstance(observations, dict):
            raise GodotBackendError('observations must be a mapping')
        if verdict is not None and verdict not in ('pass', 'fail'):
            raise GodotBackendError(f'invalid verdict: {verdict!r}')
        out.mkdir(parents=True, exist_ok=True)
        try:
            frame_rows = _build_godot_frame_rows(re, out, engine, assets, frames)
            frames_manifest = re.write_frames_manifest(
                out / f'delivery-frames-{engine}.tsv', frame_rows,
                engine=engine, artifact_sha=artifact_sha)
            observations_doc = _godot_default_observations(
                frame_rows, audio_value, synthetic)
            if observations:
                for key, value in observations.items():
                    if key in ('frames', 'audio'):
                        continue
                    observations_doc[key] = value
            resource_rows, inventory_source = re.build_resource_manifest_rows(
                engine, resources, observations_doc)
            if inventory_source != 'derived':
                raise GodotBackendError(
                    f"expected inventory_source='derived' for {engine}, "
                    f"got {inventory_source!r}")
            resources_manifest = re.write_resources_manifest(
                out / f'delivery-resources-{engine}.tsv', resource_rows,
                engine=engine, artifact_sha=artifact_sha,
                inventory_source=inventory_source)
            frame_errors = re.verify_frames_manifest(
                frames_manifest, engine, artifact_sha=artifact_sha)
            resource_errors = re.verify_resource_manifest(
                resources_manifest, engine, artifact_sha=artifact_sha,
                game_dir=source_root)
        except re.RenderEvidenceError as exc:
            raise GodotBackendError(
                f'godot unified evidence failed: {exc}') from exc
        blockers = list(frame_errors) + list(resource_errors)
        if installed != artifact_sha:
            blockers.append(f'sha-mismatch:{engine}:{artifact_sha}!={installed}')
        if engine_gaps_value != 0:
            blockers.append(f'nonzero-engine-gap:{engine}:{engine_gaps_value}')
        if audio_value != 'non-silent':
            blockers.append(f'audio-not-verified:{engine}:{audio_value}')
        if verdict is None:
            verdict_value = 'pass' if not blockers else 'fail'
        elif verdict == 'pass' and blockers:
            raise GodotBackendError(
                'refusing verdict=pass with failing checks: ' + '; '.join(blockers))
        else:
            verdict_value = verdict
        if notes is None:
            inventory = resources.get('inventory') or {}
            counts = ','.join(
                f"{kind}={int((inventory.get(kind) or {}).get('count', 0))}"
                for kind in ('image', 'audio', 'video', 'font'))
            notes = f'unified-tsv derived({counts})'
        notes_text = str(notes).replace('\t', ' ').replace('\n', ' ').strip()
        if synthetic and 'synthetic_fixture' not in notes_text:
            notes_text = (f'{notes_text};synthetic_fixture'
                          if notes_text else 'synthetic_fixture')
        runtime_path = _write_godot_runtime_evidence(
            out / 'runtime-evidence.tsv',
            {
                'engine': engine,
                'source_sha': source_sha,
                'artifact_sha': artifact_sha,
                'installed_sha': installed,
                'audio': audio_value,
                'engine_gaps': engine_gaps_value,
                'verdict': verdict_value,
                'notes': notes_text,
            })
        return {
            'engine': engine,
            'source_sha': source_sha,
            'artifact_sha': artifact_sha,
            'installed_sha': installed,
            'verdict': verdict_value,
            'blockers': blockers,
            'frames_manifest': str(frames_manifest),
            'resources_manifest': str(resources_manifest),
            'runtime_manifest': str(runtime_path),
        }

    def verify_unified_evidence(self, tsv_dir, artifact_sha=None, source=None,
                                game_dir=None):
        re = render_evidence
        engine = GODOT_ENGINE
        base = Path(tsv_dir)
        manifest = base / 'runtime-evidence.tsv'
        blockers = []
        row = _godot_runtime_row(manifest, engine)
        if not manifest.is_file():
            blockers.append(f'missing-runtime-evidence:{engine}')
        elif row is None:
            blockers.append(f'engine-not-bound:{engine}')
        elif len(row) < len(GODOT_RUNTIME_COLUMNS):
            blockers.append(f'malformed-runtime-evidence:{engine}')
        else:
            src_sha = row[1].strip().lower()
            if not re.SHA256_RE.match(src_sha):
                blockers.append(f'malformed-runtime-evidence:{engine}:source_sha')
            effective_source = source if source is not None else game_dir
            if effective_source is not None:
                expected_src_sha = godot_source_sha(effective_source)
                if src_sha != expected_src_sha:
                    blockers.append(
                        f'source-sha-mismatch:{engine}:{src_sha}!={expected_src_sha}')
            art_sha = row[2].strip().lower()
            inst_sha = row[3].strip().lower()
            if not re.SHA256_RE.match(art_sha):
                blockers.append(f'malformed-runtime-evidence:{engine}:artifact_sha')
            if art_sha != inst_sha:
                blockers.append(f'sha-mismatch:{engine}:{art_sha}!={inst_sha}')
            if artifact_sha is not None and art_sha != str(artifact_sha).lower():
                blockers.append(
                    f'runtime-artifact-sha-mismatch:{engine}:'
                    f'{art_sha}!={str(artifact_sha).lower()}')
            if row[4].strip() != 'non-silent':
                blockers.append(f'audio-not-verified:{engine}:{row[4].strip()}')
            if row[5].strip() != '0':
                blockers.append(f'nonzero-engine-gap:{engine}:{row[5].strip()}')
            if row[6].strip() != 'pass':
                blockers.append(f'verdict-not-pass:{engine}:{row[6].strip()}')
        game = game_dir if game_dir is not None else source
        blockers.extend(re.evaluate_frame_evidence_bound(
            manifest, engine, base, game_dir=game))
        deduped = []
        for item in blockers:
            if item not in deduped:
                deduped.append(item)
        return deduped

    def localize_project(self, project, args, source=None):
        """Apply the localization route to the staged Godot project copy.

        Returns a JSON-ready report, or ``None`` when the route is none or no
        translation source is available. Extraction and write-back run against
        the staged project so the original game tree stays untouched.
        """
        import copy
        import localization_table
        from workbook_template import find_workbook

        project = Path(project)
        source_path = Path(source) if source is not None else Path(getattr(args, 'source', project))
        requested = getattr(args, 'localization_source', None) or 'auto'
        if requested == 'none':
            return None
        adapter = pc2android.localization_adapters.adapter_for('godot')
        if adapter is None:
            return None
        terms = []
        table = None
        route = None
        translations = {}
        provided = {}
        if requested not in ('auto', 'workbook', 'hymt3'):
            explicit = Path(str(requested)).expanduser()
            if not explicit.is_file():
                raise GodotBackendError(f'Godot localization table not found: {explicit}')
            suffix = explicit.suffix.lower()
            if suffix == '.tsv':
                explicit_table = localization_table.read_table(explicit)
                provided = {
                    entry.key: (entry.source, entry.target)
                    for entry in explicit_table.entries if entry.target.strip()
                }
                translations = {
                    entry.source: entry.target
                    for entry in explicit_table.entries if entry.target.strip()
                }
            elif suffix == '.xlsx':
                loaded = pc2android.load_translation_workbook(explicit, include_unchanged=True)
                translations = {
                    key: value for key, value in loaded.items() if value and value.strip()
                }
            else:
                raise GodotBackendError(f'Unsupported Godot translation table: {explicit}')
            route = 'workbook' if (translations or provided) else 'none'
        else:
            try:
                plan_args = types.SimpleNamespace(**vars(args))
            except TypeError:
                plan_args = copy.copy(args)
            plan_args.engine = 'godot'
            plan = pc2android.plan_localization(project, plan_args)
            route = plan['route']
            table = plan.get('table')
            translations = plan.get('translations') or {}
            provided = plan.get('provided') or {}
            terms = plan.get('terms') or []
            if route == 'none':
                lookup_base = source_path.parent if source_path.is_file() else source_path
                found = find_workbook(lookup_base)
                found_table = localization_table.find_table(lookup_base)
                if found or found_table:
                    route = 'workbook'
                    if found:
                        translations = dict(found[1])
                    if found_table:
                        provided = {
                            entry.key: (entry.source, entry.target)
                            for entry in found_table[1].entries if entry.target.strip()
                        }
        if route == 'none':
            return None
        if table is None:
            table = adapter.extract(project)
        if route == 'workbook':
            shipped = {
                source_text: target
                for source_text, target in translations.items()
                if target and target.strip()
            }
            if shipped:
                table.fill_by_source(shipped)
            if provided:
                table.fill_by_key(provided)
        elif route == 'hymt3':
            rows = table.rows()
            if rows:
                translator = self.dependencies.translate_rows or pc2android.run_hymt3_translation
                result = translator(project, rows, args, adapter_name='godot', terms=terms)
                table.fill_by_source(result.get('translations') or {}, overwrite=True)
        else:
            raise GodotBackendError(f'Unsupported Godot localization route: {route!r}')
        if hasattr(pc2android, '_guard_localization_table'):
            pc2android._guard_localization_table(table, 'godot')
        apply_report = adapter.apply(project, table)
        font_report = adapter.post_apply(project, table) if apply_report.get('rows') else None
        summary = {
            'route': route,
            'apply': apply_report,
            'font': font_report,
        }
        print(
            f'Localization={route} matched={apply_report.get("matched", 0)} '
            f'rows={apply_report.get("rows", 0)} po={apply_report.get("po_path", "")}',
            flush=True,
        )
        return summary

    def run(self, args):
        source_info = detect_godot_source(args.source)
        if source_info is None:
            raise GodotBackendError(
                f'Unrecognized Godot source: {args.source}. Expected a .pck, an executable with an embedded Godot pack, '
                f'a project directory containing project.godot, or a directory containing packed sources.'
            )
        if not args.name or Path(args.name).name != args.name or args.name in ('.', '..'):
            raise GodotBackendError('Godot app name must be a safe filename component')
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+', args.application_id):
            raise GodotBackendError('Godot application-id must be a valid Java package name')
        out = Path(args.out).expanduser().resolve()
        out.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix=f'.{args.name}-Godot-work-', dir=out))
        self.log_dir = workdir / 'logs'
        self.log_dir.mkdir()
        final = out / f'{args.name}-Godot.apk'
        artifacts = out / f'{args.name}-Godot-recovery'
        try:
            print(json.dumps({
                'source': str(args.source),
                'engine': 'godot',
                'name': args.name,
                'application_id': args.application_id,
                'inputs': [str(path) for path in source_info.inputs],
                'source_kind': source_info.kind,
                'major_version': source_info.major_version,
                'config_version': source_info.config_version,
                'is_csharp': source_info.is_csharp,
            }, ensure_ascii=False, indent=2), flush=True)
            localization_summary = None
            if source_info.kind == 'source_dir':
                project = workdir / 'project'
                _copy_tree(source_info.source, project)
                metadata = read_project_metadata(project)
                if metadata is None:
                    raise GodotBackendError(
                        f'Godot source project has no supported project.godot metadata: {source_info.source}'
                    )
                export_version = metadata['engine_version']
                version_notes = []
                is_csharp = bool(metadata['is_csharp'])
                summary = {
                    'engine_version': export_version,
                    'major_version': metadata['major_version'],
                    'config_version': metadata['config_version'],
                    'is_csharp': is_csharp,
                    'scripts': sum(1 for _ in project.rglob('*.gd')) + sum(1 for _ in project.rglob('*.cs')),
                    'resources': 0,
                    'failed': 0,
                    'lossy_imports': 0,
                    'not_converted': 0,
                    'unsupported_types': 0,
                    'source_kind': 'source_dir',
                }
                base_pack = source_info.source
                _validate_project_support(project, {'mono_detected': is_csharp})
                patches = apply_android_compatibility(project, export_version)
                localization_summary = self.localize_project(project, args, source_info.source)
                self._write_license_assets(project, export_version)
                saved_report = None
            else:
                gore = self._install_pinned_tool('gore')
                gdre = self._install_pinned_tool('gdre')
                extracted, pack_version = self._extract_packs(source_info, gore, workdir)
                merged = workdir / 'merged'
                base_pack = self._merge_packs(extracted, merged, source_info.base_hint)
                project = workdir / 'project'
                report, report_path = self._recover_project(merged, project, gdre, workdir)
                summary = validate_recovery_report(report)
                is_csharp = bool(summary.get('is_csharp') or _validate_project_support(project, report))
                summary['is_csharp'] = is_csharp
                export_version, version_notes = reconcile_engine_version(
                    pack_version, summary['engine_version'], project
                )
                summary['gdre_detected_version'] = summary['engine_version']
                summary['pack_engine_version'] = pack_version
                summary['engine_version'] = export_version
                summary['source_kind'] = source_info.kind
                patches = apply_android_compatibility(project, export_version)
                localization_summary = self.localize_project(project, args, source_info.source)
                self._write_license_assets(project, export_version)
                saved_report = self._copy_recovery_artifacts(project, report_path, artifacts)
                report_path.unlink(missing_ok=True)
                (project / 'gdre_export.log').unlink(missing_ok=True)

            toolchain = self.ensure_version_toolchain(export_version, is_csharp=is_csharp)
            android = self.ensure_android_toolchain(args)
            tools = {
                **android,
                **toolchain,
                'keystore': self.ensure_debug_keystore(android['java_home']),
            }
            unsigned = self._export_unsigned_apk(args, project, workdir, tools, export_version)
            aligned = workdir / 'build/godot-aligned.apk'
            signed = workdir / 'build/godot-signed.apk'
            build_tools = android['sdk'] / f'build-tools/{BUILD_TOOLS}'
            self._command('zipalign', [build_tools / 'zipalign', '-f', '4', unsigned, aligned])
            self._command('apksigner-sign', [
                build_tools / 'apksigner', 'sign',
                '--ks', tools['keystore'],
                '--ks-key-alias', DEBUG_KEYSTORE_ALIAS,
                '--ks-pass', f'pass:{DEBUG_KEYSTORE_PASSWORD}',
                '--key-pass', f'pass:{DEBUG_KEYSTORE_PASSWORD}',
                '--out', signed, aligned,
            ])
            self.dependencies.verify_apk(args, signed)
            export_major = int(parse_engine_version(export_version).split('.')[0])
            asset_count = self._verify_apk_contents(signed, major=export_major)
            temporary = final.with_name(final.name + '.tmp')
            temporary.unlink(missing_ok=True)
            shutil.move(str(signed), temporary)
            os.replace(temporary, final)
            digest = self.dependencies.sha256(final)
            scope_label = toolchain_label(export_version, is_csharp)
            scope_report, scope_stdout = pipeline_scope_texts(export_version, scope_label)
            pipeline_report = {
                'source': str(args.source),
                'inputs': [str(path) for path in source_info.inputs],
                'base_pack': str(base_pack),
                'engine_version': summary['engine_version'],
                'engine_version_notes': version_notes,
                'source_kind': source_info.kind,
                'major_version': summary.get('major_version'),
                'config_version': summary.get('config_version'),
                'is_csharp': is_csharp,
                'toolchain_label': scope_label,
                'gdre_version': GDRE_VERSION,
                'gore_version': GORE_VERSION,
                'recovery': summary,
                'lossless_recovery': summary['lossy_imports'] == 0,
                'android_patches': patches,
                'localization': localization_summary,
                'apk': str(final),
                'sha256': digest,
                'assets': asset_count,
                'workdir': str(workdir) if getattr(args, 'keep_work', False) else None,
                'verified': ['apksigner', 'zipalign', 'crc', 'native_libs', 'assets'],
                'scope': scope_report,
            }
            evidence_dir = getattr(args, 'evidence_dir', None)
            unified_requested = bool(
                evidence_dir or getattr(args, 'installed_sha', None)
                or getattr(args, 'frames', None)
                or getattr(args, 'allow_synthetic_frames', False))
            if unified_requested:
                pipeline_report['unified_evidence'] = self.write_unified_evidence(
                    args.source,
                    final,
                    evidence_dir or (artifacts / 'unified-evidence'),
                    installed_sha=getattr(args, 'installed_sha', None),
                    frames=getattr(args, 'frames', None),
                    observations=getattr(args, 'observations', None),
                    audio=getattr(args, 'audio', None),
                    engine_gaps=getattr(args, 'engine_gaps', None),
                    allow_synthetic_frames=bool(
                        getattr(args, 'allow_synthetic_frames', False)),
                )
            artifacts.mkdir(parents=True, exist_ok=True)
            (artifacts / 'pipeline-report.json').write_text(
                json.dumps(pipeline_report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
            )
            print(f'APK={final}')
            print(f'SHA256={digest}')
            print(f'Godot={summary["engine_version"]}')
            if saved_report is not None:
                print(f'Recovery report: {saved_report}')
            print(f'RecoveryLossy={summary["lossy_imports"]}')
            for note in version_notes:
                print(f'WARNING: {note}')
            if summary['lossy_imports']:
                print('WARNING: GDRE reported lossy imports; this recovery is not lossless.')
            print(f'Scope={scope_stdout}')
            if not getattr(args, 'keep_work', False):
                shutil.rmtree(workdir)
                self.log_dir = None
            else:
                print(f'Workdir={workdir}')
            return pipeline_report
        except Exception:
            print(f'Godot workdir retained for diagnostics: {workdir}', file=sys.stderr)
            raise


def run_godot_pipeline(args, *, backend=None):
    """Run the one-command Godot backend using an args-style namespace."""
    return (backend or GodotBackend()).run(args)

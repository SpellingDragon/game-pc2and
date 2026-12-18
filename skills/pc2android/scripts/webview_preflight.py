"""Read-only WebView preflight helpers for NW.js and Electron game sources.

The module is deliberately self-contained: it imports only the Python standard
library and never imports ``pc2android``, so both ``render_evidence`` and
``pc2android`` can depend on it without creating an import cycle.

Responsibilities:

* ``select_webview_preflight_mode`` routes RPG Maker MV/MZ to the ``rpgm``
  preflight and NW.js/Electron to the ``generic`` preflight.
* ``read_asar_header`` / ``iter_asar_files`` / ``read_asar_file`` parse the
  standard Chromium Pickle ASAR header, and ``resolve_electron_entry``
  discovers the HTML entry of a single or multi-ASAR Electron layout without
  hard-coding one game's archive or page name.
* ``scan_webview_native_addons`` / ``ensure_no_webview_native_addons`` scan a
  source or staged directory for ``.node`` extensions, FFI/Steam/native addon
  dependencies, and bundled native libraries before anything is packaged.
"""
import json
import os
import re
import struct
from pathlib import Path

WEBVIEW_ENGINE_PREFLIGHT_MODES = {
    'rmmv': 'rpgm',
    'rmmz': 'rpgm',
    'nwjs': 'generic',
    'electron': 'generic',
}

PREFLIGHT_MODES = ('rpgm', 'generic')

ASAR_SIZE_PICKLE_PAYLOAD = 4
MAX_ASAR_HEADER_BYTES = 64 * 1024 * 1024
PACKAGE_JSON_READ_LIMIT = 256 * 1024
SCRIPT_READ_LIMIT = 1024 * 1024
ASAR_SCRIPT_BUDGET = 16 * 1024 * 1024

NATIVE_ADDON_PACKAGES = frozenset({
    'ffi-napi',
    'ref-napi',
    'ref',
    'ffi',
    'node-gyp',
    'node-addon-api',
    'node-pre-gyp',
    '@mapbox/node-pre-gyp',
    'node-gyp-build',
    'node-gyp-build-optional-packages',
    'prebuild-install',
    'bindings',
    'nan',
    'greenworks',
    'steamworks.js',
    'steamworks',
    'better-sqlite3',
    'koffi',
    'robotjs',
    'sqlite3',
    'canvas',
    'sharp',
    'node-pty',
    'nodegit',
    'node-sass',
    'bcrypt',
    'node-hid',
    'serialport',
    'electron-rebuild',
    '@electron/rebuild',
    'edge-js',
    'edge',
    'nw-gyp',
    '@napi-rs/cli',
})
NATIVE_ADDON_PREFIXES = ('@napi-rs/',)

FRAMEWORK_BINARY_NAMES = frozenset({
    'ffmpeg.dll',
    'libffmpeg.so',
    'libffmpeg.dylib',
    'd3dcompiler_47.dll',
    'dxil.dll',
    'dxcompiler.dll',
    'libegl.dll',
    'libegl.so',
    'libegl.dylib',
    'libglesv2.dll',
    'libglesv2.so',
    'libglesv2.dylib',
    'vk_swiftshader.dll',
    'libvk_swiftshader.so',
    'libvk_swiftshader.dylib',
    'vulkan-1.dll',
    'libvulkan.so',
    'libvulkan.so.1',
    'chrome_elf.dll',
    'nw_elf.dll',
    'nw.dll',
    'node.dll',
    'libnode.so',
    'libnode.dylib',
    'libnw.so',
    'libcef.dll',
    'libcef.so',
    'icudtl.dat',
    'v8_context_snapshot.bin',
    'snapshot_blob.bin',
})

SKIP_DIRECTORIES = frozenset({'.git', '.hg', '.svn', '__pycache__'})
SCRIPT_SUFFIXES = ('.js', '.mjs', '.cjs')
HTML_SUFFIXES = ('.html', '.htm')
NATIVE_LIBRARY_SO_RE = re.compile(r'\.so(?:\.\d+)*$', re.IGNORECASE)
REQUIRE_RE = re.compile(r"""require\s*\(\s*['"]([^'"]+)['"]\s*\)""")
IMPORT_FROM_RE = re.compile(r"""\bfrom\s+['"]([^'"]+)['"]\s*;?""")
LOAD_FILE_RE = re.compile(r"""loadFile\s*\(\s*['"]([^'"]+)['"]\s*\)""")


class WebViewPreflightError(RuntimeError):
    """Named failure for malformed archives, missing entries or bad inputs."""


class WebViewNativeAddonError(WebViewPreflightError):
    """Raised when native Node addons or bundled native libraries are found."""


def select_webview_preflight_mode(engine):
    """Return ``'rpgm'`` for RPG Maker MV/MZ and ``'generic'`` for NW.js/Electron."""
    key = str(engine or '').strip().lower()
    mode = WEBVIEW_ENGINE_PREFLIGHT_MODES.get(key)
    if mode is None:
        allowed = ', '.join(sorted(WEBVIEW_ENGINE_PREFLIGHT_MODES))
        raise ValueError(
            f'unsupported WebView engine for preflight: {engine!r} (expected one of {allowed})')
    return mode


def preflight_mode_for_engine(engine):
    """Descriptive alias of :func:`select_webview_preflight_mode`."""
    return select_webview_preflight_mode(engine)


def _read_asar_header_raw(asar_path):
    path = Path(asar_path)
    if not path.is_file():
        raise WebViewPreflightError(f'ASAR archive not found: {path}')
    total = path.stat().st_size
    with path.open('rb') as handle:
        prefix = handle.read(8)
        if len(prefix) != 8:
            raise WebViewPreflightError(f'truncated ASAR header prefix: {path}')
        size_payload, header_size = struct.unpack('<II', prefix)
        if size_payload != ASAR_SIZE_PICKLE_PAYLOAD:
            raise WebViewPreflightError(
                f'malformed ASAR size pickle: {path} (payload size {size_payload})')
        if header_size < 8 or header_size > MAX_ASAR_HEADER_BYTES or 8 + header_size > total:
            raise WebViewPreflightError(
                f'truncated or oversized ASAR header: {path} (declared {header_size} bytes)')
        header_buffer = handle.read(header_size)
    if len(header_buffer) != header_size:
        raise WebViewPreflightError(f'truncated ASAR header: {path}')
    payload_size, json_length = struct.unpack('<II', header_buffer[:8])
    if payload_size != header_size - 4:
        raise WebViewPreflightError(
            f'malformed ASAR header pickle: {path} '
            f'(payload {payload_size} does not match header {header_size})')
    if json_length == 0 or 8 + json_length > len(header_buffer):
        raise WebViewPreflightError(f'truncated ASAR header JSON: {path}')
    raw = header_buffer[8:8 + json_length]
    try:
        header = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WebViewPreflightError(f'corrupt ASAR header JSON: {path}: {error}') from error
    if not isinstance(header, dict) or not isinstance(header.get('files'), dict):
        raise WebViewPreflightError(f'corrupt ASAR header tree: {path}')
    return header, header_size


def read_asar_header(asar_path):
    """Parse and return the ASAR header JSON tree without extracting payloads."""
    header, _header_size = _read_asar_header_raw(asar_path)
    return header


def _iter_header_files(tree, prefix=''):
    files = tree.get('files')
    if not isinstance(files, dict):
        return
    for name in sorted(files):
        node = files[name]
        if not isinstance(node, dict):
            continue
        rel = f'{prefix}/{name}' if prefix else name
        if isinstance(node.get('files'), dict):
            yield from _iter_header_files(node, rel)
        elif 'link' in node:
            continue
        else:
            yield rel, node


def iter_asar_files(asar_path):
    """Yield indexed file paths inside the archive in sorted POSIX form."""
    header, _header_size = _read_asar_header_raw(asar_path)
    for rel in sorted(rel for rel, _meta in _iter_header_files(header)):
        yield rel


def _lookup_asar_entry(header, member):
    node = header
    for part in member.split('/'):
        files = node.get('files') if isinstance(node, dict) else None
        if not isinstance(files, dict) or part not in files:
            return None
        node = files[part]
    return node if isinstance(node, dict) else None


def _read_asar_member_bytes(asar_path, header_size, member, meta, limit):
    path = Path(asar_path)
    size = int(meta.get('size', 0) or 0)
    count = size if limit is None else min(size, limit)
    if meta.get('unpacked'):
        unpacked = Path(str(path) + '.unpacked') / member
        if not unpacked.is_file():
            raise WebViewPreflightError(f'unpacked ASAR entry missing: {unpacked}')
        with unpacked.open('rb') as handle:
            return handle.read(count)
    offset = int(meta.get('offset', 0) or 0)
    with path.open('rb') as handle:
        handle.seek(8 + header_size + offset)
        data = handle.read(count)
    if len(data) != count:
        raise WebViewPreflightError(f'truncated ASAR data: {path}:{member}')
    return data


def read_asar_file(asar_path, member, max_bytes=None):
    """Read one indexed member from an ASAR archive without extracting others."""
    path = Path(asar_path)
    header, header_size = _read_asar_header_raw(path)
    rel = str(member).replace('\\', '/').strip('/')
    meta = _lookup_asar_entry(header, rel)
    if meta is None:
        raise WebViewPreflightError(f'entry not found in ASAR archive: {path}!{rel}')
    if 'files' in meta:
        raise WebViewPreflightError(f'not a file entry in ASAR archive: {path}!{rel}')
    if 'link' in meta:
        raise WebViewPreflightError(f'link entry is not readable as a file: {path}!{rel}')
    return _read_asar_member_bytes(path, header_size, rel, meta, max_bytes)


def _normalize_relative(value):
    text = str(value).strip().replace('\\', '/')
    while text.startswith('./'):
        text = text[2:]
    return text.lstrip('/')


def _package_main(package_json):
    if isinstance(package_json, dict):
        main = package_json.get('main')
        if isinstance(main, str) and main.strip():
            return main.strip()
    return None


def _choose_html_entry(files, main_value, read_text):
    lower_map = {name.lower(): name for name in files}

    def canonical(name):
        return lower_map.get(name.lower())

    if isinstance(main_value, str):
        candidate = _normalize_relative(main_value)
        if candidate.lower().endswith(HTML_SUFFIXES) and canonical(candidate):
            return canonical(candidate)
        script = canonical(candidate) if candidate else None
        if script:
            text = read_text(script)
            if text:
                for match in LOAD_FILE_RE.finditer(text):
                    target = _normalize_relative(match.group(1))
                    if target.lower().endswith(HTML_SUFFIXES) and canonical(target):
                        return canonical(target)
    html_files = [name for name in files if name.lower().endswith(HTML_SUFFIXES)]
    if not html_files:
        return None

    def rank(name):
        parts = name.split('/')
        lower = name.lower()
        if lower == 'index.html':
            group = 0
        elif len(parts) == 1:
            group = 1
        elif lower.endswith('/index.html'):
            group = 2
        else:
            group = 3
        return (group, len(parts), name)

    return sorted(html_files, key=rank)[0]


def _candidate_app_roots(source_dir):
    source = Path(source_dir)
    if source.is_file() and source.suffix.lower() == '.asar':
        return [('asar', source, source.name)]
    ordered = []
    seen = set()
    fixed = (
        ('resources/app.asar', source / 'resources' / 'app.asar'),
        ('resources/app', source / 'resources' / 'app'),
        ('app.asar', source / 'app.asar'),
        ('Data/resources/app.asar', source / 'Data' / 'resources' / 'app.asar'),
        ('Data/resources/app', source / 'Data' / 'resources' / 'app'),
    )
    for rel, path in fixed:
        if path.exists():
            kind = 'directory' if path.is_dir() else 'asar'
            ordered.append((kind, path, rel))
            seen.add(path.resolve())
    extra = []
    for asar in sorted(source.rglob('*.asar')):
        if not asar.is_file():
            continue
        resolved = asar.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        name = asar.name.lower()
        priority = 0 if name == 'app.asar' else 1 if name == 'base.asar' else 2
        extra.append((priority, asar.relative_to(source).as_posix(), asar))
    for _priority, rel, asar in sorted(extra, key=lambda item: (item[0], item[1])):
        ordered.append(('asar', asar, rel))
    for rel, path in (('app', source / 'app'), ('.', source)):
        if not path.is_dir():
            continue
        if not any((path / marker).is_file() for marker in ('package.json', 'index.html')):
            continue
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        ordered.append(('directory', path, rel))
    return ordered


def _resolve_candidate(kind, path, rel_root, source):
    if kind == 'asar':
        header, header_size = _read_asar_header_raw(path)
        entries = {rel: meta for rel, meta in _iter_header_files(header)}
        files = sorted(entries)

        def read_bytes(member, limit):
            meta = entries.get(member)
            if meta is None or 'link' in meta:
                return None
            try:
                return _read_asar_member_bytes(path, header_size, member, meta, limit)
            except (WebViewPreflightError, OSError):
                return None

        package_label = f'{rel_root}!package.json'
        asar_rel = rel_root
    else:
        root_path = Path(path)
        files = sorted(
            item.relative_to(root_path).as_posix()
            for item in root_path.rglob('*') if item.is_file()
        )
        entries = {}

        def read_bytes(member, limit):
            target = root_path / member
            if not target.is_file():
                return None
            try:
                with target.open('rb') as handle:
                    return handle.read(limit)
            except OSError:
                return None

        package_label = f'{rel_root}/package.json' if rel_root != '.' else 'package.json'
        asar_rel = None

    package_json = None
    package_path = None
    if 'package.json' in files:
        package_path = package_label
        raw = read_bytes('package.json', PACKAGE_JSON_READ_LIMIT)
        if raw:
            try:
                parsed = json.loads(raw.decode('utf-8'))
                if isinstance(parsed, dict):
                    package_json = parsed
            except (UnicodeDecodeError, json.JSONDecodeError):
                package_json = None
    main_value = _package_main(package_json)

    def read_text(member):
        raw = read_bytes(member, SCRIPT_READ_LIMIT)
        if raw is None:
            return None
        return raw.decode('utf-8', errors='ignore')

    entry = _choose_html_entry(files, main_value, read_text)
    if entry is None:
        return None
    entry_path = entry if rel_root == '.' else f'{rel_root}/{entry}'
    return {
        'kind': kind,
        'source': str(source),
        'root': rel_root,
        'asar': asar_rel,
        'package_json': package_json,
        'package_path': package_path,
        'main': main_value,
        'entry': entry,
        'entry_path': entry_path,
    }


def discover_electron_entry(stage_dir):
    """Resolve an Electron HTML entry from a source or staged directory.

    Probes ``resources/app.asar``, ``resources/app/``, a root ``app.asar``,
    legacy ``Data/resources`` layouts and other ``*.asar`` archives, then
    falls back to the directory itself when it carries ``package.json`` or
    ``index.html``. Returns a dictionary with ``kind``, ``root``, ``asar``,
    ``package_json``, ``package_path``, ``main``, ``entry`` and
    ``entry_path`` (all paths POSIX relative to ``stage_dir``).
    """
    source = Path(stage_dir).expanduser()
    if not source.exists():
        raise WebViewPreflightError(f'Electron source not found: {source}')
    if source.is_file() and source.suffix.lower() != '.asar':
        raise WebViewPreflightError(f'not an Electron source directory or ASAR archive: {source}')
    for kind, path, rel_root in _candidate_app_roots(source):
        result = _resolve_candidate(kind, path, rel_root, source)
        if result is not None:
            return result
    raise WebViewPreflightError(f'no Electron HTML entry found under {source}')


def resolve_electron_entry(source_dir):
    """Descriptive alias of :func:`discover_electron_entry`."""
    return discover_electron_entry(source_dir)


def _is_native_package(name):
    clean = str(name or '').strip().lower()
    if not clean:
        return False
    if clean in NATIVE_ADDON_PACKAGES:
        return True
    return any(clean.startswith(prefix) for prefix in NATIVE_ADDON_PREFIXES)


def _is_native_library_name(name):
    lower = name.lower()
    return lower.endswith(('.dll', '.dylib')) or bool(NATIVE_LIBRARY_SO_RE.search(lower))


def _is_framework_binary(parts):
    name = parts[-1].lower()
    if name not in FRAMEWORK_BINARY_NAMES:
        return False
    if len(parts) == 1:
        return True
    return len(parts) == 2 and parts[0].lower() == 'swiftshader'


def _node_modules_package(parts):
    for index in range(len(parts) - 1):
        if parts[index] != 'node_modules':
            continue
        name = parts[index + 1]
        if name.startswith('@'):
            if index + 3 >= len(parts):
                continue
            return f'{name}/{parts[index + 2]}', parts[:index + 3]
        if index + 2 >= len(parts):
            continue
        return name, parts[:index + 2]
    return None


def _module_package_from_spec(spec):
    text = str(spec).strip()
    if not text or text.startswith(('.', '/', 'node:')):
        return None
    parts = text.split('/')
    if text.startswith('@'):
        return '/'.join(parts[:2]) if len(parts) >= 2 else text
    return parts[0]


def _check_package_json(add, path, data):
    try:
        parsed = json.loads(data.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return
    if not isinstance(parsed, dict):
        return
    for field in ('dependencies', 'devDependencies', 'optionalDependencies', 'peerDependencies'):
        deps = parsed.get(field)
        if not isinstance(deps, dict):
            continue
        for name in sorted(deps):
            if _is_native_package(name):
                add('native-dependency', path,
                    f"package.json {field} declares native addon dependency '{name}'")
    bundled = parsed.get('bundledDependencies')
    if not isinstance(bundled, list):
        bundled = parsed.get('bundleDependencies')
    if isinstance(bundled, list):
        for name in sorted(str(item) for item in bundled):
            if _is_native_package(name):
                add('native-dependency', path,
                    f"package.json bundledDependencies lists native addon dependency '{name}'")
    if parsed.get('gypfile') is True:
        add('native-build', path, 'package.json sets gypfile=true')
    if isinstance(parsed.get('binary'), dict):
        add('native-build', path, 'package.json declares node-pre-gyp binary configuration')
    scripts = parsed.get('scripts')
    if isinstance(scripts, dict):
        for key in sorted(scripts):
            value = scripts[key]
            if not isinstance(value, str):
                continue
            lowered = value.lower()
            for token in ('node-gyp', 'prebuild-install', 'node-pre-gyp', 'electron-rebuild'):
                if token in lowered:
                    add('native-build', path, f'package.json scripts.{key} invokes {token}')
                    break


def _check_script_text(add, path, text):
    for pattern in (REQUIRE_RE, IMPORT_FROM_RE):
        for match in pattern.finditer(text):
            spec = match.group(1)
            package = _module_package_from_spec(spec)
            if package and _is_native_package(package):
                add('native-require', path,
                    f"script loads native addon module '{package}' via '{spec}'")
            elif spec.lower().endswith('.node'):
                add('native-require', path, f"script loads native extension '{spec}'")


def _walk_physical_files(root):
    for current, directories, files in os.walk(root):
        directories[:] = sorted(name for name in directories if name not in SKIP_DIRECTORIES)
        base = Path(current)
        for name in sorted(files):
            path = base / name
            if path.is_symlink():
                continue
            try:
                if not path.is_file():
                    continue
            except OSError:
                continue
            yield path


def _read_limited(path, limit):
    with path.open('rb') as handle:
        return handle.read(limit)


def scan_webview_native_addons(source_root):
    """Read-only scan for native Node addons, FFI bindings and bundled libraries.

    Returns ``{'blocked': bool, 'findings': [...], 'scanned_asars': [...],
    'scanned_package_json': [...], 'summary': {...}, 'source': str}`` where
    each finding carries ``kind``, ``path`` and ``reason``. Never writes to the
    scanned directory.
    """
    root = Path(source_root).expanduser()
    if not root.is_dir():
        raise WebViewPreflightError(f'WebView source directory not found: {root}')
    findings = []
    seen = set()

    def add(kind, path, reason):
        key = (kind, path, reason)
        if key in seen:
            return
        seen.add(key)
        findings.append({'kind': kind, 'path': path, 'reason': reason})

    asars = []
    package_files = []
    script_bytes = 0
    for path in _walk_physical_files(root):
        rel = path.relative_to(root).as_posix()
        parts = rel.split('/')
        name = path.name
        lower = name.lower()
        if lower == 'package.json':
            package_files.append(rel)
            try:
                data = _read_limited(path, PACKAGE_JSON_READ_LIMIT)
            except OSError:
                data = None
            if data:
                _check_package_json(add, rel, data)
        elif lower.endswith('.node'):
            add('native-extension', rel, 'native Node addon extension (.node)')
        elif _is_native_library_name(name):
            if not _is_framework_binary(parts):
                add('native-library', rel, 'bundled native dynamic library')
        if lower.endswith('.asar'):
            asars.append(path)
        elif lower.endswith(SCRIPT_SUFFIXES):
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            if size <= SCRIPT_READ_LIMIT and script_bytes + size <= ASAR_SCRIPT_BUDGET:
                try:
                    data = _read_limited(path, SCRIPT_READ_LIMIT)
                except OSError:
                    data = None
                if data:
                    script_bytes += len(data)
                    _check_script_text(add, rel, data.decode('utf-8', errors='ignore'))
        module = _node_modules_package(parts)
        if module:
            package, prefix = module
            if _is_native_package(package):
                add('native-module', '/'.join(prefix),
                    f"native addon package '{package}' under node_modules")

    scanned_asars = []
    for asar in sorted(asars, key=lambda item: item.relative_to(root).as_posix()):
        rel_asar = asar.relative_to(root).as_posix()
        scanned_asars.append(rel_asar)
        header, header_size = _read_asar_header_raw(asar)
        entries = sorted(_iter_header_files(header))
        with asar.open('rb') as handle:
            data_start = 8 + header_size
            for member, meta in entries:
                display = f'{rel_asar}!{member}'
                parts = member.split('/')
                name = parts[-1]
                lower = name.lower()
                if lower.endswith('.node'):
                    add('native-extension', display, 'native Node addon extension (.node)')
                elif _is_native_library_name(name):
                    add('native-library', display, 'bundled native dynamic library inside ASAR')
                module = _node_modules_package(parts)
                if module:
                    package, prefix = module
                    if _is_native_package(package):
                        add('native-module', f'{rel_asar}!{"/".join(prefix)}',
                            f"native addon package '{package}' under node_modules")
                if lower == 'package.json':
                    package_files.append(display)
                    try:
                        data = _read_asar_member_bytes(
                            asar, header_size, member, meta, PACKAGE_JSON_READ_LIMIT)
                    except (WebViewPreflightError, OSError):
                        data = None
                    if data:
                        _check_package_json(add, display, data)
                elif lower.endswith(SCRIPT_SUFFIXES):
                    size = int(meta.get('size', 0) or 0)
                    if size > SCRIPT_READ_LIMIT or script_bytes + size > ASAR_SCRIPT_BUDGET:
                        continue
                    if meta.get('unpacked'):
                        unpacked = Path(str(asar) + '.unpacked') / member
                        try:
                            data = _read_limited(unpacked, SCRIPT_READ_LIMIT)
                        except OSError:
                            data = None
                    else:
                        offset = int(meta.get('offset', 0) or 0)
                        handle.seek(data_start + offset)
                        data = handle.read(min(size, SCRIPT_READ_LIMIT))
                    if data:
                        script_bytes += len(data)
                        _check_script_text(add, display, data.decode('utf-8', errors='ignore'))

    findings.sort(key=lambda item: (item['path'], item['kind'], item['reason']))
    blocked = bool(findings)
    return {
        'blocked': blocked,
        'findings': findings,
        'scanned_asars': scanned_asars,
        'scanned_package_json': package_files,
        'summary': {
            'findings': len(findings),
            'asars': len(scanned_asars),
            'package_json': len(package_files),
        },
        'source': str(root),
    }


def ensure_no_webview_native_addons(source_dir):
    """Raise :class:`WebViewNativeAddonError` when the scan finds native addons."""
    report = scan_webview_native_addons(source_dir)
    if report['blocked']:
        details = '; '.join(
            f"{item['path']}: {item['reason']}" for item in report['findings'])
        raise WebViewNativeAddonError(
            f'WebView native addons and bundled native libraries are not supported: {details}')
    return report

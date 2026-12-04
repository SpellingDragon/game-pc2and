"""PC2Android Studio adapter.

This file is deliberately limited to presentation, process isolation and file
export. Engine rules, toolchain versions and backend work-directory names come
from the backend's public ``studio_*`` contract (contract version 1).
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile

CONTRACT = 1
CANCEL = {'requested': False, 'child': None}


def emit(phase, **fields):
    payload = {'contract': CONTRACT, 'phase': phase}
    payload.update(fields)
    print('STUDIO_EVENT ' + json.dumps(payload, ensure_ascii=False), flush=True)


def fail(message):
    raise RuntimeError(message)


def digest(path):
    with pathlib.Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def check_contract(payload, what):
    if not isinstance(payload, dict) or payload.get('contract') != CONTRACT:
        raise RuntimeError(
            f'Backend contract mismatch for {what}: adapter expects {CONTRACT}, '
            f'backend returned {payload.get("contract") if isinstance(payload, dict) else payload!r}. '
            'Install the bundled backend again.'
        )


LEGACY_OPTIONS = ('keep_work', 'dry_run', 'cheat')


def option_catalog(payload):
    options = payload.get('options') if isinstance(payload, dict) else None
    if options is None:
        return [{'id': option_id, 'type': 'bool'} for option_id in LEGACY_OPTIONS]
    if not isinstance(options, list) or not all(isinstance(option, dict) and isinstance(option.get('id'), str) for option in options):
        raise ValueError('backend options catalog is malformed')
    return options


def validate_selection(options, selection):
    if not isinstance(selection, dict):
        raise ValueError('studio selection must be an object')
    by_id = {option['id']: option for option in options}
    for option_id in selection:
        if option_id not in by_id:
            raise ValueError(f'unknown option id: {option_id}')
    resolved = {}
    for option in options:
        option_id = option['id']
        kind = option.get('type', 'bool')
        fallback = option.get('default', False if kind == 'bool' else None)
        value = selection.get(option_id, fallback)
        if kind == 'bool':
            if not isinstance(value, bool):
                raise ValueError(f'option {option_id} expects true or false')
        elif kind == 'choice':
            allowed = [choice['value'] for choice in option.get('choices', [])]
            if value not in allowed:
                raise ValueError(f'option {option_id} must be one of {allowed}')
        elif value is not None and not isinstance(value, (str, int, float)):
            raise ValueError(f'option {option_id} has an unsupported value type')
        resolved[option_id] = value
    return resolved


def build_flags_from_options(payload, selection):
    """Map the UI's option selection to backend CLI flags using the catalog the
    backend declared. Payloads without `options` come from older backends and fall
    back to the three hardcoded switches, so their flags stay byte-identical."""
    options = option_catalog(payload)
    resolved = validate_selection(options, selection)
    flags = []
    for option in options:
        value = resolved[option['id']]
        flag = option.get('flag') or '--' + option['id'].replace('_', '-')
        if option.get('type', 'bool') == 'bool':
            if value:
                flags.append(flag)
        elif value not in (None, '') and value != option.get('default'):
            flags.extend([flag, str(value)])
    return flags


def load_backend(backend):
    backend = pathlib.Path(backend).resolve()
    if not backend.is_file():
        fail(f'Backend not found: {backend}')
    sys.path.insert(0, str(backend.parent))
    spec = importlib.util.spec_from_file_location('pc2android_original', backend)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if getattr(module, 'STUDIO_CONTRACT_VERSION', None) != CONTRACT:
        fail(
            f'Backend does not expose the expected Studio contract ({CONTRACT}). '
            'The installed backend is older or newer than this frontend.'
        )
    return module


def inspect_source(backend, source):
    payload = backend.studio_inspect(source)
    check_contract(payload, 'studio_inspect')
    problems = payload.get('problems') or []
    if problems:
        fail('\n'.join(str(problem) for problem in problems))
    normalized = pathlib.Path(payload['source']).resolve()
    if not normalized.exists():
        fail(f'Backend returned a missing source: {normalized}')
    return payload, normalized


def backend_command(backend, source, flags, advanced_args=None):
    command = [sys.executable, '-u', str(backend)]
    if advanced_args is None:
        command.append(str(source))
    else:
        command.extend(advanced_args)
    command.extend(flags)
    return command


def _terminate(child):
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except (AttributeError, OSError):
        try:
            child.terminate()
        except OSError:
            pass


def _kill(child):
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except (AttributeError, OSError):
        try:
            child.kill()
        except OSError:
            pass


def cancel_requested():
    if CANCEL['requested']:
        return True
    marker = os.environ.get('STUDIO_CANCEL_FILE')
    return bool(marker and pathlib.Path(marker).exists())


def _signal(signum, frame):
    CANCEL['requested'] = True


def run_backend(command, work):
    if cancel_requested():
        emit('cancelled')
        return 130
    child = subprocess.Popen(command, cwd=str(work), start_new_session=True)
    CANCEL['child'] = child
    try:
        while True:
            try:
                return child.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                if cancel_requested():
                    emit('cancel', message='正在停止后端构建进程')
                    _terminate(child)
                    try:
                        child.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        _kill(child)
                        child.wait()
                    emit('cancelled')
                    return 130
    finally:
        CANCEL['child'] = None


def export_results(result, work, destination):
    check_contract(result, 'studio_result')
    work = work.resolve()
    if result.get('apk_count') != 1 or not result.get('apk'):
        fail(
            f'Backend reported {result.get("apk_count")} top-level APK(s); '
            'expected exactly one completed APK.'
        )
    apk = pathlib.Path(result['apk'])
    resolved = apk.resolve()
    if resolved != apk or work not in resolved.parents:
        fail(f'Unsafe APK path from backend: {apk}')
    if not resolved.is_file() or resolved.is_symlink():
        fail(f'APK from backend is missing or a symlink: {resolved}')
    expected = result.get('sha256') or digest(resolved)
    actual = digest(resolved)
    if actual.lower() != expected.lower():
        fail(f'APK SHA-256 mismatch for {resolved.name}: backend {expected}, local {actual}')

    destination.mkdir(parents=True, exist_ok=True)
    target = destination / resolved.name
    if target.is_symlink() or (target.exists() and not target.is_file()):
        fail(f'Unsafe export target: {target}')
    print('STUDIO_PHASE: 导出 APK 到 Windows 并校验 SHA-256', flush=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.pc2studio-export-', suffix='.tmp', dir=destination)
    try:
        with os.fdopen(descriptor, 'wb') as output, resolved.open('rb') as source:
            shutil.copyfileobj(source, output, 1024 * 1024)
            output.flush()
            os.fsync(output.fileno())
        if digest(temporary) != expected:
            fail('Export SHA-256 mismatch after copy')
        os.replace(temporary, target)
    finally:
        pathlib.Path(temporary).unlink(missing_ok=True)

    reports_ok = True
    report_paths = []
    if result.get('reports'):
        report_dir = destination / ('PC2Android-reports-' + work.name)
        try:
            report_dir.mkdir()
            for item in result['reports']:
                item = pathlib.Path(item)
                resolved_item = item.resolve()
                if resolved_item != item or work not in resolved_item.parents:
                    fail(f'Unsafe report path from backend: {item}')
                if resolved_item.is_symlink():
                    fail(f'Report is a symlink: {resolved_item}')
                if resolved_item.is_dir():
                    for source_file in resolved_item.rglob('*'):
                        if source_file.is_symlink() or not source_file.is_file():
                            continue
                        relative = source_file.relative_to(resolved_item)
                        destination_file = report_dir / resolved_item.name / relative
                        destination_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(source_file, destination_file)
                elif resolved_item.is_file():
                    shutil.copyfile(resolved_item, report_dir / resolved_item.name)
                else:
                    fail(f'Report disappeared: {resolved_item}')
                report_paths.append(str(report_dir / resolved_item.name))
            print('Reports exported: ' + str(report_dir), flush=True)
        except OSError as error:
            print('WARNING: report export incomplete: ' + str(error), flush=True)
            reports_ok = False
    return target, expected, reports_ok, report_paths


def finish_build(rc, backend, work, destination, flags):
    retained = True
    if rc:
        result = {
            'contract': CONTRACT, 'status': 'cancelled' if rc == 130 else 'failed',
            'exit_code': rc, 'work': str(work), 'reports': [],
        }
        print('Linux work retained: ' + str(work), flush=True)
    elif '--dry-run' in flags:
        result = {'contract': CONTRACT, 'status': 'dry-run', 'work': str(work)}
    else:
        payload = backend.studio_result(work)
        check_contract(payload, 'studio_result')
        target, expected, reports_ok, reports = export_results(payload, work, destination)
        print('STUDIO_EXPORTED_APK=' + str(target), flush=True)
        print('STUDIO_EXPORTED_SHA256=' + expected, flush=True)
        result = {
            'contract': CONTRACT, 'status': 'exported', 'apk': str(target),
            'sha256': expected, 'reports': reports, 'work': str(work),
        }
        if '--keep-work' not in flags and reports_ok:
            try:
                shutil.rmtree(work)
                retained = False
            except OSError as error:
                print('WARNING: Linux work cleanup failed: ' + str(error), flush=True)
    result['retained'] = retained
    print('STUDIO_RESULT ' + json.dumps(result, ensure_ascii=False), flush=True)
    return rc


# An independent curl wrapper: preserve the original tool's output and status,
# and relay its measured progress even when the backend captures stderr.
def curl_monitor(argv):
    import re
    import time
    import urllib.parse
    real = os.environ['PC2_REAL_CURL']
    progress_file = os.environ.get('PC2_PROGRESS_FILE')
    if not progress_file or '--progress-bar' not in argv or not any(a in argv for a in ('-o', '--output')):
        os.execv(real, [real, *argv])
    url = next((a for a in reversed(argv) if a.startswith(('https://', 'http://'))), '')
    parsed = urllib.parse.urlsplit(url)
    label = pathlib.PurePosixPath(parsed.path).name or parsed.hostname or 'curl'
    label = label[:120]

    def event(state, percent=None):
        try:
            with open(progress_file, 'a', encoding='utf-8') as handle:
                handle.write(json.dumps(dict(state=state, label=label, percent=percent, time=int(time.time()))) + '\n')
        except OSError:
            pass  # telemetry must never break a download

    event('active')
    proc = subprocess.Popen([real, *argv], stderr=subprocess.PIPE)
    buffer = b''
    last = 0.0
    try:
        while True:
            chunk = proc.stderr.read1(4096)
            if not chunk:
                break
            sys.stderr.buffer.write(chunk)
            sys.stderr.buffer.flush()
            buffer += chunk
            parts = re.split(rb'[\r\n]', buffer)
            buffer = parts.pop()[-4096:]
            for line in parts:
                match = re.search(rb'(?:^|\s)([0-9]{1,3}(?:\.[0-9]+)?)%\s*$', line)
                if match and 0 <= float(match[1]) <= 100:
                    if time.monotonic() - last >= 0.5 or float(match[1]) == 100:
                        event('active', float(match[1]))
                        last = time.monotonic()
        return proc.wait()
    finally:
        event('ended')
        if proc.poll() is None:
            proc.terminate()
            proc.wait()


def configure_cargo_network():
    # Scoped to this invocation and its children, not global Cargo/Git config.
    settings = {
        'CARGO_NET_GIT_FETCH_WITH_CLI': 'true',
        'CARGO_HTTP_MULTIPLEXING': 'false',
        'CARGO_HTTP_TIMEOUT': '90',
        'CARGO_NET_RETRY': '4',
        'CARGO_REGISTRIES_CRATES_IO_PROTOCOL': 'sparse',
        'CARGO_HTTP_SSL_VERIFY': 'true',
        'GIT_SSL_NO_VERIFY': 'false',
    }
    os.environ.update(settings)
    os.environ.setdefault('GIT_TERMINAL_PROMPT', '0')
    print('Cargo network: system Git, HTTPS certificate verification, HTTP/1.1, sparse index, 90s low-speed timeout, 4 retries.', flush=True)


def split_studio_options(argv):
    flags = list(argv)
    selection = None
    if '--studio-options' in flags:
        index = flags.index('--studio-options')
        if index + 1 >= len(flags):
            fail('--studio-options requires a JSON object')
        try:
            selection = json.loads(flags[index + 1])
        except json.JSONDecodeError as error:
            fail(f'--studio-options is not valid JSON: {error}')
        del flags[index:index + 2]
    return flags, selection


def main():
    if len(sys.argv) < 4:
        fail('Usage: Launch.py <backend> <source> <export-dir> [flags...]')
    backend_path = pathlib.Path(sys.argv[1]).resolve()
    source = pathlib.Path(sys.argv[2]).resolve()
    destination = pathlib.Path(sys.argv[3]).resolve()
    flags, selection = split_studio_options(sys.argv[4:])

    backend = load_backend(backend_path)
    print('STUDIO_PHASE: 识别游戏引擎', flush=True)
    info, source = inspect_source(backend, source)
    if selection is not None:
        flags = build_flags_from_options(info, selection) + flags
    engine = info['engine']
    name = info['name']
    appid = info['application_id']
    emit('inspect', engine=engine, name=name, source=str(source))
    print('STUDIO_ENGINE: ' + engine + ' | ' + name, flush=True)

    layout = backend.studio_layout(destination)
    check_contract(layout, 'studio_layout')
    source_root = source if source.is_dir() else source.parent
    if destination == source_root or source_root in destination.parents:
        fail('Output must not be inside the game directory')
    for work_path in layout['work_dirs'] + [layout['cache']]:
        work_path = pathlib.Path(work_path).resolve()
        if work_path == source_root or work_path in source_root.parents:
            fail('Source overlaps a backend work directory')

    destination.mkdir(parents=True, exist_ok=True)
    root = pathlib.Path.home() / '.local/share/pc2android-studio/builds'
    root.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(tempfile.mkdtemp(prefix='task-', dir=root))
    cache = pathlib.Path.home() / '.local/share/pc2android-studio/build-cache'
    cache.mkdir(exist_ok=True)
    cache_link = work / pathlib.Path(layout['cache']).name
    try:
        cache_link.symlink_to(cache, target_is_directory=True)
    except OSError as error:
        # WSL/Linux supports this; a Windows host running the unit tests may not.
        print('WARNING: build cache symlink unavailable: ' + str(error), flush=True)
    print('STUDIO_PHASE: 准备 WSL Linux 构建目录', flush=True)
    print('Linux work directory: ' + str(work), flush=True)
    print('Windows export directory: ' + str(destination), flush=True)
    print('Linux free space: %.1f GiB' % (shutil.disk_usage(work).free / 2 ** 30), flush=True)

    if '--dry-run' not in flags:
        print('STUDIO_PHASE: 准备 JDK 与构建工具链', flush=True)
        configure_cargo_network()

    os.environ.setdefault('TERM', 'dumb')
    real = shutil.which('curl')
    with tempfile.TemporaryDirectory(prefix='pc2studio-monitor-') as temporary:
        if real and os.environ.get('PC2_PROGRESS_FILE'):
            wrapper = pathlib.Path(temporary) / 'curl'
            wrapper.write_text(
                '#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' '
                + shlex.quote(str(pathlib.Path(__file__).resolve())) + ' --curl-monitor "$@"\n'
            )
            wrapper.chmod(0o755)
            os.environ['PC2_REAL_CURL'] = real
            os.environ['PATH'] = temporary + os.pathsep + os.environ.get('PATH', '')

        if not any(flag in flags for flag in ('--dry-run', '--keep-work')):
            # Preserve original one-command behavior, including its preflight choices.
            print('STUDIO_PHASE: 后端准备工具链、资源与 APK 构建', flush=True)
            command = backend_command(backend_path, source, flags)
            rc = run_backend(command, work)
            return finish_build(rc, backend, work, destination, flags)

        advanced = ['--source', str(source), '--name', name, '--application-id', appid, '--out', str(work), '--engine', engine]
        if '--cheat' in flags:
            advanced.append('--cheat')
        if '--dry-run' not in flags and info.get('requires_toolchain', True):
            tools = backend.ensure_toolchain(need_browser=True, need_gradle=True)
            advanced += [
                '--preflight', '--browser', str(tools['browser']), '--sdk', str(tools['sdk']),
                '--java-home', str(tools['java_home']), '--gradle', str(tools['gradle']),
            ]
        print('STUDIO_PHASE: 游戏资源处理与构建' if '--dry-run' not in flags else 'STUDIO_PHASE: 检测与资源预处理', flush=True)
        command = backend_command(backend_path, source, flags, advanced)
        rc = run_backend(command, work)
        return finish_build(rc, backend, work, destination, flags)


if len(sys.argv) > 1 and sys.argv[1] == '--curl-monitor':
    sys.exit(curl_monitor(sys.argv[2:]))
if sys.argv[1:] == ['--check-cargo-network']:
    configure_cargo_network()
    sys.exit(0)
signal.signal(signal.SIGTERM, _signal)
signal.signal(signal.SIGINT, _signal)

if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        if os.environ.get('STUDIO_DEBUG'):
            import traceback
            traceback.print_exc()
        print('Error: ' + str(exc), file=sys.stderr, flush=True)
        emit('error', message=str(exc))
        sys.exit(1)

import importlib.util, pathlib, sys, subprocess, os
def java_home():
    import re, shutil
    root = pathlib.Path(os.environ.get('PC2ANDROID_HOME') or pathlib.Path.home() / '.pc2android').expanduser()
    candidates = [root / 'jdk-17', pathlib.Path('/usr/lib/jvm/java-17-openjdk-amd64')]
    if os.environ.get('JAVA_HOME'):
        candidates.append(pathlib.Path(os.environ['JAVA_HOME']))
    candidates += sorted((root / 'jdk-17').glob('jdk-17*'))
    candidates += sorted(pathlib.Path('/usr/lib/jvm').glob('java-*-openjdk-*'))
    for home in candidates:
        try:
            home = home.resolve()
            if not (home / 'bin/javac').is_file():
                continue
            out = subprocess.check_output([str(home / 'bin/java'), '-version'], stderr=subprocess.STDOUT, text=True, timeout=20)
            match = re.search(r'version "(\d+)', out)
            if match and int(match.group(1)) >= 17:
                os.environ['JAVA_HOME'] = str(home)
                os.environ['PATH'] = str(home / 'bin') + os.pathsep + os.environ.get('PATH', '')
                print('JDK ready: ' + str(home) + ' (Java ' + match.group(1) + ')', flush=True)
                return home
        except (OSError, subprocess.SubprocessError):
            continue
    raise SystemExit('JDK 17+ unavailable. Open Environment Center and run automatic setup to install OpenJDK 17.')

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

def ensure_android_rust():
    # Use the same pinned toolchain for rustup, Cargo and rustc, regardless of cwd overrides.
    toolchain = '1.95.0'
    os.environ['RUSTUP_TOOLCHAIN'] = toolchain
    subprocess.run(['rustup', 'run', toolchain, 'rustc', '--version'], check=True, timeout=60)
    import tempfile
    for target in ('aarch64-linux-android', 'x86_64-linux-android'):
        print('STUDIO_PHASE: 检查 Rust Android 编译目标 ' + target, flush=True)
        installed = subprocess.check_output(['rustup', 'target', 'list', '--installed', '--toolchain', toolchain], text=True, timeout=60).splitlines()
        if target not in installed:
            print('STUDIO_PHASE: 下载 Rust Android 标准库 ' + target, flush=True)
            subprocess.run(['rustup', 'target', 'add', '--toolchain', toolchain, target], check=True, timeout=900)
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / 'probe.rs'
            src.write_text('#![no_std]\npub fn probe() {}\n')
            subprocess.run(['rustup', 'run', toolchain, 'rustc', '--target', target, '--crate-type', 'lib', '--emit=metadata', '-o', str(pathlib.Path(tmp) / 'probe.rmeta'), str(src)], check=True, timeout=60)
        print('Rust Android target verified: ' + target, flush=True)

# An independent curl wrapper: preserve the original tool's output and status,
# and relay its measured progress even when the backend captures stderr.
def curl_monitor(argv):
    import json, re, time, urllib.parse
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
            with open(progress_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(dict(state=state, label=label, percent=percent, time=int(time.time()))) + '\n')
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
                m = re.search(rb'(?:^|\s)([0-9]{1,3}(?:\.[0-9]+)?)%\s*$', line)
                if m and 0 <= float(m[1]) <= 100:
                    if time.monotonic() - last >= 0.5 or float(m[1]) == 100:
                        event('active', float(m[1])); last = time.monotonic()
        return proc.wait()
    finally:
        event('ended')
        if proc.poll() is None:
            proc.terminate(); proc.wait()

if len(sys.argv) > 1 and sys.argv[1] == '--curl-monitor':
    sys.exit(curl_monitor(sys.argv[2:]))

if sys.argv[1:] == ['--check-cargo-network']:
    configure_cargo_network()
    sys.exit(0)
if sys.argv[1:] == ['--check-android-rust']:
    configure_cargo_network()
    ensure_android_rust()
    sys.exit(0)
if sys.argv[1:] == ['--check-java']:
    java_home()
    sys.exit(0)
def export_results(work, destination):
    import hashlib, shutil, tempfile
    # Never copy Linux build trees or symlinks to Windows. Publish only finished APKs
    # and the original backend's named diagnostic reports.
    def digest(path):
        with path.open('rb') as f:
            return hashlib.file_digest(f, 'sha256').hexdigest()
    apks = sorted(p for p in work.glob('*.apk') if p.is_file() and not p.is_symlink())
    if len(apks) != 1:
        raise RuntimeError(f'Expected one completed APK, found {len(apks)} in {work}')
    apk = apks[0]
    print('STUDIO_PHASE: 导出 APK 到 Windows 并校验 SHA-256', flush=True)
    expected = digest(apk)
    target = destination / apk.name
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise RuntimeError(f'Unsafe export target: {target}')
    fd, temp = tempfile.mkstemp(prefix='.pc2studio-export-', suffix='.tmp', dir=destination)
    try:
        with os.fdopen(fd, 'wb') as f, apk.open('rb') as src:
            shutil.copyfileobj(src, f, 1024*1024)
            f.flush(); os.fsync(f.fileno())
        if digest(pathlib.Path(temp)) != expected:
            raise RuntimeError('Export SHA-256 mismatch')
        os.replace(temp, target)
    finally:
        pathlib.Path(temp).unlink(missing_ok=True)
    # Keep report directories separate per task, with no POSIX metadata copying.
    reports = [p for p in work.iterdir() if not p.is_symlink() and ((p.is_dir() and p.name.endswith(('-preflight','-Godot-recovery'))) or (p.is_file() and p.name == 'qlie-translations.meta.json'))]
    if reports:
        report_dir = destination / ('PC2Android-reports-' + work.name)
        try:
            report_dir.mkdir()
            for item in reports:
                if item.is_dir():
                    for src in item.rglob('*'):
                        if src.is_symlink() or not src.is_file(): continue
                        dst = report_dir / item.name / src.relative_to(item)
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(src, dst)
                else:
                    shutil.copyfile(item, report_dir / item.name)
            print('Reports exported: ' + str(report_dir), flush=True)
        except OSError as exc:
            print('WARNING: report export incomplete: ' + str(exc), flush=True)
            return target, expected, False
    return target, expected, True

def finish_build(rc, work, destination, flags):
    import shutil
    if rc or '--dry-run' in flags:
        print('Linux work retained: ' + str(work), flush=True)
        return rc
    try:
        target, expected, reports_ok = export_results(work, destination)
    except Exception:
        print('Export failed; Linux work retained: ' + str(work), flush=True)
        raise
    print('STUDIO_EXPORTED_APK=' + str(target), flush=True)
    print('STUDIO_EXPORTED_SHA256=' + expected, flush=True)
    if '--keep-work' in flags or not reports_ok:
        print('Linux work retained: ' + str(work), flush=True)
    else:
        try:
            shutil.rmtree(work)
        except OSError as exc:
            print('WARNING: Linux work cleanup failed: ' + str(exc), flush=True)
    return 0

def check_game_executable(source, engine):
    """Conservative check for the XP3 signature used by the original detector."""
    if engine != 'crysirror':
        return
    root = source if source.is_dir() else source.parent
    files = [p for p in root.iterdir() if p.is_file()]
    if any(p.suffix == '.xp3' for p in files):
        ignored = {'uninstall.exe', 'unins000.exe', 'エンジン設定.exe'}
        if not any(p.suffix.lower() == '.exe' and p.name.lower() not in ignored for p in files):
            raise RuntimeError('KiriKiri: 未找到游戏主程序 EXE。请选择包含原始游戏 EXE 和 XP3 的完整游戏目录。')

def main():
    import shlex, shutil, tempfile
    backend=pathlib.Path(sys.argv[1]).resolve()
    source=pathlib.Path(sys.argv[2]).resolve()
    out=pathlib.Path(sys.argv[3]).resolve()
    flags=sys.argv[4:]
    # Do not allow output/work directories to overlap the source, including resolved links.
    source_root=source if source.is_dir() else source.parent
    if out == source_root or source_root in out.parents:
        raise RuntimeError('Output must not be inside the game directory')
    for work in (out / '.android-port-work', out / '.crysirror-work'):
        if work == source_root or work in source_root.parents:
            raise RuntimeError('Source overlaps a backend work directory')
    sys.path.insert(0, str(backend.parent))
    spec=importlib.util.spec_from_file_location('pc2android_original',backend)
    mod=importlib.util.module_from_spec(spec); sys.modules[spec.name]=mod; spec.loader.exec_module(mod)
    print('STUDIO_PHASE: 识别游戏引擎', flush=True)
    if source.is_file():
        from godot_backend import detect_godot_source
        if not detect_godot_source(source):
            source=source.parent
    name, appid=mod.derive_identity(source); engine=mod.detect_engine(source)
    print('STUDIO_ENGINE: '+engine+' | '+name, flush=True)
    if engine in ('unknown','windows'):
        raise RuntimeError('Unsupported engine: '+engine+'; select a supported game folder.')
    check_game_executable(source, engine)
    out.mkdir(parents=True,exist_ok=True)
    destination = out
    root = pathlib.Path.home() / '.local/share/pc2android-studio/builds'
    root.mkdir(parents=True, exist_ok=True)
    out = pathlib.Path(tempfile.mkdtemp(prefix='task-', dir=root))
    # Reuse Gradle dependency downloads while keeping every build tree isolated.
    cache = root.parent / 'build-cache'
    cache.mkdir(exist_ok=True)
    (out / '.android-port-cache').symlink_to(cache, target_is_directory=True)
    print('STUDIO_PHASE: 准备 WSL Linux 构建目录', flush=True)
    print('Linux work directory: ' + str(out), flush=True)
    print('Windows export directory: ' + str(destination), flush=True)
    print('Linux free space: %.1f GiB' % (shutil.disk_usage(out).free / 2**30), flush=True)
    if '--dry-run' not in flags:
        print('STUDIO_PHASE: 准备 JDK 与构建工具链', flush=True)
        java_home(); configure_cargo_network()
        if engine == "crysirror":
            ensure_android_rust()
    os.environ.setdefault('TERM','dumb')
    real=shutil.which('curl')
    with tempfile.TemporaryDirectory(prefix='pc2studio-monitor-') as tmp:
        if real and os.environ.get('PC2_PROGRESS_FILE'):
            wrapper=pathlib.Path(tmp)/'curl'
            wrapper.write_text('#!/bin/sh\nexec '+shlex.quote(sys.executable)+' '+shlex.quote(str(pathlib.Path(__file__).resolve()))+' --curl-monitor "$@"\n')
            wrapper.chmod(0o755)
            os.environ['PC2_REAL_CURL']=real
            os.environ['PATH']=tmp+os.pathsep+os.environ.get('PATH','')
        if not any(f in flags for f in ('--dry-run','--keep-work')):
            # Preserve original one-command behavior, including its preflight choices.
            print('STUDIO_PHASE: 后端准备工具链、资源与 APK 构建',flush=True)
            rc = subprocess.call([sys.executable,'-u',str(backend),str(source),*flags],cwd=out)
            return finish_build(rc, out, destination, flags)
        args=['--source',str(source),'--name',name,'--application-id',appid,'--out',str(out),'--engine',engine,*flags]
        if '--dry-run' not in flags and engine not in ('crysirror','godot'):
            tools=mod.ensure_toolchain(need_browser=True,need_gradle=True)
            args+=['--preflight','--browser',str(tools['browser']),'--sdk',str(tools['sdk']),'--java-home',str(tools['java_home']),'--gradle',str(tools['gradle'])]
        print('STUDIO_PHASE: 游戏资源处理与构建' if '--dry-run' not in flags else 'STUDIO_PHASE: 检测与资源预处理', flush=True)
        rc = subprocess.call([sys.executable,'-u',str(backend),*args],cwd=out)
        return finish_build(rc, out, destination, flags)

if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('Error: '+str(exc),file=sys.stderr,flush=True)
        sys.exit(1)

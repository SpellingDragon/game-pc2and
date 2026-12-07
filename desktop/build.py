"""Build the Windows x64 installer from tracked sources; run on Linux with Go/Clang."""
import argparse
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
WHEEL_NAME = 'websocket_client-1.9.0-py3-none-any.whl'
WHEEL_SHA256 = 'af248a825037ef591efbf6ed20cc5faa03d3b47b9e5a2230a529eeee1c1fc3ef'


def run(*args, **kw):
    subprocess.run(list(map(str, args)), check=True, **kw)


def project_version():
    value = (HERE / 'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?', value):
        raise ValueError(f'Invalid desktop/VERSION: {value!r}')
    return value


def resolve_fonttools_wheel(path):
    """Return the locally supplied fontTools wheel, or None to install it online.

    A path that does not exist is an error rather than a silent fallback: an
    offline build that silently stops bundling fontTools produces an installer
    whose --ensure-env needs the network.
    """
    if path is None:
        return None
    wheel = pathlib.Path(path).expanduser()
    if not wheel.is_file():
        raise FileNotFoundError(f'fontTools wheel not found: {wheel}')
    return wheel


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--backend', type=pathlib.Path,
                        help='Original v2.4.0 ZIP; otherwise archive tracked upstream files from HEAD')
    parser.add_argument('--wheel', type=pathlib.Path,
                        help='Optional locally supplied websocket-client 1.9.0 wheel')
    parser.add_argument('--fonttools-wheel', type=pathlib.Path,
                        help='Optional locally supplied fontTools wheel bundled into the installer')
    parser.add_argument('--out', type=pathlib.Path, default=HERE / 'dist')
    parser.add_argument('--uninstaller', type=pathlib.Path,
                        help='Prebuilt Uninstall.exe to embed (for signing before embedding)')
    parser.add_argument('--uninstaller-out', type=pathlib.Path,
                        help='Also copy the built Uninstall.exe here, for signing')
    args = parser.parse_args()
    fonttools_wheel = resolve_fonttools_wheel(args.fonttools_wheel)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    version = project_version()

    with tempfile.TemporaryDirectory() as temp:
        stage = pathlib.Path(temp)
        native = stage / 'native'
        native.mkdir()
        (stage / 'wheels').mkdir()
        (stage / 'uninstaller').mkdir()

        for name in ('Studio.ps1', 'Prepare.ps1', 'ShellIdentity.ps1', 'Launch.py', 'main.go', 'VERSION'):
            shutil.copyfile(HERE / name, stage / name)
        for name in ('main.go', 'icon.py', 'fixpe.py'):
            shutil.copyfile(HERE / 'native' / name, native / name)
        shutil.copyfile(HERE / 'uninstaller' / 'main.go', stage / 'uninstaller' / 'main.go')

        if args.backend:
            shutil.copyfile(args.backend, stage / 'backend.zip')
        else:
            run('git', 'archive', '--format=zip', '-o', stage / 'backend.zip', 'HEAD', '--',
                '.', ':(exclude)desktop', ':(exclude).github/workflows/desktop-windows.yml',
                ':(exclude).github/workflows/release.yml', cwd=HERE.parent)
        with zipfile.ZipFile(stage / 'backend.zip') as archive:
            if archive.testzip() or 'skills/pc2android/scripts/pc2android.py' not in archive.namelist():
                raise ValueError('Invalid backend archive layout')
        backend_sha = hashlib.sha256((stage / 'backend.zip').read_bytes()).hexdigest()
        (stage / 'backend.sha256').write_text(backend_sha + '\n', encoding='ascii')

        wheel = stage / 'wheels' / WHEEL_NAME
        if args.wheel:
            shutil.copyfile(args.wheel, wheel)
        else:
            run(sys.executable, '-m', 'pip', '--isolated', 'download', '--index-url',
                'https://pypi.org/simple/', '--only-binary=:all:', '--no-deps',
                '--dest', wheel.parent, 'websocket-client==1.9.0')
        wheel_sha = hashlib.sha256(wheel.read_bytes()).hexdigest()
        if wheel_sha != WHEEL_SHA256:
            raise ValueError(f'websocket-client wheel SHA-256 mismatch: {wheel_sha}')

        sums = []
        if fonttools_wheel is not None:
            shutil.copyfile(fonttools_wheel, stage / 'wheels' / fonttools_wheel.name)
            sums.append(f'{hashlib.sha256(fonttools_wheel.read_bytes()).hexdigest()}  {fonttools_wheel.name}')

        run(sys.executable, 'icon.py', cwd=native)
        run('clang', '--target=x86_64-w64-windows-gnu', '-c', 'resource.s', '-o', 'resource.syso', cwd=native)
        (native / 'resource.s').unlink()
        shutil.copyfile(native / 'Studio.ico', stage / 'Studio.ico')
        shutil.copyfile(native / 'resource.syso', stage / 'resource.syso')

        env = dict(os.environ, GOOS='windows', GOARCH='amd64', CGO_ENABLED='0', GO111MODULE='off')
        ldflags = f'-H=windowsgui -s -w -X main.version={version}'
        run('go', 'build', '-trimpath', f'-ldflags={ldflags}', '-o', stage / 'PC2Android-Studio.exe', '.',
            cwd=native, env=env)
        run(sys.executable, native / 'fixpe.py', stage / 'PC2Android-Studio.exe')
        if args.uninstaller:
            shutil.copyfile(args.uninstaller, stage / 'Uninstall.exe')
        else:
            run('go', 'build', '-trimpath', f'-ldflags={ldflags}', '-o', stage / 'Uninstall.exe', '.',
                cwd=stage / 'uninstaller', env=env)
            if args.uninstaller_out:
                args.uninstaller_out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(stage / 'Uninstall.exe', args.uninstaller_out)

        installer = out / f'PC2Android-Studio-v{version}-win-x64-Setup.exe'
        run('go', 'build', '-trimpath', f'-ldflags={ldflags}', '-o', installer, '.', cwd=stage, env=env)
        run(sys.executable, native / 'fixpe.py', installer)
        if (stage / 'backend.zip').read_bytes() not in installer.read_bytes():
            raise ValueError('Embedded backend archive was not found in the installer')
        installer_sha = hashlib.sha256(installer.read_bytes()).hexdigest()
        sums.insert(0, f'{installer_sha}  {installer.name}')
        (out / 'SHA256SUMS').write_text('\n'.join(sums) + '\n', encoding='ascii')
        print('Backend SHA256:', backend_sha)
        print('Uninstaller SHA256:', hashlib.sha256((stage / 'Uninstall.exe').read_bytes()).hexdigest())
        print('Installer SHA256:', installer_sha)
        print('Installer:', installer)


if __name__ == '__main__':
    main()

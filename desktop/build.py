"""Build Windows x64 installer from tracked sources; run on Linux with Go/Clang."""
import argparse, hashlib, os, pathlib, shutil, subprocess, sys, tempfile, zipfile
HERE=pathlib.Path(__file__).resolve().parent

def run(*args, **kw):
    subprocess.run(list(map(str,args)), check=True, **kw)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--backend',type=pathlib.Path,help='Original v2.4.0 ZIP; otherwise archive tracked upstream files from HEAD'); p.add_argument('--wheel',type=pathlib.Path,help='Optional locally supplied websocket-client 1.9.0 wheel'); p.add_argument('--out',type=pathlib.Path,default=HERE/'dist'); a=p.parse_args(); out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        d=pathlib.Path(temp); n=d/'native';n.mkdir(); (d/'wheels').mkdir()
        for f in ('Studio.ps1','Prepare.ps1','ShellIdentity.ps1','Launch.py','main.go'): shutil.copyfile(HERE/f,d/f)
        for f in ('main.go','icon.py','fixpe.py'): shutil.copyfile(HERE/'native'/f,n/f)
        if a.backend: shutil.copyfile(a.backend,d/'backend.zip')
        else:
            run('git','archive','--format=zip','-o',d/'backend.zip','HEAD','--','.',' :(exclude)desktop'.strip(),':(exclude).github/workflows/desktop-windows.yml',cwd=HERE.parent)
        with zipfile.ZipFile(d/'backend.zip') as z:
            if z.testzip() or 'skills/pc2android/scripts/pc2android.py' not in z.namelist(): raise ValueError('Invalid backend archive layout')
        sha=hashlib.sha256((d/'backend.zip').read_bytes()).hexdigest()
        old='244e4cd0f50dc0bbfa469bc14088380d73e8047a20c6515856cb12058ba3a6f4'
        f=d/'Studio.ps1'; text=f.read_text(encoding='utf-8-sig').replace(old,sha).replace(old[:12],sha[:12]);f.write_text(text,encoding='utf-8-sig')
        wheel=d/'wheels/websocket_client-1.9.0-py3-none-any.whl'
        if a.wheel: shutil.copyfile(a.wheel,wheel)
        else: run(sys.executable,'-m','pip','--isolated','download','--index-url','https://pypi.org/simple/','--only-binary=:all:','--no-deps','--dest',wheel.parent,'websocket-client==1.9.0')
        run(sys.executable,'icon.py',cwd=n)
        run('clang','--target=x86_64-w64-windows-gnu','-c','resource.s','-o','resource.syso',cwd=n)
        (n/'resource.s').unlink()
        shutil.copyfile(n/'Studio.ico',d/'Studio.ico');shutil.copyfile(n/'resource.syso',d/'resource.syso')
        env=dict(os.environ,GOOS='windows',GOARCH='amd64',CGO_ENABLED='0',GO111MODULE='off')
        run('go','build','-trimpath','-ldflags=-H=windowsgui -s -w','-o',d/'PC2Android-Studio.exe','.',cwd=n,env=env)
        run(sys.executable,n/'fixpe.py',d/'PC2Android-Studio.exe')
        exe=out/'PC2Android-Studio-v1.0.0-rc.1-win-x64-Setup.exe'
        run('go','build','-trimpath','-ldflags=-H=windowsgui -s -w','-o',exe,'.',cwd=d,env=env)
        run(sys.executable,n/'fixpe.py',exe)
        assert (d/'backend.zip').read_bytes() in exe.read_bytes()
        print('Backend SHA256:',sha); print('Installer SHA256:',hashlib.sha256(exe.read_bytes()).hexdigest())
if __name__=='__main__': main()

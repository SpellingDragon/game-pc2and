#!/usr/bin/env python3
"""rgss3 真机验收 runtime-evidence 采集器（05 域准备件，W4 全量验收用）。

三层 SHA-256 绑定（与 openspec-multilevel-planning ⚙runtime-evidence 契约同构）：
  source    —— 源游戏根下的 Game.rgss3a / Game.ini；
  artifact  —— 交付 APK；
  installed —— 设备上 `pm path <pkg>` 解析出的 base.apk（adb pull 到临时文件后本地计算）。

退出码：
  0  三层齐全且 artifact == installed（--source-only 下为 source + artifact 齐全）；
  1  artifact 与 installed 哈希漂移（设备上是旧包，须重装重验）；
  2  任一层缺失或采集失败（无 adb / 无在线设备 / 未安装 / 文件不可读）。

仅标准库。--source-only 供无设备环境先绑定 source/artifact 两层；
manifest JSON 供验收记录（openspec/.../acceptance/validation-*.md）引用。
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOURCE_FILES = ("Game.rgss3a", "Game.ini")
DEFAULT_PKG = os.environ.get("PC2A_RGSS3_PKG", "com.p2a.rgss3.preset")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(msg):
    print(f"FAIL {msg}", file=sys.stderr)
    sys.exit(2)


def adb_base(serial):
    adb = shutil.which("adb")
    if adb is None:
        fail("找不到 adb（installed 层需要 adb；无设备环境请用 --source-only）")
    cmd = [adb]
    if serial:
        cmd += ["-s", serial]
    return cmd


def online_serials(cmd):
    out = subprocess.run(cmd + ["devices"], capture_output=True, text=True)
    if out.returncode != 0:
        fail(f"adb devices 失败：{out.stderr.strip()}")
    serials = []
    for line in out.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[1].strip() == "device":
            serials.append(parts[0].strip())
    return serials


def installed_sha256(cmd, pkg):
    pm = subprocess.run(cmd + ["shell", "pm", "path", pkg],
                        capture_output=True, text=True)
    if pm.returncode != 0:
        fail(f"pm path {pkg} 失败：{pm.stderr.strip()}")
    remotes = [line.strip()[len("package:"):]
               for line in pm.stdout.splitlines()
               if line.strip().startswith("package:")]
    if not remotes:
        fail(f"installed 层缺失：{pkg} 未安装（pm path 无 package: 行）")
    remote = remotes[0]
    with tempfile.TemporaryDirectory(prefix="rgss3-evidence-") as tmp:
        local = Path(tmp) / "base.apk"
        pull = subprocess.run(cmd + ["pull", remote, str(local)],
                              capture_output=True, text=True)
        if pull.returncode != 0 or not local.is_file():
            fail(f"adb pull {remote} 失败：{pull.stderr.strip()}")
        return remote, sha256_file(local), local.stat().st_size


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="rgss3 runtime-evidence：source/artifact/installed 三层 SHA-256 绑定")
    parser.add_argument("--source", required=True, help="源游戏根（含 Game.rgss3a/Game.ini）")
    parser.add_argument("--artifact", required=True, help="交付 APK 路径")
    parser.add_argument("--serial", default=None,
                        help="设备号（缺省取 adb 第一个在线设备；--source-only 下忽略）")
    parser.add_argument("--pkg", default=DEFAULT_PKG, help=f"包名（缺省 {DEFAULT_PKG}）")
    parser.add_argument("--json", required=True, help="manifest JSON 输出路径")
    parser.add_argument("--source-only", action="store_true",
                        help="无设备模式：只算 source/artifact 两层")
    args = parser.parse_args(argv)

    source_root = Path(args.source)
    if not source_root.is_dir():
        fail(f"source 层缺失：源游戏根不是目录（{source_root}）")
    sources = {}
    for name in SOURCE_FILES:
        path = source_root / name
        if not path.is_file():
            fail(f"source 层缺失：{path}")
        sources[name] = {"path": str(path.resolve()),
                         "sha256": sha256_file(path),
                         "size": path.stat().st_size}

    artifact = Path(args.artifact)
    if not artifact.is_file():
        fail(f"artifact 层缺失：交付 APK 不存在（{artifact}）")
    artifact_sha = sha256_file(artifact)
    artifact_info = {"path": str(artifact.resolve()),
                     "sha256": artifact_sha,
                     "size": artifact.stat().st_size}

    installed_info = None
    matched = None
    if not args.source_only:
        cmd = adb_base(args.serial)
        serials = online_serials(cmd)
        if not serials:
            fail("installed 层缺失：adb devices 无在线设备")
        if args.serial and args.serial not in serials:
            fail(f"installed 层缺失：设备 {args.serial} 不在线（在线：{serials}）")
        serial = args.serial or serials[0]
        remote, installed_sha, installed_size = installed_sha256(cmd, args.pkg)
        installed_info = {"serial": serial,
                          "package": args.pkg,
                          "path": remote,
                          "sha256": installed_sha,
                          "size": installed_size}
        matched = artifact_sha == installed_sha

    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "mode": "source-only" if args.source_only else "full",
        "source": {"root": str(source_root.resolve()), "files": sources},
        "artifact": artifact_info,
        "installed": installed_info,
        "matched": matched,
    }

    out = Path(args.json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    for name, info in sources.items():
        print(f"source\t{name}\t{info['sha256']}")
    print(f"artifact\t{artifact_info['path']}\t{artifact_sha}")
    if installed_info is not None:
        print(f"installed\t{installed_info['serial']}:{installed_info['path']}"
              f"\t{installed_info['sha256']}")
    print(f"matched\t{str(matched).lower()}")
    print(f"manifest\t{out}")

    if matched is False:
        print(f"FAIL installed artifact differs from built artifact: "
              f"artifact={artifact_sha} installed={installed_info['sha256']}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

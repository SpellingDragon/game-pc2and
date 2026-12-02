# PC2Android Studio

Windows x64 desktop frontend (1.0.0-rc.1), initially tested against game-pc2and 2.4.0. The conversion backend is not modified. The GUI uses WPF/Windows PowerShell behind a Go GUI-subsystem launcher; it is not a native C# application.

## 使用

运行 Setup.exe，使用桌面快捷方式打开，首次在环境中心自动配置 WSL2、Ubuntu 和依赖；需要网络、可能需要管理员授权或重启。BIOS 虚拟化必须由用户开启。导入完整游戏目录，选择输出目录并开始转换。KRKR 的 XP3 资源应与原游戏 EXE 一起提供。预检只检查文件存在，不保证游戏兼容。构建在 WSL 的 Linux 文件系统执行，完成后复制 APK 到 Windows 并校验 SHA-256。失败保留工作目录，日志可从界面查看。不同任务使用独立构建目录。安装器仅请求关闭旧版，不强制终止正在执行的任务。

## Build / 开发

Linux 上需要 Python 3.12+（含 pip）、Go 1.23+、Clang（支持 Windows COFF）、Git。在仓库根目录运行：

```sh
python -m pip install 'Pillow>=10,<13'
python -m unittest discover -s desktop/tests -v
python desktop/build.py
```

默认从当前 Git HEAD 打包原仓库文件，排除 desktop 与本工作流；请在提交源码后构建。针对 2.4.0 原始 ZIP 可使用 `python desktop/build.py --backend /path/to/game-pc2and-2.4.0.zip`。归档必须直接包含 `skills/pc2android/scripts/pc2android.py`（不能有额外顶层目录）。脚本在临时目录生成图标资源、下载官方 websocket-client 1.9.0 wheel、编译启动器及安装器，输出到 desktop/dist。后端归档的 SHA-256 写入暂存的启动脚本，不更改原源码。可用 `--wheel` 提供本地可信 wheel 以便离线构建。其他后端版本兼容性未经验证。不要提交生成的 EXE、后端 ZIP、wheel 或缓存。CI 构建工件供测试，非自动发布。

## Layout

- `Studio.ps1`: WPF UI, history, progress, path selection and task monitoring
- `Prepare.ps1`: environment setup
- `Launch.py`: backend adapter, preflight, Rust/JDK checks, progress relay and export
- `ShellIdentity.ps1`: Windows shell identity
- `main.go`: installer and upgrade guard
- `native/`: GUI launcher and generated icon source
- `tests/`: adapter regression tests (mock APK, no Android build)

## Testing and limitations

Previous LinuxBuildFix package: user reports successful KRKR game playback after restoring the missing original EXE. This release candidate adds an early XP3/EXE check; it is not itself Windows-tested. Local adapter tests and cross-build succeeded using the supplied 2.4.0 archive and a locally available repackaged wheel. CI uses the official wheel instead; that network download and CI run have not been verified here. No signing certificate is included. Other engines, fresh Windows setups, task cancellation, and comprehensive proxy support require further work. The progress display uses measured tool data when available and indeterminate state otherwise. The original MIT license and third-party notices are retained in the backend archive. The wheel retains its own license. See the parent repository LICENSE; desktop contributions are proposed under the same MIT terms, subject to contributor/maintainer review.

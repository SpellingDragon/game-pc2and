# PC2Android Studio

Windows x64 desktop frontend (1.0.0-rc.3) for game-pc2and 2.4.0. The conversion engine is the
original Python backend; this frontend adds an installer, a WPF/Windows PowerShell UI, a Go
GUI-subsystem launcher, and a small public Studio contract on the backend. It is not a native C#
application and it does not reimplement any engine logic.

## 使用

运行 Setup.exe，使用桌面快捷方式打开，首次在环境中心自动配置 WSL2、Ubuntu 和依赖；需要网络、可能需要管理员授权或重启。BIOS 虚拟化必须由用户开启。导入完整游戏目录，选择输出目录并开始转换。KRKR 的 XP3 资源应与原游戏 EXE 一起提供，缺失时会在构建前给出明确错误。预检只检查文件存在，不保证游戏兼容。

构建在 WSL 的 Linux 文件系统执行，完成后复制 APK 到 Windows 并校验 SHA-256。失败或取消时保留 Linux 工作目录；日志可从界面查看。不同任务使用独立工作目录。任务运行中可以点击“取消任务”；超时后只终止该任务的进程树，不结束其他程序。关闭窗口时若有任务在运行，会询问“取消任务并退出”。安装器检测到旧版仍在配置或转换时只提示，不强制结束。

卸载使用 Windows“设置 → 应用 → 已安装的应用 → PC2Android Studio”，或安装目录中的 `Uninstall.exe`。卸载会删除程序、快捷方式、本机历史/日志和卸载注册信息；不会删除 WSL Ubuntu、游戏源文件、Linux 构建缓存或已导出的 APK。静默卸载使用 `Uninstall.exe --yes`。安装器默认拒绝降级，确需降级时可使用 `--force`。

环境中心的“打开配置文件”在 WSL 内创建并打开 `~/.pc2android/config.json`（不存在时先写入带注释的模板），Windows 侧也可经 `\\wsl$\<distro>\home\<user>\.pc2android\config.json` 访问。配置文件分节（`hymt3` / `toolchain`）与“旗标 > 配置文件 > 自动”的优先级见 [skills/pc2android/SKILL.md](../skills/pc2android/SKILL.md)。

## 退出码

| 代码 | 含义 | 处理 |
| --- | --- | --- |
| 0 | 成功 | 查看导出目录 |
| 1 | 一般错误 | 查看 error 日志 |
| 10 | 环境配置需要重启 Windows | 重启并登录，配置会继续 |
| 20 | 硬件虚拟化未启用 | 在 BIOS/UEFI 开启 VT-x/AMD SVM 后重试 |
| 130 | 用户取消 | 工作目录按保留策略留存，可重新运行 |

安装器遇到旧版任务时显示 BUSY 提示并退出，不写文件；它不会用 `taskkill /T` 结束安装器自身的父进程。rc.3 未签名，Windows SmartScreen 可能提示未知发布者。

## 后端契约

`Launch.py` 只消费以下公开接口，不再包含 KRKR/XP3、Rust 版本或后端目录布局知识：

- `python3 pc2android.py --studio-inspect <source>` → JSON：`contract/source/engine/name/application_id/problems`，加法字段 `options/backend_version/workbook/qlie` 可选
- `python3 pc2android.py --studio-result <out>` → JSON：`contract/out/apk/apk_count/sha256/reports/work_dirs/cache`
- `python3 pc2android.py --ensure-env [--wheel PATH]` → JSON：Rust、targets、venv、Python 包版本
- `STUDIO_EVENT {json}` / `STUDIO_RESULT {json}` 行：构建阶段、进度和最终导出结果
- 现有函数 `detect_engine`、`derive_identity`、`ensure_toolchain` 和 CLI 保持原行为

契约版本为 1；适配层发现版本不匹配会中止并给出可操作错误。契约遵循加法不升版：inspect 载荷只新增可选字段（如 `options`、`backend_version`、`workbook`、`qlie`），`contract` 保持 1；界面按载荷中的 `options` 动态渲染转换选项（翻译组按引擎能力出现、与有无对照表无关，作弊仅 WebView 引擎），载荷无 `options` 时适配层回退到内置选项清单，生成旗标与旧版逐字相同。XP3/EXE 校验、工作目录与报告目录命名、Rust 工具链版本均由后端单点维护；其他前端（CLI、未来 macOS/Linux GUI）得到同一规则。本次改动不改变任何引擎行为，后端只增加上述公开接口。

## Build / 开发

Linux 上需要 Python 3.12+（含 pip）、Go 1.23+、Clang（支持 Windows COFF）、Git。在仓库根目录运行：

```sh
python -m pip install 'Pillow>=10,<14'
python -m unittest discover -s desktop/tests -v
python desktop/build.py
```

默认从当前 Git HEAD 打包原仓库文件，排除 desktop 与本工作流；请在提交源码后构建。针对 2.4.0 原始 ZIP 可使用 `python desktop/build.py --backend /path/to/game-pc2and-2.4.0.zip`。归档必须直接包含 `skills/pc2android/scripts/pc2android.py`（不能有额外顶层目录）。脚本读取 `desktop/VERSION` 作为唯一版本源，生成图标资源、下载并校验官方 websocket-client 1.9.0 wheel、编译启动器、卸载器和安装器，输出安装包和 `SHA256SUMS` 到 `desktop/dist`。`--uninstaller-out` 可单独产出 `Uninstall.exe` 以便先签名，`--uninstaller` 可把已签名的卸载器嵌回安装器。后端归档的 SHA-256 写入 `backend.sha256` 并嵌入安装器。可用 `--wheel` 提供本地可信 wheel 以便离线构建。其他后端版本兼容性未经验证。不要提交生成的 EXE、后端 ZIP、wheel 或缓存。CI 构建工件供测试，非自动发布。

测试包括 11 个使用 fake backend 的契约测试（单/多/缺失 APK、SHA 不匹配、参数形态、requires_toolchain、取消、dry-run、契约版本不匹配）；另外单独做了 `fixpe.py` 对旧安装包的字节级等价检查，以及一次完整本地交叉构建。CI 的 `windows-smoke` 会解析 PowerShell、运行安装器 `--version` 并核对 `SHA256SUMS`；WPF 交互仍需人工验证。

## Layout

- `Studio.ps1`: WPF UI, history, progress, cancel/close, path selection and task monitoring
- `Prepare.ps1`: WSL2/Ubuntu and dependency setup; delegates Rust/Python versions to `--ensure-env`
- `Launch.py`: contract-only adapter, isolated work dir, cancellation, export and SHA-256 relay
- `ShellIdentity.ps1`: Windows shell identity
- `main.go`: installer, version/upgrade guard, uninstall registration
- `uninstaller/`: per-user uninstaller copied by the installer and registered in Windows Settings
- `native/`: GUI launcher, generic PE icon patcher and generated icon source
- `tests/`: adapter contract tests with a fake backend (no Android build)
- `RELEASE.md` / `RELEASE-NOTES.md`: release gates, signing and draft-release workflow

发布流程见 `desktop/RELEASE.md`。`.github/workflows/release.yml` 只在 tag 上创建 draft release；签名和正式发布必须人工完成。

## Testing and limitations

The earlier LinuxBuildFix package was reported by the user to play a KRKR game after restoring the missing original EXE. rc.2 added an early XP3/EXE check and moved that check into the backend; rc.3 keeps it, adds the additive dynamic-options fields to the inspect payload, and adds the per-user uninstaller with the draft-release workflow. This rc.3 has not been regression-tested on a fresh physical Windows machine; the local verification here used the supplied archive plus a locally available official wheel and a cross-build on this host. CI uses the official wheel and its result must be read from the PR checks, not assumed.

WSL2 + hardware virtualization is a hard requirement; this is not a native Windows backend. There is no macOS/Linux GUI. ARM64 Windows is not supported. No signing certificate is included, so the installer is unsigned. Proxy support is best-effort. History stores user-selected paths locally in the installation directory and can be cleared from the UI; logs are kept for troubleshooting. The progress display prefers `STUDIO_EVENT` JSON and falls back to legacy text. The original MIT license and third-party notices are retained in the backend archive. The wheel retains its own license. See the parent repository LICENSE; desktop contributions are proposed under the same MIT terms, subject to contributor/maintainer review.

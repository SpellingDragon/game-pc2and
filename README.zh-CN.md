# game-pc2and：PC 游戏转安卓 APK 构建器

一条命令，把 PC 视觉小说、RPG Maker MV/MZ、RPG Maker VX Ace 与 Godot 游戏打成已签名、已校验的安卓安装包。引擎识别、工具链安装、触屏适配与本地翻译全部内置，无需 Android Studio。Windows x64 另有图形界面 PC2Android Studio，拖入游戏文件夹即可转换。

[![CI](https://github.com/SpellingDragon/game-pc2and/actions/workflows/ci.yml/badge.svg)](https://github.com/SpellingDragon/game-pc2and/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SpellingDragon/game-pc2and?label=release)](https://github.com/SpellingDragon/game-pc2and/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

[English](README.md) · [下载最新版](https://github.com/SpellingDragon/game-pc2and/releases/latest) · [演示视频](https://github.com/SpellingDragon/game-pc2and/releases/latest/download/game-pc2and-demo.mp4) · [命令行文档](skills/pc2android/SKILL.md)

![PC 游戏转安卓 APK 构建器：自动配置、触屏适配与构建校验](docs/images/hero.png)

## 项目特点

- **一条命令。** 自动识别工程，选择 WebView、CrySirror 或 Godot 恢复导出，直接生成可安装的 `<name>-*.apk`，并打印 `APK=` 与 `SHA256=`。
- **Windows 图形界面。** PC2Android Studio 以 `Setup.exe` 安装，首次启动自动配置 WSL2 与 Ubuntu；拖拽导入游戏，实时查看进度与日志，转换记录可复用配置。
- **零环境负担。** 缺失的 JDK、SDK、Gradle、Rust、NDK 自动装入 `~/.pc2android/`，后续构建复用。
- **视觉小说覆盖广。** KiriKiri、Siglus、RealLive、QLIE 等二十余种引擎经 CrySirror 原生运行；RPG Maker MV/MZ、NW.js、Electron 走 WebView；RPG Maker VX Ace 由随包 mkxp-z Android 运行时以单游戏预置包运行（源码与 GPL-3.0 许可随包）；Godot GDScript/GL 项目自动恢复并导出。
- **触屏可玩。** 菜单类保留直接触控，连续操作注入多指虚拟键盘；CrySirror 按引擎自动生成 `input-profile.json`（`--input-mode auto|touch|rich|full|none`，指针优先类默认折叠仅留右上角 `KEY` 手柄，键控/战棋类按需展开精简键集）；滚轮与 PageUp/PageDown 可到达 QLIE 原生界面。
- **本地翻译。** 覆盖 RPG Maker MV/MZ、QLIE、WillPlus/AdvHD 与 KiriKiri 表驱动翻译，以及 Aoi、Pasture、SRPG Studio、Artemis、Bishop 的只读抽取适配器（译文以运行时覆盖表生效，原始容器零改写）。无对照表时均从游戏数据抽取原文翻译，并在生成与回写/覆盖双闸门阻断非排版 Unicode `Cc` 控制字符与结构化泄漏；HYMT3 通过本地 `llama.cpp` 服务完成翻译，无需云端密钥。
- **失败即拒绝。** 签名、对齐、CRC、资源、存档往返和后端检查必须全部通过，否则返回非零退出码，不交付未检查产物。

## 快速开始

**Windows 10/11 x64 图形界面。** 在 [Windows desktop build](https://github.com/SpellingDragon/game-pc2and/actions/workflows/desktop-windows.yml) 工作流下载 `PC2Android-Studio-win-x64` 工件（或在仓库根目录运行 `python desktop/build.py` 自行构建），运行 `Setup.exe`，然后从桌面快捷方式打开 PC2Android Studio。首次启动自动配置 WSL2、Ubuntu 与依赖：需要联网，可能请求管理员授权或重启；BIOS 硬件虚拟化（VT-x/AMD SVM）必须已开启。构建在 WSL2 的 Linux 文件系统中执行，完成后把 APK 复制回 Windows 并校验 SHA-256。细节见 [desktop/README.md](desktop/README.md)。

**命令行（macOS / Linux）。** 准备 Python 3、Git、curl；CrySirror 产物另需 rustup 与 Rust 1.95+。

```bash
git clone https://github.com/SpellingDragon/game-pc2and.git
cd game-pc2and
python3 skills/pc2android/scripts/pc2android.py /path/to/game
```

可传游戏根目录、`www/`、`data_Win/`、Godot 可执行文件或 PCK，也可传包含它们的父目录。下载组件会缓存，`PC2ANDROID_HOME` 可改位置。

## Windows 图形界面

![PC2Android Studio：拖拽导入与引擎识别、环境中心一键配置、真实进度与日志、转换记录复用、SHA-256 校验交付](docs/images/studio-windows.png)

PC2Android Studio 是原版 Python 转换核心的 Windows 桌面前端（WPF 界面 + 安装器），引擎逻辑与命令行完全相同，只通过公开的 Studio 契约调用后端。

- **转换工作台。** 拖入或选择游戏目录，设置 APK 导出位置，点击“开始转换”。转换选项按游戏动态生成：翻译组按引擎能力出现、与有无对照表无关（RPG Maker 与 QLIE 无表都可选本地模型翻译），目标语言随翻译方式联动显示；价格/经验作弊仅 WebView 引擎可见。
- **环境中心。** “一键配置 / 修复”自动准备 WSL2、Ubuntu、Python、Rust 与转换依赖；硬件虚拟化未开启时给出操作指引。
- **任务与进度。** 按阶段显示真实下载进度与构建日志；任务可取消，超时只结束该任务的进程树。
- **转换记录。** 在本机保留每次任务的状态、导出目录与日志，可一键复用导入配置。

限制：仅支持 x64（不支持 ARM64 Windows）；构建依赖 WSL2，不是原生 Windows 后端；Studio 处于 1.0.0-rc 阶段，安装包未签名，SmartScreen 可能提示未知发布者。

## 支持的来源

| 输入 | 输出 |
|---|---|
| RPG Maker MV/MZ（可自动翻译）、NW.js、Electron | `<name>-WebView.apk` |
| RPG Maker VX Ace（`rgss3`，mkxp-z 运行时，GPL-3.0） | `<name>-Rgss3.apk`（单游戏预置，`com.p2a.rgss3.<slug>`） |
| KiriKiri、Siglus、RealLive、QLIE 等视觉小说引擎 | `<name>-CrySirror.apk` |
| Godot 4 GDScript + GL Compatibility | `<name>-Godot.apk` 与恢复报告 |
| 其他 Win32 原生游戏 | 使用 Winlator 等兼容层；本工具不模拟任意二进制 |

<details>
<summary>CrySirror 引擎覆盖</summary>

KiriKiri、Siglus、RealLive、AVG32、BGI、SoftPAL、RFVP、NScripter、Circus、CatSystem2、QLIE、Majiro、AliceSoft System 4、System-NNN、SugarPot、codeX RScript、N-System、N2System、Malie、WillPlus/AdvHD、CMVS/CVNS、ExHibit、minori、CM3D2/COM3D2、AmanatsuLocation、SRPG Studio、Artemis、Aoi、Pasture、Bishop。仅在自动识别遗漏受支持目录时使用 `--engine crysirror`。

</details>

## 本地化

`--localization-source` 不指定即自动：识别到对照表就用现成译文，否则不翻译；细节走配置文件 `~/.pc2android/config.json`（`PC2ANDROID_HOME` 可改位置），命令行旗标优先于配置文件。本地模型翻译（`hymt3`）启用与引擎解耦的流水线：文本单元、批量请求、确定性校验、选择性修复、断点缓存。QLIE 与 RPG Maker MV/MZ 无对照表时都从游戏数据抽取原文（QLIE 读取剧本可译行，跳过命令与标签）；QLIE 打包器把剧本改写为新增的 `dataN.pack`，原始加密档案保持不变，引擎只看到普通游戏数据；RPG Maker 译文写回数据文件并注入思源黑体。翻译按统一标准表（TSV，Key/原文/译文/上下文/术语）进行：同一原文的多行可用 key 分别定制译文，`--export-table` 导出标准表模板；XLSX 对照表与标准表可同时存在，后者按 key 覆盖。显式 `--localization-source workbook` 而找不到对照表或标准表会按名报错。模型、并发、服务与缓存参数见 [命令行文档](skills/pc2android/SKILL.md)。

**自动翻译机制。** 翻译核心与引擎解耦，只有抽取和回写是引擎相关。当前适配器注册表包含 RPG Maker MV/MZ、QLIE、WillPlus/AdvHD、KiriKiri，以及 Aoi/Pasture/SRPG Studio/Artemis/Bishop 的运行时覆盖适配器；其他 CrySirror 引擎仍走对照表覆盖包。一次运行会选路线、抽取标准表、通过本地模型翻译（hybrid 术语 + 可选专名提示）、校验并按 key 回写，再由构建断点完成 APK。机制、引擎矩阵与证据状态见 [docs/auto-translation.md](docs/auto-translation.md)，实现细节见 [docs/translation-pipeline.md](docs/translation-pipeline.md)。

## 通过校验代表什么

三种后端都会产出已签名、已对齐、CRC 通过的 APK。WebView 额外检查场景、资源、JavaScript、字体、WebGL 与存档；CrySirror 校验原生库和资源，配套 M1 零具名 Open 硬门禁与五平面真机验收（控制、菜单/模态/存读、渲染视觉、翻译、音频实机非静音）及 APK SHA-256 绑定，具体作品仍建议实机试玩；Godot 检查恢复、导出与许可证文件。当前使用 debug 签名，公开分发前请配置 release 签名。

![已验证的安卓构建：输入画像、修复记录与零 JavaScript 异常](docs/images/preflight.png)

## 高级用法

`--engine`、`--preflight`、`--dry-run`、`--keep-work`、`--browser` 与 `--cheat` 的说明在 [命令行文档](skills/pc2android/SKILL.md)。同一目录也可作为 Agent Skill：

```text
/pc2android /path/to/game
```

连接设备录制现有 WebView 包：`bash docs/device-demo.sh /path/to/Game-WebView.apk`。

## 关联项目

- [CrySirror](https://github.com/SpellingDragon/CrySirror)（[上游](https://github.com/xmoezzz/CrySirror)）—— CrySirror 后端使用的原生视觉小说运行时；本项目在其 fork 上暂存、打补丁和构建。MPL-2.0。
- [mkxp-z](https://github.com/mkxp-z/mkxp-z)（Android fork：[mkxp-z-android-reworked](https://github.com/BookerRues9/mkxp-z-android-reworked)）—— `rgss3` 预置包随包的 RGSS1/2/3 运行时；GPL-3.0，每个预置构建均附带许可全文与 fork 源码入口。
- [TiMiHOKGameTranslator](https://github.com/Tencent/TiMiHOKGameTranslator) —— 表驱动翻译、术语列、枢纽翻译、阶段断点与 LQA 的参考实现；本项目不包含其代码，也不是运行时依赖。Apache-2.0。
- [Hy-MT3](https://github.com/Tencent-Hunyuan/Hy-MT3) —— `hymt3` 路线使用的本地翻译模型；权重单独下载，不随仓库或游戏数据分发。
- [llama.cpp](https://github.com/ggml-org/llama.cpp) —— 提供本地 `llama-server` 推理服务。
- [Source Han Sans / Noto Sans CJK](https://github.com/notofonts/noto-cjk) —— 随译注入 RPG Maker 包的字体（游戏自带字体缺字时）；SIL Open Font License 1.1。
- [fontTools](https://github.com/fonttools/fonttools) —— 打包期字形覆盖检查与字体检查。MIT。

## 许可证与范围

命令行工具采用 MIT；CrySirror 为 MPL-2.0，mkxp-z 运行时为 GPL-3.0，gore、GDRE Tools 与 Godot 为 MIT。每个安装包附带声明。只转换你拥有或获授权使用的游戏；资源、APK 与存档不要提交到本仓库。

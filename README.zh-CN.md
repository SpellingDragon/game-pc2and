# game-pc2and：PC 游戏转安卓 APK 构建器

一条命令，把 RPG Maker MV/MZ、NW.js、Electron、Godot 与 CrySirror 视觉小说打成已签名、已校验的安装包。引擎识别、工具链安装、触屏适配和本地翻译都内置。

[![CI](https://github.com/SpellingDragon/game-pc2and/actions/workflows/ci.yml/badge.svg)](https://github.com/SpellingDragon/game-pc2and/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SpellingDragon/game-pc2and?label=release)](https://github.com/SpellingDragon/game-pc2and/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

[English](README.md) · [下载最新版](https://github.com/SpellingDragon/game-pc2and/releases/latest) · [演示视频](https://github.com/SpellingDragon/game-pc2and/releases/latest/download/game-pc2and-demo.mp4) · [命令行文档](skills/pc2android/SKILL.md)

![PC 游戏转安卓 APK 构建器：自动配置、触屏适配与构建校验](docs/images/hero.png)

## 亮点

- **按引擎分流。** 自动识别工程，选择 WebView、CrySirror 或 Godot 恢复导出，直接生成 `<name>-*.apk`。
- **无需 Android Studio。** 缺失的 JDK、SDK、Gradle、Rust、NDK 会下载到 `~/.pc2android/`，后续构建复用。
- **可玩的操控。** 菜单类保留直接触控，连续操作注入多指虚拟键盘；滚轮与 PageUp/PageDown 可到达 QLIE 原生界面。
- **翻译内置。** QLIE 对照表可转成运行时 JSON；HYMT3 通过本地 llama.cpp 服务完成翻译，不依赖云端密钥。
- **失败即拒绝。** 签名、对齐、CRC、资源、存档往返和后端检查必须全部通过，否则返回非零退出码，不交付未检查产物。

## 快速开始

macOS 或 Linux，准备 Python 3、Git、curl；CrySirror 产物另需 rustup 与 Rust 1.95+。

```bash
git clone https://github.com/SpellingDragon/game-pc2and.git
cd game-pc2and
python3 skills/pc2android/scripts/pc2android.py /path/to/game
```

可传游戏根目录、`www/`、`data_Win/`、Godot 可执行文件或 PCK，也可传包含它们的父目录。成功后输出 `APK=` 与 `SHA256=`；下载的组件会缓存，`PC2ANDROID_HOME` 可改位置。

## 支持的来源

| 输入 | 输出 |
|---|---|
| RPG Maker MV/MZ、NW.js、Electron | `<name>-WebView.apk` |
| KiriKiri、Siglus、RealLive、QLIE 等视觉小说引擎 | `<name>-CrySirror.apk` |
| Godot 4 GDScript + GL Compatibility | `<name>-Godot.apk` 与恢复报告 |
| 其他 Win32 原生游戏 | 使用 Winlator 等兼容层；本工具不模拟任意二进制 |

<details>
<summary>CrySirror 引擎覆盖</summary>

KiriKiri、Siglus、RealLive、AVG32、BGI、SoftPAL、RFVP、NScripter、Circus、CatSystem2、QLIE、Majiro、AliceSoft System 4、System-NNN、SugarPot、codeX RScript、N-System、N2System、Malie、WillPlus/AdvHD、CMVS/CVNS、ExHibit、minori、CM3D2/COM3D2、AmanatsuLocation。仅在自动识别遗漏受支持目录时使用 `--engine crysirror`。

</details>

## QLIE 翻译

带 `文本对照` 或 `translation` 的表格会转成 `qlie-translations.json`，在运行时生效，无需重打包加密档案。`--qlie-translation-engine hymt3` 追加本地 Hy-MT3 1.8B：批量请求、确定性校验、选择性修复、断点缓存。模型、并发、服务与缓存参数见 [命令行文档](skills/pc2android/SKILL.md)。

## 通过校验代表什么

三种后端都会产出已签名、已对齐、CRC 通过的 APK。WebView 额外检查场景、资源、JavaScript、字体、WebGL 与存档；CrySirror 校验原生库和资源，但仍需实机试玩；Godot 检查恢复、导出与许可证文件。当前使用 debug 签名，公开分发前请配置 release 签名。

![已验证的安卓构建：输入画像、修复记录与零 JavaScript 异常](docs/images/preflight.png)

## 高级用法

`--engine`、`--preflight`、`--dry-run`、`--keep-work`、`--browser` 与 `--cheat` 的说明在 [命令行文档](skills/pc2android/SKILL.md)。同一目录也可作为 Agent Skill：

```text
/pc2android /path/to/game
```

连接设备录制现有 WebView 包：`bash docs/device-demo.sh /path/to/Game-WebView.apk`。

## 许可证与范围

命令行工具采用 MIT；CrySirror 为 MPL-2.0，gore、GDRE Tools 与 Godot 为 MIT。每个安装包附带声明。只转换你拥有或获授权使用的游戏；资源、APK 与存档不要提交到本仓库。

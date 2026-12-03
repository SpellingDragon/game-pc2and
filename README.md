# game-pc2and: PC Game to Android APK Builder

One command turns PC visual novels, RPG Maker MV/MZ and Godot titles into a signed, verified Android APK. Engine detection, toolchains, touch adaptation and optional local translation are built in — no Android Studio required.

[![CI](https://github.com/SpellingDragon/game-pc2and/actions/workflows/ci.yml/badge.svg)](https://github.com/SpellingDragon/game-pc2and/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SpellingDragon/game-pc2and?label=release)](https://github.com/SpellingDragon/game-pc2and/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

[简体中文](README.zh-CN.md) · [Latest release](https://github.com/SpellingDragon/game-pc2and/releases/latest) · [Demo video](https://github.com/SpellingDragon/game-pc2and/releases/latest/download/game-pc2and-demo.mp4) · [CLI reference](skills/pc2android/SKILL.md)

![PC game to Android APK builder with automatic setup, touch controls, and build verification](docs/images/hero.png)

## Why this project

- **One command.** Detects the project, picks WebView, CrySirror or Godot recovery, and emits a ready-to-install `<name>-*.apk` with `APK=` and `SHA256=` printed.
- **Zero setup debt.** Missing JDK, SDK, Gradle, Rust and NDK components land in `~/.pc2android/` and are reused across builds.
- **Broad visual-novel coverage.** KiriKiri, Siglus, RealLive, QLIE and twenty-plus more engines run natively through CrySirror; RPG Maker MV/MZ, NW.js and Electron use the WebView backend; Godot GDScript/GL titles are recovered and exported.
- **Playable on touch.** Input profiling keeps direct touch for menus, injects a multi-touch virtual keyboard for continuous play, and forwards wheel/PageUp/PageDown to native QLIE screens.
- **Local translation.** QLIE workbooks become a generated data pack with translated scripts; HYMT3 translates through a local llama.cpp server without cloud keys.
- **Fails closed.** Signing, alignment, CRC, assets, save round-trip and backend checks must pass, or the command exits nonzero instead of shipping an unchecked build.

## Quick start

macOS or Linux with Python 3, Git and curl. CrySirror output also needs rustup and Rust 1.95+.

```bash
git clone https://github.com/SpellingDragon/game-pc2and.git
cd game-pc2and
python3 skills/pc2android/scripts/pc2android.py /path/to/game
```

Pass a game root, `www/`, `data_Win/`, a Godot executable or PCK, or a parent directory. Downloaded tools are cached, and `PC2ANDROID_HOME` relocates them.

## Supported sources

| Input | Output |
|---|---|
| RPG Maker MV/MZ, NW.js, Electron | `<name>-WebView.apk` |
| KiriKiri, Siglus, RealLive, QLIE and other visual-novel engines | `<name>-CrySirror.apk` |
| Godot 4 GDScript with GL Compatibility | `<name>-Godot.apk` plus a recovery report |
| Other Win32-native titles | Use a Windows compatibility layer such as Winlator; arbitrary binaries are not emulated |

<details>
<summary>CrySirror engine coverage</summary>

KiriKiri, Siglus, RealLive, AVG32, BGI, SoftPAL, RFVP, NScripter, Circus, CatSystem2, QLIE, Majiro, AliceSoft System 4, System-NNN, SugarPot, codeX RScript, N-System, N2System, Malie, WillPlus/AdvHD, CMVS/CVNS, ExHibit, minori, CM3D2/COM3D2 and AmanatsuLocation. Use `--engine crysirror` only when detection misses a supported layout.

</details>

## Localization

`--localization-source hymt3` runs the engine-neutral pipeline: workbook text units, batched requests, deterministic validation, selective repair and a resumable cache. The packager rewrites QLIE scenario scripts into a generated `dataN.pack` and keeps the original encrypted archives untouched; the engine sees only ordinary game data. Model, worker, server and checkpoint flags live in the [CLI reference](skills/pc2android/SKILL.md).

## What a successful run guarantees

Every backend produces a signed, aligned, CRC-checked APK. WebView adds scene, asset, JavaScript, font, WebGL and save preflight; CrySirror validates native libraries and assets but still needs device playtesting; Godot checks recovery, export and license files. Builds use a debug key, so configure release signing before distribution.

![Verified Android build with input profile, remediation records, and zero JavaScript exceptions](docs/images/preflight.png)

## Advanced use

`--engine`, `--preflight`, `--dry-run`, `--keep-work`, `--browser` and `--cheat` are documented in the [CLI reference](skills/pc2android/SKILL.md). The same folder doubles as an Agent Skill:

```text
/pc2android /path/to/game
```

Record an existing WebView package on a connected device with `bash docs/device-demo.sh /path/to/Game-WebView.apk`.

## License and scope

The CLI is MIT-licensed; CrySirror is MPL-2.0, while gore, GDRE Tools and Godot are MIT. Notices ship with each package. Convert only games you own or are authorized to use; game assets, APKs and saves do not belong in this repository.

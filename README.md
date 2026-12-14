# game-pc2and: PC Game to Android APK Builder

One command turns PC visual novels, RPG Maker MV/MZ, RPG Maker VX Ace and Godot titles into a signed, verified Android APK. Engine detection, toolchains, touch adaptation and optional local translation are built in — no Android Studio required. On Windows x64, PC2Android Studio wraps the same engine in a desktop app: drop a game folder and convert.

[![CI](https://github.com/SpellingDragon/game-pc2and/actions/workflows/ci.yml/badge.svg)](https://github.com/SpellingDragon/game-pc2and/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SpellingDragon/game-pc2and?label=release)](https://github.com/SpellingDragon/game-pc2and/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

[简体中文](README.zh-CN.md) · [Latest release](https://github.com/SpellingDragon/game-pc2and/releases/latest) · [Demo video](https://github.com/SpellingDragon/game-pc2and/releases/latest/download/game-pc2and-demo.mp4) · [CLI reference](skills/pc2android/SKILL.md)

![PC game to Android APK builder with automatic setup, touch controls, and build verification](docs/images/hero.png)

## Why this project

- **One command.** Detects the project, picks WebView, CrySirror or Godot recovery, and emits a ready-to-install `<name>-*.apk` with `APK=` and `SHA256=` printed.
- **Windows GUI.** PC2Android Studio installs with `Setup.exe`, configures WSL2 and Ubuntu on first launch, and offers drag-and-drop import, live progress, logs and reusable conversion history.
- **Zero setup debt.** Missing JDK, SDK, Gradle, Rust and NDK components land in `~/.pc2android/` and are reused across builds.
- **Broad visual-novel coverage.** KiriKiri, Siglus, RealLive, QLIE and twenty-plus more engines run natively through CrySirror; RPG Maker MV/MZ, NW.js and Electron use the WebView backend; RPG Maker VX Ace runs on the bundled mkxp-z Android runtime as a single-game preset APK (source and GPL-3.0 licence shipped inside); Godot GDScript/GL titles are recovered and exported.
- **Playable on touch.** Input profiling keeps direct touch for menus, injects a multi-touch virtual keyboard for continuous play, generates adaptive CrySirror input profiles (`--input-mode auto|touch|rich|full|none` — collapsed with a top-right `KEY` handle for pointer-first VN engines, minimal required key subset for key-driven engines), and forwards wheel/PageUp/PageDown to native QLIE screens.
- **Local translation.** Full table-driven and local-model (`hymt3`) translation covers RPG Maker MV/MZ, QLIE, WillPlus/AdvHD, KiriKiri, and read-only runtime-override adapters for Aoi, Pasture, SRPG Studio, Artemis and Bishop (original containers untouched). Every route extracts source text when no table ships, enforces Unicode `Cc` control-character and structured-leak guards at both generation and write-back/override gates, and translates through a local `llama.cpp` server without cloud keys.
- **Fails closed.** Signing, alignment, CRC, assets, save round-trip and backend checks must pass, or the command exits nonzero instead of shipping an unchecked build.

## Quick start

**Windows 10/11 x64 GUI.** Download the `PC2Android-Studio-win-x64` artifact from the [Windows desktop build](https://github.com/SpellingDragon/game-pc2and/actions/workflows/desktop-windows.yml) workflow (or build it yourself with `python desktop/build.py` from the repository root), run `Setup.exe`, then open PC2Android Studio from the desktop shortcut. The first launch configures WSL2, Ubuntu and dependencies automatically: it needs network access, may ask for administrator rights or a reboot, and hardware virtualization (VT-x/AMD SVM) must be enabled in the BIOS. Builds run inside the WSL2 Linux filesystem; the APK is copied back to Windows and SHA-256 verified. Details in [desktop/README.md](desktop/README.md).

**Command line (macOS / Linux).** Python 3, Git and curl; CrySirror output also needs rustup and Rust 1.95+.

```bash
git clone https://github.com/SpellingDragon/game-pc2and.git
cd game-pc2and
python3 skills/pc2android/scripts/pc2android.py /path/to/game
```

Pass a game root, `www/`, `data_Win/`, a Godot executable or PCK, or a parent directory. Downloaded tools are cached, and `PC2ANDROID_HOME` relocates them.

## Windows desktop app

![PC2Android Studio: drag-and-drop import with engine detection, one-click environment setup, real progress and logs, reusable history, SHA-256 verified export](docs/images/studio-windows.png)

PC2Android Studio is a Windows desktop frontend (WPF UI plus installer) for the original Python conversion engine. Engine logic is identical to the CLI; the app talks to the backend only through the public Studio contract.

- **Build workbench.** Drop or pick the game folder, set the APK export location, and press Start. Options are generated per game: the translation group appears by engine capability, independent of workbook presence (both RPG Maker and QLIE can use local-model translation without a table), with the target language following the translation mode; the price/EXP cheat shows only for WebView engines.
- **Environment center.** One-click setup or repair prepares WSL2, Ubuntu, Python, Rust and conversion dependencies, with guidance when hardware virtualization is off.
- **Tasks and progress.** Stage status, real download progress and build logs; tasks can be cancelled, and a timeout terminates only that task's process tree.
- **History.** Keeps each task's state, export directory and logs locally, and lets you reuse an import configuration in one click.

Limitations: x64 only (ARM64 Windows is not supported); builds depend on WSL2 and this is not a native Windows backend; Studio is at 1.0.0-rc, the installer is unsigned and SmartScreen may flag an unknown publisher.

## Supported sources

| Input | Output |
|---|---|
| RPG Maker MV/MZ (auto-translatable), NW.js, Electron | `<name>-WebView.apk` |
| RPG Maker VX Ace (`rgss3`, mkxp-z runtime, GPL-3.0) | `<name>-Rgss3.apk` (preset, `com.p2a.rgss3.<slug>`) |
| KiriKiri, Siglus, RealLive, QLIE and other visual-novel engines | `<name>-CrySirror.apk` |
| Godot 4 GDScript with GL Compatibility | `<name>-Godot.apk` plus a recovery report |
| Other Win32-native titles | Use a Windows compatibility layer such as Winlator; arbitrary binaries are not emulated |

<details>
<summary>CrySirror engine coverage</summary>

KiriKiri, Siglus, RealLive, AVG32, BGI, SoftPAL, RFVP, NScripter, Circus, CatSystem2, QLIE, Majiro, AliceSoft System 4, System-NNN, SugarPot, codeX RScript, N-System, N2System, Malie, WillPlus/AdvHD, CMVS/CVNS, ExHibit, minori, CM3D2/COM3D2, AmanatsuLocation, SRPG Studio, Artemis, Aoi, Pasture and Bishop. Use `--engine crysirror` only when detection misses a supported layout.

</details>

## Localization

`--localization-source` defaults to automatic: a shipped translation workbook is used when found, otherwise nothing is translated; details live in the `~/.pc2android/config.json` config file (`PC2ANDROID_HOME` relocates it), and command-line flags override it. Local-model translation (`hymt3`) runs the engine-neutral pipeline: engine adapters turn raw game data into standard text rows, the translation core is engine-independent, and results are written back into the staged copy only. Both QLIE and RPG Maker MV/MZ extract source text from the game when no table exists: the QLIE packager rewrites scenario lines into a generated `dataN.pack` and keeps the original encrypted archives untouched, so the engine sees only ordinary game data; RPG Maker writes translations back into the data files with Source Han Sans injected. Translation is table-driven through a standard TSV table (key, source, target, context, terms): rows sharing one source can carry different per-key translations, `--export-table` writes a blank table template, and a shipped standard table overrides XLSX entries by key. An explicit `--localization-source workbook` with no table fails by name. Model, worker, server and checkpoint flags live in the [CLI reference](skills/pc2android/SKILL.md).

**How automatic translation works.** The translation core is engine-neutral; only extraction and write-back are engine-specific. The current adapter registry includes RPG Maker MV/MZ, QLIE, WillPlus/AdvHD, KiriKiri and the Aoi/Pasture/SRPG Studio/Artemis/Bishop runtime-override adapters, with workbook-only fallback for other CrySirror engines. A run selects a route, extracts a standard table, translates through a local model with hybrid terminology and optional proper-noun hints, validates and writes back by key, then lets the build checkpoints finish the APK. See [docs/auto-translation.md](docs/auto-translation.md) for the mechanism, engine matrix and evidence status; implementation details are in [docs/translation-pipeline.md](docs/translation-pipeline.md).

## What a successful run guarantees

Every backend produces a signed, aligned, CRC-checked APK. WebView adds scene, asset, JavaScript, font, WebGL and save preflight; CrySirror validates native libraries and assets, enforces the M1 zero-named-open delivery gate and five-plane device verification (control, menu/modal/save, rendering, translation, and non-silent audio) with APK SHA-256 binding, and still recommends playtesting per title; Godot checks recovery, export and license files. Builds use a debug key, so configure release signing before distribution.

![Verified Android build with input profile, remediation records, and zero JavaScript exceptions](docs/images/preflight.png)

## Advanced use

`--engine`, `--preflight`, `--dry-run`, `--keep-work`, `--browser` and `--cheat` are documented in the [CLI reference](skills/pc2android/SKILL.md). The same folder doubles as an Agent Skill:

```text
/pc2android /path/to/game
```

Record an existing WebView package on a connected device with `bash docs/device-demo.sh /path/to/Game-WebView.apk`.

## Related projects

- [CrySirror](https://github.com/SpellingDragon/CrySirror) ([upstream](https://github.com/xmoezzz/CrySirror)) — native visual-novel runtime used by the CrySirror backend; this project stages, patches and builds on the fork. MPL-2.0.
- [mkxp-z](https://github.com/mkxp-z/mkxp-z) (Android fork: [mkxp-z-android-reworked](https://github.com/BookerRues9/mkxp-z-android-reworked)) — RGSS1/2/3 runtime bundled as the `rgss3` preset APK; GPL-3.0, with the licence text and a fork source entry shipped inside every preset build.
- [TiMiHOKGameTranslator](https://github.com/Tencent/TiMiHOKGameTranslator) — reference for table-driven translation, terminology, pivot translation, stage checkpoints and LQA. It is not vendored and is not a runtime dependency. Apache-2.0.
- [Hy-MT3](https://github.com/Tencent-Hunyuan/Hy-MT3) — local translation model used by the `hymt3` route; weights are downloaded separately, never bundled with game data.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) — provides the local `llama-server` inference endpoint.
- [Source Han Sans / Noto Sans CJK](https://github.com/notofonts/noto-cjk) — font injected into translated RPG Maker packages whose shipped fonts lack glyphs; SIL Open Font License 1.1.
- [fontTools](https://github.com/fonttools/fonttools) — glyph coverage checks and font inspection during packaging. MIT.

## License and scope

The CLI is MIT-licensed; CrySirror is MPL-2.0, the mkxp-z runtime is GPL-3.0, and gore, GDRE Tools and Godot are MIT. Notices ship with each package. Convert only games you own or are authorized to use; game assets, APKs and saves do not belong in this repository.

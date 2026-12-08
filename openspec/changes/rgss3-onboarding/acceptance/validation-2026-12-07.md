# 设备验证记录 — rgss3-onboarding W0/W1 — 2026-12-07

## 构建（W0 宿主链）

- reworked 基线（2026-12-04 快照）在 macOS 宿主直构（非 Docker）：
  `ANDROID_HOME` + `JAVA_HOME=openjdk@21` + host Ruby 3.1.6 + 官方 cmdline-tools
  13114758（前置 PATH；新版 sdkmanager 的列表格式使脚本 `PLATFORM` 取空并因
  `pipefail` 静默退出——已记录）+ NDK 25.2.9519653（脚本按 deps.json 安装）。
- 产物：`dist/mkxp-z-0.3.0-{arm64-v8a,universal}-release.apk`（BUILD SUCCESSFUL，
  44 tasks，Gradle 9.9.1 / AGP 9.5）。
- 2026-12-08 复跑（增量）：`JAVA_HOME=/opt/homebrew/opt/openjdk`（Homebrew
  openjdk 23.0.2 实测可构建；`openjdk@21` 为断链残留）+ native `make ABI=arm64-v8a`
  增量，SDK 组件已备（platforms 37.0/37.2、NDK 25.2.9519653、build-tools 36.0.0），
  无需容器与重新编译 host Ruby。

## 设备（emulator-5554，arm64-v8a）

| 步骤 | 结果 |
|---|---|
| 安装 universal APK | Success（com.hatkid.mkxpz） |
| 启动 → 库界面 | ✓ "No games yet"（首启） |
| `adb push` 游戏（Game.rgss3a/Audio/Fonts/ini/PublicData，546MB） | ✓ |
| 重启库扫描 | ✓ **Celes — RPG Maker VX Ace · mkxp-z folder**（图标正确） |
| 点击 Celes → 标题 | ✓ 「聖女セレス 白濁の国と渇きの大地」+ 内建触摸控件（L/R/SHIFT/ALT/CTRL/十字/A/B/C/X/Y/Z） |
| 菜单文字 | ✗ 方框（VL Gothic 缺字形）→ **修复验证 ✓**：游戏自带 `VL-PGothic-Regular.ttf`（family "VL PGothic"）；游戏目录 `mkxp.json` 写 `{"fontSub": ["VL Gothic>VL PGothic"]}` 后菜单完整显示（はじめから/つづきから/音量設定/終わる） |
| 触摸输入 | 初测无响应 → **2026-12-08 定位并修复**（见下节）：输入链路完好，缺损在默认触摸布局的键位映射（C 字母键在 RGSS2+ 无绑定）；库界面、DPAD、BACK/F12 均正常 |
| 音量 | 初测不可达 → **2026-12-08 修复验证**（见下节）：`win32api.rb` 补 GetPrivateProfileInt / WritePrivateProfileString，菜单 100 默认值、调值落盘与读回全通过 |

## 结论

- W1 麻雀目标"预置包直入标题"的引擎侧达成（库点击即入标题，VX Ace 正确识别）。
- 字体修复的**通用落点**：打包期在游戏目录生成 `mkxp.json`（`fontSub` = 请求字体→游戏自带日文字体，
  如 VL PGothic）。

## 输入与音量修复 — 2026-12-08

### 根因（带探针的逐层归因）

1. BACK 键可打开游戏抽屉 → Activity `dispatchKeyEvent` 通路正常。
2. TouchOverlay 探针：tap C 控件产生 `keyDown 31 / keyUp 31` → Java 触摸→按键转换正常。
3. SDL 探针：`OnKeyDown keycode=31 scancode=6 ret=1 focus=…` → SDL 接受事件；
   eventthread 探针收到 `KEYDOWN scancode 6` → 事件线程与 keyStates 更新正常。
4. DPAD 长按（300ms）→ 标题高亮从「はじめから」移到「つづきから」→ 输入链路整体完好。
5. **缺损点**：mkxp-z 默认键盘绑定 `src/input/keybindings.cpp`——RGSS1 有
   `Z→Input::A, C→Input::C`；**RGSS2+（VX/VX Ace）仅 `Z→Input::C`，字母 C 键无绑定**。
   `TouchLayout.genericDefault()` 把「C（确定）」映射 `KEYCODE_C`（仅 RGSS1 成立），
   「A」映射 `KEYCODE_Z`（RGSS1=A，RGSS3=确定）——对 VX Ace 均错误。
   修复：确定键改 Space（两代通用 `SPACE→Input::C`），A 键改 Shift（两代通用 `LSHIFT→Input::A`）。

### 音量（win32api.rb IniFile）

- 补 `GetPrivateProfileInt`（缺省返回 default，不再落 0 静音陷阱）与
  `WritePrivateProfileString`（按段/键行级写回、保序保注释、失败返回 0、失效缓存）。
- 宿主 Ruby 行为测试 14 项全过（读/改写/追加/删键/删段/保序）。
- 设备闭环：菜单初始 100/100/100/100（无键→默认值）；左键 3 次 BGM 100→85；
  B 返回后 `Game.ini` 出现 `[AudioVol] BGM=85`（其余 100）；重进菜单读回 85。

### 设备复验（emulator-5554，修正版构建）

| 项 | 结果 |
|---|---|
| 触摸 C（Space 确认）| ✓ 标题「はじめから」→「オープニングを見ますか？」（はい/いいえ）→ 游戏推进 |
| DPAD | ✓ 光标上下移动 |
| BACK / F12 | ✓ 抽屉菜单 / 重置回标题 |
| 音量設定 | ✓ 默认 100；调值 85 落盘 `Game.ini`；重进读回 85 |
| 字体 | ✓ fontSub 持续生效（菜单/对话完整日文） |

截图：`/tmp/s{1..8}-*.png`、`/tmp/shot-{start,volume,vol-70,vol70b,saved}.png`。

## 03 域真实预置构建与设备验证 — 2026-12-08

管线：`python3 skills/pc2android/scripts/pc2android.py --engine rgss3 --source
"/tmp/celes-src/聖女セレス-白濁の国と渇きの大地-" --out /tmp/rgss3-out --name Celes`
（fork = 本地 reworked；宿主 JDK 23/SDK/NDK 25.2；Gradle BUILD SUCCESSFUL 1m12s）。

| 项 | 结果 |
|---|---|
| 产物 | `/tmp/rgss3-out/Celes-Rgss3.apk` 576,924,449 B，sha256 `fca52f22…8427` |
| 包名/标签 | `aapt2 badging`：`package: com.p2a.rgss3.celes`（versionCode 30） |
| assets | `game.preset.json`、`game.manifest.sha256`、`game/Game.rgss3a`(340,204,987 B)、`licenses/GPL-3.0.txt`、`licenses/SOURCE.txt`（pin `88d16d3f…`、Worktree dirty 标注） |
| 字节保真 | 暂存 `Game.rgss3a` sha256 == 源 `cb01be8a…f04a` |
| fontSub | 暂存 `mkxp.json` = `{"fontSub":["VL Gothic>VL PGothic"]}`；占位 `VL-Gothic-Regular.ttf` 由游戏自带 TTF 生成 |
| preset title | cp932 解码：`聖女セレス－白濁の国と渇きの大地－v1.2` |
| 安装 | `adb install -r` Success（与旧 com.hatkid.mkxpz 并存） |
| 首启 | 展开 550MB 到 `Android/data/com.p2a.rgss3.celes/files/game/`（Audio/Fonts/Game.ini/Game.rgss3a/PublicData/mkxp.json），mCurrentFocus=MainActivity（**跳过库界面直入标题**） |
| 标题 | 字体完整（fontSub 生效）、触摸控件齐全；截图 `/tmp/preset-title.png` |
| 音量 | 菜单调 BGM→85，写外部 `Game.ini [AudioVol]`（02.3 存档根闭环） |
| 回归 | 02 域静态 6 + 设备 2 全过（leaf 02.1–02.4 勾选）；03 域 10 用例全过（03.1–03.4 勾选） |

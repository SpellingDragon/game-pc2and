---
name: pc2android
description: 将 PC 上的 HTML5 / RPG Maker MV/MZ（NW.js）/ RPG Maker XP/VX/VX Ace（RGSS1/2/3）/ 纯 JS Electron、CrySirror 支持的 VN 与 Godot 3/4（GDScript/C#）游戏一键打包为单个 Android APK。Use when the user wants to convert a PC game to Android, build an APK, port RPG Maker MV/MZ/XP/VX/VX Ace, NW.js, Electron, supported VN or Godot projects, list supported engine tiers (--list-engines), run pc2android, or needs automatic JDK/Android SDK/Gradle/Chrome/Rust/NDK/GDRE/Godot setup with strict build verification. 触发词：安卓打包、APK、单包安装、RPG Maker、RGSS1、RGSS2、RGSS3、VX Ace、NW.js、Electron、CrySirror、KiriKiri、Siglus、RealLive、Malie、Godot、一键移植、本地预检、引擎分层。可选 RPG Maker 作弊：物品价格取负、敌人经验最高位前加 1。
license: MIT
metadata:
  author: SpellingDragon
---

# pc2android

## Overview

一条命令把项目打包成单个 Android APK。脚本自动安装并校验缺失的 JDK 17、Android SDK 组件、Gradle、Chrome for Testing 与 Python 依赖；CrySirror 路径自动准备 Rust 1.95、Android NDK、Gradle 9.1 与源码；Godot 路径自动定位/恢复 PCK、反编译脚本、转换 imported resources，并准备匹配版本的编辑器与 Android 导出模板。自动生成图标；构建后执行签名/对齐/CRC 校验；WebView 路径执行本地预检，预检发现可补齐的缺失资源会自动找回并重建。**只有退出码 0 才算成功。**

本 skill 遵循 Agent Skills 的 `SKILL.md` 约定，可被任何兼容该约定的 Agent 挂载。

## 使用

1. 确认项目路径存在（游戏根目录、`data_Win` 或 `www` 均可；Electron 为含 `resources/*.asar` 的目录）。
2. 运行本 skill 目录下的脚本。本目录即本 `SKILL.md` 所在目录，脚本路径为 `scripts/pc2android.py`：

```bash
cd <skill-dir>
python3 scripts/pc2android.py <project-path>
```

也可以直接用绝对路径：

```bash
python3 <skill-dir>/scripts/pc2android.py <project-path>
```

可选作弊（仅 RPG Maker 数据）：

```bash
python3 <skill-dir>/scripts/pc2android.py <project-path> --cheat
```

3. 检查退出码与输出：
   - 成功：`APK=...`、`SHA256=...`、`Preflight report: ...`
   - 失败：非零退出，读取 `<name>-preflight/report.json` 的 `failures` 与 `httpErrors`
4. 失败时按“故障处理”修复后重跑；不要跳过校验、不要手工改写报告、不要用旧包冒充成功。

## CrySirror 原生 VN 后端

命令不变，不加参数：

```bash
python3 <skill-dir>/scripts/pc2android.py /path/to/game
```

按 CrySirror 支持列表自动识别 KiriKiri、Siglus、RealLive、AVG32、BGI、SoftPAL、RFVP、NScripter、Circus、CatSystem2、QLIE、Majiro、AliceSoft System 4、System-NNN、SugarPot、codeX RScript、N-System、N2System、Malie、WillPlus/AdvHD、CMVS/CVNS、ExHibit、minori、CM3D2/COM3D2、AmanatsuLocation、SRPG Studio、Artemis、Aoi、Pasture、Bishop 等引擎；首次运行自动准备 CrySirror 源码、Rust 1.95、Android NDK 与 Gradle 9.1，生成 `<name>-CrySirror.apk`。宿主把鼠标滚轮事件转成原生滚轮输入，并把 PageUp/PageDown 转成原生翻页输入；触摸屏上的键类操作由宿主半透明虚拟键盘提供（方向/确认/取消/CTRL 等 12 键，长按右上 KEY 手柄显隐，按住=按下帧、松开=抬起帧）。RPG Maker VX Ace（`rgss3`）由 mkxp-z Android fork（GPL-3.0）以单游戏预置包运行：探测 `Game.ini` Library=RGSS30[01].dll 且 `Game.rgss3a`，输出 `<name>-Rgss3.apk`（applicationId 默认 `com.p2a.rgss3.<slug>`），游戏资源暂存后嵌入 `assets/game/**`，首启展开到 `Android/data/<包名>/files/game` 并跳过库界面直入标题；`assets/licenses` 含 GPL-3.0 文本与源码入口（fork pin）；构建需 `--rgss3-fork`/`RGSS3_FORK_ROOT` 指向 fork 工程。翻译：`--export-table` 可导出 rgss3 标准表（`rpgvx:<Data 文件名>#<序号>` 键），`--localization-source auto|workbook|hymt3` 在暂存副本上按表回写并重打包 `Game.rgss3a`（RGSSAD v3 条目重加密、非文本字节保真），译文缺字时注入思源黑体替换 `Fonts/VL-Gothic-Regular.ttf`；游戏原目录不改写，GPL 许可清单不变。宿主把鼠标滚轮事件转成原生滚轮输入，并把 PageUp/PageDown 转成原生翻页输入。未启用本地化时，带 `_chs`、`_cht`、`_cn`、`_zh`、`汉化`、`mod`、`patch` 等标记的修改版 exe 会优先覆盖暂存主 exe；启用本地化时保留原始主 exe，避免修改版 exe 覆盖项目生成的译文。`SaveData`、`save`、`saves` 会作为首次启动默认存档，已有玩家存档不覆盖，资产标记变化时重新解包；运行存档写在用户可见的 `Android/data/<包名>/files/saves/<游戏名>/`，升级时会从旧的内置目录迁移。带 `文本对照`、`translation`、`汉化`、`中文` 等标记的 XLSX 会作为译文来源（完整发现规则见「本地翻译」一节）；打包器从原始 `dataN.pack` 读取剧本，把命中的文本改写为新增的覆盖包（UTF-16LE），原始加密档案保持不变，引擎只看到普通数据包。WillPlus/AdvHD 的译文直接重写 Pulltop ARC 内的 WS2 剧本（VNTextPatch 兼容隧道编码、跳转地址重映射、`sjis_ext.bin` 映射），引擎不执行原 EXE/DLL。安装 llama.cpp 的 `llama-server` 后，可用 `--localization-source hymt3` 启用本地 HYMT3 翻译；默认使用 Apache-2.0 的 Hy-MT3-1.8B GGUF Q4_K_M 单模型批量直译，确定性校验后仅对失败条目重试；译文只写入生成的覆盖包，引擎无翻译钩子。**QLIE、WillPlus、KiriKiri 与 RPG Maker MV/MZ 无对照表时都从游戏数据抽取原文（QLIE 读取 data*.pack 剧本可译行，跳过 `^` 命令与 `@@` 标签；WillPlus 读取 WS2 消息/人名/选项；KiriKiri 读取 XP3 内 KAG `.ks` 消息与 name/hint 属性）。**Aoi、Pasture、SRPG Studio、Artemis、Bishop 同样支持无表抽取（`--localization-engine aoi|pasture|srpgstudio|artemis|bishop`，只读解析各自容器），译文以 `pc2android-l10n.tsv` 运行时覆盖表生效——宿主按 `TextRun` 整串精确替换，原始容器零改写，覆盖表按 `build` 指纹防漂移；归档回写逃生门默认关闭（无批准引擎即具名拒绝）。`--hymt3-model` 可指定其他本地 GGUF，`--hymt3-workers` 默认取 CPU 核数的 60% 并向上取整，`--hymt3-server` 可复用服务，`--hymt3-cache` 支持断点续跑，并在输出目录生成 `qlie-translations.meta.json` 验收报告。依赖许可证清单和可获取的许可证文本随 APK 放在 `assets/licenses/`。宿主使用 game-pc2and 自有的最小 Activity/Surface 模板，只消费 `libcrysirror_mobile.so`，不复制或修改上游 `platform/android`。需要 git、rustup、curl；首次运行下载量较大。原生运行时不走 Chromium 预检，APK 构建/签名/CRC 通过后退出码为 0；游戏是否完整可玩需实机验证。CrySirror 与 WebView 是并列的后端，按引擎/游戏分别验证。

## QLIE 管线加固补丁清单

CrySirror 源码只取自 fork（`CRYSIRROR_REPOSITORY` = `https://github.com/SpellingDragon/CrySirror.git`）。`ensure_crysirror_source` 在应用补丁前把自动管理的 `~/.pc2android/crysirror` 重置到该仓库最新提交（旧的 `xmoezzz/CrySirror` 缓存会先改指到 fork）；显式 `CRYSIRROR_SOURCE` 工作树属于调用方，不由工具重置。

`ensure_crysirror_source` 在既有 8 个 QLIE 旧补丁（config/position_semantics/button_dispatch/input_thread/system_cleanup/sound_fallback/collision_placeholder/external_values）与 snapshot/audio 基线补丁之后，按固定顺序追加五个加固阶段（四个域补丁 + 终态同步）。各阶段都跨 5–8 个文件，因此每个阶段分两阶段执行：

1. 阶段一先给**全部目标文件**定态：文件里没有任何本补丁插入的串 → 未打；每个插入串（锚）恰好出现一次 → 已打；介于两者之间 → 漂移。同一补丁内出现「已打 + 未打」混合 → 半套。漂移与半套一律硬失败，报函数名、文件路径与不符的锚串，**不写任何文件**。
2. 阶段二只对未打文件逐个套用替换，写临时文件后 `os.replace` 原子替换；任一文件失败即恢复本次已写文件的跑前字节再抛错。

由此：重复运行全已打则零 diff 早退；marker 在位但补丁体被改会被锚校验拦下（冲突检测，不静默改写）；半套树不会被「补齐剩下的一半」而掩盖。**硬化门**：`ensure_crysirror_source` 用 presentation 的五个目标文件定态，全部已打才跳过被它取代的旧三补丁（`patch_crysirror_qlie_config`、`patch_crysirror_qlie_position_semantics`、`patch_crysirror_qlie_collision_placeholder`）；半套/漂移树在这一步就报错，不会先跳过旧补丁再产出半套引擎。报错后的恢复方式：修正 fork 源码或补丁锚——工具每次构建前会把 `~/.pc2android/crysirror` 重置到 fork 最新提交再重打补丁，对缓存副本的手工修补不会保留；删 marker 无效（定态以锚为准，锚不全照样报漂移）。

应用顺序（文件重叠决定，禁止重排）：

1. `patch_crysirror_qlie_presentation`（marker `CRYSIRROR_QLIE_PRESENTATION_MARKER`，锚 `CRYSIRROR_QLIE_PRESENTATION_ANCHORS`）：bar 自有绘制几何（`bar_fill_geometry`/`publish_bar_part`，子对象遍历跳过）、`?p`/`?p4` 位姿同源（`ObjectPose`，不再回读引擎 Layer）、命中矩形画布空间统一（pointer_pick/UI rect 同源）、全局命中覆盖预算、fail-closed 碰撞发布（取代 `patch_crysirror_qlie_collision_placeholder` 注入的全幅 AABB fail-open 语义）。触碰 render.rs、objects.rs、objects/bar.rs、pointer_pick.rs、adapter.rs。
2. `patch_crysirror_qlie_save_restore`（marker `CRYSIRROR_QLIE_SAVE_RESTORE_MARKER`，锚 `CRYSIRROR_QLIE_SAVE_RESTORE_ANCHORS`）：恢复矩阵（`restore_phase_table`/`restore_matrix_entry`，未知 kind 具名失败）、读档事务化（失败回滚 + `append_log`）、LoadCover 顶端 z 权威、缩略图可见根（Game+System）、creation_seq 身份序、motion 时间线/theora/嵌入媒体时钟/命中面恢复、相机 anchor 重挂、generator 绑对象层。触碰 save_state.rs、save_metadata.rs、capture.rs、visual.rs、animated_transition.rs、render.rs、adapter.rs。
3. `patch_crysirror_qlie_pacing`（marker `CRYSIRROR_QLIE_PACING_MARKER`，锚 `CRYSIRROR_QLIE_PACING_ANCHORS`）：save/load 编解码与 JSON 移出帧线程（`encode_capture`/`parse_save_body`/`encode_system_data`/`CheckpointSource` 池化）、dirty 帧门（`sample_frame_inputs`/`should_rebuild`，输入不变跳过重建）、`qlie-save-blocking`/`qlie-save-pool` pacing 插桩与 `SAVE_BLOCKING_BUDGET_MS`、system_data/sdat/teardown 预取、System 读档 halt 复位。触碰 save_state.rs、save_metadata.rs、render.rs、sdat.rs、system_data.rs、machine.rs、machine/checkpoint.rs、adapter.rs。
4. `patch_crysirror_qlie_determinism`（marker `CRYSIRROR_QLIE_DETERMINISM_MARKER`，锚 `CRYSIRROR_QLIE_DETERMINISM_ANCHORS`）：`RandomTable` 双随机环（帧抖动/时间驱动延迟游标分离）与可往返 state（`SavedRandom` 入档、旧档确定性默认）、`restore_clock` 时钟对齐。触碰 animation_clock.rs、adapter.rs、save_state.rs。
5. `patch_crysirror_qlie_final_sync`（marker `CRYSIRROR_QLIE_FINAL_SYNC_MARKER`，锚 `CRYSIRROR_QLIE_FINAL_SYNC_ANCHORS`）：回放 W5 快照之后 F 修复波的后继增量（帧指纹时钟、fail_load 处置、system_data 哈希门控、pacing 预算日志、02.2 行为锚等），覆盖 8 个提交白名单文件（adapter.rs、adapter/{animation_clock,render,save_metadata,save_state,system_data,visual}.rs、machine.rs）。等价锚：`TestEquivalence.test_clean_upstream_patch_matches_tree` 以 `CRYSIRROR_CLONE` 指向的验收检出做 `git archive HEAD`，执行全链后要求白名单文件与验收树逐字节一致且二次应用零 diff（未设 env 时显式 Skip）；音频/桌面等范围外前序工作不参与等价。

失败日志关键字：`patch_crysirror_qlie_<名字> patch body drifted: <文件> missing [<锚>]`（已打但被改）、`… half-applied: patched […] but unpatched […]`（半套）、`… CrySirror source patch does not match <文件>: anchor '<锚首行>'`（未打但缺上游锚，已回滚）。

锚测试：`python3 -m unittest tests.test_pc2android_qlie_patch_backport -v`（TestApply 全应用；TestIdempotent 二次应用零 diff 与整文件漂移；TestDrift marker+补丁体漂移、插入行缺失；TestHalfApplied 半套硬失败、缺锚具名、写后失败回滚；TestAnchors 锚表在干净树缺席/打完恰好一次；TestEnsure 硬化门跳过旧三补丁、干净树照打、五阶段调用顺序；TestEquivalence 干净上游全链等价（需 `CRYSIRROR_CLONE`，否则 Skip）；TestDocs 本清单）。

## 模拟器验收（CrySirror 原生后端）

APK 构建通过不等于可玩；真机之外可在 Apple Silicon 模拟器完成基础验收。以下均为实测结论。

1. **启动**：`-gpu host` 且保留 Vulkan：

   ```bash
   ~/Library/Android/sdk/emulator/emulator -avd <AVD> \
     -no-window -no-audio -no-boot-anim -no-snapshot -gpu host
   ```

   启动日志出现 `vulkan_mode_selected:host` 与 `Selecting Vulkan device: Apple M3...` 才说明走了 Metal/MoltenVK。`-gpu auto` 会落到 lavapipe 软件渲染，`swiftshader` 也是软渲染，都不能代表真机表现；`-gpu host -feature -Vulkan` 走 GLES，CrySirror 会在 `max_compute_workgroups_per_dimension ... allowed 0` 处初始化失败，只适合纯 GLES 应用。
2. **存储**：GB 级 APK 安装前确认 `/data` 至少约 3G 可用。不足会 `INSTALL_FAILED_INSUFFICIENT_STORAGE`；用 `emulator -wipe-data` 重置后重装。
3. **ADB 输入**：`input tap/swipe` 使用横屏显示坐标（与 `screencap` 像素一致），不是自然方向坐标；越界事件会被 InputDispatcher 丢弃（logcat `Dropping event ... pointers=[...]`），表现为点了没反应。可先 `adb logcat -c`、注入、再看是否出现 dropping 判断命中。按钮命中区小，先截图用 Pillow 裁剪放大测中心像素。标题 START 用 `adb shell input keyevent 66`（Enter）更稳。首次进入全屏的系统提示点右上 X 关闭。
4. **标准验收链路**（对应 `skills/pc2android/README.md` 四面硬门，截图留档并人工目视审图，不入库）：
   - `adb install -r <apk>` 并校验 `adb shell pm path <pkg>` 对应 `base.apk` 的 SHA-256 与待交付 APK 完全一致；`adb shell pm clear <pkg>`；`adb shell am start -n <pkg>/org.crysirror.player.MainActivity`。
   - **标题与渲染视觉面**：截标题并目视审图；进入游戏推进至跨过至少一次背景/场景切换、且同时出现「背景 + 立绘/表情叠加 + 中文对白」的画面，目视审图确认背景铺满无残留动画漂移/黑边裁切、立绘部件与 UI 叠加无暗边/亮边接缝、中文字形完整无豆腐/乱码。
   - **菜单与模态浮层闭环面**：打开游戏内 SAVE 浮层 → 点空槽存档，核验当帧即刷新缩略图/时间戳且不误弹覆盖确认 → 再点该已占用槽触发嵌套覆盖确认弹窗，走完弹窗关闭（确认或取消）后点浮层空白区域核验不穿透推进底层剧情 → 点浮层返回键核验洁净退回原对白且画面无残留；另覆盖 CONFIG 切页与退出、读档恢复以及其余可达控制/菜单项。
   - **稳定性**：`adb logcat -d -b crash` 为空，main/system 无 `FATAL EXCEPTION` / `ANR in`；`dumpsys activity activities` 的 topResumedActivity 仍为宿主 Activity。
   - **设备收尾**：独立自启模拟器用 `adb emu kill` 结束；共享模拟器用 `adb shell am force-stop <pkg> && adb shell input keyevent 3` 退回桌面让出，不强杀共享实例。

   参考 `docs/device-demo.sh`。

## 引擎支持分层（Tier 1 / Tier 2 / Tier 3 / L0）

运行 `python3 <skill-dir>/scripts/pc2android.py --list-engines`（或 `--list-engines --json`）即可查询权威分档目录（与 `studio_inspect.support_tier` 同源，完整清单见 `skills/pc2android/README.md`）：

- **Tier 1（生产主力，14 台）**：CrySirror 主力 8 台（`aoi`/`pasture`/`srpgstudio`/`artemis`/`bishop`/`willplus`/`qlie`/`krkr`）、`rmmv`/`rmmz`、`rgss1`/`rgss2`/`rgss3`、`godot`（Godot 3/4 GDScript & C#）；统一接入素材推导/双 TSV 门禁与本地化。
- **Tier 2（条件支持，5 台）**：T3 文本引擎 `reallive`/`malie`/`siglus`（标准 `extract_units` + `hymt3` + 运行时覆盖包挂载，合成夹具闭环）与纯 JS/HTML 的 `electron`/`nwjs`（强制 `generic` 预检，含原生 `.node`/FFI 插件时具名阻断）。
- **Tier 3（实验性 L1 透传，22 台）**：其余 CrySirror 签名识别引擎（`avg32`/`bgi`/`softpal`/`nscripter`/`catsystem2` 等），仅签名透传、无门禁与本地化闭环，绝不标示为 Tier 1。
- **L0（显式不支持边界，10 项）**：`webview_native_addon`（含 `.node`/FFI/非框架动态库的 Electron/NW.js）、`gdextension`（Godot `.gdextension`/`.gdnlib`）、`unity`/`unreal`/`renpy`/`tyrano`/`cocos2d`/`naughty_dog`/`windows`/`unknown`。

## Godot 恢复导出后端

命令不变，不加参数：

```bash
python3 <skill-dir>/scripts/pc2android.py /path/to/game
```

自动识别 Godot 4、Godot 3（GLES2/GLES3、`PoolStringArray`、`.import/`、`--no-window`）、Godot 3/4 C#（`.csproj`，前置校验 Mono/.NET 工具链）以及源码工程目录、内嵌 exe、独立 PCK 与补丁包；含 GDExtension/GDNative（`.gdextension`/`.gdnlib`）的工程按 L0 明确拒绝。流程使用 gore 定位/解密 PCK、GDRE Tools 恢复工程、匹配版本 Godot 编辑器与 Android templates 导出，生成 `<name>-Godot.apk`。自动应用 Android 纹理压缩、`user://` 存档、桌面补丁扫描与通用 Android 触屏输入 Autoload 模板，支持 `godot_localization.py`（`.po`/`.csv`/`.tscn`/`.tres`/`.gd`/`.cs` 抽取、`pc2a_l10n.po` + `TranslationServer` 注册与中文字体回退）及 `hymt3`/Studio 本地化，并校验恢复 0 失败、导出、签名、对齐、native libs 与 assets。GDRE 的有损转换会写入报告，不承诺位级无损。

## RGSS1 / RGSS2 / RGSS3（RPG Maker XP / VX / VX Ace）后端

自动识别 `Game.rgssad`（RGSS1）、`Game.rgss2a`（RGSS2）、`Game.rgss3a`（RGSS3）与散装 `Data/`+`Graphics/` 工程，经 `mkxp-z-android` 打包为单个 APK；全三代统一支持 `--cheat`、`hymt3`/对照表本地化（含中文字体注入）、阶段断点续跑（`.pc2android-state.json`）与统一 TSV 门禁。

## WebView 预检与原生插件阻断（NW.js / Electron / RMMV / RMMZ）

- 预检模式严格分流：`rmmv`/`rmmz` 走 `rpgm` 预检，`nwjs`/`electron` 强制走 `generic` 预检（NW.js 不会误落入 `run_rpgm_preflight`）。
- Electron 通用暂存同时支持标准单 `resources/app.asar` 与多 `Data/resources/{base,app}.asar`（并自动跳过桌面壳 `Data/` 运行时目录），不再绑定单一游戏布局。
- `webview_preflight` 在 `studio_inspect`、`--dry-run`、构建前与 `preflight_apk` 全链路只读扫描 `.node`、`ffi-napi`/`greenworks`/`steamworks` 与非框架动态库（含 `.asar` 内嵌二进制），检出即抛 `WebViewNativeAddonError` 具名阻断且不构建 APK。

## 本地翻译（对照表与本地模型）

`--localization-source auto|none|workbook|hymt3`，默认 `auto`：识别到对照表即用现成译文，否则不翻译；显式 `workbook` 而找不到对照表会按名报错；`none` 关闭翻译；`hymt3` 启用本地模型翻译。`--target-language` 当前仅接受 `zh-Hans`，旗标与配置文件值都按名校验。

**对照表来源、位置与格式。** 打包器在游戏树内递归发现对照表（`.xlsx`）：跳过隐藏目录与 `skills/`、`openspec/`、`.git`、`.android-port-work`；文件名需含 `文本对照`、`对照`、`translation`、`translate`、`汉化`、`中文`、`chs`、`cht` 之一；根目录候选直接采用，子目录候选首行必须是源/目标表头（`原文`/`译文` 等）才被采纳；多张候选取非空译文最多者，并列取目录较浅者；译文列全空的表（导出模板的形态）不作候选。空白译文单元格表示"尚未翻译"，按原文保留，不会把游戏文本抹空。可选的 `术语原文`/`术语译文` 两列（或 `term source`/`term target`）会作为显式术语注入本地模型翻译，并计入翻译缓存身份（改术语即换缓存）。

**标准表（表驱动）。** 可抽取引擎（RPG Maker MV/MZ、QLIE、WillPlus/AdvHD、KiriKiri）构建时生成统一标准表（TSV：`key  source  target  context  terms`）。键为定位符+序号（`rpgm:<数据文件>#<序号>`、`qlie:<剧本>#<行号>`、`willplus:<ARC>#<剧本>#<序号>`、`krkr:<剧本>#<行号>`），同一原文的多行可有独立译文；回写按 key 定位并逐条校验原文，漂移即拒绝该条并记修复。XLSX 对照表按原文填 target，标准表按 key 覆盖填；显式 `hymt3` 全量重译并覆盖。游戏树内已填的 TSV 会被自动发现并按已译条数排序（空白模板不参与候选）；`--export-table PATH` 导出空 target 模板（目标不得位于游戏目录内）。构建结束会把已译标准表写到 `<输出目录>/<name>.table.tsv`，用于追踪；若上游自动化把它放回游戏树，下一次运行会按 key 覆盖回填（流程无人工步骤）。

**术语与零启动。** 无对照表/标准表时术语统一走 hybrid 自举：说话人标签层（仅 `【…】` 逐条交模型译出并原样保留，无硬编码词表或称谓映射）始终运行，叠加源语言无关纯本地特异性候选与分批结构化模型清洗（标签与清洗请求均附该词按剧情先后顺序最先出现的至多 3 条只读上下文，带上下文清洗每 10 条分块、schema 限长并按 `source` 去重，无上下文回退每 40 条，清洗出口再过目标语主书写系统正交性护栏）；清洗失败自动回退标签层与显式术语。术语仅作主批提示词软引导（每批只注入相关结构化专名，≤40 条，保持紧凑 `source → target` 不附上下文；结构化提示词采用本地化角色+风格约束，换行规则仅在批次含 `\n` 时按需注入；不做后置强制改写）；单个标签失败回退原标签，整轮自举失败降级为显式术语并继续；翻译缓存身份包含行内容、显式术语、模型、目标语言、枢纽语言、术语管道身份（`glossary=hybrid-v5`）与翻译管线版本（`hy-mt3-single-v4`）。策略评估方法与聚合指标见 `docs/glossary-strategy.md`。

**导出对照表模板。** `--export-workbook PATH` 导出 xlsx 模板：源列取自游戏自身文本、译文列留空，供译者填写。仅适用 RPG Maker MV/MZ，其他引擎按名拒绝；目标路径不得位于游戏目录内（否则空白模板会被发现器选中）；只读取游戏、不构建、不需要工具链。

**QLIE 的本地模型翻译不再要求对照表。** `hymt3` 在 QLIE 上无表时从 `data*.pack` 剧本抽取可译行（跳过 `^` 命令、`@@` 标签与非日文/CJK 字符的行，`^select` 行取选项列表），有表时仍按 `auto`/`workbook` 路线使用现成译文。RPG Maker 同样从游戏数据抽取。翻译核心与引擎无关：引擎相关部分只有「原始数据 ↔ 标准文本行」的适配器。RPG Maker 的译文写回数据文件后按译文注入思源黑体（Noto Sans SC）字库保证字形；QLIE 译文写入覆盖数据包，引擎无翻译钩子。

**WillPlus/AdvHD 同样支持无表翻译。** 打包器读取 Pulltop 布局 ARC 内的 WS2 V3 剧本（ror-2 解码），抽取消息（0x14）、人名（0x15）与选项（0x0F）文本，保留 `%LC`/`%LF`/`%LR` 与尾随 `%` 控制码语义。译文回写按 VNTextPatch（MIT）兼容的 SJIS 隧道编码：CP932 不可表示的字符写成低字节小于 0x40 的双字节码，映射表写入游戏根目录的 `sjis_ext.bin`；字符串长度变化后所有跳转地址按差值重映射，ARC 以 Pulltop 表格式原子重建。CrySirror 的 WillPlus 运行时读取同一映射解码，字形使用宿主系统 CJK 字体。源目录必须使用未汉化的原版脚本（隧道编码的源会被具名拒绝）；其他 ARC 布局与 WSC 脚本按名拒绝。

**KiriKiri 同样支持无表翻译。** 打包器读取 XP3 归档内的 KAG `.ks` 剧本，抽取消息行文本与 `name`/`hint` 标签属性（跳过 TJS 代码与注释；一行内被内联标签分隔的多段文本保持原样）。译文按 UTF-8 写回（CrySirror 的文本读取器优先识别 UTF-8/UTF-16 BOM，再回退 Shift-JIS），未修改剧本保留原编码；XP3 以版本 2 表头原位原子重建，未修改条目逐字节保留，不依赖运行时影子挂载。字形使用宿主系统 CJK 字体；`--localization-engine krkr` 仍保留旧的覆盖包路线。

**配置文件。** `~/.pc2android/config.json`（`PC2ANDROID_HOME` 可改位置）：`hymt3` 节接受 `model`、`server`、`cache`、`workers`、`limit`、`model_url`、`target_language`、`localization_source`、`pivot_language`（枢纽语言，实验性两趟翻译）；`toolchain` 节接受 `sdk`、`java_home`、`gradle`。优先级：命令行旗标 > 配置文件 > 自动默认；未知键与类型不符的值被丢弃并打印 `[remediation]` 行。模型下载链 ModelScope → HuggingFace 并逐源校验文件大小；`workers` 未显式指定时以真实样本测速自动调优；`--name` 与 `--application-id` 省略时从游戏目录推导（stderr 打印 `[identity]` 行）。

## 作弊选项（可选）

RPG Maker MV/MZ 走通用标准数据文件；自定义 Electron 引擎（暴露 `window.__GAME_DATA__`）走定制适配。

- `data/Items.json`：`price > 0` 取负；`price == 0` 改为 `-0`；已是负数不变。
- `data/Enemies.json`：`exp != 0` 时在最高位前加 `1`（50→150，5→15，100→1100）；`exp == 0` 不变。
- 只改打包暂存副本，源游戏文件不动；通过临时文件 + 原子替换断开硬链接。数量写入 `report.json` 的 `cheat` 字段。
- 自定义 Electron 引擎：递归修改 `window.__GAME_DATA__` 内所有 `price`（规则同上）；该类引擎通常没有敌人 exp 字段。
- 找不到可改数据时，脚本按 `price / exp / gold / item / shop / enemy / 所持金 / 価格 / 経験値` 等关键字扫描资产，在错误中列出候选文件，并写入报告 `cheat.candidates`。
- 非 RPG Maker 且无 `__GAME_DATA__` 的项目会提示跳过，不影响构建。

## 输入画像与虚拟键盘

WebView 与 CrySirror 打包时均生成 `assets/input-profile.json`（可用 `--input-mode auto|touch|rich|full|none` 显式覆写）：

- `touch`：菜单/ADV/指针优先游戏或已有触屏按钮覆盖的游戏；WebView 不注入控件，CrySirror 默认隐藏虚拟键盘（零按键遮挡画面，仅保留右上角半透明 `KEY` 手柄供长按展开精简快捷键；`--input-mode none` 连手柄一并关闭）。
- `rich`：WebView 存在 MZ3D/指针锁定等连续输入或较多自定义键时注入虚拟键盘；CrySirror 的键控/战棋/3D 引擎（如 SRPG Studio、Bishop、CM3D2）或脚本检出多向键盘绑定时默认显示该游戏实际需要的精简键集（`--input-mode full` 显示全部 12 键）。

若 MZ3D 与 MessageSkip 同时存在，打包会把 MessageSkip 自动键从 A 改为 M，避免 A 被 MZ3D 的移动映射占用（写入 `remediation`）。

虚拟键盘按住=keydown、松开=keyup，支持多指；事件同时带 `key`/`code`/`keyCode`/`which`，兼容 MZ Input 与 BackLog 的 `code` 监听；顶部可隐藏、可调透明度，切后台自动释放按键。按键簇使用显式网格宽高，避免 Android WebView 按下后收缩或重排。预检报告含 `inputProfile`（class/evidence/entropy/recommended_keys）。

## 成功契约：先穷尽自动修复，再判失败

退出码 0 只代表“全部通过”，但工具不会把能自动解决的问题丢给用户。判失败之前，它会按下面的顺序把能补的条件全部补齐：

1. **缺工具链**：自动下载安装 JDK 17、Android platform 36、build-tools 36.0.0、Gradle 8.14.5、Chrome for Testing；下载失败重试 3 次，支持带凭据代理；安装后逐项校验版本。
2. **缺 Python 依赖**：自动创建 `~/.pc2android/venv` 并重入执行。
3. **预检 404**：在源目录按同路径、加密变体、同名文件、备用根目录（含 Electron asar 解包树）搜索；找到就补进包。
4. **修复后**：自动重建 APK、重新签名/对齐/CRC、重新预检，最多两轮。
5. **网络/服务瞬断**：重试；已安装组件复用，不重复下载。
6. **仍失败**：非零退出，保留 `report.json`、日志与旧 APK；不输出半成品，不把“带条件的成功”当成功。

工具会把上述动作写入 `report.json` 的 `remediation` 字段，并在终端打印 `Remediation (N)` 清单，让“已经尽力”可审计。

最终门槛（全部满足才 exit 0）：

- APK 构建、`apksigner`、`zipalign`、全包 CRC 通过
- WebView 路径：预检到达标题/地图；图片就绪；无图片错误、WebGL 错误、JS 异常；字体就绪
- CrySirror 路径：原生库与游戏资源已打包；不适用 Chromium 预检
- Godot 路径：恢复报告 0 失败，导出/签名/对齐/native libs/assets 校验通过；有损转换已记录
- 所有已打包资源请求都被服务；已打包却 404 即失败
- 存档写入 → 读回 → 删除往返成功
- Electron 模式启动完成、舞台缩放正确、localStorage 往返成功

唯一不判失败：请求的文件在源游戏目录中本来就不存在（游戏自身的可选探测）。这不是放过打包缺陷——它本来就不在包里；若它其实在源目录其他位置，工具会自动补进包并重建。

## 自动安装

缺失项安装到 `~/.pc2android/`（`PC2ANDROID_HOME` 可覆盖），并逐项校验：

- JDK 17（Temurin）
- Android platform 36、build-tools 36.0.0（官方 SHA-1 校验）
- Gradle 8.14.5
- Chrome for Testing 133.0.6943.141
- Python 依赖（Pillow、websocket-client，`~/.pc2android/venv`）
- CrySirror 源码（`~/.pc2android/crysirror`，浅克隆）
- Rust 1.95（`rustup toolchain install 1.95.0`）、cargo-ndk
- Android NDK（读取 Google 仓库 XML，下载并校验 SHA-1）
- Gradle 9.1（CrySirror Android 工程）
- gore 0.5.0、GDRE Tools 2.7.4、匹配版本的 Godot 编辑器与 Android export templates（Godot 后端）

下载走系统 `curl`，自动使用 `HTTPS_PROXY`/`HTTP_PROXY`（含带凭据代理）。安装幂等，可重复运行。CrySirror 源码走 `git clone --depth 1`。

## 故障处理

- **下载失败**：检查 `HTTPS_PROXY`/`HTTP_PROXY` 与 curl；重跑即可，已下载组件会复用。
- **SDK/Gradle 安装失败**：删除 `~/.pc2android/` 对应子目录后重跑；脚本会重新下载并校验。
- **预检失败**：报告的 `suggestions` 会列出错误信息中提到的、实际存在的已打包文件，便于定位。
- **预检失败**：
  - `failures` 含 `Missing asset available in source`：脚本应已自动修复；若仍失败，检查源目录是否有同名文件/权限。
  - `Packaged asset not served`：打包或服务缺陷，保留 `report.json` 与 APK，按 bug 处理。
  - 图片/WebGL/字体错误：不要绕过；检查对应资源与插件兼容性。
- **不支持的 Windows 原生引擎**：先看是否属于 CrySirror 支持列表；不支持时改用 Winlator，不要强行打包。
- **Godot 恢复失败**：保留 GDRE 报告；C#、GDExtension、缺失脚本或资源转换失败时不要用旧包冒充成功。
- **Electron / NW.js 含原生插件**：`webview_preflight` 检出 `.node` / `ffi-napi` / `greenworks` / 非框架动态库后会按 L0 具名阻断，此类包无法在 Android WebView 运行，不要强行跳过预检。
- **Electron 壳不同**：已通用适配标准单 `app.asar` 与多 `Data/resources/{base,app}.asar`；非常规加密或自定义主进程协议仍需检查入口脚本。

## 高级用法

需要控制应用名、包名、输出目录或跳过预检时：

```bash
python3 <skill-dir>/scripts/pc2android.py \
  --source <project-path> \
  --name "<app name>" \
  --application-id com.example.game \
  --out <output-dir> \
  --preflight
```

`--name` 与 `--application-id` 均可省略：缺省时从游戏目录推导并在 stderr 打印 `[identity]` 行。

- `--engine auto|rmmz|rmmv|rgss1|rgss2|rgss3|nwjs|electron|crysirror|godot`
- `--list-engines`（可配 `--json`）：打印权威引擎支持分层目录（Tier 1/2/3 与 L0）后退出
- `--dry-run`：只检测与暂存
- 省略 `--preflight`：只构建并校验
- `--browser <path>`：指定 Chromium
- `--cheat`：启用上述 RPG Maker 作弊
- `--keep-work`：保留生成的 Android 工程
- `--fresh`：忽略阶段断点，强制重建
- `--localization-source auto|none|workbook|hymt3`：翻译路线，默认 `auto`，见「本地翻译」
- `--target-language zh-Hans`：本地模型翻译目标语言
- `--export-workbook PATH`：导出 RPG Maker 对照表模板后退出（不构建）
- `--export-table PATH`：导出标准表模板（TSV，空译文，可抽取引擎）后退出（不构建）

**阶段断点。** 真实构建在输出目录记录 `.pc2android-state.json`：同一游戏（文件树未变）与选项再次运行时跳过已完成的暂存/翻译/构建阶段，失败后从第一处缺失继续；`verify` 每次必跑。`--fresh` 丢弃记录；未用 `--keep-work` 时成功后会清理工作目录与记录。判定细节见 `docs/build-checkpoints.md`。

## 合规

只打包你拥有或已获授权的游戏；不要把游戏资源、APK、存档提交到开源仓库。RPG Maker 是 Gotcha Gotcha Games 的商标，Android 是 Google LLC 的商标。

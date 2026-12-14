# Design: 06-artemis-m1

## M1 精确清零清单

1. **音频淡入淡出 + `ui.asb` 路由与按键映射闭环（`06.1`）**：
   - 将 `host_map.rs` 中的 `sfadein`/`sfadeout`/`sefadein`/`sefadeout` 从 `Route::Open` 接通到 `vm.rs` 音频淡入淡出包络（同步 `SATD-artemis-audio-record`/`audio-volume-units` 的 per-mille 增益与毫秒时间曲线）；
   - 核对零售 `ui.asb` / `adv.lua` 的 `load`/`qsave`/`qload`/`blog`/`go_title` 入口（为何此前报告缺标签：查明 UI 脚本文件映射与实际加载文件，补齐 `open_ui`/`call_ui` 跳转路由），并补齐 Android 触控键位与 `keyconfig.lua` 对回溯/自动/跳过/存读档的输入映射。
2. **游玩可达 `Route::Open` tags 清零（`06.2`）**：
   - 逐项接通 `host_map.rs` 中游玩可达的 `Route::Open` 标签：`avoid`/`unison` 输入等待、`slider`/`uidel`/`backloglayer` UI 控件、`fontdefault`/`/font`/`link`/`/link`/`linkreset`/`linkenable`/`linkdisable` 文本样式与超链、`loop`/`macroadd`/`macrodel` 脚本控制、`tag`/`getScriptBlock`/`random`/`convertEncoding`，同步清理对应 `SATD.md` 条目与 `docs/native-api/artemis.md`。
3. **原生存档与 Pluto/Lua5.1 持久化（`06.3`，`◉ 共享层报批`）**：
   - 关闭 `SATD-artemis-native-save`、`SATD-artemis-pluto`、`SATD-artemis-lua-pluto`、`SATD-artemis-adapter-snapshot` 及依赖的共享 Lua5.1 项（`SATD-artemis-shared-lua51-escape-gap`/`lua-or-assignment`）。
   - **法定停点**：凡涉及修改 `crates/crysirror-lua/` 或共享持久化能力的改动，先停在 `◉ 共享层报批` 呈报具体改动范围与全仓影响，获批后方可实施。
4. **屏幕转场、动画时间轴与视频（`06.4`，`◉ 共享层报批`）**：
   - 关闭 `SATD-artemis-screen-transition`（alpha/规则图转场）、`SATD-artemis-animation-timeline`（逐帧发布）与 `SATD-artemis-video`（`.mp4` 视频播放）。
   - **法定停点**：凡涉及新增共享转场/视频能力，先停在 `◉ 共享层报批`，获批后再动共享 crate。

## M2 结转清册

- 24 项安全与跨平台政策拒绝的 `Route::Unsupported`（`httpget`/`httppost`/`purchase`/`trophy`/`callShellExecute`/`openbrowser`/`writeClipboard`/`vibrate`/`initNis`/`callOeAPI` 等，实证属策略拒绝而非缺失）。
- 调试/开发期诊断 Open tag（`debug`/`debugprint`/`debugreload`/`dumpMemoryStatus`/`restoreFontCache`/`loadPngComments`/`callnative`/`ime`）及剩余内部实现细目（`SATD-artemis-native-denominator` 静态未达 luabind、`window-caption`/`capture-consumer`/`deferred-volume-mount`）。

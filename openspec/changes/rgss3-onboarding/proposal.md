# Proposal: rgss3-onboarding

## Why

RPG Maker VX Ace（RGSS3）游戏当前没有任何接入路径：pc2android 的 RPG Maker 支持只覆盖
MV/MZ 的 WebView 路线（探测仅认 `js/rpg_core.js` 与 `js/rmmz_core.js`），CrySirror 没有
RGSS 适配器。附件游戏（聖女セレス-白濁の国と渇きの大地-，`Game.ini` 声明
`Library=System\RGSS301.dll`，资源与脚本在 340 MB 的 `Game.rgss3a` 内，Audio/Fonts/
PublicData.rvdata2 在档案外的物理目录）证明该引擎存在真实需求。

桌面 spike（2026-12-07）已证明开源运行时 mkxp-z（GPL-2.0）能完整运行该游戏逻辑：
`Game.rgss3a` 解析出 1823 个条目、149 个 Ruby 脚本（含 LNX11 战斗插件系统）加载执行、
主循环渲染调用发生、进程稳定无崩溃。spike 同时定位 5 类兼容缺陷：Game.ini 编码、
vendored libiconv 不支持 `utf-8-mac` 的 NFD 路径归一化崩溃、游戏脚本的 kernel32
IniFile Win32API 调用、档案外资源的 PhysFS 可见性、缺失的 `VL-Gothic-Regular.ttf`。
同日用户裁决路线 A：fork mkxp-z 移植 Android，GPL-2.0 以独立进程形态隔离。

## What changes

五个域按依赖推进：01-engine-fork（mkxp-z fork 与本地修复整理，桌面逻辑基线）→
02-android-backend（SDL2 Surface/EGL 后端、Ruby 3.1 交叉编译、独立进程桥）→
03-pack-integration（pc2android rgss3 探测、暂存与 APK 组装）→ 04-localization
（rvdata2 事件/数据库文本标准表抽取与回写、字体替换）→ 05-device-acceptance
（真机全量验收、屏幕按键映射、音频与文档）。

## 裁决记录（S1，2026-12-07）

- 裁剪面：全量交付（可玩最小集 + 翻译 + 音频 + 屏幕按键映射）。
- 规模波次：直达 Android（桌面基线只作冒烟证据，不设桌面交付）。
- 引擎边界：独立进程（GPL-2.0 只覆盖引擎模块；宿主与 pc2and 不链接引擎代码）。
- 编排仓：game-pc2and；引擎域跨仓提交到 mkxp-z fork（SpellingDragon/mkxp-z）。
- 症状锚（用户原话："接下来接入RPGMVX引擎"）：直译测试 = 安装 APK → 启动 → 标题 →
  新游戏 → 地图对话 → 存档 → 读档恢复 → 继续推进（真机）。

## Out of scope

- MV/MZ WebView 路线与现有 VN 引擎适配器的改动。
- JoiPlay 等外部运行器依赖；RGSS1/RGSS2 的验收（mkxp-z 天然支持但不在本轮）。
- 修改游戏原目录：翻译只写产物（重打包 `Game.rgss3a` 或覆盖包），原目录零改写。

## S2 修订（2026-12-07 晚，用户裁决）

调研 JoiPlay 生态发现开源基础 `BookerRues9/mkxp-z-android-reworked`（基于 mkxp-z、GPL-3.0、
NDK 构建链已解决全部依赖交叉编译含 mkxp-z patched Ruby 3.1.7、全 ABI、OneShot 真机全流程
通过、内建触摸控制与游戏列表）。原"自研 Android 后端 + 独立进程"方案被本修订取代：

- 引擎边界：复用 GPL-3.0 单进程全栈（Java UI + native）；整个 Android 应用层为 GPL，
  pc2android 打包器（Python）仅装配产物、不链接引擎代码；源码入口随 APK。
- 应用形态：单游戏预置包（游戏资源入 APK、启动直入标题、隐藏通用列表 UX）。
- 桌面修复：全部重放到 fork（含 macOS 专属的 iconv/nib 修复，保持桌面可维护）。
- 里程碑：M2 由"自研 Ruby 交叉编译 + SDL2 后端"改为"fork 改造 + 打包集成"。

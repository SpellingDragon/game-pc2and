# Design: rgss3-onboarding

符号见 SKILL §〇。本文 ≡ 静态决策（D 表）；驱动方式与当场账在 ORCHESTRATION.md。

## D1 路线裁决

| 域 | 引擎 | 路线 | 仓 | 模式 |
|---|---|---|---|---|
| 全部 | RPG Maker VX Ace（RGSS3；`RGSS301.dll`；`Game.rgss3a`；Marshal rvdata2） | fork `BookerRues9/mkxp-z-android-reworked`（GPL-3.0 全栈）+ 单游戏预置包 | reworked fork（SpellingDragon/mkxp-z-android-reworked）+ game-pc2and | integrated（ADR 0102；GPL 全栈，源码入口随包） |

S2 修订（2026-12-07 晚）：基础由"mkxp-z 自研 Android 后端"改为 fork reworked
（NDK Makefile 全依赖交叉编译、patched Ruby 3.1.7、全 ABI、OneShot 真机全流程、内建
触摸控制）。应用层与引擎同属 GPL-3.0，pc2android 仅装配、不链接引擎代码；桌面修复
全部重放到 fork（iconv/nib 为 macOS/iOS 构建所需，Android 另需 preload/字体/资源策略）。

## D2 域表（边界 ∋ 触碰集 T）

| 域 | T | 依赖 | 被依赖方 | 接口面 | 禁止 |
|---|---|---|---|---|---|
| 01-engine-fork | reworked fork 仓（SpellingDragon/mkxp-z-android-reworked）：全部修复重放（iconv/nib 桌面兼容、`rgss3_compat.rb` 预加载：kernel32 IniFile stubs、Audio/Fonts 挂载、`load_data/save_data` 物理回退、字体占位）、桌面冒烟脚本；fork 基线 pin | 无 | 02 | 引擎 CLI/config 契约（gameRoot、rgssVersion、preloadScript）；fork pin 提交 | 改上游行为超出修复面；引入非 GPL 兼容代码 |
| 02-android-app | reworked fork 仓：单游戏预置模式（资源入 APK assets/私有目录、启动直入标题、隐藏通用列表/文件管理 UX）、触摸控制键位适配、音频与存档路径（savedata 到用户目录）、字体占位与中文注入点 | 01-engine-fork | 03、05 | 预置模式契约（`game.preset` 启动配置：gameRoot、隐藏列表、默认存档根）；触摸键位表 | 在引擎之外实现 RGSS 语义；保留对用户可见的通用列表入口 |
| 03-pack-integration | game-pc2and：`skills/pc2android/scripts/pc2android.py`（`rgss3` 探测：`Game.ini` Library=RGSS30x ∧ `Game.rgss3a`；暂存含档案外 Audio/Fonts/ini；字体占位校验；APK 组装含 per-ABI 引擎、宿主模板、`assets/licenses` GPL 声明与源码入口）、`tests/test_engine_onboarding.py`、`skills/pc2android/{SKILL.md,CHANGELOG.md,README.md}`、`README.md`、`README.zh-CN.md`、`.github/workflows/ci.yml` | 02-android-app | 04、05 | `--engine rgss3`；inspect 载荷 additive 字段（engine/options.rgss3）；APK 布局 | 改 01/02 引擎实现；MV/MZ 路线改动 |
| 04-localization | game-pc2and：rvdata2 抽取/回写模块（Map*/CommonEvents/数据库/System 文本，Marshal 4.8 与 RGSS UTF-8 标记）、标准表键 `rpgvx:<file>#<index>`、字体替换（思源黑体）、rgss3a 重打包或覆盖包；测试 | 03-pack-integration | 05 | 标准表 TSV（key/source/target/context/terms）；`--localization-source` 复用 | 改写游戏原目录；篡改非文本单元 |
| 05-device-acceptance | game-pc2and：真机验收记录与 `skills/pc2android/README.md` 契约、屏幕按键映射打磨、音频验收、验收 manifest | 02-android-app、03-pack-integration、04-localization | — | 验收 manifest（source/artifact/installed SHA-256） | 桌面替代真机；未绑定 sha 的证据 |

## D3 波次表（直达 Android；解锁=依赖入 main）

| 波次 | 内容 | 解锁条件 |
|---|---|---|
| W0 | 01 fork 与补丁整理（桌面逻辑基线冒烟：脚本加载到主循环）∥ 03 探测骨架 | spike 证据归档 |
| W1 | 02 麻雀：fork reworked 装上设备 + 预置游戏启动直入标题（最短垂直切片，先红转绿） | 01 接口面冻结 |
| W2 | 02 完整后端（输入/音频/存档路径/字体）∥ 03 打包集成（可安装 APK） | W1 麻雀通过 |
| W3 | 04 翻译（标准表抽取/回写 + 字体替换） | 03 APK 管线入 main |
| W4 | 05 真机全量验收（映射/音频/翻译/存档）+ 文档 + GPL 合规 | 02/03/04 入 main |
| W5 | 收尾 F1-F4 | W4 DoD |

## D4 合并规则

- 01/02：mkxp-z fork 分支（GPL 自含），PR 到上游或 fork main；Ω 集成。
- 03/04/05：game-pc2and 提交（skills/pc2android 契约与 README 同步）。
- 跨仓接口以 D2 接口面冻结；相邻行冲突由 Ω 顺序 rebase 消解。

## D5 三级验收

- 一级：⚙top/⚙orch（本文件、tasks、ORCHESTRATION 结构与字面）。
- 域：产品域 `acceptance/closure.tsv`（entry/生产引用/E2E/失败/恢复/派生）。
- 叶：三锚（正/负/消费者）随叶行冻结；真机证据 `⚙runtime-evidence` 绑定 sha。

## 开放问题（S5 前裁定）

- O1 【S2 修订后关闭】音频由 GPL 应用本体（reworked 引擎）直出，不再涉及跨进程 PCM 契约。
- O1' reworked 版本跟踪：fork 基线 pin 到 reworked main 的 2026-12-04 快照；上游更新的人工同步节奏待定。
- O2 ABI：reworked 已产全 ABI（armeabi-v7a/arm64-v8a/x86/x86_64）；单包 universal 或按设备拆分与体积取舍待定；验收机 ABI 以设备实查为准。
- O3 GPL 声明与源码入口的随包形态（`assets/licenses/` 文本 + 源码仓库地址；引擎二进制对应源码 tag）。

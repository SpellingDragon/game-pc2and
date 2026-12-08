# Proposal: 03-pack-integration

## 边界与依赖

- 依赖：02-android-app
- 被依赖方：04（翻译接入）、05（验收）。
- 接口面：`--engine rgss3`；inspect 载荷 additive 字段（engine/options.rgss3）；
  APK 布局（引擎 per-ABI、应用层、`assets/game/**`、`assets/licenses` GPL-3.0 与源码入口）。
- 禁止：改 01/02 引擎与应用实现；MV/MZ 路线改动；游戏原目录改写。

## Why

pc2android 需要识别 RPG Maker VX Ace（`Game.ini` Library=RGSS30x ∧ `Game.rgss3a`），
把档案外资源与游戏目录原样暂存，并装配 reworked 产物为单游戏预置 APK。

## What changes

1. `rgss3` 探测与 inspect 字段（`--engine rgss3`；additive `options.rgss3`）。
2. 暂存策略：`Game.rgss3a`/`Game.ini`/`Audio/`/`Fonts/`/`PublicData.rvdata2` 原样；
   字体占位校验与注入点；安全路径检查。
3. APK 组装：reworked per-ABI 引擎 + 应用层 + `assets/game/**` + `assets/licenses`
   （GPL-3.0 文本与源码入口 `SpellingDragon/mkxp-z-android-reworked` pin 提交）。
4. CI 与文档：工作流矩阵、SKILL/CHANGELOG/README 双语说明与许可清单。

## 症状锚

`<name>-CrySirror.apk` 构建成功并可装、启动直入标题（与 02/05 联动）。

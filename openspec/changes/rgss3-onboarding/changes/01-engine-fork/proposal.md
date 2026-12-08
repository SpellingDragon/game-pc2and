# Proposal: 01-engine-fork

## 边界与依赖

- 依赖：无
- 输入：2026-12-07 桌面 spike 验证（桌面 fork 本地 `/Users/pengweiye/Documents/codes/mkxp-z`
  的构建与修复快照；游戏副本为临时物，已按磁盘整理清除）与 S2 调研（reworked 基线）。
- 被依赖方：02-android-app（消费 fork 基线与预加载集成）。
- 接口面：**双载体** —— Android fork（`SpellingDragon/mkxp-z-android-reworked`）承载
  F3/F4 与 Game.ini cp932 容错，预加载集成点 = `app/src/main/assets/patches/win32api.rb`
  （MainActivity 提取）与 `mkxp.json` 的 `preloadScript`（桌面路径）；桌面 fork
  （`SpellingDragon/mkxp-z`，本地 `/Users/pengweiye/Documents/codes/mkxp-z`）承载
  F1/F2 与 `scripts/preload/rgss3_compat.rb` 冒烟。
- 禁止：改上游行为超出修复面；引入非 GPL 兼容代码；改写游戏原目录。

## Why

reworked 是 mkxp-z 的 Android 移植（GPL-3.0、NDK 全依赖交叉编译、patched Ruby 3.1.7、
全 ABI、OneShot 真机全流程）。独立验证 B1/B2 指出：reworked 无桌面（meson/macOS）树，
F1/F2 需单独桌面 fork 承载；其 Android 预加载走 `assets/patches/win32api.rb`（现有 stub
缺 GetPrivateProfileInt 且 Write 不落盘），若不修则音量 0 静音且不持久。

## What changes

1. **Android fork**（01.1/01.2）：pin reworked main 2026-12-04；Android 构建通过；
   `Game.ini` cp932 容错；**修正 `assets/patches/win32api.rb`**：实现
   GetPrivateProfileInt/WritePrivateProfileString（解析/回写 Game.ini，写入
   `filesDir` 可写副本，失败返回 0），并钉死与 win32_wrap 的加载顺序（stub 不得遮蔽
   Win32API_Impl）。
2. **桌面 fork**（01.3）：mkxp-z 基线重放 F1（系统 iconv）/F2（CLT-only nib），
   `scripts/preload/rgss3_compat.rb`（IniFile/挂载/数据回退/字体占位）与冒烟脚本。

## 症状锚

Android：构建产物可装并直入标题（02/05 联动）。
桌面：冒烟日志 `RGSS version 3` + 脚本执行 + 主循环（spike 已证）。

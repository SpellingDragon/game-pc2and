# Design: 01-engine-fork

符号见 SKILL §〇。静态决策（D 表）。

## D1 双载体基线

| 载体 | 位置 | 承载 | 本地路径 |
|---|---|---|---|
| Android fork | `SpellingDragon/mkxp-z-android-reworked`（pin 2026-12-04） | F3/F4、Game.ini cp932 容错、`assets/patches/win32api.rb` 修正 | `/Users/pengweiye/Documents/codes/mkxp-z-android-reworked` |
| 桌面 fork | `SpellingDragon/mkxp-z` | F1（系统 iconv）/F2（CLT-only nib）、`scripts/preload/rgss3_compat.rb`、冒烟 | `/Users/pengweiye/Documents/codes/mkxp-z` |

## D2 修复清单（载体分流）

| # | 修复 | 载体 | 根因（spike / 独立验证证据） |
|---|---|---|---|
| F1 | iconv 系统库选项 | 桌面 | vendored GNU libiconv 不支持 `utf-8-mac`，NFD 归一化 SIGSEGV |
| F2 | CLT-only nib 兼容 | 桌面 | ibtool 需完整 Xcode；`loadView` 短路 |
| F3 | 预加载兼容层 | 双载体 | Android：`assets/patches/win32api.rb`（MainActivity 提取）；桌面：`mkxp.json preloadScript` |
| F4 | 字体占位 | 双载体 | 缺 `VL-Gothic-Regular.ttf` 时占位校验 |
| F5 | 冒烟脚本 | 桌面 | 无显示依赖判定（RGSS3/脚本/主循环） |
| F6 | Game.ini cp932 容错 | Android | reworked GameAnalyzer.ensureIni 需容错原文编码（探测与引擎读 Title/音量不因非 UTF-8 失败） |

## D3 Android 预加载集成（B2 修正）

| 项 | 决策 |
|---|---|
| 集成点 | `app/src/main/assets/patches/win32api.rb`（现有 stub 缺 IniFile，Write 恒 1 不落盘） |
| IniFile | 在 `win32api.rb` 内实现 GetPrivateProfileInt/WritePrivateProfileString；写 `filesDir/Game.ini` 可写副本，失败返回 0（不静默成功） |
| 加载序 | stub 只补充 Win32API_Impl 缺失项，不遮蔽 `win32_wrap`；`rgss3_compat` 段（挂载/数据回退）在 stub 之后注入 |
| 挂载/回退 | Audio/Fonts 挂载点与 `load_data/save_data` 物理回退沿用桌面语义（gameRoot=`filesDir/game`） |

## D4 风险

- 双载体修复内容需以「修复清单 + pin 提交」文档化，防止漂移。
- 音量持久化（05 V6）依赖 D3 的 IniFile 写入路径，不通过即 05 红。

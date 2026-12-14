# Proposal: 08-integration-and-delivery

## Why

六个引擎域在单一集成树 `CRYSIRROR_SOURCE` 完成 M1 清零后，必须按引擎逐台完成 `--release` 全套测试、独立 PR 分支整理、APK 重建与升级后的**五平面真机交互验收**（含实机音频非静音 + 零引擎侧 `gap` + `runtime-evidence` SHA-256 绑定），逐台达标后才准放行入 `~/Downloads`；待六台与 `09.4` KiriKiri 反馈样本全部达标后再统一更新 `skills/pc2android/CHANGELOG.md` 等对外交付文档并冻结 M2 结转清册。

## 边界与依赖

- **依赖**：`01-delivery-gate#01.3`（五平面真机 harness）、`09-glyph-control-and-l10n-guard#09.2/#09.3/#09.4`（译文控制字符回写闸门、WillPlus/KiriKiri 字形控制字符防御及 KiriKiri 反馈真机复现）以及各台对应引擎域 M1 叶（叶粒度逐台解锁，绝不整波干等）。
- **被依赖**：顶层收尾门 `F1`–`F4`。
- **接口面**：CrySirror `fork-main-integration` 与六支引擎独立 PR 分支、`~/Downloads/*-CrySirror.apk`、`openspec/changes/zero-named-open-m1/acceptance/runtime-evidence.tsv`、`skills/pc2android/CHANGELOG.md`。
- **禁止**：严禁在六台与 `09.4` 全部真机过门前修改 `skills/pc2android/CHANGELOG.md` 宣称交付完成；严禁并发运行两台 APK 打包或两台模拟器验收（遵循磁盘紧张资源纪律与单模拟器让出判据）；严禁将未过五平面门禁的 APK 放入 `~/Downloads`。

# Proposal: 06-webview-preflight-and-e2e-closure

## Why

M6：WebView 预检修复/原生插件阻断、引擎分级治理与全量真机总验收口：修复 NW.js preflight 误落 run_rpgm_preflight 与 stage_electron 单作硬编码；落地原生 Node/二进制插件阻断诊断（webview_preflight）；建立权威引擎支持分层目录（engine_tiers，Tier 1/2/3 与 L0 显式边界）并通过 --list-engines 与 studio_inspect 对外暴露；将 RMMV/RMMZ/Electron 接入统一交付门禁，完成本机 RMMZ/Electron 及全家族真机样本总验闭环、首日症状锚全绿与文档/契约冻结。

## What Changes

- `06.1`：新增独立模块 webview_preflight.py（NW.js/Electron 预检分流、标准单/多 asar 入口解析、.node/FFI/native addon/asar 内二进制阻断扫描）与 engine_tiers.py（Tier 1/2/3 与 L0 权威引擎分层目录）
- `06.2`：pc2android.py 接入 webview_preflight（修 L12728 nwjs 预检分支、解耦 stage_electron 与通用 NW.js 资产拷贝、在 studio_inspect/dry-run/打包前阻断原生插件）与 engine_tiers（--list-engines 与 studio_inspect.support_tier）；render_evidence 与交付门禁纳管 RMMV/RMMZ/Electron
- `06.3`：完成本机 RMMZ（影堕）/Electron（苦甜终末）与全量真机样本统一门禁总验闭环；复验首日直译症状锚 tests/test_engine_maturity_unification.py 全绿且全仓单测零回归；同步冻结 README/SKILL/CHANGELOG/docs 契约与成熟度分档表

## 边界与依赖

- 依赖：05-godot-l10n-and-gate#05.1
- 被依赖方：无
- 接口面：webview_preflight (scan_webview_native_addons/select_webview_preflight_mode/discover_electron_entry); engine_tiers (--list-engines/studio_inspect.support_tier); RMMV/RMMZ/Electron 统一门禁; README/SKILL/CHANGELOG/docs
- 禁止：禁止静默放行含原生 .node/FFI 插件的 WebView 项目；禁止让 nwjs 进入 run_rpgm_preflight；禁止把 L1 透传引擎标为 Tier 1；禁止修改或删弱首日症状锚测试

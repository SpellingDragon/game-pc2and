# Proposal: 01-docs-and-inventory

## Why

M2-01 文档口径与 native_api_inventory：统一五类裁定术语与生成工具：inventory 五引擎 profile、Pasture 宿主替代重标、Artemis 政策白名单固化

## What Changes

- `01.1`：tools/native_api_inventory.py 补 aoi/pasture/srpgstudio/artemis/bishop 五个只读生成 profile（--check 漂移拦截，夹具见证 TITLES 覆盖五引擎与漂移拒收）；不改写引擎 docs 投影（01.2/01.3/02.1/02.2/02.4 均以本叶为前置，据 profile 生成各自 docs 投影并刷新账本状态列）
- `01.2`：Pasture 宿主替代重标：BEHAVIOURS 13 条 Open 行归入宿主替代/预处理替代等终态并建账本，修 README/SATD 悬空 Open 陈述
- `01.3`：Artemis 23 项 Route::Unsupported 政策拒绝固化为白名单（host_map 标注策略类与理由），与文档一一对应
- `01.4`：新增 docs/native-api/open-adjudication.md 统一五类裁定术语口径（含反例）并锚定各引擎账本与术语出处

## 边界与依赖

- 依赖：无
- 被依赖方：无
- 接口面：docs/native-api/* 生成投影与 open-adjudication.md 术语口径；tools/native_api_inventory.py --check
- 禁止：禁止文档与代码状态双写不一致；禁止在门禁脚本硬编码引擎专有名清单

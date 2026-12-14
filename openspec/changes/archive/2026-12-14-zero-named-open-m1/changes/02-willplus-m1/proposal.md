# Proposal: 02-willplus-m1

## Why

`~/Downloads` 中最新的 WillPlus 包 `九人-CrySirror.apk` 对应 `docs/native-api/willplus.md` 仍留有 **8 项 `Partial`**（`lua_Layers:add` 文本样式多参、`0x01` 比较运算符、`0x09` 变量运算符、`0x1B` 系统屏、`0x42` 图层属性、`0x46` 属性组 10/11、`0x56`/`0x5C` 推断天气），且 `crates/crysirror-willplus/` 缺少集成测试目录。由于仅 8 项，本域在 M1 内一次性全部清零。

## 边界与依赖

- **依赖**：`01-delivery-gate#01.2`（W1 启动门；复用单一集成树 `CRYSIRROR_SOURCE` 中 `crates/crysirror-willplus/` 专属目录，计算/编译由 Ω 统一串行调度）。
- **被依赖**：`08-integration-and-delivery`（`08.1` WillPlus 集成重建与五平面真机验收依赖本域 `02.3`）。
- **接口面**：`crates/crysirror-willplus/src/{layers.rs,vm.rs,adapter.rs}`、`crates/crysirror-willplus/tests/`、`docs/native-api/willplus.md`。
- **禁止**：严禁在未经用户 `◉ 共享层报批` 批准前改动任何 CrySirror 共享 crate；子代理严禁自行跑 `cargo` 编译（交由 Ω 统一串行调度）；严禁将游戏资产/文本/个人路径写入源码、测试或文档。

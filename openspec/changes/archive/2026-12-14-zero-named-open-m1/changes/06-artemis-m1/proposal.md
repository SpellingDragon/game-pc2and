# Proposal: 06-artemis-m1

## Why

《七人の孕女》（`crysirror-artemis`）旧版验收仅 11/27 通过（16 `gap`），`crates/crysirror-artemis/SATD.md` 有 33 项未关闭 SATD，`crates/crysirror-artemis/src/host_map.rs` 有 35 项 `Route::Open`：原生存档具名拒绝、`ui.asb` 缺 `load`/`qsave`/`qload`/`blog` 标签致快存快读直接跳转失败、手机虚拟键缺 F1/F3/F4/F7、音频淡入淡出 Open、转场/动画时间轴/视频未实现。本域清零 Artemis 全部 M1 可玩闭环具名 Open，涉及共享层能力项严格走 `◉ 共享层报批`。

## 边界与依赖

- **依赖**：`01-delivery-gate#01.2`（W1 启动门；复用单一集成树 `CRYSIRROR_SOURCE` 中 `crates/crysirror-artemis/` 专属目录，计算/编译由 Ω 统一串行调度；手机虚拟键 F1/F3/F4/F7 由 `01-delivery-gate` 单写 `crysirror_pad.py` 对接）。
- **被依赖**：`08-integration-and-delivery`（`08.5` Artemis 集成重建与五平面真机验收依赖本域 `06.3` 与 `06.4`）。
- **接口面**：`crates/crysirror-artemis/src/{vm.rs,host_map.rs,bindings.rs,save.rs,pluto.rs,adapter.rs}`、`crates/crysirror-artemis/SATD.md`、`docs/native-api/artemis.md`。
- **禁止**：`06.3`（共享 Pluto/Lua5.1 扩展）与 `06.4`（共享转场/视频能力）开工前 MUST 停在 `◉ 共享层报批`，未经用户批准严禁改动共享 crate；子代理严禁自行跑 `cargo` 编译；本域不改写 `game-pc2and` 内 `crysirror_pad.py`。

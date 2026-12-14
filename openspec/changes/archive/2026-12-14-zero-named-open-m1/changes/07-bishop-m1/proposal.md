# Proposal: 07-bishop-m1

## Why

《黒の教室》（`crysirror-bishop`）是五台中未实现债最重的一台：33 项未关闭 SATD、`crates/crysirror-bishop/src/system.rs#L968` 音频整项为 `Pending`（全仓零 `PlayAudio`，整局全静音）、Game 场景遇到首条表外指令即停为 `Blocked`、原生存档 `OutputData`/`InputData` 未实现且游戏内无存档入口、标题设置菜单 `Disabled`、选项家族与 `.layout` 动画未闭环、验收放行 13 `gap`。本域清零 Bishop 全部 M1 可玩闭环具名 Open，并将剩余数百个非游玩路径 Delphi/Win32/冷门 Lua 分母显式结转至 M2。

## 边界与依赖

- **依赖**：`01-delivery-gate#01.2`（W1 启动门；复用单一集成树 `CRYSIRROR_SOURCE` 中 `crates/crysirror-bishop/` 专属目录，计算/编译由 Ω 统一串行调度）。
- **被依赖**：`08-integration-and-delivery`（`08.6` Bishop 集成重建与五平面真机验收依赖本域全部叶）。
- **接口面**：`crates/crysirror-bishop/src/{system.rs,save.rs,vm.rs,title_scene.rs,layout.rs,entry.rs,adapter.rs,units/}`、`crates/crysirror-bishop/tests/`、`crates/crysirror-bishop/SATD.md`、`docs/native-api/bishop.md`。
- **禁止**：严禁未经 `◉ 共享层报批` 改动 CrySirror 共享 crate；子代理严禁自行跑 `cargo` 编译；严禁游戏文本/二进制/存档入仓。

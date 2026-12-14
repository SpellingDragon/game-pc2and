# Proposal: 04-pasture-m1

## Why

《被隔离的人们》（`crysirror-pasture`）虽在旧版四面验收拿到 30/30，但旧路径完全绕开了核心玩法与交互 Open：`crates/crysirror-pasture/src/rules.rs#L166` `examination-flow` 隔离体检流程整条 `Status::Open`，`crates/crysirror-pasture/src/adapter.rs` 画廊/委托行/网络格/技能购买四处界面一操作即报错 Open，`crates/crysirror-pasture/SATD.md` 另有 `dialogue-residual`（193 条条件剧情调度 + 9 种故事命令 + 5 个场景体）与 `save.dat` 无法映射恢复 `GameState`，`crates/crysirror-pasture/src/audio_sites.rs` 还有 10 处运行时动态音频触发点 Open。本域清零 Pasture 全部 M1 游玩闭环具名 Open。

## 边界与依赖

- **依赖**：`01-delivery-gate#01.2`（W1 启动门；复用单一集成树 `CRYSIRROR_SOURCE` 中 `crates/crysirror-pasture/` 专属目录，计算/编译由 Ω 统一串行调度）。
- **被依赖**：`08-integration-and-delivery`（`08.3` Pasture 集成重建与五平面真机验收依赖本域全部叶）。
- **接口面**：`crates/crysirror-pasture/src/{adapter.rs,audio.rs,audio_sites.rs,rules.rs,story.rs,save.rs}`、`crates/crysirror-pasture/tests/`、`crates/crysirror-pasture/SATD.md`、`docs/native-api/pasture.md`。
- **禁止**：严禁未经 `◉ 共享层报批` 改动 CrySirror 共享 crate；子代理严禁自行跑 `cargo` 编译（交由 Ω 统一调度）；严禁把游戏文本/EXE/存档入仓。

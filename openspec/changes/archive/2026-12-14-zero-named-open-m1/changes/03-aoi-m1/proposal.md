# Proposal: 03-aoi-m1

## Why

《Dragon》（`crysirror-aoi`）虽在旧版四面验收拿到 28/30，但 `crates/crysirror-aoi/SATD.md` 与 `docs/native-api/aoi.md` 仍有 9 项未关闭 SATD、43 项 Open syscall 与 20–22 项 Open opcode——玩家实机直接遇到整局无 BGM 背景音乐（`0x40` Open）、3 段过场视频（`dragon.avi`/`dragon2.avi`/`dragon3.avi`）瞬时降级跳过、`0x60..0x77`/`0x80`/`0x81` UI 菜单任务树与 `0x52`/`0x53` 精灵站位/转场未建模、`dragon.sav` 原生存档无导出/导入及 `0x07` 等待单位未标定。本域完成 Aoi 全部 M1 可玩闭环清零。

## 边界与依赖

- **依赖**：`01-delivery-gate#01.2`（W1 启动门；复用单一集成树 `CRYSIRROR_SOURCE` 中 `crates/crysirror-aoi/` 专属目录，计算/编译由 Ω 统一串行调度）。
- **被依赖**：`08-integration-and-delivery`（`08.2` Aoi 集成重建与五平面真机验收依赖本域 `03.2` 与 `03.5`）。
- **接口面**：`crates/crysirror-aoi/src/{adapter.rs,vm.rs,native.rs,save.rs,syscalls.rs,media.rs}`、`crates/crysirror-aoi/tests/`、`crates/crysirror-aoi/SATD.md`、`docs/native-api/aoi.md`。
- **禁止**：`03.5` 涉及共享视频解码能力前 MUST 停在 `◉ 共享层报批`，未经用户批准严禁改动共享 crate；子代理严禁自行跑 `cargo` 编译（交由 Ω 统一串行调度）；严禁将游戏视频/存档/文本样本写入仓库。

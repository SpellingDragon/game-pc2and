# PR 拆分计划（用户裁定 C：完全独立，含性能层对主线重写）

日期：2026-12-03　状态：进行中

## 目标与结构

两个**互不依赖**的上游 PR，均可从 baseline `3d9c82a` 独立构建与评审：

- **PR-1 修复**（分支 `qlie-fix`）：QLIE 三症状正确性修复 + RNG 确定性 + fail-closed + krkr 私有覆盖层修复 + 既有 fstat 时间戳修复。不含性能项。
- **PR-2 性能**（分支 `qlie-perf`，**直接基于 main**）：dirty 帧门、读档解析池化、节奏仪器（pacing 日志/预算）、相机选择缓存、system_data 日志降噪。以 baseline 代码为宿主重新实现。
- 已知代价（用户已接受）：两 PR 对同一函数（update 顶部、读档相位流）有各自重写，后合并者需人工收敛；不追求自动合并。
- 参考物：当前已验证引擎树（`~/.pc2android/crysirror`）保持不动，作为行为基准；两 PR 是打包交付形态。

## 交付工作流（用户 2026-12-03 定）

1. fork 仓库单开两条独立分支，各一个 PR；fork 侧负责合并（冲突在 fork 侧收敛）。
2. 本项目（pc2android 构建）改为**直接使用 fork 仓库的合并版本**作为引擎源（pin commit）。
3. 切换源之前的验收：fork 合并树在提交范围内（crysirror-qlie/**、scene ui.rs/layer.rs、crysirror-krkr/**）与本地已验证树逐字节一致；范围外差异（crysirror-audio、desktop/embedded 前序音频工作）须由 fork 基线承载或在切换时明确处置——否则 APK 行为与已验证构建不一致。
4. 切换后重做 L3 源绑定（manifest source=fork commit 归档）并复跑 L2/L3 关键门。
5. 推送分支/建 PR/合并均属对外可见动作，执行前按明示指令；本文档记录授权范围仅限这两个分支与其 PR。
6. 两分支验收要点：PR-1 的可执行测试组（presentation/save_restore/determinism）全绿且无性能符号残留；PR-2 不含任何修复符号（fail_load/Rollback/restore_phase_table/cover/thumbnail/creation_seq/SavedRandom 等），其新增 dirty/pacing/相机测试全绿。
7. 合并后消费：fork 合并分支克隆到 ~/.pc2android/crysirror（或经 CRYSIRROR_SOURCE），提交范围内与本地终态逐字节比对；差异仅允许范围外（音频/桌面）；之后重建 APK、重做 L3 源绑定与关键门。

## 工作区

- 拆分克隆：`/tmp/pr-split`（`git clone -s`，HEAD=3d9c82a）。**禁止推送**。
- 全量工作树补丁：`/tmp/full-tree.diff`（5201 行，20 文件）。
- krkr 修复源文件：`/tmp/kkr-mine2/`（与 `/tmp/kkr-tree` 一致，已通过 4/4 存储测试 + 基线归因）。
- 分支：`qlie-fix`（已建，首个提交 `6504ba2` = krkr 覆盖层修复）。

## 性能/修复归属（已核实）

| 项 | 归属 | 依据 |
|---|---|---|
| 读档解析池化（spawn_save_parse / SavePhase::Parse） | 性能 | HEAD 读档解析在帧线程内联 |
| 保存捕获卸载（CaptureInputs/encode_capture/CheckpointSource/SharedBankSource/worker_thread_name） | 性能 | HEAD 在 Prepare 阶段内联序列化，池上仅 JPEG/Envelope |
| pacing 日志/`SAVE_BLOCKING_BUDGET_MS` | 性能 | HEAD 无此仪器 |
| dirty 帧门（sample_frame_inputs/should_rebuild/fingerprint/frame_inputs/时钟 digest） | 性能 | HEAD 无跳过路径 |
| 相机选择缓存（CameraSelection） | 性能 | HEAD 每帧 camera_parent 扫描 |
| system_data 日志降噪（written 哈希门控日志） | 性能 | 仪器属新增 |
| 其余（矩阵/事务/回滚/cover/缩略图/序/动效媒体/锚/生成器/RNG/fail-closed/呈现几何/命中/fstat） | 修复 | 见 change 域设计 |

## 不变量

1. `qlie-fix` 独立构建通过，修复测试组绿（presentation / save_restore / determinism + 症状锚；pacing/dirty/相机缓存测试属 PR-2，移除）。
2. `qlie-perf` 独立构建通过（以 baseline 为宿主重写），其性能测试绿，且不包含修复语义。
3. 两分支均不推送；主树与冻结证据不动。
4. 每步落台账；结束产出两份 PR 描述 + 各自 `check_pr_scope` 白名单范围。

## 进度

- [x] 拆分克隆与分支建立；`/tmp/full-tree.diff` 应用；krkr 修复已提交（`6504ba2`）
- [x] PR-1：剔除性能层完成（`15ba98b`，17 文件 +2870/−311；lib 38 测试绿；性能符号零残留、修复符号在位）
- [x] PR-1：提交（`qlie-fix`：`6504ba2` krkr + `15ba98b` QLIE 修复）
- [x] PR-2：在 main 上重写性能层（`d367172`，6 文件 +746/−17；lib 15 测试绿；新增行零修复符号；相机缓存一项因基线无消费者跳过并上报——E3 重挂为修复层专属，缓存移除后无消费者即死代码，符合不夹带原则）
- [x] PR-2：提交（`qlie-perf`：`d367172`）
- [ ] 双 PR 验收 + 描述 + 范围白名单（验收已完成；描述与范围校验进行中）

## 分支终态与 PR 描述

### PR-1 `qlie-fix` → 标题：QLIE save/restore, rendering and determinism fixes (+ KiriKiri private save overlay)

- 提交：`6504ba2` krkr 私有覆盖层修复；`1cf6635` QLIE 修复（15 文件 +…；音频/桌面前序工作按 05 合同剔除）。
- 内容：CONFIG 音量条自有几何/命中同源/fail-closed；恢复矩阵完备；读档事务化（失败回滚 + 处置日志）；LoadCover/缩略图/creation_seq/动效媒体/锚/generator；RNG 双环入档与恢复；krkr 写入映射私有覆盖层 + fstat 时间戳修复。
- 验收：`cargo test -p crysirror-qlie --features runtime --lib` 38/38；krkr 存储组 4/4；基线既有 krkr 红项（`startup_arguments` 对话框用例）已用基线复现归因，非本 PR 引入。
- 范围：`crates/crysirror-qlie/**`、`crates/crysirror-scene/src/layer.rs`、`crates/crysirror-krkr/**`。

### PR-2 `qlie-perf` → 标题：QLIE skip unchanged frames and move save/load work off the frame thread

- 提交：`d367172`（6 文件，仅 `crates/crysirror-qlie/**`）。
- 内容：dirty 帧门（帧指纹覆盖基线全部输入，含 `vm.wait`；时钟 sampling/digest）；读档解析池化（Envelope+body 解码到池，帧线程安装；失败 ResultInt 0）；pacing 仪器（50ms 预算与超限 debug 行）；system_data 日志降噪（哈希门控）。
- 明确不含：任何修复语义（已用"新增行修复符号=0"机检）。
- 相机选择缓存：**跳过**——其唯一生产消费者是修复层的 E3 锚重挂；基线无该逻辑时缓存无消费者即死代码。建议 E3 合并后作为后续小 PR 落地。
- 验收：`cargo test -p crysirror-qlie --features runtime --lib` 15/15（基线 7 + 新增 8）。

### 合并与消费注意

- 两分支对 save/load 流程与 `render::update` 各自重写，**后合并者需人工收敛**（预期在 save_metadata 读档相位与 update 顶部跳过块）。
- 音频/桌面前序工作不在这两个 PR 内；切换"直接使用 fork 合并版本"前，须确认 fork 已承载该工作，否则 APK 行为与本地验证构建不一致（需第三条提交或本地保留）。

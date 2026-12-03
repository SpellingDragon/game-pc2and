# Design: 05-submission

## 技术要点

- 补丁函数：每函数携带显式 marker 常量（如 `CRYSIRROR_QLIE_PRESENTATION_MARKER`），应用前检查 marker；已在位则跳过（幂等），目标串不匹配即 `RuntimeError`（冲突检测）。S5 阶段四函数为显式 `NotImplementedError` 桩且**不接入** `ensure_crysirror_source`；W5 落 bodies 并接线（05.1a–d）。
- `patch_crysirror_qlie_presentation` 必须取代既有 `patch_crysirror_qlie_collision_placeholder` 注入的全幅 AABB fail-open 语义（删除/替换该注入段落，fail-closed），并对既有 8 个旧补丁的函数语义保持兼容（配置/位置/按钮/输入线程/清理/声音回退/外部 value 不变）。
- 顺序：presentation→save_restore→pacing→determinism（文件重叠决定）；`ensure_crysirror_source` 末尾按序调用。05.6 起追加第五阶段 `patch_crysirror_qlie_final_sync`（D6 冻结的四个名字不变；第五阶段回放 W5 之后 F 修复波的后继增量：帧指纹时钟、fail_load 处置、system_data 哈希门控、pacing 预算日志、02.2 行为锚等，共 8 个白名单文件），顺序固定为四函数 + final_sync，同样走两阶段（锚表分类/半应用失败/原子写/幂等）。
- 回灌等价（05.6 增补）：`TestEquivalence` 以真实干净上游（`CRYSIRROR_CLONE` 指向的检出，`git archive HEAD`）执行全链（含 final_sync），要求提交白名单文件（`crates/crysirror-qlie/**`、`crates/crysirror-scene/src/ui.rs`、`layer.rs`）与验收树**逐字节一致**且二次应用零 diff；范围外前序工作（crysirror-audio、desktop/embedded）不参与等价。未设 `CRYSIRROR_CLONE` 时该用例显式 Skip（fixture 型四函数锚仍常驻）。
- PR 范围：`check_pr_scope.sh` 以**精确白名单**校验 diff（`crates/crysirror-qlie/**`、`crates/crysirror-scene/src/ui.rs` 新增可选字段、`crates/crysirror-scene/src/layer.rs` 常量、必要文档）；白名单外路径即 exit 非 0 并列路径；`gh pr list` 空结果必须视为失败（非 exit 0 通过）。
- 提交形态：fork remote 分支 `fix/qlie-pipeline-hardening` → fork PR（用户确认后推送）；PR 描述引用验收证据索引（帧基准清单、cargo 测试、审计报告摘要）。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：`test_patch_backport_applies_all`（四域补丁在 fixture 上的应用/幂等基线）＋ `test_clean_upstream_patch_matches_tree`（干净上游全链五阶段与验收树白名单文件逐字节等价，05.6 增补）。
- α⁻（负锚）：`test_patch_backport_marker_collision_detected`、`test_patch_backport_idempotent_apply`。
- αᶜ（消费者锚）：`pc2android.py` 的 `ensure_crysirror_source` 生产路径按序调用五阶段（grep 产线）。

## 裁决记录

- 2026-12-03 用户裁定 A：把回灌载荷补齐到与验收树白名单文件逐字节一致，并加等价锚（`TestEquivalence` + 05.6）；音频/桌面前序工作按既有合同不参与等价。
- （实施期回写：marker 命名与上游冲突处置流程。）

# Proposal: 05-submission（补丁回灌与统一提交）

## 边界与依赖

- 依赖：01–04 全部合入并验收；crysirror 检出（绝对路径 /Users/pengweiye/.pc2android/crysirror）中的修复树。
- 被依赖方：无（终域）。
- 接口面：`skills/pc2android/scripts/pc2android.py` 新增 `patch_crysirror_qlie_presentation / patch_crysirror_qlie_save_restore / patch_crysirror_qlie_pacing / patch_crysirror_qlie_determinism`（D6 名与顺序）；`tests/test_pc2android_qlie_patch_backport.py`；`tests/engine_acceptance/check_pr_scope.sh`。
- 禁止事项：openspec/ 与 /tmp 证据不入上游 PR；不改既有 QLIE 补丁函数语义（新函数独立）；未过 F1–F3 不推送；不向上游 origin 直推（交付形态 fork 分支 + PR，◉ 提交需明示）。

## 目标

1. 四函数回灌：marker 显式、应用顺序固定、幂等、冲突检测（上游冲突即具名失败）。
2. PR 材料：diff 范围仅引擎修复（check_pr_scope.sh 机判），描述含验收证据索引。
3. 文档：SKILL.md 补丁清单与 CHANGELOG 四要素（内容/影响/触发/自查）。

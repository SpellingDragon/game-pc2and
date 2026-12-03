# Tasks: 05-submission

- [x] 05.1a 补丁体回灌 presentation（fill 几何/命中同源/fail-closed；取代 collision_placeholder 注入语义；marker+冲突检测并接入 ensure） —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestApply -v
- [x] 05.1b 补丁体回灌 save_restore（恢复矩阵/事务/cover 顺序） —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestApply -v
- [x] 05.1c 补丁体回灌 pacing（卸载/预取/dirty/批合并） —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestApply -v
- [x] 05.1d 补丁体回灌 determinism（RNG/随机环/时钟） —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestApply -v
- [x] 05.2 幂等与冲突检测：重复应用不重入、上游冲突具名失败 —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestIdempotent -v
- [x] 05.3 fork 分支整理与 PR 范围机判：check_pr_scope.sh 精确白名单 + 空结果判失败 —— 验证：python3 -m unittest tests.engine_acceptance.test_check_pr_scope -v
- [x] 05.4 文档与版本：SKILL.md 补丁清单 + CHANGELOG 四要素 —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestDocs -v
- [x] 05.6 终态同步与等价锚：第五阶段 `patch_crysirror_qlie_final_sync` 回放 F 修复波增量（8 个白名单文件）并接入 ensure；`TestEquivalence` 以 `CRYSIRROR_CLONE` 对干净上游全链产物与验收树逐字节机判 —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestEquivalence -v
- [ ] 05.5 收尾统一提交（◉ 需明示：推送 fork 分支并建 PR；非空断言） —— 验证：test "$(gh pr list --repo SpellingDragon/CrySirror --head fix/qlie-pipeline-hardening --json number --jq 'length')" -ge 1

## 三锚（冻结）

- α⁺（正锚）：test_patch_backport_applies_all / test_clean_upstream_patch_matches_tree —— 验证：CRYSIRROR_CLONE=$HOME/.pc2android/crysirror python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestEquivalence -v
- α⁻（负锚）：test_patch_backport_marker_collision_detected / test_patch_backport_idempotent_apply / test_check_pr_scope_nonempty —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestIdempotent tests.engine_acceptance.test_check_pr_scope.TestCheckPrScope.test_check_pr_scope_nonempty -v
- αᶜ（消费者锚）：ensure_crysirror_source 生产路径按序调用五阶段 —— 验证：grep -n "patch_crysirror_qlie_presentation" skills/pc2android/scripts/pc2android.py

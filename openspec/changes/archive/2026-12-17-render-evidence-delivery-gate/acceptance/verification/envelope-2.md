# 审核包络 r2（render-evidence-delivery-gate F 阶段归档收口独立复审）

- changed: skills/pc2android/scripts/render_evidence.py, skills/pc2android/scripts/pc2android.py, skills/pc2android/README.md, skills/pc2android/CHANGELOG.md, tests/test_render_evidence_gate.py, tests/test_delivery_path.py, tests/test_zero_open_gate.py, docs/rendering-evidence-regression.md, crates/crysirror-srpgstudio/src/picture.rs, crates/crysirror-srpgstudio/src/draw.rs, crates/crysirror-srpgstudio/src/project.rs, crates/crysirror-srpgstudio/src/script_js.rs, crates/crysirror-srpgstudio/src/adapter.rs, openspec/changes/render-evidence-delivery-gate/plan.json, openspec/changes/render-evidence-delivery-gate/ORCHESTRATION.md, openspec/changes/render-evidence-delivery-gate/acceptance/claims.tsv, openspec/changes/render-evidence-delivery-gate/acceptance/closure.tsv, openspec/changes/render-evidence-delivery-gate/acceptance/ledger.tsv, openspec/changes/render-evidence-delivery-gate/acceptance/anti-patterns.tsv
- invariants:
  - a 首日直译症状锚（`acceptance/red/render-evidence-day1.log` 所记纸面通过/近黑标题帧拒绝与 SRPG 标题场景背景素材匹配）已转绿且无被测模块 mock
  - b 契约条款 [C1], [C2], [C3], [C4], [C5], [C6], [C7], [C8] 正负锚、变异击杀（含 round-1 全部 4 项阻断根因已由 plan.json["contracts"] 真源修复并经 osmp compile 单向同步，C1-C8 command 与叶逐字相等且 C5/C6 含 CrySirror 目录与真实用例名、require/forbid 归一）与生产消费者闭环（closure）全部成立；原 03.2 五台设备重跑按用户 2026-12-17 裁决显式结转至后继全量变更，未伪造完成
  - c 架构禁止依赖边零违例（render_evidence 不反向依赖 delivery_gate/delivery_harness、srpg_render 不依赖 delivery_gate）、约束性注释门与见证分类门全绿、写面仅限 allowed_roots（openspec/skills/tests/docs）与 CrySirror srpgstudio crate、两仓变异后零残留
  - d 必答一问（交付验收是否仍允许仅凭手写 6 列 runtime-evidence.tsv 或近黑/缺素材/重复帧纸面通过？）实测回答为「不会」
- exclusions: 归档命令 openspec archive 与主 spec 转正（待独立审计放行后由 Ω 执行）；03.2 五台其他引擎设备端重跑（经用户 2026-12-17 明确裁决显式结转至后继多级变更）；历史态无 .osmp/plan.lock.json（按 ✗R42 严禁伪造代签）
- probe-budget: 只读验证与最小公共入口探针至多 8 条
- stop: 不变量 a-d 与 round-1 全部 4 项阻断关闭均附带 exit 码实测凭据，frontier 为空且绑定 envelope-2.md 与 acceptance/anti-patterns.tsv SHA-256

# S5 独立规划语义审核包络（r4，t1-t3-engine-maturity-unification）

- changed: openspec/changes/t1-t3-engine-maturity-unification/LOGICAL_PLAN.html
- prior-rounds: openspec/changes/t1-t3-engine-maturity-unification/acceptance/verification/round-1.md（B1–B6）, openspec/changes/t1-t3-engine-maturity-unification/acceptance/verification/round-2.md（R2-B1）, openspec/changes/t1-t3-engine-maturity-unification/acceptance/verification/round-3.md（唯一剩余阻塞 R3-B1）
- invariants:
  - a R3-B1 彻底闭合：磁盘 LOGICAL_PLAN.html 已由 validate.sh osmp view 重新渲染，mtime 晚于 plan.json 与 design.md，内嵌 semantic_sha256 精确匹配当前 plan.json 的 6061ea9906a225cc06a2d4b6e406351c6d53b1588eb9c3fec54e11a635cabd71，内嵌 ack_digest 精确匹配 b1e78b3ca1b343da5c8be24b49efe74d165dbe1e7b6c1f4e48f67f65d14055d4
  - b LOGICAL_PLAN.html 完整呈现 round-1 至 round-3 全部修订（含 C13/C14、T-GODOT-EXPORT/T-T3-MOUNT-FAIL、TestGodotMultiVersion/TestCrysirrorForkBaseline、render_evidence 禁入 godot_backend 边），且零残留旧快照哈希与旧类名（无 59fce8f4、TestGodotBackend、TestLocalizationAdapters、QlieAdapter、pipeline-state.json、run_rgss_pipeline）
  - c plan.json、compiled-manifest.json 登记的全部 44 份派生文件与 validate.sh review/witness/comments/claims s5/wave 及内存只读 plan_ir.validate_plan/plan_compile.check_drift/logical_view.lock_status_of 零退化、全部绿灯
- exclusions: S6 代码实现、真实设备/模拟器运行、首日红日志落地（均属签字后 S6 执行阶段）
- probe-budget: 轻量只读复核 LOGICAL_PLAN.html 新鲜度/内嵌哈希/渲染内容与只读门禁脚本，确认 R3-B1 闭合并复验全项零退化（严禁写改任何仓库文件）
- stop: 确认 R3-B1 彻底闭合且不变量 a–c 全绿、无新阻塞项时给出 frontier: 空 与 verdict: 放行；否则列出剩余阻塞项

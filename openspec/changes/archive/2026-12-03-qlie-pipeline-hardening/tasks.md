<!-- 只编排：本文件只放波次/收尾与指向域目录的行；叶级细节在各域 tasks.md -->
<!-- 启动门：W2+ 域派发单必须声明「00-harness 合入且症状锚已红」；未开则代理只读设计不出码 -->
<!-- 波次：波次是汇报分组，解锁=依赖域合入；同文件簇域串行（W2a∥W2b → W3 → W4 → W5） -->

# Tasks: qlie-pipeline-hardening（一级编排）

```mermaid
graph LR
  W1[W1 00-harness] --> W2a[W2a 01-presentation]
  W1 --> W2b[W2b 02-save-restore]
  W2a --> W3[W3 03-pacing]
  W2b --> W3
  W3 --> W4[W4 04-determinism]
  W4 --> W5[W5 05-submission]
  W5 --> F[F1–F4 收尾]
```

- [x] W1 changes/00-harness/（验收工具与四症状锚，先红；启动门） —— 验证：python3 -m unittest discover -s tests/engine_acceptance -v
- [x] W2a changes/01-presentation/（A 族 + G1/G2 + 症状 1：唯一渲染源/bar 进度/命中 rect） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_presentation
- [x] W2b changes/02-save-restore/（B 族 + E1/E3 + G3/G4 + 症状 2：恢复矩阵/事务化/缩略图根） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_save_restore_tests
- [x] W3 changes/03-pacing/（C 族 + D 族 + E5 + 症状 3：帧线程卸载/dirty 缓存；串行于 W2b：同存档域源文件） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_pacing_tests
- [x] W4 changes/04-determinism/（F 族：RNG 入档/随机环分离；串行于 W3：同存档域源文件） —— 验证：cargo test -p crysirror-qlie --features runtime --lib -- hardening_determinism
- [x] W5 changes/05-submission/（补丁函数回灌 + fork 分支/PR 材料；◉ 提交需明示） —— 验证：python3 -m unittest tests.test_pc2android_qlie_patch_backport -v
- [x] F1 契约 diff=∅：specs 与引擎实现逐句对账 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/qlie-pipeline-hardening
- [x] F2 全量门禁：claims f + closure 全域（CLOSURE_EXTRA_ROOTS=引擎树）+ L1/L2 全绿 + 零探针 grep —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/qlie-pipeline-hardening f
- [x] F3 DoD 逐条 + 直译锚红转绿双证据 + L3 证据绑定 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh verify openspec/changes/qlie-pipeline-hardening f
- [x] F4 归档（◉ 需明示；openspec/ 不随上游 PR） —— 验证：openspec archive qlie-pipeline-hardening --yes --skip-specs

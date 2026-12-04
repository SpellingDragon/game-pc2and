<!-- 只编排：一级任务不产实现，实现全部在 changes/ 域内；进度=一级 checkbox 人工更新 -->
<!-- 启动门：W2 启动门 = W1 麻雀切片绿（S1/S5 直译锚）∧ design D6 接口常数冻结，由 Ω 在派发单显式声明；W3 启动门 = W2 全部回收 -->
<!-- 波次=汇报分组；解锁=依赖入 main（⊘整波等待）；同波文件簇零相交全并发；pc2android.py 只由 W3 接线单单写 -->

# Tasks: studio-options-and-auto-translation

```mermaid
graph TD
  W1["W1 changes/00-catalog/ 麻雀切片 00.1-00.3（症状锚首日红→S1/S5绿）"]
  W2a["W2 changes/01-defaults/ 模块叶 01.1-01.3、01.8"]
  W2b["W2 changes/02-rpgm-translation/ 模块叶 02.1-02.4"]
  W2c["W2 changes/00-catalog/ UI叶 00.4,00.6-00.8"]
  W3["W3 接线单 changes/00-catalog+01-defaults+02-rpgm-translation 叶 00.5,01.4-01.7,02.5-02.6"]
  W4["W4 changes/03-docs/ 03.1-03.4"]
  W5["W5 收尾 F1-F4"]
  W1 --> W2a
  W1 --> W2b
  W1 --> W2c
  W2a --> W3
  W2b --> W3
  W2c --> W3
  W3 --> W4
  W4 --> W5
```

- [x] W1 changes/00-catalog/ 麻雀切片（叶 00.1–00.3；Ω 亲做；前置：无；W1 回收凭据为 S1/S5 两锚绿——`test_readme_documents_windows_gui` 待 W4 的 03.1，本行与 00.1 的勾选在症状全绿后按 DoD D1 收口） —— 验证：python3 -m unittest tests.test_studio_options_symptom -v
- [x] W2 changes/00-catalog/ UI 叶（叶 00.4、00.6–00.8；前置：W1 启动门） —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub openspec/changes/studio-options-and-auto-translation/changes/00-catalog
- [x] W2 changes/01-defaults/ 模块叶（叶 01.1–01.3、01.8；前置：D6 冻结 ∧ W1 启动门） —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub openspec/changes/studio-options-and-auto-translation/changes/01-defaults
- [x] W2 changes/02-rpgm-translation/ 模块叶（叶 02.1–02.4；前置：D6 冻结 ∧ W1 启动门） —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub openspec/changes/studio-options-and-auto-translation/changes/02-rpgm-translation
- [x] W3 changes/00-catalog/ + changes/01-defaults/ + changes/02-rpgm-translation/ 接线单（叶 00.5、01.4–01.7、02.5–02.6；pc2android.py 单写；前置：W2 全部回收；W3 时点允许 `tests.test_studio_options_symptom` 的 `test_readme_documents_windows_gui` 单条红——两份 README 的 `config.json` 由 W4 的 03.1 补齐，其余用例必须零失败） —— 验证：python3 -m unittest discover -s tests -v
- [x] W4 changes/03-docs/ 文档与宣传图（叶 03.1–03.4；前置：W3 接线完成） —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub openspec/changes/studio-options-and-auto-translation/changes/03-docs
- [x] F1 契约 diff=∅：契约版本仍为 1（Launch.py CONTRACT 与 STUDIO_CONTRACT_VERSION 未改）；specs 与实现对照无未落断言 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/studio-options-and-auto-translation
- [x] F2 全量门禁 exit 0：tests + desktop/tests 全量、claims/closure/verify 全绿；**前置工序**：为 `acceptance/claims.tsv` 每行（red/green）产出变异补丁（⊘ 改 `tests/`，须使该行命令变红）并把捕获的红日志存入 `acceptance/red/`，台账标注每份红日志来源（实现前首日红 vs 变异捕获）；`closure` 一律传**四个域目录**（`changes/00-catalog`、`changes/01-defaults`、`changes/02-rpgm-translation`、`changes/03-docs`），⊘ 传一级目录（一级 tasks.md 的 W1–W5 编排行非产品叶，一级 closure 会报 leaf_id 不唯一与产品叶缺账，勿误判为实现缺失） —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/studio-options-and-auto-translation f
- [x] F3 DoD 收口：症状直译锚红→绿双证据 ∧ 回滚即红 ∧ 独立验证末轮 frontier 空+放行 ∧ 真机清单在档 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh verify openspec/changes/studio-options-and-auto-translation f
- [x] F4 归档 openspec archive + 导览（run-id 逐字符核对） —— 验证：openspec archive studio-options-and-auto-translation --yes

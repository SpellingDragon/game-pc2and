<!-- 只编排：一级任务不产实现，实现与验证全部在 changes/ 域内 -->
<!-- 启动门：W2（01-pipeline-eval-docs）启动门 = 00-local-term-discovery 全部叶（00.1–00.4）经 leaf done 落账且 D6 常数导出 -->
<!-- 波次=汇报分组；解锁=依赖入 main / 前置叶落账（⊘整波盲等）；同文件串行、跨文件簇零相交 -->

# Tasks: glossary-local-specificity

```mermaid
graph TD
  W1["W1 changes/00-local-term-discovery/ 单字基线+扩长+纯本地特异性+hint"]
  W2["W2 changes/01-pipeline-eval-docs/ 缓存单一真源+评测增强+仓外实跑+文档"]
  W3["W3 收尾 F1-F4 契约/门禁/独立终审/归档"]
  W1 --> W2
  W2 --> W3
```

- [x] W1 changes/00-local-term-discovery/ 纯项目本地单字词频基线、2..[K1] 候选切分、特异性筛选引擎与 hint/build 联动（叶 00.1–00.4；前置：S5 自审与首日红直译锚在档） —— 验证：域 tasks 全部叶经 leaf done 落账 exit 0
- [x] W2 changes/01-pipeline-eval-docs/ pc2android 缓存单一真源升版、glossary_eval 精度与长词指标、仓外两套评测集前后对比及文档同步（叶 01.1–01.3；前置：W1 启动门） —— 验证：域 tasks 全部叶经 leaf done 落账 exit 0
- [x] F1 契约 diff=∅：核对全部 specs 与实现无未落断言、常数闭合与边界一致 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/glossary-local-specificity && bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh constants openspec/changes/glossary-local-specificity
- [x] F2 全量门禁 exit 0：全量单测、域级 closure、claims f（含红日志与变异击杀）全绿 —— 验证：python3 -m unittest discover tests && CLAIMS_SRC=skills/pc2android/scripts bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/glossary-local-specificity f
- [x] F3 DoD 收口：直译锚红→绿双证据、回滚即红、独立验证末轮 frontier 空+放行、仓外评测前后聚合对比落盘 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh verify openspec/changes/glossary-local-specificity f
- [x] F4 归档（法定停点 ◉：已获用户明示，转正两份能力 spec 并执行 openspec archive） —— 验证：openspec archive glossary-local-specificity --yes

<!-- 只编排：一级任务不产实现，实现与验证全部在 changes/ 域内 -->
<!-- 启动门：W2（01-hymt3-pipeline-docs）前置为 00-glossary-no-hardcoding 全部叶（00.1–00.3）经 leaf done 落账且导出 [K1] -->
<!-- 波次=汇报分组；解锁=依赖入 main / 前置叶落账（⊘整波盲等）；两域写面文件簇完全不相交 -->

# Tasks: respect-model-translation

```mermaid
graph TD
  W1["W1 changes/00-glossary-no-hardcoding/ 术语层去硬编码与停用表+升缓存身份"]
  W2["W2 changes/01-hymt3-pipeline-docs/ 翻译管线去改写与语义正则+流式落盘+规则文档"]
  W3["W3 收尾 F1-F4 契约/门禁/独立终审/归档"]
  W1 --> W2
  W2 --> W3
```

- [x] W1 changes/00-glossary-no-hardcoding/ 移除 `glossary.py` 全部硬编码词表、称谓映射、标签改写与停用词表，升级 `CACHE_IDENTITY` 至 `[K1]` 并对齐单测（叶 00.1–00.3；前置：S5 自审、首日红日志与 S5 独立审校放行） —— 验证：域 tasks 全部叶经 leaf done 落账 exit 0
- [x] W2 changes/01-hymt3-pipeline-docs/ 移除 `pc2android.py` 后置改写与语义/语气正则、保留格式/泄露/假名护栏、升级 `[K2]` 并落地批次流式原子落盘、同步 `AGENTS.md`/`README.md`/`docs/`（叶 01.1–01.4；前置：W1 启动门） —— 验证：域 tasks 全部叶经 leaf done 落账 exit 0
- [x] F1 契约 diff=∅：核对全部 specs、D6 常数闭合、工作区白名单及无关文件零触碰 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/respect-model-translation && bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh constants openspec/changes/respect-model-translation
- [x] F2 全量门禁 exit 0：全量单元测试、两域 closure、claims f（含红日志、require/forbid 与变异击杀）全绿 —— 验证：python3 -m unittest discover tests && bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/respect-model-translation/changes/00-glossary-no-hardcoding && bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/respect-model-translation/changes/01-hymt3-pipeline-docs && CLAIMS_SRC=skills/pc2android/scripts bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/respect-model-translation f
- [x] F3 DoD 收口：直译症状锚 `[C4]` 红→回滚红→绿三证齐备、独立终审末轮 frontier 空且放行 —— 验证：bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh verify openspec/changes/respect-model-translation f
- [x] F4 归档（法定停点 ◉：已获用户明示，转正三份主 spec、归档变更并按白名单提交） —— 验证：openspec archive respect-model-translation --yes

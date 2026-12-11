# Audit Envelope: round-2 (S5 Planning Semantic Re-Review)

- changed: openspec/changes/respect-model-translation/（顶层 proposal/design/ORCHESTRATION、两域 design/tasks/specs、acceptance/red/C4-C9.log 与首日红测试 tests/test_hymt3_respect_model.py 针对 round-1 B1-B4、单行 think_leak 防遮蔽及 O1-O5 的全部返工）
- invariants:
  - a 症状直译锚 C4（test_symptom_e2e_respects_model_output_without_hardcoded_rewrites）无 mock 串联真实 glossary.build 在当前基线实测触发「男子→男生」与「日高先生→日高同学」双重篡改，且不含归属叶 01.2 的否定/反义词样例，确保叶 01.1 可独立通过冻结验证命令；否定/反义词端到端由叶 01.2（C5）独立锁死
  - b 两域写面与依赖关系三方一致（顶层 design D2/D4、ORCHESTRATION 白名单、01 域 proposal/design/tasks 均已纳入 tests/test_hymt3_terms_pivot.py 与 docs/auto-translation.md，文件簇零相交，不触碰 unsupported-engines 与在途外部缓存）
  - c 契约常数 [K1] 与 [K2] 单一真源定义且全目录无字面值外泄，C1-C9 与 claims.tsv 双向闭合，全部 require 符号（含 C6 的 hymt3_plain_kana）均已在对应测试文件中直接引用断言，且 C6 自评泄露样例经 validate_hymt3_translation 放行、唯一由 think_leak.detect 拦截
  - d 叶 01.3 流式批处理设计（design.md 与 spec C7）补齐同轮无异常批次优先收割与异常/中断退出前保护性原子落盘契约，且两项并发测试均消除时序竞态并稳定可复跑；全部 17 个首日红用例均针对真实行为失败、零 ERROR、零空转
  - e round-1 全部阻断根因（B1-B4）均已关闭且 O1-O5 均获明确处置（O1 纳入 docs/auto-translation.md，历史研究报告保留原貌；O2 精准区隔 reasons/signals；O3 补 glossary.py docstring 更新；O4 明确 01.1 对齐 test_hymt3_translation.py 旧 enforce 断言；O5 收紧 README 流式与 strategy/auto-translation 禁用断言）
- exclusions: 生产源码（glossary.py/pc2android.py）与规则文档（AGENTS.md/README.md/docs/）尚未进入 S6 实施；真机 APK 打包与在途 kyuujin-out-w11 任务不在本变更范围内
- probe-budget: 针对 round-1 变更面及全部五条不变量逐条实测核验（每个不变量最多 3 个代表性检查），只读核验并实跑全部机判命令
- stop: 五项不变量全部逐条给出现场复核凭据 ∧ 全部机判命令实跑记 exit 码 ∧ 明确给出 prior-root-causes=closed 与 frontier（无则写空）∧ observations 分类处置明确 ∧ verdict 裁决

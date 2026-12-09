# Audit Envelope: round-2 (S5 Planning Re-Verification)

- changed: openspec/changes/glossary-local-specificity/（顶层与两域规划文档、ORCHESTRATION、closure/derived/claims、red/C3.log）与 tests/test_glossary_specificity.py、tests/test_glossary_pipeline_eval.py
- invariants:
  - a 症状直译锚 C3 忠实覆盖用户原话（单字词频基线 + 扩长 + 纯本地特异性筛选替代硬截断）：合成语料正面专名具备多样化左右双侧语境、旧基线真实触顶候选上限、对均匀高频日常词与残片具非空筛除断言、且与既有 test_glossary_strategy.py 的 C-value 嵌套裁决一致并纳入写面
  - b 两域写面、依赖、wave 调度与顶层 F2 门禁命令（含 CLAIMS_SRC）三方一致，零外部词典/依赖引入
  - c 契约常数单一真源无字面值外泄，能力 specs 的 [C1]-[C9] 与 claims.tsv 双向闭合，全部带 require 的命令采用 tests/*.py 文件路径形态并与域 tasks.md 逐字相等，[C6] 降级语义与常量清单闭合
  - d 每叶正负消费者锚与两域 closure.tsv 三态/本叶 recovery_anchor 充分闭合，00.1/00.2/01.1/01.2/01.3 测试均经真实生产入口调用且无空集或弱断言假绿缝隙
  - e 仓外评测集路径就绪且严守零游戏文本/金标入仓与不触碰 unsupported-engines 变更边界
- exclusions: 生产源码（glossary.py/pc2android.py/glossary_eval.py）尚未进入 S6 实施；真机 APK 打包不在本变更范围内
- probe-budget: 每个不变量最多 3 个代表性检查（边界/契约一致性/负例与空转路径），只读核验且原样实跑全部机判命令与 C3 首日红复现
- stop: 五项不变量全部逐条给出实测凭据 ∧ 全部机判命令实跑记 exit 码 ∧ frontier 列出全部剩余 blocker（无则写空）∧ observations 分类列出范围外观察

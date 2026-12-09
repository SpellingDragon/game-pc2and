# Audit Envelope: round-3 (S5 Planning Final Re-Verification)

- changed: openspec/changes/glossary-local-specificity/（顶层与两域规划文档、ORCHESTRATION、closure/derived/claims、red/C3.log）与 tests/test_glossary_specificity.py、tests/test_glossary_pipeline_eval.py
- invariants:
  - a 症状直译锚 C3 忠实覆盖用户原话（单字词频基线 + 扩长 + 纯本地特异性筛选替代硬截断）：合成语料中 CJK 字符级与拉丁词元级左右邻接熵均非零、旧基线真实触顶候选上限、对均匀高频日常词与残片具非空筛除断言、且与既有 test_glossary_strategy.py 裁决一致
  - b 叶间执行顺序无反向验证依赖（00.1 冻结导出全部常量并实现单字基线 -> 00.2 切分扩长 -> 00.3 纯本地筛选与 C3 -> 00.4 hint 与 build 贯通 -> 01.1-01.3），两域写面互斥且顶层 F2 含 CLAIMS_SRC
  - c 契约常数单一真源零外泄，能力 specs 的 [C1]-[C9] 与 claims.tsv 双向闭合，命令均为 tests/*.py 文件路径形态并与域 tasks.md 逐字相等
  - d 00.1-00.4 与 01.1-01.3 全部测试均按真实生产函数签名调用（含 pc2android.py 真实缓存隔离与双入口签名、glossary_eval.main 与 mine_silver 默认参数、build 内部捕获清洗异常）且无假绿缝隙或接口失配
  - e 仓外评测集路径就绪且严守零游戏文本/金标入仓与不触碰 unsupported-engines 变更边界
- exclusions: 生产源码（glossary.py/pc2android.py/glossary_eval.py）尚未进入 S6 实施；真机 APK 打包不在本变更范围内
- probe-budget: 每个不变量最多 3 个代表性检查（边界/真实签名与参数模拟/负例与空转路径），只读核验且原样实跑全部机判命令与 C3 首日红复现
- stop: 五项不变量全部逐条给出实测凭据 ∧ 全部机判命令实跑记 exit 码 ∧ frontier 列出全部剩余 blocker（无则写空）∧ observations 分类列出范围外观察

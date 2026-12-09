# Audit Envelope: round-1 (S5 Planning Semantic Review)

- changed: openspec/changes/glossary-local-specificity/（顶层四件套+ORCHESTRATION+两域四件套+closure/derived/claims+首日红测试 tests/test_glossary_specificity.py 与 tests/test_glossary_pipeline_eval.py）
- invariants:
  - a 症状直译锚 C3 忠实覆盖用户原话（扩至 [K1] + 单字词频基线 + 纯项目本地特异性筛选替代硬截断），在当前基线上首日必红且红日志真实可复跑
  - b 两域写面与依赖关系三方一致（proposal/design D2/tasks/wave 零隐藏依赖，零外部词典/依赖引入）
  - c 契约常数 [K1]/[K2]/[K3] 单一真源定义且全目录无字面值外泄，能力 specs 的 [C1]-[C9] 与 claims.tsv 双向闭合且每条承诺具可判定成立条件与反例边界
  - d 每叶正锚、负锚、消费者锚与 closure.tsv 三态（post_disk/post_memory/post_retry）与 recovery_anchor 充分且无测试空转或假绿缝隙
  - e 仓外真实评测集路径明确且严守零游戏文本/金标入仓与不触碰 unsupported-engines 变更边界
- exclusions: 生产代码（glossary.py/pc2android.py/glossary_eval.py）尚未进入 S6 实施；真机 APK 打包不在本变更范围内
- probe-budget: 每个不变量最多 3 个代表性检查（边界/契约一致性/负例与空转路径），只读核验且执行机判命令与首日红复跑
- stop: 五项不变量全部逐条给出现场复核凭据 ∧ 全部机判命令实跑记 exit 码 ∧ frontier 明确列出全部 blocker（无则写空）∧ observations 分类列出范围外观察

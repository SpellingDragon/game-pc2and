# Audit Envelope: round-1 (S5 Planning Semantic Review)

- changed: openspec/changes/respect-model-translation/（顶层四件套+ORCHESTRATION+两域四件套+closure/derived/claims+首日红测试 tests/test_glossary_no_hardcoding.py 与 tests/test_hymt3_respect_model.py）
- invariants:
  - a 症状直译锚 C4 忠实覆盖用户原话（默认模型 Hy-MT3-1.8B-Q4_K_M.gguf 不变、不 mock glossary.build 经生产入口串联、无硬编码词表/称谓/后置改写覆写模型输出），在当前基线上首日必红且红日志真实可复跑
  - b 两域写面与依赖关系三方一致（proposal/design D2/tasks/wave 零隐藏依赖，文件簇零相交，不触碰 unsupported-engines 与在途外部缓存）
  - c 契约常数 [K1] 与 [K2] 单一真源定义且全目录无字面值外泄，能力 specs 的 [C1]-[C9] 与 claims.tsv 双向闭合且每条承诺具可判定成立条件与反例边界
  - d 每叶正锚、负锚、消费者锚与 closure.tsv 三态（post_disk/post_memory/post_retry）及 recovery_anchor 充分，C1-C9 首日红测试均针对真实行为而非空转或弱断言
  - e 裁剪面准确落盘（移除硬编码词表/称谓/停用表/后置改写/B类语义与语气正则，保留格式/标记/换行/think_leak/中文假名与提示语泄露护栏，纳入有界流式批处理与首批即原子落盘及中断续跑）
- exclusions: 生产源码（glossary.py/pc2android.py）与规则文档（AGENTS.md/README.md/docs/）尚未进入 S6 实施；真机 APK 打包与在途 kyuujin-out-w11 任务不在本变更范围内
- probe-budget: 每个不变量最多 3 个代表性检查（边界/契约一致性/负例与空转路径），只读核验并实跑全部机判命令
- stop: 五项不变量全部逐条给出现场复核凭据 ∧ 全部机判命令实跑记 exit 码 ∧ frontier 明确列出全部 blocker（无则写空）∧ observations 分类列出范围外观察

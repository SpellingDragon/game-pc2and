# Audit Envelope: round-5 (F-Phase Final Release Re-Verification)

- changed: skills/pc2android/scripts/glossary.py、skills/pc2android/scripts/pc2android.py（缓存身份两处 + cleaning_failed 修复日志）、skills/pc2android/scripts/glossary_eval.py、docs/glossary-strategy.md、docs/translation-pipeline.md、tests/test_glossary_specificity.py、tests/test_glossary_pipeline_eval.py、tests/test_glossary_strategy.py 与 openspec/changes/glossary-local-specificity/ 全部验收产物
- invariants:
  - a 纯本地单字词频基线与分层支撑 2..[K1] 特异性筛选（含 5000 行大脚本低频长专名、100 行大语料单/多词元拉丁专名凝聚度、熵门前置防锁死长句吞噬独立子串、零外部词频包导入、病态超长行退化安全、重跑确定性）全部实证生效且 C3 首日红/完整回滚红/终态绿三日志在档
  - b 生产代码边界与契约闭合：is_hint_term 拒绝纯连接符与首尾连接符片假名串、glossary.build() 内部捕获清洗异常保留规则层且 pc2android.py 外层写出 cleaning failed 修复日志（不静默）、pc2android.py 两处缓存身份统一引用 glossary_lib.CACHE_IDENTITY 且无旧字面量、旧缓存字节零修改
  - c 离线评测与文档完全对齐源码机理：glossary_eval.py 产出 candidate_precision/long_candidates/long_candidate_ratio 且 mine_silver 默认追踪 MAX_CANDIDATES；仓外两套评测集实跑与 docs/glossary-strategy.md 对比表逐位一致（保持 100% 召回、精确率提 2.5 倍以上且均真实产出长候选），_rarity 方向、分层 DF 门限、两条降级路径及 docs/translation-pipeline.md 第六节引用均准确无误
  - d 全部 F 阶段机判门禁与全量回归通过：review/constants/wave/两域 closure/两域 leaf guard/CLAIMS_SRC=skills/pc2android/scripts claims f（9/9 变异击杀）与全量 python3 -m unittest discover tests 全部 exit 0
  - e 安全与隔离边界：仓内全部改动与文档零新增仓外游戏原文/金标泄露、requirements.txt 未修改、openspec/changes/unsupported-engines/ 未被触碰、工作区无散落临时文件
- exclusions: 不涉及真机 Android APK 打包与翻译模型权重/推理修改；docs/auto-localization-methodology.md 与 docs/auto-translation.md 已登记为归档后范围外跟进项；F4 归档与 git commit 属法定停点不在本轮执行
- probe-budget: 每个不变量最多 3 个代表性对抗性检查（大语料长专名/拉丁单多词元/is_hint_term 连接符/cleaning_failed 修复记录/熵前置防母子双亡/仓外复现），在 /tmp/glossary-local-specificity-grill-r5/ 下隔离执行且结束后清理
- stop: 五项不变量全部逐条给出现场实证凭据 ∧ 全部 F 阶段机判命令实跑记 exit 码 ∧ frontier 为空 ∧ observations 逐条处置或为无 ∧ verdict 为放行

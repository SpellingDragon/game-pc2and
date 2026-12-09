# Audit Envelope: round-4 (F-Phase Final Release Verification)

- changed: skills/pc2android/scripts/glossary.py、skills/pc2android/scripts/pc2android.py（仅缓存身份两处）、skills/pc2android/scripts/glossary_eval.py、docs/glossary-strategy.md、docs/translation-pipeline.md、tests/test_glossary_specificity.py、tests/test_glossary_pipeline_eval.py、tests/test_glossary_strategy.py 与 openspec/changes/glossary-local-specificity/ 全部验收产物
- invariants:
  - a 纯本地单字词频基线与 2..[K1] 特异性筛选真实生效且无过拟合/无外部词典：C3 症状直译锚终态全绿、首日红与完整回滚红双证据在档、零外部词频包导入、小样本与病态超长行退化安全、重跑完全确定性
  - b 生产代码边界与契约闭合：glossary.py 标点邻接槽位、C-value 嵌套扣减、拉丁词元级邻接熵、is_hint_term 与 build() 内部捕获清洗异常保留规则层全部落地；pc2android.py 两处缓存身份统一引用 glossary_lib.CACHE_IDENTITY 且无旧硬编码字面量，旧缓存字节零修改
  - c 离线评测与文档契约一致：glossary_eval.py 产出 candidate_precision/long_candidates/long_candidate_ratio 且 mine_silver 默认追踪 MAX_CANDIDATES；仓外两套评测集实跑复核保持 100% 召回且精确率较 6-gram 基线提升超过 2.5 倍，两份 docs 与源码机理完全一致且如实标注 long_candidates 边界
  - d 全部机判门禁与全量回归通过：review/constants/wave/两域 closure/两域 leaf guard/CLAIMS_SRC=skills/pc2android/scripts claims f（9/9 变异击杀）与全量 python3 -m unittest discover tests 全部 exit 0
  - e 安全与隔离边界：仓内全部改动与文档零仓外游戏原文/金标泄露、requirements.txt 未增依赖、openspec/changes/unsupported-engines/ 未被触碰、提交树待审范围清晰无散落临时文件
- exclusions: 不涉及真机 Android APK 打包与翻译模型权重/推理修改；docs/auto-localization-methodology.md 与 docs/auto-translation.md 已登记为归档后范围外跟进项；F4 归档与 git commit 属法定停点不在本轮执行
- probe-budget: 每个不变量最多 3 个代表性对抗性检查（边界/异常与空输入/真实入口与仓外复现），在 /tmp/glossary-local-specificity-grill-r4/ 下隔离执行且结束后清理
- stop: 五项不变量全部逐条给出现场实证凭据 ∧ 全部 F 阶段机判命令实跑记 exit 码 ∧ frontier 为空 ∧ observations 逐条处置或为无 ∧ verdict 为放行

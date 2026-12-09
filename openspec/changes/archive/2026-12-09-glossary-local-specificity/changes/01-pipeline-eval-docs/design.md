# Design: 01-pipeline-eval-docs

## 1. 翻译缓存身份单一真源接线（`pc2android.py`）

- 现状：`prepare_hymt3_catalog` 与 `run_hymt3_translation` 各自硬编码字符串字面量 `'glossary=hybrid'`，既存在两处重复（第二真相隐患），又会在术语发现升级后错误复用旧 6-gram 术语表生成的翻译缓存。
- 改造：两处统一改为引用 `glossary_lib.CACHE_IDENTITY`（定义于 `glossary.py`，值为 `[K3]`）；同时在 `prepare_hymt3_catalog` 检测 `glossary_meta.get('cleaning_failed')` 并写 `record_remediation('hymt3 glossary cleaning failed; kept rules glossary without model-cleaned terms')`，确保清洗降级在运行日志侧可观测不静默（回应 r4 B1）。
- 派生失效不变量：本地翻译缓存文件（`hymt3_cache_path` 生成的 JSON）的权威输入为源码文本 + 显式术语 + 模型 + 语言/枢纽 + `glossary_lib.CACHE_IDENTITY`；身份升级后自动导向独立缓存路径，旧缓存文件保持原样不被破坏，重跑稳定命中新缓存路径。

## 2. 离线评测指标增强与仓外实跑（`glossary_eval.py`）

- 在 `score(rows, gold, silver, strategy, request)` 中：
  - 新增 `candidate_precision = round(len(gold_sources & candidate_sources) / max(len(candidate_sources), 1), 4)`；
  - 新增 `long_candidates = sum(1 for source in candidate_sources if len(source) > 6)`；
  - 新增 `long_candidate_ratio = round(long_candidates / max(len(candidate_sources), 1), 4)`；
  - 空 `gold`、空 `rows` 或空 `candidates` 下零除零风险，返回 `0.0`；`--table` 文件不存在时经 `glossary_eval.main()` 具名抛出 `FileNotFoundError`（不静默空过）；
  - 顺带将 `mine_silver` 默认参数 `top_k` 收口引用 `glossary.MAX_CANDIDATES`（消除散落硬编码上限，回应 r1 O3）。
- 仓外真实路径验证（mock 不算完成）：
  - 在 `~/.pc2android/eval/qingmi`（25,238 行，13 金标）与 `~/.pc2android/eval/yingduo`（8,307 行，11 金标）实跑 `glossary_eval.py`，采集升级前后聚合指标（候选数、金标召回、金标精确率、长词数、运行耗时）；
  - 仅聚合数字记入 `docs/glossary-strategy.md` 与 `ORCHESTRATION.md` 台账；绝不记录任何游戏原词或金标字符串。

## 3. 文档同步（`docs/glossary-strategy.md`、`docs/translation-pipeline.md`）

- `docs/glossary-strategy.md`：更新「候选生成」节描述纯项目本地单字词频基线、2..`[K1]` 切分与内部连接符、C-value/左右邻接熵/分块突发性特异性筛选；追加仓外两套评测集的前后聚合对比表，标注负结果/边界（如全篇均匀同形短词仍依赖规则与清洗层）。
- `docs/translation-pipeline.md`：同步术语自举与缓存身份行（由 `hybrid` 升至 `glossary.CACHE_IDENTITY` 对应版本），确保文档与生产源码契约零脱节。

## 生命周期与三态不变量

- `pc2android.py` 缓存路径：`post_disk` 为旧缓存文件字节零修改、新缓存写入按新 key 隔离路径；`post_memory` 为无模块级缓存键残留；`post_retry` 为相同输入重跑命中同一新路径。
- `glossary_eval.py`：`post_disk` 零磁盘写（仅只读 table/gold/reference）；`post_memory` 纯函数无跨次状态；`post_retry` 确定性输出一致。

# ORCHESTRATION: glossary-local-specificity

## 一、结论

本变更按 `00-local-term-discovery → 01-pipeline-eval-docs → F1–F4` 两域顺序推进，在零外部词典前提下用单字词频基线与多维本地统计特异性替代 6-gram 与纯 DF 硬截断；当前最大风险是动态特异性阈值过严导致既有仓外金标召回回退，或小样本退化不当引起既有单测回归，均以仓外基线对照与小样本回归锚正面锁死。

## 二、编排四问

- **次序**：S5 完成首日红直译锚（`C3`）落盘与独立规划审校（`round-1`）后进入 W1（`00.1 → 00.2 → 00.3 → 00.4`，同文件 `glossary.py` 严格串行防互踩）→ 启动门开启后进 W2（`01.1 → 01.2 → 01.3`）→ W3（F1–F4）。每叶落账后即跑 `validate.sh wave` 驱动下一就绪叶。
- **授权**：`00-local-term-discovery` 白名单仅限 `skills/pc2android/scripts/glossary.py`、`tests/test_glossary_specificity.py`、`tests/test_glossary_strategy.py`；`01-pipeline-eval-docs` 白名单仅限 `skills/pc2android/scripts/pc2android.py`（仅缓存身份两处）、`skills/pc2android/scripts/glossary_eval.py`、`tests/test_glossary_pipeline_eval.py`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md`。严禁触碰 `openspec/changes/unsupported-engines/` 与 `requirements.txt`；严禁将游戏文本/金标写入仓内文件；git commit 与 archive 归 Ω 且须获用户明示。
- **凭据**：每叶必须经 `validate.sh leaf done` 执行冻结的 `python3 -m unittest` 命令并写入 `acceptance/ledger.tsv`；域级通过 `validate.sh sub` 与 `validate.sh closure`；变更级通过 `validate.sh review`、`constants`、`claims s5/f`（含红日志与变异击杀）及 `verify s5/f`；仓外实跑结果以纯聚合数字记入台账与文档。
- **释放**：单叶完成并经 Ω 复验后立即消费等待表推进后继叶；法定停点（◉）：①规划 S5 完成交用户确认进 S6；②仓外评测出现召回显著掉点且调参陷入权衡（重大取向裁定）；③同类修复三振；④F3 完成待用户明示 commit/archive。

## 三、明细

- **派发单与合单判据**：
  - `D-W1`（`00-local-term-discovery`：`00.1`、`00.2`、`00.3`、`00.4`）：四叶共享核心写面 `skills/pc2android/scripts/glossary.py`，按前置链逐叶实现并逐叶运行 `leaf done`（合单在同文件簇内串行推进，避免并发改写冲突）。
  - `D-W2`（`01-pipeline-eval-docs`：`01.1`、`01.2`、`01.3`）：依赖 `00.4` 启动门；`01.1` 仅触 `pc2android.py` 缓存身份两处，`01.2` 改 `glossary_eval.py` 并实跑仓外两套评测集，`01.3` 同步文档并校对契约一致性。
- **等待表**：
  - 锁 `glossary.py`（`00.1–00.4` 完成后释放）→ 解锁 `01.1`（消费 `glossary.CACHE_IDENTITY`）与 `01.2`（消费新 `frequency_candidates` 与 `build` 统计 `meta`）。
- **真实路径欠账**：
  - 单元测试覆盖合成多语种/日语长专名、残片、日常词与边界退化；仓外真实语料路径由 `01.2` 在 `~/.pc2android/eval/qingmi`（25,238 行）与 `yingduo`（8,307 行）实跑 `glossary_eval.py` 补齐真实分布验证（mock 不算完成）。
- **审核包络模板（R41）**：
  - 每轮独立只读审校前在 `acceptance/verification/envelope-r<N>.md` 冻结五键（`changed`/`invariants`/`exclusions`/`probe-budget`/`stop`），并在报告 `envelope` 字段附 `sha256=<hex>` 绑定；审者不得为实施者，不递历史假设。

## 四、台账

| 单号 | 叶 / 阶段 | 波 | 状态 | 凭据 | 备注 |
|---|---|---|---|---|---|
| S1 | 需求澄清与症状三件 | S1 | 完成 | 用户确认纯本地 + 单字词频基线 + 2 域方案 | 零外部词典拍板 |
| S2-S4 | 顶层与两域规划落档 | S2-S4 | 完成 | `review`/`constants`/`wave` exit 0 | 两域 7 叶冻结 |
| S5-red | 首日红直译锚与闭环账 | S5 | 完成 | `acceptance/red/C3.log` + `closure` 两域 + `claims s5` exit 0 | r1 修复后重捕刷新 |
| S5-r1 | 独立规划语义审校 round-1 | S5 | 完成（不放行） | `acceptance/verification/round-1.md`（4 blocker + 4 obs） | B1–B4 与 O1–O3 均已受理修复 |
| S5-r2 | 独立规划语义复核 round-2 | S5 | 完成（不放行） | `acceptance/verification/round-2.md`（3 blocker + 4 obs） | B1–B3 与 O1–O4 全部受理修复 |
| S5-r3 | 独立规划语义终审 round-3 | S5 | 完成（放行） | `acceptance/verification/round-3.md`（frontier 空、obs 无、verdict 放行） | 全部 S5 门禁齐绿，可进入 S6 |
| D-W1 | 00.1–00.4 | W1 | 完成（已勾） | `leaf guard`/`sub`/`closure` exit 0 + 20 tests OK + 仓外 A 召回 1.0000 精度 0.2321（56 候选，1.05s）/ B 召回 1.0000 精度 0.2000（55 候选，0.32s） | Ω 复核补修标点邻接保留、合并 `_discover` 消重算与单行长护栏；W2 启动门已开 |
| D-W2 | 01.1–01.3 | W2 | 完成（已勾） | `leaf guard`/`sub`/`closure` exit 0；`glossary_eval.py` 仓外实跑（分层门限+熵前置定版）A 集（25,238 行/13 金标）候选 59、召回 1.0000、精确率 0.2203（基线 0.0867，2.54×）、长词 3（占比 0.0508）、候选生成 1.21 s；B 集（8,307 行/11 金标）候选 57、召回 1.0000、精确率 0.1930（基线 0.0733，2.63×）、长词 1（占比 0.0175）、候选生成 0.37 s | `pc2android.py` 改两行缓存身份 + 3 行 `cleaning_failed` 修复记录；两集均真实产出 >6 字符长术语 |
| F-ev | 变异击杀、回滚红与全量回归 | W3 | 完成 | `python3 -m unittest discover tests` 500/500 OK；`claims f` exit 0（9/9 变异击杀）；`C3` 首日红 + 完整回滚红 + 终态绿在档 | 红日志来源：`C3` 为实现前首日红并附完整回滚红，其余为变异捕获 |
| F-r4 | F 阶段独立终审 M'' round-4 | W3 | 完成（不放行） | `acceptance/verification/round-4.md`（4 blocker + 2 obs） | B1–B4 与 O1–O2 全部受理修复 |
| F-r5 | F 阶段独立终审 M'' round-5 | W3 | 完成（放行） | `acceptance/verification/round-5.md`（frontier 空、obs 无、verdict 放行）+ `verify f` exit 0 | r4 全部根因与观察关闭，独立终审放行 |
| F1-F3 | 终审收口（契约/门禁/DoD） | W3 | 完成（已勾） | `review`/`constants`/`wave`/两域 `leaf guard`+`closure`/`claims f`(9/9)/`verify f`/500 单测全 exit 0 | DoD 全绿；停线在 F4 法定停点 ◉ |
| F4 | 转正主 spec、archive 与 commit | W3 | 完成（已归档） | 用户明示确认；`local-term-discovery` 与 `glossary-pipeline-eval` 原字节转正至 `openspec/specs/`；`openspec archive glossary-local-specificity --yes` 归档至 `archive/2026-12-09-glossary-local-specificity/` | 本地独立提交，不触碰并行在途 `unsupported-engines` |

### r4 裁决与处置记录（Ω）

- **r4 B1（成立→已修）**：在 `pc2android.py:prepare_hymt3_catalog` 增加 3 行 `glossary_meta.get('cleaning_failed')` 检查并写 `record_remediation('hymt3 glossary cleaning failed; kept rules glossary without model-cleaned terms')`，满足失败不静默契约；同步更新两份 `docs/` 明确区分清洗内捕与外层 `build` 抛错两条路径，并在 `tests/test_glossary_pipeline_eval.py` 补测。
- **r4 B2（成立→已修）**：修正 `glossary.py` docstring 与 `docs/glossary-strategy.md` 中 `_rarity` 的 CDF 方向表述（更常见字符占全篇文本份额）；将线性 DF 下限拆为按长度分层门限（短串 2–6 字维持 `DF_FLOOR_RATIO=0.005` 防数千偶发双字词淹没主角名，长串 `>= 7` 字改用次线性封顶 `max(2, min(16, ceil(0.08*sqrt(N))))`），在 5,000 行大脚本中 20 次长专名 3/3 存活，且仓外 A/B 集同步真实产出 3 / 1 条长术语同时保持 100% 金标召回与 2.54×/2.63× 精度提升；同步更新对比表与文档说明。
- **r4 B3（成立→已修）**：`_substring_counts` 改用 `_latin_raw_phrases` 统计全部 1..4 原始拉丁词元子窗口 DF 供 `_cohesion` 查切分点，单原子拉丁专名在 `_cohesion` 记 `1.0` 不再因无空格退化为 0，并收紧 `_is_candidate` 拉丁校验与 256 token 护栏；在 `tests/test_glossary_specificity.py` 补测 100 行语料下 `Excalibur`、`Sword of Light`、`Dr House` 全存活。
- **r4 B4（成立→已修）**：`is_hint_term` 前置首尾连接符与连续连接符禁令，并将 `_KATAKANA`/`_KANJI_KATAKANA` 正则排除 `・`(U+30FB) 与 `ー`(U+30FC)；在 `tests/test_glossary_specificity.py` 补测 `'・・・'`、`'ーーー'`、`'ー・ー'`、`'・アイ'`、`'アイ・'`、`'アイの'` 全返回 `False`。
- **r4 observations 处置**：`O1`（修：`docs/translation-pipeline.md` 第 182 行改「见第六节缓存身份行」）；`O2`（修：`_discover` 将边界熵门控前置到 `_drop_parasites` 之前消除锁死长句误杀内部高熵短词，并补单测回归）。

### r2 裁决与处置记录（Ω）

- **r2 B1（成立→已修）**：`tests/test_glossary_pipeline_eval.py` 改用 `mock.patch.object(self.module.hymt3_settings, 'pc2android_home', return_value=home)` 隔离缓存根，按真实签名 `run_hymt3_translation(self.tmp, rows, args, ..., adapter_name='qlie')` 调用，核验 `prep_report['content_key'] == run_result['report']['content_key'] == expected_key` 与默认落盘路径一致，且在写 `legacy_path` 前先 `mkdir(parents=True, exist_ok=True)`。
- **r2 B2（成立→已修）**：将契约常量冻结（`MAX_NGRAM`/`HINT_MAX_KANJI_LEN`/`MAX_CANDIDATES`/`TOP_K`/`CACHE_IDENTITY`）前置归属至 `00.1`，并把 `00.3` 症状直译锚收口为检验 `frequency_candidates` 筛选与动态上限、把端到端 `build -> hint_terms` 链路断言移至 `00.4`，彻底消除 `00.2`/`00.3` 对 `00.4` 的反向验证依赖死锁。
- **r2 B3（成立→已修）**：在 `00-local-term-discovery/design.md` 与 `spec.md` 明确拉丁/空格分词通道跳过空白按相邻词元或标点/行首行尾哨兵计左右邻接熵，并丰富 `_synthetic_corpus()` 中 `Silver Crown` 的句首/句尾/标点语境。
- **r2 observations 处置**：`O1`（修：`TestGlossaryEvalMetrics` 补 `inspect.signature(glossary_eval.mine_silver)` 校验 `top_k` 默认追踪 `glossary.MAX_CANDIDATES`）；`O2`（修：多样化 `01.2` fixture 中 `星辰盤` 左邻）；`O3`（修：改用 `assertFalse(needle in source_text, msg)` 避免失败转储 600KB 源码）；`O4`（修：修正 `_synthetic_corpus` docstring 为 208 行/40 句并补 `TOP_K == MAX_CANDIDATES` 断言）。

### r1 裁决与处置记录（Ω）

- **r1 B1（成立→已修）**：`_synthetic_corpus()` 全部正面专名已改为左右双侧多变语境（保证 $H_L$、$H_R$ 均显著大于 0），并扩充低特异性均匀高频日常语料使旧 6-gram 基线真实触顶上限 `[K2]`；补齐对 `気持ち`、均匀高频日常词、固定重复句拆出词（`了解`/`確認`）与单侧锁死残片的筛除断言，并重新捕获刷新 `acceptance/red/C3.log`。
- **r1 B2（成立→已裁决并修）**：明确裁决保持 C-value 嵌套语义纯粹性不变（不为内部连接符 `の` 开豁免后门），已写入 `00-local-term-discovery/design.md` 与 `spec.md`，并在 `00.3` 写面显式纳入 `tests/test_glossary_strategy.py` 随实施同步对齐。
- **r1 B3（成立→已修）**：两域 `tasks.md` 与 `acceptance/claims.tsv` 全部命令已统一改为 `python3 -m unittest tests/<file>.py -k ... -v` 文件路径形态（实测同时通过 `anchors`/`runner`/`claims`），顶层 `tasks.md` F2 命令已显式传入 `CLAIMS_SRC=skills/pc2android/scripts`。
- **r1 B4（成立→已修）**：`01.1` 补齐 `run_hymt3_translation` 真实双入口调用、旧缓存字节零修改与 `CACHE_IDENTITY` 变更双入口联动；`00.2` 补非空前置断言、首尾连接符与内部动词功能串反例；`00.1` 补 `char_uniformity`/小样本退化及本叶独立 `recovery_anchor`；`01.2` 补精度/长词占比精确值、既有键保留、空 `rows` 零除零及经 `glossary_eval.main()` 验缺失 `--table` 抛 `FileNotFoundError`。
- **r1 observations 处置**：
  - `O1`（修）：明确在 `glossary.py:build()` 内捕获 `clean_with_model` 异常记 `meta['cleaning_failed']=True` 并保留规则层返回，`[C6]` 补全 `HINT_MAX_KANJI_LEN`；
  - `O2`（修）：`TestDocsContract` 改用 `str(glossary.MAX_NGRAM)` 并校验双集前后对比记录；
  - `O3`（修）：`01.2` 纳入 `mine_silver` 默认 `top_k` 收口至 `glossary.MAX_CANDIDATES`，`test_glossary_pipeline_eval.py` 断言加简短 `msg`；
  - `O4`（登记）：`docs/auto-localization-methodology.md` 与 `docs/auto-translation.md` 属范围外关联文档，登记为归档后独立跟进项。
- **勘误备忘（`round-1.md`）**：`round-1.md` 落盘后发现 `constants.py` 将同行出现赋值符号与契约常数方括号标签的 3 行误判为重复定义，已将该 3 处引用记号勘误为无方括号的 `K1/K2/K3`/`MAX_CANDIDATES`（内容语义不变），并在 `round-2` 派发令注明规避该词法约束。

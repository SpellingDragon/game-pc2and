# Design: glossary-local-specificity

## D1 架构与纯本地特异性模型

### 设计哲学（单一真相、零外部依赖）

1. **零外部词典，项目自身即语料**：不维护静态多语种词表、不增 `requirements.txt` 依赖，避免许可证与跨语种维护债。所有统计量从当前项目的 `rows` 确定性算出。
2. **单字词频基线作为普通词分布底座**：整部文案的 1-gram 单字分布（字符频次 $tf(c)$、文档覆盖率 $df(c)/N$、分段均匀度）天然刻画该作品的日常高频字符层。单字自身绝不作为术语产出（避免全局替换误伤），但为 2..`[K1]` 候选提供两项核心参照：
   - **基于单字基线的内部凝聚度（min-cut PMI）**：对候选 $w = c_1 \cdots c_k$，以单字概率 $P(c)$ 与子串概率估计最弱切分点凝聚度，拒绝两个高频日常词偶然相邻拼成的假长串；
   - **字符级背景稀有度 / 普通词抑制（unigram self-information）**：计算候选组成字符相对项目单字基线的平均自信息 $-\frac{1}{k}\sum \log_2 P(c_i)$ 与高频普通字占比；全部由全作最头部均匀高频单字构成的日常词获得低基线分，含低频专名字、片假名、连接符的专名获得高基线分。
3. **四维纯本地特异性合成与动态筛选**：
   - **维度 A（嵌套独立性 / C-value）**：按长度从长到短计算候选被已保留更长候选吸收后的独立频次 $f_{\text{ind}}(w)$；若短串几乎全寄生于更长候选（独立频次 $< 2$ 且独立占比低），作为截断残片剔除；若短串另具独立频次（如姓氏独立出现），两者并存。
   - **维度 B（边界独立性 / 左右邻接熵）**：统计每个候选左侧与右侧紧邻符号（含行首/行尾/标点哨兵）的 Shannon 熵 $H_L(w), H_R(w)$。截断碎片一侧熵接近 0 被过滤；固定重复整句双侧锁死于行首/行尾也被惩罚。
   - **维度 C（语篇分布特异性 / 分块突发性）**：将 `rows` 均分为 $B$ 个顺序块（大语料启用，极小语料平滑退化为中性权重避免误杀短样本），用块间变异系数/离散度（burstiness）及覆盖块占比抑制全篇均匀弥散的高频日常词。
   - **维度 D（单字基线凝聚度 + 槽位/字形特征）**：融合 min-cut PMI、单字平均自信息、上下文槽位（如紧邻引号/人名标签与副词化后缀分布差异）及字形特征（片假名/连接符/多字复合词/拉丁 TitleCase），得出综合特异性分 $S(w)$；低于动态特异性阈值者直接筛出，不再为凑满 `[K2]` 塞入噪声，保留 `[K2]` 作为安全上限。

### 业界对标（c6）

| 参考方法 | 核心要点 | 采纳/取舍 |
|---|---|---|
| C-value（Frantzi et al., 2000） | 按长度降序扣减被更长候选包含的频次，分离真嵌套术语与截断残片 | **采纳**纯统计嵌套扣减；不引入外部 POS 标注器以守零依赖边界 |
| Accessor Variety / Branching Entropy（Feng et al., 2004；Jin & Tanaka-Ishii, 2006） | 零词典用左右邻接字符熵判定词边界独立性，适合无空格 CJK 长串 | **采纳**，直接治理扩展至 `[K1]` 后的边界残片与整句粘连 |
| 单字基线 PMI / NPMI（Church & Hanks, 1990；Bouma, 2009） | 以 1-gram 概率作独立先验衡量多字绑定强度与字符意外度 | **采纳**，将单字词频作为项目内普通词分布底座 |
| 语篇突发性 Burstiness（Church & Gale, 1995；Katz, 1996） | 内容专名呈局部聚集，功能/日常词跨文档呈泊松均匀分布 | **采纳**，在足够行数上分块计算，小语料自动平滑退化 |
| 外部背景语料 log-odds / `wordfreq`（Monroe et al., 2008） | 依赖外部多语种背景词频表计算相对通用语的提升度 | **不采纳**（用户拍板零外部词典、纯项目本地分析，避免词表维护与依赖膨胀） |

### 能力重叠检索（c7）

检索 `openspec/specs/` 全部 16 份主规格（grep `glossary|术语|ngram|n-gram|hybrid`）：零命中。既有 `translation-defaults` 仅覆盖路由、配置优先级、模型下载链、并发调优与目标语言校验；`localization-core` 覆盖引擎适配器抽取/回写与覆盖包契约。因此新建 `local-term-discovery` 与 `glossary-pipeline-eval` 两项能力，无重叠冲突。

### 仓外基线实测（仅聚合指标，2026-12-09 采集）

| 仓外集（不入库） | 唯一行数 | 金标数 | 现行 6-gram 候选数 | 候选召回 | 候选精确率 |
|---|---|---|---|---|---|
| 集 A（QLIE） | 25,238 | 13 | `[K2]` | 1.0000 | 0.0867 |
| 集 B（RPGM） | 8,307 | 11 | `[K2]` | 1.0000 | 0.0733 |

## D2 域表

| 域 | 依赖 | 写面文件簇 | 交付能力 |
|---|---|---|---|
| 00-local-term-discovery | 无 | `skills/pc2android/scripts/glossary.py`、`tests/test_glossary_specificity.py`、`tests/test_glossary_strategy.py` | `local-term-discovery`（单字基线 + 2..`[K1]` 切分 + 纯本地特异性筛选 + `is_hint_term`/常数导出） |
| 01-pipeline-eval-docs | 00-local-term-discovery | `skills/pc2android/scripts/pc2android.py`（仅缓存身份两处）、`skills/pc2android/scripts/glossary_eval.py`、`tests/test_glossary_pipeline_eval.py`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` | `glossary-pipeline-eval`（缓存单一真源接线 + 精度/长词评测 + 仓外对比 + 文档更新） |

## D3 波次表

波次仅作汇报分组，真实解锁按依赖叶完成（`⚙ wave`）：

| 波次 | 域 / 阶段 | 解锁条件 | 说明 |
|---|---|---|---|
| W1 | `00-local-term-discovery`（叶 00.1–00.4） | S5 通过（首日红直译锚与审校就绪） | 按单字基线 → 切分扩长 → 特异性筛选 → hint/build 联动顺序闭环，单文件串行免互踩 |
| W2 | `01-pipeline-eval-docs`（叶 01.1–01.3） | `00-local-term-discovery` 全部叶经 `leaf done` 落账 | `pc2android.py` 与 `glossary_eval.py` 接线、仓外实跑评测前后对比与文档更新 |
| W3 | 收尾 F1–F4 | W1 与 W2 全叶通过 | 契约对账、全量测试与 `claims`/`closure`/`verify` 门禁、独立终审放行、待用户确认后归档 |

## D4 合并规则与文件簇互斥

1. 两域写面完全不相交：
   - `00-local-term-discovery` 仅写 `glossary.py` 与 `test_glossary_specificity.py` / `test_glossary_strategy.py`；
   - `01-pipeline-eval-docs` 仅写 `pc2android.py`（只改两处缓存身份引用，严禁触碰其他路径）、`glossary_eval.py`、`test_glossary_pipeline_eval.py` 与两份 `docs/*.md`；
   - 两域同属单仓纯标准库 Python（`glossary.py` 仅导入标准库 `collections`/`json`/`math`/`re`），零三方包依赖闭包，无隐式跨文件写冲突。
2. 所有契约常数仅在 `glossary.py` 定义导出，`pc2android.py` 与测试只读引用，禁止第二字面副本。
3. 严禁修改现有未归档变更 `openspec/changes/unsupported-engines/` 的任何文件。

## D5 三级验收

1. **叶级（`⚙ anchors` + `⚙ leaf done`）**：每叶单行冻结验证命令、正锚、负锚、消费者锚；测试命令使用 `python3 -m unittest <dot-path> -v` 点名具体用例，验证通过且非空转方由脚本勾选入 `acceptance/ledger.tsv`。
2. **域级（`⚙ sub` + `⚙ closure`）**：每域四件套完整；全部产品叶入 `acceptance/closure.tsv`，核验生产入口声明、E2E/失败/恢复锚与三态（`post_disk`/`post_memory`/`post_retry`）闭合；`01-pipeline-eval-docs` 另登记 `hymt3_translation_cache` 派生失效关系入 `acceptance/derived.tsv`。
3. **变更级（`⚙ review` + `⚙ constants` + `⚙ claims` + `⚙ verify` + 仓外评测）**：
   - 全部 `[C1]`–`[C9]` 登记入 `acceptance/claims.tsv`，F 阶段 100% 绿 + 红日志在档 + 变异击杀（patch 不改 `tests/` 且令对应断言变红）；
   - 独立只读审者执行 S5 规划审校（`round-1.md`）与 F 阶段终审（`round-N.md`，frontier 空 + verdict 放行）；
   - 在 `~/.pc2android/eval/qingmi` 与 `yingduo` 上实跑 `glossary_eval.py`，记录聚合对比数据且零游戏原文/金标入库；
   - 全量既有 `python3 -m unittest discover tests` 回归零红项。

## D6 契约常数（唯一定义点）

以下常量仅在此处定义字面值，本变更内其他文档均以 `[Kn]` 引用，生产代码以 `glossary.py` 导出常量为单一真源：

- `[K1]` `MAX_NGRAM` / `HINT_MAX_KANJI_LEN` ≔ `14`
- `[K2]` `MAX_CANDIDATES` ≔ `150`
- `[K3]` `CACHE_IDENTITY` ≔ `glossary=hybrid-v2`

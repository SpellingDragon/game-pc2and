# Design: respect-model-translation

## D1 架构与设计原则

### 设计哲学（单一真相、尊重模型输出、护栏职责边界）

1. **禁止硬编码语义干预，尊重模型输出**：
   - 翻译语义由本地模型（默认 `Hy-MT3-1.8B-Q4_K_M.gguf`）结合结构化提示词与上下文全权产出；代码层不得内置固定译名词表、称谓后缀映射（如 `Xさん→X同学`）、标签词替换（如 `男子→男生`）、固定日语停用词表（`PROPER_NOUN_STOPLIST`），也不得在模型输出后执行字符串覆写（`enforce`）。
   - 术语一致性仅通过**提示词软引导**交付：说话人标签 `【…】` 与纯本地统计发现的专名候选均由模型自身译名/清洗，再作为 `# 术语参考` 注入结构化提示词，绝不强行篡改模型译文。
2. **护栏严格限于结构与泄漏完整性**：
   - **全语言护栏**：空译文、`hymt3_markup_tokens`（控制标签/变量占位符）精确守恒、换行数守恒、`think_leak.detect` 模型自评泄露拦截。
   - **`zh-Hans` 专属护栏**：`hymt3_plain_kana`（非标点假名残留）与 `hymt3_output_sane`（JSON/提示模板文本泄露）。
   - **彻底移除的 B 类语义启发式**：`HYMT3_NEGATIVE_*`、`HYMT3_OBLIGATION_*`、`HYMT3_NEGATIVE_EXTRA`、`hymt3_source_negative`、`hymt3_tone_sensitive` 及 `隠/見えな` 反义词正则，消除对合法意译的误杀与无谓重试。
3. **有界流式批处理与增量原子落盘**：
   - 原 `translate_group` 两阶段等待（先等 100% 批推理结束，再进入逐条写盘循环）违反断点续跑初衷，导致长任务长时间零落盘与零进度。
   - 改为**单批闭环 + 有界在途窗口**（`max_in_flight = max(workers * 2, 2)`）：每个工作任务完成「批翻译 → 本批逐条校验与按需重试/修复」后立即返回；主循环以 `concurrent.futures.wait(..., return_when=FIRST_COMPLETED)` 随到随收，在**首批完成时**及此后每满 `HYMT3_CACHE_FLUSH_ITEMS`（100）条即通过 `write_json_atomic`（临时文件 + `os.replace`）落盘并打印实时速率日志，结束后若仍有未刷尾批再补刷一次。
4. **缓存与产物双维隔离**：
   - 术语管线缓存身份 `glossary.CACHE_IDENTITY` 升级为 `[K1]`，翻译管线版本 `HYMT3_PIPELINE_VERSION` 升级为 `[K2]`；
     `prepare_hymt3_catalog` 与 `run_hymt3_translation` 共同消费两者，使新管线缓存路径与旧 `glossary=hybrid-v2` / `hy-mt3-single-v2` 缓存彻底隔离、绝不覆写既有旧产物。

### 业界与官方范式对标（c6）

| 参考实践 | 核心要点 | 采纳/取舍 |
|---|---|---|
| Tencent-Hunyuan Hy-MT3 官方推理模板（README） | 仅以简洁任务指令 + 分隔符守恒规则驱动模型翻译，无后置词表强替换与正则否定否决 | **采纳**：去掉全部后置 `enforce` 与否定/义务/语气正则，术语只进提示词参考 |
| 生产批处理增量检查点（Bounded Window + Atomic Rename） | 有界并发提交防队列堆积，`FIRST_COMPLETED` 流式收割，`.tmp` + `os.replace` 原子替换保证崩溃后缓存可恢复 | **采纳**：首批即落盘并打进度，兼顾小任务零延迟可见与大任务磁盘写频次有界 |
| 规则后处理强制术语替换（Post-edit Regex Substitution） | 翻译后用正则或词典暴力覆写称谓与固定词 | **不采纳**（用户明确禁止）：跨语境误改称谓（如 `日高先生→日高同学`）破坏忠实度，且形成难以维护的硬编码黑箱 |

### 能力重叠检索（c7）

检索 `openspec/specs/` 全部 18 份主规格（grep `rules|PROPER_NOUN_STOPLIST|normalize_labels|enforce|否定|义务|HYMT3_NEGATIVE|hybrid-v2|流式|落盘`）：精准命中三份既有主规格——`local-term-discovery`、`translation-defaults` 与 `glossary-pipeline-eval`。经核对代码与规格现状，本次变更均属上述三项既有能力的语义修正与扩展，因此裁决采用 **MODIFIED / ADDED delta** 挂入对应既有能力，不另立重叠新能力名。

## D2 域表

| 域 | 依赖 | 写面文件簇 | 交付能力 |
|---|---|---|---|
| 00-glossary-no-hardcoding | 无 | `skills/pc2android/scripts/glossary.py`、`tests/test_glossary_no_hardcoding.py`、`tests/test_glossary_strategy.py`、`tests/test_glossary_specificity.py` | `local-term-discovery`（移除硬编码词表/称谓/标签改写/停用词表，升级 `CACHE_IDENTITY` 至 `[K1]`） |
| 01-hymt3-pipeline-docs | 00-glossary-no-hardcoding | `skills/pc2android/scripts/pc2android.py`、`tests/test_hymt3_respect_model.py`、`tests/test_hymt3_translation.py`、`tests/test_hymt3_language_gating.py`、`tests/test_hymt3_terms_pivot.py`、`AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md`、`docs/auto-translation.md` | `translation-defaults`、`glossary-pipeline-eval`（移除后置改写与语义正则、流式原子落盘、升级 `[K2]` 缓存隔离、同步规则与文档） |

## D3 波次表

波次仅作汇报分组，真实解锁以依赖叶经 `⚙ leaf done` 落账及 `⚙ wave` 输出为准：

| 波次 | 域 / 阶段 | 解锁条件 | 说明 |
|---|---|---|---|
| W1 | `00-glossary-no-hardcoding`（叶 00.1–00.3） | S5 自审全绿 + 首日红日志 + S5 独立审校放行 | 单文件 `glossary.py` 顺序收口：清硬编码词表/标签改写 → 清停用词表 → 升 `[K1]` 并对齐单测 |
| W2 | `01-hymt3-pipeline-docs`（叶 01.1–01.4） | `00-glossary-no-hardcoding` 全部叶落账（启动门） | 移除后置改写（过直译症状锚）→ 移除语义正则保留格式/泄露/假名门控 → 升 `[K2]` 与流式原子落盘 → 同步规则与文档 |
| W3 | 收尾 F1–F4 | W1 与 W2 全部叶落账 | 契约对账、全量单测与 `claims`/`closure`/`constants`/`review`/`verify` 门禁、独立终审放行，待用户明示后归档 |

## D4 合并规则与文件簇互斥

1. 两域写面文件簇完全不相交：
   - `00-glossary-no-hardcoding` 仅写 `glossary.py` 及三份 glossary 测试文件；
   - `01-hymt3-pipeline-docs` 仅写 `pc2android.py`（仅 HYMT3 翻译管线段）、四份 HYMT3 测试文件（`test_hymt3_respect_model.py`、`test_hymt3_translation.py`、`test_hymt3_language_gating.py`、`test_hymt3_terms_pivot.py`）及五份规则/文档文件（`AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md`、`docs/auto-translation.md`）。
2. 两域均为纯 Python 标准库模块（零第三方新增依赖，`requirements.txt` 零改动），依赖传递闭包清晰单向：`pc2android.py → glossary.py`。
3. 所有契约常数仅在源码单一真源定义（`glossary.py::CACHE_IDENTITY`、`pc2android.py::HYMT3_PIPELINE_VERSION`），文档均引用 `[K1]`/`[K2]`，禁止第二份字面副本。
4. 严禁触碰未归档变更 `openspec/changes/unsupported-engines/` 与在途 `kyuujin-out-w11` 进程及旧缓存文件。

## D5 三级验收

1. **叶级（`⚙ anchors` + `⚙ leaf done`）**：7 个叶全部单行冻结 `python3 -m unittest tests/<file>.py -k ... -v` 验证命令与正锚/负锚/消费者锚，逐叶经 `leaf done` 实跑 exit 0 入 `acceptance/ledger.tsv`。
2. **域级（`⚙ sub` + `⚙ closure`）**：两域四件套齐备；全部 6 个产品叶（`00.1–00.3`、`01.1–01.3`）入 `acceptance/closure.tsv`，核验生产入口声明、E2E/失败/恢复锚与三态（`post_disk`/`post_memory`/`post_retry`）；`01-hymt3-pipeline-docs` 在 `acceptance/derived.tsv` 登记 `hymt3_translation_cache` 派生失效关系。
3. **变更级（`⚙ review` + `⚙ constants` + `⚙ claims` + `⚙ verify` + 全量回归）**：
   - 全部 `[C1]`–`[C9]` 入 `acceptance/claims.tsv`，S5 均具真实首日红日志，F 阶段 100% 绿 + 变异击杀（patch 不改 `tests/` 且令对应断言变红）+ `require`/`forbid` 机判全过；
   - 独立只读审者执行 S5 规划审校与 F 阶段终审（包络五键冻结 + SHA-256 绑定，末轮 frontier 空 + verdict 放行）；
   - 症状直译锚 `[C4]` 提供首日红 → 完整回滚即红 → 最终全绿三证；
   - 全量既有 `python3 -m unittest discover tests` 回归零红项。

## D6 契约常数（唯一定义点）

以下常量仅在此处定义字面值，本变更内其他文档均以 `[Kn]` 引用，生产源码以模块导出常量为唯一真源：

- `[K1]` `glossary.CACHE_IDENTITY` ≔ `glossary=hybrid-v3`
- `[K2]` `pc2android.HYMT3_PIPELINE_VERSION` ≔ `hy-mt3-single-v3`

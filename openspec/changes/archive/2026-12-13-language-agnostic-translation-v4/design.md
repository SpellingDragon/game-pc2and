# Design: language-agnostic-translation-v4

## D1 架构与设计原则

### 设计哲学（零源语言硬编码、目标语脚本正交性、纯统计去噪、按需提示与缓存零毒化）

1. **目标语书写系统正交性单点定义**：
   - 在 `localization_table.py` 单点声明 `TARGET_ALLOWED_SCRIPTS`、`TARGET_PRIMARY_SCRIPTS`、`CONTINUOUS_SCRIPTS` 与 `has_foreign_script` / `foreign_script_segments` / `has_target_script` / `target_leaks_source_language`；对任意源语言文本均只依赖目标语允许脚本集合判断未译残留，不再写死“日文/假名”。
2. **术语自举全多语种零词表 + 四重纯统计/正交性防污染**：
   - 切分支持连续书写系统（`CONTINUOUS_SCRIPTS`）与空白分词书写系统双通道，大语料通过跨块均匀度与覆盖率自动抑制边缘功能单位，零源语言助词/停用词表；
   - 候选准入前先经 `_is_degenerate_repetition` 纯数学过滤单字连复与高占比叠字拟声串；
   - 边界门（前置到 C-value 寄生扣减之前）叠加 `_is_boundary_locked_fragment`（同书写系统高频单邻锁死 `SAME_SCRIPT_LOCK_RATIO=0.90` 与同字符自延展 `SELF_EXTEND_RATIO=0.50`）剔除截断残片；
   - `clean_with_model` 出口经 `_is_valid_cleaned_target` 校验目标语脚本与主书写系统（`TARGET_PRIMARY_SCRIPTS`），拦住外文原词被音译为罗马音拉丁串或回显残留。
3. **按引擎换行语义、按需提示与异构负例重试链**：
   - 由 `localization_adapters.requires_exact_newlines` 单点区分等行回写引擎（`rpgm`）与单串/覆盖表引擎（上限 `target <= source`），同时保护源文首尾换行外框；
   - `hymt3_structured_prompt` 仅在当前批次实际含 `\n` 时按需注入第 5 条换行约束，避免在纯单行批次干扰模型输出格式；
   - 批处理异常先折半再退单条；校验失败携带完整残留词段原因作为显式负例进入异构重试链（词段级负例修正 → 按根因分流：持续非目标语脚本未译残留由同模型在源语言无关原文语境下自译并经官方术语模板软引导重翻；提示语泄露或等行换行失败走洁净/Delimiters 逃逸；其余走二次累积负例 → 单条结构化终局重试），主轮后对有界未解决条目最多执行 `HYMT3_MAX_RECOVERY_PASSES`（2）轮尾轮回炉；
   - 未解决条目永不落盘缓存，加载旧缓存时自动按当前脚本与换行语义复验剔除坏条目重排，并以 `[K1]` / `[K2]` 与旧缓存严格隔离。

### 能力重叠检索

检索 `openspec/specs/` 既有主规格：本次改动精准对应三份既有能力 `local-term-discovery`、`translation-defaults` 与 `glossary-pipeline-eval`，均以增量变更挂入既有能力，不另立重叠能力名。

## D2 域表

| 域 | 依赖 | 写面文件簇 | 交付能力 |
|---|---|---|---|
| 00-glossary-language-agnostic | 无 | `skills/pc2android/scripts/localization_table.py`、`skills/pc2android/scripts/glossary.py`、`tests/test_glossary_no_hardcoding.py`、`tests/test_glossary_specificity.py`、`tests/test_glossary_strategy.py` | `local-term-discovery`（全多语种零词表切分、纯数学重复退化与单邻锁死过滤、通用 `is_hint_term`、清洗目标语脚本正交性护栏与 `[K1]` 升级） |
| 01-hymt3-v4-pipeline-docs | 00-glossary-language-agnostic | `skills/pc2android/scripts/localization_adapters.py`、`skills/pc2android/scripts/rgss3_localization.py`、`skills/pc2android/scripts/pc2android.py`（仅 HYMT3 翻译管线段）、`tests/test_hymt3_language_gating.py`、`tests/test_hymt3_respect_model.py`、`tests/test_hymt3_translation.py`、`AGENTS.md`、`skills/pc2android/README.md`（仅翻译段落）、`docs/auto-translation.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md` | `translation-defaults`、`glossary-pipeline-eval`（全目标语脚本护栏、按引擎换行与按需提示、负例异构重试与自译软引导、缓存零毒化与 `[K2]` 隔离、规则与实证文档同步） |

## D3 波次表

波次仅作汇报分组，真实解锁以依赖叶经 `leaf done` 落账及 `wave` 输出为准：

| 波次 | 域 / 阶段 | 解锁条件 | 说明 |
|---|---|---|---|
| W1 | `00-glossary-language-agnostic`（叶 00.1–00.3） | 规划校验通过 | 落盘目标语脚本正交性底座、全多语种零词表发现、重复/锁死过滤、清洗脚本护栏与 `[K1]` 升级 |
| W2 | `01-hymt3-v4-pipeline-docs`（叶 01.1–01.4） | `00-glossary-language-agnostic` 全部叶落账 | 落盘按引擎换行语义、按需提示、负例异构重试链、缓存零毒化与 `[K2]` 隔离，并同步规则与消融/SBS 聚合实证文档 |
| W3 | 收尾 F1–F4 | W1 与 W2 全部叶落账 | 契约对账、全量门禁、隔离索引树全测与独立终审放行，归档变更并按白名单拆分提交推送 |

## D4 合并规则与文件簇互斥

1. 两域写面清晰分界：`00-glossary-language-agnostic` 负责 `localization_table.py`、`glossary.py` 与三份术语测试；`01-hymt3-v4-pipeline-docs` 负责 `localization_adapters.py`、`rgss3_localization.py`、`pc2android.py`（仅 HYMT3 翻译管线段）、三份 HYMT3 测试与五份规则/策略/流程文档。
2. 严禁触碰并行活跃变更 `openspec/changes/zero-named-open-m1/` 及其全部文件与非翻译 hunk（`pc2android.py` 中 `evaluate_delivery_steps_zero_open` / `evaluate_audio_plane_evidence` / `is_iv50_avi` / `transcode_aoi_iv50_movies` / `verify_crysirror_apk` / `run_crysirror_pipeline`，`skills/pc2android/README.md` 中五平面/零 M1 具名 Open 段落，以及 `crysirror_pad.py`、`Native.java`、`tests/test_delivery_path.py`、`tests/test_zero_open_gate.py`、`tests/test_aoi_iv50_transcode.py`）。
3. 提交推送前须从精确暂存索引导出隔离树跑通全量 `python3 -m unittest discover tests`，确保合入 `origin/main` 的树零漏项、零串味、零红测。

## D5 三级验收

1. **叶级（`anchors` + `leaf done`）**：7 个叶逐一冻结可执行 `python3 -m unittest` 命令与正锚/负锚/消费者锚，经 `validate.sh leaf done` 实跑 exit 0 写入 `acceptance/ledger.tsv`。
2. **域级（`sub` + `closure`）**：两域四件套齐备；全部 6 个产品叶（`00.1–00.3`、`01.1–01.3`）在 `acceptance/closure.tsv` 登记入口声明、E2E/失败/恢复锚与三态，`01-hymt3-v4-pipeline-docs` 在 `acceptance/derived.tsv` 登记缓存失效关系。
3. **变更级（`review` + `constants` + `verify` + 仓外实测 + 隔离树全量单测）**：
   - `validate.sh review`、`constants`、两域 `closure`、`leaf status`、`verify ... f` 全绿；
   - 仓外实测通过：A/B 两套离线金标召回 1.000 且候选精度升至 0.2766 / 0.2157；1,920 行整批不可接受项 0、81 条历史回归 0；630 题 SBS 盲评均值 0.4875（`[0.4283, 0.5433]`，A/A 1.000，κ=0.7958，3:0 71:71）；
   - 独立只读终审包络冻结且末轮 frontier 空、verdict 放行；隔离提交树全量 `python3 -m unittest discover tests` 全绿。

## D6 契约常数（唯一定义点）

以下常量仅在此处定义字面值，本变更内其他文档均以 `[Kn]` 引用，生产源码以模块导出常量为唯一真源：

- `[K1]` `glossary.CACHE_IDENTITY` ≔ `glossary=hybrid-v4`
- `[K2]` `pc2android.HYMT3_PIPELINE_VERSION` ≔ `hy-mt3-single-v4`

# ORCHESTRATION: language-agnostic-translation-v4

## 一、结论

本变更按 `00-glossary-language-agnostic → 01-hymt3-v4-pipeline-docs → F1–F4` 两域推进，彻底清除术语与翻译管线中的源语言硬编码规则，落地目标语脚本正交性护栏、四项纯统计/正交性去噪与按需提示修复、按引擎换行语义与词段级负例异构重试及缓存零毒化；最大风险是与工作区并行进行中的 `zero-named-open-m1` 改动在 `pc2android.py` 和 `skills/pc2android/README.md` 发生提交串味，因此提交前通过按 hunk 精准暂存与隔离索引树全量单测正面锁死。

## 二、编排四问

- **次序**：先完成 W1（`00.1 → 00.2 → 00.3` 逐叶 `leaf done` 落账），再解锁 W2（`01.1 → 01.2 → 01.3 → 01.4` 逐叶 `leaf done` 落账），最后执行 W3（F1–F4：结构/常数/闭环校验、独立只读终审、主 spec 同步核对、归档、按 hunk 拆分暂存并在隔离树跑通全量单测后提交推送）。
- **授权**：仅限本变更白名单（`localization_table.py`、`glossary.py`、`localization_adapters.py`、`rgss3_localization.py`、`pc2android.py` 翻译管线段、6 份翻译/术语测试、`AGENTS.md`、`skills/pc2android/README.md` 翻译段落、三份 `docs/` 翻译文档、三份主 spec 与本变更归档目录）；严禁触碰或提交 `zero-named-open-m1` 及其任何非翻译文件或 hunk。
- **凭据**：每叶由 `validate.sh leaf done` 实跑冻结单测并落入 `acceptance/ledger.tsv`；域级过 `sub` 与 `closure`；变更级过 `review`、`constants`、`verify ... f`、仓外离线金标/1,920 行/81 回归/两轮 SBS 盲评实测及隔离提交树全量 `unittest discover`。
- **释放**：用户已通过显式追问确认「为翻译优化补建并归档独立变更」与「仅提交并推送翻译优化改动」，F1–F3 全绿后直接执行 F4 归档与推送。

## 三、明细

- **派发单与合单判据**：
  - `D-W1`（`00-glossary-language-agnostic`：`00.1`、`00.2`、`00.3`）：覆盖 `localization_table.py`、`glossary.py` 与三份术语单测。
  - `D-W2`（`01-hymt3-v4-pipeline-docs`：`01.1`–`01.4`）：覆盖 `localization_adapters.py`、`rgss3_localization.py`、`pc2android.py` 翻译管线段、三份 HYMT3 单测与五份规则/策略/流程文档。
  - `D-F3-verify-r1`：首轮独立只读子代理依据 `acceptance/verification/envelope-r1.md` 产出 `acceptance/verification/round-1.md`（裁决不放行），定位 2 项硬阻断（r1 N1 `envelope-r1.md:5` 触发 `constants` `[K1]` 重复定义；r1 N2 本次变更新增测试与主 spec 混入仓外真实游戏原句/角色名/语料词条）与 4 项观察。
  - `D-F3-remediate`（Ω 裁定与修复）：r1 N1 成立 → 修正 `envelope-r1.md:5` 语法冲突并冻结无冲突的 `acceptance/verification/envelope-r2.md`；r1 N2 成立 → 全量替换为虚构中性合成样例并经 AST + 仓外缓存/词表交叉扫描确认零命中；观察 1 成立 → 对齐全部文档/规格表述为「单字连复与高占比叠字」；观察 2 成立 → 同步更新 `pc2android.py` 实验性 `en` 日志文案与 `docs/translation-pipeline.md:181`；观察 3 成立 → 修正 `proposal.md` 测试类名与本台账状态；观察 4（HEAD 既有更早提交的历史示例，非本次变更新增）登记保留不扩面。
  - `D-F3-verify-r2`：新开独立只读终审子代理依据 `acceptance/verification/envelope-r2.md`（附 SHA-256）复验全部四项不变量与 r1 根因关闭，产出 `acceptance/verification/round-2.md`。
- **真实路径与仓外实测说明**：
  - 单元测试经真实生产入口 `glossary.frequency_candidates`、`glossary.clean_with_model`、`glossary.build`、`localization_table.has_foreign_script`、`localization_adapters.requires_exact_newlines`、`pc2android.hymt3_structured_prompt`、`pc2android.prepare_hymt3_catalog` 与 `pc2android.run_hymt3_translation` 验证；
  - 仓外本地 Hy-MT3 1.8B 实测完成：两套离线金标（A 集 25,238 行 / 13 金标、B 集 8,307 行 / 11 金标）召回 1.000 且候选精度 0.2766 / 0.2157；81 条历史回归集 `unresolved=0, foreign_script=0`；1,920 行分层整批不可接受项 0；两轮 3 评委 SBS 盲评（640 题 `0.4508` → 630 题 `0.4875 [0.4283, 0.5433]`，A/A 1.000，κ=0.7958，3:0 `71:71`）。

## 四、台账

| 单号 | 叶 / 阶段 | 波 | 状态 | 凭据 | 备注 |
|---|---|---|---|---|---|
| S1-S4 | 顶层与双域规划建档 | S1-S4 | 完成 | 用户明示确认补建独立归档与仅提交翻译改动 | 严格隔离工作区 `zero-named-open-m1` |
| D-W1 | 00.1–00.3（零词表与正交性术语层） | W1 | 完成 | `acceptance/ledger.tsv`（00 域 3/3 exit 0） | 经 r1 脱敏整改后复跑 `leaf done` |
| D-W2 | 01.1–01.4（v4 翻译管线与实证文档） | W2 | 完成 | `acceptance/ledger.tsv`（01 域 4/4 exit 0） | 经 r1 脱敏与日志/文档整改后复跑 `leaf done` |
| D-F3-r1 | 独立终审第 1 轮与整改 | W3 | 关闭 | `acceptance/verification/round-1.md`（不放行）→ 2 阻断 + 3 观察已修、观察 4 登记 | 见第三节逐条裁定 |
| D-F3-r2 | 独立终审第 2 轮与全门禁 | W3 | 完成 | `acceptance/verification/round-2.md`（frontier 空、verdict 放行）+ `review`/`constants`/双域 `closure`/`verify f` 全 exit 0 | 66 项翻译单测与隔离索引树全量 673 项单测全绿 |
| F4 | 主 spec 核验、归档与白名单推送 | W3 | 完成 | 三份主 spec 同步一致；归档至 `openspec/changes/archive/2026-12-13-language-agnostic-translation-v4/` 并按 hunk 仅提交推送翻译白名单至 `origin/main` | `zero-named-open-m1` 及非翻译 hunk 原样保留于工作区 |

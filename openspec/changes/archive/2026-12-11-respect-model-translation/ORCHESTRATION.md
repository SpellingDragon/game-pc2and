# ORCHESTRATION: respect-model-translation

## 一、结论

本变更按 `00-glossary-no-hardcoding → 01-hymt3-pipeline-docs → F1–F4` 两域顺序推进，彻底清除翻译与术语链中的硬编码词表、称谓映射、停用词表、语义正则与后置改写，并落地批次流式原子落盘与 `[K1]`/`[K2]` 缓存隔离；当前最大风险是清理 B 类语义正则或重塑流式批处理循环时破坏既有语言门控、批失败回退统计或缓存断点恢复契约，均以冻结单测、变异击杀与独立审校正面锁死。

## 二、编排四问

- **次序**：S5 完成两域首日红测试（`C1`–`C9` 含直译症状锚 `C4`）与独立规划审校放行后进入 W1（`00.1 → 00.2 → 00.3`，同文件 `glossary.py` 严格串行）→ 启动门开启后进入 W2（`01.1 → 01.2 → 01.3 → 01.4`，同文件 `pc2android.py` 顺序推进后落盘文档）→ W3（F1–F4）。每叶落账即跑 `validate.sh wave` 驱动下一就绪叶。
- **授权**：`00-glossary-no-hardcoding` 白名单仅限 `skills/pc2android/scripts/glossary.py`、`tests/test_glossary_no_hardcoding.py`、`tests/test_glossary_strategy.py`、`tests/test_glossary_specificity.py`；`01-hymt3-pipeline-docs` 白名单仅限 `skills/pc2android/scripts/pc2android.py`（HYMT3 翻译段）、`tests/test_hymt3_respect_model.py`、`tests/test_hymt3_translation.py`、`tests/test_hymt3_language_gating.py`、`tests/test_hymt3_terms_pivot.py`、`AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md`、`docs/auto-translation.md`。严禁触碰 `openspec/changes/unsupported-engines/`、`requirements.txt`、在途 `kyuujin-out-w11` 进程及旧缓存文件；git commit 与 archive 归 Ω 且须获用户明示。
- **凭据**：每叶必须经 `validate.sh leaf done` 执行冻结 `python3 -m unittest` 命令并写入 `acceptance/ledger.tsv`；域级通过 `validate.sh sub` 与 `validate.sh closure`；变更级通过 `validate.sh review`、`constants`、`claims s5/f`（含红日志、require/forbid 与变异击杀）、`verify s5/f` 与全量 `python3 -m unittest discover tests`。
- **释放**：单叶完成并经 Ω 复验后立即消费等待表推进后继叶；法定停点（◉）：①遇到重大取向冲突或需求歧义待裁；②同类修复三振；③F3 完成待用户明示归档（转正三份主 spec + `openspec archive`）与提交。

## 三、明细

- **派发单与合单判据**：
  - `D-W1`（`00-glossary-no-hardcoding`：`00.1`、`00.2`、`00.3`）：共享核心写面 `skills/pc2android/scripts/glossary.py`，按前置链逐叶串行实现并通过 `leaf done` 落账，杜绝同文件并发写冲突。
  - `D-W2-code`（`01-hymt3-pipeline-docs`：`01.1`、`01.2`、`01.3`）：依赖 W1 启动门；共享核心写面 `skills/pc2android/scripts/pc2android.py` HYMT3 翻译管线段，按前置链逐叶串行实现并经 `leaf done` 落账。
  - `D-W2-docs`（`01-hymt3-pipeline-docs`：`01.4`）：依赖 `01.3`，同步落盘 `AGENTS.md`、`skills/pc2android/README.md`、`docs/glossary-strategy.md`、`docs/translation-pipeline.md`、`docs/auto-translation.md`。
- **等待表**：
  - 锁 `glossary.py`（`00.1–00.3` 完成后释放）→ 解锁 `01.1`（真实 E2E 串联无硬编码 `glossary.build`）与 `01.3`（消费 `[K1]` 缓存身份）。
  - 锁 `pc2android.py`（`01.1–01.3` 完成后释放）→ 解锁 `01.4`（文档与最终导出常数/行为对齐）。
- **真实路径说明**：
  - 全部测试经生产入口 `glossary.build`、`glossary.is_hint_term`、`prepare_hymt3_catalog`、`run_hymt3_translation`、`hymt3_acceptable`、`hymt3_translation_confidence` 真实执行（仅以确定性 HTTP/request 替身替代本地 llama-server 网络往返，不 mock `glossary.build` 串联路径，且对磁盘临时目录执行真实 `write_json_atomic` 原子写盘与中断重跑恢复验证）；模型推理与真机 APK 打包不在本次变更范围内（已在 S1 显式裁剪，不干扰在途 `kyuujin-out-w11`）。
- **审核包络模板（R41）**：
  - 每轮独立只读审校前在 `acceptance/verification/envelope-r<N>.md` 冻结五键（`changed`/`invariants`/`exclusions`/`probe-budget`/`stop`），审者为独立只读子代理且不携带历史假设，报告 `envelope` 指针附 `sha256=<hex>` 校验。

## 四、台账

| 单号 | 叶 / 阶段 | 波 | 状态 | 凭据 | 备注 |
|---|---|---|---|---|---|
| S1 | 需求澄清与症状三件 | S1 | 完成 | 用户确认：仅做翻译管线 OpenSpec、清硬编码+语义正则留格式/泄露/假名、纳入流式落盘、2 域中规模严格遵守 | 保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` |
| S2-S4 | 顶层与两域规划落档 | S2-S4 | 完成 | `review`/`constants`/`wave`/`closure`/`claims s5` exit 0 | 2 域 7 叶 9 承诺，C1–C9 首日全红 |
| S5-r1 | 独立只读审校 round-1 | S5 | 不放行→已返工 | `acceptance/verification/round-1.md`（包络 sha256=`0267565c292d`） | 发现 B1–B4 + 自评泄露单行防遮蔽 + O1–O5，已全部修正待 round-2 复审 |
| S5-r2 | 独立只读审校 round-2 | S5 | 放行 | `acceptance/verification/round-2.md`（包络 sha256=`69b690315739`），`validate.sh verify ... s5` exit 0 | frontier 空，B1–B4 关闭，O1–O5 均获处置，正式解锁 W1 |
| D-W1 | 00.1–00.3（术语层去硬编码） | W1 | 完成 | 3/3 叶经 `leaf done` 落账，`closure` 与 `test_glossary_*` 全绿 | 移除硬编码词表/称谓/停用表，升级 `CACHE_IDENTITY` 至 `[K1]` |
| D-W2-code | 01.1–01.3（翻译管线重构与流式落盘） | W2 | 完成 | 3/3 叶经 `leaf done` 落账，`test_hymt3_*` 全绿 | 移除后置改写与语义正则、保留语言门控护栏、升级 `[K2]` 与有界流式原子落盘 |
| D-W2-docs | 01.4（规则与管道文档同步） | W2 | 完成 | 叶 01.4 经 `leaf done` 落账，`closure` 与全量 660 条单测 `OK (skipped=38)` | 同步 `AGENTS.md`、`skills/pc2android/README.md` 及三份 `docs/*.md` |
| F1-F2 | 契约核对与全量门禁 | W3 | 完成 | `review`/`constants`/双域 `closure`/`claims f`（70 PASS，9/9 变异击杀）均 exit 0 | C1–C9 红日志、正反符号断言与回滚复现齐全 |
| F3-r3 | 独立只读终审 round-3 | W3 | 放行 | `acceptance/verification/round-3.md`（包络 sha256 `8d1cee7b67f0`），`validate.sh verify ... f` exit 0 | 六条不变量全过、frontier 空、verdict 放行；停于 F4 法定停点 ◉ 待用户明示 |
| F4 | 主 spec 转正、归档与白名单提交 | W3 | 完成 | 用户追问卡明示授权；已转正 `local-term-discovery` / `translation-defaults` / `glossary-pipeline-eval` 三份主 spec 并执行 `openspec archive respect-model-translation --yes` | 归档前全套门禁 exit 0；仅按本变更白名单提交，排除并行 `unsupported-engines` 脏文件 |

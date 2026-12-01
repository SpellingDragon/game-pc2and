# round-3

verifier: 独立只读语义审查代理（≠实施者、无历史上下文、不采信 Ω/实施/编排任何战报结论；除本报告外未改任何文件、未 commit；round-1/2 报告仅作「上轮两根因是否关闭」收敛核对，其余内容未作判断输入）
scope: r2 后增量（包络冻结，未扩面）：① krkr 报告 override_path 绝对化（krkr_localization.py 报告构造 + test_krkr_localization.py 断言改 name/is_absolute）② design.md D6 报告键语义表（override_path=绝对路径四引擎统一）③ 顶级 tasks.md 波次行编号 W2a/W2b/W3a/W3b 唯一化 ④ ORCHESTRATION.md r1/fix1/r2 处置记录 ⑤ acceptance/mutations/C9.diff + acceptance/red/C9.log 按新代码重生成。不变量全五条（①原始档案哈希不变 ②零钩子/无运行时翻译 JSON ③未命中条目字节保真 ④报告八键 ⑤四引擎编码承诺）继续有效并逐条复核。
inputs: design.md D6、skills/pc2android/scripts/krkr_localization.py、tests/test_krkr_localization.py、acceptance/claims.tsv、acceptance/mutations/C9.diff、acceptance/red/C9.log、tasks.md、ORCHESTRATION.md；旁证面 localization_dispatch.py、malie/reallive/siglus_localization.py 产物路径构造、tests/localization_fixtures.py、tests/test_localization_fixtures.py、changes/02-reallive/design.md（override_path 措辞溯源）
not-given: Ω 假设与各实施者战报未提供；round-1/2 报告仅作根因收敛核对；ORCHESTRATION.md 内裁决/战报句仅作契约面读取，其实测声称不采信
commands:
- `cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 -m unittest discover -s tests -v` → exit 0（Ran 148 tests in 16.1s OK）
- `CLAIMS_SRC=skills/pc2android/scripts bash ~/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/engine-localization-adapters f`（首跑未 cd 仓库根，validate.sh 目录校验拦下，操作方失误非仓库缺陷）→ exit 2（usage）
- 同命令以绝对路径重跑（CLAIMS_SRC=/…/skills/pc2android/scripts，change-dir 绝对）→ exit 0（C1–C21 六项全 PASS：命令与叶一致/非空转/点名用例在场/绿/红日志在档/变异击杀；C9 变异击杀含在内）
- C9 变异重放（shasum 记录 → `patch -p1 --dry-run` → `patch -p1` → `python3 -m unittest tests.test_krkr_localization -v` → `patch -R -p1` → shasum 比对）→ exit 1（变异态测试；各段退出码：dry-run 0 / patch 0 / test 1（FAILED failures=2，与 acceptance/red/C9.log 成色逐字一致：test_krkr_report_schema_complete `0 != 3`（test_krkr_localization.py:369）+ test_krkr_cross_encoding_partial_file_skipped `0 != 7`（:222））/ 还原 0 / shasum 前后均 3b46593338e9d1a13d98f3579c0ab407f9808fc6c52a43359854b60c49cc1a04（字节还原））
- crossread ×4（tests/localization_fixtures.py 构建覆盖产物 → `bash tests/crossread/run_crossread.sh 各引擎 覆盖产物路径`）→ exit 0（四引擎全过：krkr exit 0（.xp3）/ reallive exit 0（目录）/ malie exit 0（.pack）/ siglus exit 0（.pck））
audit-envelope: changed=override_path 语义统一+D6 键语义表+波次编号唯一化+编排台账+C9 证据重生成; invariants=五不变量全数复核; exclusions=qlie 内部/crysirror 树/性能/openspec 结构面（W2/W3 编号与 ORCHESTRATION 台账仅核包络项在场，未复跑 closure 结构账）; probe-budget=5（C9 重放 1 + crossread 4；全量测试与 claims 机判计机器检查不计探针）; stop=增量覆盖完成
frontier: 空
observations: 2 条，全部处置。
- O1（⚠️ 实测确认 + ❓边界推断）：D6「override_path=覆盖产物绝对路径（四引擎统一）」之「绝对」为条件断言，前提「game_root 为绝对路径」未写入冻结表。证据：四引擎产物路径均为 game_root 拼接构造且无 resolve()（krkr_localization.py:398-400/469、malie_localization.py:308-311、reallive_localization.py:887-889、siglus_localization.py:645+），localization_dispatch.localize_game 不做归一化——绝对性继承自 game_root，四引擎在这一点上确实统一（O3 漂移已收口：krkr 由相对游戏根改为与其余三者同构）。「绝对路径」措辞可溯源自 r2 前 02-reallive/design.md:25 域内冻结（「产物目录绝对路径」），本次系沿用并升格为四引擎口径，非本轮新造。相对 game_root 的反例仅在契约未禁的调用形态下可达（❓CLI 相对 --out → workdir/destination 相对，静态推断未实跑 CLI）；全部测试与生产常用路径实测/静态核对均为绝对 game_root，既有消费方（game_root / override_path 拼接习语、pc2android.py:3295 日志透传）不依赖无条件绝对性，无行为破坏。处置：登记为冻结表措辞精度项——补前提「game_root 绝对时为绝对路径」或四引擎报告构造处 resolve()（另行立案，非本包络义务）；不构成 C1–C21 或五不变量违约，不阻本判定。
- O2（⚠️ 实测确认）：override_path 绝对化使 tests/test_localization_fixtures.py:82 习语 `root / 'staged' / localization['override_path']` 失去约束力——pathlib 右操作数绝对时丢弃左操作数，该断言退化为「绝对路径处文件存在」，不再钉住「覆盖产物落在 root/staged 内」（旧行为在相对 override_path 下可拦「产物落错目录」，新行为放行）。断言结果不变（test_stage_crysirror_dispatches_non_qlie_engine 全量绿；stage_crysirror_game 以 destination=Path(destination)（pc2android.py:3231）为 game_root，测试传绝对路径，产物实落 staged）。处置：登记守卫弱化，建议改 `Path(override).resolve().is_relative_to((root/'staged').resolve())` 类断言回补（另行立案）；其余 `game_root / override_path` 习语（test_krkr_localization.py:94/108-113/160/183/199/375/380、test_localization_dispatch.py:52/54、test_localization_fixtures.py:33/43 及 localization_fixtures.py:131/153）对绝对路径语义保持（拼接结果即产物本身，reallive 场外兄弟目录情形同样正确），报告 schema 断言（localization_core.validate_report 非空串 + test_krkr_localization.py:373-375 name/is_absolute/is_file）随增量更新且全绿。
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=empty;observations=disposed
verdict: 放行

## 附录一：包络五项逐项核对

- ① override_path 绝对化：krkr_localization.py:459/469 `'override_path': str(pack_path)`（pack_path=game_root/<名><后缀>），由相对游戏根改绝对形态，与 malie/reallive/siglus 构造同构（四引擎一致）；语义影响见 O1/O2，无既有断言翻红。
- ② D6 报告键语义表（design.md:56）：`unmatched` 四引擎口径（krkr 含被跳过文件全单元——与 krkr_localization.py:437-441 docstring 逐字同义；reallive=未写入 catalog 源——与 changes/02-reallive/design.md:25 对齐；malie/siglus 口径在场）、`override_path` 绝对路径四引擎统一、「键集跨引擎统一，语义按此表逐引擎钉死」。r2 O3 缺口以冻结收口；措辞前提缺失见 O1。
- ③ tasks.md 波次编号：mermaid 节点与波次行 W1/W2a/W2b/W3a/W3b（tasks.md:10-13/26-29）唯一，r2 所记 leaf_id 重复（W2/W3）在顶级行编号层面已消解（结构账复跑属排除面，未复验）。
- ④ ORCHESTRATION.md：r1（:35）、fix1（:36-38）、r2 处置（:40）、r1 处置记录（:42）均在场；战报句不入判定。注记：r1 处置记录文本位于 r2 处置记录之后（行序倒置），仅台账编排瑕疵，不影响在场性。
- ⑤ C9 证据重生成：C9.diff hunk `@@ -465,7 +465,7 @@` 上下文含新代码 `'override_path': str(pack_path),`，与当前报告构造对齐；重放三性（可应用/击杀/字节还原）实测通过（见 commands 第 4 条）；red/C9.log 与重放红形逐字一致（含行号 369/222 与新测试代码对齐）。

## 附录二：不变量与上轮两根因收敛核对

- ①原始档案哈希不变：全量绿含四引擎负锚（test_krkr_original_hash_changed_rejected 等），C9 变异重放后文件字节还原实证。②零钩子/无运行时翻译 JSON：test_no_runtime_translation_layer + test_localization_symptom（写集+JSON 侧车守卫）全绿，claims C5 forbid 机判 PASS。③未命中条目字节保真：test_krkr_extract_preserves_unmatched_bytes / test_krkr_unmatched_text_preserved / test_krkr_cross_encoding_partial_file_skipped 全绿。④报告八键：test_krkr_report_schema_complete 断言 set(report)==REPORT_KEYS（localization_core 冻结八键）双对齐全绿。⑤四引擎编码承诺：assert_report_schema 编码断言随全量绿。
- B1（未命中字节保真）= closed：测试咬字节面保持在档且全绿，C6/C10 变异击杀经 claims 机判 PASS（exit 0 覆盖全 21 行）。B2（零钩子断言面）= closed：行为断言面（哈希守卫+added 写集+JSON 侧车扫描）保持在档且全绿，forbid 机判 PASS。两根因在本增量（override_path 语义/C9 证据）下无回退路径——增量未触碰提取/改写/守卫代码，仅报告 override_path 字段形态与对应断言。

# round-3
verifier: 独立只读语义审查代理（round-3 收敛轮；≠实施者；只读；不接受实施者摘要与往轮结论，只凭本轮可复跑证据判定）
scope: round-2 frontier 6 项逐项复核；本轮修复声明（D6 schema/capture 口径/D1 映射/cargo `--` 分隔/C34/03.4 红态）逐项取证；回归面为本轮触碰面全部文件（变更目录规划/验收文本 ×全部；tests/engine_acceptance/{run_probe.py,test_harness.py,check_pr_scope.sh,test_check_pr_scope.py}；tests/test_pc2android_qlie_patch_backport.py；引擎树 crates/crysirror-qlie/src/adapter/{render.rs,save_state.rs,adapter.rs} 只读与红矩阵实跑）；不变量 IMOSAVE110 格式不变 / 他引擎 crates 零变更 / 零调试探针 / 01.1 切片红转绿证据链。
inputs: 上述文本与代码；acceptance/claims.tsv、red/C3.log、green/C3-slice.log、六域 closure.tsv/derived.tsv；validate.sh/claims.py/verify.py/closure.py；引擎 release 构建与 /tmp/round3-cargo.log、/tmp/round3-01.1.log、/tmp/round3-green.log、/tmp/round3-backport.log（本轮产物）；/tmp/qlie-run1 与 release 二进制（只读复跑）。
not-given: 实施者本轮修复摘要不作为依据（仅作待验对象）；round-2 判定不复用（本轮全部重跑）；未运行 L3 模拟器/真机与 05 提交面；/tmp 历史日志内容不在审计范围。
commands:
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening → exit 0（107 PASS / 0 FAIL）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/00-harness → exit 0（14 PASS）
- bash 同脚本 validate.sh sub .../changes/01-presentation → exit 0（14 PASS）
- bash 同脚本 validate.sh sub .../changes/02-save-restore → exit 0（14 PASS）
- bash 同脚本 validate.sh sub .../changes/03-pacing → exit 0（14 PASS）
- bash 同脚本 validate.sh sub .../changes/04-determinism → exit 0（14 PASS）
- bash 同脚本 validate.sh sub .../changes/05-submission → exit 0（14 PASS）
- bash 同脚本 validate.sh sub/orch /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening → exit 0（92 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/00-harness → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/01-presentation → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/02-save-restore → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/03-pacing → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/04-determinism → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/05-submission → exit 0（0 FAIL）
- bash 同脚本 validate.sh claims /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening s5 → exit 0（C3 实跑红，其余 pending→叶全 PASS 至 C34）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 -m unittest tests.engine_acceptance.test_check_pr_scope -v → exit 0（Ran 3 tests, OK, 0.373s：nonempty/allows_in_scope/rejects_other_engines）
- cd /Users/pengweiye/.pc2android/crysirror && PATH 内置 1.95.0-aarch64-apple-darwin 工具链 cargo test --release -p crysirror-qlie --features runtime --lib -- hardening_ → exit 101（running 23；3 passed / 20 failed；20 处全部为测试体内断言 panic：adapter.rs:1536/1542、render.rs:2166/2172/2179/2196/2206、save_state.rs:1164-1250；无编译错、无夹具错）
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib -- test_hardening_volume_fill_geometry test_hardening_bar_fill_zero_and_full test_hardening_presentation_reopen_consistent（01.1 字面命令）→ exit 0（3 passed；双横线多过滤器形态可执行）
- cd /Users/pengweiye/.pc2android/crysirror && grep -rn -E "CRYSIRROR_QLIE_DEBUG|QLIE-DEBUG" --exclude-dir=target --exclude-dir=.git . → 0 命中，grep exit 1（rg 同词 exit 1）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && PYTHONDONTWRITEBYTECODE=1 python3 反例探针（三例 report：windows [0-2]+rebuild None；windows [0-2]+rebuild [0,50]；windows 空+rebuild [0,5]）→ exit 0（输出 True / True / False，前两例与 D6 冻结语义相反）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && bash tests/engine_acceptance/check_pr_scope.sh → exit 1（scope gate: empty diff against origin/main）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && PR_BASE_REF=3d9c82a bash tests/engine_acceptance/check_pr_scope.sh → exit 1（scope gate: empty diff against 3d9c82a）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed.test_config_volume_fill_progress -v → exit 0（Ran 1 test, OK, 51.395s，01.1 切片绿锚本轮独立复跑）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_pc2android_qlie_patch_backport -v → exit 1（Ran 4, failures=2 errors=2；NotImplementedError ×3 + docs FAIL ×1，W5 设计内红，与 round-2 同态）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 tests/engine_acceptance/run_probe.py --binary /nonexistent --game /tmp/qlie-run1 --scenario nonsense --out /tmp/probe-x → exit 2（argparse invalid choice，stderr 无 "unknown scenario"）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && grep -rn "RUST_LOG" tests/engine_acceptance/*.py → exit 1（0 命中；报告帧字段全部由 PNG 计算）
- 文件归属核验：引擎树 ls -la 各文件 mtime（audio Nov30 / desktop Dec1 / adapter.rs 16:56 / save_state.rs 16:53 / render.rs 17:37=本轮）；00-harness/design.md mtime 16:29（本轮未动）→ exit 0（命令均以 ls/git/awk 组合执行，exit 0）
audit-envelope: changed=round-2 frontier 6 项复核+本轮修复面（run_probe.py、check_pr_scope.sh、test_check_pr_scope.py、顶层 design.md/tasks.md、01-05 tasks.md、render.rs 桩）全部取证并回归核验;invariants=IMOSAVE110 本轮未触碰 save_state.rs（mtime 16:53，格式面无变更）/ 他引擎 crates 本轮零变更（audio Nov30、desktop Dec1）/ grep 探针 0（scoped grep exit 1；rg exit 1）/ 01.1 切片红 2px 行为红与绿 OK 50.324s 在档且本轮复跑 51.395s OK;exclusions=游戏画面观感与 /tmp 历史日志内容；L3 装机与 05 提交面不判;probe-budget=2/项（实际：frontier1 用 1（语义反例）、frontier4 用 1（字面命令）、frontier5 用 2（unittest+C34 脚本双形态）、frontier6 用 1（红矩阵）、frontier2 用 1（RUST_LOG grep）；未超）;stop=6 项全部给出关闭或未关闭证据、修复回归面核验、机判 8 条全跑、slice 证据链复核完成
frontier: 非空（6 项复核：2 项未关闭、4 项关闭；逐条见下）
1. [D6 冻结接口|未关闭（部分）] mean 与 rebuild_window 字段已入 schema（design.md:62；run_probe.py:233-238/305-306），但 semantic 与实现仍分歧：D6 冻结语义为「rebuild_window 存在且 cover 稳定窗时长 ≥ rebuild_window 时长」，而 run_probe.py:348-349 仍为 any(end-start>=2)，完全不读 rebuild_window；两场景产出的 rebuild_window 恒 null（无生产者）。反例实证：{windows:[{0,2}],rebuild_window:None} → True（按 D6 应为 False）；{windows:[{0,2}],rebuild_window:{0,50}} → True（稳定窗 2 帧 < 重建窗 50 帧，按 D6 应为 False）。该函数为 D6 冻结模块 API（改=重开），文档语义与代码不一致、且无测试钉住新语义（test_load_window_no_black 在 probe() 即 ProbeUnavailable，触不到该函数）。关闭项：windows.mean 字段已产出（config-volume 实跑绿锚通过）。
2. [机判口径|未关闭（部分）] D6（design.md:62）与 D7（design.md:70）已改写为「黑帧/稳定窗/fill_progress 由 harness 固定内部采样节奏截帧计算，不接受外部环境覆盖」；代码侧该项自立：run_probe.py:173-174 以 env 覆写自设 CRYSIRROR_HEADLESS_CAPTURE_EVERY（外部值不可生效），fill_progress/black_frames/windows 全部由 PNG 计算（:197-239、:297-308），harness 无任何 RUST_LOG 解析（grep exit 1）。但 changes/00-harness/design.md:5 未动（mtime 16:29），原文仍为「报告字段由进程内插桩（RUST_LOG 结构化行）产出；CRYSIRROR_HEADLESS_CAPTURE_EVERY 仅用于人工目检 PNG，不参与机判」——与 D6/D7 互斥、与代码相反。round-2 引用的矛盾源之一原样保留，文档面矛盾未消。
3. [D1 审计映射|关闭] design.md:17-24 已改为叶/锚粒度并逐项核对：B4→02.4（02 tasks「generator 内容重放+绑定对象层」）、B5→02.6（id 稳定序）、C2→03.2（persist_system_data 并入卸载）、D1–D3→03.4（dirty-tracking；锚 test_hardening_idle_frames_skip_rebuild 实存且红）、E2→02.5（cover 顶端权威）、E5→03.6（system input reset）、E4→B0（proposal.md:18 pending_system_button 属基线）；原七处 Cn 错配全部消失。残留观察 12（「03 域仅审计注记」在 03 域无对应文本）。
4. [验证命令可执行|关闭] grep 全部 cargo 命令：六个 tasks 文件中带过滤器的命令均具 `--` 分隔（含 03 α⁺ 双过滤器形态）；仅 04.4 无过滤全量 L1（域收口，非多 TESTNAME 形态）与 design.md:55 通用行。01.1 字面命令实跑 exit 0（3 passed），04 域过滤器 hardening_determinism_tests 经引擎树实证为真实模块（adapter.rs:1524），非空转。
5. [C34 锚|关闭] tests/engine_acceptance/test_check_pr_scope.py 新增，test_check_pr_scope_nonempty 在场（:36）；unittest 三测全绿（exit 0）；check_pr_scope.sh:11-15 空 diff 判 exit 1，本轮两形态实测 exit 1（origin/main 与 PR_BASE_REF=3d9c82a）；05 tasks 05.3 验证改为产出该测试的 unittest 模块（有产出叶；claims C34→05.3 s5 PASS）。残留观察 13（05 α⁻ 行命令只跑 TestIdempotent，不执行该锚；05 design α⁻ 未列）。
6. [03.4 先红|关闭] render.rs:2146-2154 桩已置恒 0/恒 true；红矩阵实跑 3 passed / 20 failed，两锚分别红在 render.rs:2196（assertion `left != right` failed, left: 0）与 :2206（input change must move the fingerprint, left: 0），全部失败为测试体内断言而非编译错；唯一绿=01.1 fill 三锚（字面命令 exit 0 交叉实证）。生产引用仍为 0（update() :1574 未调用指纹），属 03.4 转绿时接线义务（设计内，非本轮缺陷）。
observations: 15 项（round-2 结转 11 项逐条判状态 + 本轮新增 4 项）
1. claims C3 命令（claims.tsv:4「python3 -m unittest tests.engine_acceptance.test_harness -v」）与 00.3 叶验证（00 tasks:5 带 .TestSymptomAnchorsRed）仍不一致 → 未关闭。claims.py:117-126 F 阶段按「叶 verify 子串 ∈ claims command」判定，现文将判 C3 失败。
2. C3 仅绑 1/4 症状锚；02.7/03.5 任务行仍未点名 test_load_window_no_black / test_load_restores_object_set / test_save_blocking_budget（成对证据仅 00 spec C3 文本）→ 未关闭。
3. ORCHESTRATION.md:30 slice 行未按 00 design:10 标注红日志来源（「基线 capture」/「首日实测」）→ 未关闭。
4. 05 proposal.md:8「不改既有 QLIE 补丁函数语义（新函数独立）」与 D6（design.md:65）/C8「presentation 必须取代 collision_placeholder 全幅 AABB fail-open」仍文字矛盾 → 未关闭。
5. check_pr_scope.sh 白名单仍为路径级整文件放行（layer.rs/ui.rs 任意改），C34 内容级口径（仅新增可选字段/常量）无机判；C32 锚 test_hardening_snapshot_nesting_observed 仍未产出（引擎树 23 个 hardening_ 锚无此名；计划内）→ 未关闭。
6. 叶级 closure 行覆盖不全：01.2/01.5、02.2/02.3、03.1/03.3/03.6、04.3 等触生产文件的叶无 closure 行（六域 closure 全 PASS 依赖该缺口不被检查）→ 未关闭。
7. run_probe CLI 未知 scenario 仍走 argparse invalid choice（实测 exit 2，stderr 无 "unknown scenario"，C1 Scenario 字面未满足；模块 API 满足）；ProbeUnavailable 文案（run_probe.py:332）仍列 config-scroll: 01.5（已实现）→ 未关闭。
8. 00-harness 仍无 acceptance/{closure,derived}.tsv（closure 以「无产品叶」通过）→ 未关闭（机制可接受，语义缺口在账）。
9. acceptance/measurements/ 未落地、SAVE_BLOCKING_BUDGET_MS 仍 None（run_probe.py:23）、TestBaselines 类缺失（AST 实证 test_harness.py 仅 TestTracks/TestProbe/TestSymptomAnchorsRed）→ 未关闭（00.4 待办）。
10. 01.1 切片证据链 → 关闭。red/C3.log 为行为红（AssertionError: expect 263/113/376px vs actual 2px，Ran 1 test FAILED）；green/C3-slice.log OK 50.324s；本轮独立复跑 51.395s OK。
11. 05 桩未接线、backport 设计内红 → 未关闭（本轮实跑 exit 1，failures=2 errors=2，NotImplementedError「bodies land in 05.1a」×3 + docs FAIL ×1，与 round-2 同态；文件 mtime 16:53 未动）。
12. （新）D1 映射句「E4 → B0 基线（...03 域仅审计注记...）」中「03 域仅审计注记」在 changes/03-pacing 全目录 grep E4/pending_system_button/审计注记 0 命中；若按字面要求该注记落 03 域文本则缺，若视为 D1 行自身即为注记则可接受——契约级歧义，建议改句消歧 → 未关闭（低）。
13. （新）05 tasks α⁻ 行列出三个锚（含 test_check_pr_scope_nonempty），但该行验证命令只跑 tests.test_pc2android_qlie_patch_backport.TestIdempotent，不执行 C34 锚；05 design:14 α⁻ 列表也无该锚（design mtime 16:34 未随 tasks 更新）。C34 叶级覆盖由 05.3 承担、claims s5 通过，但 α⁻ 冻结面存在「点名不执行」→ 未关闭（低）。
14. （新）C1 spec（00 spec:5）report.json 字段清单未含本轮新增的 rebuild_window（与 D6 design.md:62 不同步）→ 未关闭（低，D6 为 schema 权威）。
15. （新）D6 措辞「采样节奏由 harness 内部固定常量决定」与代码形态（capture_every=50 以字面实参传入 run_headless，无模块级常量；外部 env 覆写已被 :173-174 阻断，行为等价）为措辞级差异 → 未关闭（低，随 frontier 2 一并修文案即可）。
convergence: envelope-covered=yes;prior-root-causes=open;frontier=non-empty;observations=open
verdict: 不放行（具名清单：frontier 1 D6 冻结接口——has_stable_cover_window 未按 D6 语义实现且 rebuild_window 无生产者，反例 True/True 实证；frontier 2 机判口径——00-harness/design.md:5 仍称 RUST_LOG 插桩产出报告、capture_every 不参与机判，与 D6/D7 及 run_probe.py 实现互斥。其余 4 项关闭证据见上；观察 1-15 处置如上）

## 本轮修复逐项取证（对照指令摘要，勿信，均重跑）

1) D6 schema：windows.mean 已在 run_probe.py:234-235 产出（config-volume 实跑通过）；rebuild_window 字段在两场景报告恒 null（:238/:306）；D6 语义文本在 design.md:62。判定：字段面关闭、语义面未关闭（见 frontier 1）。
2) D1 映射：逐项对上叶/锚（见 frontier 3），无 Cn 错配残留。
3) cargo `--`：六 tasks 文件 grep 全覆盖；01.1 字面命令 exit 0；04 过滤器为真实模块名。
4) C34：脚本空 diff exit 1（两形态实证）；测试三绿；05.3 叶产出；claims C34 s5 PASS。
5) 03.4 红态：桩恒 0/恒 true 实证；两锚红于测试体断言；红矩阵 3 passed/20 failed 且唯一绿=01.1 三锚（与指令预期一致）。

## 回归面结论

- 本轮修复未引入行为回归：01.1 三锚仍绿（字面命令实跑）、切片绿锚复跑 OK、claims s5/closure 六域/review/sub 全部 exit 0、检查 107 PASS 无 FAIL。
- 引擎树归属：本轮仅 render.rs（mtime 17:37）变化；adapter.rs/save_state.rs 为更早轮次产物（16:56/16:53）；audio/desktop/scene 等非本变更新增文件 mtime 均早于本轮——他引擎 crates 零变更成立；IMOSAVE110 面本轮未被触碰。
- 新面：test_check_pr_scope.py 仅在 tempdir 内建仓库、无仓内副作用；check_pr_scope.sh 空 diff exit 1 无仓内调用方依赖旧 exit 0（05.3 已同步改命令）。
- 未能关闭的两项均为文档/实现一致性缺陷，不是引擎行为回归；但其性质为「冻结接口名不副实」与「验收口径文档互斥」，按包络规则维持不放行。

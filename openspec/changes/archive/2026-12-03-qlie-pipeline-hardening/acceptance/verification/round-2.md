# round-2
verifier: 独立只读语义审查代理（round-2；≠实施者；只读；不接受任何他人结论，只凭可复跑证据判定）
scope: qlie-pipeline-hardening 全部规划/验收文本（顶层 proposal/design/tasks/ORCHESTRATION/specs；六域 proposal/design/tasks/specs；五域 acceptance/closure.tsv 与 derived.tsv；acceptance/claims.tsv、red/C3.log、green/C3-slice.log）；仓内 tests/engine_acceptance/{run_probe.py,test_harness.py,check_pr_scope.sh} 与 tests/test_pc2android_qlie_patch_backport.py；引擎树只读代码（render.rs/save_state.rs/adapter.rs/layer.rs/generator.rs）与红矩阵实跑；C1–C34 逐条、round-1 的 9 blocker 与 10 观察项逐条复核。
inputs: 上述文本与代码；/tmp/qlie-systemic-audit.md；/tmp/qlie-issues-final-report.md；/tmp/qlie-fix-save-state.patch；/tmp/green-fill-002200.png（目检）；validate.sh/claims.py/closure.py/verify.py；引擎 release 二进制与工作树（只读）。
not-given: Ω 实施结论与往轮假设一律不作为依据（round-1 报告仅作复核对象）；未运行 L3（模拟器/真机）与 05 提交面。
commands:
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening → exit 0（107 PASS / 0 FAIL）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/00-harness → exit 0（14 PASS）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/01-presentation → exit 0（14 PASS）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/02-save-restore → exit 0（14 PASS）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/03-pacing → exit 0（14 PASS）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/04-determinism → exit 0（14 PASS）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/05-submission → exit 0（14 PASS）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh sub/orch /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening → exit 0（92 PASS）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/00-harness → exit 0（无产品叶，账项全 PASS）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/01-presentation → exit 0（derived 登记 2）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/02-save-restore → exit 0（产品叶覆盖 1，derived 登记 1）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/03-pacing → exit 0（derived 登记 1）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/04-determinism → exit 0（无产品叶，账项全 PASS）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/05-submission → exit 0（derived 登记 1）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening s5 → exit 0（C3 实跑红 exit=1，其余 pending→叶全 PASS）
- grep -rn "CRYSIRROR_QLIE_DEBUG|QLIE-DEBUG" /Users/pengweiye/.pc2android/crysirror → 0 命中，grep exit 1
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib hardening_ → exit 101（5 passed / 18 failed；18 处全部为测试体内断言 panic：save_state.rs:1164-1250、adapter.rs:1536/1542、render.rs:2164/2170/2177；无编译错误、无夹具错误）
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib test_hardening_volume_fill_geometry test_hardening_bar_fill_zero_and_full（01.1 任务行字面形态）→ exit 1（cargo: error: unexpected argument 'test_hardening_bar_fill_zero_and_full' found）
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib -- test_hardening_volume_fill_geometry test_hardening_bar_fill_zero_and_full test_hardening_presentation_reopen_consistent → exit 0（3 passed，证明 `--` 形态可用）
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib hardening_presentation -- --list → exit 0（6 tests，过滤非空转）
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib hardening_save_restore_tests -- --list → exit 0（9 tests）
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib hardening_pacing_tests -- --list → exit 0（4 tests）
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib hardening_determinism -- --list → exit 0（4 tests）
- cd /Users/pengweiye/.pc2android/crysirror && cargo test --release -p crysirror-qlie --features runtime --lib hardening_determinism_rng_tests -- --list → exit 0（2 tests）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed.test_config_volume_fill_progress -v → exit 0（Ran 1 test, OK, 50.668s，绿）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 -m unittest tests.test_pc2android_qlie_patch_backport -v → exit 1（2 failures + 2 errors；W5 设计内红）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 tests/engine_acceptance/run_probe.py --binary /nonexistent --game /tmp/qlie-run1 --scenario nonsense --out /tmp/probe-x → exit 2（argparse invalid choice，stderr 不含 unknown scenario）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 tests/engine_acceptance/run_probe.py --binary /nonexistent --game /nonexistent-game --scenario config-volume --out /tmp/probe-x → exit 1（stderr: game directory not found）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && bash tests/engine_acceptance/check_pr_scope.sh → exit 0（空 diff 放行）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && PR_BASE_REF=3d9c82a bash tests/engine_acceptance/check_pr_scope.sh → exit 0（空 diff 亦放行）
- grep -n "frame_input_fingerprint|should_rebuild" /Users/pengweiye/.pc2android/crysirror/crates/crysirror-qlie/src/adapter/render.rs → 仅 render.rs:2146-2152 定义与 2183-2204 测试模块命中；生产调用 0（独立 grep 生产段 exit 1）
- python3 锚名逐字符对照脚本（六域 closure.tsv 全部锚 × 引擎树 fn 声明 + 仓内测试）→ exit 0（33 个 Rust 锚各唯一命中 1 次；05 三个 Python 锚在 test_pc2android_qlie_patch_backport.py 在场）
audit-envelope: changed=规划/验收文本+仓内 harness 与 backport 测试+引擎树只读符号与红矩阵实跑;invariants=IMOSAVE110 字节兼容/其他引擎零行为变更/调试探针零入库/三症状直译锚可判定;exclusions=引擎实现最终语义、渲染器性能、上游仓库治理、L3 装机边界;probe-budget=2/claim;stop=round-1 全部项与 C27–C34/closure/红矩阵/D6/05 桩/layer 常量/白名单面复核完成
frontier: 非空（6 项，逐条见下）
1. [D6 冻结接口不足] report.json 的 windows 条目缺 D6 声明的 mean 字段，且 has_stable_cover_window 无法表达 D8「cover 稳定窗 ≥ 重建窗时长」：run_probe.py:233-236 只产出 {start,end,digest}，报告无「重建窗」通道；run_probe.py:345-346 仅要求存在 end 减 start ≥ 2 的窗，而该差按帧号计算、随 capture_every 采样间隔变化（间隔 1 时 2 帧窗判 False，间隔 50 时同一窗判 True）。最小反例：load-window 先出现 2 帧同 digest 窗、随后重建窗更长时 has_stable_cover_window 仍 True，test_load_window_no_black 绿而 D8 判据未满足；按 D6 schema 读 window["mean"] 直接 KeyError。
2. [机判口径] 机判依赖 CRYSIRROR_HEADLESS_CAPTURE_EVERY 采样 PNG，与 D6（design.md:61）及 00 design（line 5）「报告字段由进程内插桩（RUST_LOG 结构化行）产出；capture_every 仅人工目检、不参与机判」及 D7 禁开关依赖直接矛盾：run_probe.py:174 导出该开关并以 PNG 计算 fill_progress/black_frames/windows，代码中不存在任何 RUST_LOG 解析。最小反例：把采样间隔改为 1000，black_frames/稳定窗全变而引擎未动；关闭采样则报告无帧、断言 KeyError（round-1 观察 10 未关闭）。
3. [D1 审计映射错配] D1「审计覆盖映射」（design.md:15-24）多处 Cn 与声明内容不符：B4→C13（C13=读档事务化；generator 绑定属 C11/C12）、B5→C16（C16=域收口；id 稳定序属 C14）、C2→C18（C18=静止帧跳过重建；system_data 卸载属 C17）、D1–D3→C19（C19=阻塞预算；dirty 属 C18）、E2→C15（C15=格式不变量；cover z 无任何 Cn 承接）、E5 叶标 03.5（C31 叶为 03.6）、E4「03 域加审计锚」在 03 域 tasks/design/spec 均不存在。最小反例：按映射修审计 D1，其声明落 C19 而 03 spec C19 文本是「save/load 阻塞预算」；C18 的 dirty 要求反而无人认领，覆盖映射自证。
4. [任务验证命令不可执行] 多个叶的验证命令以多 TESTNAME 位置参数书写，cargo 直接报错：01 tasks 01.1/01.3/01.4、01 α⁺ 行、03 α⁺ 行。最小反例：实跑 01.1 字面命令 exit 1（cargo: error: unexpected argument 'test_hardening_bar_fill_zero_and_full' found）；改为 `-- 名1 名2 …` 后 exit 0（3 passed 实证）。按现文派发，叶永远无法通过自身门禁。
5. [C34 锚无产出叶] test_check_pr_scope_nonempty 只在 claims C34、05 tasks α⁻、05 spec C34 三处被点名，全仓无该测试、无叶产它（05.3 验证只跑 bash check_pr_scope.sh）；且 check_pr_scope.sh 对空 diff 实测 exit 0（默认与 PR_BASE_REF=3d9c82a 两次），与 05 design（line 8）「gh pr list 空结果必须视为失败（非 exit 0 通过）」不符。最小反例：HEAD 与 BASE 同提交（现状），脚本 exit 0、「非空」判据缺位，C34 在 F 阶段无法凑出点名用例。
6. [锚强度/先红] 03.4 的两锚在红矩阵中已绿（test_hardening_idle_frames_skip_rebuild / test_hardening_idle_cache_invalidates_on_change），但其被测函数 frame_input_fingerprint/should_rebuild 生产引用为 0（仅 render.rs:2146-2152 定义 + 2183-2204 测试；update() 不调用，测试内 `let _ = update` 仅名字引用）。最小反例：现树两测绿而每帧仍全量重建；03.4 无红可转，claims C18 可在 dirty-tracking 未落地时凭纯函数断言转绿（结构自证）。
observations: 11 项（逐条见下）
1. claims C3 命令「python3 -m unittest tests.engine_acceptance.test_harness -v」与 00.3 叶验证「…test_harness.TestSymptomAnchorsRed -v」不一致；claims.py F 阶段「命令与叶一致」按子串判定，将判 C3 失败，需在 F 前对齐（建议 claims 行改用叶命令或叶行改用文件形式）。
2. C3 test 列只绑 test_config_volume_fill_progress（1/4 症状锚）；其余三锚的「基线行为红→当前绿」成对证据只在 00 spec C3 文本，02.7/03.5 任务行与 claims 均无绑定（round-1 观察 9 部分未关闭）。
3. ORCHESTRATION 台账 slice 行未按 00 design（line 10）要求标注红日志来源（「基线 capture」或「首日实测」），C3.log 来源仅可从文件时间与红值 2px 推断。
4. 05 proposal（line 8）「不改既有 QLIE 补丁函数语义（新函数独立）」与 D6（line 64）/C8/05 design（line 6）「presentation 必须取代 collision_placeholder 注入的全幅 AABB fail-open」文字矛盾；操作契约明确，建议 proposal 补例外句以免派发按总句执行。
5. check_pr_scope.sh 白名单为路径级整文件放行（layer.rs/ui.rs 任意改），C34「新增可选字段/常量」的内容级约束无机判；C32 锚 test_hardening_snapshot_nesting_observed 尚未存在，layer.rs 3→8 当前仅有注释理由（D6 明文授权在案，属计划内）。
6. closure 六域 exit 0、33 个 Rust 锚逐字符唯一（脚本实证）；但 01.2/01.5、02.2/02.3、03.3/03.6、04.1（部分）/04.3 等触生产文件的叶无 closure 行——产品叶判定依赖任务行写路径，01/03/04 任务行基本不写路径，账目绿系声明面结果，非覆盖完备证明。
7. run_probe CLI 对未知 scenario 走 argparse「invalid choice」（exit 2），不满足 C1 Scenario 字面「stderr 含 unknown scenario」（模块 API probe() 满足，TestProbe 测的是模块函数）；ProbeUnavailable 文案（run_probe.py:327-329）仍把 config-scroll 列为待 01.5（实际已实现）。
8. 00-harness 仍无 acceptance/{closure,derived}.tsv；closure 因「无产品叶」通过（00.5 runtime_evidence.py 位于 tests/ 按测试支撑处理，可接受，但若 00.5 升为产线工具则须补账）。
9. acceptance/measurements/ 目录与 SAVE_BLOCKING_BUDGET_MS（现为 None）未落地、TestBaselines 类未出现（00.4 待办）；00 design「文件内四类并存」当前三类（TestTracks/TestProbe/TestSymptomAnchorsRed）。
10. 01.1 切片证据链齐备：acceptance/green/C3-slice.log（Ran 1 test OK 50.324s）；/tmp/green-fill-002200.png 目检六行 70/50/100/100/50/80 按值渲染；acceptance/red/C3.log 为行为红（expect 263/113/376px vs actual 2px），非导入错误。
11. 05 桩与 ensure 未接线符合设计：四函数显式 NotImplementedError（pc2android.py:1201-1223），ensure_crysirror_source（pc2android.py:1348）未调用任一新函数；backport 测试现态 exit 1（2 failures + 2 errors）为 W5 设计内红，且测试字面引用四函数与四 marker 常量。
convergence: envelope-covered=yes;prior-root-causes=open;frontier=non-empty;observations=open
verdict: 不放行（具名清单：frontier 1 D6 windows.mean 缺字段与 cover 窗判据不可表达；frontier 2 机判依赖 capture 开关与 D6/D7 措辞冲突；frontier 3 D1 审计映射 C 编号错配；frontier 4 多 TESTNAME 验证命令不可执行；frontier 5 test_check_pr_scope_nonempty 无产出叶且空 diff 放行；frontier 6 03.4 先红缺失/锚强度不足）

## round-1 blocker 逐条处置（9 项）

1. [症状锚可判定] config-volume 不可达 → **关闭**。run_probe.py:190-239 已实现 config-volume 轨（先滚动列表再逐行点击设值）；green/C3-slice.log 实跑 OK（Ran 1 test, 50.324s，本轮复跑 50.668s）；/tmp/green-fill-002200.png 目检六行按值渲染；红证据 acceptance/red/C3.log 为行为红（263/113/376px 期望 vs 2px 实测）。
2. [症状锚可判定] D6 报告缺 blocking_frames/object-set/模块 API → **关闭**。run_probe.py:226-239 与 296-306 每场景均含 blocking_frames 与 object_set；模块 API probe:317、assert_fill_progress:332、has_stable_cover_window:345、object_set_superset:349、SAVE_BLOCKING_BUDGET_MS:23 齐备。新见 windows 缺 mean 单列 frontier 1。
3. [症状锚可判定] C3 四锚全红不可判 → **关闭（口径改写并留痕）**。00 spec C3（spec.md:25）改为分层红：config-volume 行为红在档，其余三锚 ProbeUnavailable 具名占位并在 02.7/03.5 补成对证据；TestSymptomAnchorsRed 类已存在（test_harness.py:61）且本轮实跑确实被判红；红日志为 AssertionError 行为红。残留：成对证据无叶级绑定（观察 2）。
4. [IMOSAVE110] C15 无测试锚 → **关闭（计划面）**。02 spec C15 点名 test_hardening_save_format_stable；02 tasks.md:3（02.1）同叶冻结；claims C15 绑定 test 名；引擎测试待 02.1 产出（设计内红）。
5. [其他引擎零行为变更] 无声明 → **关闭（计划面）**。05 spec C34 + check_pr_scope.sh:14-25 精确白名单 + claims C34 入账；layer.rs 常量由 D6（design.md:65）明文授权且实测 diff 仅常量 3→8（layer.rs:1176）。残留：路径级白名单与内容级口径差距、锚无产出叶（frontier 5、观察 5）。
6. [契约可执行/症状锚] D2 的 03 文件簇缺 save_state.rs/system_data.rs → **关闭**。D2 03 行（design.md:32）已含 save_state.rs（capture_state/begin_restore 段）与 system_data.rs；D2 不相交约束与 ORCHESTRATION 二、次序（save_state.rs 02→03→04 串行、03 与 04 不得并行）一致。
7. [包络声明 C8/01.4] 05 冻结四函数与 collision_placeholder fail-open 冲突 → **关闭（操作契约）**。D6（design.md:64）与 C8（01 spec:27-31）明文要求 presentation 取代全幅 AABB 注入、旧语义不保留；05 design（line 6）落为删除/替换注入段并保既有 7 类补丁语义。残留：05 proposal 总句未改（观察 4）。
8. [prior-root-causes] 02 以「空子层容器」为基线升级 → **关闭**。02 design（line 8）与 02 tasks 02.4 改为「非相机 generator 绑定对象自身层，禁建空子层」；引擎活路径实测一致：generator.rs 非相机分支 `let layer = self.objects[id].layer`（约 :193-199），与计划引用 generator.rs:191-198 相符。
9. [prior-root-causes] G1 一律上抛 → **关闭**。D1 G 行（design.md:13）、01 design（line 9）、C8 均改为 Option(LayerSpec)/NotApplied 类型化：未应用按调用点显式容忍、真缺失具名上抛。

## round-1 观察项逐条处置（10 项）

1. closure 账目错位 → **关闭**。02.6 entry=save_state.rs begin_thumbnail（实测 :989 声明）；04.2 entry_symbol=step（adapter.rs:1438）；05 四行 05.1a-d 齐备；recovery 锚 test_hardening_presentation_reopen_consistent 已入 01 tasks 01.1；六域 closure 带引擎根全 exit 0。
2. 00-harness 无账 → **关闭（机制）**。closure 判「无产品 Go 叶」exit 0（00.5 落 tests/ 按测试支撑）；语义残余见观察 8。
3. 波次验证过滤器假绿 → **关闭**。--list 实证各过滤器：hardening_presentation 6、hardening_save_restore_tests 9、hardening_pacing_tests 4、hardening_determinism 4、hardening_determinism_rng_tests 2，全部非空转；但新发现多 TESTNAME 命令不可执行（frontier 4）。
4. 测试类名与文件形态不一致 → **部分**。TestTracks/TestProbe/TestSymptomAnchorsRed 已在场（test_harness.py:29/42/61）；TestBaselines 未产出（00.4 待办，见观察 9）。
5. 审计条目未映射 → **关闭但映射错配**。C27–C34 已入账，E 族有专锚；但 D1 映射 C 编号多处错配（frontier 3）。
6. D1 C 措辞与审计 C5 不符、rebuild 批合并未立项 → **关闭**。D1 C 行改为「`l` 指令现状已 WaitUntil pending，不重复实现」；03 design 落「rebuild 层命令按帧合并成批」。
7. B6/A2 矛盾 → **关闭**。02 design 裁决记录（line 24）以 A2 为准、B6 关闭，cover z 另由 E2 修（但 E2 的声明归属错误见 frontier 3）。
8. ORCHESTRATION 四问缺 save_metadata.rs 串行、D5 场景名不一致 → **关闭**。ORCHESTRATION 二、次序含「save_metadata.rs（02→03）」；D5/D6/00 design 场景集统一为 config-volume/config-scroll/load-window/load-object-set/save-blocking。
9. claims spec 列恒等 id、C3 只绑 1/4 锚 → **部分**。C27–C34 的 spec 列改为能力名但无检查消费；C3 仍只绑 1 个锚（观察 2）。
10. gh pr list 空结果/开关口径 → **未关闭**。05.5 已用 test -ge 1（非空断言），但 C34 锚无产出叶、check_pr_scope 空 diff 放行（frontier 5）；机判依赖 capture 开关与 D6/D7 措辞冲突（frontier 2）。

## 新面审计结论（对照指令）

- C27–C34 声明：8 条均在对应 spec 与 claims 入账（claims s5 点名 pending→叶全 PASS）；叶归属 01.3（C27/C29）、02.1（C32）、02.5（C28/C33）、02.6（C30）、03.6（C31）、05.3（C34）均存在。缺口：E2 的 test_hardening_cover_order_authoritative 与 C34 的 test_check_pr_scope_nonempty 无 Cn/无产出叶（frontier 3/5）。
- closure 账目：六域 exit 0（CLOSURE_EXTRA_ROOTS 引擎根）；33 个 Rust 锚与引擎树 `fn` 声明逐字符唯一命中；05 三 Python 锚在场。账目绿依赖任务行路径声明，语义覆盖缺口见观察 6。
- 红矩阵：exit 101，5 passed / 18 failed；18 处 panic 全部落在测试体内的桩值断言（save_state.rs:1164/1172/1178/1184/1191/1197/1203/1209/1215/1226/1232/1243/1250、adapter.rs:1536/1542、render.rs:2164/2170/2177），无编译错误、无夹具错误 → 全部判为「缝实现未完成」；5 passed 中 2 条属 03.4 非切片测试（frontier 6）。
- D6 冻结接口一致性：CLI/模块 API/四症状锚名/四测试类名一致（TestBaselines 待 00.4）；patch 四函数名与顺序冻结在位；report 字段除 windows.mean 外齐备（frontier 1）；机判产出通道与 D6 措辞冲突（frontier 2）。
- 05 桩与 ensure 未接线：符合 05 design（显式 NotImplementedError 桩、未接线、W5 落 bodies）；backport 测试字面引用四函数与四 marker。
- layer.rs 常量授权：D6 唯一例外 + C32 锚计划在案；实测 diff 仅 MAX_SNAPSHOT_NESTING 3→8（layer.rs:1176），属 B0 基线。
- check_pr_scope 白名单：允许 crates/crysirror-qlie/**、scene/ui.rs、scene/layer.rs、docs/*|*.md；与 C34 的内容级口径（仅新增可选字段/常量）有差距，且空 diff exit 0（frontier 5）。

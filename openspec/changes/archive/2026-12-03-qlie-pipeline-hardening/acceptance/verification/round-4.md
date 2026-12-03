# round-4
verifier: 独立只读语义审查代理（round-4 收敛终轮；≠实施者；只读，除本报告外不改任何文件；不接受实施者摘要与往轮结论，只凭本轮可复跑证据判定）
scope: 待验声明=round-3 报告的 frontier 2 项逐项关闭判定（D6 冻结接口 has_stable_cover_window 语义与测试钉住；00-harness 机判口径文档对齐）；回归面=本轮修复触碰面（tests/engine_acceptance/run_probe.py、tests/engine_acceptance/test_harness.py、changes/00-harness/design.md、acceptance/claims.tsv、changes/05-submission/tasks.md、changes/03-pacing/design.md）与变更目录全部文本、引擎树 crates/crysirror-qlie/src/adapter/{render.rs,save_state.rs,adapter.rs} 只读复核及红矩阵实跑；不变量=IMOSAVE110 格式不变 / 他引擎 crates 零变更 / 零调试探针 / 01.1 红转绿证据链。排除：游戏画面观感、/tmp 历史日志内容、L3 装机与 05 提交面。
inputs: 上述文件与代码原文；acceptance/claims.tsv、acceptance/red/C3.log、acceptance/green/C3-slice.log、六域 acceptance/{closure,derived}.tsv；validate.sh/claims.py/verify.py/closure.py 脚本原文；本轮实跑日志 /tmp/r4-*.log；release 二进制与 /tmp/qlie-run1 只读复跑。
not-given: 实施者摘要不作依据（仅作待验对象）；round-1/2/3 判定不复用（本轮全部重跑）；L3 模拟器/真机与 05 提交面不在包络；/tmp 历史日志内容不计入。
commands:
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening → exit 0（107 PASS / 0 FAIL）
- bash 同脚本 validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/00-harness → exit 0（14 PASS / 0 FAIL）
- bash 同脚本 validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/01-presentation → exit 0（14 PASS / 0 FAIL）
- bash 同脚本 validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/02-save-restore → exit 0（14 PASS / 0 FAIL）
- bash 同脚本 validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/03-pacing → exit 0（14 PASS / 0 FAIL）
- bash 同脚本 validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/04-determinism → exit 0（14 PASS / 0 FAIL）
- bash 同脚本 validate.sh sub /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/05-submission → exit 0（14 PASS / 0 FAIL）
- bash 同脚本 validate.sh sub/orch /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening → exit 0（92 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/00-harness → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/01-presentation → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/02-save-restore → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/03-pacing → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/04-determinism → exit 0（0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 validate.sh closure .../changes/05-submission → exit 0（0 FAIL）
- bash 同脚本 validate.sh claims /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening s5 → exit 0（41 PASS / 0 FAIL；C3 红实跑 exit=1、点名用例在场、红日志在档）
- bash 同脚本 validate.sh verify /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening s5 → exit 0（round-4 落盘后复跑 exit 0）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.engine_acceptance.test_harness.TestProbe -v → exit 0（Ran 5 tests, OK；含 test_stable_cover_window_semantics 三态）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && python3 -m unittest tests.engine_acceptance.test_check_pr_scope -v → exit 0（Ran 3 tests, OK）
- cd /Users/pengweiye/.pc2android/crysirror && PATH 内置 1.95.0-aarch64-apple-darwin 工具链 cargo test --release -p crysirror-qlie --features runtime --lib -- hardening_ → exit 101（running 23；3 passed / 20 failed；失败全为测试体断言 panic：adapter.rs:1536/1542、render.rs:2166/2172/2179/2196/2206、save_state.rs:1164-1250；唯一绿=01.1 fill 三锚）
- cd /Users/pengweiye/.pc2android/crysirror && grep -rn -E "CRYSIRROR_QLIE_DEBUG|QLIE-DEBUG" --exclude-dir=target --exclude-dir=.git . → grep exit 1（0 命中）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && grep -rn "RUST_LOG" tests/engine_acceptance/ --include="*.py" → exit 1（0 命中；报告帧字段全部由 PNG 计算）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed.test_config_volume_fill_progress -v → exit 0（Ran 1, OK, 50.381s，01.1 绿锚本轮独立复跑）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and && PYTHONDONTWRITEBYTECODE=1 python3 三态反例探针（round-3 两反例 + 前置长稳定窗例；并对 run_headless 源码核 env 覆写与 capture_every=50 字面实参）→ exit 0（输出 False / False / True；前两例即 round-3 反例翻正，第三例见观察 16）
- cd /Users/pengweiye/.pc2android/crysirror && find crates 新于 2026-12-02 17:38 的改动文件 + ls -la mtime 归属核验 → exit 0（本轮新于时点文件=0；audio Nov30 / desktop Dec1 / scene layer.rs Nov30 / adapter.rs 16:56 / save_state.rs 16:53 / render.rs 17:37=round-3 桩）
audit-envelope: changed=tests/engine_acceptance/run_probe.py（has_stable_cover_window 语义实现）、tests/engine_acceptance/test_harness.py（新增 test_stable_cover_window_semantics 三态锚）、changes/00-harness/design.md（字段来源条款改写）、acceptance/claims.tsv（C3 类级命令）、changes/05-submission/tasks.md（α⁻ 命令并入 C34 锚）、changes/03-pacing/design.md（E4 基线注记）全部逐项取证，引擎树本轮零改动（find 新于时点为空）;invariants=IMOSAVE110 未触碰（save_state.rs mtime 16:53，格式面无变更；save_format_stable 锚属 02.1 待产）/ 他引擎 crates 零变更（audio Nov30、desktop Dec1、scene layer.rs Nov30）/ grep 探针 0（grep exit 1，0 行）/ 01.1 切片红 2px 行为红与绿 OK 50.324s 在档且本轮复跑 OK 50.381s;exclusions=游戏画面观感、/tmp 历史日志内容、L3 装机与 05 提交面不判;probe-budget=2/项（实际：frontier1 用 2（TestProbe 单测含三态 + 三态反例探针）、frontier2 用 1（文档对读 + 代码 env 阻断与零 RUST_LOG 实证）、修复面与回归面以机判命令覆盖，未超）;stop=frontier 2 项均给出关闭证据、机判 9 条全跑、回归面与四项不变量核验完成、round-3 观察 15 项逐条判态并登记新增 2 项
frontier: 空
observations: 17 项（round-3 结转 15 项逐条判态 + 本轮新增 2 项；处置结果：关闭 4、部分关闭 1、登记在账 10、新增登记 2）
1. claims C3 命令不一致 → 关闭。claims.tsv:4 现为「python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed -v」，与 00 tasks:5 叶验证逐字一致（F 阶段「叶 verify 子串 ∈ claims command」成立）；claims s5 实跑 C3 红 exit=1、点名用例在场、红日志在档（41 PASS / 0 FAIL）。
2. C3 仅绑 1/4 症状锚、02.7/03.5 任务行未点名锚 → 登记在账（低）。C3 spec 文本已载「02.7/03.5 补齐基线行为红→当前绿成对证据」义务，域 tasks 行仍未点名 test_load_window_no_black / test_load_restores_object_set / test_save_blocking_budget。
3. ORCHESTRATION slice 行红日志来源未按 00 design:10 标注「基线 capture / 首日实测」 → 登记在账（低，ORCHESTRATION.md:30 本轮未动）。
4. 05 proposal:8「不改既有 QLIE 补丁函数语义（新函数独立）」与 D6:65/C8「取代 collision_placeholder 全幅 AABB fail-open」仍文字矛盾 → 登记在账（低；05 design:6 已载正确语义，proposal 行待 05 域自校）。
5. check_pr_scope.sh 白名单为路径级整文件放行（ui.rs/layer.rs 任意改），C34 内容级口径（仅新增可选字段/常量）无机判；C32 锚 test_hardening_snapshot_nesting_observed 仍未产出（引擎树 23 个 hardening_ 锚无此名） → 登记在账（02.1/05.3 义务）。
6. 叶级 closure 行覆盖不全（01.2/01.5、02.2/02.3、03.1/03.3/03.6、04.3、05.2/05.3/05.5 无 closure 行；closure 只核在册行） → 登记在账（机制缺口，随域执行补齐）。
7. run_probe CLI 未知 scenario 仍走 argparse invalid choice（exit 2、stderr 无 "unknown scenario"，C1 Scenario 字面未满足而模块 API 满足）；ProbeUnavailable 文案（run_probe.py:330-332）仍列 config-scroll: 01.5（已实现）且未点名 load-window → 登记在账（低）。
8. changes/00-harness 无 acceptance/{closure,derived}.tsv（closure 以「无产品叶」通过） → 登记在账（机制可接受，语义缺口在账）。
9. acceptance/measurements/ 未落地、SAVE_BLOCKING_BUDGET_MS 仍 None（run_probe.py:23）、TestBaselines 类缺失（test_harness.py:8 仅注释） → 登记在账（00.4/03.1 待办）。
10. 01.1 切片证据链 → 关闭。red/C3.log 行为红（AssertionError: expect 263/113/376px actual 2px，FAILED failures=1）；green/C3-slice.log OK 50.324s；本轮复跑 Ran 1 OK 50.381s；cargo 唯一绿=fill 三锚。
11. 05 桩未接线、backport 设计内红 → 登记在账（设计内；05 design:5 明言 S5 阶段四函数为 NotImplementedError 桩且不接入，05.1a-d 落 bodies；本轮未触碰）。
12. D1「03 域仅审计注记」歧义 → 关闭。changes/03-pacing/design.md:11 新增「审计 E4 注记：pending_system_button 属 B0 基线既有本地补丁（行为已由 adapter.rs 实现），本域只审计其事件闸门开销，不新增锚」，与 design.md:21 D1 行一致（mtime 17:48）。
13. 05 α⁻「点名不执行」 → 部分关闭。命令面关闭：05 tasks:15 验证命令并入 tests.engine_acceptance.test_check_pr_scope.TestCheckPrScope.test_check_pr_scope_nonempty（mtime 17:48）；残留：05 design:14 α⁻ 列表仍未列该锚（design mtime 16:34 未随 tasks 更新）——登记在账（低，措辞级）。
14. C1 spec（changes/00-harness/specs/qlie-acceptance-harness/spec.md:5）report.json 字段清单未含 rebuild_window → 登记在账（低；D6 design.md:62 为 schema 权威，spec 未同步）。
15. D6/D7 采样节奏措辞 → 实质关闭。D6:62 为「固定内部采样节奏…采样节奏是 harness 内部协议而非调试开关」；D7:70 保留「内部固定常量」措辞但以「见 D6 口径」指引；代码以 capture_every=50 字面实参（run_headless 源码核验），run_probe.py:173-174 自建 env 覆写阻断外部值，无行为差异。
16. （新）has_stable_cover_window 的「cover 窗」识别未在任何 spec 冻结：D5/D6/D8 文本为「cover 稳定窗」，实现取「任一稳定窗」（run_probe.py:353）。探针实证：windows=[{0,100,前置窗},{200,202,cover 窗}] + rebuild_window={150,180} → True，而含末帧 cover 窗 2 帧小于重建窗 30 帧。02.7 落地 load-window 时主菜单前置稳定窗可提前满足判据 → 登记在账（中低；02.7 转绿前须把判据钉到含末帧的稳定窗或由 D6 明确定义；本轮无生产消费者，不影响现有实跑机判）。
17. （新）changes/00-harness/design.md:7 对 TestProbe 的描述（CLI 拒绝路径 + 黑帧阈值分类）未涵盖新增 test_stable_cover_window_semantics（及既有 stable-window 分组测） → 登记在账（低，措辞级；类名冻结面不变）。
convergence: envelope-covered=yes;prior-root-causes=closed;frontier=empty;observations=disposed
verdict: 放行

## frontier 逐项关闭证据（round-3 两项）

1. [D6 冻结接口|关闭] run_probe.py:348-353 实现：`rebuild = report.get("rebuild_window")`；`if not rebuild: return False`；`span = rebuild["end"] - rebuild["start"]`；`any(window["end"] - window["start"] >= span for window in windows)`。与 design.md:62 及 changes/00-harness/design.md:5 的冻结语义「rebuild_window 存在且 cover 稳定窗时长 ≥ 重建窗时长」在核心比较规则上一致（cover 窗识别残留见观察 16）。测试钉住：test_harness.py:60-66 三态（None→False；稳定窗 4 帧 vs 重建窗 4 帧→True 含等号边界；4 帧 vs 40 帧→False），TestProbe 实跑 5 绿 exit 0。round-3 两反例本轮探针翻正：{windows:[{0,2}],rebuild None}→False；{windows:[{0,2}],rebuild{0,50}}→False。生产者面：config-volume/config-scroll 无 load 语义，rebuild_window=null 为真值（非缺陷）；load-window 报告生产由 02.7 仪器化叶承担（当前以具名 ProbeUnavailable 红占位，属 C3 spec 设计内状态）——00 域冻结接口面关闭。
2. [机判口径|关闭] changes/00-harness/design.md:5（mtime 17:48）现文「字段来源按 D6 分工：黑帧/稳定窗/fill_progress 由 harness 以内部固定采样节奏截帧计算（run_probe 自行设置 CRYSIRROR_HEADLESS_CAPTURE_EVERY，外部环境不可覆盖），blocking_frames/object_set 由引擎进程内结构化日志产出」，round-3 所指「进程内插桩（RUST_LOG 结构化行）产出报告、capture_every 仅人工目检」互斥句已消失；00-harness 全目录 grep「RUST_LOG/人工目检」0 命中。代码侧自立：run_headless 自建 env 覆写（外部值不可生效），fill_progress/black_frames/windows 全由 PNG 计算，harness 无 RUST_LOG 解析（grep exit 1）。与 D6:62/D7:70 口径一致。

## 根因关闭

- 根因类一「冻结接口名不副实」：实现、三态测试、两处设计文本三方一致 → 关闭。
- 根因类二「验收口径文档互斥」：00-harness design 条款改写后与 D6/D7 及代码一致 → 关闭。

## 本轮修复逐项取证（对照指令摘要，勿信，均重跑）

1) has_stable_cover_window：实现与三态测试如上；三态锚所在 TestProbe 类实跑 5 绿；00-harness/design.md 字段来源条款与 D6/D7 一致（见 frontier 2 证据）。
2) 观察项处理：claims C3 命令改为 TestSymptomAnchorsRed 类级（claims.tsv:4，与 00 tasks:5 逐字一致；claims s5 C3 红 exit=1）；05 α⁻ 命令并入 test_check_pr_scope_nonempty（05 tasks:15）；03 design 增加 E4 基线注记（03 design:11）——三项均以文件原文与 mtime 17:48 核验。

## 回归面结论

- 机判 9 条全跑：review 107 PASS / 0 FAIL、sub 六域各 14 PASS、sub/orch 92 PASS、closure 六域 0 FAIL、claims s5 41 PASS / 0 FAIL、verify s5 exit 0、TestProbe 5 绿、test_check_pr_scope 3 绿、cargo 红矩阵 3 passed / 20 failed（与预期一致）、grep 探针 0。
- cargo 失败 20 条全部为测试体内断言 panic（adapter.rs:1536/1542、render.rs:2166/2172/2179/2196/2206、save_state.rs:1164-1250），无编译错、无夹具错；03.4 桩在位（frame_input_fingerprint 恒 0、should_rebuild 恒 true）；唯一绿=01.1 fill 三锚（test_hardening_volume_fill_geometry / bar_fill_zero_and_full / presentation_reopen_consistent）。
- 消费者面：has_stable_cover_window 生产引用仅 test_load_window_no_black（当前 ProbeUnavailable 红占位，行为未受影响）；run_probe CLI 消费者（01.5/01 αᶜ/02.7/02 αᶜ/03.5/03 αᶜ）不以外部 env 覆盖采样节奏，与新语义无冲突；test_check_pr_scope.py 仅在 tempdir 建仓、无仓内副作用。
- 归属：引擎树 find 新于 17:38 = 0 文件——本轮零引擎改动；本轮变更 7 文件（tests 2 + 变更目录 5，含 round-3.md 落盘时点更新）；IMOSAVE110 面（save_state.rs）与他引擎 crates（audio/desktop/scene）mtime 均早于本轮。
- 01.1 证据链：red 行为红 2px 在档、green OK 50.324s 在档、本轮复跑 OK 50.381s，红转绿链闭合。

## 扫描范围与未覆盖

查了：changed 六文件原文、变更目录全部规划/验收文本（含 claims/closure/derived/red/green）、四个 harness 测试/脚本、三层 validate（review/sub/sub-orch/closure×6/claims s5/verify s5）、TestProbe 与 scope 门单测、引擎 release 红矩阵、探针 grep、引擎树 mtime 归属、三态反例探针。未查：游戏画面观感、L3 模拟器/真机、05 提交面（推送/PR）、/tmp 历史日志内容。以上未查项均不在冻结包络内。

# round-5
verifier: 独立只读终审代理（round-5，≠实施者、只读；不修改文件、不提交、不跑 cargo，避免与并发 Android 构建争锁）
scope: CrySirror QLIE 管线加固最终工作树（引擎树 3d9c82a+20 文件未提交改动，仓库未提交工作树）＋P/S/H/W 四路修复波＋review/closure/claims-f 门禁证据复核
inputs: ORCHESTRATION.md「F 收尾账」、design.md、proposal.md、acceptance/claims.tsv、acceptance/green 与 acceptance/red 日志、acceptance/mutations 全部 31 个 diff、六域 tasks/specs/closure.tsv/derived.tsv、round-1..4.md、/tmp/claims-f2.log、/tmp/review2.log、/tmp/cl-top.log 与 /tmp/cl-00..05 六域日志、引擎树 render.rs、save_state.rs、save_metadata.rs、animation_clock.rs、animation.rs、visual.rs、machine.rs、system_data.rs、run_probe.py、test_harness.py、pc2android.py、tests 两套、磁盘既有 /tmp/probe-*report.json
not-given: S5 后独立审查原始报告（7 高／21 中清单）全文未提供，本报告不以实施者摘要为结论，只把 ORCHESTRATION「F 收尾账」作待验对象；按令未跑 claims f 与 validate.sh verify；cargo 编译/测试与 Android 真机不在包络
commands:
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/qlie-pipeline-hardening → exit 0（107 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure openspec/changes/qlie-pipeline-hardening → exit 0（3 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure openspec/changes/qlie-pipeline-hardening/changes/00-harness → exit 0（3 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure .../changes/01-presentation → exit 0（4 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure .../changes/02-save-restore → exit 0（4 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure .../changes/03-pacing → exit 0（4 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure .../changes/04-determinism → exit 0（3 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure .../changes/05-submission → exit 0（4 PASS / 0 FAIL）
- cd /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and &amp;&amp; python3 -m unittest tests.engine_acceptance.test_harness.TestTracks tests.engine_acceptance.test_harness.TestProbe.test_stable_cover_window_semantics tests.engine_acceptance.test_harness.TestProbe.test_probe_font_env_override_and_size_limit tests.engine_acceptance.test_check_pr_scope -v → exit 0（13 tests OK）
- cd 同仓 &amp;&amp; python3 -m unittest tests.test_pc2android_qlie_patch_backport tests.test_crysirror_qlie_patch -v → exit 0（23 tests OK）
- cd 同仓 &amp;&amp; git diff --check → exit 0
- cd /Users/pengweiye/.pc2android/crysirror &amp;&amp; git diff --check → exit 2（render.rs:3014 new blank line at EOF）
- grep -c '^PASS' /tmp/claims-f2.log → exit 0（208）；grep -c '^FAIL' /tmp/claims-f2.log → exit 1（输出 0，无匹配）
- grep -c 变异击杀（及 绿、红日志在档、点名用例在场） /tmp/claims-f2.log → exit 0（各 34）
- ls acceptance/mutations 计数与 claims.tsv mutation 列 comm 双向对账 → exit 0（31 个文件对 31 个 distinct 引用，无未引用/缺失）
- rg -n "CRYSIRROR_QLIE_DEBUG|QLIE-DEBUG" /Users/pengweiye/.pc2android/crysirror → exit 1（0 命中）；同词对仓库 → exit 0（8 文件，均为规格/验收报告文本引用，无代码探针）
- find 两树排除 .git/target 找 *.claims-bak/*.orig/*.rej → exit 0（0 残渣）
- python3 内联脚本对账 machine.rs DECLARED_KINDS 与 save_state.rs restore_phase_table → exit 0（声明 43 kind 全覆盖，矩阵缺 0，矩阵多 llog；dsnd=SOUND_ONLY）
- python3 内联脚本对账 specs/design 的 [Cn] 与 claims.tsv id → exit 0（C1..C34 双侧各 34，无差）
- grep -rn "save_parse_runner|save_blocking_budget_ms" crates → exit 0（仅定义与测试引用，生产零调用）
- sed 抽读 render.rs:2400-2960、save_state.rs:425-530/880-1310/1400-1520/2170-2536、animation_clock.rs:200-450、visual.rs:1-80/550-700、run_probe.py:148-262/430-700、pc2android.py:780-900 → exit 0（逐项码读）
audit-envelope: changed=review 与顶层+六域 closure 复跑、claims-f 证据计数与 34 行/31 变异对账、harness 与 W5 单测、渲染帧指纹与时钟、存档回滚/矩阵/dsnd/相机、确定性 RNG 与 ring、W5 两阶段回灌、[Cn] 双闭合;invariants=IMOSAVE110 与 kind 矩阵同源 DECLARED_KINDS；读档失败不死 VM 且失败经 RollbackState 走普通恢复路径；帧指纹含 pending hit_mask_job 与 gfs/gfk 哈希；ring0/ring1 游标分离且跨步长一致；probe 用隔离 data-dir 先自种存档；补丁全文件定态+原子写+失败回滚;exclusions=cargo 编译/测试与 claims f 未复跑（构建锁被占且任务限定），Android 真机与画面观感，上轮审查原始报告全文;probe-budget=约 45 条只读命令（机判复跑 9、单测 2 组 36 例、对账与检索 16、码读与证据抽读 20+）;stop=三症状修复面与四路修复单逐项核完、claims/closure/review 证据闭合对账完成、发现的证据面与契约面缺陷全部入 frontier
frontier: 1) 证据面新伪锚/死码：save_state.rs:2194 save_parse_runner 与 :2201-2205 SAVE_BLOCKING_BUDGET_MS/save_blocking_budget_ms 生产零调用（仅 C17/C19 测试断言常量），:2287 test_hardening_load_roundtrip_object_set 仅断言矩阵含 Media 却充当 02.1/02.4/02.5/02.6 的 e2e/恢复锚，:2294 test_hardening_load_failure_rolls_back 仅断言 load_failure_disposition/load_failure_log 两个常量函数、未触 recover_from_failure（C13 回滚路径无行为测试），需换真实行为锚并删死码；2) 冻结接口文本与实现互斥：design.md:62/77、changes/00-harness/design.md:5、changes/02-save-restore/design.md:25④ 仍定义 cover 稳定窗「时长 ≥ 重建窗」，而 run_probe.py:600-616 已改为「窗含重建末帧且 mean≥5、零宽判否」，且窗口宿主帧号与 rebuild_window 适配器计数跨时钟直接比较，需改写设计文本或回改判据并定义换算；3) acceptance/measurements/ 目录缺失而 changes/03-pacing/tasks.md:3（03.1）已勾选完成，C19 预算台账义务（round-2..4 三次登记）仍未落地
observations: 引擎树 git diff --check 报 render.rs:3014 EOF 新空行（仓库侧 exit 0）；/tmp/cl-02-save-restore.log 是 02.4 账行 02:15:37 改写前的旧账（含 FAIL），当前复跑 02 域 4/4 PASS，证据时点须以后跑为准；changes/00-harness/tasks.md 的 00.2/00.3 仍为空勾选框；/tmp/probe-02 报告 cover 窗 3040-3120 含重建末帧 3102（多份报告一致），但该判据依赖宿主与适配器两套帧计数漂移
convergence: envelope-covered=yes;prior-root-causes=open;frontier=三项未闭合;observations=disposed
verdict: 不放行

说明（≤300 字）：复跑证据全部成立——review 107/0、顶层与六域 closure 均 exit 0（02 域为 02:15 账行修正后当前态）、harness 13 测与回灌 23 测绿、claims f 208/0 且 34 绿+34 变异击杀、31 变异与 34 行 1:1。P/S/H/W 功能修复经码读属实，四路修复的根因面（指纹/时钟/回滚/矩阵/相机/确定性/W5）未发现功能回归。不放行仅因证据与契约面三项：新引入的常量自证锚与仅测试可达死码（C13 回滚无行为测试）、冻结设计文本与 cover 判据实现互斥、measurements 台账缺档而任务已勾选。三项均可不动产品代码快速改正后复验。
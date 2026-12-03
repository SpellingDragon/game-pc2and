# round-1
verifier: 独立只读语义审查代理（≠实施者，无历史上下文，不接受任何他人结论）
scope: qlie-pipeline-hardening 全部规划/验收文本（顶层 proposal/design/tasks/ORCHESTRATION/specs；六域 proposal/design/tasks/spec；五域 acceptance/closure.tsv 与 derived.tsv；acceptance/claims.tsv 与 red/C3.log；tests/engine_acceptance/test_harness.py）；引擎树只读符号核对（crysirror-qlie 的 render.rs/save_state.rs/save_metadata.rs/adapter.rs/system_data.rs、crysirror-scene/layer.rs、skills/pc2android/scripts/pc2android.py）；C1–C26 逐条反事实/溯源/对齐三检验。
inputs: 上述计划文件；/tmp/qlie-systemic-audit.md；/tmp/qlie-issues-final-report.md；/tmp/qlie-fix-save-state.patch；openspec-multilevel-planning 的 validate.sh、claims.py、closure.py、verify.py。
not-given: Ω 假设与历史结论均未提供（外部事实源仅审计与三症状报告）
commands:
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening → exit 0
- python3 /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/claims.py /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening s5 → exit 0
- python3 /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/closure.py /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/00-harness → exit 1
- python3 /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/closure.py /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/01-presentation → exit 1
- python3 /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/closure.py /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/02-save-restore → exit 1
- python3 /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/closure.py /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/03-pacing → exit 1
- python3 /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/closure.py /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/04-determinism → exit 1
- python3 /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/closure.py /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/changes/05-submission → exit 1
- python3 -m unittest tests.engine_acceptance.test_harness.TestSymptomAnchorsRed -v（cwd=/Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and）→ exit 1（AttributeError：类不存在）
- grep -n "fn frame" /Users/pengweiye/.pc2android/crysirror/crates/crysirror-qlie/src/adapter.rs → 无匹配 exit 1
- grep -n "pub(super) fn begin_thumbnail" /Users/pengweiye/.pc2android/crysirror/crates/crysirror-qlie/src/adapter/save_state.rs → 命中 :989 exit 0
- grep -c "begin_thumbnail" /Users/pengweiye/.pc2android/crysirror/crates/crysirror-qlie/src/adapter/save_metadata.rs → 1 行（仅调用点 :555）exit 0
- grep -c "MAX_SNAPSHOT_NESTING: usize = 8" /Users/pengweiye/.pc2android/crysirror/crates/crysirror-scene/src/layer.rs → 命中 :1176 exit 0
- grep -r -c "QLIE-DEBUG\|CRYSIRROR_QLIE_DEBUG" /Users/pengweiye/.pc2android/crysirror/crates/crysirror-qlie/src → 各文件计数全 0 exit 1
- grep -c "blocking_frames" /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/design.md → 0 行 exit 1
- grep -c "其他引擎\|他引擎" /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/openspec/changes/qlie-pipeline-hardening/acceptance/claims.tsv → 0 行 exit 1
- grep -rn "patch_crysirror_qlie" /Users/pengweiye/Documents/Qoder/2026-11-25/game-pc2and/skills/pc2android/scripts/pc2android.py → 8 个既有无 marker 旧函数、无 D6 四新名 exit 0
- grep -rn "fn test_.*presentation\|fn test_.*save_restore\|fn test_.*pacing\|fn test_.*determinism" /Users/pengweiye/.pc2android/crysirror/crates/crysirror-qlie → 无匹配 exit 1
- git -C /Users/pengweiye/.pc2android/crysirror diff --stat → 10 文件 259+/62- exit 0
- grep -c "persist_system_data" /Users/pengweiye/.pc2android/crysirror/crates/crysirror-qlie/src/adapter/system_data.rs → 1 行 exit 0
audit-envelope: changed=全部规划/验收文本+test_harness.py+引擎树只读符号与基线 diff;invariants=IMOSAVE110 格式兼容/其他引擎零行为变更/调试探针零入库/三症状直译锚可判定;exclusions=引擎实现语义、渲染器性能、上游仓库治理;probe-budget=2/claim;stop=覆盖矩阵完成
frontier: 9 项 blocker（非空，逐条见下）
1. [症状锚可判定] config-volume 不可达：ORCHESTRATION 台账 slice 行已登记 headless 滑条拖动不产生 change，视口到不了 sound & voice 三行；C3 的 α⁺ 与 C5/C7 的 L2 判定均无帧证据。最小反例：run_probe --scenario config-volume 采不到 70/50/100 行，assert_fill_progress 无输入。
2. [症状锚可判定] D6 冻结 report.json 缺 blocking_frames，也无 object-set 通道；冻结锚 test_save_blocking_budget、test_load_restores_object_set 分别读 report["blocking_frames"] 与 object_set_superset(report)，并依赖未冻结的 run_probe.probe/assert_fill_progress/has_stable_cover_window/SAVE_BLOCKING_BUDGET 模块 API。最小反例：按 D6 schema 实现纯 CLI 脚本，冻结锚 KeyError/AttributeError；补字段即改 D6 须重开。
3. [症状锚可判定] C3 要求四锚均红，但 00 design 自承 load-window「当前桌面热态可绿」；在档红日志 C3.log 是 run_probe 缺失的 ImportError，不是症状红；00.3 的验证类 TestSymptomAnchorsRed 不存在（命令 exit 1）。最小反例：W1 建成 run_probe 后 test_load_window_no_black 在现有档直接绿，「先红→转绿→回滚即红」证据链断裂。
4. [IMOSAVE110] C15 三句（旧档可读、新档仍为该格式、自产档回读一致）无测试锚；其叶挂 02.1（恢复矩阵测试），02.1 不校验存档字节。最小反例：改坏新档容器版本而旧档仍可读，02.1 与 L2 load-window 均绿。
5. [其他引擎零行为变更] 该不变量在 C1–C26 无任何声明/测试；基线 crates/crysirror-scene/src/layer.rs:1176 MAX_SNAPSHOT_NESTING=8（原 3）是共享行为放宽，违 D6「scene crate 仅允许新增可选字段」；C26 的 check_pr_scope 仅排 openspec//tmp/二进制，「仅 crates/」放行其他引擎 crate。最小反例：PR 含 layer.rs 常量与 malie crate 改动，check_pr_scope.sh 按设计 exit 0。
6. [契约可执行/症状锚可判定] D2 的 03 文件簇缺 save_state.rs（03.2 capture_state、03.3 begin_restore 所在）与 system_data.rs（03 proposal 明列 persist_system_data），而 ORCHESTRATION 称 save_state.rs 02→03/04 串行、04.1 亦改 save_state.rs，同时称 W3a∥W3b 触碰面不相交；授权白名单=域表文件簇。最小反例：按 D2 派 03.2 即越权写 save_state.rs；按 tasks 派则 03/04 同文件并行，违 R28 与串行声明。
7. [包络声明 C8/01.4] 05 冻结四新函数且「不改既有 QLIE 补丁函数语义」；既有 patch_crysirror_qlie_collision_placeholder（pc2android.py:963，ensure_crysirror_source:1345 调用）注入 pending 全幅 AABB fail-open，正是 C8/01.4 要消除的行为；C24 只验 marker+构建。最小反例：干净上游跑 ensure_crysirror_source，四 marker 在位且构建成功，render.rs 仍含 collision_placeholder 的 union 全幅发布 → C24 绿、C8 红。
8. [prior-root-causes] 02 proposal/design 以审计已判错的「空子层容器」为基线升级（「Group 除 layer 外…非相机与相机同路径」）；审计 B4 要求非相机 generator 一律绑定对象层，否则 commit_external_motion 的 offset 落在无子节点的空组，波动不可见。最小反例：按现设计重放内容，B 族 B4 根因未闭。
9. [prior-root-causes] D1 G「Layer() 返回 null 一律具名错误上抛」抹去审计 G1 要求的「尚未应用 vs 不存在」区分（审计最小修法为 Option<LayerSpec>/NotApplied、调用点各自显式）；审计 A4 已证本帧新建节点首帧的 Layer() 合法为 null。最小反例：新建对象首帧查询祖先 Layer()，统一上抛使正常帧序变 VM 错误。
observations: 10 项（逐条见下）
1. closure 账目错位：02.6 entry_file 写 save_metadata.rs，但 begin_thumbnail 定义在 save_state.rs:989（save_metadata.rs:555 仅调用）；04.2 entry_symbol=frame 在 adapter.rs 不存在（近邻为 step:1438）；05.1 仅登记 D6 四函数中的 2 个；recovery 锚 test_hardening_presentation_reopen_consistent 只出现在 closure，tasks/design 无归属叶。closure.py 六域全 exit 1（含仓外引擎路径与 derived「-」不兼容），ORCHESTRATION 的 tool-1 已登记该工具修复。
2. 00-harness 无 acceptance/closure.tsv 与 derived.tsv；closure.py 判「产品叶缺账 00.5」。
3. 一级波次验证 cargo test -p crysirror-qlie presentation|save_restore|pacing|determinism 与全部计划测试名（test_hardening_*）不相交，可 0 测试 exit 0（假绿）；须改 hardening_ 或具体测试名。
4. 00.1/00.2/00.3/00.4 的验证类 TestTracks/TestProbe/TestSymptomAnchorsRed/TestBaselines 均不在已冻结 test_harness.py（该文件只有四个症状锚独立类）；C3 spec 的「运行 TestSymptomAnchorsRed」与文件形态不一致。
5. 审计条目未映射到任何声明：A5（?p/?p4 空间与 ABI 二义）、B7（缓存清空/embedded_media 时钟）、C2（persist_system_data 入 proposal 但未入 D2 文件簇）、C5（rebuild 层命令按帧合并）、D4（命中覆盖预算按对象非全局）、E3（active_camera/anchor proxy 重挂）、E5（system_input_active 复位路径）、G4（吞错）、G6（fallback 掩盖）。E 族无专属 [Cn]/负锚（仅 C14 缩略图）。
6. D1 C「l 指令在资源就绪前返回 pending 而非同步查询」与审计 C5（现状已 WaitUntil pending）不符；审计同条的 rebuild 批合并未立项。
7. 输入相互矛盾未裁决：审计 B6 称 cover 采集在 teardown 后必为黑帧，终版报告 A2 称黑帧 0（cover 生效）；02 design 直接复用 LoadCover，未裁定基准。
8. ORCHESTRATION 四问未列 save_metadata.rs（02→03）串行（D2 第 26 行有）；D5 列 save-load 场景但 00 design/D6 的场景集无此名。
9. claims 的 spec 列恒等于 id（同义反复），双向闭合仅靠 [Cn] 扫描；C3 的 test 列只绑 1/4 症状锚。
10. 05.5 的 gh pr list 空结果也 exit 0；D7「L2 报告不得依赖开关」与 00 design 用 CRYSIRROR_HEADLESS_CAPTURE_EVERY 采样存在口径冲突，需裁决。
convergence: envelope-covered=no;prior-root-causes=open;frontier=non-empty;observations=open
verdict: 不放行

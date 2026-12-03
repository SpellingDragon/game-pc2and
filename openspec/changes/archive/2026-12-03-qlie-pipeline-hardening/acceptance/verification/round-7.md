# round-7
verifier: 独立只读终审代理（round-7，≠实施者、只读；不修改实施文件、不提交）
scope: 只审用户裁定 A 的增量——第五阶段终态同步载荷补齐与等价锚，按验证包络 A–E 逐项取证，范围外内容仅入 observations。
inputs: 读取 pc2android.py 的 marker/锚表/替换表 53 条/两阶段机制/ensure 五阶段顺序、TestEquivalence 与 TestEnsure 源码、C35 三处合同（05 spec、claims.tsv、tasks 05.6）、红日志 M_backport.log、变异 M_backport.diff、/tmp/claims-f8.log、/tmp/review5.log、/tmp/cl5-*.log、/tmp/tree-snap、SKILL.md、CHANGELOG.md、05 design；运行等价测试、整套测试、review、顶层与六域 closure、runtime-evidence、模块只读状态验证、全表替换链验证、tree-snap diff、工作树前后比对。
not-given: 未执行 cargo 构建与模拟器；未重跑 claims f 全量（仅复核 f8 日志计数与末行）；未重建 APK（runtime-evidence 只校验既有哈希绑定）；05 范围外音频/桌面前序工作与 L3 证据内容未展开。
commands:
- CRYSIRROR_CLONE=/Users/pengweiye/.pc2android/crysirror python3 -m unittest tests.test_pc2android_qlie_patch_backport.TestEquivalence -v → exit 0（Ran 1, OK）
- python3 -m unittest tests.test_pc2android_qlie_patch_backport tests.test_crysirror_qlie_patch -v → exit 0（Ran 24, OK, skipped=1，等价用例未设 env 时 Skip）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/qlie-pipeline-hardening → exit 0（107 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure openspec/changes/qlie-pipeline-hardening → exit 0（3 PASS / 0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash 同脚本 closure 六域（00-harness、01-presentation、02-save-restore、03-pacing、04-determinism、05-submission）→ exit 0（依次 3/4/4/4/3/4 PASS，0 FAIL）
- bash 同脚本 runtime-evidence openspec/changes/qlie-pipeline-hardening/acceptance/l3/manifest.tsv → exit 0（三哈希 e34d95d9…/4ee768f2…/4ee768f2… 与 manifest 逐字一致）
- python3 导入 pc2android 对验收树跑 _crysirror_patch_states(patch_crysirror_qlie_final_sync) → exit 0（8 文件全 patched，marker 在 save_state.rs）
- python3 全表验证 53 条替换：/tmp/w5-clean 逐文件回放后与验收树逐字节一致，旧块各恰 1 次 → exit 0；diff -r 显示 W5 与树仅该 8 文件不同，ui.rs/layer.rs 与 W5 一致
- diff -r /tmp/tree-snap /Users/pengweiye/.pc2android/crysirror -x .git → exit 1（恰 1 文件 save_state.rs 21 行差异，即预期 02.2 锚修复，非失败）
- git status --porcelain 引擎树 → exit 0（20 项，无 untracked）；残渣 find 计数 → exit 0（0）；仓库工作树末态 8 项同初始
frontier: 空
audit-envelope: changed=第五阶段载荷与 marker/锚表/53 条替换、TestEquivalence 等价锚、C35 与 05.6 合同增量; invariants=C35 命令叶双向一致且任务串为子串、替换表由 W5 快照到验收树真实差异构成、等价测试在验收检出 OK、整套 24 用例绿、claims 214 PASS 0 FAIL 末行 EXIT=0、review 107/0、closure 顶层 3/0 与六域全绿、runtime-evidence 三哈希不变、树与快照仅 save_state.rs 差异、残渣 0、工作树前后一致; exclusions=05 范围外音频与桌面前序工作不参与等价、未跑 cargo 与模拟器、未重跑 claims 全量、未重建应用; probe-budget=工具调用 28 次且无后台任务、无轮询、无构建; stop=包络 A 至 E 全核且无实质问题即止
observations: 1) design 正锚括注把 test_patch_backport_applies_all 写作五阶段干净上游全应用，实际该方法在 fixture 上应用四函数，五阶段干净上游等价由 TestEquivalence 实证承载，属文案级偏差不影响判据；2) 测试文件 SCOPE_PREFIX 常量仅定义未被引用，属死结构观察，scope 实际由 rglob 与 SCOPE_FILES 实现且已覆盖全部 20 个修改文件的在范围内集合；3) closure 复跑依赖 CLOSURE_EXTRA_ROOTS 指向引擎树（历史既定环境），缺该变量时 entry_file 全判缺失，属工具环境要求而非账目问题；4) TestAnchors/TestDrift/TestHalfApplied 未显式扩到 final_sync 锚表，其正常路径与幂等由 TestEquivalence 覆盖，两阶段机制由共用实现与既有 exemplar 覆盖；5) 05 范围外音频与桌面前序工作不参与等价（合同既有边界，本轮维持）；6) 仓库版 skill 音频补丁在本机树的重复注入属工具链观察（既有，未展开）；7) L3 观察项不变：runtime-evidence 绑定既有 tar/apk 三哈希，未重建应用；8) 变异仅改载荷注释一个词即被 system_data.rs 逐字节差异击杀，反证等价锚有效
convergence: envelope-covered=yes; prior-root-causes=closed; frontier=empty; observations=disposed
verdict: 放行

说明（≤300 字）：包络 A–E 全核通过。验收树上第五阶段八文件全 patched；53 条替换经全表回放（W5 快照至验收树逐字节一致）证明由真实差异生成，W5 与树差异面恰为这 8 文件。等价测试在验收检出上 OK，整套 24 用例全绿（env 未设 Skip）。C35 在 spec/claims/tasks 三处一致，命令为任务验证串之超串；红日志 failures=1 且指名 system_data.rs，变异仅触载荷。claims f8 复核 214 PASS/0 FAIL 末行 EXIT=0；review 复跑 107/0；顶层 3/0、六域 closure 全 exit 0；runtime-evidence 三哈希不变；树与快照仅 save_state.rs 差异、残渣 0、工作树前后一致。两处文案级观察（design 正锚括注、SCOPE_PREFIX 未用）不影响任何判据，已入 observations。
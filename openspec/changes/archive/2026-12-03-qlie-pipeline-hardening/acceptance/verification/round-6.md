# round-6
verifier: 独立只读终审代理（round-6，≠实施者、只读；不修改实施文件、不提交）
scope: 复核 qlie-pipeline-hardening 的 F 收尾终态：round-5 frontier 三项与观察两项是否真实闭合，及结构门、claims 日志、L2/L3 哈希绑定、反熵
inputs: 引擎树工作树（20 文件改动）与 /tmp/tree-snap 全树 diff；save_state.rs 完整改动段与生产调用点；claims-f7.log；review/cl/六域/runtime-evidence 实际复跑；/tmp/l2f-*/report.json；三件产物与发布二进制 shasum；acceptance/l3（manifest.tsv、notes.md、截图存在性）；acceptance/claims.tsv、02 域 closure.tsv；ORCHESTRATION.md
not-given: 未跑 claims 全量、未做 cargo 全量构建、未重跑 L2/L3 探针与模拟器、未重跑 02.2 手工变异（预算内仅一次定向测试）；首次 cargo 调用因本机 Homebrew rustc 1.94 遮蔽 rustup 而 exit 101 未触测试，故以 rustup 链重跑一次；真机装机未验（用户侧）
commands:
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/qlie-pipeline-hardening → exit 0（107 PASS／0 FAIL）
- CLOSURE_EXTRA_ROOTS=/Users/pengweiye/.pc2android/crysirror bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/qlie-pipeline-hardening → exit 0（3 PASS／0 FAIL）
- 六域逐一 closure（scripts 同前，路径 …/changes/00-harness 至 05-submission）→ exit 0（00 3、01 4、02 4、03 4、04 3、05 4，均 0 FAIL）
- bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh runtime-evidence openspec/changes/qlie-pipeline-hardening/acceptance/l3/manifest.tsv → exit 0（4 PASS）
- PATH="$HOME/.cargo/bin:$PATH" cargo test -p crysirror-qlie --features runtime --lib -- test_hardening_motion_timeline_restored → exit 0（1 passed；44 filtered）
- diff -rq /tmp/tree-snap /Users/pengweiye/.pc2android/crysirror -x .git -x target → exit 1（唯一差异 save_state.rs，与预期一致）
- shasum -a 256 /tmp/crysirror-src-final2.tar /tmp/l3-out3/qlie-run1-CrySirror.apk /tmp/l3-installed3/installed.apk ~/.pc2android/crysirror/target/release/crysirror → exit 0（e34d95d9…、两 APK 同为 4ee768f2…、二进制 8702c13d…）
- tar -xOf /tmp/crysirror-src-final2.tar crates/crysirror-qlie/src/adapter/save_state.rs | diff - ~/.pc2android/crysirror/crates/crysirror-qlie/src/adapter/save_state.rs → exit 0（源档与修复后树同字节）
- git -C /Users/pengweiye/.pc2android/crysirror diff --check → exit 0
frontier: 空
audit-envelope: changed=引擎树 20 文件加仓库 7 文件 1 目录，两树 diff 仅 save_state.rs；invariants=claims 208 PASS 0 FAIL 末行 EXIT=0，review 107 比 0，顶层 3 比 0，六域全绿，runtime-evidence 4 PASS，定向测试绿，三哈希与二进制哈希吻合；exclusions=05 回灌载荷等价性、真机装机、成人截图内容、旧机制下线；probe-budget=一次定向 cargo 测试加全套结构门与哈希复核，无长任务无轮询；stop=不再重跑 claims 或全量构建，不重演变异，不操作模拟器
observations: 一、05 回灌载荷与终态树漂移（10 文件约 −252 加 1150 行）已在 ORCHESTRATION「新发现的问题」记录，属冻结合同外，待用户按 A／B／C 裁定；二、仓库版 pc2android skill 音频补丁在本机树重复注入，属工具链观察，L3 notes 已如实记载；三、本机 Homebrew rustc 1.94 遮蔽 rustup，直接 cargo 报 requires 1.95 且 exit 101，claims 命令以显式 PATH 固定工具链，复跑须同法；四、restore_order 恒等函数在生产 restore 迭代处被调用（save_state.rs 第 973 行），其测试为契约守卫而非死结构；五、02.2 锚已证：motion_timeline_roundtrip 全树零残留，测试改调生产 restore_motion_timeline 覆盖 seek 与无 seek 两分支，生产调用点以存档 seek 为偏移、恢复时刻为原点；六、L2 证据由 /tmp/l2f-*/report.json 的 binary_sha256 与当前二进制绑定，断言行一致，load 场景 cover 窗含重建末帧且 mean 116.8；七、03.1 测量文档引用更早时点报告 c86e 哈希，终验 L2 为 8702 哈希快照，两者时点不同，绑定以 l2f 目录为准
convergence: envelope-covered=yes; prior-root-causes=closed; frontier=empty; observations=disposed
verdict: 放行

说明（≤300 字）：独立复核五项包络全部落地。两项死 seam 全树零残留，预算常量已接生产 pacing 日志且测试钉住 50 与越界边界；四个弱锚均换成生产行为锚（generator 绑定、多 kind 存档往返与分配序、QlieVm 回滚快照、真实池线程）；02.2 去恒等 helper，改调生产恢复函数，定向测试复绿；设计文本与 cover 判据实现一致，两时钟按冻结语义直接比较。结构门、六域、runtime-evidence、claims 日志全部复跑吻合，三件哈希与二进制绑定成立，源档与修复后树同字节。仓库与引擎树状态前后一致，无残渣。05 回灌载荷漂移属合同外，已入观察项待裁。
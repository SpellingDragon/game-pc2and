# 审核包络 r1（冻结于派发前，R41）—— S5 规划期语义与结构审查

- changed: openspec/changes/zero-named-open-m1/{proposal.md,design.md,tasks.md,ORCHESTRATION.md,specs/orchestration/spec.md,acceptance/DOD.md,acceptance/claims.tsv}；changes/{01-delivery-gate,02-willplus-m1,03-aoi-m1,04-pasture-m1,05-srpgstudio-m1,06-artemis-m1,07-bishop-m1,08-integration-and-delivery}/{proposal.md,design.md,tasks.md,specs/*/spec.md,acceptance/closure.tsv,acceptance/derived.tsv}；tests/test_zero_open_gate.py
- invariants: a 六台目标引擎（WillPlus、Aoi、Pasture、SRPG Studio、Artemis、Bishop）均在 D2 域表、一级 tasks、ORCHESTRATION 与对应二级域中全覆盖，且每台引擎的 M1/M2 分界在各域 design.md 中显式造册无伪关闭；b 资源纪律（磁盘紧张复用单一集成树 /tmp/wt-audio、禁止子代理并发编译/打包、计算存储资源由 Ω 统一串行调度）与共享层逐项报批（◉ 停点覆盖 03.5/06.3/06.4 及执行期新增共享需求）在顶层 design/ORCHESTRATION/tasks/spec 与域文档间一致无矛盾；c 症状直译锚 tests/test_zero_open_gate.py 首日真实红灯（C1/C3/C4/C7/C10/C15/C20/C24/C28 实跑 FAIL 且红日志在档），且 05.1 SRPG 音频垂直切片已证绿（C19）；d 所有 36 个叶与 34 条 [C1]–[C34] 承诺通过 validate.sh review/constants/wave/claims s5 且三锚（正锚/负锚/消费者锚）与叶前置均有效无环
- exclusions: 各引擎 Rust 代码实现本身（归 S6 实施与波后/F 阶段独立验证）；外部 CrySirror 仓库既有历史提交；game-pc2and 工作区既有非本变更文件（如用户 studio WIP）
- probe-budget: 每条不变量 ≤3 个探针；同根因变体合并为一条
- stop: frontier 逐条挂不变量字母（a/b/c/d）+ 文件:行最小反例即停；包络外发现只入 observations

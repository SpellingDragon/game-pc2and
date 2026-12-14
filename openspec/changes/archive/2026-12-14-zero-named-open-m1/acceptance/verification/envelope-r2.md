# 审核包络 r2（冻结于派发前，R41）—— S5 规划期 round-1 阻断项修复复审

- changed: openspec/changes/zero-named-open-m1/{proposal.md,design.md,tasks.md,ORCHESTRATION.md,specs/orchestration/spec.md}；changes/{01-delivery-gate,02-willplus-m1,03-aoi-m1,04-pasture-m1,05-srpgstudio-m1,06-artemis-m1,07-bishop-m1,08-integration-and-delivery}/{proposal.md,tasks.md}；tests/test_zero_open_gate.py
- invariants:
  - a 六台目标引擎（WillPlus、Aoi、Pasture、SRPG Studio、Artemis、Bishop）均在 D2 域表、一级 tasks、ORCHESTRATION 与对应二级域全覆盖，每域 design.md 显式造册 M2 结转清册，且 [K1]/[K2] 与 D2 写集跨文档一致无个人路径或旧 worktree 残留
  - b 资源纪律（单一集成树复用、禁子代理自行编译/打包、计算存储资源由 Ω 统一串行调度）与共享层逐项报批（◉ 覆盖 03.5/06.3/06.4 及执行期新增需求）全文档完全一致无矛盾
  - c 症状直译门禁 tests/test_zero_open_gate.py 全部 35 个未实施正锚真实红灯（含 05.4 不再假绿），仅 05.1 垂直切片正锚绿灯，且全部负锚调用与正锚共享的真实门禁检测函数并准确阻断违规样本
  - d 36 叶无悬挂、W0/W1 启动门与 DAG 严格对齐，validate.sh review/constants/wave/claims s5/verify s5 与全部 8 域 closure 均 exit 0
- exclusions: 各引擎 S6 具体实现代码与真机运行结果；外部 CrySirror 历史提交；game-pc2and 既有用户 WIP
- probe-budget: 每条不变量 ≤3 个探针；同根因变体合并为一条
- stop: frontier 逐条挂不变量字母（a/b/c/d）+ 文件:行最小反例即停；包络外发现只入 observations

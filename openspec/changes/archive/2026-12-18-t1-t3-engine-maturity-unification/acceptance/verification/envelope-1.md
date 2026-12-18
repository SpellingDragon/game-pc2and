# S5 独立规划语义审核包络（r1，t1-t3-engine-maturity-unification）

- changed: openspec/changes/t1-t3-engine-maturity-unification/plan.json, openspec/changes/t1-t3-engine-maturity-unification/LOGICAL_PLAN.html, openspec/changes/t1-t3-engine-maturity-unification/proposal.md, openspec/changes/t1-t3-engine-maturity-unification/design.md, openspec/changes/t1-t3-engine-maturity-unification/tasks.md, openspec/changes/t1-t3-engine-maturity-unification/ORCHESTRATION.md, openspec/changes/t1-t3-engine-maturity-unification/specs/orchestration/spec.md, openspec/changes/t1-t3-engine-maturity-unification/acceptance/claims.tsv, openspec/changes/t1-t3-engine-maturity-unification/changes/01-m2-carryover-and-render-derivation/*, openspec/changes/t1-t3-engine-maturity-unification/changes/02-qlie-krkr-census-and-gate/*, openspec/changes/t1-t3-engine-maturity-unification/changes/03-crysirror-t3-l10n-unification/*, openspec/changes/t1-t3-engine-maturity-unification/changes/04-rgss-unified-gate/*, openspec/changes/t1-t3-engine-maturity-unification/changes/05-godot-l10n-and-gate/*, openspec/changes/t1-t3-engine-maturity-unification/changes/06-webview-preflight-and-e2e-closure/*
- invariants:
  - a 症状三件与用户裁决（含全扩 RGSS1/2 与 Godot 3/C#、以及 L0-L5 评估报告全部短板：结转五台素材推导与真机重跑、Downloads SHA 漂移与回归文档纠偏、Artemis 动态分卷、crysirror-scene 既有单测失败、QLIE/KiriKiri 账本与补丁收敛、RealLive/Malie/Siglus 抽取与覆盖挂载及 krkr 适配器优先级、RGSS 断点续跑与 Studio cheat、Godot 通用触屏与缺工具链具名报错、NW.js preflight 分流与 Electron 单作解耦及原生插件阻断、引擎支持分层 Tier 1/2/3 与 L0 边界）均完整溯源至具体叶与契约 C1-C12，无静默收窄或遗漏
  - b 6 域 × 18 叶依赖图与同波并发 touches 完全无交集且无循环；首日症状测试锚（tests/test_engine_maturity_unification.py）未被任何 S6 实施叶列为 touches 写面（防篡改），消费者锚全部指向真实生产入口而非测试路径
  - c architecture.modules 的 path_prefix、ports.symbols、strict_edges 声明边与双仓真实源码（/Users/pengweiye/Documents/codes/game-pc2and 与 /Users/pengweiye/.pc2android/crysirror）一致，不存在必然在 osmp done 触发误拦的未声明既有 import 边或错误文件路径/符号名
  - d 全部 ADR、状态主权与双核心逻辑（4 条时序分叉 + 4 张带三态 failure_post 状态机）语义严谨、风险边界诚实（特别是本机无 Godot 3 / .NET / Mono SDK 时的具名报错与合成夹具闭环边界，绝无假绿承诺）
  - e 独立运行 validate.sh osmp compile/review/witness/claims s5/wave 均 exit 0
- exclusions: S6 代码实现、真实设备/模拟器运行、首日红日志落地（均属签字后 S6 执行阶段）
- probe-budget: 只读抽查 plan.json、全部派生文档与双仓源码，并运行只读结构校验脚本（严禁写改任何仓库文件）
- stop: 完成不变量 a-e 逐项核实与真源码交叉比对，给出完整阻塞项 frontier 或明确放行结论

# Verification round-2: zero-named-open-m1（S5 规划期复审）

verifier: 独立验证子代理（非实施者）：只读执行命令与脚本复核，未参与本变更任何规划与实现
scope: 冻结包络 r2 的四条不变量 a–d 与 round-1 五条 frontier 修复复验
inputs: envelope-r2.md、一级四件套与 ORCHESTRATION.md、8 个二级域全部规划文件、acceptance/claims.tsv 与 red-logs、tests/test_zero_open_gate.py
not-given: 各引擎 S6 具体实现代码与真机运行结果
envelope: openspec/changes/zero-named-open-m1/acceptance/verification/envelope-r2.md sha256=4cc3ffbe85d3cc4e6e449031b81abcd6a5bf27f78878f8893913458c6aedab92

commands:
```
shasum -a 256 openspec/changes/zero-named-open-m1/acceptance/verification/envelope-r2.md -> exit 0 (4cc3ffbe85d3cc4e6e449031b81abcd6a5bf27f78878f8893913458c6aedab92)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh review openspec/changes/zero-named-open-m1 -> exit 0 (全绿，8 域 36 叶锚齐)
bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh constants openspec/changes/zero-named-open-m1 -> exit 0 ([K1]/[K2] 唯一定义 PASS)
bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh wave openspec/changes/zero-named-open-m1 -> exit 0 (叶 0/36，就绪 3：[01-delivery-gate#01.1, 01-delivery-gate#01.2, 05-srpgstudio-m1#05.1]，宽度 3)
CRYSIRROR_SOURCE=/tmp/wt-audio bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh claims openspec/changes/zero-named-open-m1 s5 -> exit 0 (34 条闭合，C1/C3/C4/C7/C10/C15/C20/C24/C28 红且红日志在档，C19 绿)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/zero-named-open-m1/changes/01-delivery-gate -> exit 0 (产品叶覆盖 3)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/zero-named-open-m1/changes/02-willplus-m1 -> exit 0 (产品叶覆盖 3)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/zero-named-open-m1/changes/03-aoi-m1 -> exit 0 (产品叶覆盖 5)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/zero-named-open-m1/changes/04-pasture-m1 -> exit 0 (产品叶覆盖 4)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/zero-named-open-m1/changes/05-srpgstudio-m1 -> exit 0 (产品叶覆盖 5)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/zero-named-open-m1/changes/06-artemis-m1 -> exit 0 (产品叶覆盖 4)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/zero-named-open-m1/changes/07-bishop-m1 -> exit 0 (产品叶覆盖 5)
CLOSURE_EXTRA_ROOTS=/tmp/wt-audio-src bash /Users/pengweiye/.qoder/skills/openspec-multilevel-planning/scripts/validate.sh closure openspec/changes/zero-named-open-m1/changes/08-integration-and-delivery -> exit 0 (产品叶覆盖 7)
CRYSIRROR_SOURCE=/tmp/wt-audio python3 -m unittest -v tests.test_zero_open_gate -> exit 1 (Ran 67 tests in 0.040s，35 FAIL / 32 ok / 0 ERROR；仅 05.1 正锚与 31 负锚通过，05.4 正锚真实 FAIL)
git -C /tmp/wt-audio diff 9a7d1631..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-audio crates/crysirror-image crates/crysirror-scene crates/crysirror-lua | wc -c -> exit 0 (0 字节，共享层零 diff)
python3 只读全量扫描（包络解析、57 份活性文档禁用词、8 域资源/报批一致性、67 单测 AST 共享判定函数审计、36 叶 DAG 拓扑复核） -> exit 0
```

## 不变量凭据

a: 通过。六台目标引擎（WillPlus、Aoi、Pasture、SRPG Studio、Artemis、Bishop）完整覆盖于 openspec/changes/zero-named-open-m1/design.md（D2 表第 23–30 行）、openspec/changes/zero-named-open-m1/tasks.md（第 20–27 行）、openspec/changes/zero-named-open-m1/ORCHESTRATION.md（第三节明细）及全部对应二级域 changes/02..07；各引擎域 design.md 均设「M2 结转清册」专节显式造册（02 域 L21、03 域 L13、04 域 L16、05 域 L17、06 域 L17、07 域 L19）。[K1]/[K2] 经 validate.sh constants 验明唯一定义于 design.md:16–17，proposal.md:19 与 specs/orchestration/spec.md:19 均已统一改用 ~/.pc2android/[K1]/。D2 写集已补齐 01-delivery-gate 下的 skills/pc2android/scripts/pc2android.py 与 skills/pc2android/scripts/crysirror_pad.py 且与 06 域禁止条款（不改写 crysirror_pad.py）零相交。扫描全部 57 份活性文档（排除历史档 round-1.md 与 envelope-r1.md）：wt-m1- 命中 0 次、file:///Users/ 与 file:///tmp/wt- 及任意 file:// 命中 0 次；唯一 1 处「独立 worktree」在 design.md:46 为明确禁令（「严禁为六台引擎分别克隆独立 worktree」），唯一 1 处 `/Users/` 在 design.md:50 为资产卫生守卫禁令示例；tests/test_zero_open_gate.py:26–33 已移除 `/tmp/wt-audio` 硬编码，改由环境变量 CRYSIRROR_SOURCE 注入。

b: 通过。round-1 第 1、2 条 frontier 已完全闭环：全活性文档零 wt-m1-、零「编译/PR 并发」；顶层 proposal.md:21、design.md:37,40,46–47、tasks.md:3,21、ORCHESTRATION.md:5,10,16–24 与全部二级域 changes/01..08 均统一执行单一 CrySirror 集成树（CRYSIRROR_SOURCE）复用、分 crate 零相交写码、禁止子代理自行运行 cargo 编译/打包/模拟器操作（02 域 proposal.md:12 与 03 域 proposal.md:12 均已补齐）、以及全部编译/打包/单模拟器跑机由 Ω 统一串行调度。共享层逐项报批（◉ 共享层报批）在顶层 design.md:15,25,28,39,49,64、specs/orchestration/spec.md:21–29、ORCHESTRATION.md:5,10,12、02–07 全部六引擎域 proposal.md:12 禁止条款与 03.5/06.3/06.4 叶任务行完全一致，且实测 /tmp/wt-audio 共享 crate 相对基线 9a7d1631 diff 为 0 字节。

c: 通过。round-1 第 3、5 条 frontier 已完全闭环：实跑 CRYSIRROR_SOURCE=/tmp/wt-audio python3 -m unittest -v tests.test_zero_open_gate 共 67 tests，结果恰好 35 FAIL / 32 ok / 0 ERROR；32 个 ok 严格由唯一已实施垂直切片 05.1 正锚（test_srpgstudio_audio_vertical_slice_closed）与全部 31 个负锚组成，其余 35 个未实施正锚全部真实红灯。其中 05.4 正锚 test_srpgstudio_event_body_evaluated（tests/test_zero_open_gate.py:576–581）经 check_srpgstudio_event_body（第 242–248 行，匹配 SATD 标题及跨折行正则）修复后在基线真实返回 srpgstudio:event-command-body-satd-open 判 FAIL，假绿已消除。AST 全量审计证实全部 31 个负锚均调用顶层真实门禁判定函数（check_*/evaluate_*），零局部字面量自检；round-1 指出的 21 条引擎域及发布文档退化负锚已全部重构为与对应正锚共用同一 check_* 函数并实测阻断违规样本。

d: 通过。round-1 第 4 条 frontier 已完全闭环：envelope.parse 实测 envelope-r2.md 成功解析出完整四键 invariants（a/b/c/d）。全图 36 叶逐条核验出入度：零入度叶恰好 3 个（01-delivery-gate#01.1、01-delivery-gate#01.2、05-srpgstudio-m1#05.1），与 validate.sh wave 输出（就绪 3、宽度 3）及 W0/W1 启动门严格对齐；所有 W1 首叶（01.3、02.1、02.2、03.1、03.2、03.3、04.1、06.1、07.1）均已显式挂载 01-delivery-gate#01.2 前置；01.1 已接入 01.3 前置（01.3 ⇥ 01.1 ∧ 01.2），03.2 已接入 08.2 前置（08.2 ⇥ 01-delivery-gate#01.3 ∧ 03-aoi-m1#03.2 ∧ 03-aoi-m1#03.5）；全图唯一零出度终叶为 08-integration-and-delivery#08.7（⇥ 08.1..08.6），36 叶无环、零悬挂。validate.sh review、constants、wave、claims s5 及全部 8 域 closure（3+3+5+4+5+4+5+7=36 叶）均 exit 0；本轮报告按 verify.py 语法输出，落盘后即可由编排器执行 validate.sh verify s5 收尾。

frontier: 空

observations: 1) tests/test_zero_open_gate.py 中 01.2 负锚调用 evaluate_steps_tsv_zero_gap 而正锚断言尚未实现的 pc2android.evaluate_delivery_steps_zero_open，01.3 负锚调用 evaluate_audio_plane_evidence 而正锚校验 test_delivery_path.py 与 README.md 升级；二者在 S5 红灯期属合理前置占位且均调用真实顶层判定函数，建议在 S6 实施 01.2/01.3 时将两函数统一收口至 pc2android.py 与 test_delivery_path.py 由生产及正负锚双向共享。2) changes/04-pasture-m1/proposal.md:9 与 changes/07-bishop-m1/proposal.md:9 边界依赖行仍写「无」，而两域 tasks.md 首叶 04.1/07.1 已正确挂载 01-delivery-gate#01.2（DAG 执行权威无误），可择机与 02/03/06 域 proposal.md:9 文面对齐。3) acceptance/red-logs/C19.log 仍为 3 行简短 AssertionError traceback，ORCHESTRATION.md 台账 M1-INIT-02 已补录其 9a7d1631 基线来源说明，F 阶段留档审计口径已闭环。

convergence: envelope-covered=yes; prior-root-causes=closed; frontier=empty; observations=disposed

verdict: 放行

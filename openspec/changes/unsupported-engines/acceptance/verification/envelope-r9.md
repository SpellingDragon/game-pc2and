# 审核包络 r9（冻结于派发前，R41）—— r8 两条 blocker 与五条观察的处置确认

- changed: changes/07-artemis-adapter/specs/artemis-adapter/spec.md（索引行条款改手工同步 + 锚）；changes/07-artemis-adapter/proposal.md（T 裁决段）；changes/05-integration/tasks.md（05.1 五引擎、05.3 ≥5、新增 05.8–05.10）；changes/05-integration/specs/engine-onboarding/spec.md（五个具名测试）；changes/05-integration/acceptance/{closure.tsv 增 05.8–05.10 行并修 05.1/05.2 入口符号、删 05.6 非代码行；derived.tsv 实体锚）；changes/05-integration/design.md（判据定稿注）；一级 tasks.md（mermaid W2/W3/W4/W5 节点、W2 行定稿、W3 增三行）；changes/07-artemis-adapter/tasks.md 与 changes/08-prison-adapter/tasks.md（07.6/08.10 验证命令追加索引行 grep 锚）；一级 design.md（D2 07「Artemis 段」、08 引 04-nekopack-adapter）；changes/06-srpgstudio-adapter/design.md（SDTS 头字段范围 0x00..0x11F 对齐 proposal）；tests/test_engine_onboarding.py（类名 EngineOnboardingTests → TestEngineOnboarding，含子进程类路径字符串——只改类名，用例名不动）
- invariants:
  - a 07 spec 索引行条款与 D2/07 design/07 tasks 一致：声明「手工同步」与「⊘ 改该工具」，全文无「MUST 由 `tools/native_api_inventory.py` 再生产出」「停在 ◉」残留；07 proposal 的 T 段无「T 边界缺口」「一并报 Ω」旧文，含「Ω 2026-12-05 晚」裁决。
  - b 05 域接线齐备：05-integration/tasks.md 含 05.8/05.9/05.10 三行，每行验证命令含对应具名测试（test_srpgstudio/test_artemis/test_prison_apk_reaches_title）；05.1 为五引擎签名；05.3 验证为 ≥5。
  - c 05 锚与账：05 spec 含五个具名 `test_*_apk_reaches_title`；closure.tsv 含 05.8–05.10 三行且 e2e/recovery 同名；derived.tsv 无 `test_*` 通配，invalidated_by/rebuilt_by 均为已声明符号；closure.tsv 无 `.md` entry_file 行。
  - d 一级 tasks：mermaid W2/W3 节点无 `06.x` 占位、W4「五份」、W5 含 05.8-05.10 与 ×5；W2 清单行以 06.2–06.3/07.2–07.3/08.2–08.5 定稿；W3 段含 06.4–06.6、07.4–07.7、08.6–08.10 三行。
  - e 07.6 与 08.10 叶行验证命令各含索引行锚：`grep -q '\[artemis\](artemis.md)' docs/native-api/README.md` 与 `grep -q '\[prison\](prison.md)' docs/native-api/README.md`。
  - f D2 标签：07 行 NATIVE_ADAPTERS 为「Artemis 段」；08 行的证据档路径为 `changes/04-nekopack-adapter/`；06 design 的 SDTS 头字段范围 `0x00..0x11F` 与 proposal 一致。
  - g 结构门与红集分类：`validate.sh sub` 05/06/07/08 均 exit 0；`review` 一级 exit 0；`closure` 05（带 `CLOSURE_EXTRA_ROOTS=<CrySirror checkout>`）FAIL 全部属「实施待红」——仅 05.2 三锚未实现与 05.4/05.5/05.8–05.10 的 e2e 未引用 entry_symbol（桩测未落地），无 entry_file 类型/缺失或通配锚类形态红；`python3 -m unittest tests.test_engine_onboarding` 仍为首日红形态（6 failures / 5 skips，用例名未变）。
  - h r8 历史不可变：acceptance/verification/round-8.md 未被改写（frontier 两条仍在，observations 六条仍在）。
- exclusions: 06/07/08 的其余内容（r8 已 PASS 的 a–e、h 项不重审）；/tmp 叶实现工作树；CrySirror 仓内文件（05.2 的 entry_file 只借 CLOSURE_EXTRA_ROOTS 解析，不作内容审查）；r1–r8 报告正文（本轮不得读取，a–h 自证）。
- probe-budget: 每条不变量 ≤3 个探针，总工具调用 ≤40。
- stop: 任一不成立即 blocker 入 frontier；全部成立则 frontier 空、verdict 放行。

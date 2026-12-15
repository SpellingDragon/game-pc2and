<!-- 只编排：本文件仅列域与收尾项；启动门：逻辑执行计划签字且首日红在档；波次=汇报分组，解锁=依赖入 main -->

```mermaid
graph TD
  W0["W0: 逻辑计划签字与首日红"] --> W1["W1: 01-docs-and-inventory#01.1, 03-shared-layer#03.1, 04-zero-open-gate#04.1, 05-playable-loop-remediation#05.1, 05-playable-loop-remediation#05.2, 05-playable-loop-remediation#05.3, 05-playable-loop-remediation#05.4, 05-playable-loop-remediation#05.5, 05-playable-loop-remediation#05.6, 05-playable-loop-remediation#05.7, 05-playable-loop-remediation#05.8"]
  W1 --> W2["W2: 01-docs-and-inventory#01.2, 01-docs-and-inventory#01.3, 01-docs-and-inventory#01.4, 02-long-tail#02.1, 02-long-tail#02.2, 02-long-tail#02.4, 02-long-tail#02.5"]
  W2 --> W3["W3: 02-long-tail#02.3, 03-shared-layer#03.2"]
  W3 --> W4["W4: 04-zero-open-gate#04.2"]
  W4 --> W5["W5: 04-zero-open-gate#04.3"]
  W5 --> W6["W6: 04-zero-open-gate#04.4"]
  W6 --> W7["W7: 04-zero-open-gate#04.5"]
  W7 --> W8["W8: 04-zero-open-gate#04.6"]
  W8 --> WF["F1-F4 收尾门禁"]
```

- [x] 01 域 changes/01-docs-and-inventory/：统一五类裁定术语与生成工具：inventory 五引擎 profile、Pasture 宿主替代重标、Artemis 政策白名单固化 —— 验证：bash scripts/validate.sh leaf status openspec/changes/m2-zero-unadjudicated-open
- [x] 02 域 changes/02-long-tail/：五台引擎逐台建立 open-ledger.tsv，将全部长尾 Open/SATD/未达分母裁定归入五类终态并修文档漂移，WillPlus 零遗留回归 —— 验证：bash scripts/validate.sh leaf status openspec/changes/m2-zero-unadjudicated-open
- [x] 03 域 changes/03-shared-layer/：共享文本布局 GlyphRun 控制字符统一过滤与共享 Lua 快照债裁定，作为上游公共 PR 交付 —— 验证：bash scripts/validate.sh leaf status openspec/changes/m2-zero-unadjudicated-open
- [x] 04 域 changes/04-zero-open-gate/：通用清册扫描器与单层零未裁定门禁测试、资源预处理替代绑定、delivery_gate 接入、发布文档与真机证据绑定 —— 验证：bash scripts/validate.sh leaf status openspec/changes/m2-zero-unadjudicated-open
- [x] 05 域 changes/05-playable-loop-remediation/：对 M1 未正确可玩闭环的引擎在 M2 一并修复：Bishop Game 场景黑屏与缺口、SRPG 渲染、Artemis 双推进与夜间异常、QLIE 长时/存档 panic；WillPlus 输入口径复核 —— 验证：bash scripts/validate.sh leaf status openspec/changes/m2-zero-unadjudicated-open
- [x] F1 基线外零改动：写面仅允许 openspec, skills, tests —— 验证：test -z "$(git diff --name-only HEAD -- . ':!openspec' ':!skills' ':!tests')"
- [x] F2 全量门禁：结构审查与见证校验全绿 —— 验证：bash scripts/validate.sh review openspec/changes/m2-zero-unadjudicated-open && bash scripts/validate.sh witness openspec/changes/m2-zero-unadjudicated-open
- [x] F3 DoD 逐条：直译锚转绿、承诺表与独立验证放行 —— 验证：bash scripts/validate.sh claims openspec/changes/m2-zero-unadjudicated-open f && bash scripts/validate.sh verify openspec/changes/m2-zero-unadjudicated-open f
- [x] F4 归档待裁：生成完成导览并停于法定停点待用户明示 —— 验证：bash scripts/validate.sh review openspec/changes/m2-zero-unadjudicated-open

# Proposal: m2-zero-unadjudicated-open

## Why

v2.8.2 宣称零具名 Open，但六台引擎清册约六百项长尾 Open/SATD 实际按 M2 分层豁免挂起、门禁照样放行，且 Open/Unsupported/宿主替代/不可达口径混用。M2 按五类终态逐行裁定落账（能由格式转换解决的资源类由 pc2android 预处理替代），把交付门禁切为实质零 Open 单层规则，共享层走预批 ADR 公共 PR。2026-12-15 人类扩域裁决：凡 M1 未达成正确可玩闭环的引擎（Bishop 黑屏与缺口、SRPG 纸面通过、Artemis 夜间异常与双推进、QLIE 长时/存档 native session panic）均在 M2 一并修复，WillPlus 复核输入口径。

### 用户原话症状

- **P1**：「仅归档与口径规范」
- **P2**：「对于资源类型的处理，只要能够通过格式转换解决的，都可以跳过实现，保持open。相关问题通过Pc2and的资源预处理逻辑解决」
- **P3**：「完整多级+fork基线」
- **P4**：「bishop的包游玩时黑屏，这个问题在这次是否也修复了」
- **P5**：「注意到七人之前游玩一个场景，到晚上的时候报异常卡死。还注意到七人每次按压抬起会连续过两条对白」
- **P6**：「另外QLIE的似乎有长期运行内存泄漏的情况，或者就是save界面加载有内存访问冲突情况，经常发现在持续游玩时或者进入save时提示native session paniced，也需要关注」

### 必答一问

- 问：M2 全部完成后，门禁还会对任何一台引擎放行一条未裁定的 Open 吗？
- 答：不会——五台引擎逐行建 open-ledger.tsv 归入五类终态，门禁改单层零未裁定扫描并拒绝任何分层豁免回流，交付评估遇未裁定即阻断。

## What Changes

- **01-docs-and-inventory**（M2-01 文档口径与 native_api_inventory）：统一五类裁定术语与生成工具：inventory 五引擎 profile、Pasture 宿主替代重标、Artemis 政策白名单固化
- **02-long-tail**（M2-02 长尾分母裁定归档）：五台引擎逐台建立 open-ledger.tsv，将全部长尾 Open/SATD/未达分母裁定归入五类终态并修文档漂移，WillPlus 零遗留回归
- **03-shared-layer**（M2-03 共享层专项 ADR（预批））：共享文本布局 GlyphRun 控制字符统一过滤与共享 Lua 快照债裁定，作为上游公共 PR 交付
- **04-zero-open-gate**（M2-04 门禁单层零未裁定切换）：通用清册扫描器与单层零未裁定门禁测试、资源预处理替代绑定、delivery_gate 接入、发布文档与真机证据绑定
- **05-playable-loop-remediation**（M2-05 M1 未闭环引擎修复（用户扩域裁决））：对 M1 未正确可玩闭环的引擎在 M2 一并修复：Bishop Game 场景黑屏与缺口、SRPG 渲染、Artemis 双推进与夜间异常、QLIE 长时/存档 panic；WillPlus 输入口径复核

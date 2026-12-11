# 审核包络 r10（F 阶段末轮，冻结于派发前，R41）—— 五引擎交付验收与归档门确认

- changed: 五引擎适配器交付修复批（Aoi 键表/标题选框/存窗键；Artemis uitrans adv 词表、基调用帧、音频回执、标题 config 链；Pasture ui_owns 屏幕态输入门、DATA 窗容器美术、剧情记录普查；Bishop 标题体测量与消息走查两相确认；SRPG 零售名摘要钉对齐）；交付 harness 判据修正（Pasture 模态链重排为占用→确认→窗内空白、Artemis config 开屏日志边沿与 config-close 重建步）；五张上游 PR 的单引擎单提交重压与资产清洗；F1/F2 门禁执行
- invariants:
  - a 五台同件交付零失败：每台运行日志含 `delivery_path=<engine>:N/M:none`，且本仓可读证据 tsv 的 artifact sha 与 installed sha 相同
  - b F1 契约 diff=∅：五张 PR 的提交对共享 crate（crysirror-core、crysirror-runtime、crysirror-text）零文件改动
  - c PR 资产面：五张 PR 提交的增行不含游戏名、个人绝对路径、剧情与界面原文（扫描零命中）
  - d Downloads 即验收工件：五件 sha 与证据 tsv / 台账记录逐字节一致
  - e F2 门禁：python 发现式全测 OK（两模块具名排除）；workspace 全测仅 6 个 crysirror-bgi-integrated 基线行为漂移（归属性具名排除）
  - f 计划 DoD（D5a）：五台交付验收通过即引擎接入成功，台账 W5-EV111–115 与 Downloads 五件在位
- exclusions: 6 个 crysirror-bgi-integrated 基线漂移测试（归属：W5-EV110，本计划各分支对该 crate `git diff` 为零）；`respect-model-translation` 的两个未跟踪红锚测试模块（另一在途变更，0/6 任务，红先行属预期）；设备门控 skip 38 项（无模拟器/无零售数据的环境跳）；round-1..round-9 报告正文（s5 轮，不重审；f 轮只审交付面）
- probe-budget: 每不变量 ≤3 个探针，总工具调用 ≤50
- stop: 任一不成立即 blocker 入 frontier；全部成立则 frontier 空、verdict 放行、convergence 依次 yes/closed/empty/disposed
- a: 五台运行日志：`/tmp/p2a-q10-aoi.log`（aoi:0，28/30）、`/tmp/p2a-q12-pasture.log`（pasture:0，30/30）、`/tmp/p2a-q17-artemis.log`（artemis:0，11/27）；SRPG `2d1ab4eb` 与 Bishop `1ddd466b` 的同件记录见台账 W5-EV104/EV107 与 `/tmp/p2a-same-artifact-{srpg,bishop}.log`；证据 tsv：`/tmp/evidence-delivery-{aoi,pasture,artemis}/delivery-evidence.tsv`（artifact=installed 逐字节同 sha）
- b: 五分支各提交 `git show --name-only -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text` 均为空（0 文件）
- c: 五提交 `git show` 增行扫描（游戏名/个人路径/界面原文词表）零命中；清洗面与摘要钉改造见 W5-EV114
- d: ~/Downloads 五件 sha：Dragon `19958bb2…`、被隔离的人们 `0258071f…`、新説魔法少女 `2d1ab4eb…`、黒の教室 `1ddd466b…`、七人の孕女 `18db23ed…`，与各证据 tsv/台账一致
- e: `/tmp/p2a-f2-python2.log`：Ran 643 tests，OK（skipped=38），exit 0（排除 `test_hymt3_respect_model`、`test_glossary_no_hardcoding` 两未跟踪模块）；`/tmp/p2a-f2-workspace.log`：全测红集仅 crysirror-bgi-integrated 6 例（归属证据 §exclusions）
- f: 台账 W5-EV111–115 五条在场；Downloads 五件在位（`ls ~/Downloads/*CrySirror.apk` 五件）

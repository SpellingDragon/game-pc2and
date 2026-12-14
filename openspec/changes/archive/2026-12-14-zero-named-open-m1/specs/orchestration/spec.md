# Orchestration Delta: zero-named-open-m1

## ADDED Requirements

### Requirement: 具名 Open 禁入交付门 [C1]

交付门禁 MUST 把所有 M1 范围内的引擎具名 `Open`、`Pending`、`Partial` 及验收 `gap` 视为未达标交付，MUST NOT 以「具名缺口」放行进入 `~/Downloads`；仅经静态与运行时实证原游戏本身不存在的功能可记为 `absent`。

#### Scenario: 含 M1 具名 Open 的引擎被门禁拦截

- Given 任一目标引擎（WillPlus、Aoi、Pasture、SRPG Studio、Artemis、Bishop）仍存在 M1 清单内的具名 `Open`、`Pending`、`Partial` 或验收 `gap`
- When 运行 `tests/test_zero_open_gate.py` 交付门禁检查
- Then 门禁以非零退出并逐条列出未清零的具名 Open 锚点，拒绝放行交付

#### Scenario: 未达标旧交付包先移出交付目录且延后更新对外文档

- Given `~/Downloads` 中存在先前按旧口径放行的未达标 CrySirror APK
- When 执行 `01.1` 移出暂存叶
- Then 未达标 APK 被可逆移至 `~/.pc2android/[K1]/` 并落盘 SHA-256 台账，且在全部六台与 `09.4` 过门前 MUST NOT 修改 `skills/pc2android/CHANGELOG.md` 宣称已达标

### Requirement: 共享层改动逐项报批门 [C2]

本变更实施期间，任何涉及修改 CrySirror 共享 crate（`crates/crysirror-{core,runtime,text,audio,image,scene,lua}/`）的任务 MUST 在写码前停在法定停点 `◉ 共享层报批`，向用户提交改动范围、ADR 依据与影响面并获明确批准后方可实施；未经批准的共享层 diff MUST 在集成与 F1 门禁中被拦截。

#### Scenario: 未获批准改动共享 crate 被阻断

- Given 某引擎域任务试图在未经用户报批的情况下改动 `crates/crysirror-lua/` 或 `crates/crysirror-runtime/`
- When Ω 审单或 F1 契约门禁检查该分支相对基线的共享层 diff
- Then 检查返回非空 diff 报错并拒绝合入，必须先回退或停在 `◉ 共享层报批` 等待批复

### Requirement: M1/M2 分层结转与五平面收口门 [C3]

本变更只承接 M1 可玩闭环清零，M2 长尾分母 MUST 在各引擎域 `design.md` 中显式造册结转且 MUST NOT 伪装为已关闭；每台引擎放行入 `~/Downloads` 前 MUST 通过升级后的五平面真机交互验收（控制、菜单/模态/存读、翻译、核心玩法、音频实机非静音）并绑定最终 APK SHA-256。

#### Scenario: 无实机音频非静音证据不得放行

- Given 某台引擎四面截图无失败但未采集到实机音频播放轨非静音实证
- When 运行 `08` 集成交付域的五平面真机验收
- Then 验收判红，拒绝将该 APK 放行至 `~/Downloads`

#### Scenario: M2 结转项独立造册不混入已关闭清单

- Given 某引擎完成全部 M1 清零叶
- When 审查该域 `design.md` 与 `SATD.md`
- Then M2 结转清册完整列出所有尚未清理的冷门分母/长尾项，未把 M2 项标为已关闭

### Requirement: 译文控制字符清洗与引擎字形防御门 [C39]

所有经 `pc2android` 生成或导入的译文与运行时覆盖表 MUST 阻断除合法空白排版字符外的 Unicode `Cc` 控制字符及结构化泄漏垃圾，且 CrySirror 引擎侧 `GlyphRun` 提交边界（`crysirror-krkr` 与 `crysirror-willplus`）MUST 在零共享 crate 改动的前提下跳过非排版控制字符，防止 `crysirror-scene` 报 `invalid positioned glyph` 致命停机；用户反馈的 KiriKiri 样本 MUST 通过模拟器关键路径实操复现与 SHA-256 绑定验证。

#### Scenario: 含退格控制符的污染译文被生成门禁与回写闸门拦住且引擎不崩溃

- Given 译文或旧对照表包含 `\x08oxed{` 等退格控制符与结构化泄漏内容
- When 运行 `tests/test_glyph_control_l10n_guard.py` 或在模拟器推进 KiriKiri 反馈样本关键路径
- Then 生成校验与回写闸门拒绝污染条目进入产物，且引擎渲染层对控制字符安全降级零崩溃


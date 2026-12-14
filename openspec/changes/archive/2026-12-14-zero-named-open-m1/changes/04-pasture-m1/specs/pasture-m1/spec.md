# Spec: pasture-m1

## Requirements

### Requirement: Pasture 动态音频点与画廊委托网络技能四屏交互闭环 [C15]

`crysirror-pasture` MUST 解析 `audio_sites.rs` 全部 10 处动态音频触发点并接通 BGM 循环播放，且 MUST 实现标题画廊、委托行点击、网络格点击与技能购买四屏真实交互，MUST NOT 触发 `Open:` 失败。

#### Scenario: 四屏交互与动态音频触发均闭环成功

- Given 玩家从主界面分别进入画廊、委托、网络、技能屏执行选择/购买操作并触发动态音频点
- When `PastureVm` 步进处理输入
- Then 状态按原生规则更新并提交有效视觉/音频命令，不抛出 `Open:` 错误

### Requirement: Pasture 隔离体检核心循环与病人记录选项菜单 [C16]

`crysirror-pasture` MUST 实现 `examination-flow` 五屏体检闭环、`patient-records` 逐条更新与 `choice-menus` 选项消费，并关闭 `SATD-pasture-examination-flow`。

#### Scenario: 完成一名病人完整隔离体检并回写档案

- Given 会话进入隔离体检流程并完成身份确认、部位检查与结果判定
- When 体检收尾步进完成
- Then 病人记录块按原生偏移更新且 `rules::behaviour("examination-flow")` 状态为 `Implemented`

### Requirement: Pasture 游玩路径条件剧情调度与故事命令闭环 [C17]

`crysirror-pasture` MUST 解码并执行游玩主链触达的条件调度表、故事命令 kind 与场景体，且 MUST 移除临时交付桥。

#### Scenario: 连续多日故事推进不触发未实现命令 Open

- Given 会话推进包含条件分支、选项与状态写入的多页故事
- When `story.rs` 状态机执行每条记录
- Then 状态按条件分支正确推进，无 `is not implemented for script record` 错误

### Requirement: Pasture 原生存档 save.dat 双向映射恢复 [C18]

`crysirror-pasture` MUST 将导入的原生 `save.dat` 槽记录完整映射恢复为活 `GameState`，并支持导出等价字节，截断或损坏存档 MUST 具名拒绝且不破坏当前会话。

#### Scenario: 导入原生存档后正确恢复天数与病人状态

- Given 合法 21 槽 `save.dat` 镜像
- When 执行 `import_original` 并选槽载入
- Then 会话天数、13 名病人字段与进度状态与存档字节一致

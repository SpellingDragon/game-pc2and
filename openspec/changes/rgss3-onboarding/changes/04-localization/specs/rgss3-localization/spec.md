# Spec: rgss3-localization

## ADDED Requirements

### Requirement: rvdata2 往返保险 [C1]

Marshal 读写 MUST 对非文本单元字节等价（除被译字符串）；任何结构漂移 MUST 拒绝该文件。

#### Scenario: 非文本字节漂移

- Given 一个仅译姓名条的 Actors.rvdata2
- When 往返比对
- Then 除姓名外字节全等，`non_text_bytes_changed` 负例通过

### Requirement: 标准表定位 [C2]

译文 MUST 按 `rpgvx:<file>#<index>` 键定位；原文漂移 MUST 拒绝该条并记修复，
MUST NOT 截断或补行。

#### Scenario: 键漂移

- Given 游戏更新后同键原文变化
- When 应用旧译文
- Then 该条拒绝、计数 +1，`key_drift_rejected` 通过

### Requirement: 零原目录改写 [C3]

翻译构建 MUST 只写产物（重打包 `Game.rgss3a`）；游戏原目录哈希 MUST 不变。

#### Scenario: 原目录漂移

- Given 翻译构建完成
- When 对比原目录哈希
- Then `source_tree_drift` 判红

### Requirement: 中文字体 [C4]

译文含游戏字体缺口的码点时 MUST 注入思源黑体并保证标题/对话无缺字。

#### Scenario: 缺字

- Given 未注入字体
- When 渲染中文对话
- Then `glyph_gap_visible` 判红

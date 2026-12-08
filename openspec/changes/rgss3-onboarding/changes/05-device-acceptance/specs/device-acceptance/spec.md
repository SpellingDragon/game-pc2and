# Spec: device-acceptance

## ADDED Requirements

### Requirement: 真机全路径 [C1]

交付构建 MUST 在真机完成 V1-V4（安装/标题/新游戏/对话/存档/读档/继续）；
桌面证据 MUST NOT 替代。

#### Scenario: 桌面证据冒充

- Given 验收报告仅含桌面截图
- When ⚙runtime-evidence 校验
- Then `desktop_only_evidence` 判红

### Requirement: 证据绑定构建 [C2]

source/artifact/installed 三层 SHA-256 MUST 一致（同一次构建）；⊘ 缺任一层即不通过。

#### Scenario: impl 安装包漂移

- Given 安装包与 artifact 哈希不一致
- When 校验 manifest
- Then 判红并要求重装重验

### Requirement: 触摸与音频 [C3]

触摸键位 MUST 全键位可交互；音频 MUST BGM/SE 有声且音量持久化（⊘ 静音为 0 的
IniFile 陷阱复发）。

#### Scenario: 音量 0

- Given 音量 ini 读取失败回退 0
- When 启动 BGM
- Then `silent_volume_zero` 判红

### Requirement: 作弊与翻译管线验收 [C5]

验收构建 MUST 同时验证两条管线：`--localization-source workbook|hymt3` 的译文
MUST 进入重打包的 `Game.rgss3a` 且设备对话显示中文、字形完整；`--cheat` 的数值
改写（价格取负 / 经验高位加 1）MUST 在 rvdata2 中可验证，rgss3 MUST 属作弊适用
引擎（⊘ 静默跳过）。

#### Scenario: 作弊静默跳过

- Given rgss3 构建携带 `--cheat`
- When 检查适用引擎列表与 rvdata2 数值
- Then 数值已变且 `cheat_silent_skip` 负例通过

### Requirement: 合规随包 [C4]

APK MUST 含 GPL-3.0 文本与源码入口；验收记录 MUST 绑定构建 sha。

#### Scenario: 合规缺失

- Given 检查 APK licenses
- When 缺 GPL/源码入口
- Then `gpl_entry_missing` 判红

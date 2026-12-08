# Spec: pack-rgss3

## ADDED Requirements

### Requirement: rgss3 探测 [C1]

`--engine auto` MUST 在 `Game.ini` Library=RGSS30x 且 `Game.rgss3a` 存在时判定 rgss3；
MV/MZ 匹配 MUST 优先且互斥（⊘ 双重识别）。

#### Scenario: MV 误判

- Given 同时含 `js/rpg_core.js` 与 `Game.ini` 的项目
- When 探测
- Then 判 rmmv，`rmmv_false_positive` 负例通过

### Requirement: 暂存字节保真 [C2]

`Game.rgss3a`/`Game.ini`/`Audio/Fonts`/`PublicData` MUST 原样暂存（哈希一致）；
字体缺失 MUST 注入占位并记录，⊘ 静默跳过。

#### Scenario: 暂存漂移

- Given 暂存后哈希与原文件不一致
- When 比对
- Then `rgss3_stage_hash_drift` 判红

### Requirement: GPL-3.0 随包 [C3]

组装产物 MUST 含 `assets/licenses/GPL-3.0.txt` 与源码入口（fork 仓库 pin 提交）；
⊘ 缺失即阻断发布。

#### Scenario: 许可缺失

- Given APK 内无 GPL 文本/源码入口
- When 检查
- Then `gpl_entry_missing` 判红

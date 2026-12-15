## Purpose

c7 裁决：扩展主 spec glyph-control-and-l10n-guard 的 MODIFIED delta——保留引擎侧 GlyphRun 防线，新增共享文本布局统一过滤与共享 Lua 快照债归档。

## MODIFIED Requirements

### Requirement: CrySirror 引擎侧 GlyphRun 控制字符零崩溃防御

非 M1 引擎原生未汉化脚本的控制字符在共享文本布局提交前统一过滤，场景层对控制字符的具名拒绝防线保留。

#### Scenario: 共享布局过滤覆盖非 M1 引擎 [C116]

- **WHEN** 共享布局处理含控制字符的位置字形
- **THEN** 控制字符被过滤且场景层拒绝仍在

## ADDED Requirements

### Requirement: 共享 Lua 虚拟快照债裁定

共享 Lua VM 不实现全态序列化，快照保持具名拒绝并在账本与术语文档归档。

#### Scenario: 共享 Lua 快照债归档 [C117]

- **WHEN** 检查快照拒绝路径与账本
- **THEN** 具名拒绝保持且账本标 unsupported 归档

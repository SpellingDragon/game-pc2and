# Proposal: 03-shared-layer

## Why

M2-03 共享层专项 ADR（预批）：共享文本布局 GlyphRun 控制字符统一过滤与共享 Lua 快照债裁定，作为上游公共 PR 交付

## What Changes

- `03.1`：共享层 ADR+公共 PR：非 M1 引擎原生未汉化脚本的 GlyphRun 控制字符在共享文本布局提交前统一过滤，场景层防线保留
- `03.2`：共享 Lua 快照债 ADR 裁定：不实现全态序列化，Bishop/Artemis 等快照具名拒绝保持并在账本与术语文档归档

## 边界与依赖

- 依赖：无
- 被依赖方：无
- 接口面：crysirror-text/crysirror-scene 共享提交边界；docs/validation/glyph-control-shared.md 行为证据
- 禁止：禁止把过滤逻辑私有化到单个引擎适配器；禁止未走共享 ADR 直接修改共享 crate 契约

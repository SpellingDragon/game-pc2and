# Proposal: 04-localization

## 边界与依赖

- 依赖：03-pack-integration
- 被依赖方：05（设备验收须含译文显示）。
- 接口面：标准表 TSV（`key/source/target/context/terms`，键 `rpgvx:<file>#<index>`）；
  `--localization-source` 复用（hymt3/workbook/auto）；译文写入产物。
- 禁止：改写游戏原目录；篡改非文本单元（Marshal 二进制保真）。

## Why

RPG Maker VX Ace 文本在 `Data/*.rvdata2`（Map 事件 401/405、CommonEvents、数据库
Items/Skills/Armors 等）与 System 文本中；档案外/内置均需零原目录改写的翻译链路，
并注入中文字体（思源黑体）。

## What changes

1. rvdata2 Marshal 读写（Ruby Marshal 4.8 与 RGSS UTF-8 标记），定位可译文本单元。
2. 标准表抽取/回写（`rpgvx:` 键），翻译按 key 定位、原文漂移拒绝。
3. 回写产物：重打包 `Game.rgss3a`（条目级重加密）或覆盖包；非文本字节保真。
4. 字体替换：`VL-Gothic-Regular.ttf` 占位替换为含中文字形的字体（思源黑体注入）。

## 症状锚

构建后游戏内对话为中文且字形完整；原目录哈希不变。

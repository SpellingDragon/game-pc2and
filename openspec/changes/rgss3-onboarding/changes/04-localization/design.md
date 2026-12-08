# Design: 04-localization

符号见 SKILL §〇。静态决策（D 表）。

## D1 文本单元（rvdata2）

| 文件 | 单元 |
|---|---|
| `Data/Map*.rvdata2` | 事件指令 401/405 文本、选项 402 字符串 |
| `Data/CommonEvents.rvdata2` | 同上 |
| `Data/{Items,Weapons,Armors,Skills,States,Actors,...}.rvdata2` | 名称/描述 |
| `Data/System.rvdata2` | 术语表/项名 |

Marshal 4.8 + RGSS 字符串 `:E true`（UTF-8）与假名转义；读写往返必须字节等价
（除被译单元）。

## D2 标准表

- 键：`rpgvx:<Data 内相对路径>#<单元序号>`（与 MV 的 `rpgm:` 同构）。
- 抽取→TSV→译文→按 key 回写；原文漂移拒绝该条并记修复。
- `--localization-source`（auto/workbook/hymt3）复用现有核心。

## D3 回写与重打包

| 通道 | 规则 |
|---|---|
| 重打包 `Game.rgss3a` | RGSSAD v3 条目重加密（保持 v3 不变）、非文本条目字节保真 |
| 覆盖包（备选） | 若重打包风险高，写覆盖档案由生成器优先加载（须引擎侧确认） |

默认重打包：档案是唯一真相，避免第二读路径。

## D4 字体

- 注入思源黑体（Noto Sans SC）为 `Fonts/VL-Gothic-Regular.ttf` 替代（04 与 02 占位点
  同源）；缺字判定沿用 02 域。

# Capability Spec: krkr-localization

### Requirement: 提取保真 [C6]

`.ks` 文本单元提取必须保真：控制码/标签不参与匹配切分，未命中条目整条字节原样保留。

#### Scenario: 未命中条目字节一致

- Given 含命中与未命中条目的合成 XP3
- When 提取并注入后重打包、重新读取
- Then 未命中文本条目与原始字节完全一致

### Requirement: 译文编码 UTF-8 BOM [C7]

译文以原文件编码族写出（UTF-16LE/UTF-8 保持同族与 BOM 态；cp932 源全命中时晋升 UTF-8 BOM），与 CrySirror `decode_auto` 对齐；未命中条目字节保真优先，cp932 源含未命中条目时整文件跳过。

#### Scenario: 中文译文可解码

- Given catalog 含中文译文
- When 覆盖包被 CrySirror reader 解码
- Then 译文字符串与 catalog 逐字符一致

### Requirement: 覆盖包可被交叉读 [C8]

`<game>-loc.xp3` 必须通过 `run_crossread.sh krkr <path>` exit 0；覆盖语义裁决（compound mount 或 KrkrPatch.json）记录于 design。

#### Scenario: 覆盖包解析失败即红

- Given 字节翻转的覆盖包
- When 运行交叉读探针
- Then exit 非 0

### Requirement: 原始档案零改写 [C9]

生成覆盖包前后游戏根 hash_tree 完全一致；任何原始档案字节变化即失败。

#### Scenario: 哈希不变断言

- Given 覆盖包生成流程
- When 流程结束
- Then hash_tree 前后相等且 `original_unchanged` 为 True

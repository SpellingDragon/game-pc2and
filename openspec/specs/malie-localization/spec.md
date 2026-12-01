# Capability Spec: malie-localization

### Requirement: pack 提取保真 [C14]

pack 档案内文本条目提取保真：未命中条目字节原样，条目头/索引随重打包重建且语义不变。

#### Scenario: 未命中条目字节一致

- Given 含命中与未命中条目的合成 pack
- When 提取并注入后重打包、重新读取
- Then 未命中文本条目与原始字节完全一致

### Requirement: 译文 UTF-8 通道 [C15]

译文以 UTF-8 写入，与 `decode_text` 的 UTF-8 分支对齐；不得回退 Shift-JIS。

#### Scenario: 中文译文可解码

- Given catalog 含中文译文
- When 覆盖包被 CrySirror reader 解码
- Then 译文字符串与 catalog 逐字符一致

### Requirement: 覆盖包可被交叉读 [C16]

覆盖包必须通过 `run_crossread.sh malie <path>` exit 0。

#### Scenario: 损坏覆盖包被拒绝

- Given 字节翻转的覆盖包
- When 运行交叉读探针
- Then exit 非 0

### Requirement: 原始档案零改写 [C17]

生成覆盖包前后游戏根 hash_tree 完全一致。

#### Scenario: 哈希不变断言

- Given 覆盖包生成流程
- When 流程结束
- Then hash_tree 前后相等且 `original_unchanged` 为 True

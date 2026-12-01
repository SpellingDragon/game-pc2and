# Capability Spec: reallive-localization

### Requirement: Seen 文本提取保真 [C10]

文本字段提取按 Nls char_len 语法边界切分；未命中条目与字节码结构（指令、偏移）逐字节保真。

#### Scenario: 未命中条目字节一致

- Given 含命中与未命中文本的合成 Seen
- When 提取并注入后重新读取
- Then 未命中条目与指令流字节完全一致

### Requirement: 译文 GBK 重编码 [C11]

译文以 GBK 写入并使 NLS 解码为 gbk；字节长变化触发跳转偏移重定位，⊘ 截断或静默移位。

#### Scenario: 长度变化后偏移仍正确

- Given 译文与原文长度不同的条目
- When 重打包并经 CrySirror VM 解析
- Then 所有跳转目标与重建前语义一致（探针 exit 0）

### Requirement: 覆盖产物可被交叉读 [C12]

覆盖产物（loose 或重打包）必须通过 `run_crossread.sh reallive <path>` exit 0。

#### Scenario: 损坏覆盖产物被拒绝

- Given 字节翻转的覆盖产物
- When 运行交叉读探针
- Then exit 非 0

### Requirement: 原始档案零改写 [C13]

生成覆盖产物前后游戏根 hash_tree 完全一致。

#### Scenario: 哈希不变断言

- Given 覆盖产物生成流程
- When 流程结束
- Then hash_tree 前后相等且 `original_unchanged` 为 True

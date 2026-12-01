# Capability Spec: siglus-localization

### Requirement: pck 提取保真 [C18]

场景文本提取保真：未命中条目字节原样，场景结构（指令、偏移、校验）随重打包重建且语义不变。

#### Scenario: 未命中条目字节一致

- Given 含命中与未命中条目的合成 pck
- When 提取并注入后重打包、重新读取
- Then 未命中文本条目与原始字节完全一致

### Requirement: 译文 UTF-16LE 通道 [C19]

译文以 UTF-16LE 写入（BOM 容忍；裁决 04#4：读侧 from_utf16_lossy 直读，BOM 会成 U+FEFF 前缀），与 gameexe UTF-16LE 优先判定对齐；不得回退 Shift-JIS。

#### Scenario: 中文译文可解码

- Given catalog 含中文译文
- When 覆盖产物被 CrySirror reader 解码
- Then 译文字符串与 catalog 逐字符一致

### Requirement: 覆盖产物可被交叉读 [C20]

覆盖产物必须通过 `run_crossread.sh siglus <path>` exit 0。

#### Scenario: 损坏覆盖产物被拒绝

- Given 字节翻转的覆盖产物
- When 运行交叉读探针
- Then exit 非 0

### Requirement: 原始档案零改写 [C21]

生成覆盖产物前后游戏根 hash_tree 完全一致。

#### Scenario: 哈希不变断言

- Given 覆盖产物生成流程
- When 流程结束
- Then hash_tree 前后相等且 `original_unchanged` 为 True

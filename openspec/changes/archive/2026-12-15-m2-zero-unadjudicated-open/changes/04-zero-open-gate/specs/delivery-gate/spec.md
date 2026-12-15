## Purpose

c7 裁决：扩展主 spec delivery-gate 的 MODIFIED delta——「零 M1 具名 Open 静态与证据硬门禁」升级为单层零未裁定五类裁定门禁；旧包可逆移出与五平面验收条款保留。

## MODIFIED Requirements

### Requirement: 零 M1 具名 Open 静态与证据硬门禁

六台引擎清册逐行要求五类终态之一（implemented/unsupported/host-substitute/unreachable/preprocess-substitute），单层扫描未裁定数必须为 0，任何分层豁免配置被拒。

#### Scenario: 通用清册五类裁定扫描器 [C101]

- **WHEN** 调用 open_census.scan_engine 扫描引擎清册
- **THEN** 五类分布准确且未知类别或空证据行被拒

#### Scenario: 单层零未裁定门禁 [C102]

- **WHEN** 对 fork 基线六台 live 清册单层扫描
- **THEN** 未裁定数为 0 且分层豁免配置被拒

#### Scenario: 交付门单层规则接入 [C104]

- **WHEN** 评估交付步骤行
- **THEN** 未裁定或豁免配置均阻断交付

## ADDED Requirements

### Requirement: 资源预处理替代类别绑定

账本标注 preprocess-substitute 的行必须绑定 resource_preprocess 中真实存在的转换凭据。

#### Scenario: 资源预处理替代绑定 [C103]

- **WHEN** 扫描 preprocess-substitute 账本行
- **THEN** 转换凭据缺失即拒收并阻断

### Requirement: M2 发布文档与真机证据绑定

发布文档记录单层零未裁定口径；真机证据行绑定最终构建 source/artifact/installed SHA-256 且 gap=0。

#### Scenario: 发布文档口径 [C105]

- **WHEN** 读取 README 与 CHANGELOG
- **THEN** 记录单层零未裁定口径且无豁免声明

#### Scenario: 真机证据绑定 [C106]

- **WHEN** 校验 runtime-evidence.tsv
- **THEN** artifact 与 installed SHA 一致且 gap=0

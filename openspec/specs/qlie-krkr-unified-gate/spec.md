# qlie-krkr-unified-gate：02-qlie-krkr-census-and-gate

#### Scenario: QLIE 与 KiriKiri 单层零未裁定清册（open-ledger.tsv）完备且零未裁定 [C3]
- 当 运行 open_census.scan_engine 扫描 CrySirror 仓的 qlie 与 krkr
- 则 两者均存在合法五类终态 open-ledger.tsv 且 unadjudicated == 0，非法类别或缺失证据均被阻断

#### Scenario: QLIE 与 KiriKiri 接入引擎逻辑资源推导、五平面步骤表与统一交付门禁 [C4]
- 当 对 qlie 与 krkr 调用 derive_expected_resources 并在 test_delivery_path / test_zero_open_gate 校验交付绑定
- 则 两者返回真实资源清单、DELIVERY 含 qlie/krkr 步骤表（gap=0）且门禁强制绑定帧与资源 TSV

#### Scenario: QLIE/KiriKiri 资源推导落地且 pc2android 15 处寄生源码补丁收敛为只读 CrySirror fork 基线校验 [C14]
- 当 运行 CrySirror crysirror-qlie 原生单测、verify_crysirror_fork_baseline 基线检验及 qlie/krkr 期望素材与资源清单推导测试
- 则 crysirror-qlie 原生测试全绿、verify_crysirror_fork_baseline 放行已合入 fork 并拒收陈旧未合入树、qlie/krkr 推导非 unavailable 且缺归档具名报错

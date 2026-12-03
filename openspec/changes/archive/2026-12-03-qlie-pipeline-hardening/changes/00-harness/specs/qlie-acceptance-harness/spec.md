# Capability Spec: qlie-acceptance-harness

### Requirement: probe CLI 与报告契约 [C1]

`run_probe.py` 必须实现 D6 冻结 CLI，产出 report.json（scenario/frames/binary_sha256/black_frames/blocking_frames/object_set/windows/fill_progress/assertions），未知 scenario 与非游戏目录必须具名报错退出非 0。

#### Scenario: 未知场景拒绝

- Given scenario=nonsense
- When 运行 run_probe.py
- Then exit 非 0 且 stderr 含 "unknown scenario"

### Requirement: 黑帧与稳定窗判定 [C2]

黑帧判据 mean<5；稳定窗为连续 ≥2 帧 digest 相同；判定逻辑对合成黑帧/白帧样例给出正确分类。

#### Scenario: 阈值分类正确

- Given 合成序列 [黑, 黑, 白, 白, 白]
- When 分类
- Then 黑帧=2 且白稳定窗长度=3

### Requirement: 症状锚先红 [C3]

四症状锚在引擎未修复时必须是红：S5 切片阶段 config-volume 以行为红（断言失败，实测 fill 2px）归档；需要后续域仪器化的锚（load-window/load-object-set/save-blocking）先以具名 ProbeUnavailable 红占位，并在各自域叶（02.7/03.5）补齐「基线行为红 → 当前绿」成对证据。红证据不得以导入错误/缺文件充数；基线红以基线二进制（git archive 3d9c82a 独立构建）执行产生，来源在台账标注。

#### Scenario: 分层红证据

- Given 基线二进制与当前引擎构建
- When 运行 TestSymptomAnchorsRed
- Then config-volume 为行为红（有断言失败红日志）；其余锚红态为具名不可用，且在所属域叶完成时补齐行为红与绿成对证据

### Requirement: baselines 契约定 [C4]

baseline 清单（场景→帧文件→sha256）与重录工具必须存在；L2 断言在 baseline 缺失时以具名 skip/fail 处置，不得静默通过。

#### Scenario: 缺 baseline 不假绿

- Given baselines/ 缺失
- When 运行区域断言
- Then 报 fail（或显式 skip 并在 F2 视为缺口）

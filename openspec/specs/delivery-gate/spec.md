# Spec: delivery-gate

## Requirements

### Requirement: 未达标旧包可逆移出与文档延迟更新 [C4]

当前 `~/Downloads` 中带具名 Open / `Partial` 的六台 CrySirror APK MUST 可逆移出至 `~/.pc2android/[K1]/` 并记录 SHA-256 清单，且在变更收尾 `08.7` 前 MUST NOT 修改 `skills/pc2android/CHANGELOG.md` 宣称交付完成。

#### Scenario: 六台未达标包移出暂存且可验证还原信息

- Given `~/Downloads` 中存在六台先前放行的 CrySirror APK
- When 执行 `01.1` 移出暂存脚本并运行门禁核对
- Then `~/Downloads` 中不再残留该六台未达标 APK，`~/.pc2android/[K1]/staged-manifest.tsv` 记录了六台完整 SHA-256 与原路径

#### Scenario: 提前残留未达标包被负锚拦截

- Given 目录内存在未过门禁标记的 CrySirror APK
- When 运行 `test_zero_open_gate_rejects_unqualified_downloads_apk`
- Then 门禁返回失败并指出未达标文件名

### Requirement: 零 M1 具名 Open 静态与证据硬门禁 [C5]

`[K2]` 交付门禁 MUST 扫描六台引擎的 M1 清零契约项与 `delivery-steps.tsv`，任一 M1 具名 `Open`、`Pending`、`Partial` 或引擎侧验收 `gap` 存在时 MUST 以非零退出阻断交付。

#### Scenario: 引擎存在 M1 具名 Open 时门禁判红

- Given 某目标引擎源码、文档或 `delivery-steps.tsv` 存在未清零的 M1 具名 Open / `Partial` / 引擎侧 `gap`
- When 运行 `tests/test_zero_open_gate.py`
- Then 测试失败并输出具体文件、状态与锚点名称

#### Scenario: 原游戏实证不存在的 absent 项不误报

- Given 某游戏经静态实证原生无快存功能并在 `delivery-steps.tsv` 具名标记为 `absent`
- When 运行 `test_zero_open_gate_allows_verified_absent_only`
- Then 门禁仅放行实证 `absent` 行，对任何 `gap` 行仍判红

### Requirement: 五平面真机交互验收与 WillPlus 接入 [C6]

`tests/test_delivery_path.py` 与 `skills/pc2android/README.md` MUST 把交付验收升级为五平面（控制、菜单/模态/存读、翻译、核心玩法、音频实机非静音），MUST 将 WillPlus 纳入统一交付测试套件，且 MUST 禁止引擎侧 `gap` 通过验收。

#### Scenario: 缺音频非静音证据时五平面验收判红

- Given 某引擎运行日志无音频播放轨非静音实证或存在音频 Open 报错
- When 执行五平面判定函数
- Then 判定返回失败并具名缺少音频实证

#### Scenario: 六台引擎全部注册于统一五平面套件

- Given `tests/test_delivery_path.py` 的 `TestDeliveryPlanes`
- When 运行五平面结构检查
- Then Aoi、Pasture、SRPG Studio、Artemis、Bishop、WillPlus 六台均有完整五平面步骤表

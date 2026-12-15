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

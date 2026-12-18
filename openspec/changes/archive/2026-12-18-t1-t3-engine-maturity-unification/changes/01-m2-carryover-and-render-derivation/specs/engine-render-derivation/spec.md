# engine-render-derivation：01-m2-carryover-and-render-derivation

#### Scenario: Artemis 动态分卷指纹、krkr 显式适配器优先级与 CrySirror crysirror-scene source_crop 单测全绿 [C1]
- 当 对任意分卷数（1/2/5 卷）Artemis 游戏调用指纹计算、以 localization_engine='krkr' 查询适配器并运行 crysirror-scene source_crop 测试
- 则 _artemis_fingerprint 动态匹配全部 root.pfs* 分卷且无分卷具名报错；显式 krkr 适配器保持 can_extract=True；crysirror-scene source_crop 全绿

#### Scenario: 结转五台（Aoi/Pasture/Artemis/Bishop/WillPlus）真实引擎素材/资源清单推导与 Downloads SHA 一致性门禁 [C2]
- 当 对结转五台调用 derive_expected_resources 与交付门禁检查
- 则 五台均返回非 unavailable 的真实推导清单，且交付门禁强制要求五台帧/资源 TSV 与 ~/Downloads APK SHA 绑定无漂移

#### Scenario: 结转五台帧/资源双 TSV 绑定门禁与 ~/Downloads 产物 APK SHA-256 零漂移校验 [C13]
- 当 对结转五台及全部 ~/Downloads 交付 CrySirror APK 执行帧/资源证据绑定与 SHA-256 一致性门禁校验
- 则 五台均绑定通过的 delivery-frames/delivery-resources TSV，~/Downloads 中全部合格 APK 与最新证据 SHA 一致，旧 M2 漂移 SHA 被显式拒收

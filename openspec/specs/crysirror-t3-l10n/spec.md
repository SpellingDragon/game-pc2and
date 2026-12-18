# crysirror-t3-l10n：03-crysirror-t3-l10n-unification

#### Scenario: RealLive/Malie/Siglus 全支持标准 extract_units、hymt3 适配器与 Studio 翻译选项暴露 [C5]
- 当 查询 adapter_for 与 studio_options.build_options 针对 reallive/malie/siglus（及显式 krkr）
- 则 全部返回 can_extract=True 适配器、可执行 extract_units 且 Studio 暴露 localization/target_lang；原档 hash_tree 零改写

#### Scenario: Malie *-loc.pack 与 Siglus Scene-loc.pck 运行时高优先级挂载生效且三台 open-ledger.tsv 零未裁定 [C6]
- 当 对 RealLive/Malie/Siglus 执行 open_census.scan_engine 并验证 Malie/Siglus 运行时覆盖包挂载与暂存
- 则 三台 open-ledger.tsv 均零未裁定；CrySirror 优先读出覆盖包文本且 pc2android 暂存不再挂起 runtime mount pending

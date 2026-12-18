# Proposal: 03-crysirror-t3-l10n-unification

## Why

M3：RealLive/Malie/Siglus 全链路 hymt3 抽取、覆盖包运行时挂载与零未裁定闭环：为 RealLive/Malie/Siglus 补齐标准 extract_units 并接入 localization_adapters（can_extract=True）与 Studio 暴露；在 CrySirror 实现 Malie *-loc.pack 与 Siglus Scene-loc.pck 运行时高优先级挂载（原档零改写）及三台 open-ledger.tsv 零未裁定清册；解除 pc2android runtime mount pending 占位并补齐三台资源推导与零 mock 合成夹具全链闭环。

## What Changes

- `03.1`：为 reallive_localization.py / malie_localization.py / siglus_localization.py 实现标准 extract_units 与表回写封装；在 localization_adapters.py 将三者升级为 can_extract=True 并暴露于 studio_options.py
- `03.2`：CrySirror 侧实现 Malie (*-loc.pack) 与 Siglus (Scene-loc.pck) 运行时高优先级覆盖包挂载并补 Rust 集成测试；新增 RealLive/Malie/Siglus 三台 open-ledger.tsv 并扩展 open_census.py 映射 siglus→crysirror-siglus-integrated
- `03.3`：解除 pc2android.py 对 Malie/Siglus 的 runtime mount pending 占位并将三台加入 TEXT_ENGINE_SIGNATURES 与 CRYSIRROR_CENSUS_ENGINES；在 render_evidence.py 补齐三台资源清单推导并以零 mock 合成夹具完成端到端闭环

## 边界与依赖

- 依赖：01-m2-carryover-and-render-derivation#01.1、02-qlie-krkr-census-and-gate#02.1
- 被依赖方：04-rgss-unified-gate、05-godot-l10n-and-gate
- 接口面：{reallive,malie,siglus}_localization.extract_units; localization_adapters; studio_options; crysirror Malie/Siglus 覆盖挂载; open-ledger.tsv
- 禁止：禁止改写原始游戏档案字节（hash_tree 必零变化）；禁止在渲染后置层粗暴篡改 GlyphRun 替代原生覆盖包；禁止引入翻译词表/规则干涉

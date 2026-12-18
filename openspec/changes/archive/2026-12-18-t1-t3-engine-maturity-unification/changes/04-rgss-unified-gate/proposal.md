# Proposal: 04-rgss-unified-gate

## Why

M4：RGSS1/2/3 全扩、断点续跑、Studio cheat 与统一 TSV 交付门禁：全扩 RGSS 管线至 RGSS1（.rgssad/.rxdata/散装 Data/）、RGSS2（.rgss2a/.rvdata/散装 Data/）与 RGSS3（.rgss3a/.rvdata2/散装 Data/），补齐 RGSSAD v1 写回器、Ruby 1.8/1.9 Marshal 兼容、pipeline_state 断点续跑与 Studio cheat/翻译暴露；接入 render_evidence 资源/帧推导与统一 TSV 交付门禁并完成 RGSS3 本机样本/RGSS1-2 合成夹具闭环。

## What Changes

- `04.1`：rgss3_archive.py 补齐 RGSSAD v1 (.rgssad/.rgss2a) 封装写回器；rgss3_localization.py 扩展支持 RGSS1 (.rxdata, RPG::System.@words, 裸串/Ruby 1.8 I 标签)、RGSS2 (.rvdata, RPG::System.@terms)、RGSS3 (.rvdata2) 及散装 Data/ 的抽取回写与作弊
- `04.2`：pc2android.py 扩展 run_rgss3_pipeline 探测与暂存 rgss1/rgss2/rgss3（含散装 Data/+Graphics/）、写出准确 mkxp.json rgssVersion、接入 pipeline_state (.pc2android-state.json) 断点续跑；localization_adapters.py 注册 rgss1/2/3；studio_options.py 对 rgss1/2/3 暴露 cheat 与翻译选项
- `04.3`：render_evidence.py 新增 rgss1/2/3 资源与标题素材推导；tools/rgss3_runtime_evidence.py 升级产出统一 TSV 帧/资源/runtime-evidence 协议并接入 test_delivery_path / test_zero_open_gate，完成 RGSS3 样本与 RGSS1/2 合成夹具门禁闭环

## 边界与依赖

- 依赖：02-qlie-krkr-census-and-gate#02.2、03-crysirror-t3-l10n-unification#03.1
- 被依赖方：05-godot-l10n-and-gate
- 接口面：rgss3_archive.build_v1; rgss3_localization (RGSS1/2/3); pc2android.run_rgss3_pipeline (rgss1/2/3 + .pc2android-state.json resume); studio_options (RGSS cheat); tools/rgss3_runtime_evidence.py (统一 TSV)
- 禁止：禁止破坏已有 RGSS3 归档/本地化/打包兼容行为；禁止对 RGSS1/2 丢失原档零改写原则；禁止继续以独立 JSON 绕过统一 TSV 门禁

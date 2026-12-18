# Proposal: 02-qlie-krkr-census-and-gate

## Why

M2：QLIE/KiriKiri 单层零未裁定清册、补丁收敛与素材级真机闭环：双仓联动补齐 QLIE 与 KiriKiri 的单层零未裁定 open-ledger.tsv 并纳入 open_census 与 CRYSIRROR_CENSUS_ENGINES；收敛 pc2android 中已全量合入 CrySirror fork 的 15 处寄生源码补丁为只读基线校验；补齐 QLIE/KiriKiri 资源与期望素材推导及 test_delivery_path 五平面步骤表，完成两套本机样本真机闭环。

## What Changes

- `02.1`：在 CrySirror 新增 crates/crysirror-qlie/open-ledger.tsv 与 crates/crysirror-krkr/open-ledger.tsv（逐条覆盖 native-api 与源码未实现/不支持项，五类终态零未裁定），并补齐 open_census 纳管校验与单测
- `02.2`：收敛移除 pc2android.py 中已全量合入 SpellingDragon/CrySirror HEAD 的 15 处寄生源码补丁（~7300 行）并替换为只读基线门禁 verify_crysirror_fork_baseline，同步收编/清理 11 个历史补丁单测并验证 cargo test -p crysirror-qlie；将 qlie/krkr 纳入 CRYSIRROR_CENSUS_ENGINES；在 render_evidence.py 实现 qlie/krkr 的 expected_assets 与 derive_expected_resources
- `02.3`：在 test_delivery_path.py 新增 qlie_steps / krkr_steps 并纳管 DELIVERY 与 APK_ENGINE_MAP，以本机真实样本目录 ~/Downloads/上老王论坛当老王-催眠游戏（QLIE）与 ~/Downloads/膣内の異物-解压（KiriKiri）完成统一素材级五平面真机交付闭环与门禁绑定

## 边界与依赖

- 依赖：01-m2-carryover-and-render-derivation#01.1
- 被依赖方：03-crysirror-t3-l10n-unification、04-rgss-unified-gate
- 接口面：crates/crysirror-{qlie,krkr}/open-ledger.tsv; open_census.scan_engine; pc2android.verify_crysirror_fork_baseline; render_evidence (qlie/krkr); test_delivery_path (qlie_steps/krkr_steps)
- 禁止：禁止引入分层豁免配置；禁止以 Open/partial/deferred 冒充终态裁定；禁止在未验证 CrySirror fork 原生基线绿灯前静默删除寄生补丁或破坏 krkr 原档零改写与 QLIE 运行时行为测试

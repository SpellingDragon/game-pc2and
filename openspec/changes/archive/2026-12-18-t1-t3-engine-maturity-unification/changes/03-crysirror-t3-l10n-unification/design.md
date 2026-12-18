# Design: 03-crysirror-t3-l10n-unification

03.1（Python 抽取/适配器/Studio）在 02.1 后于 Wave 3 与 02.2 并发执行（文件零交集）；03.2（CrySirror Rust 挂载 + 三台账本）显式错波至 02.2 之后于 Wave 4 独享 CrySirror 工作树与 cargo test，完工核查 git -C /Users/pengweiye/.pc2android/crysirror status --short；03.3 在 Wave 5 汇聚暂存接线与纯标准库自包含的 render_evidence 三台资源推导及合成夹具端到端闭环。

- `03.1` 触碰集：`skills/pc2android/scripts/reallive_localization.py`, `skills/pc2android/scripts/malie_localization.py`, `skills/pc2android/scripts/siglus_localization.py`, `skills/pc2android/scripts/localization_adapters.py`, `skills/pc2android/scripts/studio_options.py`, `tests/test_t3_l10n_unification.py`
- `03.2` 触碰集：`crates/crysirror-launch/src/detect/malie.rs`, `crates/crysirror-launch/src/detect.rs`, `crates/crysirror-siglus-integrated/src/adapter.rs`, `crates/crysirror-siglus-integrated/src/native_vm/resource.rs`, `crates/crysirror-reallive/open-ledger.tsv`, `crates/crysirror-malie/open-ledger.tsv`, `crates/crysirror-siglus-integrated/open-ledger.tsv`, `skills/pc2android/scripts/open_census.py`, `tests/test_open_census_t3.py`
- `03.3` 触碰集：`skills/pc2android/scripts/pc2android.py`, `skills/pc2android/scripts/render_evidence.py`, `tests/test_t3_l10n_unification.py`

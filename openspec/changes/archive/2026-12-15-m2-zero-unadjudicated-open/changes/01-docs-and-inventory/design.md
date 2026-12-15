# Design: 01-docs-and-inventory

本域只做口径、投影生成与白名单固化；长尾裁决落账归 02 域，门禁实现归 04 域。

- `01.1` 触碰集：`tools/native_api_inventory.py`, `tests/test_open_census_inventory.py`
- `01.2` 触碰集：`crates/crysirror-pasture/open-ledger.tsv`, `crates/crysirror-pasture/SATD.md`, `crates/crysirror-pasture/README.md`, `crates/crysirror-pasture/src/rules.rs`, `crates/crysirror-pasture/tests/open_ledger.rs`, `docs/native-api/pasture.md`, `tests/test_open_census_pasture.py`
- `01.3` 触碰集：`crates/crysirror-artemis/src/host_map.rs`, `crates/crysirror-artemis/tests/open_ledger.rs`, `docs/native-api/artemis.md`, `tests/test_open_census_artemis.py`
- `01.4` 触碰集：`docs/native-api/open-adjudication.md`, `tests/test_open_census_vocab.py`

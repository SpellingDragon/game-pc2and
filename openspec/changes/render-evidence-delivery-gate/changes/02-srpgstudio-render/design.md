# Design: 02-srpgstudio-render

selector 0→data.dts bulk group 15+group；selector 1→runtime.rts PoolSet C slot=group；selector 2→null；场景表 titleback/gameoverback/endingback→PoolSet A slot 11 record 0/1/2。

- `02.1` 触碰集：`crates/crysirror-srpgstudio/src/project.rs`, `crates/crysirror-srpgstudio/src/draw.rs`, `crates/crysirror-srpgstudio/src/script_js.rs`, `crates/crysirror-srpgstudio/src/adapter.rs`, `crates/crysirror-srpgstudio/tests/project.rs`
- `02.2` 触碰集：`crates/crysirror-srpgstudio/src/draw.rs`, `crates/crysirror-srpgstudio/tests/title.rs`, `crates/crysirror-srpgstudio/tests/host_api.rs`
- `02.3` 触碰集：`skills/pc2android/scripts/pc2android.py`, `tests/test_delivery_path.py`, `docs/validation/srpgstudio-render-evidence.md`

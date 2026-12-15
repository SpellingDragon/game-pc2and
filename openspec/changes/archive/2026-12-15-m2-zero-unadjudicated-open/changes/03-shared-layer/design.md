# Design: 03-shared-layer

共享层改动已在 S1 获人类预批 ADR，合并为独立上游公共 PR（模式同 #68）。c7 能力重叠裁决：扩展主 spec glyph-control-and-l10n-guard 的 MODIFIED delta——引擎侧 GlyphRun 防线（主 spec C37）保留，新增共享文本布局统一过滤为上游公共层，不重复实现；Lua 快照债归档为新增条款。

- `03.1` 触碰集：`crates/crysirror-text/src/lib.rs`, `crates/crysirror-scene/src/layer.rs`, `crates/crysirror-text/tests/glyph_control.rs`, `docs/validation/glyph-control-shared.md`, `tests/test_open_census_glyph.py`
- `03.2` 触碰集：`crates/crysirror-bishop/SATD.md`, `crates/crysirror-bishop/open-ledger.tsv`, `docs/native-api/open-adjudication.md`, `tests/test_open_census_snapshot.py`

# Design: 05-playable-loop-remediation

按 ADR-5 先红后绿：复现取证→修复→真机回归。Artemis 夜间异常需异常原文定位；QLIE native session panic 用长跑/进入存档复现并抓 panic 栈；Bishop/SRPG 渲染修复后需以实拍帧与素材级校验确认非黑屏。

- `05.1` 触碰集：`crates/crysirror-bishop/src/vm.rs`, `crates/crysirror-bishop/src/adapter.rs`, `crates/crysirror-bishop/src/image.rs`, `tests/test_playable_loop_bishop.py`
- `05.2` 触碰集：`crates/crysirror-bishop/src/vm.rs`, `crates/crysirror-bishop/src/title_scene.rs`, `crates/crysirror-bishop/src/units/mod.rs`, `tests/test_playable_loop_bishop.py`
- `05.3` 触碰集：`crates/crysirror-srpgstudio/src/draw.rs`, `crates/crysirror-srpgstudio/src/script_js.rs`, `crates/crysirror-srpgstudio/src/picture.rs`, `tests/test_playable_loop_srpg.py`
- `05.4` 触碰集：`crates/crysirror-artemis/src/vm.rs`, `crates/crysirror-artemis/src/bindings.rs`, `tests/test_playable_loop_artemis.py`
- `05.5` 触碰集：`crates/crysirror-artemis/src/vm.rs`, `crates/crysirror-artemis/src/host_map.rs`, `tests/test_playable_loop_artemis.py`
- `05.6` 触碰集：`crates/crysirror-artemis/src/vm.rs`, `crates/crysirror-artemis/src/save.rs`, `crates/crysirror-artemis/src/host_map.rs`, `tests/test_playable_loop_artemis.py`
- `05.7` 触碰集：`crates/crysirror-qlie/src/machine.rs`, `crates/crysirror-qlie/src/adapter.rs`, `crates/crysirror-qlie/src/expression.rs`, `tests/test_playable_loop_qlie.py`
- `05.8` 触碰集：`crates/crysirror-willplus/src/message.rs`, `tests/test_playable_loop_willplus.py`

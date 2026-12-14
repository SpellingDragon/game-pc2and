# Proposal: 09-glyph-control-and-l10n-guard

## Why

用户实机运行基于 KiriKiri2/KAG3 引擎与 HY-MT3 自动汉化打包的 Android APK 时，推进至 `seal_094_08.ks` (`*seal094_08_0054`) 跳转 `seal_094_10.ks` (`*seal094_10_0011` / `#79`) 后发生致命崩溃：`runtime tick: VM game: I/O: engine batch ... "glyphs":[{"character":"\b",...}] ... I/O: invalid positioned glyph (canvas 768x38)`。

全链路取证确认原生 `data.xp3` 全部 81 份 `.ks`/`.tjs` 脚本均不含任何 C0 控制字符，根因是四道防线同时失守，且**当前已有修复（含 HY-MT3 v4 与现有 `01`–`08` 域）均无法拦截或容错**：

1. **上游生成校验漏检**：旧版 HY-MT3 在 JSON 数组输出中吐出 LaTeX 幻觉 `\boxed{`，经 `json.loads` 按 JSON 转义把 `\b` 解码为原始退格控制符 `0x08`（`\x08oxed{`）；同时存在 24 条以 `]`/`}` 开头或泄漏 `提示：`/`注意：`/`输出：[`/`（注：...）` 及多项 JSON 引号串粘连的异常译文。以当前最新 `pc2android.hymt3_validation_issues` 实跑上述真实坏样例全部返回 `[]`（零拦截）。
2. **本地化表与适配器回写边界失守**：`krkr_localization._sanitize` 仅过滤 `[]"` 而放行控制字符，导致 `}  \x08oxed{` 原样写回 `data.xp3`；且用户目录存在既有 `.table.tsv` 时打包走 workbook 路线绕过 HY-MT3 校验，`localization_table.py`（含 `write_override_artifact`）与各回写适配器缺乏统一控制字符闸门。
3. **CrySirror 引擎侧 `GlyphRun` 提交前未过滤控制字符**：`crysirror-krkr/src/natives.rs`（`layer_draw_text`）在 `bold/shadow/underline/strikeout` 分支将 `\x08` 原样送入 `position_simple` 并提交 `Paint::GlyphRun`，触发共享层 `crysirror-scene/src/layer.rs:1138` 的 `!glyph.character.is_control()` 断言停机；同类隐患同时存在于 M1 现役引擎 `crysirror-willplus/src/vm.rs`（`layout_glyphs` → `layout_cells` → `glyph_run` 及 `with_ruby` 振假名 `reading.chars()` → `glyph_run`）。
4. **缺少端到端与模拟器关键路径实操复现门禁**：既有 `01`–`08` 域未覆盖 KiriKiri 控制字符渲染防御、译文控制字符与结构化泄漏拦截，以及该反馈样本的关键路径模拟器真机复验。

## 边界与依赖

- **依赖**：`01-delivery-gate#01.2`、`02-willplus-m1`（W1 门禁与 WillPlus M1 基线均已完结，确保复用 `pc2android.py` 与 `crysirror-willplus/src/vm.rs` 零并发冲突；CrySirror 引擎侧复用单一集成工作树 `CRYSIRROR_SOURCE` 中 `crates/crysirror-krkr/` 与 `crates/crysirror-willplus/` 专属目录，计算/编译/打包/模拟器由 Ω 统一串行调度）。
- **被依赖**：`08-integration-and-delivery`（`08.1`–`08.6` 六台集成重建均依赖 `09.2` 本地化控制字符回写闸门；`08.1` WillPlus 集成重建另依赖 `09.3` 字形控制字符渲染防御；`08.7` 统一文档收口依赖 `09.4` KiriKiri 反馈真机复现过门）。
- **接口面**：`skills/pc2android/scripts/{pc2android.py,think_leak.py,localization_table.py,krkr_localization.py}`、`tests/test_glyph_control_l10n_guard.py`、`CRYSIRROR_SOURCE` 中 `crates/crysirror-krkr/src/natives.rs`、`crates/crysirror-willplus/src/vm.rs` 及其各自 `tests/`、`openspec/changes/zero-named-open-m1/acceptance/runtime-evidence.tsv`。
- **禁止**：严禁在未经用户 `◉ 共享层报批` 批准前改动任何 CrySirror 共享 crate（`crates/crysirror-{core,runtime,text,audio,image,scene,lua}/`，保持 `crysirror-scene` 的 `!glyph.character.is_control()` 契约与 `crysirror-text::position_simple` 1:1 长度语义不变）；子代理严禁自行运行 `cargo build/test`、打包或碰模拟器；严禁将游戏原文本、二进制或个人本机路径写入源码、测试或文档。

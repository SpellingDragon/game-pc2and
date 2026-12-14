# Design: 09-glyph-control-and-l10n-guard

## 架构决策：三层纵深防御且零共享 crate 改动

1. **第一层（上游生成门禁：`pc2android.py` + `think_leak.py`）**：
   - 统一定义非法控制字符检测：除合法空白排版字符（`\n`、`\r`、`\t`）外的全部 Unicode `Cc`（C0 `U+0000..U+001F` 与 C1 `U+007F..U+009F`，重点覆盖 JSON `\b` 解码 `\boxed{` 产生的 `\x08` 以及 `\x0c`/`\x00`）。
   - `validate_hymt3_translation` 检测到非法控制字符时返回具名失败原因 `control_char`，由既有重试/修复环触发重译而非落盘入缓存。
   - `hymt3_output_sane` 与 `think_leak.detect` 扩展拦截结构化输出退化与自评泄漏：
     - LaTeX 数学盒幻觉（`\boxed{`、`oxed{` 伴随控制符或孤立 `}`）；
     - 原文不含对应定界符但译文孤立为 `]`/`}`/`[`/`{`、以 `]`/`}` 开头，或包含 `] 输出：[`、`输出：{`、`输出格式：`、````json` 等 JSON 边界泄漏；
     - 非行首出现的括号/结构化自评注释（如 `（注：译文...）`、`提示：仅展示...`、`注意：输出仅包含...`、`# 目标文本列表`），保留对原文反向核对避免误伤正常游戏台词；
     - 多条数组项 JSON 串粘连（原文不含对应引号逗号拼接结构但译文出现多组 `”， “` 或 `", "` 跨项拼接）。严格遵循仓库根 `AGENTS.md` 护栏红线：护栏只保留格式/控制字符/占位符/换行、`think_leak` 模型自评与提示语泄露、JSON 结构边界以及书写系统正交校验，绝不引入硬编码词表、拟声/喘息白名单或语义/语气正则。

2. **第二层（全适配器本地化表与回写边界：`localization_table.py` + `krkr_localization.py` 等）**：
   - 在 `localization_table.py` 提供共享函数 `has_forbidden_control_chars(text)` 与 `strip_forbidden_control_chars(text)`，在以下两个安全出口强制生效：
     - `write_override_artifact`（`pc2android-l10n.tsv` 运行时覆盖表）：检测到含非法 `Cc` 控制字符或结构化损坏的译文条目时清空该条目译文回退原文，并经 `record_remediation` 具名报告剔除条数；
     - `krkr_localization._sanitize(target)`（及排查其他直接改包适配器 `willplus`/`qlie`/`rgss3`/`rpgm`）：禁止任何非法 `Cc` 控制字符与退化结构化损坏译文写回游戏归档，确保即便用户目录自带旧版污染 `.table.tsv`（workbook 路线）也不会将 `\x08` 写入 `data.xp3`。
   - 对带有旧 `.table.tsv` 的项目执行 `--localization-source hymt3` 重译时，校验新产出表 0 控制字符、0 结构化泄漏。

3. **第三层（CrySirror 引擎侧 `GlyphRun` 契约守卫——零共享 crate 改动）**：
   - **为何不修改共享 crate `crysirror-scene` / `crysirror-text`**：
     - `crysirror-scene/src/layer.rs:1138` 的 `!glyph.character.is_control()` 是引擎渲染边界的刻意不变量；
     - `crysirror-pasture/src/render.rs:392` 显式断言 `position_simple` 返回 `placements.len() == characters.len()`，改动共享 `position_simple` 会破坏既有调用方契约且触及 `◉ 共享层报批`。
   - **引擎侧精准加固（零共享 diff）**：
     - `crates/crysirror-krkr/src/natives.rs`（`layer_draw_text`）：保留 `\r`/`\n` 多行显式报错契约，在其后过滤 `c.is_control() && c != '\t'`；若过滤后为空（如 KAG3 `MessageLayer.tjs` 逐字绘制 `"\x08"`），按原生 KiriKiri2 GDI 行为直接返回 `Ok(Variant::Void)`，避免向 `position_simple` / `Paint::GlyphRun` / `Paint::Text` 提交非法控制字形。
     - `crates/crysirror-willplus/src/vm.rs`（`layout_glyphs` 与 `with_ruby`）：在 `layout_glyphs` 送入 `layout_cells` 前过滤 `c.is_control() && !matches!(c, '\r' | '\n' | '\u{7}')`，同时在 `with_ruby` 遍历振假名 `reading.chars()` 构造 `glyph_run` 元素前过滤 `!c.is_control()`（按过滤后字符数计算 `count`/`pitch`），彻底消除 M1 现役六台之一 WillPlus 正文与振假名两条路径的同型 `invalid positioned glyph` 风险。

4. **第四层（端到端与模拟器关键路径实操验证）**：
   - 单元测试全部使用合成样例（绝不写入游戏文本或个人路径）；
   - `09.4` 实机验收同时验证：① 以用户旧污染 `.table.tsv` 打包验证第二层拦截（`data.xp3` 零 `\x08`）；② 修复后 APK 在 `CrySirror_API36` 模拟器上实操推进至 `seal_094_08.ks` (`*seal094_08_0054`) → `seal_094_10.ks` (`*seal094_10_0011` / `#78–#86`) 关键路径截屏确认无崩溃、无乱码。
   - **真机证据双文件口径明确区分**：
     - 单包绑定清单 `acceptance/runtime-evidence-krkr.tsv`（3 列 `role\tpath\texpected`），供 `validate.sh runtime-evidence` 校验源码、构建 APK 与设备安装态实算 SHA-256 及 mtime；
     - 多引擎汇总台账 `acceptance/runtime-evidence.tsv`（统一 8 列表头 `engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes`，前 6 列严格兼容 `08` 域位置契约 `test_zero_open_gate.evaluate_runtime_evidence_bound`，后 2 列承载 `09.4` 判定与崩溃关键字阻断），由 `test_glyph_control_l10n_guard.evaluate_krkr_feedback_evidence` 复用共享校验。

## M2 结转清册

- **其余非 M1 CrySirror 引擎的 `GlyphRun` 控制字符审计**：本域已覆盖本次反馈引擎 `crysirror-krkr` 与 M1 现役使用 `GlyphRun` 的 `crysirror-willplus`（其余 5 台 M1 引擎均经 `Paint::Text` 或已有 `is_control` 防护），且 `pc2android` 本地化链路已全引擎阻断非法控制字符；若后续针对非 M1 引擎（如 QLIE、RealLive、BGI、CMVS 等）原生未汉化脚本需要统一防御控制字符，在 M2 另起独立共享层 ADR 评估并走 `◉ 共享层报批`。

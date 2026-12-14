# Spec: glyph-control-and-l10n-guard

## Requirements

### Requirement: HY-MT3 非法控制字符与结构化泄漏拦截门 [C35]

`pc2android.py` 的 HY-MT3 译文校验（`validate_hymt3_translation`、`hymt3_output_sane`、`hymt3_validation_issues`）与 `think_leak.py` MUST 拦截所有除 `\n`/`\r`/`\t` 外的 Unicode `Cc` 控制字符（含 JSON `\b` 解码 `\boxed{` 产生的 `\x08`）、LaTeX 盒幻觉、泄出的 JSON 数组/对象定界符及非行首自评注释模板，并返回具名校验问题触发重试修复，同时 MUST NOT 误伤合法对话与换行。

#### Scenario: 含退格控制符或 JSON 边界泄漏的译文被校验拒绝

- Given 模型输出包含 `\x08oxed{`、孤立 `]`/`}` 或 `] 提示：... ] 输出：[` 等结构化泄漏文本
- When 调用 `pc2android.hymt3_validation_issues` 执行译文验收
- Then 返回非空具名 issues（含 `control_char`、`output_sanity` 或 `think_leak`），拒绝将其作为合格译文落盘

#### Scenario: 正常中文台词与合法换行通过校验

- Given 模型输出正常的中文对话（含合法引号、括号与匹配原文的 `\n`）
- When 调用 `pc2android.hymt3_validation_issues` 执行译文验收
- Then 返回空 issues，正常放行译文

### Requirement: 本地化表与回写适配器控制字符安全出口 [C36]

`localization_table.py` 与 `krkr_localization.py`（含 `write_override_artifact` 与 `_sanitize`）MUST 在 workbook 导入回写及运行时覆盖表生成边界统一拦截非法 Unicode `Cc` 控制字符，绝不将含 `\x08` 等控制字符的旧表或异常译文写入 `data.xp3` 或 `pc2android-l10n.tsv`，并经 `record_remediation` 具名记录拦截条数。

#### Scenario: 旧污染对照表回写 KiriKiri 剧本或生成运行时覆盖表时阻断控制字符

- Given 一份包含 `}  \x08oxed{` 译文条目的 `.table.tsv`
- When 执行 `krkr_localization._sanitize` / `apply_script` 或 `localization_table.write_override_artifact`
- Then 含非法控制字符的译文条目被拒绝写入（KAG 剧本回退原文、覆盖表剔除污染条目并记录 remediation），产出字节流中零非法控制字符

#### Scenario: 洁净对照表条目正常写回并保留原有标签

- Given 一份不含非法控制字符且标签完整的标准 `.table.tsv`
- When 执行 `krkr_localization.apply_script` 与 `localization_table.write_override_artifact`
- Then 正常条目全部写回成功且源文校验一致

### Requirement: CrySirror 引擎侧 GlyphRun 控制字符零崩溃防御 [C37]

在不改动任何 CrySirror 共享 crate 的前提下，`crysirror-krkr` 的 `Layer.drawText`（`natives.rs#layer_draw_text`）与 `crysirror-willplus` 的 `layout_glyphs`/`with_ruby`（`vm.rs#layout_glyphs`、`vm.rs#with_ruby`）MUST 在构造 `Paint::GlyphRun` 前过滤掉除合法排版字符外的控制字符（含 `\x08`），确保即使输入脚本含控制字符也绝不触发 `crysirror-scene` `invalid positioned glyph` 致命停机，同时保留 `Layer.drawText` 对 `\r`/`\n` 多行文本的既有拒绝语义。

#### Scenario: KiriKiri 加粗绘制退格字符与 WillPlus 正文/振假名布局控制字符均不崩溃

- Given KiriKiri 层在 `bold=true` 下调用 `Layer.drawText(23, 7, "\b", 0)`，或 WillPlus `layout_glyphs` / `with_ruby` 收到含 `\x08` 的正文或振假名文本
- When 引擎提交渲染批次经由 `crysirror-scene` 校验
- Then 不产生任何控制字符 `PositionedGlyph`，引擎持续运行无 `invalid positioned glyph` 错误

#### Scenario: KiriKiri 多行 Layer.drawText 仍按既定契约具名报错

- Given KiriKiri 脚本调用 `Layer.drawText` 传入包含 `\n` 或 `\r` 的多行字符串
- When 执行 `layer_draw_text`
- Then 仍返回既有 `multiline Layer.drawText` 具名不支持错误

### Requirement: KiriKiri 用户反馈样本端到端重建与模拟器关键路径实操验收 [C38]

针对用户反馈的 KiriKiri2/KAG3 样本，MUST 使用修复后的 `pc2android` 与 `CRYSIRROR_SOURCE` 重建 APK，在 Android 模拟器上实操推进经过原崩溃点（`seal_094_08.ks` `*seal094_08_0054` → `seal_094_10.ks` `*seal094_10_0011` / `#78–#86`）并截屏核验零 `invalid positioned glyph` 崩溃与文本正常渲染，同时落盘单包绑定清单 `acceptance/runtime-evidence-krkr.tsv`（供 `validate.sh runtime-evidence` 验签）并在多引擎汇总表 `acceptance/runtime-evidence.tsv`（统一 8 列 `engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes`）写入绑定行。

#### Scenario: 修复后 KiriKiri APK 在模拟器通过原崩溃路径并完成 SHA-256 绑定

- Given 修复后构建的 KiriKiri APK 安装至 `CrySirror_API36` 模拟器
- When 推进至 `seal_094_10.ks` 原故障行并核对画面、logcat、单包清单 `acceptance/runtime-evidence-krkr.tsv` 与汇总表 `acceptance/runtime-evidence.tsv`
- Then 无 `invalid positioned glyph` 错误、关键行文本正常显示，`validate.sh runtime-evidence` 对单包清单校验通过且多引擎汇总表通过单元测试门禁校验

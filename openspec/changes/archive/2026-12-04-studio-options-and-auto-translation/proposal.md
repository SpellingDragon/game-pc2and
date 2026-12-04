# Proposal: studio-options-and-auto-translation

## Why

用户原话（逐字，症状编号 S1–S8 与 acceptance/DOD.md、各域叶行「溯源」一致）：

- S1「转换选项比较有限，是不是因为这些能力没有遵循某种规范，让界面能自然适配？可以让界面通过help获取可选能力」
- S2「不指定就是默认推荐行为，一切自动。只有核心功能能力才对外暴露为可选项，细节全部隐藏」
- S3「翻译默认：如果有已经翻译好的就打包，要不就不翻译；如果开启翻译，就按照默认设置自动执行」
- S4「希望RPGM的也能够自动翻译」「对照表无法自给，这个其实是实现缺陷」
- S5「这是个不兼容变更？太严重了吧，有没有更好的办法」
- S6「README似乎没有提到win64环境下能够使用UI操作……最好能够给出UI宣传图」
- S7「项目最大原则是尽可能自动化处理，全力确保最终完成任务，所以流程逻辑上要有自愈能力」
- S8「当前 pc2android.py 里 --name 是 required=True，没有默认值」「加项改一下这点，允许自动推导」（W3 执行期追加，2026-12-04）

现状事实（代码核实）：Studio 界面硬编码 4 个开关（保留工程 / Dry-run / 作弊 / 导出位置）；Studio 契约 v1 只有 `--studio-inspect` / `--studio-result` / `--ensure-env` 三个接口，没有"选项"层；CLI 有 20 个参数，用户可感知但未暴露的为本地化整组、`--engine`、`--name`、`--application-id`；`--cheat` 实际对 WebView 四引擎生效而非仅 RPG Maker，且对 CrySirror/Godot 静默无效；对照表只能由外部提供，工具自身能从 QLIE 包解出脚本却不生成模板；本地化适配器没有 RPG Maker。

## What Changes

- 00-catalog：`--studio-inspect` 加法式返回按本次游戏解析的 `options` 选项目录（契约停在 1）；Launch.py 消费/回退；Studio.ps1 动态生成选项控件、历史记录改通用映射；作弊范围文案与警告；Windows 真机验证清单。
- 01-defaults：`--name`/`--application-id` 缺省自动推导（S8）；`--localization-source` 默认 `auto`（有表即翻、无表不翻）与 `none`；`--target-language` 默认 `zh-Hans`；`~/.pc2android/config.json` 三档优先级；模型下载链缓存命中（大小校验通过）即返回，否则 ModelScope → HuggingFace；workers 自动评估；dry-run 不翻不下载；fontTools 依赖接线。
- 02-rpgm-translation：对照表递归发现与模板导出（无表走内存行）；RPG Maker `data/*.json` 文本抽取/回写适配器；思源黑体字体覆盖检测与注入自愈链；缓存键改抽取内容哈希。
- 03-docs：README 中英文、宣传图（HTML 源入库）、SKILL.md、desktop/README、CHANGELOG 1.8.0、desktop/VERSION rc.3。

## Non-Goals

- krkr/reallive/malie/siglus 的端到端运行时挂载（既有 Deferred-D3 不变）。
- Godot、NW.js、Electron 的文本翻译；RPG Maker 插件 JS 字符串与图片文字。
- 既有工具链下载（JDK/SDK/Gradle/Rust）的镜像改造（动到那块时按同一原则补）。
- WPF 真机交互验证：本机无 Windows，只出清单（acceptance/device-checklist.md），由用户实机执行。
- 不改 `localization-core` 既有条款（hymt3 引擎放宽发生在 `pc2android.py` 调度层，`localize_game` 契约不变）。

## Impact

- Affected specs: 新增 orchestration、studio-options-catalog、translation-defaults、rpgm-translation、release-docs 五份；主 spec `localization-core` 不改。能力重叠检索：`localization-core`/`qlie-*` 为覆盖包契约（CrySirror 引擎写覆盖产物），`rpgm-translation` 作用于 WebView 暂存资产，边界不同，裁决为新增能力而非 MODIFIED。
- Affected code: `skills/pc2android/scripts/{pc2android.py, studio_options.py(新), hymt3_settings.py(新), workbook_template.py(新), rpgm_localization.py(新), font_fallback.py(新)}`；`desktop/{Launch.py, Studio.ps1, build.py, VERSION, README.md, tests/}`；`requirements.txt`；`README.md`、`README.zh-CN.md`、`docs/images/`；`skills/pc2android/{SKILL.md, CHANGELOG.md}`；`tests/`（新增）。
- Risks: WPF 动态控件只能真机验（文本契约测试 + CI windows-smoke 兜底）；HYMT3 自动评估按耗时取优天然非确定（假翻译器 + 假时钟 + 固定平局规则钉死）；`pc2android.py` 为三域共享面（Ω 接线波单写）。

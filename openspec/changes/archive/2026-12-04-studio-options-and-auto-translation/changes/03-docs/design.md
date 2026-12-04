# Design: 03-docs

## 技术要点

- README 中英文成对修改（`docs/*/` 规则同样适用两份根 README）：项目特点“本地翻译”改为覆盖 QLIE + RPG Maker；补“不指定即自动、细节走 `~/.pc2android/config.json`”；“Windows 图形界面”章节选项描述改为“按游戏自动出现（翻译组按引擎能力出现，与有无对照表无关，无表可开本地模型翻译；作弊仅 WebView 引擎）”；支持来源表 RPG Maker 行补“可自动翻译”。
- 宣传图：HTML 源入库 `docs/images/src/studio-windows.html`；工作台“02 转换选项”改为动态目录示意（含翻译方式/目标语言两项，`requires` 显隐示意）；能力卡补“翻译闭环：对照表模板 → 模型翻译 → 思源黑体”；渲染命令写入源文件首行注释（Chrome headless）；PNG 重生成。
- SKILL.md：对照表来源/位置/格式要求；配置文件分节说明；CLI 变化（`auto/none`、`--target-language`、`--export-workbook`）；metadata version 1.8.0。
- desktop/README：契约节加“加法不升版”规则；环境中心“打开配置文件”入口与 `\\wsl$` 路径说明；版本引用更新。
- CHANGELOG 1.8.0：按既有四要素（内容 / 影响范围 / 触发条件 / 失败日志关键字 / 自查方法）。
- desktop/VERSION → 1.0.0-rc.3。
- 验证：`tests/test_release_docs.py` 承载 S6 的文档侧断言（CHANGELOG 四要素、版本、宣传图源）；症状锚 S6 的冻结方法仍在 `tests/test_studio_options_symptom.py`（不复制）。

03 域无产品叶，acceptance/closure.tsv 仅表头为有意（叶级判定由叶行验证命令与 test_release_docs 兜底）。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 宣传图源管理 | HTML 源入库 + headless Chrome 渲染 | 可复现、可改 | 只留 PNG（每次改图重画） |
| 文档验证 | 单测断言关键段落存在 | 机判可复跑 | 人工目检（不可复跑） |

## 三锚（冻结）

- α⁺（正锚）：`tests/test_studio_options_symptom.py::test_readme_documents_windows_gui`、`tests/test_release_docs.py::test_changelog_has_four_elements` —— 验证：python3 -m unittest tests.test_studio_options_symptom tests.test_release_docs -v
- α⁻（负锚）：`test_promo_source_missing_fails`（源文件缺席即红） —— 验证：python3 -m unittest tests.test_studio_options_symptom tests.test_release_docs -v
- αᶜ（消费者锚）：README 图片引用路径指向存在的 PNG；`desktop/VERSION` 被 `desktop/build.py` 读取 —— 验证：grep -n "studio-windows.png" README.md README.zh-CN.md && grep -n "VERSION" desktop/build.py

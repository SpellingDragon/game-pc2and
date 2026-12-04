# Tasks: 03-docs

- [x] 03.1 更新 `README.md` 与 `README.zh-CN.md`：本地翻译覆盖 QLIE + RPG Maker；「不指定即自动、细节走配置文件」与配置文件一句话；Windows 图形界面章节选项描述与动态目录一致；支持来源表补 RPG Maker 翻译（溯源 S6）；产出 `tests/test_release_docs.py`（文档断言模块；其 α⁺ 锚 `test_changelog_has_four_elements` 属 03.3、α⁻ 锚 `test_promo_source_missing_fails` 属 03.2，故 03.1–03.3 共享该模块，W4 单代理按 03.1→03.4 顺序完成后统一勾选） —— 验证：python3 -m unittest tests.test_studio_options_symptom tests.test_release_docs -v
- [x] 03.2 入库宣传图 HTML 源 `docs/images/src/studio-windows.html` 并更新（工作台翻译组、能力卡翻译闭环），用 headless Chrome 重渲染 `docs/images/studio-windows.png`（溯源 S6） —— 验证：test -f docs/images/src/studio-windows.html && test -f docs/images/studio-windows.png && python3 -m unittest tests.test_studio_options_symptom tests.test_release_docs -v
- [x] 03.3 更新 `skills/pc2android/SKILL.md`（对照表来源/位置/格式、配置文件、CLI 变化、version 1.8.0）、`desktop/README.md`（契约加法规则、配置文件入口、版本引用）、`skills/pc2android/CHANGELOG.md` 1.8.0 四要素（溯源 S5/S7） —— 验证：python3 -m unittest tests.test_studio_options_symptom tests.test_release_docs -v && grep -q "1.8.0" skills/pc2android/CHANGELOG.md && grep -q "config.json" skills/pc2android/SKILL.md && grep -q "加法" desktop/README.md
- [x] 03.4 升 `desktop/VERSION` 为 1.0.0-rc.3 并核对 `desktop/README.md` 版本引用（溯源 S5） —— 验证：grep -q "1.0.0-rc.3" desktop/VERSION

## 三锚（冻结）

- α⁺（正锚）：tests/test_studio_options_symptom.py::test_readme_documents_windows_gui / tests/test_release_docs.py::test_changelog_has_four_elements —— 验证：python3 -m unittest tests.test_studio_options_symptom tests.test_release_docs -v
- α⁻（负锚）：test_promo_source_missing_fails —— 验证：python3 -m unittest tests.test_studio_options_symptom tests.test_release_docs -v
- αᶜ（消费者锚）：README 图片引用指向存在的 PNG；desktop/VERSION 被 desktop/build.py 读取 —— 验证：grep -n "studio-windows.png" README.md README.zh-CN.md && grep -n "VERSION" desktop/build.py

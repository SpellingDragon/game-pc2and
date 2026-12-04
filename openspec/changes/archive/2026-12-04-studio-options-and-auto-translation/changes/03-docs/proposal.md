# Proposal: 03-docs（README、宣传图、SKILL、CHANGELOG、版本）

## 边界与依赖

- 依赖：00-catalog / 01-defaults / 02-rpgm-translation 的实现（文档描述必须与实现一致，故排在 W3 接线之后）；症状直译锚 S6 测试名（D6 冻结）。
- 被依赖方：无。
- 接口面：`README.md`、`README.zh-CN.md`、`docs/images/studio-windows.png` 与 `docs/images/src/studio-windows.html`（HTML 源入库，Chrome headless 渲染）、`skills/pc2android/SKILL.md`、`skills/pc2android/CHANGELOG.md`、`desktop/README.md`、`desktop/VERSION`、`tests/test_release_docs.py`。
- 禁止事项：不改实现文件；宣传图不得展示实现中不存在的选项或文案；README 不得宣称 WPF 已本地验证；版本号只在 desktop/VERSION 与 SKILL.md metadata/CHANGELOG 三处改动。

## 目标

1. README 中英文同步（S6）：Windows 图形界面章节、本地翻译覆盖 QLIE + RPG Maker、自动默认与配置文件表述、支持来源表。
2. 宣传图与实现一致：工作台翻译组、能力卡翻译闭环；HTML 源入库可复现。
3. 记录与版本一致：CHANGELOG 1.8.0 四要素、SKILL version、desktop/VERSION rc.3、desktop/README 契约加法规则与配置文件入口。

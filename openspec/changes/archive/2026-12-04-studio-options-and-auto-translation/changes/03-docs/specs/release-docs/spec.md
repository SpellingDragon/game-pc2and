# Capability Spec: release-docs

## ADDED Requirements

### Requirement: README 与实现一致 [C18]

两份 README MUST 含 Windows 图形界面章节、RPG Maker 自动翻译、配置文件与“不指定即自动”的表述，且引用的宣传图 MUST 存在；MUST NOT 宣称 WPF 已本地验证。

#### Scenario: 用户查看 README

- Given 实现完成后的仓库
- When 阅读两份 README
- Then 均含 Windows 图形界面章节、RPG Maker 翻译与 config.json 说明，图片路径存在

### Requirement: 记录与版本一致 [C19]

CHANGELOG MUST 含 1.8.0 条目的内容/影响范围/触发条件/失败日志关键字/自查方法；SKILL.md metadata version MUST 为 1.8.0；desktop/VERSION MUST 为 1.0.0-rc.3；宣传图 HTML 源 MUST 在库。

#### Scenario: 版本三处一致

- Given CHANGELOG、SKILL.md、desktop/VERSION
- When 读取
- Then 分别为 1.8.0 / 1.8.0 / 1.0.0-rc.3

#### Scenario: 宣传图源缺席即红

- Given docs/images/src/studio-windows.html 被删除
- When 运行文档测试
- Then 测试红

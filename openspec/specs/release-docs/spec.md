# Capability Spec: release-docs

### Requirement: README 与实现一致 [C18]

两份 README MUST 含 Windows 图形界面章节、RPG Maker 自动翻译、配置文件与“不指定即自动”的表述，且引用的宣传图 MUST 存在；MUST NOT 宣称 WPF 已本地验证。

#### Scenario: 用户查看 README

- Given 实现完成后的仓库
- When 阅读两份 README
- Then 均含 Windows 图形界面章节、RPG Maker 翻译与 config.json 说明，图片路径存在

### Requirement: 记录与版本一致 [C19]

CHANGELOG MUST 含当前发布版本条目的内容/影响范围/触发条件/失败日志关键字/自查方法；SKILL.md MUST NOT 维护独立版本号；`backend_version` MUST 取自 CHANGELOG 当前发布版本并与仓库发布 tag 一致；desktop/VERSION MUST 与 desktop/README 引用一致且独立于发布 tag；宣传图 HTML 源 MUST 在库。

#### Scenario: 版本来源唯一

- Given CHANGELOG、SKILL.md 与 `--studio-inspect` 输出
- When 读取
- Then CHANGELOG 当前条目版本与 `backend_version` 相等，SKILL.md 无 version 字段

#### Scenario: 宣传图源缺席即红

- Given docs/images/src/studio-windows.html 被删除
- When 运行文档测试
- Then 测试红

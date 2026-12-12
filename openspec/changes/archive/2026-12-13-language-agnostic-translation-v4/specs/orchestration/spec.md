# Orchestration Spec: language-agnostic-translation-v4

一级仅编排契约：能力实现与验证承诺全部下沉至 `changes/00-glossary-language-agnostic/specs/local-term-discovery/spec.md` 与 `changes/01-hymt3-v4-pipeline-docs/specs/{translation-defaults,glossary-pipeline-eval}/spec.md`。

## ADDED Requirements

### Requirement: 零源语言硬编码双域启动门

`01-hymt3-v4-pipeline-docs` 的启动门 MUST 满足：`00-glossary-language-agnostic` 全部叶（00.1–00.3）经 `leaf done` 落账，且 `localization_table.py` 与 `glossary.py` 已导出目标语脚本正交性接口、纯数学重复退化与单邻锁死过滤、清洗正交性护栏及升级后的 `[K1]`。

#### Scenario: 前置域未落账阻止后继域解锁

- Given `00-glossary-language-agnostic` 仍有未通过的叶
- When 调度器运行 `validate.sh wave`
- Then `01-hymt3-v4-pipeline-docs` 的叶不进入就绪集合

### Requirement: 并行工作流与默认模型隔离不变量

本变更全链路 MUST 保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 与 `requirements.txt` 不变，MUST NOT 触碰或提交并行活跃变更 `openspec/changes/zero-named-open-m1/` 及其在工作区中的非翻译代码与文档 hunk，且 MUST NOT 将任何游戏文本、金标或盲评原文写入仓库。

#### Scenario: 仅白名单翻译改动进入提交且并行变更原样保留

- Given 工作区同时存在本变更与未完成的 `zero-named-open-m1` 改动
- When 执行归档与按 hunk 拆分提交
- Then `zero-named-open-m1` 在工作区逐字节保留且未进入提交树，隔离导出提交树全量单元测试通过

### Requirement: F 收口、独立终审与归档门

F3 收口 MUST 同时具备：两域全部叶经 `leaf done` 实跑落账、`review`/`constants`/`closure`/`verify f` 机判 exit 0、仓外两套金标与 1,920 行确定性/81 条历史回归/630 题 SBS 盲评聚合实证入档，以及独立只读终审末轮 frontier 空且 verdict 放行；F4 归档与推送须在获用户明示后执行。

#### Scenario: 门禁全绿且获用户明示后完成归档与白名单推送

- Given 全部结构校验、独立终审与隔离提交树全量单测均为 exit 0 且用户已明示补建归档并仅提交翻译改动
- When 执行主 spec 同步核验、归档与推送
- Then 变更归档至 `openspec/changes/archive/2026-12-13-language-agnostic-translation-v4/`，三份主 spec 同步一致，且仅本变更白名单合入 `origin/main`

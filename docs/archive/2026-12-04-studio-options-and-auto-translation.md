# 变更归档记录：studio-options-and-auto-translation

| 项 | 内容 |
|---|---|
| 变更名 | `studio-options-and-auto-translation` |
| 流程 | openspec-multilevel-planning（一级编排 + 四域：00-catalog / 01-defaults / 02-rpgm-translation / 03-docs） |
| schema | `spec-driven` |
| 归档日期 | 2026-12-04 |
| 归档位置 | [`openspec/changes/archive/2026-12-04-studio-options-and-auto-translation/`](../../openspec/changes/archive/2026-12-04-studio-options-and-auto-translation) |
| 提交 | `f91ac2f`（123 文件，+8337 / −166） |
| 翻译流程说明 | [docs/translation-pipeline.md](../translation-pipeline.md) |

## 一、变更内容

- **Studio 选项目录后端驱动**：`--studio-inspect` 加法返回 `options` / `backend_version` / `workbook` / `qlie`；桌面端 `Launch.py` 选项→旗标映射（无 options 时回退旧硬编码），`Studio.ps1` 动态渲染控件（bool/choice、`requires` 显隐、历史记录通用 id→值存取）。
- **RPG Maker 自动翻译**：对照表模板导出（`--export-workbook`）、递归对照表发现、MV/MZ 文本抽取与回写（控制码保护、行数守卫）、本地模型翻译（模型双源自愈链、并发自动评估、内容缓存）。
- **字体自愈**：fontTools cmap 检测缺口 → 思源黑体三级下载（下载后复验）→ 系统字体兜底。
- **配置与默认**：`~/.pc2android/config.json`，优先级 旗标 > 配置 > 自动；`--localization-source` 支持 `auto|none|workbook|hymt3`（默认 auto）；新增 `--target-language`（默认 zh-Hans）；`--name` / `--application-id` 可省略并自动推导。
- **文档与版本**：两份 README、SKILL 1.8.0、CHANGELOG 1.8.0（四要素）、desktop/README、desktop/VERSION 1.0.0-rc.3、宣传图 HTML 源入库并重渲染 PNG。

## 二、关键决策

| 决策点 | 选择 | 理由 |
|---|---|---|
| Studio 契约 | 版本保持 1，仅加法字段 | 旧后端/旧客户端互不破坏；`Launch.py` 无 options 时旗标逐字回退 |
| 默认行为 | 不指定即推荐：有对照表用现成译文，无表不翻译 | 用户既定原则：一切自动，核心能力才暴露为可选项，细节走配置文件 |
| 翻译组出现条件 | 按引擎能力出现，与有无对照表无关 | 对照表只是输入来源之一；QLIE+hymt3 需表、RPGM 无表可抽取 |
| 空白译文语义 | 空白 = 未翻译，不覆盖原文；全空模板不参与对照表候选 | 防止导出模板或半成品表把已翻译文本清空 |
| 树内导出 | `--export-workbook` 目标在游戏目录内即具名拒绝 | 空模板会被下一次运行当成对照表并压过子目录真表 |
| 自愈与失败 | 回退链 + 修复记录；显式开启的能力全败即 fail-closed | 最大原则是自动完成，但不得静默交付不完整产物 |
| 归档方式 | `openspec archive` CLI 中止后按技能纪律手工等价执行 | 仓内主 spec 为手写格式（缺 `## Purpose`/`## Requirements`，12 份预存 spec 皆然），CLI 1.2.0 无法合并；未顺带迁移格式以免范围蔓延 |
| 并发改动 | QLIE save-pipeline 门控与配对 backport 断言一并提交 | 用户裁决：二者缺一则 HEAD 测试红，明示收编 |

## 三、验收凭据

- 承诺登记表 [claims.tsv](../../openspec/changes/archive/2026-12-04-studio-options-and-auto-translation/acceptance/claims.tsv)：19 条（MUST）全绿；spec `[Cn]` 双向闭合。
- 变异验证：19 份变异补丁全部击杀（`acceptance/mutations/`）；15 份红日志（`acceptance/red/`：6 条实现前首日红 + 13 条变异捕获）。
- 独立验证：round-1 … round-13（`acceptance/verification/`），末轮 frontier 空、verdict 放行；归档后 review / verify f 复跑 exit 0。
- DoD D1–D11 逐条有证（`acceptance/DOD.md`，含 F3 执行记录）。
- 回归：`python3 -m unittest discover -s tests` 325 tests OK（skipped=21）；`discover -s desktop/tests` 17 tests OK；契约版本行 `git diff` 零命中。
- 真机清单：`acceptance/device-checklist.md` 在档（Windows 实机未跑，用户裁定）。

## 四、Spec 转正

- 一级：[`openspec/specs/orchestration/spec.md`](../../openspec/specs/orchestration/spec.md)——3 块 MODIFIED（启动门 / 波次解锁语义 / 收口门）+ 2 块 ADDED（契约加法不变量 / 自愈不变量）原字节合并，逐块机证在场。
- 二级（delta 去 `## ADDED Requirements` 行原字节转正）：[`studio-options-catalog`](../../openspec/specs/studio-options-catalog/spec.md)、[`translation-defaults`](../../openspec/specs/translation-defaults/spec.md)、[`rpgm-translation`](../../openspec/specs/rpgm-translation/spec.md)、[`release-docs`](../../openspec/specs/release-docs/spec.md)。

## 五、已知边界

- WPF Studio 界面本机不可验（macOS 环境）：文本契约测试 + 真机清单兜底，待 Windows 实机执行。
- 仓内主 spec 与 openspec CLI 1.2.0 的格式不兼容属预存债务（12 份历史 spec），本变更未处理。
- 上一变更（qlie-pipeline-hardening）的 orchestration delta 未合入主 spec 属预存状态，本变更未回补。
- HYMT3 自动并发评估取决于运行时机器状态，指标以修复记录 `[remediation]` 行为准。

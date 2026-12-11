# Orchestration Spec: respect-model-translation

一级仅编排契约：能力实现与验证承诺全部下沉至 `changes/00-glossary-no-hardcoding/specs/local-term-discovery/spec.md` 与 `changes/01-hymt3-pipeline-docs/specs/{translation-defaults,glossary-pipeline-eval}/spec.md`。

## ADDED Requirements

### Requirement: 无硬编码翻译两域启动门

`01-hymt3-pipeline-docs` 的启动门 MUST 满足：`00-glossary-no-hardcoding` 全部叶（00.1–00.3）经 `leaf done` 落账，且 `glossary.py` 已移除硬编码词表/称谓映射/标签改写/停用词表并导出升级后的 `CACHE_IDENTITY`（`[K1]`）。启动门开启前 MUST NOT 修改 `pc2android.py` 或规则/策略文档。

#### Scenario: 前置域未落账阻止后继域派发

- Given `00-glossary-no-hardcoding` 仍有未通过的叶
- When 调度器运行 `validate.sh wave`
- Then `01-hymt3-pipeline-docs` 的任何叶均不出现在就绪集合中

### Requirement: 默认模型与隔离保护不变量

本变更全链路 MUST 保持默认模型 `Hy-MT3-1.8B-Q4_K_M.gguf` 不变，MUST NOT 触碰 `openspec/changes/unsupported-engines/`、`requirements.txt` 或在途外部构建缓存文件。

#### Scenario: 旧版缓存与无关变更零干扰

- Given 工作树存在 `openspec/changes/unsupported-engines/ORCHESTRATION.md` 既有改动，且缓存目录存在旧版缓存文件
- When 完成两域实施与全量验证
- Then 无关变更文件与旧缓存文件字节零修改，默认模型名保持 `Hy-MT3-1.8B-Q4_K_M.gguf`

### Requirement: 尊重模型输出收口与归档门

F3 收口 MUST 同时具备：症状直译锚 `[C4]` 红→绿双证据及完整回滚即红证据、`review`/`constants`/`closure`/`claims f`/`verify f` 全部机判 exit 0、全量 `python3 -m unittest discover tests` 通过、以及独立只读审校末轮 frontier 空且 verdict 放行；F4 归档与 git 提交为法定停点，MUST 获用户明示后方可执行。

#### Scenario: 缺少回滚即红证据或独立终审放行不得归档

- Given 所有单元测试已通过但缺少回滚即红日志或独立终审放行报告
- When 尝试进入 F4 归档
- Then F3 阻断收口，必须补齐凭据并复跑全量门禁后再停线请示

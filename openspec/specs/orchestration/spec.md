# Orchestration Spec: engine-localization-adapters

## Purpose

一级仅编排契约：域实现契约下沉各 `changes/<NN-domain>/specs/<capability>/spec.md`。
## Requirements
### Requirement: 启动门

W2 启动门 MUST 满足：W1 麻雀切片绿（症状直译锚 S1/S5 两行）且 design D6 接口常数已冻结；未满足则域代理 MUST 只读设计不写码。W3 启动门 MUST 满足：W2 三单全部回收并经 Ω 复验。

#### Scenario: 启动门未开不得写码

- Given W1 症状直译锚仍红或 D6 未冻结
- When W2 代理开始实施
- Then 代理停在读设计/写测试骨架，不得写实现文件；启动门由 Ω 在派发单中显式声明

### Requirement: 波次解锁语义

波次=汇报分组；解锁=依赖入 main。同波内文件簇零相交的叶 MUST 全部并发派发（R28）；`pc2android.py` 为共享面，MUST 只由 Ω（W1 的 `studio_inspect` 接线）与 W3 接线单单写，域代理 MUST NOT 改写。

#### Scenario: 释放事件当场消费

- Given W1 单完成并经 Ω 复验（R7）
- When W2 三单文件簇已解锁
- Then Ω 立即并发派发 W2 三单，不等整波指令（R31）

### Requirement: 收口门

F3 收口 MUST 含：症状直译锚红→绿双证据、回滚即红验证、独立验证报告末轮 frontier 空 + verdict 放行。

#### Scenario: 缺双证据不得归档

- Given 域测试全绿但症状直译锚无首日红日志
- When Ω 试图收口
- Then F3 判失败，补齐红日志（或回滚重验）后重走收口

### Requirement: 零钩子不变量

引擎侧 MUST 零翻译钩子、MUST 零改写原始档案、MUST 无运行时翻译 JSON；覆盖包是唯一译文载体。

#### Scenario: 钩子与改写双禁

- Given 任一引擎域产出
- When 覆盖包生成
- Then 原始档案字节不变（哈希断言）∧ 产物仅为新增覆盖包/散文件 ∧ 无 `*-translations.json`

### Requirement: 契约加法不变量

Studio 契约版本号 MUST 保持 1；`--studio-inspect` MUST 只新增可选字段（`options`、`backend_version`、`workbook`、`qlie`），旧后端无该字段时 Launch.py MUST 回退硬编码选项，生成旗标与今日逐字相同。

#### Scenario: 旧后端不被中断

- Given 后端 inspect 响应不含 options 字段
- When Launch.py 构建旗标
- Then 走回退路径且不抛错；`check_contract` 对 contract=1 仍通过

#### Scenario: 契约版本不升

- Given 本变更全部实现
- When 查看 Launch.py 的 CONTRACT 与 pc2android.py 的 STUDIO_CONTRACT_VERSION
- Then 两者均为 1 且未被本变更修改

### Requirement: 自愈不变量

每个外部依赖步骤（模型下载、字体下载、对照表发现、并发评估）MUST 有回退链并写入修复记录；用户显式开启的能力若所有回退都失败，MUST fail-closed 并给可操作错误，MUST NOT 静默交付不完整产物。

#### Scenario: 回退链留痕

- Given 模型首源下载失败
- When 次源成功
- Then 产物校验通过且修复记录含首源失败原因与次源路径

#### Scenario: 显式开启的能力全败不静默

- Given 用户开启本地模型翻译且所有模型源失败
- When 流水线继续
- Then 以非零退出中止，错误消息含可操作提示（配置 model_url / 检查网络）

### Requirement: 域依赖与波次解锁 [C1]

一级变更 MUST 只在依赖**叶**的产物入 main 后解锁下游叶（叶粒度；探测/骨架叶可无上游依赖）；波次是汇报分组，MUST NOT 整波等待。

#### Scenario: 下游域提前开工

- Given W1 麻雀未通过
- When 03 域试图组装 APK
- Then 派发单被拒绝，并具名阻塞域与缺失产物

### Requirement: GPL 全栈与源码入口 [C2]

RGSS 引擎与 Android 应用层（reworked fork 全栈）MUST 以 GPL-3.0 分发，源码入口与
GPL-3.0 文本 MUST 随 APK；pc2android 打包器 MUST NOT 链接或包含引擎代码（仅装配产物）。

#### Scenario: 源码入口缺失

- Given APK 分发产物检查
- When 核对 `assets/licenses` 与源码入口地址
- Then 缺失项判红，拒绝发布

### Requirement: 翻译零原目录改写 [C3]

翻译 MUST 写入产物（重打包 `Game.rgss3a` 或覆盖包），非文本单元 MUST 逐字节保真；
游戏原目录 MUST 零改写。

#### Scenario: 原目录哈希漂移

- Given 翻译构建完成
- When 对比游戏原目录哈希
- Then 任何改写判红并拒绝交付

### Requirement: 验收证据绑定构建 [C4]

真机/模拟器交付验收 MUST 记录 source/artifact/installed 的 SHA-256 并绑定最终交付构建；
任何重建导致 APK SHA-256 变化时旧包验收立即失效，MUST 对最终产物重新完成四面互动路径验收（控制面、菜单与模态浮层闭环面、渲染视觉面、翻译面），关键画面（含背景切换与立绘部件叠加、模态浮层写入与退回前后对比）MUST 经目视审图核验；
桌面证据、仅首句截图或纯烟雾点击 MUST NOT 替代完整实机互动路径验收。

#### Scenario: 桌面截图冒充真机

- Given 验收报告只含桌面截图
- When ⚙runtime-evidence 校验
- Then 证据项缺失，验收不通过

#### Scenario: 重建后沿用旧包验收

- Given 引擎、补丁、翻译表或配置调整后重新打包产生新的 APK SHA-256
- When 尝试沿用旧包的部分或全部验收记录直接交付
- Then 构建哈希绑定失配，拒绝交付，必须对最终 APK 重跑完整四面验收

#### Scenario: 模态浮层穿透或视觉接缝漏检

- Given 验收仅覆盖首句推进或未校验空槽存档即时刷新、嵌套确认弹窗关闭后的非穿透退回与立绘/背景目视审图
- When 校验交付验收证据
- Then 菜单闭环面或渲染视觉面证据缺失，验收不通过

### Requirement: 本地术语特异性启动门

`01-pipeline-eval-docs` 的启动门 MUST 满足：`00-local-term-discovery` 全部叶（00.1–00.4）经 `leaf done` 勾选落账且 `glossary.py` 已导出 `[K1]`/`[K2]`/`[K3]` 常量与单字基线/特异性筛选入口。未开启动门前 MUST NOT 改动 `pc2android.py` 缓存身份或撰写最终评测对比文档。

#### Scenario: 前置域未就绪阻止越序接线

- Given `00-local-term-discovery` 中仍有未通过的叶
- When 调度器计算就绪叶集合
- Then `01-pipeline-eval-docs` 的叶不得出现在就绪派发集合中

### Requirement: 零外部词典与零游戏数据入仓不变量

本变更全链路 MUST NOT 新增外部静态词频词典文件或第三方 Python 依赖，且仓外评测集中的游戏原文、金标词条与对照译文 MUST NOT 写入任何受版本控制文件。

#### Scenario: 仓内只留方法与聚合指标

- Given 仓外两套评测集完成前后对比实跑
- When 回写文档与台账
- Then 仓库内仅出现行数、金标数、候选数、召回率、精确率与耗时等聚合数字，不出现游戏原词或金标词条

### Requirement: 本地术语特异性收口与归档门

F3 收口 MUST 同时具备：症状直译锚红→绿双证据、完整回滚即红验证、`claims`/`closure`/`constants`/`review`/`verify` 全部机判 exit 0、末轮独立只读审校报告 frontier 为空且 verdict 为放行、以及仓外两套评测集实跑对比记录；归档为法定停点，MUST 获用户明示确认后方可执行。

#### Scenario: 缺少首日红证据或独立放行不得收口

- Given 所有单元测试已通过但缺少首日红日志或独立审校放行报告
- When 编排者尝试进入 F4 归档
- Then F3 判定阻断，必须补齐凭据并复跑全量门禁后再停线请示归档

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


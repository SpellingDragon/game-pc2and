# Orchestration Spec: engine-localization-adapters

## Purpose

一级仅编排契约：域实现契约下沉各 `changes/<NN-domain>/specs/<capability>/spec.md`。
## Requirements
### Requirement: 启动门

W1 启动门 MUST 满足：W0 各探针叶全部回收并经 Ω 复验，Ω 在派发单中显式声明麻雀域；W2 启动门 MUST 满足：W1 麻雀机制证实（无头回放渲染出标题）；W3 启动门 MUST 满足：W2 对应域格式层入 main；W4 启动门 MUST 满足：W3 各域全部回收并经 Ω 复验。未满足则域代理 MUST 只读设计不写码。

#### Scenario: 探针未回报不得写实现

- Given W0 的 03.1 脚本格式清点尚未回收
- When 03 域代理开始 W2 格式层实施
- Then 代理停在读设计，不得写 `crates/crysirror-aoi/` 实现；启动门由 Ω 在派发单中显式声明

#### Scenario: 麻雀证伪不得扩规模

- Given W1 麻雀链证伪（脚本入口无法静态定位或无法渲染出标题）
- When Ω 准备派发 W2
- Then Ω 不派发 W2，停在重大取向裁定（◉）并按 D6 列候选处置

### Requirement: 波次解锁语义

波次=汇报分组；解锁=依赖入 main。同波内触碰集 T 行级零相交的叶（文件级仅共享 PR 级相邻行，各域只追加自己的行）MUST 全部并发派发；各域各在独立 git worktree 实施；`pc2android.py` 为共享面，MUST 只由 W4 接线单单写，域代理 MUST NOT 改写。

#### Scenario: 释放事件当场消费

- Given W2 的 02 域归档层单完成并经 Ω 复验
- When 02 域 W3 VM 层叶已解锁
- Then Ω 立即派发该单，不等 03 域回收

#### Scenario: 域代理越界改共享面被拒

- Given 02 域代理的任务需要让 pc2and 识别 Bishop
- When 代理准备改 `pc2android.py` 的引擎检测表
- Then 该改动不在其白名单内，代理上报 Ω，由 W4 接线单实现

### Requirement: 收口门

F3 收口 MUST 含：各游戏症状直译锚红→绿双证据、回滚即红验证、独立验证报告末轮 frontier 空 + verdict 放行、`runtime-evidence.tsv` 经 `validate.sh runtime-evidence` exit 0、各份独立 PR 已向上游发出。

#### Scenario: 缺真机证据不得归档

- Given 域测试全绿但某游戏的 APK 截图未确认标题画面
- When Ω 试图收口
- Then F3 判失败，补齐该游戏的端到端证据后重走收口

#### Scenario: 契约面被动

- Given 任一 CrySirror 域改动了共享 crate
- When F1 执行契约 diff 断言
- Then `git diff upstream/main..HEAD -- crates/crysirror-{core,runtime,text}/` 非空，F1 判失败并回退该改动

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

### Requirement: 注册行接线契约

各适配器 PR 各自 MUST 自含宿主注册，形态对齐上游先例 `883f732e`：`crates/crysirror-launch/src/core.rs` 追加 `crysirror_<engine>::adapter::register(&mut registry)?;` 与对应 `Config::validate` 分支；`src/detect.rs` 追加 `mod <engine>;` 与 `if let Some(plan) = <engine>::detect(dir,&names,&name)? {return Ok(plan);}`；`Cargo.toml` 追加依赖。各 PR 之间在这些文件上的相邻行冲突 MUST 由 Ω 在上游合并时序上顺序 rebase 消解，MUST NOT 通过让某份 PR 依赖另一份来规避。

#### Scenario: 注册自含

- Given 02 域 PR 分支
- When grep `crates/crysirror-launch/src/core.rs`
- Then 含 `crysirror_bishop::adapter::register` 且不含 `crysirror_aoi`

#### Scenario: PR 互不引用

- Given 各 PR 已发出
- When 读取任一份 PR 正文
- Then 不含对另一份 PR 编号的依赖声明

### Requirement: 静态分析边界

各域探针与实现 MUST 只做静态检查（Bishop 的保护器仿真脱壳依 owner 授权 S「模拟，逆向脱壳」为显式例外，⊘ 原生执行）（读取游戏文件字节、DLL 导出表、既有开源参考源码），MUST NOT 执行原始 EXE/DLL、模拟器、调试器或着色器编译器；GARbro 参考移植 MUST 保留 MIT 许可声明并记录来源 commit。

#### Scenario: 不执行原始二进制

- Given 探针需要确认某操作码语义
- When 代理选择分析手段
- Then 只读字节与导出表；⊘ 用 Wine/虚拟机运行 `game.exe` 取证

### Requirement: 降级回报不变量

任何域探针 MUST NOT 自行缩小 adopt 契约范围或扩大到破解；探针证伪时 MUST 停下并向 Ω 回报候选处置，由 Ω 在法定停点列清单待用户裁定。

#### Scenario: 脚本加密探针证伪

- Given 03.1 探针证实 Aoi 脚本加密且无法在合理成本内解密
- When Ω 收到回报
- Then Ω 停在重大取向裁定（◉），列出「仅归档/图片能力入库、VM 延后 / 终止 03 域」等待裁；⊘ 代理或 Ω 自行选择

### Requirement: 交付验收判定（D5a 修订，2026-12-10）

引擎接入成功 MUST 以该游戏完成交付验收为唯一判据。四平面判定 MUST 按 D5a：具名缺口仅限「引擎固有缺失／手机硬件缺键且无替身／当路径不可达」三类并附源码证据；端口未接、重写壳、脚本代打与验收序列漏洞 MUST 判红。验收构建与交付构建 MUST 为同一产物（`PC2A_DELIVERY_APK_<ENGINE>` 通道 + `runtime-evidence` 同 sha 绑定）。

#### Scenario: 端口未接不得记缺口

- Given 某引擎标题存在真实菜单项而端口未接线
- When 交付轮走到该菜单面
- Then 该步判红并立修复叶，不得以「无入口」记具名缺口

#### Scenario: 验收件与交付件不同即无效

- Given 验收轮构建了临时 APK 而交付目录是另一件正式机翻构建
- When 判定接入成功
- Then 判定无效；MUST 以同一 sha 的正式件重走四平面


### Requirement: 具名 Open 禁入交付门 [C1]

交付门禁 MUST 把所有 M1 范围内的引擎具名 `Open`、`Pending`、`Partial` 及验收 `gap` 视为未达标交付，MUST NOT 以「具名缺口」放行进入 `~/Downloads`；仅经静态与运行时实证原游戏本身不存在的功能可记为 `absent`。

#### Scenario: 含 M1 具名 Open 的引擎被门禁拦截

- Given 任一目标引擎（WillPlus、Aoi、Pasture、SRPG Studio、Artemis、Bishop）仍存在 M1 清单内的具名 `Open`、`Pending`、`Partial` 或验收 `gap`
- When 运行 `tests/test_zero_open_gate.py` 交付门禁检查
- Then 门禁以非零退出并逐条列出未清零的具名 Open 锚点，拒绝放行交付

#### Scenario: 未达标旧交付包先移出交付目录且延后更新对外文档

- Given `~/Downloads` 中存在先前按旧口径放行的未达标 CrySirror APK
- When 执行 `01.1` 移出暂存叶
- Then 未达标 APK 被可逆移至 `~/.pc2android/[K1]/` 并落盘 SHA-256 台账，且在全部六台与 `09.4` 过门前 MUST NOT 修改 `skills/pc2android/CHANGELOG.md` 宣称已达标

### Requirement: 共享层改动逐项报批门 [C2]

本变更实施期间，任何涉及修改 CrySirror 共享 crate（`crates/crysirror-{core,runtime,text,audio,image,scene,lua}/`）的任务 MUST 在写码前停在法定停点 `◉ 共享层报批`，向用户提交改动范围、ADR 依据与影响面并获明确批准后方可实施；未经批准的共享层 diff MUST 在集成与 F1 门禁中被拦截。

#### Scenario: 未获批准改动共享 crate 被阻断

- Given 某引擎域任务试图在未经用户报批的情况下改动 `crates/crysirror-lua/` 或 `crates/crysirror-runtime/`
- When Ω 审单或 F1 契约门禁检查该分支相对基线的共享层 diff
- Then 检查返回非空 diff 报错并拒绝合入，必须先回退或停在 `◉ 共享层报批` 等待批复

### Requirement: M1/M2 分层结转与五平面收口门 [C3]

本变更只承接 M1 可玩闭环清零，M2 长尾分母 MUST 在各引擎域 `design.md` 中显式造册结转且 MUST NOT 伪装为已关闭；每台引擎放行入 `~/Downloads` 前 MUST 通过升级后的五平面真机交互验收（控制、菜单/模态/存读、翻译、核心玩法、音频实机非静音）并绑定最终 APK SHA-256。

#### Scenario: 无实机音频非静音证据不得放行

- Given 某台引擎四面截图无失败但未采集到实机音频播放轨非静音实证
- When 运行 `08` 集成交付域的五平面真机验收
- Then 验收判红，拒绝将该 APK 放行至 `~/Downloads`

#### Scenario: M2 结转项独立造册不混入已关闭清单

- Given 某引擎完成全部 M1 清零叶
- When 审查该域 `design.md` 与 `SATD.md`
- Then M2 结转清册完整列出所有尚未清理的冷门分母/长尾项，未把 M2 项标为已关闭

### Requirement: 译文控制字符清洗与引擎字形防御门 [C39]

所有经 `pc2android` 生成或导入的译文与运行时覆盖表 MUST 阻断除合法空白排版字符外的 Unicode `Cc` 控制字符及结构化泄漏垃圾，且 CrySirror 引擎侧 `GlyphRun` 提交边界（`crysirror-krkr` 与 `crysirror-willplus`）MUST 在零共享 crate 改动的前提下跳过非排版控制字符，防止 `crysirror-scene` 报 `invalid positioned glyph` 致命停机；用户反馈的 KiriKiri 样本 MUST 通过模拟器关键路径实操复现与 SHA-256 绑定验证。

#### Scenario: 含退格控制符的污染译文被生成门禁与回写闸门拦住且引擎不崩溃

- Given 译文或旧对照表包含 `\x08oxed{` 等退格控制符与结构化泄漏内容
- When 运行 `tests/test_glyph_control_l10n_guard.py` 或在模拟器推进 KiriKiri 反馈样本关键路径
- Then 生成校验与回写闸门拒绝污染条目进入产物，且引擎渲染层对控制字符安全降级零崩溃

#### Scenario: 单一计划真源签字驱动与波次收束
- 当 `m2-zero-unadjudicated-open` 通过逻辑计划签字且首日红日志在档
- 则各域按拓扑依赖与触碰集合单推进，并在全部契约绿灯后进入独立终审

#### Scenario: 单一计划真源签字驱动与波次收束
- 当 `t1-t3-engine-maturity-unification` 通过逻辑计划签字且首日红日志在档
- 则各域按拓扑依赖与触碰集合单推进，并在全部契约绿灯后进入独立终审

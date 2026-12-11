# Orchestration Spec: unsupported-engines

一级仅编排契约：域实现契约下沉各 `changes/<NN-domain>/specs/<capability>/spec.md`。

## MODIFIED Requirements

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


## ADDED Requirements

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

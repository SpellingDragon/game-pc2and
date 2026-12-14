# Spec: bishop-m1

## Requirements

### Requirement: Bishop 全套 BGM/SE/语音音频接线闭环 [C28]

`crysirror-bishop` MUST 将 BGM、SE 与语音资源指令接入共享 `Command::PlayAudio`/`StopAudio`，并将 `system.rs` `SUBSET` 中的音频项由 `Pending` 转为 `Implemented`，彻底消除全静音。

#### Scenario: 标题与首场景发出有效 PlayAudio 命令

- Given 合成或零售 Bishop 剧本执行 BGM/SE/语音资源指令
- When `BishopVm` 步进提交宿主命令
- Then 产出对应通道 `Command::PlayAudio` 且音频资源可解为 PCM

### Requirement: Bishop 原生存读 OutputData/InputData 与游戏内存档入口 [C29]

`crysirror-bishop` MUST 实现游戏内存档入口与 `OutputData`/`InputData` 原生槽位读写，持久化真实游戏进度并支持读档恢复，坏档 MUST 具名报错且不破坏现有槽位。

#### Scenario: 游戏内存档后重启读档恢复场景与变量

- Given 玩家进入游戏推进若干行并触发存档后重启读档
- When `save.rs` 执行原子写盘与载入
- Then 恢复到存档时的场景、行号与 `#` 变量状态

### Requirement: Bishop 消除 Game 场景表外指令 Blocked 停机 [C30]

`crysirror-bishop` MUST 实现游玩主链触达的 BSXScript 3.3 指令、表达式与变量表（`#day`/`#result`/`#select_*`），游玩连续推进多场景 MUST NOT 因表外指令落入 `Blocked` 停机。

#### Scenario: 连续跨场景执行不触发 Blocked 停机

- Given 合成或零售开场与后续场景字节码流
- When `vm::Machine` 连续步进执行
- Then 正确更新变量并跨段衔接下一场景，不返回 `Blocked` 停机态

### Requirement: Bishop 选项家族设置菜单与六单元回标题交互闭环 [C31]

`crysirror-bishop` MUST 实现 `0x33`/`0x34` 选项菜单、启用标题「设置」界面（移除 `Disabled`）、打通 Game→Title 返回路由与六单元文本/输入/翻页/回溯/自动/跳过消费。

#### Scenario: 打开设置菜单、作出选项并可返回标题

- Given 玩家在标题打开设置调整音量、进游戏完成一次选项选择并返回标题
- When 派发对应输入帧
- Then 设置界面可操作、选项写回 `#select_value` 且返回标题后可再次开档

### Requirement: Bishop .layout 关键帧动画发布 [C32]

`crysirror-bishop` MUST 将 `.layout` 与 `*_anim_sc.txt` 关键帧动画发布到共享场景图层，MUST NOT 仅解析而不渲染。

#### Scenario: 关键帧动画随帧推进更新共享图层

- Given 含 `*_anim_sc.txt` 动画定义的布局文档
- When `BishopVm` 连续推进多帧
- Then 共享视觉图层按关键帧序列产生预期位置/帧变化

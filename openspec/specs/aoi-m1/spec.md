# Spec: aoi-m1

## Requirements

### Requirement: Aoi 0x40 BGM 轨道解析与全流程播音 [C10]

`crysirror-aoi` MUST 解析 `_AgsSoundBgmPlay`（opcode `0x40`）的轨道编号映射并通过共享音频通道 0 播放 BGM，MUST NOT 仅记录日志而不发声。

#### Scenario: 标题与剧情触发 0x40 发出 PlayAudio 通道 0

- Given 标题初始化或脚本执行 `0x40 <track>`
- When `AoiVm` 提交宿主命令
- Then 发出通道 0 `Command::PlayAudio` 且应用系统 BGM 音量，`docs/native-api/aoi.md` 中 `0x40` 转为 `handled`

### Requirement: Aoi 原生存档 dragon.sav/dat/red 双向闭环 [C11]

`crysirror-aoi` MUST 完整实现 `dragon.dat`、`dragon.red` 与 `dragon.sav` 原生存档的导入、导出与会话恢复，损坏或截断档案 MUST 显式报错且不覆盖原有存档。

#### Scenario: 原生存档导入导出往返一致

- Given 合法合成或零售原生存档字节
- When 执行导入、恢复会话并重新导出
- Then 关键标志/场景/变量完全恢复且原生存档布局字段校验通过

### Requirement: Aoi UI 菜单任务树与游玩可达 Open opcode 清零 [C12]

`crysirror-aoi` MUST 将游玩路径可达的 UI 菜单与状态指令（`0x60`..`0x62`、`0x66`、`0x72`..`0x76`、`0x78`、`0x80`、`0x81`、`0x39`、`0x50`、`0xe2`、`0xe3`）映射到共享 UI/状态能力，游玩路径 `Machine::unmapped()` MUST 为空。

#### Scenario: 执行 UI 任务树指令不进入 unmapped 列表

- Given 脚本执行上述菜单与状态指令序列
- When `Machine` 步进执行
- Then 状态表与 UI 节点按原生语义更新且 `Machine::unmapped()` 长度为 0

### Requirement: Aoi 0x52/0x53 精灵站位转场与 0x07 等待单位标定 [C13]

`crysirror-aoi` MUST 按原生 9 位 x 坐标表与 `_AgsTerritoryChangeEffect` 目录呈现 `0x52`/`0x53` 精灵与转场，且 MUST 标定 `0x07` 等待时长换算。

#### Scenario: 0x52/0x53 按位置槽与转场参数提交视觉命令

- Given 脚本执行 `0x52`/`0x53` 带槽位与转场编号
- When 生成场景帧
- Then 精灵落于对应原生 x 坐标并提交转场参数，不再以未建模占位

### Requirement: Aoi 0xe1 过场视频闭环（共享层报批）[C14]

经 `◉ 共享层报批` 批准方案后，`crysirror-aoi` MUST 播放 `0xe1` 过场视频帧并支持按键跳过，MUST NOT 静默瞬时结束进入 `Machine::degraded()`。

#### Scenario: 0xe1 播放过场视频不记入 degraded

- Given 脚本执行 `0xe1` 播放影片
- When 宿主推进视频帧直至结束或用户跳过
- Then 提交视频视觉帧且 `Machine::degraded()` 不再包含影片降级条目

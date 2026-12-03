# Capability Spec: qlie-save-restore

### Requirement: 恢复矩阵完备 [C11]

kind→Phases 覆盖表与 save 字段清单同源；任何已保存字段无恢复路径必须具名失败（测试枚举全部 kind）。

#### Scenario: 缺项即红

- Given 一个 save 含 motion+media+capture+generator 的合成场景
- When restore 覆盖表删除某 kind 的 Entry
- Then 测试红且错误消息含 kind 名

### Requirement: 读档对象集合不缩水 [C12]

读档完成首帧后，对象 kind/asset 集合 ⊇ 存档时集合；motion 补间未冻结、media/capture/generator 内容在位，无需后续场景自愈。

#### Scenario: 首帧即还原

- Given 存档时对象集合 S
- When 新进程 load 完成
- Then 首帧后集合 ⊇ S 且 motion seek 与存档值一致

### Requirement: 读档事务化 [C13]

读档任一步失败必须回滚上一可见状态、清理 cover、不残留黑层、错误日志含 step/id/kind；VM 不因单资源失败死亡。

#### Scenario: 损坏资源回滚

- Given 存档引用缺失资源
- When load 执行
- Then 屏幕回到 load 前状态且日志含缺失资源标识

### Requirement: 缩略图与顺序稳定 [C14]

save 缩略图捕获读可见根（Game+System 合成）；restore 后 id 按保存序号分配，同优先级 z 不因字典序翻转。

#### Scenario: 缩略图非空

- Given 游戏内画面
- When 保存
- Then 缩略图包含游戏画面（非全黑/非仅留白）

### Requirement: 格式不变量 [C15]

IMOSAVE110 外部格式字节兼容：旧档可读、新档仍为该格式；自产档回读一致（锚：`test_hardening_save_format_stable`，旧档夹具 + 版本字节断言 + 回读往返）。

#### Scenario: 旧档读取

- Given 修复前生成的存档
- When 新构建读取
- Then 成功恢复且字段集合不缩水

### Requirement: 缓存与时钟重建 [C28]

对象重建后 `hit_mask_sources` 与 `embedded_media` 必须按存档时钟重建，不得因 `preparing` 期 images 为空而永久丢失（锚：`test_hardening_media_cache_rebuild`）。

#### Scenario: 重建后缓存不丢

- Given 存档时对象带命中缓存与嵌入媒体时钟
- When 读档重建完成
- Then 缓存键集合与时钟位置与存档一致

### Requirement: 相机与锚点重挂 [C30]

priority 迁移导致相机选择变化时，anchor 代理必须重挂到新相机子树；相机选择为单值权威而非逐次扫描（锚：`test_hardening_camera_reattach`）。

#### Scenario: 相机迁移后锚点跟随

- Given 两对象 priority 迁移触发相机更换
- When 重建完成
- Then anchor 子节点父链指向新相机组

### Requirement: 快照嵌套观测 [C32]

scene 共享常量 `MAX_SNAPSHOT_NESTING` 的基线放宽（3→8）必须以 QLIE config/save 实测嵌套深度锚定并冻结观测值，共享面不得再扩（锚：`test_hardening_snapshot_nesting_observed`）。

#### Scenario: 观测深度不超冻结值

- Given QLIE config 与 save 截图组合
- When 统计 snapshot 嵌套深度
- Then 深度 ≤ 冻结观测值且常量保持 8

### Requirement: 静默降级清除 [C33]

读档失败路径不得以 `Ok(false)`/`let _ =`/仅 eprintln 吞错：每处失败须 `append_log` 且错误消息含 step/id/kind；cover 释放失败同样入日志（锚：`test_hardening_load_failure_logged`）。

#### Scenario: 失败必留日志

- Given 资源缺失的存档
- When load 失败
- Then 日志含 step/id/kind 且无黑层残留

### Requirement: 域收口 [C16]

L1 全绿重复 ≥10；L2 load-window 自 load 触发起黑帧=0 且视觉对象集按 kind 计数一致（身份重映射下不作逐 id 比对）；本域新增强度断言不得在后续叶减弱。

#### Scenario: 重复稳定

- Given 域测试集
- When 连续 10 次
- Then 全绿且无 flaky

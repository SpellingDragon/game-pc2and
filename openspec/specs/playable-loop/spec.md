# playable-loop：05-playable-loop-remediation

#### Scenario: Bishop Game 场景渲染修复 [C118]
- 当 进入 Bishop 游玩场景
- 则 背景与场景图真实渲染且非黑屏

#### Scenario: Bishop 游玩缺口闭环 [C119]
- 当 检查 Bishop 菜单/存读/回溯等项
- 则 可实现项闭环，确无项转 absent，无 open gap

#### Scenario: SRPG Studio 渲染对齐 [C120]
- 当 进入 SRPG 游玩场景
- 则 场景图与地图渲染真实且非占位框

#### Scenario: Artemis 按压只推进一条对白 [C121]
- 当 一次物理按压
- 则 仅消耗一次 @ 点击等待，不连跳两条

#### Scenario: Artemis 夜间场景不再异常卡死 [C122]
- 当 游玩到夜间场景
- 则 无异常卡死并完成该场景

#### Scenario: Artemis 具名 gap 复核闭环 [C123]
- 当 检查 Artemis 16 项具名 gap
- 则 可实现项实现，确无项 absent，无 open gap

#### Scenario: QLIE 长时/存档无 native session panic [C124]
- 当 长时游玩或进入存档界面
- 则 无内存泄漏/访问冲突 panic 并完成存读

#### Scenario: WillPlus 指针驱动菜单复核 [C125]
- 当 以指针点击驱动 WillPlus 标题/菜单
- 则 真实可玩证据成立，harness 口径一致

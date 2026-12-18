# delivery-evidence：01-delivery-evidence-gate

#### Scenario: SRPG 标题必须命中引擎推导的场景背景素材 [C1]
- 当 对 srpgstudio title 帧做素材判定
- 则 近黑文字帧判 failed，命中 titleback 素材的帧判 passed

#### Scenario: 近黑/纯文字/重复帧不得通过视觉面 [C2]
- 当 帧近黑或需变化步帧内容未变
- 则 判 failed/blocked，不记 passed

#### Scenario: runtime-evidence 必须绑定官方 harness 的帧证据 [C3]
- 当 校验 runtime-evidence 行与门禁放行
- 则 缺失/未绑定 sha/失败帧证据阻断；正确绑定通过

#### Scenario: 无帧证据的手写 runtime-evidence 行不得通过 [C4]
- 当 模拟旧 M1 srpgstudio 手写 pass 行
- 则 门禁返回 missing/failed blocker

#### Scenario: 资源清单不能多不能少（图片/音频/视频/字体） [C7]
- 当 校验引擎推导期望资源集合与实机观测/登记资源集合
- 则 缺项或多余项均返回具名 blocker；完整一致才通过

#### Scenario: 允许格式/素材替换但不得异常 [C8]
- 当 资源使用 format 或 asset 替换
- 则 已登记且解码/画面/音频/字形校验通过则放行并记替换；未登记替换或异常替换阻断

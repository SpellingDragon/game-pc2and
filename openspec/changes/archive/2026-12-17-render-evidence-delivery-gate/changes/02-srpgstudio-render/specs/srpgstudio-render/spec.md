# srpgstudio-render：02-srpgstudio-render

#### Scenario: SRPG 标题场景背景与菜单光标窗口解析为真实图片 [C5]
- 当 零售/SRPG 数据下调用 getSceneBackgroundImage(0) 与 queryUI/getUIImage
- 则 返回真实尺寸 Picture 并 commit 出 Visual::Sprite，不出现 160×160 占位框

#### Scenario: 空帧不残留旧视觉且缓存拉伸可铺满标题背景 [C6]
- 当 一帧无绘制操作或 ScrollBackground cache drawStretchParts
- 则 旧视觉被移除；背景图片按目标尺寸拉伸提交

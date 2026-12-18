# Proposal: 02-srpgstudio-render

## Why

W2 SRPG Studio 真实图片渲染修复与重建验收：在集成树 /private/tmp/wt-audio 修复 crysirror-srpgstudio：解析 selector 0/1 与场景表背景真实图片资源，替换 graphics_picture 占位窗口框为真实上传 Sprite，修复空帧残留与缓存拉伸，使标题背景/选择光标/窗口真实渲染；重建 APK 并用加固 harness 重跑五平面验收。

## What Changes

- `02.1`：解析 SRPG 图片提供者：data.dts group 15..29、runtime.rts PoolSet C slots、场景表 titleback/gameoverback/endingback→PoolSet A slot 11，带真实解码尺寸与零售 gated 测试
- `02.2`：真实图片绘制与渲染状态修复：Op::Picture 上传缓存、draw/drawStretch/drawParts/drawStretchParts、cache stretch 背景铺满、setAlpha、空帧清屏；新增合成+零售测试
- `02.3`：重建 SRPG APK 并用加固 harness 在 CrySirror_API36 实机重跑五平面验收：标题背景/菜单光标/对白窗/配置/回标题/新游戏游玩跨场景，产出绑定最终 SHA 的 delivery-steps.tsv 与 delivery-frames-srpgstudio.tsv，修复发现的黑屏/循环/残留问题

## 边界与依赖

- 依赖：无
- 被依赖方：无
- 接口面：crates/crysirror-srpgstudio/src/{draw.rs,project.rs,adapter.rs,script_js.rs} 的 Picture 解析与绘制；HostServices::upload_encoded_image/upload_cell；delivery-frames-srpgstudio.tsv
- 禁止：禁止改动共享 crate（需另走 ADR）；禁止用占位框/160×160 冒充图片；禁止复制零售游戏数据进仓

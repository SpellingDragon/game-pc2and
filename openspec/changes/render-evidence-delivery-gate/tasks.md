<!-- 只编排：本文件仅列域与收尾项；启动门：逻辑执行计划签字且首日红在档；波次=汇报分组，解锁=依赖入 main -->

```mermaid
graph TD
  W0["W0: 逻辑计划签字与首日红"] --> W1["W1: 01-delivery-evidence-gate#01.1, 02-srpgstudio-render#02.1"]
  W1 --> W2["W2: 01-delivery-evidence-gate#01.2, 01-delivery-evidence-gate#01.3, 01-delivery-evidence-gate#01.4, 02-srpgstudio-render#02.2"]
  W2 --> W3["W3: 02-srpgstudio-render#02.3, 03-engine-regression#03.1"]
  W3 --> W4["W4: 03-engine-regression#03.2"]
  W4 --> WF["F1-F4 收尾门禁"]
```

- [ ] 01 域 changes/01-delivery-evidence-gate/：新增引擎逻辑推导期望素材与帧素材匹配工具；官方 harness 写 delivery-frames-<engine>.tsv 并在近黑/缺素材/重复帧判红；runtime-evidence 门禁绑定帧证据并拒绝自报通过；更新 README/CHANGELOG。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/render-evidence-delivery-gate
- [ ] 02 域 changes/02-srpgstudio-render/：在集成树 /private/tmp/wt-audio 修复 crysirror-srpgstudio：解析 selector 0/1 与场景表背景真实图片资源，替换 graphics_picture 占位窗口框为真实上传 Sprite，修复空帧残留与缓存拉伸，使标题背景/选择光标/窗口真实渲染；重建 APK 并用加固 harness 重跑五平面验收。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/render-evidence-delivery-gate
- [ ] 03 域 changes/03-engine-regression/：按加固后的素材级帧证据门禁回归其他引擎（Aoi/Pasture/Artemis/Bishop/WillPlus/KiriKiri）：统一套件测试、门禁测试、设备 harness 证据绑定最终产物 SHA；更新交付文档与 CHANGELOG。 —— 验证：bash scripts/validate.sh leaf status openspec/changes/render-evidence-delivery-gate
- [ ] F1 基线外零改动：写面仅允许 openspec, skills, tests, docs —— 验证：test -z "$(git diff --name-only HEAD -- . ':!openspec' ':!skills' ':!tests' ':!docs')"
- [ ] F2 全量门禁：结构审查与见证校验全绿 —— 验证：bash scripts/validate.sh review openspec/changes/render-evidence-delivery-gate && bash scripts/validate.sh witness openspec/changes/render-evidence-delivery-gate
- [ ] F3 DoD 逐条：直译锚转绿、承诺表与独立验证放行 —— 验证：bash scripts/validate.sh claims openspec/changes/render-evidence-delivery-gate f && bash scripts/validate.sh verify openspec/changes/render-evidence-delivery-gate f
- [ ] F4 归档待裁：生成完成导览并停于法定停点待用户明示 —— 验证：bash scripts/validate.sh review openspec/changes/render-evidence-delivery-gate

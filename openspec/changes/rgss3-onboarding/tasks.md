<!-- 只编排：一级任务不产实现，实现全部在 changes/ 域内；进度=一级 checkbox 人工更新 -->
<!-- 启动门：W0 启动门 = spike 证据归档并经 Ω 复验；W1 启动门 = 01 接口面冻结；W2 启动门 = W1 麻雀通过（预置包直入标题）；W3 启动门 = W2 可安装 APK 实装；W4 启动门 = W3 翻译闭环；均由 Ω 在派发单显式声明 -->
<!-- 波次=汇报分组；解锁=依赖入 main（⊘整波等待）；同波触碰集 T 行级零相交全并发；跨仓域在各自仓提交 -->

# Tasks: rgss3-onboarding

```mermaid
graph TD
  W0["W0 01 fork 与补丁整理（桌面逻辑基线冒烟）∥ 03 探测骨架"]
  W1["W1 麻雀：预置包直入标题"]
  W2["W2 02 完整（触摸/音频/存档/字体）∥ 03 打包集成（可装 APK）"]
  W3["W3 04 翻译（标准表抽取/回写 + 字体替换）"]
  W4["W4 05 真机全量验收（映射/音频/翻译/存档）+ 文档 + GPL"]
  W5["W5 收尾 F1-F4"]
  W0 --> W1 --> W2 --> W3 --> W4 --> W5
```

- [x] W0 01 fork 与补丁整理（前置：spike 证据归档；域：changes/01-engine-fork/）
- [x] W0 03 探测骨架（前置：无；域：changes/03-pack-integration/）
- [x] W1 02 麻雀垂直切片（前置：01 接口面冻结；域：changes/02-android-app/）
- [x] W2 02 完整应用（前置：W1 通过；域：changes/02-android-app/）
- [x] W2 03 打包集成（前置：02 产物布局；域：changes/03-pack-integration/）
- [x] W3 04 翻译闭环（前置：03 APK 管线入 main；域：changes/04-localization/）
- [x] W4 05 真机全量验收（前置：02/03/04 入 main；域：changes/05-device-acceptance/）——凭据：acceptance/validation-2026-12-08-w7.md（W7 三面验收）+ runtime-evidence-2026-12-08-w7.json（artifact==installed `54553ec0…`）
- [x] F1 契约 diff=∅（specs 与实现一致，⊘ 漂移）——凭据：`openspec validate rgss3-onboarding` = valid（2026-12-08）
- [x] F2 全量门禁 exit 0（check-openspec + 双仓测试）——凭据：`openspec validate` valid；`python3 -m unittest discover -s tests` 478 项 OK（22 具名 skip）；fork 仓 W7 构建 BUILD SUCCESSFUL
- [x] F3 DoD 逐条凭据（真机证据绑定当前构建 sha）——凭据：validation-2026-12-08-w7.md + runtime-evidence-2026-12-08-w7.json（source/artifact/installed 三层 SHA）
- [x] F4 archive 与导览（run-id 逐字符核对）——凭据：归档 `archive/2026-12-08-rgss3-onboarding/`（本提交）

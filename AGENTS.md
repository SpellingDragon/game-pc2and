# game-pc2and 开发规则（agent）

动手前先读 `openspec/specs/` 中对应能力 spec、`skills/pc2android/SKILL.md`
与 `skills/pc2android/README.md`。

- `skills/pc2android/README.md` 是 SKILL 脚本的质量契约，记录数据保真、
  失败日志、验收证据、发布与交付门槛；改动脚本行为时逐条对照。
- 只有通过互动路径验收的构建才可交付：验收路径覆盖控制面、菜单与模态浮层
  闭环面、渲染视觉面与翻译面，游玩跨过一个场景即视为通过（范围以
  `skills/pc2android/README.md`「验收与证据」为准）；任何重建导致 APK
  SHA-256 变化均须对最终产物重跑完整验收，不得复用旧包部分结果；临时兜底、
  仅加诊断、仅冒烟验证的构建只作内部验证件，不进入交付目录、不对外发布。
- 证据必须可复跑并绑定构建 sha 与日期；缺 baseline/fixture 显式 fail 或
  具名 skip，不得假绿。
- 契约变更同步更新对应 spec 与 `skills/pc2android/README.md`。
- 翻译与术语链必须尊重模型输出：默认本地模型保持 `Hy-MT3-1.8B-Q4_K_M.gguf`，严禁在翻译或术语自举代码中加入硬编码词表、称谓映射、停用词表、语义/语气正则或后置强制改写；术语仅通过提示词软引导，护栏只保留格式/占位符/换行、`think_leak` 模型自评泄露及 `zh-Hans` 假名残留/提示语泄露校验。
- 不把游戏数据、金标、模型权重或生成的工作目录提交进仓库。

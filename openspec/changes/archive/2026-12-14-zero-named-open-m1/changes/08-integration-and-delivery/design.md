# Design: 08-integration-and-delivery

## 资源与串行调度策略

1. **存储复用（当前全盘仅余 ~58GB）**：
   - 统一复用单一 CrySirror 集成工作树 `CRYSIRROR_SOURCE` 与其已热编译的 `target/`，按引擎顺序串行跑 `cargo test --release -p crysirror-<engine>` 与 `pc2android` APK 打包；
   - 每台 APK 验收完成后立刻清理本次临时解压/中间构建工作目录，只保留最小证据（`delivery-steps.tsv`、`audio-evidence.tsv`、`runtime-evidence.tsv`、关键截图），防止爆盘。
2. **逐台解锁五平面真机重验（`08.1`–`08.6`）**：
   - 单台引擎对应域叶全部过门且 `01.3` 完成后即刻解锁该台叶；
   - 顺序执行：① 核验共享层 diff 合规（无未报批共享层改动）→ ② Ω 串行跑该引擎 `--release` 全套测试 → ③ 按引擎打包新 APK 并记录 `source`/`artifact` SHA-256 → ④ 单模拟器安装并运行 `PC2A_PAD_INPUT=1` 五平面验收（控制 + 菜单/模态/存读 + 翻译 + 核心玩法 + **音频实机非静音**）→ ⑤ `validate.sh runtime-evidence` exit 0 且引擎侧 `gap == 0` → ⑥ 放行该达标 APK 入 `~/Downloads` 并同步推送该引擎独立 PR 分支。
3. **统一文档与 M2 清册收口（`08.7`）**：
   - 严格等 `08.1`–`08.6` 全部达标后执行；
   - 更新 `skills/pc2android/CHANGELOG.md`（追加 `v2.8.1` 勘误与本 M1 正式达标条目，含四要素：内容/影响范围/触发条件/自查方法）；
   - 核对 `skills/pc2android/README.md` 最终口径一致；
   - 汇总六域 `design.md` 中的 M2 结转清册为可操作启动清单，衔接下档 M2 变更。

## M2 结转清册

- 本域无代码债结转；`08.7` 输出的六台 M2 结转总表直接作为 M2 新档 S1 输入。

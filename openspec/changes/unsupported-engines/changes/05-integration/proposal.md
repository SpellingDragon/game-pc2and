# Proposal: 05-integration（两引擎接入 pc2and，fork 集成，端到端症状锚）

## 边界与依赖

- 依赖：02/03 两个 CrySirror crate 的探测判据（各域探针确认的领域事实）与 fork 分支（接口常数见一级 design D2；开发可并行，集成需其合并）。
- 被依赖方：无（终端域）。
- 接口面：`skills/pc2android/scripts/pc2android.py`（`crysirror_signature` 增各条签名）、`skills/pc2android/{SKILL.md, CHANGELOG.md}`、`README.md`、`README.zh-CN.md`、`.github/workflows/ci.yml`、`tests/test_engine_onboarding.py`；CrySirror fork 的 `main` 集成分支（合入各份适配器分支，消解 `launch` 相邻行冲突）。
- 禁止事项：不改 02/03/06/07/08 域的内部实现（缺陷回报 Ω，由 Ω 越域修并附回归用例）；不改共享 crate；各份 CrySirror PR 互不引用；不改用户在途的 krkr/willplus 本地化 WIP。

## 目标

1. `detect_engine` 对各游戏（黑教室、巢作龙、新说魔法少女、七人 The Motion、cabi）目录返回 `crysirror`，而非 `unknown`（S1/S3）。
2. `pc2android.py --engine auto` 对各游戏（黑教室、巢作龙、新说魔法少女、七人 The Motion、cabi）产出可安装 APK（S3）。
3. fork `main` 集成分支合入各份适配器，全工作区 `cargo check --release` 通过（S3/S7）。
4. 各份独立 PR 发向上游 `xmoezzz/CrySirror`，base `upstream/main`，互不引用（S6）。
5. 各游戏（黑教室、巢作龙、新说魔法少女、七人 The Motion、cabi）的 APK 在 Android 模拟器启动到标题画面，`runtime-evidence.tsv` 绑定构建产物 SHA-256（S4：症状锚「APK 真机启动到标题」）。
6. 文档与 CHANGELOG 1.9.0 如实陈述：实现、编译、行为验证三者分开（S5/S7）。

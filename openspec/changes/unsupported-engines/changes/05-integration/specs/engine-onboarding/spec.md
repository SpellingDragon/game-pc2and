# engine-onboarding Specification

## ADDED Requirements

### Requirement: 引擎识别 [C29]

`detect_engine` MUST 对各样本游戏目录（及对应的最小合成夹具）返回 `crysirror`，MUST NOT 返回 `unknown`；识别判据 MUST 是各域探针确认的领域事实（引擎特征文件），MUST NOT 依赖可执行文件名或目录名。不具备任何引擎特征的目录 MUST 仍返回 `unknown`。

#### Scenario: 各引擎夹具被识别

- Given 五个合成目录树，分别含 `bsxx.ini`+`data/*.bsa`、`AGS.dll`+`*.vfs`
- When 对每个目录调用 `detect_engine`
- Then 返回值均为 `crysirror`

#### Scenario: 无特征目录仍为 unknown [C30]

- Given 一个只含 `readme.txt` 的目录
- When 调用 `detect_engine`
- Then 返回 `unknown`

### Requirement: fork 集成 [C31]

fork `main` MUST 合入各份适配器分支并保留全部各份注册行；全工作区 `cargo check --release` MUST 通过。各份上游 PR MUST 以 `upstream/main` 为 base 且互不引用。

#### Scenario: 注册与探测在场

- Given 各份分支已合入 fork `main`
- When grep `crates/crysirror-launch/src/core.rs`
- Then 各份 `adapter::register` 调用各出现一次

#### Scenario: 共享 crate 零改动

- Given 各份 PR 的任一分支
- When 执行 `git diff upstream/main..HEAD -- crates/crysirror-core/ crates/crysirror-runtime/ crates/crysirror-text/`
- Then 输出为空

### Requirement: 端到端症状锚与真机证据

各游戏（黑教室、巢作龙、新说魔法少女、七人 The Motion、cabi）各 MUST 有一条具名用例（`test_bishop_apk_reaches_title` [C32]、`test_aoi_apk_reaches_title` [C33]、`test_srpgstudio_apk_reaches_title` [C34]、`test_artemis_apk_reaches_title` [C35]、`test_prison_apk_reaches_title` [C36]），三态门控：无 `PC2A_DEVICE_TEST` → Skip；有门缺设备 → Fatal；门开 → 真实构建、安装、启动、截图确认标题。`runtime-evidence.tsv` MUST 登记 source/artifact/installed 三类 SHA-256 且 `artifact == installed`。

#### Scenario: 有门缺设备是 Fatal 而非 Skip [C37]

- Given `PC2A_DEVICE_TEST=1` 且 `adb devices` 无设备
- When 运行症状锚用例
- Then 用例 Fatal 并输出设备清单为空的原因

#### Scenario: 构建产物与安装产物哈希不一致 [C38]

- Given `runtime-evidence.tsv` 中 artifact 与 installed 的 SHA-256 不同
- When 执行 `validate.sh runtime-evidence`
- Then exit 非 0，证据作废需重建重装

### Requirement: 交付按互动路径验收（owner 2026-12-06）
引擎「接入完成」MUST 以该游戏通过交付流程的互动路径验收为准（见 `skills/pc2android/README.md`）：标题 → 进入 → 存/读 → 快存/快读 → 回溯/自动/跳过/设置/回标题等按实际菜单逐项操作并截图；证据 MUST 绑定构建 sha 与日期；未过项 MUST 显式记录。未通过互动路径验收的构建 SHALL 仅作内部验证件，⊘ 进入交付目录或对外发布。

#### Scenario: 冒烟绿不构成交付
- Given 某引擎仅通过构建/安装/启动冒烟锚
- When 判定「接入完成」
- Then 结果为未完成，须继续互动路径验收与修复

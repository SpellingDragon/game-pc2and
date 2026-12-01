# Capability Spec: localization-core

### Requirement: 报告 schema 完整 [C1]

每个引擎入口返回的报告必须含 D6 冻结键集且 `original_unchanged` 为 True；`localization_core.validate_report` 缺键即抛错。

#### Scenario: 缺键报告被拒绝

- Given 某引擎入口返回缺 `encoding` 键的报告
- When 调用 validate_report
- Then 抛出 KeyError 且消息含缺失键名

### Requirement: dispatch 生产接线 [C2]

`pc2android.py` 暂存路径经 `localization_dispatch.localize_game` 调用适配器；engine 白名单外取值抛 ValueError。

#### Scenario: 未知引擎被拒绝

- Given engine="nsct"
- When 调用 localize_game
- Then 抛 ValueError 且不产生任何文件写入

### Requirement: 症状直译锚四引擎端到端 [C3]

`tests/test_localization_symptom.py::test_all_engines_roundtrip` 覆盖 fixture→提取→注入→覆盖包→回读一致→未命中保真→原始字节不变；红→绿双证据入档（R33）。

#### Scenario: 首日红与回滚即红

- Given 适配器未实现
- When 运行症状直译锚
- Then 测试红且红日志归档；实现完成后绿；回滚本变更该测试必红

### Requirement: 交叉读探针通过 [C4]

每引擎覆盖包必须被 CrySirror 对应引擎 reader 解析（`run_crossread.sh <engine> <path>` exit 0）；写读两侧独立来源交叉验证。

#### Scenario: 损坏覆盖包被探针拒绝

- Given 一个字节翻转的覆盖包
- When 运行交叉读探针
- Then 探针 exit 非 0 且报告解析错误位置

### Requirement: 零钩子不变量 [C5]

引擎侧零翻译钩子、无运行时翻译 JSON；译文载体只有覆盖包/覆盖散文件。

#### Scenario: 运行时翻译层被拒绝

- Given 实现中出现运行时翻译 JSON 加载路径
- When claims 的 forbid 机判扫描生产源码
- Then 判失败（forbid 标记 `runtime_translation` 不得在场）

# Capability Spec: qlie-submission

### Requirement: 补丁回灌完备 [C24]

四补丁函数在干净上游树全部应用成功；应用顺序固定；marker 齐全。

#### Scenario: 干净树全应用

- Given 上游 main 干净检出
- When ensure_crysirror_source 执行
- Then 四 marker 全部在位且构建成功

### Requirement: 幂等与冲突 [C25]

重复应用不重入；目标串不匹配必须具名冲突失败（不静默改写）。

#### Scenario: 二次应用跳过

- Given 已应用树
- When 再次执行
- Then 无二次插入且 exit 0

#### Scenario: 上游漂移报冲突

- Given 目标串被上游改动
- When 应用补丁
- Then RuntimeError 含函数名与文件

### Requirement: PR 范围与证据 [C26]

PR diff 仅含引擎修复（check_pr_scope.sh 机判）；描述含验收证据索引；openspec/ 与 /tmp 不入 PR。

#### Scenario: 范围外文件阻止提交

- Given diff 含 openspec/
- When check_pr_scope.sh
- Then exit 非 0 并列出越界路径

### Requirement: 提交面精确白名单 [C34]

check_pr_scope.sh 必须按精确白名单（crysirror-qlie/**、scene/ui.rs 新增可选字段、scene/layer.rs 常量、必要文档）判定，白名单外任一文件即失败；`gh pr list` 空结果不得视为成功（锚：`test_check_pr_scope_nonempty`）。

#### Scenario: 他引擎 crate 越界即红

- Given diff 含另一引擎 crate 或 scene 白名单外文件
- When check_pr_scope.sh
- Then exit 非 0 且列出路径

#### Scenario: 空 PR 结果为失败

- Given gh pr list 返回空
- When 收尾校验
- Then 判失败而非放行

### Requirement: 回灌等价 [C35]

干净上游 + 全链（含终态同步 `patch_crysirror_qlie_final_sync`）必须与验收树的提交白名单文件
（`crates/crysirror-qlie/**`、`crates/crysirror-scene/src/ui.rs`、`layer.rs`）逐字节一致；
范围外前序工作（crysirror-audio、desktop/embedded）不参与等价；等价失败即反向修改载荷或树。

#### Scenario: 干净树全链等价

- Given 上游 main 干净检出（`CRYSIRROR_CLONE` 指向的验收检出）
- When 全链补丁按固定顺序应用
- Then 白名单文件逐字节等于验收树且二次应用零 diff

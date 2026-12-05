# Verification round-7: unsupported-engines（r6 处置确认）

verifier: 独立只读子代理（≠实施者 Ω，无历史上下文，未读其它轮次报告正文）
scope: 包络 r7 的不变量 a–f
inputs: envelope-r7.md（全文）；03 spec.md（按 Requirement 切块机核九块）；02 spec.md（git diff 片段行）；03 tasks.md（L4 叶行 03.2、L15 αᶜ）；03 design.md（L37 αᶜ）；一级 design.md（L7–L14 D1 节、全文检索 互不相交）；round-4.md（仅 L5 inputs 行）；round-6.md（仅 L48 observations 行与 Observations 节条目计数，未读正文）
not-given: 未获得 Ω 的自审结论与其它审者结论；未被告知预期 verdict
envelope: acceptance/verification/envelope-r7.md

commands:
- bash $V sub openspec/changes/unsupported-engines/changes/02-bishop-adapter → exit 0
- bash $V sub openspec/changes/unsupported-engines/changes/03-aoi-adapter → exit 0
- bash $V review openspec/changes/unsupported-engines → exit 0
- 只读 Python：03 spec 按 ### Requirement: 切块 → 9 块，9 块含锚 → 0 块缺锚（exit 0）
- 只读 Python：03.2 叶行 --exact 名单 4 名 vs 逐名 ok 循环 4 名 → 集合全等（exit 0）
- 只读 Python：两域 spec 中 test -z "$(git diff 出现 3 处，紧邻 upstream guard 3 处（exit 0）
- grep -c "互不相交" design.md → 0（grep exit 1 = 零命中）
- grep "^inputs:" round-4.md 管道 grep -c [尖括号] → 0；grep -c "^observations:" round-6.md → 1（exit 0）

## Invariant checks
### a PASS — 03 spec 共 154 行、9 个 Requirement 块，逐块机核：L5 块锚@19；L21 块锚@23；L37 块锚@39,57；L59 块锚@61；L75 块锚@77；L103 块锚@105；L119 块锚@121；L129 块锚@131,137 且含「不可测裁决」@131；L139 块锚@141,147,153。缺锚块 0 个。与包络 changed 所列 L21/L75/L119 三块加锚、L131 追加锚、L153 Scenario 加锚逐一对上。
### b PASS — 03 tasks.md L4（03.2 叶行，1505 字符）中新锚出现 3 次：1 次为声明、1 次在 `--exact` 名单首位、1 次在 `grep -qE '^test … ok'` 逐名核对循环。`--exact` 名单 4 名与循环 4 名集合全等（box8_script_decrypts_to_aoiev8_header、corrupt_box_index_rejected、mount_archives_lists_all_vfs_entries、truncated_vfs_entry_reports_names）。
### c PASS — 03 tasks.md L15 与 03 design.md L37 的 αᶜ 行逐字相同（sha1 前 10 位均 9c80482914，各 1148 字符）。该行含：`vfs_archives=19`、`vfs_entries=10599`、`box_scripts=352` 各 1 次；`touch /tmp/p2a-aoi-ro.stamp` 先于 census 运行、其后 `test -z "$(find … -type f -newer /tmp/p2a-aoi-ro.stamp)"`（顺序 touch → census → find 为真）；`rev-parse --verify -q upstream/main && test -z "$(git -C … diff --name-only upstream/main..HEAD …)` 紧邻成对。
### d PASS — `test -z "$(git diff` 在两域 spec 共 3 处：03 spec L105、03 spec L116、02 spec L105；每处前文均紧邻 `rev-parse --verify -q upstream/main && `，无守卫处 0。（αᶜ 行的 git -C 形态亦带同一守卫，见 c。）
### e PASS — 一级 design.md L7 为 `## D1 路线裁决（两域路线与 PR 互不依赖）`；`互不相交` 在 design.md 全文 0 次（grep -c exit 1）。change 树内 design.md 仅此一处 D1 标题。
### f PASS — round-4.md L5 顶格 `inputs:` 行存在，尖括号 0 个；内容为所读文件与读取范围的列举，无 PASS/FAIL/blocker 判定语（行内「MUST 行」为对 spec 语句行的指称，非新约束）。round-6.md L48 顶格 `observations:` 行存在 1 处且非空；字段行为计数 6 条与指向原文章节、台账的指引，无判定语；机械计数 `## Observations` 节顶格条目为 6，与字段行计数一致。两处修补只做格式，未引入新判定。

frontier: 空

## Observations
- αᶜ 的只读证明 `find … -type f -newer /tmp/p2a-aoi-ro.stamp` 只能证明 stamp 之后无普通文件被写入或新建；文件删除、改名（mtime 不变）与新建目录不在其覆盖内。属证明强度边界，非 blocker：census 为只读清点示例，且该形态即包络不变量 c 所定。信息边界：未读 r6 正文，不知此边界是否已在 r6 讨论并接受。

observations: 1 条（只读证明的覆盖边界，非 blocker；r6 六条观察的处置落点已由 a–f 逐一确认）
audit-envelope: changed=见 envelope-r7.md; invariants=a b c d e f; exclusions=r6 已确认的 A–F 与实现代码与用户 WIP; probe-budget=每条 ≤2; stop=任一不成立即 blocker
convergence: envelope-covered=yes; prior-root-causes=closed（以 a–f 全 PASS 为据；r6 观察正文与 A–F 内容受禁未读，仅以包络 changed 清单与 validate 三命令 exit 0 为间接佐证）; frontier=empty; observations=listed
verdict: 放行

# ORCHESTRATION: m2-zero-unadjudicated-open

## 一、结论

v2.8.2 宣称零具名 Open，但六台引擎清册约六百项长尾 Open/SATD 实际按 M2 分层豁免挂起、门禁照样放行，且 Open/Unsupported/宿主替代/不可达口径混用。M2 按五类终态逐行裁定落账（能由格式转换解决的资源类由 pc2android 预处理替代），把交付门禁切为实质零 Open 单层规则，共享层走预批 ADR 公共 PR。2026-12-15 人类扩域裁决：凡 M1 未达成正确可玩闭环的引擎（Bishop 黑屏与缺口、SRPG 纸面通过、Artemis 夜间异常与双推进、QLIE 长时/存档 native session panic）均在 M2 一并修复，WillPlus 复核输入口径。；全流程经签字快照锁与无状态喂食器驱动：W1(01-docs-and-inventory#01.1, 03-shared-layer#03.1, 04-zero-open-gate#04.1, 05-playable-loop-remediation#05.1, 05-playable-loop-remediation#05.2, 05-playable-loop-remediation#05.3, 05-playable-loop-remediation#05.4, 05-playable-loop-remediation#05.5, 05-playable-loop-remediation#05.6, 05-playable-loop-remediation#05.7, 05-playable-loop-remediation#05.8)；W2(01-docs-and-inventory#01.2, 01-docs-and-inventory#01.3, 01-docs-and-inventory#01.4, 02-long-tail#02.1, 02-long-tail#02.2, 02-long-tail#02.4, 02-long-tail#02.5)；W3(02-long-tail#02.3, 03-shared-layer#03.2)；W4(04-zero-open-gate#04.2)；W5(04-zero-open-gate#04.3)；W6(04-zero-open-gate#04.4)；W7(04-zero-open-gate#04.5)；W8(04-zero-open-gate#04.6)。

## 二、编排四问

- **次序**：W1(01-docs-and-inventory#01.1, 03-shared-layer#03.1, 04-zero-open-gate#04.1, 05-playable-loop-remediation#05.1, 05-playable-loop-remediation#05.2, 05-playable-loop-remediation#05.3, 05-playable-loop-remediation#05.4, 05-playable-loop-remediation#05.5, 05-playable-loop-remediation#05.6, 05-playable-loop-remediation#05.7, 05-playable-loop-remediation#05.8)；W2(01-docs-and-inventory#01.2, 01-docs-and-inventory#01.3, 01-docs-and-inventory#01.4, 02-long-tail#02.1, 02-long-tail#02.2, 02-long-tail#02.4, 02-long-tail#02.5)；W3(02-long-tail#02.3, 03-shared-layer#03.2)；W4(04-zero-open-gate#04.2)；W5(04-zero-open-gate#04.3)；W6(04-zero-open-gate#04.4)；W7(04-zero-open-gate#04.5)；W8(04-zero-open-gate#04.6)，按前置满足与 `touches` 连通分量合单并发派发。
- **授权**：每单严格限制于叶 `touches` 白名单，禁止触犯 `forbidden_edges`。
- **凭据**：一律经 `osmp done` / `leaf done` 凭运行器事件写入 `acceptance/ledger.tsv`。
- **释放**：任一工单落账后运行 `osmp step` 纯函数重算就绪集当场续派。

## 三、明细

详见 [design.md](design.md)（D1–D5）与 `LOGICAL_PLAN.html` 四视图。

## 四、台账

- 编译初始化：从唯一计划真源 `m2-zero-unadjudicated-open` 单向生成物理 OpenSpec 产物。
- F 阶段契约红日志来源（C101–C125）：均为对应 `acceptance/mutations/Cxxx.patch` 应用后的变异击杀捕获输出（`acceptance/red-logs/Cxxx.log`），`validate.sh claims … f` 实测 154 PASS / 0 FAIL（exit=0）；首日症状锚红日志 `acceptance/red/m2-open-census-day1.log` 为规划期实现前捕获。

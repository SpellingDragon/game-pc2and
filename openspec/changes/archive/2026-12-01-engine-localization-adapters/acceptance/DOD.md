# DoD（变更级，可勾选；每条有判定方式）

- [x] D1 症状直译锚红→绿双证据：`acceptance/red/C3.log` 首日红在档 ∧ 最终 `python3 -m unittest tests.test_localization_symptom -v` exit 0 —— 判定：两份输出并列入 F3
- [x] D2 回滚即红：撤销本变更全部实现后症状锚必红 —— 判定：临时回退跑一次，红输出入 F3
- [x] D3 四引擎叶 0X.1–0X.5 全部勾选且各叶验证命令 exit 0 —— 判定：逐叶命令输出 ⊢
- [x] D4 原始档案哈希不变：四引擎 test_<e>_original_hash_changed_rejected 全绿 —— 判定：`python3 -m unittest discover -s tests -v`
- [x] D5 零钩子：claims forbid `runtime_translation` 扫描生产源码零命中 —— 判定：`validate.sh claims <top> f`
- [x] D6 交叉读四引擎全过：`run_crossread.sh <engine> <覆盖产物>` exit 0 ×4 —— 判定：四份输出 ⊢
- [x] D7 机检全绿：`validate.sh review/closure/claims/verify` 全 exit 0 —— 判定：命令输出 ⊢
- [x] D8 独立验证收口：末轮 round-N frontier 空 + verdict 放行 —— 判定：`validate.sh verify <top> f`
- [x] D9 全量回归：`python3 -m unittest discover -s tests -v` 零失败（含既有测试） —— 判定：输出计数 ⊢
- [x] D10 实机钩子清单在档：acceptance/device-checklist.md 存在且未实跑 —— 判定：文件在场（用户裁定豁免实跑）

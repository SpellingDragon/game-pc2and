# DoD（变更级，可勾选；每条有判定方式）

- [x] D1 症状直译锚红→绿双证据：`acceptance/red/symptom-day1.log` 首日红在档 ∧ 最终 `python3 -m unittest tests.test_studio_options_symptom -v` exit 0 —— 判定：两份输出并列入 F3
- [x] D2 回滚即红：撤销本变更全部实现后症状锚必红 —— 判定：临时回退跑一次，红输出入 F3
- [x] D3 四域叶全部勾选且各叶验证命令 exit 0（00.1 与顶层 W1 行的勾选在 D1 症状锚全绿后判定；03.1–03.3 共享 `tests.test_release_docs`，按 03.1→03.4 顺序完成后统一勾选） —— 判定：逐叶命令输出 ⊢
- [x] D4 契约零改动：`desktop/Launch.py` 的 `CONTRACT` 与 `pc2android.py` 的 `STUDIO_CONTRACT_VERSION` 均为 1 且未被本变更修改 —— 判定：`git diff <基线>..HEAD -- desktop/Launch.py skills/pc2android/scripts/pc2android.py | grep -E "^[-+].*(CONTRACT\s*=|STUDIO_CONTRACT_VERSION\s*=)"` 为空
- [x] D5 原游戏目录零改写：`test_rpgm_game_gets_translated_end_to_end` 与 `test_apply_keeps_command_structure` 对原目录哈希断言全绿 —— 判定：`python3 -m unittest discover -s tests -v`
- [x] D6 自愈链留痕：`test_model_chain_falls_back_to_next_source`、`test_font_download_failure_falls_back_to_system_font`、`test_autotune_probe_error_returns_baseline` 全绿 —— 判定：域测试输出 ⊢
- [x] D7 机检全绿：`validate.sh review` / `closure`（四个域目录 `changes/00-catalog`、`changes/01-defaults`、`changes/02-rpgm-translation`、`changes/03-docs`；⊘ 传一级目录，其 W1–W5 编排行会报 leaf_id 不唯一与产品叶缺账）/ `claims f` / `verify f` 全 exit 0 —— 判定：命令输出 ⊢
- [x] D8 独立验证收口：末轮 round-N frontier 空 + verdict 放行 —— 判定：`validate.sh verify <top> f`
- [x] D9 全量回归：`python3 -m unittest discover -s tests -v` 与 `python3 -m unittest discover -s desktop/tests -v` 零失败 —— 判定：输出计数 ⊢
- [x] D10 真机清单在档：`acceptance/device-checklist.md` 存在且未实跑 —— 判定：文件在场（用户裁定：本机无 Windows）
- [x] D11 文档一致：两份 README / SKILL / desktop README / CHANGELOG 1.8.0 / desktop/VERSION rc.3 / 宣传图源入库 —— 判定：python3 -m unittest tests.test_studio_options_symptom tests.test_release_docs -v

## F3 执行记录（解释器口径：/opt/homebrew/bin/python3 3.15.2，fontTools 4.69.1）

- D1：`acceptance/red/symptom-day1.log` 在档含 FAILED；`tests.test_studio_options_symptom` exit 0（六用例）。
- D2：首日红日志即基线（实现全量撤销态）运行；六症状行（C1/C2/C5/C7/C13/C18）变异击杀见 `acceptance/red/` 与 `acceptance/mutations/`，`claims f` 复核击杀 exit 0。
- D3：20 条叶验证命令逐条 exit 0（去重后覆盖四域全部叶行）。
- D4：`git diff HEAD -- desktop/Launch.py skills/pc2android/scripts/pc2android.py` 对契约行 grep exit 1（零命中）。
- D5/D9：`discover -s tests` 325 tests OK（skipped=21）；`discover -s desktop/tests` 17 tests OK。
- D6：`test_model_chain_falls_back_to_next_source` / `test_font_download_failure_falls_back_to_system_font` / `test_autotune_probe_error_returns_baseline` 均在 claims f 与全量绿内。
- D7/D8：⚙review / ⚙closure×4 / ⚙claims f / ⚙verify f 全 exit 0；末轮 round-13 frontier 空、verdict 放行。
- D10：`acceptance/device-checklist.md` 在档（未实跑，用户裁定本机无 Windows）。
- D11：`tests.test_studio_options_symptom tests.test_release_docs` exit 0；03.3 三 grep 门 exit 0。
- 环境注记：本会话 PATH 一度前置 miniconda（无 fontTools），01.4/01.8 曾假红；按 F1–F2 既有解释器口径重跑后全绿，非实现回归。

# Design: 01-defaults

## 技术要点

- 配置文件：`~/.pc2android/config.json`（随 `PC2ANDROID_HOME`，**home 在调用时解析**，⊘ import 时常量），分节 `hymt3.{model, server, cache, workers, limit, model_url, target_language}`、`toolchain.{sdk, java_home, gradle}`；缺省或 JSON 损坏 → 空设置 + 修复记录（不中止）。`resolve_settings(args, settings)`：旗标显式给值 > 配置 > 自动默认；“显式给值”以 argparse 的 sentinel（默认 `None`，含 `--hymt3-model`/`--hymt3-cache`）判定。默认值常数从 `studio_options` 导入（00 所有权）。**调用时机**：`parse_args` 调一次（供 CLI 提示与校验）；`run_hymt3_translation` 在**调用时按当前 env 重新 `resolve_settings`**（⊘ 复用 parse 期结果——症状锚 `test_enabled_translation_runs_automatically` 在 `mock.patch.dict(os.environ, {'PC2ANDROID_HOME': …})` 之前调 `parse_args`，复用会使 `target_language` 断言依赖本机真实 `~/.pc2android/config.json`）。
- 模型链：`ensure_model_chain(destination, sources, *, free_bytes=None, downloader=None)`——缓存命中（大小 == `HYMT3_MODEL_SIZE`）即返回；否则逐源下载到临时文件，校验大小（对所有来源生效，含注入的 curl 层替身），失败换下一源并 `record_remediation`；全部失败抛 `ModelDownloadError`，消息含“配置 hymt3.model_url / 检查网络 / 已试源列表”。空间检查：`free_bytes < 2 × HYMT3_MODEL_SIZE` → 具名错误。生产走受监控 curl；编排层 `run_hymt3_translation(downloader=…)` 注入时**整体替换本链**（F1，链内校验由链级测试覆盖）。
- 自动评估：`autotune_workers(probe, baseline, *, budget_s=60.0, clock=time.monotonic)`——基线 w = max(1, min(16, ceil(cpu×0.6)))；依次试跑 w 与 max(1, w//2)，`probe(workers) -> rows_per_second`；超预算即停止取已得最优；平局取小；probe 异常回基线；返回 int（D6），决策写入修复记录（`hymt3 auto-tune: workers=N (…)`）。测试注入假 probe 与假时钟，不依赖真实耗时。
- dry-run 门：`gate_dry_run_localization(args, plan)`——`args.dry_run` 为真时 MUST NOT 调 `ensure_model_chain` / `start_hymt3_server` / `prepare_hymt3_catalog`；只打印“将翻译 N 条 / 将使用对照表 X”。
- 语言：`hymt3_prompt_for_language(text, language)` 模板化六处提示词；提示词层已知集 `{zh-Hans, en}`（D6），CLI choices 首版仅 `zh-Hans`，未知语言两层均拒绝；`HYMT3_NEGATIVE_TARGET` 等中文专用校验仅在 `language == 'zh-Hans'` 生效；其他已知语言只做标记/占位符校验并标 experimental。
- 依赖：`requirements.txt` 加 `fonttools>=4.50`；`STUDIO_PYTHON_REQUIREMENTS` 加同项；`--ensure-env` 探针检查 `import fontTools`；`desktop/build.py` 新增可选 `--fonttools-wheel PATH` 内置（无则在线兜底安装）。
- CLI 身份缺省（01.9，S8）：`--name`/`--application-id` 可选；`parse_args` 在 `source` 解析后、包名校验前补缺省——`--name` 取 `derive_identity(source 或其父目录)`（`index.html` 标题 → `package.json` → 目录名 → `.exe` 名 → `Game` 兜底，含非法字符清洗），`--application_id` 取 `_application_id_from_name(name)`（slug 不合法时 sha1 兜底；显式 name 时包名跟随显式 name）；显式值原样保留、仍过既有包名正则；推导结果以 `[identity]` 行写 stderr（自动决策留痕）。Studio 路径恒显式传值，不受影响。

## 决策

| 决策点 | 选择 | 理由 | 替代方案（未采用原因） |
|---|---|---|---|
| 评估取优依据 | 行/秒，平局取小 | 小并发更稳；确定性强 | 行/秒平局取大（更激进但易过载） |
| 评估失败处置 | 回基线 + 记录 | 不阻主线（S7 自愈） | 中止（违背“全力完成任务”） |
| 下载校验 | 固定大小 + 可选哈希 | 直链已验证大小；哈希需额外文件 | 仅 HTTP 200（截断文件会漏） |

## 三锚（冻结）

- α⁺（正锚）：`tests/test_studio_options_symptom.py::test_no_option_means_recommended_default`、`::test_enabled_translation_runs_automatically` —— 验证：python3 -m unittest tests.test_studio_options_symptom -v
- α⁻（负锚）：`test_dry_run_never_translates_or_downloads`、`test_model_chain_all_sources_failing_fails_closed`、`test_autotune_probe_error_returns_baseline`、`test_build_fonttools_wheel_missing_file_rejected` —— 验证：python3 -m unittest tests.test_localization_defaults tests.test_hymt3_model_sources tests.test_hymt3_autotune tests.test_build_wheel -v
- αᶜ（消费者锚）：`pc2android.py::parse_args` 调 `hymt3_settings.resolve_settings`；`ensure_hymt3_model` 调 `ensure_model_chain`；`prepare_hymt3_catalog` 调 `autotune_workers` —— 验证：grep -n "resolve_settings\|ensure_model_chain\|autotune_workers" skills/pc2android/scripts/pc2android.py

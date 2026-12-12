# Design: 00-glossary-language-agnostic

## 设计决策

1. **脚本正交性单点底座（`localization_table.py`）**：
   - 通过 `unicodedata.name` 将 Unicode 字符归类为通用书写系统标签（`CJK`/`KANA`/`HANGUL`/`LATIN`/`CYRILLIC`/`GREEK`/`THAI` 等），结合 `TARGET_ALLOWED_SCRIPTS` 与 `TARGET_PRIMARY_SCRIPTS` 提供源语言无关的 `has_foreign_script`、`foreign_script_segments`、`has_target_script` 与 `target_leaks_source_language`。
2. **纯本地双通道切分与四重零硬编码去噪（`glossary.py`）**：
   - 无空白连续脚本（`CONTINUOUS_SCRIPTS`）按 2..14 字符切分，空白分词脚本按 1..4 词元短语切分；大语料按均匀度与覆盖率自动抑制边缘功能字符/词元；
   - `_is_degenerate_repetition` 在候选准入入口剔除单字连复及高占比叠字拟声/叹词串；
   - `_is_boundary_locked_fragment` 在寄生扣减前剔除同书写系统单邻锁死（占比 `>= SAME_SCRIPT_LOCK_RATIO=0.90`）与边缘字符自延展（占比 `>= SELF_EXTEND_RATIO=0.50`）的截断残片；
   - `clean_with_model` 出口经 `_is_valid_cleaned_target` 校验译名不含非目标语脚本残留且在源词含非目标语脚本时具备目标语主书写系统（`TARGET_PRIMARY_SCRIPTS`），过滤罗马音音译污染；
   - `is_hint_term` 按通用 Unicode 形态与长度守卫判定，`CACHE_IDENTITY` 升级为 `[K1]`。

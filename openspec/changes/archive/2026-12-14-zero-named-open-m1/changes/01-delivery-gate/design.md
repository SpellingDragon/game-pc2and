# Design: 01-delivery-gate

## 核心设计

1. **未达标旧包可逆移出（`01.1`）**：
   - 将 `~/Downloads` 中当前 6 台未达标 CrySirror APK（`Dragon-CrySirror.apk`、`被隔离的人们-CrySirror.apk`、`新説魔法少女-CrySirror.apk`、`黒の教室-CrySirror.apk`、`七人の孕女-CrySirror.apk`、`九人-CrySirror.apk`）移至 `~/.pc2android/[K1]/`，同时落盘 `staged-manifest.tsv`（原路径、目标路径、字节数、SHA-256、移出日期、未达标原因引用）。
   - `skills/pc2android/CHANGELOG.md` 严格保持不动，等待 `08.7` 在六台全部过门后统一更新。
2. **零 M1 具名 Open 硬门禁（`01.2`）**：
   - 在 `skills/pc2android/scripts/pc2android.py`（或独立生产门禁模块 `skills/pc2android/scripts/delivery_gate.py`，由 `pc2android.py` 直接调用）与 `tests/test_zero_open_gate.py` 实现 `[K2]` 校验：
     - 机检六台引擎源码、`docs/native-api/<engine>.md`、`SATD.md` 与 `delivery-steps.tsv`，凡命中 M1 清零清单内的 `Status::Open`/`Route::Open`/`SubsetStatus::Pending`/`Partial`/引擎侧 `gap` 一律 fail 并列出具名锚点；
     - 校验 `~/Downloads` 不得残留未通过五平面门禁的 CrySirror APK。
3. **五平面真机 harness 升级（`01.3`）**：
   - 升级 `tests/test_delivery_path.py` 与 `skills/pc2android/README.md`：
     - 第五平面 **音频面（`audio-*`）**：真机/模拟器运行期间通过 logcat/CrySirror 音频提交轨迹或设备 `dumpsys media.audio_flinger` / 采样统计实证音频轨非静音且零音频 Open 错误；
     - 严格区分 `absent`（实证原游戏无此能力，如原游戏无快存）与引擎未实现 `gap`——M1 范围内任何引擎侧 `gap` 均使验收直接判红；
     - 补充 `willplus_steps()` 与 `test_willplus_delivery_path`，将六台全部纳入统一五平面交付 harness。

## M2 结转清册

- M2 阶段将在 `delivery_gate` 中把六台引擎的 M2 长尾分母清册（冷门脚本/导出/调试指令）并入零容忍扫描规则，并将 M1/M2 分层豁免表切换为最终「实质零 Open」单层规则。

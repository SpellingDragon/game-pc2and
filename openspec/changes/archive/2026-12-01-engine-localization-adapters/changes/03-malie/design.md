# Design: 03-malie

## 技术要点

- 文本单元：pack 档案内文本条目（`decode_text` 通道）；译文以 UTF-8 写出（该通道 `from_utf8` 分支命中）。
- 档案加密：若 pack 为自定义流加密/压缩，writer 须按 crysirror-malie 读取实现反推复刻（只读参照，⊘ 改 crate）；加密复刻失败即升 ◉。
- 覆盖包：`<game>-loc.pack`（命名常数）或 loose 覆盖（叶 03.4 裁决回写本表）；原始 pack 零改写。
- 提取保真：未命中条目整条字节原样；命中条目只替换文本段，条目头/校验随重打包重建。
- 哈希不变：生成前后 hash_tree 断言。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：tests/test_malie_localization.py::TestMinimalPath::test_malie_roundtrip（合成 pack→提取→UTF-8 注入→覆盖包→回读一致）。
- α⁻（负锚）：test_corrupt_pack_rejected、test_malie_unmatched_text_preserved、test_malie_original_hash_changed_rejected。
- αᶜ（消费者锚）：pc2android.py 生产路径 → localization_dispatch.localize_game → localize_malie_game。

## 裁决记录（03.1–03.5 实施回写）

1. **覆盖包容器 = 明文 LIBP，命名常数 `<game>-loc.pack`，条目沿用原 pack 相对路径**。依据：`crysirror-launch/src/detect/malie.rs` 以 `malie.ini` + `data1.dat` 识别 Malie，并把 `data*.dat` 挂成 `malie/libp`；`legacy/e/malie.rs::libp` 在 magic 为 `LIBP` 时走 `Plan::Raw`（不解密），故覆盖包以明文 LIBP 即可被该 reader 解析（交叉读 exit 0 实证）。替代方案「再写一个 `dataN.dat` 槽位」被否：会与 launch 的 `data*.dat` 排序/挂载口径耦合，且违背命名常数。

2. **加密（CFI/Camellia）不复刻**。依据：`crysirror-malie/src/material.rs::archive_key` 的密钥派生以单一商业 exe 的 sha256 白名单为前提（RVA 3A60A4 + 四个轮转常量），无游戏语料时不可构造、不可验证；若为覆盖包另造 key 通道（如 key 文件/环境变量），等于给同一语义造第二真相且读者侧无生产消费者。故覆盖包走明文 profile；真实语料接入时按 ◉ 升级立项（加密 writer 与 material 派生同批交付），不降级验收面。

3. **脚本通道只认 `.ms`（UTF-8）**。依据：`compiler/source.rs` 的扩展名链 `ms`(693580, UTF-8) → `mls`(MalieScenario+zlib, cp932) → `txt`(cp932)；cp932 表示不了中文（D1 编码策略），故 `.mls`/`.txt` 不提取、不注入，避免再造一条编码通道。非 UTF-8 的 `.ms` 直接报错而非猜测解码。

4. **注入粒度 = 整行精确匹配**：行核心须纯非 ASCII、两端仅 ASCII 空白，才允许替换；译文含 ASCII 即拒绝（ASCII 字符会切断 Malie text run，混入即改语义）。多行单元只计数（报告 `multiline`）不注入：保留脚本行结构，并与 00-core 共享 fixture 的逐行断言一致（`localization_fixtures.assert_translated/assert_unmatched_preserved`）。

5. **挂载钩子（未接线，如实登记）**：覆盖包需 launcher 在 `data*.dat` 之后追加一条无 profile 的 `malie/libp` mount，才能遮蔽原档案同名条目；`crysirror-launch/src/detect/malie.rs` 属只读树，本域不改。静态验收面 = 交叉读 exit 0 + 原始档案哈希不变，不以「已可实机加载」宣称。

6. **base 档案读取面 = `data*.dat`**（与 launch 的挂载过滤同口径，并排除 `<game>-loc.pack` 自身以防重跑自吞）；`LIB\0`/`LIBU` 的 `.pack` 变体不在本次范围。

7. **交叉读入口差异**：共享入口 `tests/crossread/run_crossread.sh` 当前 `crate_for()` 只登记 `krkr`，对 `malie` 返回「no reader registered」；本域产出独立脚本 `tests/crossread/run_crossread_malie.sh <path>`（同一只读语义，exit 0 = reader 解析成功）。00-core 若要统一路由，只需在 `crate_for()` 增加 `malie|crysirror-formats-arc` 分支并转调本脚本。


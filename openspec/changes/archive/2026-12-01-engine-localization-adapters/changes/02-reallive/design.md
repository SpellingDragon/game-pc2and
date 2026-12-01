# Design: 02-reallive

## 技术要点

- 文本单元：Seen 字节码内的文本字段（原始字节，解释器按 Nls 解码）；扫描器按 `Nls::char_len` 切分，注入须保持字节语法边界（GBK 二字节区不得误切）。
- 编码常数：译文 GBK（NLS=gbk）；元数据路线（RLdev 编码块 code=1）与配置路线在叶 02.3 裁决并回写本表。
- 字节码不变量：译文长度变化会移位跳转偏移——最小路径若证实破坏偏移，注入器按条目重建偏移表（重定位），⊘ 静默截断；重建失败即升 ◉ 用户裁定。
- 覆盖产物：loose Seen 映射优先（archive.rs `loose` 参数语义）或重打包（叶 02.4 裁决）；原始 `.pk` 零改写。
- 哈希不变：生成前后 hash_tree 断言。

## 三锚冻结（α⁺ α⁻ αᶜ，改锚=重开叶）

- α⁺（正锚）：tests/test_reallive_localization.py::TestMinimalPath::test_reallive_roundtrip（合成 Seen→提取→GBK 注入→覆盖产物→回读一致）。
- α⁻（负锚）：test_corrupt_seen_rejected、test_reallive_unmatched_text_preserved、test_reallive_original_hash_changed_rejected。
- αᶜ（消费者锚）：pc2android.py 生产路径 → localization_dispatch.localize_game → localize_reallive_game。

## 裁决记录（叶 02.3/02.4 现场裁决，含依据）

- **NLS 元数据路线**：选 RLdev 元数据块（块内 `id_len + 17` 字节 = 1），弃配置路线（改 `Gameexe.ini` 的编码声明）。依据：`vm/scenario.rs::Header::rldev_encoding` 逐场景读取，产物自包含；改配置会破坏「原始档案零改写」哈希不变量。重编场景无元数据块时写入 22 字节块（id `PC2A`，code=1）；已有块则原位改写 code 字节。
- **覆盖产物路线**：选 loose `SEENnnnn.TXT`（`vm/archive.rs` 的 `loose` 映射，`adapter.rs::boot` 扫描游戏根同名文件覆盖档案条目），弃重打包 Seen.txt。依据：loose 是格式自带的补丁路线，原始 Seen.txt 保持零改写；重打包等于替换原档案。
- **产物位置与命名**：`<game_root 同级>/<game_root.name>.reallive-override/`，内含 `SEENnnnn.TXT` 与 `override-manifest.json`（只记场景号与 sha256，无译文，不是运行时资源）。依据：哈希不变量要求游戏根内不新增文件；安装 = 把 loose 文件复制进游戏根。
- **场景全有或全无**：一个场景只携带一种编码（`Scenario::parse` 的 `header.rldev_encoding.unwrap_or(nls)`），故仅当该场景全部可译文本命中时才重编；含未命中文本的场景不改写，`stats['skipped_scenes']` 记账。依据：若把未命中文本转码成 GBK，其字节即改变，违反 C10「未命中条目字节保真」。
- **场景终止哨兵**：`ＳｅｅｎＥｅｎｄ`（`vm/machine.rs` 以 `nls.encode` 前缀判定）不属译文，但属结构性文本，重编场景内一律以 GBK 重写，否则该场景永不终止。
- **偏移重定位**：解析元素表（`#` 命令 8 字节头与 flow 变体、`$` 赋值、表达式参数、select 块），按元素起点建立旧→新偏移映射，重写全部 i32 跳转字段；目标必须落在元素起点（或码尾），否则整次注入失败。依据：`vm/bytecode.rs::Script::parse` 以字节偏移解析跳转，非元素边界即报错。
- **报告语义（冻结键内）**：`matched` = 实际写入的 catalog 源数；`unmatched` = 未写入的 catalog 条目数（`catalog_units - matched`）；`override_path` = 产物目录绝对路径；`encoding` = `gbk`；`original_unchanged` = 生成前后游戏根 hash 一致。
- **陈旧保护**：`override-manifest.json` 记录源 `Seen.txt` 的 sha256；源变化后重建抛 `ValueError`，阻止把旧译文混进另一份构建。
- **文本单元范围**：`Textout` 文本段与 `sel` 选项字符串（`Expr::Str`，用户可见）同为文本单元，一起纳入命中/未命中记账与场景覆盖判定；其余命令参数（资源名、`###PRINT`、`a<tag>` 特殊参数）不翻译。依据：选项文本在重编场景里若保留 SJIS 字节，引擎按 GBK 解码即成乱码，属可见缺陷而非可选优化。
- **能力边界（显式拒绝而非静默）**：第二级 XOR（编译版本 110002/1110002）不支持，解析即报错；未翻译场景若含半角片假名（0xA1–0xDF 在 GBK 下是前导字节），在 `probable_encoding` 把全局编码升为 GBK 后边界会变化，故部分翻译工程应在全量覆盖后发布。

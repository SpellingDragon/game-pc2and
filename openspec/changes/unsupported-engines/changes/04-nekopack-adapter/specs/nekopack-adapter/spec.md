# nekopack-adapter Specification

## ADDED Requirements

### Requirement: 引擎识别落在可观测布局 [C19]

適配器 MUST 以可觀測佈局識別樣本，MUST NOT 以引擎名或可執行檔名為判據：至少一個 `.tad` 通過文字頭解析 ∧ `Shaders/*.hlsl` 存在 ∧ `system/system.dat` 存在 ∧ 無歸檔容器。判據的唯一真源為 `crysirror_nekopack::detect::matches`；pc2and `detect_engine` 與 CrySirror launch 偵測器（05 域）MUST 消費同一判據。

#### Scenario: 樣本佈局被識別

- Given `pic/black.tad`（`6 q2837 … q` + 6 段 PNG）、`Shaders/VertexShader.hlsl`、`system/system.dat`、無歸檔
- When 以四項佈局特徵呼叫 `matches`
- Then 回傳 true
- 映射：`nekopack_detect_accepts_cabi_layout`

#### Scenario: 同副檔名但非 q 容器或帶歸檔

- Given `.tad` 檔首 8 位元組為 PNG 魔數（無文字頭）而其餘特徵齊備；或四項特徵齊備但另存歸檔容器
- When 呼叫 `matches`
- Then 二者皆回傳 false，不出部分匹配
- 映射：`nekopack_detect_rejects_archive_layout`、`nekopack_detect_rejects_bare_png_tad`

### Requirement: `.tad` 图片解码 [C20]

`decode_tad` MUST 按 `<Num> q<size_1> … q<size_Num> q` + `Num` 個 PNG 串聯解析，MUST 以 `頭長 + Σsize == 檔長` 為不變量，MUST 只經 `crysirror_image::decode_standard` 解每段，MUST NOT 在任一校驗失敗時回傳部分結果；錯誤類別 MUST 對應引擎除錯字串（`BadHeader`、`NoEntries`、`MissingQAfterSize`、`PngSignatureMismatch`、`LengthMismatch`）。

#### Scenario: 多段容器逐段解出

- Given 合成 `.tad`：`2 q<len1> q<len2> q` + 兩個有效 PNG
- When `decode_tad`
- Then `TadAtlas::len() == 2`，`frame(0)`/`frame(1)` 的寬高與像素等於各自 PNG 的 `ImageSurface`
- 映射：`nekopack_tad_decodes_every_png_frame`

#### Scenario: size 後缺 q

- Given 文字頭 `2 q10 q20` 後直接接 PNG（缺末 `q`）
- When `decode_tad`
- Then 回 `Err(TadError::MissingQAfterSize)`，無任何幀產出
- 映射：`nekopack_tad_rejects_missing_q_after_size`

#### Scenario: 段首非 PNG

- Given 文字頭合法但某段首 8 位元組非 PNG 魔數
- When `decode_tad`
- Then 回 `Err(TadError::PngSignatureMismatch)`，已解出的前段一併丟棄
- 映射：`nekopack_tad_rejects_png_signature_mismatch`

#### Scenario: 長度不守恆

- Given `頭長 + Σsize ≠ 檔長`（截斷或多尾）
- When `decode_tad`
- Then 回 `Err(TadError::LengthMismatch)`
- 映射：`nekopack_tad_rejects_length_mismatch`

#### Scenario: 幀索引越界

- Given 2 段容器
- When `frame(2)`
- Then 回 `Err`（原生 `idx OOR`），不 panic、不回末端幀
- 映射：`nekopack_tad_frame_index_out_of_range`

### Requirement: `system.dat` 数据表读取 [C21]

`SystemTable::load` MUST 把 `system/system.dat` 解析為小端 u32 序列並原樣保留值，MUST NOT 依樣本值域 {0,1} 布爾化；長度非 4 的倍數 MUST 可見失敗；未標定語義的索引 MUST 記 unknown，MUST NOT 猜測命名。

#### Scenario: 261 項表逐項讀出

- Given 1,044 位元組的合成 `system.dat`（前 5 項 0、後 256 項 1）
- When `SystemTable::load`
- Then `len() == 261`，`get(0) == Some(0)`，`get(260) == Some(1)`，`get(261) == None`
- 映射：`nekopack_system_table_loads_261_entries`

#### Scenario: 截斷表

- Given 1,042 位元組（`len % 4 == 2`）
- When `SystemTable::load`
- Then 回 `Err`，不回傳部分表
- 映射：`nekopack_system_table_rejects_truncated`

### Requirement: 散装资源挂载与可写命名空间 [C22]

遊戲目錄 MUST 唯讀且不產生歸檔掛載；原生 `\` 路徑 MUST 正規化為 `/`；音頻 MUST 以 `sound/{bgm,se,voice}/<n>.wav` 定址；可寫命名空間 MUST 僅限 client Save 掛載下的 `system/save.dat`。

#### Scenario: 原生路徑正規化與音頻定址

- Given `pic\bg\1.tad` 與 voice 通道編號 12
- When `layout::normalize` 與 `layout::wav`
- Then 得 `pic/bg/1.tad` 與 `sound/voice/12.wav`
- 映射：`nekopack_layout_normalizes_native_paths`

#### Scenario: 存檔不落遊戲目錄

- Given Machine 建立原生存檔
- When 寫入
- Then 寫入只落 client Save 掛載的 `system/save.dat`，遊戲目錄雜湊不變
- 映射：`nekopack_save_writes_only_to_save_namespace`

### Requirement: 脚本 VM 与操作全量清单 [C23]

`vm::Machine` MUST 實作 `VmAdapter` 所需的 `step` 語義；MUST 維護一份 inventory（原生操作/命令 ID、用途、來源、對應 CrySirror API、已連接行為、缺口），清單分母 MUST 取自 04.1 的靜態分析記錄；分母未知 MUST 顯式記 unknown，MUST NOT 以樣本觸達的子集充當全量；物件形態（exe 內嵌命令表 / 純原生控制流）MUST 由 04.1 裁決並記入 `docs/native-api/nekopack.md`。

#### Scenario: 從合成入口到達標題

- Given 合成 fixture（`title.tad`、`logo.tad`、入口配置）
- When `Machine::new` 後反覆 `step` 至預算上限
- Then 標題層經 `HostServices` 發布，yield 為 `WaitForInput` 而非 `Halted`
- 映射：`nekopack_machine_reaches_title_screen`

#### Scenario: 同配置重建

- Given 兩次以同一 `Config` 建立 `Machine` 並走相同輸入
- When 比較診斷狀態
- Then 逐欄一致（求值不依賴隨機順序）
- 映射：`nekopack_machine_reopen_is_deterministic`

#### Scenario: 清單覆蓋分母

- Given `tables.rs` 的 inventory 與 04.1 記錄的分母
- When 逐項核對
- Then 每個分母項在 inventory 中恰有一行；缺一行即測試失敗
- 映射：`nekopack_inventory_covers_recorded_denominator`

### Requirement: 未知操作可见失败 [C24]

遇未實現或未清單的操作，`step` MUST 回傳帶操作 ID 與 PC 的 `Error::Unsupported`，MUST NOT 靜默忽略、MUST NOT 以空處理器冒充原生 no-op；快照與恢復在原生存檔契約驗證完成前 MUST 回 `Unsupported`。

#### Scenario: 未清單操作

- Given 一個不在 inventory 的操作 ID 進入 `step`
- When 執行
- Then 回 `Err(Error::Unsupported)`，訊息含操作 ID 與 PC，Machine 停在該 PC
- 映射：`nekopack_unknown_operation_fails_visibly`

#### Scenario: 未驗證快照不冒充

- Given 任一 `Machine`
- When `snapshot()`
- Then 回 `Err(Error::Unsupported)`，不回傳位元組
- 映射：`nekopack_snapshot_unsupported_until_save_contract`

### Requirement: 能力提取到共享 API [C25]

PNG 解碼、貼圖合成、文字、音頻與存儲 MUST 經既有 CrySirror 共享 API（`crysirror_image::decode_standard`、共享 Image/Layer、GlyphRun、Audio、Storage），適配器內 MUST NOT 出現第二套通用解碼器或渲染器；本變更對 `crates/crysirror-{core,runtime,text,image}/` 的 diff MUST 為空。

#### Scenario: 共享 crate 零改動

- Given 本域分支相對 `upstream/main`
- When `git diff upstream/main..HEAD -- crates/crysirror-core crates/crysirror-runtime crates/crysirror-text crates/crysirror-image | wc -l`
- Then 輸出 `0`
- 映射：命令（04.5 驗證面）

#### Scenario: 工廠經註冊表建立 VM 並走生產路徑

- Given `AdapterRegistry` 與合法 `ClientSpec`
- When `register` 後 `create`
- Then 得到 `engine_id() == "nekopack"` 的 VM，且 `Machine::new` 內部呼叫 `decode_tad` 與 `SystemTable::load`
- 映射：`nekopack_factory_creates_vm_through_registry`

#### Scenario: 非法配置

- Given `Config` 缺入口或畫布為 0
- When `create`
- Then 回 `Err`，註冊表不留半註冊狀態
- 映射：`nekopack_factory_rejects_invalid_config`

### Requirement: crate README 记录 adopt 模式 [C26]

`crates/crysirror-nekopack/README.md` MUST 含 `Mode: adopt`、入口、native profile、mounts、可寫命名空間、UTF-16LE 編碼策略、剩餘限制與平台矩陣；矩陣每格 MUST 取四態之一（`not connected` / `source implemented` / `release compiled` / `behavior observed`），未觀測者 MUST 記 `not connected`，MUST NOT 以編譯通過冒充行為觀測。

#### Scenario: 模式與矩陣在場

- Given 實作完成後的 README
- When `grep 'Mode: \`adopt\`'` 與 `grep 'not connected'`
- Then 二者皆命中
- 映射：命令（04.6 驗證面）

### Requirement: 行为验证与编译验证分开陈述 [C27]

`docs/native-api/nekopack.md` 與 README MUST 分節陳述編譯驗證（`cargo check/test --release -p crysirror-nekopack`，合成 fixture）與行為驗證（`crysirror play --headless`，用戶副本）；未執行的行為驗證 MUST 記為未觀測，MUST NOT 由測試綠推定遊戲可玩；用戶遊戲數據、漢化譯文與字體 MUST NOT 入庫。

#### Scenario: 行為未觀測如實記錄

- Given 僅完成編譯與合成測試
- When 撰寫 Evidence 節
- Then 編譯欄為通過、行為欄為 `not connected`，兩欄不互相代填
- 映射：`nekopack_docs_separate_build_from_behavior`

### Requirement: 探针先行与可行性裁决 [C28]

04.1 MUST 以靜態證據回答引擎身份、`.tad` 契約、腳本載體、`system.dat` 語義、規模量化五項並給出可行性裁決；證偽或規模超出單次變更 MUST 停並回報 ◉，MUST NOT 由實施者自行縮減 adopt 契約範圍；W1/W2 實作 MUST NOT 在 04.1 回報「可行」前開始。

#### Scenario: 證偽即停

- Given 04.1 判定引擎身份與 NekoPack 不符且無可移植物件
- When 代理準備進入 04.2
- Then 04.2 不開始，回報 ◉ 並列候選處置（改名 / 拆分 / 移出）
- 映射：命令（04.1 驗證面要求 `可行性裁决：可行` 字樣在場方可勾選）

# Proposal: 02-long-tail

## Why

M2-02 长尾分母裁定归档：五台引擎逐台建立 open-ledger.tsv，将全部长尾 Open/SATD/未达分母裁定归入五类终态并修文档漂移，WillPlus 零遗留回归

## What Changes

- `02.1`：Aoi 长尾清册裁定落账：3 个未用 opcode、42 条 Recorded syscall、135 个不可达导出与 SATD #2/#6/#9 归入五类终态，对齐文档计数与 README
- `02.2`：SRPG Studio 长尾清册裁定落账：5 条 Open ROOT_MEMBERS、33 个未调用成员、悬空 SATD 编号与 15 节 SATD 归入五类终态
- `02.3`：Artemis 长尾清册裁定落账：10 条 Route::Open、调试/诊断/统计类 tag 与 39 节 SATD 归入五类终态，修 README/SATD 与文档漂移
- `02.4`：Bishop 长尾清册裁定落账：API 638 行（633 Open 十组 SATD）与 47 条 Lua 原生 Open 归入五类终态，其余 SATD 节分类归档
- `02.5`：WillPlus 零遗留回归：建空账本并断言零 Open/零 Partial、文档口径无悬空状态词

## 边界与依赖

- 依赖：无
- 被依赖方：无
- 接口面：各引擎 crates/crysirror-<e>/open-ledger.tsv 账本与 SATD.md/docs 口径
- 禁止：禁止无证据的「静态不可达」或「资源预处理替代」归类；禁止删除仍具约束力的拒绝路径

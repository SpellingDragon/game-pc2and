# SBS 代理评审工具

这是给 LLM 子代理用的逐题 SBS（side-by-side）评审工具，替代 7 路全排序：

- 每题只展示左右两段匿名译文。
- 答案只有三项：`A`=左边更好，`B`=右边更好，`C`=打平。
- 题目顺序、左右顺序、评委分配与系统映射由脚本随机化；映射留在 `private/mapping.json`，代理只通过 `next` / `answer` 接触题目。
- batch 顺序按 item 交错，避免相邻题重复同一原文；`questions.jsonl` 是题库顺序，不代表代理作答顺序。
- 代理逐题循环工具调用，不需要一次加载整卷，也没有多人排序负担。
- 数据目录应在仓库外，例如 `~/.pc2android/judge/<round>/`；游戏文本、答案与映射不进入仓库。

## 数据格式

题目源：

```json
{"items": [{"id": "i001", "source": "原文", "context": "可选上下文"}]}
```

系统译文为 TSV：`item_id<TAB>target`，首行 `id<TAB>target` 会被跳过。

## 生成试卷

```bash
python3 tools/llm_judge/judge.py prepare \
  --items ~/.pc2android/judge/items.json \
  --system 1.8B=~/.pc2android/judge/18b.tsv \
  --system 7B=~/.pc2android/judge/7b.tsv \
  --pair 1.8B:7B \
  --judges j01,j02,j03,j04,j05,j06,j07,j08 \
  --item-limit 40 --batch-size 20 --aa-rate 0.05 \
  --out ~/.pc2android/judge/round-001
```

生成物：

- `questions.jsonl`：匿名题目（含原文、左右译文、rubric）。
- `batches/<judge>/<batch>.json`：每个评委的题目批次。
- `private/mapping.json`：题目 → item / pair / 左右系统 / 评委 / 批次；只供回收。
- `manifest.json`：计数、seed、批次数量；不含游戏文本。
- `answers.jsonl`：答题记录（运行时生成）。

## 代理答题

给每个代理一个 batch，让它只执行：

```bash
python3 tools/llm_judge/judge.py next --round <round> --judge j01 --batch b001
python3 tools/llm_judge/judge.py answer --round <round> --judge j01 --batch b001 \
  --question <question_id> --choice A
```

`brief` 子命令可生成一段最小代理提示：

```bash
python3 tools/llm_judge/judge.py brief --round <round> --judge j01 --batch b001
```

代理重复 `next` 直到 `done=true`；答案由脚本原子追加，重复答案会被拒绝，不会覆盖。

## 回收与统计

```bash
python3 tools/llm_judge/judge.py collect --round <round>
# 未完成时先允许部分统计：
python3 tools/llm_judge/judge.py collect --round <round> --allow-partial
```

输出：

- `results.json` / `report.md`：每个 pair 的胜/平/负、`first` 的均值与按条目 bootstrap 95% 区间、A/A 平局率、左右位置偏差、评委两两一致率与 Cohen κ。
- 不计算 Elo/BT；主判据是成对胜率与区间，评委一致性单独报告。

## 科学边界

- 题目是随机化的，但映射是协作式盲法：同一用户下的代理理论上仍可读 `private/`，正常提示明确禁止；这不是加密盲评。
- A/A 对照用于测评委噪声；位置偏差用于测左右偏好。
- 同一题由多个评委独立作答后，统计按 item 聚类 bootstrap；评委同源偏差仍需在报告中声明。
- 正式轮次应先跑小规模校准卷，确认 A/A、位置偏差和评委一致性，再扩到目标样本量。

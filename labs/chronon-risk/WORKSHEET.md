# 特征零基础练习卡

每关先写预测，再运行命令。只要能用自己看到的数据解释结果，就算完成这一关。

先在项目根目录执行 `cd labs/chronon-risk`。现有环境已经准备好基线。完整原理见[公众号文章](../../docs/wechat-chronon-feature-engineering-coach-practice.md)，排障与重建见 [README](README.md)。

## 第 1 关：用手算建立参照

```bash
cat data/coach_movements.csv
```

所有时间按 UTC。先填：

- 站在 2026-11-29 00:00，哪些交易在过去 24 小时内：________
- 入金总额：________；出金总额：________
- outflow / inflow：________

<details>
<summary>填完再看核对结果</summary>

只计入 in、out-1、out-2。入金 100000，出金 95000，比例 0.95。old 太早，future 尚未发生。

</details>

## 第 2 关：指出四个计算口径

打开 `definitions/group_bys/coach/fund_activity.py`，分别找到：

- [ ] `table`：从哪张事实表读取。
- [ ] `time_column`：哪个字段代表交易发生时间。
- [ ] `keys`：怎样区分不同企业和币种。
- [ ] `aggregations`、`windows`：对什么字段、在多长时间内、做什么运算。

再打开 `definitions/joins/coach/withdrawal.py`，找到哪个 Source 提供本次查询的主体和时间。

请用一句话描述这个特征的口径：________

## 第 3 关：观察实际计算结果

```bash
./lab.sh source
./lab.sh backfill
```

原始表的 `event_time_utc` 是交易时间，查询样本的 `as_of_utc` 是观察时间。

- 为什么中午的入金是 300000：________
- 为什么午夜变成 100000：________
- 哪个时间点应该排除 future：________

需要亲自重算时执行 `./lab.sh compute baseline`。计算期间出现临时不可用是预期行为，完成后再继续读取。

## 第 4 关：区分存储内容与可用数值

```bash
./lab.sh mongo
./lab.sh fetch
```

- [ ] 在 MongoDB 看到 keyBytes、valueBytes 等字段，而不是每个特征一条明文记录。
- [ ] 在 Fetcher 输出看到入金与出金的数值。
- 用自己的话解释 Fetcher 的作用：________

## 第 5 关：看规则到底用了什么

```bash
./lab.sh evaluate > evidence/my-baseline.json
jq '{decision, factors: (.factor_results | map_values(.Value))}' \
  evidence/my-baseline.json
```

- [ ] 找到两个 Feature Factor。
- [ ] 找到一个 Expression Factor，并解释它的两个输入。
- [ ] 打开 `rapid_outflow.cel`，确认规则阈值。
- [ ] 打开完整 JSON，找到金额因子的 SnapshotAsOf 与 SourceRunID。

## 第 6 关：改变事实，再观察变化

先对比 `data/coach_movements.csv` 和 `data/coach_movements_low.csv`，预测结果，再执行：

```bash
./lab.sh compute low
./lab.sh evaluate > evidence/my-low.json
jq '{decision, factors: (.factor_results | map_values(.Value))}' \
  evidence/my-low.json
```

入金应保持 100000，出金变成 50000，比例 0.5，Decision 为 pass。

恢复基线：

```bash
./lab.sh compute baseline
```

只改变规则、缺失与过期的练习，继续按[文章第十、十一节](../../docs/wechat-chronon-feature-engineering-coach-practice.md)操作。

用完执行 `./lab.sh stop`，停止专用虚拟机。未完成时不用反复重算，先保留现场，记录看到的错误。

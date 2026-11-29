# 风控特征到底是什么？从五笔交易到一条拦截规则，亲手跑一遍

在提现风控里，我们可能希望检查一种行为：一个企业在短时间内入金后，又迅速转出了大部分资金。

假设过去 24 小时入金 100000、出金 95000，出金比例就是 95%。写出“比例达到 90% 时拦截”的条件并不难，难的是把前面的数说清楚：统计了谁、哪些交易、截止到什么时候，又怎样交给规则使用。

这篇文章从五笔合成交易开始，亲手经过定义、计算、存储、读取和规则判断。先把一个特征看明白，再理解特征平台为什么需要那些模块。

实验使用真实的 Chronon、Spark、MongoDB 和 Go/CEL 引擎。规则只是演示条件，命中不等于确认欺诈。

## 一、先看目的：我们要算出的到底是什么

把需求说完整：

> 对一个企业、一个币种，站在某个业务时间点，统计向前 24 小时的入金和出金金额，供提现规则判断。

其中每个限定都有作用：

| 限定 | 解决的问题 |
|---|---|
| 企业 | 不能把不同企业的交易加在一起 |
| 币种 | 不能直接把 USD 与其他币种的金额相加 |
| 过去 24 小时 | 明确统计范围 |
| 截止时间 | 明确站在什么时候观察 |
| 入金、出金金额 | 明确计算指标和单位 |

**本例的特征，是按明确口径处理交易事实后得到的数值。** 账户年龄、设备属性等也可以是特征，不要求所有特征都通过求和产生。

先记住三件事：交易记录描述发生了什么；特征描述观察到了什么；规则判断这些观察满足什么条件。

![交易事实、计算、存储与规则之间的关系](chronon-feature-coach-assets/01-feature-pipeline.png)

图中历史回算与在线状态是两条输出路径。后面会分别查看它们。

## 二、准备一个能亲手操作的小环境

配套实验位于项目的 `labs/chronon-risk`，操作手册见[实验 README](../labs/chronon-risk/README.md)。以下命令需要在包含配套实验代码的项目版本中执行。

本次 Mac 环境使用独立 Colima，分配 2 核、4 GiB，只启动两个容器：Chronon/Spark 与 MongoDB。Go 演示程序在宿主机运行。

需要 Docker、Compose 和 Go（版本要求以服务的 `go.mod` 为准）。下文用 `jq` 简化展示 JSON。实验配置固定了 ARM64 镜像，其他架构应先适配镜像与启动方式。

在项目根目录执行：

```bash
cd labs/chronon-risk

colima start chronon-coach \
  --cpus 2 --memory 4 --disk 20 \
  --activate=false --ssh-config=false

./lab.sh up
```

现在只是准备好了工具。先看原始数据，再运行计算。

## 三、第一关：五笔交易里，哪些应该被计入

执行：

```bash
cat data/coach_movements.csv
```

企业统一为 `org-chronon-coach`，币种 USD。下面所有业务时间均为 **2026 年、UTC**，金额均使用 minor，即最小货币单位；例如 USD 的 100000 minor 是 1000 美元。

| 事件 | 交易发生时间 | 入金 minor | 出金 minor |
|---|---|---:|---:|
| old | 11 月 27 日 23:30 | 200000 | 0 |
| in | 11 月 28 日 01:00 | 100000 | 0 |
| out-1 | 11 月 28 日 05:00 | 0 | 60000 |
| out-2 | 11 月 28 日 11:00 | 0 | 35000 |
| future | 11 月 29 日 00:30 | 900000 | 0 |

先手动圈出：**站在 11 月 29 日 00:00，过去 24 小时应该统计哪几笔？**

核对答案：

- old 已经超过 24 小时；
- in、out-1、out-2 在范围内；
- future 是半小时之后的交易，在这个观察时点尚未发生。

因此，入金是 100000，出金是 60000 + 35000 = 95000。

先完成这一步很重要：之后我们用这个独立的手算结果，检验系统有没有算对。

## 四、第二关：特征定义写在哪里

打开[特征定义文件](../labs/chronon-risk/definitions/group_bys/coach/fund_activity.py)。其中 `Source` 声明从哪里读：

```python
Source(events=EventSource(
    table="data.coach_movements",
    query=Query(
        selects=select(
            "subject_id", "currency", "inflow_amt", "outflow_amt"
        ),
        time_column="ts",
    ),
))
```

`data.coach_movements` 是本实验的 **Spark SQL 交易事实表**，由脚本读取 CSV 创建。这里的 `data` 是数据库名，`coach_movements` 是表名。

MongoDB 位于后面的在线存储环节。

再看时间：

| 字段 | 本例含义 |
|---|---|
| `ts` | 交易发生时间，Unix 毫秒；用于精确时间计算 |
| `ds` | 日期分区，例如 `2026-11-28`；帮助缩小扫描范围 |

`ts=1795827600000` 对应 `2026-11-28 01:00:00 UTC`。日期分区与事件时间共同参与数据读取，但只有日期无法表达任意时刻的滚动窗口。

接着，`GroupBy` 描述怎样计算。把文件中的配置分开读：

```python
keys=["subject_id", "currency"]
```

这是分组口径：每个企业、每种币种分别算。

```python
Aggregation(
    input_column="inflow_amt",
    operation=Operation.SUM,
    windows=[Window(length=1, timeUnit=TimeUnit.DAYS)],
)
```

这是计算口径：对入金字段求和，窗口长度为一天。出金字段采用相同方式。

```python
accuracy=Accuracy.TEMPORAL
```

这是时间精度：本例要按事件时间观察窗口。Chronon 也支持日快照等用法，应按需求选择。[GroupBy 官方文档](https://chronon.ai/authoring_features/GroupBy.html)

**定义是一份计算说明。保存 Python 文件，还需要执行计算任务，才能得到特征值。**

## 五、第三关：谁来告诉系统“计算到什么时候”

只有“过去 24 小时”还不完整，需要一个截止点。我们使用 `as_of` 表达“站在这个时间观察”。

打开[查询样本](../labs/chronon-risk/data/coach_withdrawals.csv)，它为同一个企业准备了两个时点：

| subject_id | currency | 观察时间 |
|---|---|---|
| org-chronon-coach | USD | 11 月 28 日 12:00 |
| org-chronon-coach | USD | 11 月 29 日 00:00 |

这些样本会写入 `data.coach_withdrawals`。表名使用 withdrawal，是为了模拟提现场景的查询需求；本实验不执行真实提现。

这里也有 `ts`，但它表达的是**查询／评估时点**。交易表的 `ts` 表达交易发生时间。相同字段名，在两种数据中承担不同作用。

Chronon 的 [Join 定义](../labs/chronon-risk/definitions/joins/coach/withdrawal.py)把它们接起来：

```text
左侧：需要特征的企业、币种、时间
                 ↓
右侧：引用资金活动 GroupBy
                 ↓
为每个左侧样本，计算对应时点的特征
```

Join 同时承担组合特征与确定历史计算时间线的职责。[Join 官方文档](https://chronon.ai/authoring_features/Join.html)

## 六、第四关：让定义真正执行

执行：

```bash
./lab.sh compute baseline
```

命令会加载交易，编译定义，执行历史回算，校验结果，再生成和上传在线状态。日志在 `evidence/` 中。

背后的分工是：

```text
Python 文件描述定义
      ↓ compile.py
Chronon 结构化配置
      ↓ run.py / spark-submit
Chronon 的计算实现运行在 Spark 上
      ↓
生成结果与聚合状态
```

**这一轮执行计算的是 Spark。** 它使用 `local[2]`，在一个容器里以本地模式运行。Python 在这里承担定义配置的作用。

`Accuracy.TEMPORAL` 指定时间精度；`online=True` 声明可用于在线服务。它们都不等于自动启动了 Flink 或持续更新任务。官方 Quickstart 也明确把流式任务排除在演示范围外。[Quickstart](https://chronon.ai/getting_started/Tutorial.html)

现在查询真实表：

```bash
./lab.sh source
./lab.sh backfill
```

查询结果已经增加可读的 UTC 时间。回算应得到：

| as_of | 入金 minor | 出金 minor |
|---|---:|---:|
| 11 月 28 日 12:00 | 300000 | 95000 |
| 11 月 29 日 00:00 | 100000 | 95000 |

**停一下：没有新增交易，入金为什么减少了？**

中午观察时，old 距离观察点只有 12.5 小时，应被计入。到第二天午夜，它距离观察点已有 24.5 小时，已经滑出窗口。

![两个观察时点对应的滚动窗口](chronon-feature-coach-assets/02-rolling-window.png)

同一个企业并不永远对应一个特征值。观察时间不同，符合口径的事实集合就可能不同。这两个结果保存在 `default.coach_withdrawal_v1` 中。

本轮样本避开了精确边界；正式接入时，还应为恰好落在窗口起止点的事件补充契约测试。

### 实验中真正踩过的一个坑

第一次使用默认 Snapshot 精度，在当时的查询样本上得到了入金 200000、出金 0。它关联的是日快照，不符合这次希望验证的事件时间滚动口径。

随后明确为 TEMPORAL，并重新编译、清理本实验旧输出后回算，才得到上面的结果。

这个问题提醒我们：**时间精度属于计算定义，不能只看见“1 天窗口”就认为口径已经完整。**

## 七、第五关：MongoDB 中保存的究竟是什么

执行：

```bash
./lab.sh mongo
```

本实验查询的是集合 `chronon.COACH_FUND_ACTIVITY_V1_BATCH`。当前基线有两条文档：一条实体聚合状态，一条 schema 元数据。schema 可以理解为数据结构说明，用于解释编码后的键和值。字段类型为：

| 字段 | 类型 | 用途 |
|---|---|---|
| `_id` | ObjectId | MongoDB 文档编号 |
| `keyBytes` | Binary | 编码后的主体键或元数据键 |
| `valueBytes` | Binary | 编码后的聚合状态或 schema |
| `ts` | Long | Chronon 存储记录的内部时间标记 |

这里的 `ts` 属于存储模型，不能直接当作原始交易表的事件时间。

**本次 TEMPORAL 配置保存的是可供 Fetcher 使用的聚合状态。** 生成的 schema 中能看到总聚合与窗口边缘分段状态。读取时，Fetcher 根据状态、schema 和查询时间得到数值。

历史 Join 结果与在线状态由不同任务生成。在线状态经过 `upload` 和示例 Loader 写入 MongoDB，并非简单把 Join 的结果行复制进去。

接着执行：

```bash
./lab.sh fetch
```

原生 Chronon SDK 返回：

```json
{
  "inflow_amt_sum_1d": 100000,
  "outflow_amt_sum_1d": 95000
}
```

到这里，才看到了业务可以直接使用的金额值。

本实验增加了一个很小的 SDK 入口，将查询时间固定为 `2026-11-29T00:00:00Z`。这样每次操作都能对照同一份业务样本，不受实验实际运行时间影响。

## 八、一个特征值为什么还需要携带时间和状态

如果接口只返回 `100000`，调用方无法判断是谁的金额、属于哪个时间、是否过期，也无法追查来源。

我们在平台侧使用 `FeatureValueResult`。下面省略了内容指纹与错误码字段：

```go
type FeatureValueResult struct {
    Subject      Subject       // 企业、币种等查询对象
    Ref          FeatureRef    // 特征集、版本、特征字段
    ValueType    string        // 例如 int
    Status       ValueStatus   // 成功、缺失、未定义、过期或错误
    Value        any           // 例如 int64(100000)
    SnapshotAsOf time.Time     // 这份特征计算到的业务时点
    ComputedAt   time.Time     // 实际生成时间
    SourceRunID  string        // 本次计算来源
}
```

这是平台返回模型，不是 MongoDB 文档结构。`Value` 虽然使用 `any`，仍受注册类型和取值转换检查约束。

现在重新计算 11 月 29 日 00:00 的窗口，`ComputedAt` 会更新，`SnapshotAsOf` 仍是这个固定时点。刚刚生成，不等于已经覆盖最新发生的交易。

本次桥接把 Chronon 的 24h GroupBy 对应到特征集 `subject_fund_activity_24h` v1，并映射：

| Chronon 返回字段 | 平台 Feature Key | 引擎中的 Factor Code |
|---|---|---|
| inflow_amt_sum_1d | inflow_minor | inflow_minor_24h |
| outflow_amt_sum_1d | outflow_minor | outflow_minor_24h |

特征集标识这组数据，Feature Key 标识其中一个字段，因子标识引擎怎样取用它。

## 九、第六关：让现有规则引擎使用这些数

执行：

```bash
./lab.sh serve
./lab.sh evaluate > evidence/my-baseline.json

jq '{decision, factors: (.factor_results | map_values(.Value))}' \
  evidence/my-baseline.json
```

应看到：

```json
{
  "decision": "block",
  "factors": {
    "inflow_minor_24h": 100000,
    "outflow_minor_24h": 95000,
    "outflow_ratio_24h": 0.95
  }
}
```

内部经过四步：

1. 根据 Feature Factor 的引用，一次读取入金、出金两个字段。
2. Feature Factor 将它们转换为引擎使用的金额因子。
3. Expression Factor 执行 `double(outflow_minor_24h) / double(inflow_minor_24h)`，得到比例。
4. CEL 执行条件：

```cel
inflow_minor_24h >= 50000 && outflow_ratio_24h >= 0.90
```

CEL 条件返回是否命中；本例策略在命中后给出 `block`，未命中时默认 `pass`。CEL 的变量来自已经取得的因子，规则中没有数据库查询。[CEL 官方概念](https://cel.dev/overview/cel-overview)

本例 Go Serving 层通过本地 HTTP 教学桥调用 Chronon JVM SDK。字段映射与存储差异留在适配层，Feature Factor 消费平台返回的特征结果。

![特征、因子、表达式与规则的分工](chronon-feature-coach-assets/03-feature-factor-rule.png)

本例由一次业务评估请求触发规则执行，特征平台负责提供数据。特征生成与规则评估可以分别运行。

再打开完整的 `evidence/my-baseline.json`，看金额因子的 `Evidence`：它记录实际取用的来源、业务时间、生成时间、Run ID 和内容指纹。这样才能追问“这次决策究竟用了什么”。

表达式因子当前没有直接填充 Evidence，其来源通过两个上游金额因子和表达式定义追踪。

## 十、第七关：分别改变数据和规则

### 实验 A：改一笔交易，保持规则不变

`data/coach_movements_low.csv` 只把 out-1 从 60000 改成 15000，其余记录不变。

先预测：出金总额应为多少，决策会不会改变？然后执行：

```bash
./lab.sh compute low
./lab.sh evaluate > evidence/my-low.json

jq '{decision, factors: (.factor_results | map_values(.Value))}' \
  evidence/my-low.json
```

实际得到：入金 100000、出金 50000、比例 0.5，Decision 为 `pass`。这验证了从原始数据到特征再到决策的变化。

恢复基线：

```bash
./lab.sh compute baseline
```

### 实验 B：保持特征不变，只改规则

创建一个新规则文件，保留原来的 0.90 版本：

```bash
mkdir -p .runtime
printf '%s\n' \
  'inflow_minor_24h >= 50000 && outflow_ratio_24h >= 0.98' \
  > .runtime/threshold98.cel

./lab.sh evaluate \
  --rule-file "$PWD/.runtime/threshold98.cel" \
  > evidence/my-rule98.json

jq '{decision, factors: (.factor_results | map_values(.Value))}' \
  evidence/my-rule98.json
```

这次没有运行计算任务。特征仍是 100000、95000、0.95，但不再满足 0.98 的阈值，Decision 为 `pass`。

| 变化 | 是否需要重新计算特征 | 观察结果 |
|---|---|---|
| 原始交易变化 | 需要 | 特征值变化，可能影响决策 |
| 规则阈值变化 | 本例不需要 | 特征值不变，判断条件变化 |
| 窗口或聚合口径变化 | 需要 | 特征定义变化，应重新计算并管理版本 |

**特征平台维护数据口径，规则引擎维护判断逻辑。这条边界让两者能够分别演进。**

## 十一、第八关：缺失和过期也要亲眼验证

```bash
./lab.sh evaluate --subject org-not-present

./lab.sh evaluate --cutoff 2026-11-29T00:10:00Z
```

第一条查一个不存在的主体。第二条把观察时间推迟十分钟，超出本例的一分钟快照新鲜度要求。

两条命令都应非零退出，不产生正常放行结果。上游缺失或过期，有时会先表现为下游表达式因子的依赖错误。

缺失不能默默补成 0；过期不能只因为“库里还有值”就继续使用。业务接入时，应另外明确读取异常后的拦截、人工审核或重试策略。

## 十二、把本次实验和完整平台分清楚

我们已经跑通：

```text
交易事实 → 特征定义 → Spark 计算 → 在线聚合状态
       → Chronon Fetcher → Feature Factor → CEL → Decision
```

但这次仍是一个小规模、固定业务时点的教学实验：

- 只运行批量任务，没有验证 Kafka、Flink、迟到事件和 Checkpoint。
- 在线桥只暴露最近一次物化点，不能用当前 KV 冒充任意历史查询；其他历史时点通过 Join 回算。
- 回算验证了事件时间窗口，不代表所有数据在历史时点就已经可见。`SnapshotAsOf` 与 `ComputedAt` 必须分开。
- 本轮入金均大于 0，零分母与精确窗口边界等还需补充契约。
- SDK 查询使用单独 JVM 进程，观察到的耗时包含进程启动，不能据此判断生产 Serving 性能。
- 演示直接读取文件并编译规则，不代表已经走过完整的策略审核、发布与版本治理流程。
- 这里返回决策与证据，不执行真实资金操作。

本轮实测了基线拦截、改变数据后放行、只改规则后放行，以及未知主体和过期数据的拒绝路径。详细证据见[验收记录](../labs/chronon-risk/ACCEPTANCE.md)。

实验结束后执行：

```bash
./lab.sh stop
```

它会停止两个实验容器与专用虚拟机，保留后续恢复所需的容器和卷。

再次设计一个特征时，可以先把这句话补完整：

> 为谁，站在什么时候，用哪些已发生的事实，按照什么计算口径，得到什么类型的值；结果缺失或过期时，又怎样告诉调用方。

把这句话说清楚，再选择计算和存储组件，设计就有了可以验收的起点。

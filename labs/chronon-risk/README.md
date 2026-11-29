# Chronon 风控特征实战：亲手追踪定义、生成、取值与规则

本实验使用真正的 Chronon/Spark 和 MongoDB，并接入项目已有的 Go Feature Factor / CEL 引擎。所有交易均为合成数据，金额单位为 minor（最小货币单位）。

先带着三个问题实践：**特征的计算方法写在哪里？特征值生成后存在哪里？规则到底使用了哪一个值？**

第一次接触特征，先使用[零基础练习卡](WORKSHEET.md)，按“先预测，再操作，再解释”完成六关。配套[公众号文章](../../docs/wechat-chronon-feature-engineering-coach-practice.md)提供完整推理与三张示意图。

## 1. 已部署的最小环境

```text
独立 Colima：chronon-coach，2 CPU / 4 GiB
├─ main：Chronon + Spark local[2]，容器上限 3 GiB
│  ├─ Spark/Hive：原始交易与历史回算结果
│  ├─ Chronon JVM Fetcher：解释并读取聚合状态
│  └─ 本实验 HTTP bridge：127.0.0.1:18087
└─ MongoDB 7.0.16：容器上限 512 MiB，缓存 256 MiB
   └─ chronon.COACH_FUND_ACTIVITY_V1_BATCH

宿主机 Go CLI：项目原有 Feature Serving → Feature Factor → CEL
```

本轮没有启动 Kind，也没有启动 Kafka、ZooKeeper、Airflow 或 Flink。当前 Docker 默认 context 保持原状，实验命令显式使用 `colima-chronon-coach`。

Chronon 使用官方 Quickstart 引用的 ARM64 镜像，并固定摘要。它包含 Spark 3.1.1，适合本轮原理实验；生产版本选择、升级与安全维护需另行评估。

在项目根目录执行：

```bash
cd labs/chronon-risk
./lab.sh status
```

如果实验环境已停止：

```bash
colima start chronon-coach --cpus 2 --memory 4 --disk 20 --activate=false --ssh-config=false
./lab.sh up
```

若系统没有 Docker Compose 插件，本次已在 `.runtime/docker-compose` 放置独立的 Darwin ARM64 Compose 2.39.4。该二进制不纳入 Git。重新搭建时可从 [Docker Compose 官方发布页](https://github.com/docker/compose/releases/tag/v2.39.4)获取对应系统版本，放入此路径或安装 Compose 插件。

## 2. 第一关：先看事实，不看规则

打开 [原始交易 CSV](data/coach_movements.csv)，再查询实际 Spark 表：

```bash
./lab.sh source
```

企业均为 `org-chronon-coach`、币种 USD，时间统一为 UTC：

| 事件 | 发生时间 | 入金 minor | 出金 minor |
|---|---|---:|---:|
| old | 11 月 27 日 23:30 | 200000 | 0 |
| in | 11 月 28 日 01:00 | 100000 | 0 |
| out-1 | 11 月 28 日 05:00 | 0 | 60000 |
| out-2 | 11 月 28 日 11:00 | 0 | 35000 |
| future | 11 月 29 日 00:30 | 900000 | 0 |

这些记录是 Fact。这里还没有“高风险”“拦截”或“出金比例”的判断。

另一个表 `data.coach_withdrawals` 只有两个查询时间点：11 月 28 日 12:00，以及 11 月 29 日 00:00。

**先手算：为什么同一个企业在两个时点的近 24 小时入金金额不同？**

## 3. 第二关：亲手阅读特征定义

打开 [fund_activity.py](definitions/group_bys/coach/fund_activity.py)。核心是：

```python
GroupBy(
    sources=[...],                       # 从哪张事实表、哪个事件时间字段读取
    keys=["subject_id", "currency"],     # 为谁计算；不同币种分别计算
    accuracy=Accuracy.TEMPORAL,          # 使用事件时间精度
    aggregations=[
        Aggregation(
            input_column="inflow_amt",
            operation=Operation.SUM,
            windows=[Window(length=1, timeUnit=TimeUnit.DAYS)],
        ),
        # 出金金额同理
    ],
    online=True,
)
```

这个文件定义的是**计算方法**，不会因为保存文件就自动产生特征值。`online=True` 声明可用于在线服务，也不会自动启动流任务。

然后打开 [withdrawal.py](definitions/joins/coach/withdrawal.py)：

```text
Join.left：data.coach_withdrawals
  每一行给出 subject_id、currency、ts
                       ↓
Join.right_parts：引用 fund_activity 的 GroupBy
                       ↓
为左侧每个主体、每个时间点生成对应的特征
```

Join 在本实验中组合特征与查询时点，不执行风险规则，也不决定放行或拦截。

### 亲历的一个错误

第一次没有明确 `Accuracy.TEMPORAL`，默认 Snapshot 精度使历史请求关联了日快照：得到入金 200000、出金 0。这不满足本轮要观察的滚动事件时间语义。

修改精度后，必须重新编译、清理本实验旧输出并回算。只改 Python 文件，而继续查询旧表，不会自动看到新结果。

错误观察记录保留在本机 `evidence/02-snapshot-accuracy-observation.log`。本实验允许覆盖 v1 配置；正式使用应采用受控版本发布。

## 4. 第三关：让 Chronon 生成特征

```bash
./lab.sh compute baseline
```

这个命令会实际执行：

1. 将 CSV 写入 `data.coach_movements` 与 `data.coach_withdrawals`。
2. `compile.py` 将 Python 定义编译成 Chronon 的结构化配置。
3. `run.py` 调用 Spark 执行 Join 历史回算。
4. 将结果写入 `default.coach_withdrawal_v1`。
5. 校验两个时点的结果，再生成并上传在线聚合状态。
6. 用真正的 Chronon Fetcher 查询并校验，最后写入本次物化记录。

仅删除、重建本实验 `default.coach_*` 输出表。原始 CSV 保留。计算期间桥接接口暂停提供正常特征读取，避免把旧 Run 的证据与新结果混合。

查询实际结果：

```bash
./lab.sh backfill
cat evidence/backfill.json | python3 -m json.tool
```

基线应为：

| 查询时间 UTC | 近 24h 入金 | 近 24h 出金 | 原因 |
|---|---:|---:|---|
| 11 月 28 日 12:00 | 300000 | 95000 | old 仍在过去 24h 内 |
| 11 月 29 日 00:00 | 100000 | 95000 | old 已滑出，future 尚未发生 |

**这就是特征值生成的时刻：同一套定义，对不同主体与时间计算，产生不同结果。**

## 5. 第四关：特征生成后存在哪里？

历史回算结果在 Spark 表。在线数据由 Chronon `upload` 生成，再通过官方示例的 `Spark2MongoLoader` 写入 MongoDB。

```bash
./lab.sh mongo
./lab.sh fetch
```

MongoDB 的 `chronon.COACH_FUND_ACTIVITY_V1_BATCH` 中，基线共有两条文档：一条实体聚合状态、一条 serving schema 元数据。键和值使用二进制编码，并不是每个特征各存一张表。Fetcher 结合 schema、聚合状态和查询时间，返回可使用的数值。

原生 Fetcher 的输出应包含：

```json
{"inflow_amt_sum_1d":100000,"outflow_amt_sum_1d":95000}
```

`CoachFetch.scala` 调用的是镜像中的真实 Chronon SDK，并传入固定 `atMillis`。官方旧版演示 CLI 没有暴露这个时间参数，因此本实验加了很小的 SDK 入口。

桥接服务把这些名字映射成平台特征：

| Chronon 返回字段 | 平台 Feature Key |
|---|---|
| inflow_amt_sum_1d | inflow_minor |
| outflow_amt_sum_1d | outflow_minor |

这里没有再次用 SQL 求和，也没有用固定数值冒充特征查询。

## 6. 第五关：特征怎样进入规则？

```mermaid
sequenceDiagram
    participant CLI as 业务模拟请求
    participant RT as FeaturePolicyRuntime
    participant S as ServingService
    participant C as HTTP Bridge / Chronon SDK
    participant KV as MongoDB
    participant E as Factor Engine / CEL
    CLI->>RT: 企业 + 币种 + 固定 cutoff
    RT->>S: 按 Feature Factor 引用批量取值
    S->>C: 一次读取入金、出金两个字段
    C->>KV: Fetcher 读取聚合状态
    KV-->>C: 编码的状态与 schema
    C-->>S: 特征值 + as_of + Run 证据
    S-->>RT: 带类型与状态的结果
    RT->>E: Feature Factor 映射金额
    E->>E: Expression Factor 计算比例
    E->>E: CEL Rule 判断
    E-->>CLI: Decision + Factor Results + Evidence
```

运行：

```bash
./lab.sh serve
./lab.sh evaluate > evidence/my-decision.json
cat evidence/my-decision.json | python3 -m json.tool
```

实际复用的代码入口是 `app/risk-control-service/cmd/risk-chronon-coach/main.go`：

```text
Feature Factor：inflow_minor_24h
  → subject_fund_activity_24h / 1 / inflow_minor

Feature Factor：outflow_minor_24h
  → subject_fund_activity_24h / 1 / outflow_minor

Expression Factor：outflow_ratio_24h
  → double(outflow_minor_24h) / double(inflow_minor_24h)

CEL Rule：
  inflow_minor_24h >= 50000 && outflow_ratio_24h >= 0.90

命中后的 Decision：block
未命中的默认 Decision：pass
```

Feature Factor 负责把平台特征接到引擎里；Expression Factor 负责组合已获得的因子；Rule 只做条件判断。规则没有 MongoDB、Spark 或 RPC 调用。

特征因子的 Evidence 包含 `SourceRef`、`SnapshotAsOf`、`ComputedAt`、`SourceRunID` 和内容指纹。表达式因子的直接 Evidence 当前为空，推导来源通过两个上游因子及表达式定义追踪。

## 7. 第六关：只改一笔交易，决策会变吗？

[低出金样本](data/coach_movements_low.csv) 仅把 out-1 从 60000 改成 15000，特征定义和 CEL 规则完全相同：

```bash
./lab.sh compute low
./lab.sh evaluate > evidence/my-pass.json
```

午夜应为 `inflow=100000`、`outflow=50000`、`ratio=0.5`，Decision 为 `pass`。

恢复基线：

```bash
./lab.sh compute baseline
./lab.sh evaluate
```

你还可以只修改 `rapid_outflow.cel` 的阈值，例如从 0.90 改成 0.98，然后直接执行 `evaluate`。这次不用重新计算特征：**规则阈值变化与特征计算变化是两件事。** 实践后将阈值恢复为 0.90。

## 8. 必须观察的失败场景

```bash
# 未知主体不能被解释成所有特征都是 0
./lab.sh evaluate --subject org-not-present

# 读取时间超过快照新鲜度契约，不能默默使用过期值
./lab.sh evaluate --cutoff 2026-11-29T00:10:00Z
```

预期命令非零退出，而不是正常返回 `pass`。因子读取异常与风险规则命中是不同结果，业务接入时还需明确超时、缺失与过期时的处置策略。

## 9. 本轮边界与恢复

- 这是固定历史事件时间的回算与读取实验，不表示这些特征在历史时点就已经在线可见。`computed_at` 保留实际生成时间。
- 在线桥只暴露最近一次物化点，支持按 cutoff 选择该点；不提供任意历史 `ReadAt`。历史结果通过 Join 回算查询。
- 未接入流任务，因此没有验证 Kafka 增量更新、Watermark、迟到事件或 Checkpoint。
- Bridge 每次请求启动一个小型 SDK 进程，适合观察调用过程。实测时延包括 JVM 启动，不能视作生产 Chronon Serving 性能。
- 本轮金额样本的入金均大于 0；零分母、精确窗口边界和多币种等需要另补契约。
- 本轮输出决策与证据，没有执行真实提现、处罚等副作用，也没有修改生产风控配置。
- 数据事实只要修改，必须重新 `compute` 才会改变已物化的值；读取过程不会自动替你重算 Spark 表。
- `stop` 保留容器和 MongoDB 卷。再次 `up` 后执行 `serve` 恢复桥接；若容器被删除重建，重新执行 `compute baseline`。

```bash
./lab.sh stop
```

这会停止本实验两个容器及专用 Colima 虚拟机，释放内存。不会停止原有默认 Colima 环境。

参考：[Chronon Quickstart](https://chronon.ai/getting_started/Tutorial.html)、[官方源码](https://github.com/airbnb/chronon)。

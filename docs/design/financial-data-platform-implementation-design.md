# 金融数据平台实施方案｜从提现对账到统一指标与风控特征

**范围**：以合成提现链路为例的工程设计。首期接通一条提现链路，保留逐笔证据、形成日切对账，产出一个运营指标和一组风控特征。后续沿同一契约接入支付、卡和其他资金域。

**验证基线**：公开架构方案与本仓库合成样例。文中的规模、权限、账期和性能数字用于设计演练及验收规划。已有本地核对与尚待集成的能力见[架构图与实施路径](../../labs/financial-data-platform/architecture/README.md)。

## 1. 上线时应当交付什么

首期选一条普通托管钱包外部提现链，限定一个业务账户群、一种资产、一条网络和一套托管账户。以已确认的实际执行来源和托管账户划定试点。内部转账、跨币种、批量、关联法币资金腿和平台自有调拨单独建模。外侧完整账期以取得独立渠道数据并验证覆盖为条件。

| 用例 | 使用者和触发 | 第一期可验收的结果 |
| --- | --- | --- |
| UC01 查清一笔提现 | 资金运营按本地提现 ID 查询 | 看见业务申报、账户动账、托管执行三条各自独立的记录。每条带权威来源、金额语义、时间和证据引用 |
| UC02 日切核对 | 财务或资金运营按渠道账期启动 | 核对平台提现与托管执行、业务单与实际扣账。明确输入范围、覆盖情况、差异及其证据，可重跑同一输入 |
| UC03 查看经营指标 | 运营查询某日、某资产的已完成提现 | 同一口径的笔数与实付金额，与冻结的标准明细严格相符，可下钻 |
| UC04 提供评估输入 | 风控由业务请求发起影子评估 | 返回账户最近 24 小时已发生的外部提现笔数及实付金额，保留实际用到的快照。已有审批和限额逻辑照常执行 |

选择同一条链验证三类应用，可以直接观察复用发生在哪一层。**复用的是来源契约、标准明细与有相同语义的计算。** 对账要比较独立输入，风控要考虑决策时可见性，运营要考虑统计口径和账期。这三种约束分别由应用持有。

## 2. 事实来源与接入点

| 事实 | 权威提供者 | 试点接入要求 |
| --- | --- | --- |
| 订单状态、预期实付与应扣 | 提现服务 | 从已提交的状态和订单金额快照取得。确认完成时间须有独立字段或源事件，历史缺失明确标识 |
| 实际扣账、预占、释放、费用和退款 | 账务系统 | 采已提交的权威记录，校验角色、币种及版本。业务订单成功不能代替账务确认 |
| 渠道真实执行 | 渠道文件或独立枚举接口 | 保留渠道交易 ID 和参照业务号。包含两条真实执行时两条都保留。回调可作为观察证据 |
| 审批中的资金敞口 | 风控与资金服务 | 已完成实付的 24h 特征用于影子评估。审批限额或持有中的预留按其自身事务和口径运行 |

采集前对一笔合成提现分别验证 `withdrawal_id`、`request_id`、`ledger_business_ref` 和 `provider_tx_key`。前两个分别标识订单和业务请求。后两个是不同系统的记录身份，须按实际执行语义显式关联。对账规则与取值来源可参见[逐线数据契约](../../labs/financial-data-platform/architecture/data-flow-contracts.md)。

## 3. 分层与所有权

```mermaid
flowchart LR
  W["提现业务事实"] --> I["采集与归档"]
  L["资金系统｜实际动账"] --> I
  X["托管方独立导出或查询"] --> I
  I --> O["ODS｜原始证据与来源位置"]
  O --> D["DWD｜按事实粒度标准化"]
  D --> R["对账｜逐笔匹配与差异工单"]
  D --> M["DWS｜公开口径的可加汇总"]
  M --> B["运营服务｜带口径版本的报表"]
  D --> F["特征计算｜窗口与发布"]
  F --> FQ["Feature Serving｜Current / History"]
  FQ --> K["风控｜Feature Factor / CEL / Decision"]
```

- **业务与资金系统**持有订单、余额、限额、预占、过账及资金动作的最终写入权。数据平台停机时，采集可以积压，业务操作仍按原有契约执行。
- **数据平台**负责输入覆盖、格式映射、事件身份、质量检查、数据版本和特征服务。
- **对账模块**持有 Run、匹配关系、差异案件和处理记录。对账结果可作为资金部门调查材料，处理动作走现有业务修复入口。第一期只有读、比对、工单和重核。
- **风控系统**持有因子解析、规则及策略、决策证据。Feature 是数据平台提供的数据，Factor 是引擎的取值方式。实时/近线由业务事件或请求触发，离线由评估任务触发。特征更新负责数据发布，业务评估保持独立。
- **经营指标**由业务负责人签署口径，数据团队维护计算。清算、支付、卡和银行有各自的事实粒度。跨域公共资金活动视图只接受带来源白名单的映射。

## 4. 接入、事件协议和历史切点

### 4.1 首期实际采集方式

| 来源 | 默认接入 | 权限和完成条件 |
| --- | --- | --- |
| 提现单 | PostgreSQL 提现白名单表的受控快照 + 增量 CDC。Go 规范化小服务只消费允许字段。在数据团队信任域外有敏感列的源表，使用同事务专用脱敏 Outbox 或受控投影表再采集 | 数据库负责人确认复制开销、身份权限、快照与日志衔接。只接同一条真实路由及明确的源表 |
| 实际动账 | 优先复用权威资金系统的已提交事件或正式导出。对接方若只能提供权威记录 CDC，先做同样的白名单适配 | 按账务 operation ID/业务引用出具独立对照。验证一笔、拆分、退款及内部转账的区别。单据状态只作为核对一侧 |
| 托管方 | Collector 读取该托管账户的官方独立导出。稳定分页和查询时间语义确认后自动拉取；分页一致性无法证明就保留人工导入为账期的输入 | 原文加密归档，文件/页校验与规范化按不同权限。业务处理收到的 webhook 作为实时信号，不用于证明外部全集 |

CDC 与 Outbox 解决不同问题。CDC 记录已提交行变化，业务语义由明确映射补足。需要在事务中记录“资金已过账”“提现已完成”这类稳定领域事件时，通过同事务写 Outbox 再异步发布。现有执行消息照常消费。若业务团队选择在提现完成条件更新中加 Outbox，则事务内只改订单并写 Outbox，业务外部调用保留原顺序及独立重试。记录以固定事实键幂等，消息发送失败由 relay 重试。AWS 的模式也把消费去重列为独立条件。[Transactional Outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

渠道 Collector 只调用可独立枚举账户交易的读取接口，固定账号、资产、方向和账期。业务完成日与渠道创建日可能相差数天，必须验证跨期扫描、续页和结束条件。按页保留原始证据，核对稳定游标、最终页和独立控制总数。只有分页结果而缺少完备性证据时，保留观察结果，账期等待确认。

| 试点字段 | 取数规则 |
| --- | --- |
| 业务单键和关联键 | 源系统标识与提现单 ID 组成订单键。业务请求号连接执行及账务引用，入库前校验作用域及同一账户 |
| 内部客户应扣与外部应付 | 优先按已持久化订单金额快照的源扣款和预期出款金额 处理。保留源资产、目标资产及客户费用。冻结款和最终扣款是不同角色 |
| 实际账务扣减 | 用权威动账 ID、业务引用、账户及资金变动角色，区分待结算与可用余额记录。历史没有单独费用分录时，校核可证的总扣额，费用语义以订单为证据 |
| 订单完成时间 | 优先取平台已验证回调事实中的渠道完成时间，并在相同事务中持久化到独立事件或表字段。现有单表版本缺失该值时，CDC 只可证明状态已变更及可知时间。新增确认时间记录可独立上线。写入先校验层级与单位，按可信首次完成时间留历史与后续修订。保留历史缺口，避免把渠道对账导出导入当作平台侧独立事实 |
| 实际托管侧金额和完成时间 | 渠道交易标识、客户引用、资产、实付金额及完成时间来自独立导出或列表。费用按渠道列单独保存 |

### 4.2 规范化事件

| 字段 | 类型和约束 |
| --- | --- |
| `event_id` | 稳定字符串。相同事实重投必须相同。CDC 从连接器可稳定复现的源位置及行序号派生，Outbox 使用事务内保存的 ID。全量快照另有固定快照身份 |
| `event_type` / `schema_id` | 分别表示业务类型与协议结构。例 `withdrawal.order.changed` + `schema_id`。CI 检查兼容，语义改变用新数据集版本 |
| `source` / `source_scope` | 生产者类型和隔离来源，如不同渠道商户账户。采用非敏感注册别名 |
| `entity_type` / `entity_id` | 显式实体类型及源身份字符串。保留已有业务主键；禁止把外部标识和链上哈希强制转换为整数 |
| `source_record_id` / `source_revision` | 同一来源同一记录的稳定身份与可排序版本。映射时验证时间/序号的单位和单调性。CDC 的日志位置是捕获位置，不能自动充当跨域统一业务版本 |
| `occurred_at` / `observed_at` / `ingested_at` | 业务实际发生、采集器收到、平台落地的时间。采用 UTC 型别。只有观测时间可知时标记时间来源，不能反写成权威业务时间 |
| `payload` / `content_hash` | Protobuf 类型化负载。哈希基于规范化字段序列和 schema，排除重试时间等非语义字段。相同身份异内容应隔离并报警 |

首期按来源组织原始流，提现按来源域及提现 ID 分区，动账按权威 operation ID，托管方文件/分页由 Collector 批次管理。聚合阶段才按 `account_key + asset_id` 重新分区。业务时间与排序序号独立。UUID v7 可以当已保存的事件 ID，UUID v5 可以用于有稳定输入的派生身份。不能借 UUID 排序推断不同来源的因果关系。[RFC 9562](https://www.rfc-editor.org/rfc/rfc9562.html)

数据库变更采集必须在数据库侧先确认字段边界。CDC 的列筛选可用于减少数据传输，敏感字段隔离使用源端专用表和访问权限。CDC 初次接入使用连接器支持的一致快照与对应开始位置。回算输入至少固定 `snapshot_id + source fence`，增量从边界之后接起。压测前检查 WAL/复制槽滞留报警、快照压垮主库的风险和恢复位点。接入因权限受限改用业务导出时，必须保存导出截止位点或覆盖标记；仅有更新时间、分页和最大 ID 时，该结果只标为观测样本。[PostgreSQL publication 列筛选](https://www.postgresql.org/docs/current/logical-replication-col-lists.html)

### 4.3 写入、重放和发布协议

1. **落原文**。Kafka Topic/partition 按连续消费进度切小批，保存本批起止位置、实际记录数及内容哈希。压实或存在事务标记时按消费位置与记录清单验证，offset 数值有跳跃并不必然丢数据。外部文件用供方来源、文件版本和原文内容哈希独立标识。对象采用不可变按版本定位，暂存对象可以清理。
2. **登记与续跑**。PostgreSQL 对 `run_key` 加唯一约束，先登记输入指纹。相同 key、相同内容恢复阶段。相同 key、不同内容进入冲突。Kafka 消费位点只推进到已经完成原文提交与登记的连续边界。重平衡后从持久位置恢复，剩余批次由任务账继续推进。
3. **标准化装载**。生成去重后可复现的 `normalized_id`，重复落地允许出现物理行，查询必须按该身份规约。版本冲突需阻断受影响分片的可用性。装载完成后从目标查询实际逻辑行和控制总数，与预期清单对比，成功后才标记数据集版本可用。
4. **快照发布**。消费者按已发布 Run/数据版本读取。批处理先落 immutable revision，再由 PostgreSQL 用当前代数/租约令牌切换可见指针。对象写入成功但数据库未提交，只会留下未发布数据。过期 Worker 不得在新 Worker 后发布旧结果。
5. **版本隔离回填**。历史重算默认写新 Run 和历史修订。查询者显式选择重述版本。Current 由单一发布者按 `(as_of, revision)` 条件推进，历史回填只转换通过后的同窗新修订。Redis 启用后做带完整 envelope 的版本化原子写，重试不叠加。
6. **坏数据有账可查**。原文保留，隔离记录保存定位位置、错误码、映射版本、所属业务范围。可以继续接收其他数据，受影响范围的对账和特征标记覆盖不全。修复后通过独立 Run 重放。

Flink Checkpoint 保护计算状态。若 S4 使用 Kafka 事务型 Sink，消费者按 `read_committed` 读取。ClickHouse/Redis 仍按上述身份、版本与发布边界处理重试，不能以 Kafka 的语义替代外部存储一致性。[Flink 容错](https://nightlies.apache.org/flink/flink-docs-stable/docs/learn-flink/fault_tolerance/) · [Kafka 设计](https://kafka.apache.org/40/design/design/)

## 5. 库表设计和计算样例

### 5.1 表粒度和关联

| 层与表 | 一行代表什么及业务键 | 关键字段 |
| --- | --- | --- |
| ODS `raw_capture_manifest`（PG + S3） | 一段连续消费进度、一次快照或一个外部文件版本。键 `source_scope + capture_key` | `contract_version, topic/partition/offset_range, source_fence, object_version, content_sha256, row_count, coverage, captured_at` |
| DIM `dim_asset_mapping` | 一份源资产映射在某个有效期的版本。键 `source_scope + asset_code + valid_from` | `asset_id, network, precision, valid_to, mapping_version`，托管 coin key、平台币种和链上资产映射分别保存 |
| DWD `dwd_withdrawal_revision_v1` | 一个提现订单的一版状态。键 `source_scope + withdrawal_id + revision` | 订单、请求、账户、费用语义、渠道引用、完成时间及来源 |
| DWD `dwd_ledger_movement_v1` | 一个权威动账记录的一版。键 `ledger_scope + movement_id + revision` | `operation_id, business_ref, account_key, asset_id, entry_role, signed_delta, book_state, booked_at, reversal_of`。有复式账时另保留 Journal/Posting 标识 |
| DWD `dwd_custody_transfer_v1` | 一笔托管执行在一个修订版。键 `provider_scope + provider_tx_key + revision` | `provider_client_ref, network, asset_id, direction, execution_state, transferred_amount, network_fee, fee_asset_id, reported_at, tx_hash, source_manifest_id` |
| DWD `dwd_reference_link_v1` | 一个可证明的跨系统引用关系 | `left_type, left_key, right_type, right_key, relation, evidence_ref, mapping_version`，存双向查询条件 |
| DWS `dws_withdrawal_daily_v1` | 所选统计范围、日期、资产和版本的一组汇总 | `scope, date, asset_id, metric_version, count, amount, build_run_id` |
| DWS `feature_withdrawal_24h_history_v1` | 一个账户和资产在一个计算点的一个修订 | `feature_set_version, account_key, asset_id, window_start, as_of, input_fence, revision, source_run_id, available_at, coverage, count, amount_minor` |
| Serving `feature_withdrawal_24h_current` | 每个特征集版本、账户、资产的当前已发布结果 | 复用 History 结构，键不包含窗口起止。保留指向原历史快照的引用 |
| ADS `ads_withdrawal_daily_v1` | 授权范围内的运营视图 | 选择已发布的 DWS，返回 `as_of, metric_version, coverage`，支持按固定维度下钻 |

`request_id` 用于把内部记录连接起来，外部一侧优先用 `(provider_scope, provider_tx_key)`，结合渠道返回的客户引用做交叉校验。链上替换前后的哈希会变化，部分链同一交易还会有多笔转移。哈希可作为证据，一期不将其作为跨系统唯一键。资产精度按版本化映射强校验。金额内部使用精确十进制，RPC 给 CEL 的金额使用资产最小单位整数并检查溢出。源金额或汇总超出精度预算时阻止发布相应结果。USD 折算推迟至有明确取价时点、版本和舍入约定的阶段。

### 5.2 核心建表示例

下列 DDL 定义了试点的两个关键写入边界。账务和渠道两张 DWD 按上表的事实粒度沿用相同版本、证据及装载字段。具体分区大小和副本由 S0 测量决定。

```sql
-- PostgreSQL。将清单、校验与存储完成的发布权分开。
CREATE TABLE data_run (
  run_id uuid PRIMARY KEY,
  dataset text NOT NULL CHECK (dataset <> ''),
  run_key text NOT NULL CHECK (run_key <> ''),
  input_sha256 text NOT NULL CHECK (input_sha256 ~ '^[0-9a-f]{64}$'),
  input_manifest jsonb NOT NULL,
  logic_version text NOT NULL CHECK (logic_version <> ''),
  status text NOT NULL DEFAULT 'registered'
    CHECK (status IN ('registered','running','validated','published','failed','quarantined')),
  attempt integer NOT NULL DEFAULT 0 CHECK (attempt >= 0),
  fence bigint NOT NULL DEFAULT 0 CHECK (fence >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (dataset, run_key)
);

CREATE TABLE dataset_publication (
  dataset text NOT NULL,
  scope_key text NOT NULL,
  generation bigint NOT NULL CHECK (generation > 0),
  run_id uuid NOT NULL REFERENCES data_run(run_id),
  published_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (dataset, scope_key)
);
```

发布事务按唯一数据集和范围锁定指针，用 `generation` 比较旧值，并校验工作者持有当前 `fence`、Run 已通过校验且其数据范围与发布目标一致。该事务写指针与 Run 状态。生产实现增加发布历史表或在审计表保存指针每次变更，同时记录重建与回滚的 Run ID。只从前一可用指针回滚，历史对象按保留策略可读。重复调用返回已发布版本。

```sql
-- ClickHouse。保留历史和重复写入的证据。
CREATE TABLE dwd_withdrawal_revision_v1
(
  source_scope LowCardinality(String),
  withdrawal_id String,
  request_id String,
  account_key String,
  source_asset_id LowCardinality(String),
  payout_asset_id LowCardinality(String),
  source_debit_expected Nullable(Decimal(38, 18)),
  payout_amount Nullable(Decimal(38, 18)),
  status LowCardinality(String),
  completed_at Nullable(DateTime64(3, 'UTC')),
  source_version UInt64,
  source_sequence UInt32,
  event_id String,
  content_hash FixedString(64),
  input_manifest_id UUID,
  first_observed_at DateTime64(3, 'UTC'),
  ingested_at DateTime64(3, 'UTC')
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(first_observed_at)
ORDER BY (source_scope, withdrawal_id, source_version, source_sequence, event_id);
```

`source_debit_expected` 是业务单中的应扣数，实际扣账读账务记录。未完成没有 `completed_at`，旧数据缺少明确实付金额时允许空值并使用原因码。记录删除需要显式 tombstone 并参与取最新版本，禁止用删除旧历史模拟撤销。初期用固定查询在冻结输入里取每个业务键最新版本；数据量大后再物化 Current。增量 MV 只感知插入块，后台合并源表不会修复已累加的结果。[ClickHouse 增量视图](https://clickhouse.com/docs/concepts/features/materialized-views/incremental-materialized-view)

```sql
-- 输入是已冻结且验过冲突的清单集合。时间过滤在取最新版本之后。
WITH ranked AS
(
  SELECT *,
    row_number() OVER (
      PARTITION BY source_scope, withdrawal_id
      ORDER BY source_version DESC, source_sequence DESC, event_id DESC
    ) AS rn
  FROM dwd_withdrawal_revision_v1
  WHERE source_scope = {scope:String}
    AND input_manifest_id IN {manifests:Array(UUID)}
)
SELECT payout_asset_id, count() AS withdrawal_count, sum(payout_amount) AS paid_amount
FROM ranked
WHERE rn = 1
  AND status = 'completed'
  AND completed_at >= {start:DateTime64(3)}
  AND completed_at < {end:DateTime64(3)}
  AND payout_amount IS NOT NULL
GROUP BY payout_asset_id;
```

发布前还要统计不可解析金额、冲突版本和映射缺失数。以上 SQL 排除这些行属于防御条件，覆盖未通过时不能显示成正常日报。按日可加总实付金额和笔数；比率以汇总后的分子分母计算；余额取同一截止点快照，不按时间求和。

### 5.3 数仓按业务扩展的矩阵

| 扩展域 | 接入最小业务粒度 | 可共享的部分 | 领域特有的检查 |
| --- | --- | --- | --- |
| 收单 | 实际 Payment、Refund、独立渠道交易及清算明细 | 金额/资产标准、事件与历史版本、渠道接入 | 重复收款、退款和拒付分别保留，渠道交易、结算和银行回款分开核对 |
| 企业卡 | 授权、撤销、清算、退款、拒付各自的事件粒度 | 账户/卡引用、事件时间、版本、采集完成判定 | 一次授权可对应多笔清算，授权金额不能与清算额合计当实付 |
| 入金 | 银行/链上实际收款、认领关系、账务入账 | 资金活动公共投影、关联记录、异常工单 | 到账、认领和入账分开。一笔来款可以拆分认领，核对分配总额 |
| 交易及账务 | 成交、费用、资金引擎 journal/posting、余额快照 | 汇总、证据、版本与运行协议 | 按账簿、币种、分录角色核对，资金账户余额由账务系统提供 |

通用平台用统一 Event Envelope、版本、运行审计和特征查询协议。DWD 按事实性质分表，DWS 按可复用主体与计算口径分组。支持多个窗口时，窗口语义先注册，再依据保留、访问和更新负载决定表布局。滚动 24h 与自然日各有明确的边界。

## 6. 对账的执行与差异闭环

### 6.1 对账规则由左右侧量纲推导

| 核对边 | 左侧 | 右侧 | 匹配/比较 |
| --- | --- | --- | --- |
| R01 业务 ↔ 托管 | 平台订单和实际渠道引用 | 独立的渠道导出或全量列表 | 有稳定渠道 ID 优先匹配。客户引用用于补充关联，两个候选为 `AMBIGUOUS`。实付金额、资产、方向、状态比较 |
| R02 业务 ↔ 账务 | 订单的应扣与费用模型 | 同一业务引用下权威扣账与释放记录 | 支持该场景规定的 1:N。先按 `entry_role` 汇总并校验必需角色，再逐币种比对，避免对明细 JOIN 后把本金乘上分录数 |
| R03 渠道回款 ↔ 账务/银行 | 外部结算报告及批次净额 | 内部渠道应收结转和银行贷记 | 属于收单结算的扩展。关联合同、商户渠道账户、结算引用、账期与币种。交易支付服务无需拥有渠道回款状态 |

R01 要靠独立的外部全集发现渠道多扣。先用渠道导出或经验证的列表取到外部侧，再用单笔查单补充证据。实际接入时验证权限、导出账期、分页稳定性和修订约定。

R03 的独立性可参考 Stripe 的 payout reconciliation，通过结算明细解释回款。该报表是否可逐笔关联取决于 payout 类型和可用数据。这里借用的是证据模型，匹配规则仍按所接渠道签署。[Stripe Payout Reconciliation](https://docs.stripe.com/reports/payout-reconciliation)

### 6.2 Run 如何证明数据到齐

1. 选择 `scope + rule_version + period_start + period_end`。明确哪一方的事件时间锚定账期，跨日记录查相邻周期做候选。试点 R01 以渠道完成时间锚定并单列平台侧到期未确认，R02 以业务应扣到期范围为左侧输入，右侧在资金约定允许的时间差内查找。渠道回款扩域则使用报告结算日。
2. 固定左右输入清单。外部记录分页完整、无循环、无缺页，记录数及按资产总额与独立控制总数对比。分页没有稳定视图时，使用权威文件或与外部独立控制汇总核验。内部使用同一冻结周期的独立源侧统计与业务引用样本。
3. 运行逐笔、汇总和覆盖检查。实时未到齐为 `PENDING`，超过容忍时间发出观测差异。任一侧覆盖证明失败，本轮为 `INCOMPLETE`，不能盖章通过。两个系统都漏同一笔时，独立控制总数必须能揭示缺口。
4. 保持结果版本。Run 的自然身份由规则、范围、账期及左右输入指纹构成。相同输入重复执行复用结果。新账单或更正触发修订，关联旧 Run。差异状态从 `open → investigating → resolved → verified`，处理人、证据、业务修复引用保留。已匹配记录存在外部更正时，新版本可重新产生差异。
5. 分清 Job 完成与财务结果。`run_status=done` 只表示检查执行完成。另记 `coverage_status` 和 `match_status`。只有输入完整、重要差异均已解决并经复核的 Run 可以进入账期确认。

R01 实现按同一版本的匹配键先统计左右候选数。超过预期基数的键进入歧义集合，从单笔匹配中排除。用剩余键做全外连接区分左缺、右缺和字段不符，按资产保持金额控制总数。R02 先聚合并校验账务角色，再与业务单连接。源两边的独立计数与明细分别冻结，核对 SQL 不能用一侧的过滤结果同时生成两份输入。

建议 PostgreSQL 持有 `recon_run(id, scope, period, rule_version, left_run_id, right_run_id, coverage_status, execution_status)`，对输入组合做唯一约束。`recon_case(scope, rule_key, subject_key, discrepancy_type)` 管当前处置，唯一键以稳定业务问题为边界。`recon_case_occurrence(case_id, run_id, left_ref, right_ref, mismatch_values)` 保存各次运行的证据。`recon_case_event(case_id, seq, actor, from_state, to_state, evidence_ref)` 保存操作历史。ClickHouse 保存批量明细，可由 Run 验证后按权限读取。关闭工单不改历史财务事实。

## 7. 指标与特征怎样共用数据

### 7.1 第一期指标目录

| 口径及版本 | 数据和过滤 | 使用者 |
| --- | --- | --- |
| `withdrawal.external.paid_amount@1` | 试点订单已确认对外实付，取冻结版本的目标金额，按原资产汇总。统计时间用有证据的首次渠道完成时间。兼容已有订单状态推进到内部收敛，日期和金额按修订约定处理。若历史无法取得可验证的完成时间，该样本在完成时间指标中标为缺口 | 运营、已完成订单的风控特征 |
| `withdrawal.external.paid_count@1` | 同样口径，按试点业务单身份去重计数 | 运营、风控 |
| `withdrawal.ledger.debited_amount@1` | 权威账务动账，按角色与方向聚合实际扣账，并区分释放与独立冲正 | 资金调查、对账 |
| `withdrawal.approval_exposure` | 保持当前审批语义，含已完成/处理中/审批预留并有防重复口径 | 现有审批系统继续提供 |

每条目录记录 `owner, definition_revision, dataset_revision, grain, measure, inclusion/exclusion, time_axis, timezone, asset policy, null policy, correction policy, test_fixture`，以 Git 中声明和审核后的 SQL 为一期真源。自然日报取 `[start,end)`，日切由业务配置，UTC 存储。首期在一个 `data-service` 内划分 `ingest, catalog, normalize, publish, serving` 包，批任务以固定 SQL 和代码调用。接入 Worker 与查询服务分别运行，使用不同身份与资源预算。对账模块保留自己的工单库和服务边界，试点可在数据服务同仓独立包实现。等到稳定出现许多看板需要动态选维度、复用跨表连接后评估语义层。MetricFlow 提供实体关系和指标查询模型，落地前单独验证 ClickHouse adapter 的覆盖范围。[dbt MetricFlow](https://docs.getdbt.com/docs/build/about-metricflow)

### 7.2 特征定义、查询与证据

```yaml
set: account_external_withdrawal
version: 1
subject_keys: [account_key, asset_id]
features:
  - {key: paid_count_24h, type: int64}
  - {key: paid_amount_minor_24h, type: int64}
definition:
  metrics: [withdrawal.external.paid_count@1, withdrawal.external.paid_amount@1]
  window: "(as_of-24h, as_of]"
  timeline: completion_time
  materialize_every: 1m
  missing_policy: require_covered_subject
  revision: immutable
```

`as_of` 是分钟级采样的业务窗口端点。业务请求在 12:10:20 到达，可以读取窗口结束在 12:10:00 的已发布结果。响应明确 20 秒的时间差，按本 Feature 约定校验。没有新事件时窗口仍前进，过期事件会自然退出。第一期批计算显式用 `as_of`，不能用任务启动时间。分钟级窗口不承诺任意秒精确，评估语义如要求请求时刻精确到秒，后续单独实现边缘补算或流式计算，定义独立版本。

沿用实验环境的批量读取接口，生产传输冻结以下字段：

| 查询 | 输入 | 输出与执行约束 |
| --- | --- | --- |
| `BatchGetLatestBefore` | `request_id, subject[], feature_ref[], cutoff, max_age` | 读取满足窗口约束且在调用时已发布的快照。超出 `max_age` 返回 `STALE`。正常在线读取直接命中小结果存储 |
| `BatchGetAt` | 同一 Subject/FeatureRef，加 `as_of`，可选 `input_run_id` | 历史重算和对比使用冻结修订。离线按任务批量取数，避免逐请求 RPC 放大 |
| 决策历史查询 | `evaluation_id` | 风控直接取评估时的证据，包括最终采用的值和 `snapshot_id`。审计走原读取结果，不从 Current 反推 |

统一返回 `value, status, window_start/end, as_of, revision, snapshot_id, source_run_id, available_at, input_fence`。Current 的可见性以持久指针发布为准。审计重放以已保存的 `snapshot_id` 为精确依据；按时间检索历史版本还要约束可用时间和发布代数，防止补算数据进入更早的请求。首次查询返回本次实际读到的发布代数，评估侧随快照一并持久化。Feast 的在线/历史读取和点时查询，及 Chronon 的 snapshot/temporal 模型，可以作为设计参照。[Feast 点时查询](https://docs.feast.dev/getting-started/concepts/point-in-time-joins) · [Chronon GroupBy](https://docs.chronon.ai/authoring_features/GroupBy.html)

当账户已纳入且该窗口完整，确认为无提现时返回 `READY + 0`。未纳入、数据缺口、过期分别返回 `MISSING / INCOMPLETE / STALE`，存储或超时为 `UNAVAILABLE`。影子期只记录这些状态及命中差异，业务照常走现有审批。正式使用前由风控负责人给每个 Event 决定回退策略，避免缺失值被 CEL 当正常值。本次请求金额入参走 Value Factor，历史已发生提现走 Feature Factor，强一致资金可用额度仍由业务系统裁决。

### 7.3 一笔交易的验收数据

以下为虚构样例。提现 W1 的订单声明实付 100、应扣 102，渠道确认实付 100，账务分录或账务变动按角色记录本金 100、客户手续费 2。三者使用同一资产。

- 在 12:01，平台已经记录渠道成功，实际账务收敛尚未被观测。R01 可以匹配，R02 仍在等待。运营的渠道确认实付可先增加 100，实际扣账指标单独更新。
- 在 12:03，权威账务事件补齐。R02 核对预期应扣 102 与实际总扣 102，避免把预占、释放和最终扣减同算。R01/R02 的结果均能打开原始记录。
- 假设 12:20 收到一条有效更正，12:21 发布 12:10 窗口的第二个修订。12:10 的评估继续读它当时存下的第一版，历史重述可以显式查看第二版。
- 重投 W1 的同一个源事件，日报还是 1 笔、金额 100。再录入外部侧另一笔真实付款，R01 应提示渠道多单或歧义，不能把两条真实渠道记录去重。

## 8. 技术选择和引入条件

| 需要解决的事 | 首期选择 | 何时追加能力 |
| --- | --- | --- |
| 接收与重放 | 现有 Kafka 与 PostgreSQL，CDC/Outbox 按源接入，S3 存原文与清单 | 多领域共享前统一 Schema Registry、兼容检查和 Topic 权限。首期也要使用版本化 Protobuf 与校验 |
| 明细和定时计算 | ClickHouse，Go 小批采集和固定的批任务 | 相同口径、相同输入在批侧完成正确性验证后，再引入 Flink 影子计算 |
| 风控小结果 | PostgreSQL 持有试点 Current 指针与小结果，ClickHouse 存 History | 命中延迟或并发达不到预算时引 Redis。Redis 故障返回明确状态，恢复从已发布结果回灌 |
| 工作流 | 已有调度能传固定窗口时先复用。对账有外部拉取、可恢复等待、审批及重试时，使用已有 Temporal，缺失时才评估新增 | Temporal 使用稳定 `workflow_id` 处理同账期，Activity 仍需要幂等。多张表形成依赖、需要范围回填时再引入 Airflow |
| 治理与分析 | Git 口径目录、SQL、轻量看板、Run 血缘 | 有多个消费团队及治理工作量后评估 dbt/目录平台。训练样本、点时 Join 和复杂特征达到规模后做 Feast 或 Chronon 选型 |
| 冷数据 | S3 版本化对象、权限隔离和生命周期 | 多引擎共享冷数据、元数据规模和回收问题凸显后再评估 Iceberg |

Temporal 调度与 Airflow 均可传入固定账期。相同账期从 API、补跑或调度触发时，仍由 `data_run` 的唯一约束归并。Temporal 重试按 Activity 契约执行，Airflow DAG 的运行成功也不能代替业务校验通过。[Temporal Schedule](https://docs.temporal.io/schedule) · [Temporal Activities](https://docs.temporal.io/activities) · [Airflow Dag Runs](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html)

对账完整性参考 Stripe 对清算过程的时效、资金平衡和输入覆盖检查，以及 Uber 使用历史校验、影子流量和分步切换的迁移实践。借鉴的是验证方式与回滚路径，业务明细和账务继续按本系统边界建模。[Stripe Ledger](https://stripe.com/blog/ledger-stripe-system-for-tracking-and-validating-money-movement) · [Uber LedgerStore 迁移](https://www.uber.com/us/en/blog/migrating-from-dynamodb-to-ledgerstore/)

## 9. 规模、SLO、观测和恢复

S0 用脱敏统计采集每源均值/峰值/变更放大、事件大小、独立主体数与热点比例、最长渠道迟到、消费者查询并发及现行日报完成时间。计算预算用实际测量代入：Kafka 初算容量 = 平均每秒记录数 × 压缩后平均记录大小 ×保留秒数 × 副本数。ClickHouse 用真实压缩样本估算，另计历史修订、副本、合并临时空间和回算。滚动状态估算用活跃账户资产组合 × 每键保留状态，单独压测最热 key 和积压恢复。历史重算和 BI 分配独立资源池。

| 指标 | 试点目标和测量方式 | 超限处理 |
| --- | --- | --- |
| 数据进入可查询状态 | 首期增量路径 P95 ≤ 60 秒，从源已提交到对应 DWD 版本可读。渠道文件用实际可取时间单列 | 降为过期，保留 last-good 版本及覆盖状态，检查各段进度 |
| 在线小结果查询 | 试点同区、受控批大小下 P95 ≤ 20ms，至少同时报告 P99、错误率、覆盖率 | 终止超时调用，按显式结果状态交给风控。在线路径不动态发大 SQL |
| 24h 影子特征新鲜度 | 分钟快照建议 <= 2 分钟，窗口端点、业务数据截止和查询延迟分别测量 | 暂停发布有缺口的范围，重算受影响窗口，恢复后逐步切流 |
| 日切核对 | 双侧输入具备覆盖凭证后 15 分钟内给出试点结果；分开监控等待渠道和计算耗时 | 超过截止进入告警/复核，Run 保持未闭合 |
| 恢复 | 试点要求以压测确认“峰值中断 15 分钟后，恢复可在 30 分钟内消除积压”的能力 | 优先保障在线与接入任务，限制批量重算；按恢复压测调整并行度 |

日志以 `event_id / source_scope / run_id / evaluation_id` 定位，监控检查上游延迟、积压、隔离率、重复/冲突、对账未闭合金额、快照缺失/过期率和发布错误。告警按范围聚合，避免把账户 ID 直接做高基数监控标签。RBAC 分离原文读取、数据发布、工单处理与风控策略发布。原始提现地址、KYC、卡敏感字段按业务必要性在接入前最小化，分别设置密钥、访问审计及生命周期。上线前由合规确定保存时间与对象锁适用范围。[S3 条件写入](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)

## 10. 实施节奏与完成门槛

```text
S0 来源、账期和金额契约
  → S1 可靠采集与 DWD
      → S2 对账 Run / 差异闭环
      → S3 运营指标 / 特征读取 / 影子策略
          → S4 低延迟流式计算与批流比对
S2 + S3 验收后 → S5 逐个拓展支付、卡、入金等业务域
```

| 阶段与建议 PR | 实现触点 | 完成证据与回滚 |
| --- | --- | --- |
| S0 / 口径与样本 | 固定一个真实路由、源到 DWD 字段表、白名单、业务金额/费用和账期。用源团队提供的脱敏测试样本签字 | 由业务、资金、渠道负责人签署同一笔成功、一笔失败退款、一笔在途和一笔金额修订。没有独立渠道覆盖时，交付内部对账与已知单查证，外部完成标志保留待验 |
| S1 / 接入与标准化 | 创建清单表、DWD 和数据任务。先用沙箱快照和增量接齐。发布受控读取权限 | 重启、乱序、重复、快照切换与坏数据均验收。回滚停止新增消费者，保留已归档的来源和安全位点 |
| S2 / 对账应用 | 实现 R01/R02 SQL、覆盖检查、工单 API 和权限。人工审核与业务修复沿用既有审批入口 | 可复核完整执行一次日切。制造漏页、双方漏单、同金额异对象、重复回调及外部更正。回滚停报新结果并恢复上一已批准 Run |
| S3 / 运营与风控数据服务 | 固定两条指标 SQL；批量 Feature API、Version History/Current + 已有引擎绑定 | 运营汇总与明细相符。风控保存快照证据并证明缺失/过期路径。先影子运行，回滚通过策略版本指针和 Feature 来源开关 |
| S4 / Flink Shadow | 只有指标/特征新鲜度确有需求才启动。分账户与资产聚合，设 watermark、迟到分支、checkpoint 和修订。固定心跳或窗口触发 | 按同版本、同期限、同输入进度逐结果比对。重启、闲分区、迟到更正、状态 TTL、热点均过关。保留批侧权威，停止 Shadow 可独立回滚 |
| S5 / 扩域 | 新接一个业务域，复用平台协议并单独签署口径。分别发布 Producer、接入映射及应用结果 | 证明分表粒度与组合口径正确，旧来源、旧 API 和历史数据继续可读 |

建议按以下交付单元开工。目录是新项目或试点模块的建议落点，源服务接入时按第 2 节核对各自的事实边界。每个 PR 同时提交迁移源、协议与生成产物。

| 工作单元 | 实施文件与入口 |
| --- | --- |
| 输入契约 | `contracts/withdrawal/v1/` 管理样本、schema、时间和金额映射。提现源服务若增加 `provider_confirmed_at`，在经过状态条件更新的源事务中保存，并联同模型与字段迁移交付 |
| 数据接入 | `cmd/data-ingest` 启动只读连接器与 Collector。 `internal/ingest` 的入口接收 `CaptureSpec{scope, source, range, schema_version}`，返回 `ManifestRef`。 `internal/normalize` 读取 `ManifestRef`，生成已验证的 `DatasetRunRef` |
| 指标与对账 | `sql/withdrawal/v1/` 管理冻结输入的日报、R01 与 R02。 `cmd/data-job` 以 `run(window, rule_version, input_refs)` 为入口。既有 cron 工具只传范围，重试与幂等归业务 Run |
| 读服务 | `api/feature/v1` 扩充结果时间、修订与血缘，`internal/serving` 只读已发布结果。对账工单的 `GetRun`、`ListDifferences` 和 `RecordInvestigation` 分别查运行、差异与保存处置证据。首期对 BI 开白名单视图与固定维度 |

以下是进入评审前应准备的验收包。各项用固定身份和时间的合成样本在 Kind 或隔离开发环境运行。

| 场景 | 必须可观察的结果 |
| --- | --- |
| 业务本地事务回滚 | 无已提交业务事实输出；已提交但发送失败可重试 |
| Kafka 或 ClickHouse 已写成功，进程未保存进度就退出 | 可以重复接收。一个逻辑事实仅计一次，未验证 Run 不可见 |
| 同一 ID 同版本载荷不同 | 进入冲突记录，受影响范围阻断发布 |
| 完成先到，处理中后到 | 完成状态保留。补偿走独立的修订或反向动账语义 |
| 付款成功，账务尚未确认 | R01/R02 各有独立结果；日切不得因业务单成功而把账务标成匹配 |
| 两侧都漏同一笔或同金额错配 | 独立清单和关联键揭示差异 |
| 回算与增量在切点交叉 | 按冻结来源范围判断归属，无重复、无间隙 |
| 历史回算晚于线上请求、相同 as_of 重算 | 历史保留两个版本，对外当前值按发布顺序保护，旧评估可用初版证据解释 |
| 无交易、无覆盖、缓存失败分别出现 | 依次得到明确的 0、缺失或不完整、不可用 |
| 回放重跑或无新事件导致事件滑出 24 小时窗口 | 重跑指纹稳定，窗口按定义收缩。批流对账达到该口径允许的精度 |

实施入口是 S0 与 S1 的测试环境脚手架。可直接建立三类契约和合成数据，完成建表、规范化、去重、冻结输入和核对查询。接上真实来源前，确认三个接入条件：权威动账引用及其状态口径、确切完成时间的可得性、外部报表或分页覆盖证明。生产数据量、权威边界与选定路线对应的审计权限，属于上线前验证项。

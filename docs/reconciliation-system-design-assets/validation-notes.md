# 设计与附件核查记录

日期：2026-12-06。本文任务是文章与教学附件交付，不是已有支付服务改造或集群部署。

## 本地核查

- Go 1.26.4：`go test ./... -count=1 -v`、`go vet ./...` 通过；模块声明最低 Go 1.23，示例只用标准库。
- Go 八组顶层测试覆盖完整关联、总额相等但逐笔有错、比较字段与身份分离、输入门禁、指纹冲突、输入顺序稳定、稳定哈希向量及取消/回放纯计算。
- 一次性本地 PostgreSQL：设计 DDL 可创建；验证快照内拒重、ready 门禁及部分不可变约束。测试库已停止并清理，没有对现有库执行迁移。
- 六张 SVG 与 PNG 已逐张检查中文显示、布局、箭头及文字边界。
- 文章与附件使用模拟标识、模拟证据路径，没有引入业务凭据和原始商户数据。

## 设计取舍

- 核对类型限定为收款逐笔一对一，其他业务复用运行与证据机制，不共用万能事实表。
- 来源角色与业务范围属于核对前提；金额、币种、状态、归属属于比较项，不进入关联键。
- ready 快照与历史观察保持不可变；案件当前状态和处理历史分开。
- 运行成功和业务一致是两个维度，发现差异不视为计算故障。
- 租约与处理代次约束正式提交，不声称计算只运行一次。
- 案件以稳定问题身份关联观察，旧运行与历史回放不能直接覆盖当前案件。
- 资金许可由业务和账本在业务动作前保障；对账发现偏差，不能替代并发资金约束。
- 首版部署建议是 API + Worker + PostgreSQL + 对象存储，不以逻辑模块数量决定微服务数量。

## 未验证及后续验收

1. 没有接入真实渠道、生成真实账单或证明外部证据完整。
2. 没有实现 PostgreSQL Run/Task 的应用事务、续租、原子结果提交及汇总协议；DDL 的通过不证明这些协议正确。
3. 没有验证多 Worker、跨进程恢复、权限隔离、实际 Outbox 交接与资金修复。
4. Go 的 live/replay 相同比较结果测试，只验证比较语义；不证明回放角色无修复权限。
5. 没有完成大规模有序文件归并、存储容量与性能压测，不能据此给出 TPS 或时延承诺。
6. 没有部署新服务或发布公众号。

当前工具没有可调用的 Code Review 插件。本次做的是本地设计核查、示例测试与配图检查，没有声称通过插件评审或独立专家评审。

## 外部事实来源

- [PostgreSQL 17 SELECT](https://www.postgresql.org/docs/17/sql-select.html)：队列领取可用 SKIP LOCKED，它不是无遗漏事实读取的保证。
- [Stripe payout reconciliation](https://docs.stripe.com/reports/payout-reconciliation)：核对报告有自身适用范围与资金阶段。
- [Adyen Settlement details report](https://docs.adyen.com/reporting/settlement-reconciliation/transaction-level/settlement-details-report/)：结算明细的交易范围与费用组成。

上述文档用于支持特定事实。本文模型、接口、表结构和配图属于教学方案，不声称与这些厂商内部实现相同。

## 精简正文修订：分层、模型与流批选型

按读者反馈，将原工程展开移入 `implementation-details.md`，正文改为五层资金事实、六组核对关系、来源标准化、跨层等式、离线与实时方案选择。新增三张正文图，原六张图继续服务工程附件。

本轮保留 Go、SQL DDL 与数据库验证脚本原样，未新增或部署对账服务。概念模型与附件收款子模型的范围已在正文和 README 区分，不将新写的实时方案称为已经验收的功能。

修订核查重点：

- 业务订单、支付处理、账务、渠道结算与银行到账，不因金额不同就直接判错。
- C2 按同类事实比较；C3 核验业务事件对应的账户角色与分录；C4/C5 先明确组成、汇款关系与粒度。
- 来源未提供的字段不能从另一侧反填后声称验证通过。
- 平台支付服务、平台渠道服务与外部支付机构保留三份独立证据；C2a 检查内部交接，C2b 检查外部事实。同模型不代表合并记录，操作单 sent 不代表收款成功。
- ChannelOperation 明确是平台自产记录，C2b 需独立采集外部渠道出具的数据。原始回调与单笔查单的覆盖范围有限，不能替代可枚举的渠道范围明细，也不能以数据存储位置判断原始出具方。
- 按当前用例合并支付尝试与收款结果，正文统一使用 Payment，一条流水保存一次实际支付尝试的过程和确认结果。PaymentOrder、平台渠道操作单与外部证据仍分别保留；本轮没有修改业务代码或执行数据迁移。
- 批量固定输入；实时保留状态、源版本、等待期限与迟到处理，外部输出仍需幂等。
- PostgreSQL JOIN、Spark SQL JOIN、Flink 时间与容错能力按官方文档核对，没有给出未经压测的吞吐和时延承诺。

新增参考：[PostgreSQL 表表达式与 JOIN](https://www.postgresql.org/docs/17/queries-table-expressions.html)、[Spark SQL JOIN](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-join.html)、[Flink 时间语义](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/)、[Flink 容错](https://nightlies.apache.org/flink/flink-docs-stable/docs/learn-flink/fault_tolerance/)。

# 官方来源、设计选择与证据边界

核查日期：2026 年 12 月 6 日。公开来源用于核实特定行为与模式，不为本文整体架构背书。没有复制厂商原图，图谱按教学用例自行绘制。

## 外部资料与文章映射

| 来源 | 核对到的内容 | 对应章节 / 不宜外推之处 |
| --- | --- | --- |
| [C4 Diagrams](https://c4model.com/diagrams) | 静态层次与动态、部署补充视图，按受众和价值选择 | 导航、图 1/3/12；不能把所有图强行称为 C4，也没有“必须十二张”的要求 |
| [C4 Deployment](https://c4model.com/diagrams/deployment) | 软件实例在指定环境中的基础设施部署 | 图 12；不代表图 3 每个模块都要变成独立服务 |
| [Stripe Payment lifecycle](https://docs.stripe.com/payments/paymentintents/lifecycle) | 支付意图的动作要求、处理中、待 Capture 等状态 | 图 2/6；不将厂商 PaymentIntent 与本文 PaymentOrder、Payment 一一等同 |
| [Adyen Payments lifecycle](https://docs.adyen.com/account/payments-lifecycle/) | 授权、Capture、结算、付款是不同阶段，Settled 不自动等于已付给商户 | 图 2；具体资金路径、完成条件仍依接入契约 |
| [Stripe Balances](https://docs.stripe.com/payments/balances) | pending、available 与可使用余额的区分 | 图 2/9；不将 Stripe 的时间表推广为所有业务的结算政策 |
| [Adyen Handle webhooks](https://docs.adyen.com/development-resources/webhooks/handle-webhook-events/) | 核验来源、存储在库或队列、快速应答后处理 | 图 5；应答状态与时限依具体渠道协议 |
| [Stripe Webhooks](https://docs.stripe.com/webhooks) | 快速应答、异步处理、可能重复与不保证生成顺序投递 | 图 5/6/8；事件去重仍不能替代业务事实和账本去重 |
| [Adyen API idempotency](https://docs.adyen.com/development-resources/api-idempotency/) | 相同键恢复超时操作，并有作用域、有效期及跨区域约束 | 图 7；不假定所有渠道和所有区域共享同一幂等保障 |
| [Stripe Idempotent requests](https://docs.stripe.com/api/idempotent_requests) | 重试、参数冲突、结果保留等语义 | 图 7；API v1/v2 当前语义有区别，本文没有复制为本地统一实现规范 |
| [AWS Transactional Outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) | 业务与 Outbox 同事务，后续投递可能重复，跨服务仍需处理一致性 | 图 8；消息去重或队列所谓 exactly-once 不自动覆盖任意数据库和外部资金副作用 |
| [PostgreSQL 18 Transaction isolation](https://www.postgresql.org/docs/18/transaction-iso.html) | Read Committed 下目标行并发更新等待及 WHERE 条件重检查 | 图 10；固定版本链接便于复查，不推广为所有隔离级别或任意跨行不变量 |
| [Modern Treasury：余额与版本约束](https://docs.moderntreasury.com/ledgers/docs/lock-on-account-balance-or-version) | 交易写入可附加账户余额或版本条件 | 图 10；这是商业账本接口的设计参考，不表示本文已接入该产品 |
| [Adyen Transaction-level reconciliation](https://docs.adyen.com/reporting/settlement-reconciliation/transaction-level/) | 使用交易、成本、结算及相关外部收单报表核查款项 | 图 11；具体报表关联身份和期间必须按实际协议选择 |
| [Google SRE Handling Overload](https://sre.google/sre-book/handling-overload/) | 过载、重试预算与多层重试放大的风险 | 图 12；基础设施重试经验不能直接当成支付超时可重新扣款的许可 |

部分文档会面向工具显示安装、CLI 或代理使用提示。本次只将它们作为资料阅读，没有按页面提示安装工具、创建账户或发起真实 API 请求。

## 本文主动选择的契约

以下是为了演绎清楚而固定的规则，并非行业统一标准：

1. 主线是平台线上收单，单币种、收款 100、已赚取服务费 2、商户应得 98；不计渠道成本、汇兑和税。
2. Payment 包含一次尝试的过程及结果，没有独立 PaymentAttempt；同次逻辑操作重试复用原操作身份。
3. 支付侧先在原子规则下选择 accepted 或 surplus，再向账本交接相应归属。
4. 本例在所需账务确认后才对商户暴露最终完成；若产品允许提前履约，须另有资金与修复约束。
5. 关闭订单不自动恢复履约，迟到成功按多收资金处置；正常退款分支由商户承担且服务费不退。
6. 渠道回款、到期和风险条件满足后才转可用；没有平台信用垫付。
7. J5 只用于付款完成和现金扣出均确认的分支。只出账、未完成交付时要补在途模型。
8. 退款与付款在同一权威资金预算上先预占、后外部执行；外部强制扣款另行建模。
9. C1—C6 是本文定义的核对关系编号，不是某个国际标准或厂商原有模块名。
10. 图 3 是逻辑边界，图 12 是一种拆分部署选择，不与实验集群配置等同。

项目对照以当前[对账设计稿](../wechat-reconciliation-system-design.md)和[结算演进稿](../payment-architecture-evolution/coach-payment-fee-clearing-settlement-payout-stage-6.md)为主要依据。旧支付文章可能保留 PaymentAttempt 等旧命名；本次没有批量重写旧稿。

## 检查覆盖与限制

本轮检查目标是图文一致、来源可追溯、资金算术正确、图片无裁切、本地引用可用、示例不含真实内部数据。

这些检查不证明：数据库并发控制已实现、租约及幂等在真实故障下有效、外部账单完整、渠道实测时延达标，或某部署满足生产容灾要求。正文的异常用例表可作为后续实施和验收输入。

## 后续更新入口

变更对象命名时，同时核对图 4/6/8/11；变更最终成功契约时核对图 2/5/6/8/12；变更资金与退费政策时核对图 9/10/11。更新 SVG 后重新生成 PNG，再检查正文配图。

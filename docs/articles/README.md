# 公众号文章索引

公众号正文、配图、随文代码与实验附件统一在本项目内维护。
此索引用于查找本地稿件；迁移不代表发表，也不改变各篇已有的线上状态。

后续新增正文直接写入本仓库 `docs/` 的相应主题目录，并在此添加索引。配图、生成脚本和随文实验一并纳入仓库，作为后续编辑与版本管理的主版本。外部临时目录只保留迁移入口。

## 架构师的商业思维与工程实践

**长期研究资料库**　《架构图别再乱画》和《架构师的商业思维与工程实践》两个系列共用 [AWS Whitepapers（亚马逊云科技白皮书）](https://docs.aws.amazon.com/whitepapers/)。选题时从业务问题出发，查找相关白皮书，提炼设计原则、适用条件与取舍。写作时链接到具体章节，区分原文结论、企业公开实践和文章中的教学推演。

- [架构师是怎么做抽象的？｜Stripe 之后的十个选题、用例推演与工程资料](wechat-architect-abstraction-series-plan.md)
- 01　[10 个研发、50 个需求，架构师怎么决定哪些系统不做？](../wechat-10-engineers-50-requests.md)（[50 条需求、取舍表与 7 张配图](../rd-priorities-assets/README.md)）
- 02　[架构图别再乱画｜同一份需求，为什么三个架构师画出了三套架构？](../payment-architecture/wechat-one-requirement-three-architectures.md)（[7 张图、评审表与测算器](../payment-architecture/three-architectures-assets/README.md)）
- 03　[当 AI Agent 开始花你的钱，支付系统要重新设计了吗？](../wechat-agent-payment-delegation.md)（[委托授权单与付款判定表](../agent-payment-delegation-assets/review.md)）
- 04　[风控拦截了 100 万，怎么证明这些钱原本会损失？](../wechat-risk-incremental-value.md)（[单条规则的增量收益测算表](../risk-incremental-value-assets/README.md)）
- 05　[一家公司、100 张企业卡、100 万余额，账户模型怎么设计？](../wechat-corporate-card-shared-balance.md)（[账户关系图与并发授权验算表](../corporate-card-shared-balance-assets/checks.md)）
- 06　[AI 公司是怎么收钱的？从一次失败的 Agent 调用拆解实时计费](../wechat-ai-agent-metering.md)（[从用量到收款的逐笔核对表](../ai-agent-metering-assets/reconciliation.csv)）
- 07　[支付系统怎么设计，取决于你到底在做什么生意](../wechat-payment-business-roles.md)（[三种商业角色的责任矩阵与架构差异图](../payment-business-roles-assets/review.md)）
- 08　[架构图别再乱画｜支付系统宕机了 10 分钟，值得花 300 万做异地双活吗？](../payment-architecture/wechat-payment-disaster-recovery-roi.md)（[7 张图、切换验收表与容灾测算器](../payment-architecture/payment-disaster-recovery-assets/README.md)）
- 09　[客户愿意签 100 万的合同，只要求拉一个专属分支，架构师该答应吗？](../wechat-saas-customization-branch-cost.md)（[7 张图、定制决策表与三年成本测算器](../saas-customization-assets/README.md)）
- 11　[技术方案怎么做抽象？一个「是否有效」，为什么越改越难用？](../wechat-technical-design-abstraction.md)（[手机阅读版与时间线](../technical-abstraction-assets/read.html) · [5 张图与评审表](../technical-abstraction-assets/README.md) · [随文实验](../../labs/technical-abstraction/README.md) · [五个业界案例](../technical-abstraction-assets/case-studies.md)）
- 12　[架构师是怎么做抽象的？Stripe 花了十年，才想明白一笔支付到底是什么](../wechat-stripe-payment-abstraction.md)（[4 张配图与预售评审题](../stripe-payment-abstraction-assets/README.md)）
- 13　[大家的 ca.crt 都一样，为什么我不能冒充你？一张印单讲透 mTLS](../wechat-mtls-service-identity.md)（[手机阅读版](../mtls-service-identity-assets/read.html) · [5 张配图与评审表](../mtls-service-identity-assets/README.md) · [本地 gRPC 实验](../../labs/mtls-service-identity/README.md)）

第 03 至 07 篇共用[绘图脚本](draw-series.cjs)，每篇的素材目录保留了图中文字与布局（`figures.json`）、SVG 源图和公众号用 PNG。在本目录运行 `node draw-series.cjs ../agent-payment-delegation-assets --png` 可重新生成第 03 篇的配图。导出 PNG 需要 Playwright、Chromium 和中文字体。

## 架构图与资金系统专题

- [支付系统里的“高精尖”技术，到底高在哪里？](<../wechat-payment-advanced-technologies-explained.md>)（含[10 张正文图、权威公开资料与 5 组原理演算](<../payment-advanced-technologies-assets/README.md>)）
- [有了状态机，就可以高枕无忧了吗？](<../wechat-state-machine-business-invariants-and-fund-safety.md>)（含[8 张正文图、唯一名额与金额额度推演、11 组教学实验](<../state-machine-business-invariants-assets/README.md>)）
- [领域模型别只画 1:N：从支付和出入金，讲透关系背后的业务规则](<../wechat-domain-relationships-from-use-cases-to-data-design.md>)（含[14 张正文图、完整关系契约与 15 组 PostgreSQL 实验](<../domain-relationship-modeling-assets/README.md>)）
- [支付系统到底该怎么画？12 张图，串起交易、资金与故障恢复](<../wechat-payment-architecture-diagram-atlas.md>)（含[原图、官方来源与用例检查表](<../payment-architecture-atlas-assets/README.md>)）
- [架构图别再乱画：八类架构图，到底是什么关系？](<../payment-architecture/架构图别再乱画：八类架构图的关系与选图方法.md>)
- [架构图别再乱画（进阶）：图画完了，怎么证明架构合理？](<../payment-architecture/架构图别再乱画-进阶-用五个问题审查架构.md>)
- [架构图别再乱画（三）：图上分了模块，代码为什么还没解耦？](<../payment-architecture/架构图别再乱画-第三篇-从架构图到代码边界.md>)
- [渠道超时之后，这笔付款到底能不能重试？](<../payment-architecture/渠道超时之后-这笔付款到底能不能重试.md>)
- [两个请求都查到余额 100，为什么还是会超扣？](<../payment-architecture/两个请求都查到余额100-为什么还是会超扣.md>)
- [退款已经成功，商户结算为什么仍可能多付？](<../payment-architecture/退款已经成功-商户结算为什么仍可能多付.md>)

## 支付架构演进系列

- [为什么接口改名、增加风控、修改手续费，不应该改在同一个地方？](<../payment-architecture-evolution/coach-change-driven-layered-architecture-stage-1.md>)
- [一次订单为什么装不下两次支付？](<../payment-architecture-evolution/coach-payment-order-attempt-payment-refund-stage-2.md>)
- [接入第二个支付渠道，为什么不能只加一个 Adapter？](<../payment-architecture-evolution/coach-payment-routing-channel-adapter-stage-3.md>)
- [渠道已扣款，服务却宕机了：一个重试任务为什么还不够？](<../payment-architecture-evolution/coach-payment-reliable-operations-outbox-inbox-stage-4.md>)
- [支付记录都在，为什么商户余额还是说不清？](<../payment-architecture-evolution/coach-payment-account-ledger-balance-stage-5.md>)
- [用户已经付了钱，为什么商户还没收到？](<../payment-architecture-evolution/coach-payment-fee-clearing-settlement-payout-stage-6.md>)
- [收款、提现、卡交易都有风控，为什么不能直接合成一个大服务？](<../payment-architecture-evolution/coach-payment-shared-risk-notification-authorization-stage-7.md>)
- [模块已经分清楚了，什么时候才值得拆成微服务？](<../payment-architecture-evolution/coach-payment-scale-isolation-service-evolution-stage-8.md>)
- [热点账户怎么治？从业务用例推导八类方案，讲透逻辑分桶与物理分片](<../payment-architecture-evolution/coach-payment-hot-account-use-case-evolution.md>)

## 认证、权限与通知

- [比特币真的会被破解吗？从这轮恐慌，讲透密码学、量子计算与 AI](<../wechat-bitcoin-quantum-ai-cryptography-panic.md>)（含[6 张配图与 3 组密码学演算](<../bitcoin-quantum-ai-assets/README.md>)）
- [从一次登录开始，讲清 JWT、Cookie、Refresh Token 与 API 网关安全（配图版）](<../wechat-authentication-security-with-images.md>)
- [从一次登录开始，讲清 JWT、Cookie、Refresh Token 与 API 网关安全（文字版）](<../wechat-authentication-security.md>)
- [从 JWT 到可撤销会话：我们在本地 Kubernetes 集群落地 BFF 认证治理](<../wechat-bff-auth-session-governance-practice.md>)
- [一次登录之后，系统究竟做了什么？](<../wechat-bff-authentication-session-principles-and-practice.md>)
- [从一把 API Key 开始，亲手拆解 Ed25519 接口认证](<../wechat-ed25519-api-key-principles-and-practice.md>)
- [外部系统回调，不只是一个 HTTP 接口：多 Provider 入站 Webhook 原理与实战](<../wechat-inbound-webhook-principles-and-practice.md>)
- [从一封本地邮件开始：亲手拆解通知服务的安全与可靠性](<../wechat-notification-service-principles-and-practice.md>)
- [密码没有上网：我们在本地 Kubernetes 集群里完整跑通了 Passkey](<../wechat-passkey-principles-and-practice.md>)
- [从“登录成功”到“允许访问”：在本地 Kubernetes 集群落地一套可实时生效的 RBAC](<../wechat-rbac-principles-and-practice.md>)
- [从密码登录到 TOTP 双因素认证：一套本地微服务的安全加固实践](<../wechat-totp-2fa-principles-and-practice.md>)
- [从“用户登录”到“账户上下文”：在 Kind 集群实战 User、BFF 与可信 RPC](<../wechat-user-bff-account-context-coach-practice.md>)
- [从一条 `profile.updated` 开始：亲手搭建可靠 Webhook 的原理与实践](<../wechat-webhook-principles-and-practice.md>)

## 卡、账本与资金流

- [对账系统怎么设计？先讲清对哪几层，再谈离线与实时](<../wechat-reconciliation-system-design.md>)（含[分层模型图、流批选型与 Go 核对示例](<../reconciliation-system-design-assets/README.md>)）
- [对账都平了，钱怎么还是少了？一文讲透支付对账系统](<../wechat-payment-reconciliation-deep-dive.md>)（万字图文，含[8张原创图与6组对账实验](<../payment-reconciliation-deep-dive-assets/README.md>)）
- [支付失败后自动换渠道，为什么反而可能重复扣款？](<../wechat-payment-routing-safe-failover-deep-dive.md>)（万字长文，含[8 张图与 720 种观察顺序演算](<../payment-routing-safe-failover-assets/README.md>)）
- [支付成功了 钱为什么还不能提](<../wechat-payment-success-money-availability-deep-dive.md>)（万字长文，含[8 张图与资金演算](<../payment-money-journey-assets/README.md>)）
- [一笔支付之后，钱到底去了哪里：从渠道入金、商户出金到对账冲正的完整实战](<../wechat-acquiring-payin-payout-reconciliation-practice.md>)
- [一张企业卡背后的系统：从申请、授权到清算退款的 Kind 实战](<../wechat-enterprise-card-principles-and-practice.md>)
- [从 100000 入金开始：亲手搭建一套可审计的复式账本](<../wechat-operational-ledger-principles-and-practice.md>)
- [为什么很多资金系统最后都选了复式记账？难道没有更好的办法吗？](<../wechat-why-double-entry-bookkeeping.md>)
- [账本拆成两个库后 怎样避免重复入账和错误退款](<../wechat-cross-shard-ledger-fund-safety.md>)（含四张配图与[状态演算](<../cross-shard-ledger-assets/README.md>)）
- [一次刷卡支付 为什么要保存四种不同的结果](<../wechat-3ds-authentication-authorization-state-design.md>)
- [授权成功率从九成涨到九成五 支付系统真的变好了吗](<../wechat-payment-metrics-risk-outcomes-design.md>)（含[配图与指标演算](<../payment-decision-articles-assets/README.md>)）
- [别把虚拟账户当成一串银行卡号：从异步开户到可信入账的完整实战](<../wechat-virtual-account-principles-and-practice.md>)

## 风控与数据平台

- [风控特征工程学习指南：从业务信号到特征平台](<../risk-feature-engineering-learning-guide.md>)
- [到底什么是风控特征](<../wechat-what-is-a-risk-feature-from-definition-to-serving.md>)
- [风控特征到底是什么？从五笔交易到一条拦截规则，亲手跑一遍](<../wechat-chronon-feature-engineering-coach-practice.md>)
- [从一次同步拦截到实时、近线与离线：在 Kind 集群搭建一套可解释风控平台](<../wechat-risk-control-platform-principles-and-practice.md>)
- [一张风险画像为什么会越存越多：从 DWD、DWS 到 Feature Factor 的教练实战](<../wechat-risk-data-plane-feature-factor-practice.md>)
- [从一次提现风控说起：如何设计可复用的风险因子体系](<../wechat-risk-factor-design-principles-and-practice.md>)
- [把主体事实与能力准入接成一条线：从“资料档案”到统一风控决策平台](<../wechat-unified-risk-control-subject-eligibility-practice.md>)

## 其他工程实践

- [从一条 WebSocket 连接开始，徒手设计一个流式网关](../wechat-stream-gateway-design.md)（[手机阅读版](../stream-gateway-design-assets/read.html)、[14 张 PNG、绘图源码与实测依据](../stream-gateway-design-assets/README.md)、[单实例实验](../../labs/quote-stream/README.md)、[扩容和故障回放](../../labs/quote-stream/balance/evidence/report.html)）
- [WebSocket 负载均衡实战｜12 条连接，为什么我把 9 条给了同一台？](../wechat-stream-workload-balancing.md)（[手机阅读版](../stream-workload-balancing-assets/read.html)、[3 张配图和源码](../stream-workload-balancing-assets/README.md)、[六步负载回放](../../labs/quote-stream/balance/evidence/load.html)、[实验手册](../../labs/quote-stream/balance/README.md)）
- [别再为每个业务重做“补充资料”：一套通用问卷服务如何设计](<../wechat-generic-questionnaire-service-design.md>)（含[8 张原创配图、封面与实现核对说明](<../generic-questionnaire-service-assets/README.md>)）
- [我们把 Go 微服务的 gRPC 调用“配置化”了：从 JSON 到 Protobuf、热更新与失败回退](<../wechat-generic-rpc-practice.md>)
- [从 CronJob 到任务中心：一次把 XXL-JOB 调度、阻塞、超时、补跑与幂等讲清楚](<../wechat-xxl-job-scheduling-principles-and-practice.md>)

## 目录与历史稿

- [架构与资金系统专题、配图和实验附件](<../payment-architecture/README.md>)
- [本轮迁移记录](<migration-2026-11-29.md>)
- [迁移前的八阶段旧稿归档](<../article-archive/external-drafts/2026-11-29/du-y-outputs/README.md>)

项目现稿优先；旧稿按历史快照保存，避免覆盖后续修订。

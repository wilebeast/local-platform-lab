# 公众号稿件迁移记录

日期：2026-11-29。

本次核对 Codex 工作区中的公众号稿件，将外部正文、对应配图及实验附件纳入项目。
会议纪要、技术方案、面试手册和视频口播稿不属于本次正文迁移范围。

## 处理规则

- 架构图与资金系统专题整体迁入，保留相对目录与实验包。
- 已存在的项目正文保持原样；八阶段外部草稿单独归档，防止覆盖项目修订。
- 内容一致或仅配图路径不同的重复稿，直接归并到项目现稿。
- 新增 BFF 登录原理稿迁入 docs，并同步配图及相对链接。
- 旧 Markdown 路径只保留迁移说明；专题原目录的非 Markdown 附件在校验后迁出。
- 其他技术方案仍可能使用的外部共享素材保留，不删除其依赖。

## 正文位置

| 外部稿件 | 项目正文 | 处理 |
| --- | --- | --- |
| 两个请求都查到余额 100，为什么还是会超扣？ | [打开正文](<../payment-architecture/两个请求都查到余额100-为什么还是会超扣.md>) | 专题整体迁入 |
| 架构图别再乱画（三）：图上分了模块，代码为什么还没解耦？ | [打开正文](<../payment-architecture/架构图别再乱画-第三篇-从架构图到代码边界.md>) | 专题整体迁入 |
| 架构图别再乱画（进阶）：图画完了，怎么证明架构合理？ | [打开正文](<../payment-architecture/架构图别再乱画-进阶-用五个问题审查架构.md>) | 专题整体迁入 |
| 架构图别再乱画：八类架构图，到底是什么关系？ | [打开正文](<../payment-architecture/架构图别再乱画：八类架构图的关系与选图方法.md>) | 专题整体迁入 |
| 渠道超时之后，这笔付款到底能不能重试？ | [打开正文](<../payment-architecture/渠道超时之后-这笔付款到底能不能重试.md>) | 专题整体迁入 |
| 退款已经成功，商户结算为什么仍可能多付？ | [打开正文](<../payment-architecture/退款已经成功-商户结算为什么仍可能多付.md>) | 专题整体迁入 |
| 为什么接口改名、增加风控、修改手续费，不应该改在同一个地方？ | [打开正文](<../payment-architecture-evolution/coach-change-driven-layered-architecture-stage-1.md>) | 保留现稿；外部稿另行归档 |
| 支付记录都在，为什么商户余额还是说不清？ | [打开正文](<../payment-architecture-evolution/coach-payment-account-ledger-balance-stage-5.md>) | 保留现稿；外部稿另行归档 |
| 用户已经付了钱，为什么商户还没收到？ | [打开正文](<../payment-architecture-evolution/coach-payment-fee-clearing-settlement-payout-stage-6.md>) | 保留现稿；外部稿另行归档 |
| 一次订单为什么装不下两次支付？ | [打开正文](<../payment-architecture-evolution/coach-payment-order-attempt-payment-refund-stage-2.md>) | 保留现稿；外部稿另行归档 |
| 渠道已扣款，服务却宕机了：一个重试任务为什么还不够？ | [打开正文](<../payment-architecture-evolution/coach-payment-reliable-operations-outbox-inbox-stage-4.md>) | 保留现稿；外部稿另行归档 |
| 接入第二个支付渠道，为什么不能只加一个 Adapter？ | [打开正文](<../payment-architecture-evolution/coach-payment-routing-channel-adapter-stage-3.md>) | 保留现稿；外部稿另行归档 |
| 模块已经分清楚了，什么时候才值得拆成微服务？ | [打开正文](<../payment-architecture-evolution/coach-payment-scale-isolation-service-evolution-stage-8.md>) | 保留现稿；外部稿另行归档 |
| 收款、提现、卡交易都有风控，为什么不能直接合成一个大服务？ | [打开正文](<../payment-architecture-evolution/coach-payment-shared-risk-notification-authorization-stage-7.md>) | 保留现稿；外部稿另行归档 |
| 从一把 API Key 开始，亲手拆解 Ed25519 接口认证 | [打开正文](<../wechat-ed25519-api-key-principles-and-practice.md>) | 归并已有现稿 |
| 从一次提现风控说起：如何设计可复用的风险因子体系 | [打开正文](<../wechat-risk-factor-design-principles-and-practice.md>) | 归并已有现稿 |
| 从 100000 入金开始：亲手搭建一套可审计的复式账本 | [打开正文](<../wechat-operational-ledger-principles-and-practice.md>) | 归并已有现稿 |
| 从一条 `profile.updated` 开始：亲手搭建可靠 Webhook 的原理与实践 | [打开正文](<../wechat-webhook-principles-and-practice.md>) | 归并已有现稿 |
| 风控特征工程学习指南：从业务信号到特征平台 | [打开正文](<../risk-feature-engineering-learning-guide.md>) | 归并已有现稿 |
| 一次登录之后，系统究竟做了什么？ | [打开正文](<../wechat-bff-authentication-session-principles-and-practice.md>) | 新增正文与配图 |

## 完整性与状态

- 核对 20 份外部正文入口：6 篇专题稿、1 篇独立 BFF 稿，以及 13 份已有正文的重复稿或旧稿。
- 专题包原有 43 个文件，正文、图、代码、SQL、历史审阅记录与实验结果一并保留。
- 逐文件校验内容摘要与目标文件；BFF 只调整图片链接前缀。
- 对正文、索引与归档检查本地链接，对压缩实验包检查 CRC。
- 只重新运行无外部依赖的 Go 行为模型；不重跑数据库、Kind 或真实渠道实验。
- 迁移不修改线上发表、定时群发、业务服务或 Git 提交状态。

## 2026-11-30 提交前格式整理

删除三份 Markdown 末尾多余空行，并将指标 CSV 模板统一为 LF 换行；正文、代码和数据口径不变。实验 ZIP 已同步模板。JSON 清单保留原始来源摘要，更新目标文件摘要与字节数，并记录本次调整。

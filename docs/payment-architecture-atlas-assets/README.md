# 支付系统架构与流程图谱

正文：[支付系统到底该怎么画？12 张图，串起交易、资金与故障恢复](../wechat-payment-architecture-diagram-atlas.md)。

这是围绕收单主线的参考设计，结合官方公开资料及项目已有建模重新组织。所有金额和身份均为教学示例，图为原创，不是 Stripe、Adyen 等厂商内部架构，也不是当前 Kind 集群实况。

封面候选：[PNG](00-cover.png) / [SVG](00-cover.svg)，比例约 2.35:1；封面不计入正文十二张图。

## 原图与视图使用说明

本文的图不是固定“十二层架构”。每张图服务于不同的决策，图之间以相同业务对象和规则衔接。

| 图与文件 | 看图者 / 决策 | 范围与关系含义 | 用例证据与使用边界 |
| --- | --- | --- | --- |
| 01 [PNG](01-system-context.png) / [SVG](01-system-context.svg) | 产品、架构：确定平台承诺和外部依赖 | 系统上下文；信息请求与结果返回 | 商户创建收款、渠道确认、银行证据；不表达现金流或完整卡网络 |
| 02 [PNG](02-business-milestones.png) / [SVG](02-business-milestones.svg) | 产品、财务：定义各阶段完成条件 | 业务及资金里程碑；箭头为本例推进关系 | 支付成功但暂不能提现；不规定所有产品统一结算条件 |
| 03 [PNG](03-logical-modules.png) / [SVG](03-logical-modules.svg) | 架构、研发：划定事实和规则所有权 | 目标逻辑职责；箭头为使用能力 | 路由、退款、记账与通知解耦；模块不等于进程，未画全部依赖 |
| 04 [PNG](04-domain-identities.png) / [SVG](04-domain-identities.svg) | 研发：明确身份、关联和记录粒度 | 概念对象关系；不是物理 ER 图 | 同订单多次支付；Payment 包含尝试及结果，不另设 PaymentAttempt |
| 05 [PNG](05-happy-path-sequence.png) / [SVG](05-happy-path-sequence.svg) | 开发、测试：验证正常交接顺序 | 教学时序；箭头为命令或事实交接 | 本例账务确认后暴露最终完成；省略的事务在图 08 展开 |
| 06 [PNG](06-states-and-late-success.png) / [SVG](06-states-and-late-success.svg) | 产品、开发：确定重复成功的处理 | 异常状态走查；从上到下按时间推进 | P2 先被接受，P1 迟到成功；不是所有状态的完整笛卡尔积 |
| 07 [PNG](07-timeout-recovery.png) / [SVG](07-timeout-recovery.svg) | 渠道开发、值班：选择恢复动作 | 恢复决策流程；分支依赖可靠证据 | 超时、查单、终态失败、幂等重试；不保证所有渠道有相同能力 |
| 08 [PNG](08-transactions-and-handoffs.png) / [SVG](08-transactions-and-handoffs.svg) | 开发、架构：确定原子边界和重放入口 | 分库参考设计；框为本地事务，箭头为可靠交接 | 提交后宕机、重复消费、确认丢失；不提供跨库原子性 |
| 09 [PNG](09-ledger-money-journey.png) / [SVG](09-ledger-money-journey.svg) | 账户研发、财务：核对资金来源与分类 | 平台账务视角；凭证按本例顺序推进 | 收款 100、应付 98、收入 2；不涵盖所有渠道费、税和会计政策 |
| 10 [PNG](10-refund-payout-race.png) / [SVG](10-refund-payout-race.svg) | 资金研发：确定资金出口的执行门槛 | 并发资格及资金许可；双方竞争同一预算 | 可用 98，退款 20 与付款 98；不声称预占拦住外部强制扣款 |
| 11 [PNG](11-reconciliation-relations.png) / [SVG](11-reconciliation-relations.svg) | 财务、对账研发：确定证据及覆盖 | 数据事实关系；箭头为核对关系 | 内部交接、外部漏单、回款、余额；不要求跨层金额全部相等 |
| 12 [PNG](12-runtime-and-isolation.png) / [SVG](12-runtime-and-isolation.svg) | 平台、SRE：选择实例、存储和隔离 | 一种拆分运行示例；主要消息接入关系 | 慢渠道、MQ 积压、账本故障、通知重试；不承诺性能或高可用指标 |

## 跨图口径

- O1 是收款意图；正常主线 P1 被接受。异常分支 P1 未知、P2 先被接受，之后 P1 迟到成功。
- OP1 是稳定逻辑操作，网络重发或查单不会凭空增加一笔收款。
- 渠道确认、订单接受关系、账务确认、通知送达分别表达；正文明确了本例最终完成契约。
- 普通有效收款按 98 + 2 归属；多收资金使用独立归属，不能重复增加商户应付款。
- 五张教学凭证分别平衡。J3/J4 是负债分类变化，J2/J5 才影响本例银行现金。
- 普通退款与付款必须取得权威预占确认，结果未知时不能直接释放。
- 本地 ChannelOperation 与外部原始渠道证据保持来源区别；平台持久化外部原文不改变出具方。
- 结算单、来源明细和付款单足以说明本次用例，不额外引入结算批次。

## 生成与导出

生成 SVG 使用 Python 标准库：

```bash
python3 docs/payment-architecture-atlas-assets/generate_diagrams.py
```

导出 PNG 需要已安装的 Chrome 或 Chromium；渲染器创建临时隔离配置，只读取本地 SVG，不使用个人浏览器配置：

```bash
python3 docs/payment-architecture-atlas-assets/render_diagrams.py
```

也可以传 `--chrome /path/to/browser` 或 `--only 05-happy-path-sequence`。

PNG 按 SVG 原始宽高的 1.5 倍导出，宽 1800 像素，长图保持原比例。不要直接用 macOS Quick Look 的方形缩略图代替本图谱 PNG：本轮实际发现它会裁掉长图底部，已通过尺寸与视觉检查定位。渲染脚本在替换成品前检查 PNG 尺寸。

## 研究与编辑附件

- [官方来源、设计选择与证据边界](research-and-source-notes.md)
- [标题、摘要与排版建议](editorial-notes.md)

本文是图文设计稿，没有执行真实渠道交易、数据库并发测试或生产发布。编辑检查不能替代业务系统验收。

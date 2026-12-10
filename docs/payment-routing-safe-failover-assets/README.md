# 支付路由与安全切换：文章附件

正文：[支付失败后自动换渠道，为什么反而可能重复扣款？](../wechat-payment-routing-safe-failover-deep-dive.md)

本目录的图、案例和脚本均为教学原创。未调用真实渠道，没有真实支付凭据，不代表已落地生产路由或完成数据库并发验证。

## 阅读与运行

在仓库根目录运行，Python 3.10 或更新版本，不需要额外依赖：

```bash
python3 docs/payment-routing-safe-failover-assets/verify_routing_cases.py
python3 docs/payment-routing-safe-failover-assets/generate_diagrams.py
```

实验验证以下边界：

- 原渠道、同键、同参数重放只产生一笔模拟收款；跨渠道同键仍可能产生两笔。
- 6 次观察的 720 种顺序均保留两笔收款，只允许一次有效归属，并创建一项多收款退款。
- unknown、pending 和需要用户操作的旧尝试不能通过保守的新收款门禁。
- 同一退款业务引用幂等；不同引用也不能越过原收款可退额度。
- 关单后的两笔迟到收款均保存，并进入退款工作。
- 收款金额冲突拒绝覆盖，进入需核查的错误分支。
- 路由容量快照不能代替原子许可；币种不符的低成本候选应先排除。
- 示例订单成功率为 95%，尝试成功率为 86.36%。

`OrderModel.observe_success` 表示一次已经原子提交的本地状态变化。枚举顺序只验证有限模型中的状态交错，不证明 PostgreSQL/Redis 事务、宕机恢复、租约机制或渠道幂等实现正确。示例 Provider 不模拟幂等键过期、区域作用域和真实错误码，生产接入必须单独验证这些契约。

## 配图

PNG 为公众号插图，SVG 为可编辑源文件。生成脚本先写 SVG；macOS 可使用系统 Quick Look 转为 PNG，`qlmanage` 输出的 `*.svg.png` 再改为同名 `*.png`。保留二者以便复核文字和后续修订。

| 序号 | 图解 | 源文件 | 公众号图片 |
| --- | --- | --- | --- |
| 1 | 双收事故时序 | [SVG](01-double-charge-timeline.svg) | [PNG](01-double-charge-timeline.png) |
| 2 | 订单、尝试、操作、收款 | [SVG](02-order-attempt-operation.svg) | [PNG](02-order-attempt-operation.png) |
| 3 | 筛选、排序、执行许可 | [SVG](03-eligibility-ranking-permit.svg) | [PNG](03-eligibility-ranking-permit.png) |
| 4 | 幂等的边界 | [SVG](04-idempotency-boundaries.svg) | [PNG](04-idempotency-boundaries.png) |
| 5 | 未知与恢复 | [SVG](05-unknown-recovery-state.svg) | [PNG](05-unknown-recovery-state.png) |
| 6 | 一次归属与多收款退款 | [SVG](06-effective-payment-and-refund.svg) | [PNG](06-effective-payment-and-refund.png) |
| 7 | 新流量与存量恢复 | [SVG](07-new-traffic-and-recovery.svg) | [PNG](07-new-traffic-and-recovery.png) |
| 8 | 职责与恢复闭环 | [SVG](08-safe-routing-architecture.svg) | [PNG](08-safe-routing-architecture.png) |

## 编辑说明

- 数字设定集中在 [case.json](case.json)，修改时同时检查正文、图中文字和演算断言。
- [发布说明](publication-notes.md) 记录选题依据、摘要、标题备选与关注转化观察口径。
- 不复制他人公众号配图或正文。镜像阅读用于发现读者问题，具体技术契约使用正文中链接的官方资料核对。
- 本次交付仅在本地项目保存，没有创建公众号草稿、定时任务或公开发表。

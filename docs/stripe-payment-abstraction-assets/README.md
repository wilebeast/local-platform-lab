# Stripe 支付抽象｜配图与评审题

[返回文章](../wechat-stripe-payment-abstraction.md)

## 四张图

| 公众号插图 | 读图时先问 | 可编辑原图 |
| --- | --- | --- |
| [01 支付方式的两个维度](01-matrix.png) | 等待发生在创建 Charge 之前还是之后？ | [SVG](01-matrix.svg) |
| [02 同样停机七小时](02-handoff.png) | 顾客在银行授权前，书店向 Stripe 提交了什么？授权后谁来推进收款？ | [SVG](02-handoff.svg) |
| [03 一笔购买，两次尝试](03-attempts.png) | 哪个对象要记住第一次失败，哪个对象还允许顾客继续？ | [SVG](03-attempts.svg) |
| [04 三种“再来一次”](04-retry.png) | 购买、收款、调用这三个编号，哪些该保留？ | [SVG](04-retry.svg) |

图 01 依据 [Stripe 支付 API 十年复盘](https://stripe.dev/blog/payment-api-design)中的历史分类重新绘制。图 02 对照[旧版 iDEAL](https://docs.stripe.com/sources/ideal)和[自动确认时的跳转顺序](https://docs.stripe.com/js/payment_intents/confirm_ideal_payment)。图 03 和图 04 用[意图与尝试的关系](https://docs.stripe.com/payments/payment-intents)及[幂等键契约](https://docs.stripe.com/api/idempotent_requests)构造教学场景。故障、编号、内部处理均为示例，四张图均未描述 Stripe 内部的部署或库表。

## 换一条需求，再做一次评审

如果书店改卖预售套装，允许订金 2.00 欧元、尾款 8.99 欧元分两次收，订单仍然是 10.99 欧元。原来按订单号唯一的那条约束还成立吗？

| 谁要问 | 应该能查到什么 |
| --- | --- |
| 顾客 | 已付 2.00 欧元，还差 8.99 欧元 |
| 客服 | 两次应收各自的成功记录和尝试历史 |
| 仓库 | 约定收齐才寄一本书。只收到订金时，仍不发货 |

在这个变体里，若每期都只允许全额收取一次，商户可按“订单号 + 期次”标识每次应收，分别关联一个收款意图。订金创建请求重发时复用原创建键，尾款另用新键。两笔不同期次的成功需要分别入账，书仍只寄一本。

## 再生成

本目录下用 `node draw.cjs` 生成 SVG。安装 sharp 并配置中文字体后，运行 `node draw.cjs --png`，同时导出双倍分辨率 PNG。[绘图脚本](draw.cjs)沿用技术抽象系列的配色与字号。

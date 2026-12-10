# 一笔 100 元订单的支付资金演算

正文：[支付成功了 钱为什么还不能提](../wechat-payment-success-money-availability-deep-dive.md)。

## 原创图解

| 图片 | 回答的问题 |
|---|---|
| `01-many-completion-points.png` | 用户付款、渠道款到账、商户资金可用、付款完成为何不同步 |
| `02-business-responsibilities.png` | 业务问题怎样推导对象与职责 |
| `03-one-hundred-allocation.png` | 渠道应收 100、商户应付 98、平台收入 2 的关系 |
| `04-payout-and-in-transit.png` | 商户预占与银行出账、付款在途如何分别表达 |
| `05-timeout-and-recovery.png` | 接口超时为何不能直接换请求重付 |
| `06-refund-payout-race.png` | 退款 39.20 与提现 70 怎样竞争可用 98 |
| `07-dispute-and-loss.png` | 结算后拒付、部分追偿与损失怎样影响现金和权益 |
| `08-reconciliation-and-controls.png` | 对账与事前资金许可如何协作 |

图片均为教学示意，不是参考公众号截图。PNG 为公众号编辑器素材，同名 SVG 是源文件。

生成 SVG：

```bash
python3 generate_diagrams.py
```

macOS 可以通过 Quick Look 渲染，例如：

```bash
qlmanage -t -s 1600 -o . 01-many-completion-points.svg
```

将导出的 `.svg.png` 重命名为 `.png`。SVG 为 1200×1200，PNG 为 1600×1600。

## 运行演算

仅依赖 Python 标准库，不连接数据库、渠道、集群或实际资金。所有输入来自合成的 `case.json`，金额使用 CNY 整数分。

从仓库根目录执行：

```bash
python3 docs/payment-money-journey-assets/verify_money_journey.py
```

正常结算、部分退款、结算后拒付是独立分支。部分退款分支按比例退费；拒付分支保留原服务费，并假定本金追偿权满足确认条件、实际资金扣回已确认。两种政策不是行业通用标准。

脚本覆盖六关：收款与现金分离、到账与可用分离、付款在途、同键重放及冲突、两种资金申请顺序、拒付追偿及费用权益。另演示关闭资金约束时，即使借贷平衡，仍可得到负的可用余额。

脚本把每次记账视为原子本地动作，检查教学前提下的金额和顺序，不证明数据库隔离、外部幂等、资金回收能力或分布式故障恢复。不同退款请求的累计可退金额、实际并发、通知验签等，还需要生产实现与集成测试验证。

本轮六关及部分退款演算通过：正常分支最终现金与收入均为 2 元；部分退款分支现金 60 元、商户可用 58.80 元、净收入 1.20 元；拒付分支最终现金与含本期损益的权益均为 132 元。8 张 PNG 已逐张检查文字、箭头与边缘，正文和本目录的本地链接已核对。

## 发布配套

[选题依据、备选标题、摘要和关注转化验收](./publication-notes.md)。正文与插图需要在公众号编辑器实际预览；本地相对链接不能直接作为公众号读者的下载地址。

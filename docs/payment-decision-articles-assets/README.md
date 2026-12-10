# 支付结果与风控指标文章配套资料

正文：

- [一次刷卡支付 为什么要保存四种不同的结果](../wechat-3ds-authentication-authorization-state-design.md)
- [授权成功率从九成涨到九成五 支付系统真的变好了吗](../wechat-payment-metrics-risk-outcomes-design.md)

## 配图

| 文件 | 所属文章与解释的问题 |
|---|---|
| `01-payment-facts.png` | 第一篇：平台风控、认证、授权与资金处理的事实边界 |
| `02-auth-recovery.png` | 第一篇：回跳与服务端确认、授权拒绝和未知结果恢复 |
| `03-metric-denominators.png` | 第二篇：尝试级成功率与订单级转化可能出现相反变化 |
| `04-delayed-labels.png` | 第二篇：风险事实发生、平台获知与报告截止的区别 |

插图为原创教学示意，未使用参考公众号的图片。PNG 用于公众号编辑器，同名 SVG 为源文件。

在本目录生成 SVG：

```bash
python3 generate_diagrams.py
```

macOS 可用 Quick Look 导出，例如：

```bash
qlmanage -t -s 1600 -o . 01-payment-facts.svg
```

将输出的 `.svg.png` 重命名为 `.png`。SVG 画布为 1200×1200，PNG 导出尺寸为 1600×1600。

## 合成数据与演算

`metric_examples.json` 是完全合成的数据，不包含商户或用户真实记录。指标文章和配图使用同一份 A/B 数字，B 的含义是第二组教学方案，不代表已实施真实 A/B 实验。

从仓库根目录执行：

```bash
python3 docs/payment-decision-articles-assets/verify_examples.py
```

脚本检查授权成功率、订单转化、贡献计算、欺诈和争议重叠计数、通知去重与真实付款/订单的不同粒度，以及早晚报告截止点的观察范围。它只核对演算，不调用真实 3DS、支付渠道、风控服务或数仓，不证明真实策略效果。

本轮演算检查通过；四张 PNG 已逐张核对文字、箭头与边缘，正文、选题观察和本说明的本地链接已检查，新增文本未发现私钥、真实令牌、内部品牌或本机用户路径等敏感信息。

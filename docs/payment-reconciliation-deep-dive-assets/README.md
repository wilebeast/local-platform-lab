# 支付对账长文：图解与随文实验

正文：[对账都平了，钱怎么还是少了？一文讲透支付对账系统](../wechat-payment-reconciliation-deep-dive.md)

## 运行

在仓库根目录运行，Python 3.10 或以上，不需要第三方依赖：

```bash
python3 docs/payment-reconciliation-deep-dive-assets/verify_reconciliation_cases.py
python3 docs/payment-reconciliation-deep-dive-assets/verify_reconciliation_cases.py --inspect
python3 docs/payment-reconciliation-deep-dive-assets/generate_diagrams.py
```

脚本只读取本目录的教学样例，临时 SQLite 数据库随实验结束清理。没有连接真实渠道、银行、集群或生产数据库。

默认模式验证原始案例的固定预期。修改 CSV 后可用 `--inspect` 查看新的逐笔差异和结算组成；它不是验收通过模式，不会把更改后的数据强行要求为原来的271元。

## 样例

- [totals_local.csv](totals_local.csv) 与 [totals_channel.csv](totals_channel.csv)：两边均两笔、合计 500 元，但逐笔错配 100 元。
- [activity.csv](activity.csv)：两笔收款 300 元，两笔退款共 20 元，三项渠道费用共 9 元，净额 271 元。
- [case.json](case.json)：银行入账 269 元与已确认的 2 元费用，以及业务期间与输入要求。
- [verify_reconciliation_cases.py](verify_reconciliation_cases.py)：六组教学实验，包括实际本地 SQLite 唯一约束、事务提交与重连验证。

所有金额字段为整数分，标准化事实金额为正，方向由事件类型决定。样例的渠道、账户、商户、证据引用均为虚构。

## 实验边界

实验检查总额盲区、币种不符、JOIN 粒度错误、重复或冲突输入、数据源门禁、净额与余额公式、运行指纹以及稳定修复身份。

模型中的费用证据视为已经验证；非空引用本身并不构成真实银行证据。实际接入还需验证其来源、内容、金额、币种和关联关系。脚本也不实现完整的多币种金额解析、时区转换、真实账本或工作流审批。

SQLite 实验展示本地事务内的幂等效果，不证明 PostgreSQL 锁行为、分布式执行、渠道退款或跨服务 Exactly Once。运行指纹用于防止同一运行身份静默改变输入，不代替数据来源验证。

## 原创图解

| 图 | 内容 | SVG 源文件 | PNG 插图 |
| --- | --- | --- | --- |
| 1 | 合计相等、资金归属错误 | [SVG](01-equal-total-wrong-owner.svg) | [PNG](01-equal-total-wrong-owner.png) |
| 2 | 交易、结算与银行核对 | [SVG](02-three-reconciliation-contracts.svg) | [PNG](02-three-reconciliation-contracts.png) |
| 3 | JOIN 造成金额放大 | [SVG](03-join-cardinality-trap.svg) | [PNG](03-join-cardinality-trap.png) |
| 4 | 业务时间与证据时间 | [SVG](04-business-time-and-evidence-time.svg) | [PNG](04-business-time-and-evidence-time.png) |
| 5 | 实时与周期性核对 | [SVG](05-stream-and-batch-controls.svg) | [PNG](05-stream-and-batch-controls.png) |
| 6 | 差异调查与修复验证 | [SVG](06-difference-investigation-and-repair.svg) | [PNG](06-difference-investigation-and-repair.png) |
| 7 | 对账平台与业务边界 | [SVG](07-reconciliation-platform-boundaries.svg) | [PNG](07-reconciliation-platform-boundaries.png) |
| 8 | 六个教练实验 | [SVG](08-six-coaching-experiments.svg) | [PNG](08-six-coaching-experiments.png) |

`generate_diagrams.py` 生成 SVG。macOS 可使用系统 Quick Look 渲染成 PNG，并将 `*.svg.png` 改为对应的 `*.png`；源文件与插图共同保留。

[选题检索、摘要与发布观察说明](publication-notes.md)

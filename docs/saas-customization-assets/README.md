# 第 09 篇配套素材｜专属分支与三年交付成本

[公众号正文](../wechat-saas-customization-branch-cost.md) · [售前评审单](review.md) · [离线测算器](calculator.html)

松桥零售、工时和报价为虚构教学案例。测算器在本地浏览器内运行，输入数据无需上传。公众号正文使用 PNG，下面同时提供可编辑的 SVG。

| 配图 | 评审时要回答的问题 | 源图 |
| --- | --- | --- |
| [01 合同预算](01-cost.png) | 留足标准成本后，报价能承担几个月的维护？ | [SVG](01-cost.svg) |
| [02 代码与交付](02-structure.png) | 公共修复要重复合并几次，哪些验证还得逐家做？ | [SVG](02-structure.svg) |
| [03 版本与时间](03-midnight.png) | 同一金额，为什么只给一张报销单加签？ | [SVG](03-midnight.svg) |
| [04 应用架构](04-extension.png) | 谁能决定费用归属，谁只负责翻译格式？ | [SVG](04-extension.svg) |
| [05 数据迁移](05-migration.png) | 哪张单的出现改变了允许回退的版本？ | [SVG](05-migration.svg) |
| [06 部署架构](06-deployment.png) | 共用主干的客户如何使用独立环境？ | [SVG](06-deployment.svg) |
| [07 增量成本](07-economics.png) | 第二户省下哪笔钱，第三户还会再降吗？ | [SVG](07-economics.svg) |

## 复算

每户服务足 36 个月。输入以万元计，保留到分，内部用整数分计算。只改变客户数和部署方式时保留当前报价与成本。每次调整假设前可以先恢复默认。表内结余等于合同额减去列出的三年成本。

| 客户数和环境 | 公共投入 | 分支成本 | 分支结余 | 主干成本 | 主干结余 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 户共享 | 28 | 112 | −12 | 94 | 6 |
| 2 户共享 | 28 | 224 | −24 | 160 | 40 |
| 1 户独立 | 28 | 132.4 | −32.4 | 114.4 | −14.4 |
| 1 户共享 | 60 | 112 | −12 | 126 | −26 |
| 2 户共享 | 60 | 224 | −24 | 192 | 8 |

- “哪种做法更便宜”和“这笔订单有没有结余”分开判断。公共投入 46 万元时，首户两套方案同为 112 万元，第二户起主干更便宜。
- 留足三年标准成本及一次性费用，逐月计算维护预算。默认分支方案在第 28 个月刚好持平，第 29 个月首次超额。此算法不预测回款和现金流。
- 仅计独立环境相对共享资源池增加的成本。若多个客户的部署方式或适配难度不同，请分组计算。共用投入不可重复摊入。
- 第七节的工具投资与成交概率为另行讨论的情景，未计入默认数值。若改动标准成本、适配工作或共同投入，需要重新验证能否复用。

## 资料与重绘

审批配置与隔离的设计取舍可参考 [Azure 的租户定制指南](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/customization)和[租户模型选型](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/tenancy-models)。表达式与迁移方法分别参考 [CEL 概览](https://cel.dev/overview/cel-overview)和 [Parallel Change](https://www.martinfowler.com/bliki/ParallelChange.html)。报价、阈值、客户和架构示意均由本文设定。

本目录下执行 `node draw.cjs` 可重建 SVG。准备 Playwright、Chromium 和中文字体后，执行 `node draw.cjs --png` 可检查文字边界并导出 2,880 像素宽的 PNG。可设置 `CHROME_PATH` 指定本地浏览器。

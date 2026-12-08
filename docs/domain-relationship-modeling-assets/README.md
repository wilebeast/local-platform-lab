# 领域关系建模：文章、配图与实验

正文：[领域模型别只画 1:N：从支付和出入金，讲透关系背后的业务规则](../wechat-domain-relationships-from-use-cases-to-data-design.md)。

本篇讨论全部关系基数及其边界：1:1、1:N／N:1、M:N、可选性、当前与历史。主线是业务含义与约束，数量关系是其中一层。配套 14 张正文图、一张封面和 15 组 PostgreSQL 教学实验。

## 图文目录

| 图 | 要回答的问题 | 图片 | 原图 |
| --- | --- | --- | --- |
| 封面 | 领域关系为什么不只是 1:N？ | [PNG](00-cover.png) | [SVG](00-cover.svg) |
| 1 | 完整关系要定义哪些维度？ | [PNG](01-complete-relationship-contract.png) | [SVG](01-complete-relationship-contract.svg) |
| 2 | 1:1 的唯一、存在与历史分别是什么？ | [PNG](02-one-to-one-balance-projection.png) | [SVG](02-one-to-one-balance-projection.svg) |
| 3 | 支付单与尝试的归属和选择有什么区别？ | [PNG](03-payment-cardinality.png) | [SVG](03-payment-cardinality.svg) |
| 4 | 判断数量关系需补什么限定？ | [PNG](04-cardinality-questions.png) | [SVG](04-cardinality-questions.svg) |
| 5 | 哪些用例真正需要 M:N？ | [PNG](05-payin-allocation-matrix.png) | [SVG](05-payin-allocation-matrix.svg) |
| 6 | 当前只一个与历史多个是否矛盾？ | [PNG](06-current-and-history.png) | [SVG](06-current-and-history.svg) |
| 7 | 关系什么时候有独立业务身份？ | [PNG](07-relation-becomes-entity.png) | [SVG](07-relation-becomes-entity.svg) |
| 8 | 数据库约束与事务分别保护什么？ | [PNG](08-schema-and-invariants.png) | [SVG](08-schema-and-invariants.svg) |
| 9 | 基数能否决定分录的行身份？ | [PNG](09-postings-and-identity.png) | [SVG](09-postings-and-identity.svg) |
| 10 | 多条关联如何不超额使用来源？ | [PNG](10-concurrency-and-atomicity.png) | [SVG](10-concurrency-and-atomicity.svg) |
| 11 | 确认后的关系如何纠正并保留历史？ | [PNG](11-history-and-reversal.png) | [SVG](11-history-and-reversal.svg) |
| 12 | 金额映射为什么不等于付款完成？ | [PNG](12-payout-split-and-merge.png) | [SVG](12-payout-split-and-merge.svg) |
| 13 | 查询中的关系怎样影响结果粒度？ | [PNG](13-query-grain-and-fanout.png) | [SVG](13-query-grain-and-fanout.svg) |
| 14 | 如何按用例评审完整关系模型？ | [PNG](14-modeling-decision-checklist.png) | [SVG](14-modeling-decision-checklist.svg) |

## 实验

需要 Python 3，以及同一套 PostgreSQL 安装中的 `initdb`、`pg_ctl`、`psql`。在仓库根目录执行：

```bash
python3 docs/domain-relationship-modeling-assets/run_lab.py
```

脚本忽略继承的数据库连接配置，在专用临时目录创建独立数据库，仅通过该目录的 Unix Socket 连接，不监听 TCP。正常结束后停止并删除实例；异常路径也会执行停止清理。它不连接现有业务数据库，不操作 Kind，也不调用银行或渠道。

本次 [validation-results.json](validation-results.json) 包含 15 组通过的实验结果。新增的 1:1、1:N 和当前绑定用例，与原有分配、撤销、金额约束和真实双连接竞争分开验证。

如需保存新结果：

```bash
python3 docs/domain-relationship-modeling-assets/run_lab.py --report /tmp/domain-relationship-results.json
```

[schema.sql](schema.sql) 是教学结构，包含分配示例与基数示例。它没有实现生产权限、完整操作者审计、外部证据、完整账本、银行退款或通知。表所有者可以绕过受控函数；这些实验不是生产安全与容量认证。

## 图片与检查

```bash
python3 docs/domain-relationship-modeling-assets/generate_diagrams.py
python3 docs/domain-relationship-modeling-assets/render_diagrams.py
python3 docs/domain-relationship-modeling-assets/validate_package.py
```

SVG 使用标准库生成，PNG 需要 Chrome/Chromium，可用 `--chrome` 指定可执行文件。渲染使用独立临时浏览器目录，无需网络素材，不读取个人浏览器资料。用重复的 `--only 文件名` 可只渲染指定图，省略后缀。

封面为 1600 × 680，正文图宽 1200；PNG 以 1.5 倍分辨率输出。发布时上传 PNG，保留 SVG 和脚本用于后续修改。

另见[本文术语](GLOSSARY.md)和[资料、视图用途与编辑说明](sources-and-editorial-notes.md)。旧版多对多专题链接保留为入口跳转，新版是当前主稿。

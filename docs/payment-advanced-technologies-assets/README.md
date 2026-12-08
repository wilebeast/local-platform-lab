# 支付高阶技术盘点：配套资料

正文：[支付系统里的“高精尖”技术，到底高在哪里？](../wechat-payment-advanced-technologies-explained.md)。

## 图与用途

| 文件 | 读者要判断的问题 |
| --- | --- |
| [00 封面](00-cover.png) | 十类技术围绕哪些支付难题展开？ |
| [01 模型检查](01-model-checking.png) | 怎样把模糊的安全预期变成可搜索的反例？ |
| [02 可恢复执行](02-durable-execution.png) | 允许重放与资金效果一次，边界在哪里？ |
| [03 确定性账本](03-deterministic-ledger.png) | 顺序约束、批处理与并行 I/O 怎样配合？ |
| [04 消费权分配](04-escrow-rights.png) | 为什么分配权利不等于复制余额？ |
| [05 共识与隔离](05-consensus-fencing.png) | 地域切换还要解决哪些合法写入问题？ |
| [06 受约束路由](06-constrained-routing.png) | 成功率最高为什么未必净贡献最高？ |
| [07 时间语义](07-temporal-features.png) | 过去发生的事实，为什么当时可能不可用？ |
| [08 支付安全](08-payment-security.png) | 密码操作、凭据、认证与业务批准各管什么？ |
| [09 对账证据](09-reconciliation-evidence.png) | 内部一致为什么仍需独立事实核对？ |
| [10 业务可靠性](10-business-reliability.png) | 需要观察和验证哪些资金完成点？ |

所有图均为原创教学视图，有同名 SVG 源文件。不是某家公司的内部架构，也不是本地集群已部署状态。

## 生成与演算

Python 部分仅依赖标准库；PNG 渲染需本机 Chrome 或 Chromium。

```bash
python3 docs/payment-advanced-technologies-assets/generate_diagrams.py
python3 docs/payment-advanced-technologies-assets/render_diagrams.py
python3 docs/payment-advanced-technologies-assets/verify_examples.py \
  --report /tmp/payment-advanced-technologies-results.json
python3 docs/payment-advanced-technologies-assets/validate_package.py
```

渲染使用临时浏览器配置，不读取个人浏览器数据，不下载外部素材。可以用 `--only 07-temporal-features` 只渲染一张图。

[verify_examples.py](verify_examples.py) 检查五组原理：

1. 两请求、各一次读写的有限交错，比较非原子与原子动作。
2. 同币种借贷平衡，以及故意少记一笔的反例。
3. 消费权的分配、消耗与示例转移守恒。
4. 使用 Decimal 计算教学路由的净贡献。
5. 事件时间与可获得时间对历史取值的影响。

[validation-results.json](validation-results.json) 保存了本次演算结果。全部为内存中的精简模型，没有连接数据库、真实支付渠道、特征平台或密码设备。权利转移只是一个原子教学动作，不是分布式转移协议；路由计算不是因果效果验证；交错枚举没有运行 TLA+。

包检查验证文档链接、代码块、脚本语法、SVG 可重生成、PNG 数量与尺寸，以及常见敏感模式，不代替集成、性能、安全或业务验收。

## 来源与发布

公开资料的类型、采用范围、验证边界与编辑摘要，见 [sources-and-editorial-notes.md](sources-and-editorial-notes.md)。

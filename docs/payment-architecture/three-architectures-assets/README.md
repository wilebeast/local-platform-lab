# 三套通知架构的对照与复核

[公众号正文](../wechat-one-requirement-three-architectures.md) · [一页对照图](07-comparison.png) · [评审表与验收用例](review.md) · [离线排队测算器](calculator.html)

## 读图顺序

| 视图 | 谁用它做决定 | 读图时固定什么 |
| --- | --- | --- |
| [01 邮件时序](01-evidence.png) | 客服确认能向用户解释到哪一步 | 一封邮件，按时间看尝试和通道凭证 |
| [02 应用与数据职责](02-ownership.png) | 产品和研发决定工作台需要哪些只读接口 | 提现单归资金系统，邮件投递归通知中心 |
| [03 甲](03-single.png) · [04 乙](04-worker.png) · [06 丙](06-services.png) | 架构评审决定哪些代码一起运行、哪些写入能一起提交 | 相同系统边界和读写语义。只展开通知中心，省略副本、网络与备份 |
| [05 分流前后](05-isolation.png) | 业务和运维确定两类邮件各拿多少资源 | 每秒共 80 次机会，高峰两分钟，预算 10 秒和 60 秒 |
| [07 三案对照](07-comparison.png) | 负责人核对这一笔投入能改善什么 | 逐列检查进程、数据库、成本与挑战问题 |

图 01 讲先后顺序。图 02 只显示应用关系，工作台查询不触发发信。图 03、04、06 的虚线框代表进程示意，服务边界由职责、契约和写入权共同决定。图 05 为匀速排队估算，图 07 为简化对照。案例数字与试验结论不代表生产测量。

## 换一组条件

把 `calculator.html` 下载到本地用浏览器打开，选择单池 40、单池 80、分流 80 或通道上限 50。选择分流 80 后将验证码预留改成 8，检查普通提醒队尾等待是否约为 38.3 秒。页面只在本地计算，不需要联网。

测算从高峰开始时的空队列起算，按先到先处理估算首次调用前的排队，不含扫描、重试和实际送达耗时。接近预算时应按真实到达分布复测。

## 生成图片

本目录的七张 PNG 可直接用于公众号。相同文件名的 SVG 和 [draw.cjs](draw.cjs) 是可编辑源文件。

- 在本目录运行 `node draw.cjs` 生成 SVG。
- 准备好 Node.js、Playwright、Chromium 与中文字体后，运行 `node draw.cjs --png`。脚本检查文字边界，并输出宽 2880 像素的 PNG。可以用 `CHROME_PATH` 指向本机的 Chromium 浏览器。
- 如需换字体或措辞，导出后查看缩略图，核对文字、箭头、图例、两轮时间和三种事务边界。

## 进一步阅读

- [Amazon SES 事件定义](https://docs.aws.amazon.com/ses/latest/dg/monitor-using-event-publishing.html)区分发信请求、收件服务器接收及其他结果。
- [RabbitMQ 的发布确认与消费确认](https://www.rabbitmq.com/docs/confirms)解释消息在代理与客户端之间怎样确认。文中乙的队列没有限定具体产品。
- [AWS 对事务发件箱模式的说明](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)讨论本地提交和消息发布的故障间隙与重复消费。

# 流式网关设计 · 配图与实测依据

[公众号正文](../wechat-stream-gateway-design.md) · [手机阅读版](read.html) · [负载均衡专题](../wechat-stream-workload-balancing.md) · [工程设计](../design/quote-stream/README.md)

正文直接引用 1080 像素宽的 PNG。编辑公众号时可按编号插入原图。每张图另有同名 SVG，修改时请先改生成脚本，避免下次生成覆盖手工改动。阅读版使用相对路径，请保留同目录的图片。

## 十四张图怎么读

主图编号 01–12 对应正文十二节。02A 与 02B 放大图 02 的两条路径。两图中的绿色箭头表示本次消息的传递方向，虚线表示这次没有数据经过。

| 图 | 视角与问题 | 范围和判断依据 |
| --- | --- | --- |
| 01 [PNG](01-promises.png) · [SVG](01-promises.svg) | 业务责任。价格能否展示，谁能承诺成交？ | 公开行情参考价。报价有效性、终端展示和交易许可分别由谁负责。 |
| 02 [PNG](02-applications.png) · [SVG](02-applications.svg) | 应用架构。首屏查询和持续推送能否共用报价？ | 目标方案。箭头表示价格流向。首屏迟到不能覆盖更新的推送。 |
| 02A [PNG](02a-reply.png) · [SVG](02a-reply.svg) | 查询回包。小周后发先回，谁把响应送到他的手机？ | 目标设计。流 3 只在 BFF 到 Quote 的 HTTP/2 连接里有效。这次 U2 对应 D2，复用后可对应 D3。 |
| 02B [PNG](02b-push.png) · [SVG](02b-push.svg) | 主动推送。退订回执发给谁，新的价格又发给谁？ | 代理转发示意。退出订阅的 c8 仍在线，下一笔行情只发给 c7。 |
| 03 [PNG](03-session.png) · [SVG](03-session.svg) | 协议时序。连接、订阅回执和首帧分别说明什么？ | 单连接。退订回执之后，不能再发这一轮订阅的数据。 |
| 04 [PNG](04-subscriptions.png) · [SVG](04-subscriptions.svg) | 数据结构。广播和断连清理如何找到各自的对象？ | 多主题推演。一个订阅关系有两种查找方向。单主题实验只用一个开关。 |
| 05 [PNG](05-fanout.png) · [SVG](05-fanout.svg) | 组件架构。两页同时订阅，哪里能共享？ | 单个 Stream 进程共享一条上游流。每个连接仍要单独写出。 |
| 06 [PNG](06-snapshot-delta.png) · [SVG](06-snapshot-delta.svg) | 交付语义。慢客户端能否跳过中间消息？ | 算例。完整快照保留最后的 85 就够了。增量漏两条后只算 100 + 5 会多出 20。 |
| 07 [PNG](07-expiry.png) · [SVG](07-expiry.svg) | 故障时间线。一直在收帧，还要不要撤价？ | 单源模拟行情。UTC 02:51:10 最后观测，02:51:20 过期，02:51:21 同价恢复。 |
| 08 [PNG](08-scale.png) · [SVG](08-scale.svg) | 扩容实验。新连接分给谁，老连接有没有动？ | 第一层 Nginx 到 APISIX。动态扩容与全量重建是两轮独立实验。 |
| 09 [PNG](09-choices.png) · [SVG](09-choices.svg) | 选点实验。多个入口怎样避免同时涌向同一台？ | 第二层入口到 Stream。全局预占与本地随机双选分开比较。 |
| 10 [PNG](10-workload.png) · [SVG](10-workload.svg) | 业务负载。每台各六条连接，为何发帧量不同？ | 独立多主题实验。按节点分别累计客户端实收帧数，再除以采样时长。 |
| 11 [PNG](11-recovery.png) · [SVG](11-recovery.svg) | 恢复实验。用户什么时候又看到实时报价？ | 纵轴统计最近四秒收到实时报价的人数，从 600 起绘。人数下降后首次采到全部恢复的时间受采样间隔影响。 |
| 12 [PNG](12-deployment.png) · [SVG](12-deployment.svg) | 技术架构。断源、断订阅流、断进程各由谁恢复？ | 推送链路参考部署。箭头表示建连方向，节点数量用于说明边界。生产入口冗余另行验证。 |

## 从原始记录复核

- 图 02A、02B 用同一份公开行情说明不同的交付方式。[Quote 的两个 gRPC 接口](../../labs/quote-stream/quote/main.go)提供查询和订阅。图 02A 的两次并发查询、100 条用户连接的算例和 26.81 元均用于讲解。图 02B 的 WebSocket 代理可对照[多节点拓扑](../../labs/quote-stream/balance/README.md)。双页实验直接连接 Stream，可独立验证两页在线、一页退订、共享一条上游流。
- 图 03、05、07 对照[双页实验手册](../../labs/quote-stream/README.md)、[双客户端截图](../../labs/quote-stream/evidence/two-clients.png)、[行情服务](../../labs/quote-stream/quote/main.go)和[网关的连接处理](../../labs/quote-stream/src/main.rs)。有效期从最后有效观测起算。即使把最后的空列表丢掉，页面也应自行撤价。
- 图 08、11 对照[动态发现记录](../../labs/quote-stream/balance/evidence/dns.json)、[扩容和退出采样](../../labs/quote-stream/balance/evidence/evidence.json)及[回放](../../labs/quote-stream/balance/evidence/report.html)。比较 500、500、200 和 400、400、400 时，先核实老连接是否仍在。删除入口和排空推送节点影响范围不同。
- 图 09 对照[路由矩阵](../../labs/quote-stream/balance/evidence/routes.json)、[全局调度](../../labs/quote-stream/balance/evidence/global.json)和[配对实验](../../labs/quote-stream/balance/evidence/p2c.json)。每轮先算最大连接数减最小连接数，再取十轮均值。两组分别为 73 ÷ 10 和 32 ÷ 10。
- 图 10 对照[负载采样](../../labs/quote-stream/balance/evidence/load.json)。两个场景均从 27 份与 3 份订阅出发，新增 6 × 4 份。两次都能验算出总订阅数为 54。
- 三万台设备和每份 6 KiB 是容量估算的假设。本地实验的规模、采样方式和复现步骤见[多节点实验手册](../../labs/quote-stream/balance/README.md)。

## 重新生成

在本目录运行，使用 Python 3.9 及以上、Node.js 22.12 及以上、可被 Node 加载的 `sharp` 与 `marked`，并安装苹方或思源黑体等中文字体。脚本只读本地存档，无需启动集群。

```sh
python3 -B architecture.py --png
python3 -B evidence.py ../../labs/quote-stream/balance/evidence --png
node read.cjs
```

[架构与时序绘图](architecture.py)生成图 01–07、12 以及 02A、02B。[实验绘图](evidence.py)从存档提取数据，执行断言后生成图 08–11。去掉 `--png` 可以只生成 SVG。[阅读版生成器](read.cjs)把正文转换成带目录的本地 HTML。

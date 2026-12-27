# WebSocket 负载均衡实战配套材料

[公众号正文](../wechat-stream-workload-balancing.md) · [手机排版预览](read.html) · [第九关六步回放](../../labs/quote-stream/balance/evidence/load.html) · [实验步骤与代码](../../labs/quote-stream/balance/README.md)

正文使用以下三张 1080 × 1280 PNG，另附矢量源。配图由实验存档生成，手机预览直接引用本目录 PNG。

| 图片 | 证据 | 读图要点 |
| --- | --- | --- |
| [01 连接与推送量](01-workload-split.png) · [SVG](01-workload-split.svg) | [load.json](../../labs/quote-stream/balance/evidence/load.json) 的 count、work | 每个柱条表示该行总量。收帧速率按同一节点的客户端合计 |
| [02 只放慢一条连接](02-slow-writer.png) · [SVG](02-slow-writer.svg) | 同一存档的 slow 阶段 | 实收来自客户端两次计数之差。队列和丢帧来自服务端。两端采样窗口不同 |
| [03 挡住最后一行](03-local-vs-global.png) · [SVG](03-local-vs-global.svg) | [routes.json](../../labs/quote-stream/balance/evidence/routes.json) 的最后两步 | 入口只看本行。全局按列相加。旧连接未迁移 |

其余数字可查阅[动态 DNS](../../labs/quote-stream/balance/evidence/dns.json)、[全局选点与预占](../../labs/quote-stream/balance/evidence/global.json)、[十轮 P2C](../../labs/quote-stream/balance/evidence/p2c.json)。前述数据来自不同组实验，不能把两节点的业务负载结果当作四节点 P2C 的效果。

在本目录重建，使用 Python 3.9+、Node.js 22.12+、sharp、marked 和可用的中文字体。保留文章采用的 evidence 版本，重跑实验产生的 latest 读数会有波动。

```sh
python3 -B diagrams.py ../../labs/quote-stream/balance/evidence/load.json --png
node read.cjs
```

[绘图脚本](diagrams.py)不传 `--png` 时只生成 SVG，依赖 Python 标准库。修改正文后用[排版脚本](read.cjs)刷新预览。发布时使用正文和 PNG，文末项目内相对链接需替换为读者能访问的公开链接或移除。

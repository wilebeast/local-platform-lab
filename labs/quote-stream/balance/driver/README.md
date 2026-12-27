# 行情实验客户端

只供独立的本地 Kind 行情实验使用。程序仅连接 `ws://edge:8080/v3/stream`，协商 `market.v1`，不发送 Origin，不使用环境代理。HTTP 控制端口 `:8090` 没有鉴权，请保持在实验网络内。

```sh
go test -race ./...
go vet ./...
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -ldflags="-s -w" -o driver .
```

测试在本机回环地址临时模拟网关，不连接集群。程序启动时目标为 0，`POST /target?n=1000` 设置目标，允许 0 到 1500，按每秒约 80 个逻辑客户端增减。响应是接收目标时的统计快照。用 `GET /stats` 观察实际进度，结束后用 `POST /target?n=0` 缩到 0。

| 字段 | 统计口径 |
| --- | --- |
| target | 当前目标数 |
| connected | 已收到 connected 200 的当前连接数 |
| subscribed | 当前连接收到 s1 对应的 price 订阅成功回执 |
| fresh | 已订阅，且过去 4 秒内收到过本实验的 live 报价。按本地收帧时间判断 |
| acks、frames | 累计成功订阅回执、累计有效 live 报价帧。last_known 和空列表不增加 frames |
| disconnects、reconnects | 已建立的连接累计中断数、同一逻辑客户端再次收到 connected 200 的次数 |
| close_1001、close_1006 | WebSocket 库报告的 1001 和 1006 次数。无关闭帧的 EOF 会报告 1006，其他网络错误可能只计入 errors |
| errors、dial_errors | 异常错误累计数及其中建连失败的次数。1001 不计错，1006 计错。主动减量不计断开或错误 |

每次重连都重新订阅，5 秒内未完成握手、未收到问候或未收到回执会重试。订阅后连续 12 秒没有数据消息也会重试。首次退避随机等待 250 至 500 毫秒，连续失败时等待区间加倍，最高为 2 到 4 秒。收到 live 报价后恢复初始退避。

统计在进程存活期间累加，分阶段测量要对前后快照求差。`fresh` 只说明最近收到过报价，不能证明每个批次都收到了。观察持续收帧时应同时采样 `frames` 增量和 `fresh`。

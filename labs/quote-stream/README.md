# 流式网关实战 01　连接还在，为什么报价消失了？

打开 [本地实验台](http://127.0.0.1:18765/)。页面会自动建连，等你亲手订阅。首次练习约 3 分钟，浏览器足够。不要直接双击 HTML 文件，网页和 WebSocket 使用同一个实验服务。

本课覆盖[技术方案](../../docs/design/quote-stream/README.md)的公开订阅 U2、模拟断源 U5 和退订。模拟的是价格，gRPC 流、WebSocket、两个 Pod 和浏览器的通信都真实运行。无需交易所账户、API Key 或行情订阅费，不能用于交易。

第二课 [1,200 条 WebSocket 连接怎样分到两层网关](balance/README.md) 使用同一台本地虚拟机中的独立命名空间。可以先看[分阶段实测回放](balance/evidence/report.html)，再亲手扩容、断开代理和排空实例。

![两个浏览器订阅时，网关只向 Quote 建立一条流](evidence/two-clients.png)

## 第一关　连接和订阅分别做了什么

看右上角的“已连接”，再看中间的“未订阅”。在“收发帧”展开 `connected`，找到 `connection_id`。网关已经知道怎样给这台设备发消息，但还不知道这个页面想看什么。

点 **订阅行情**。从下往上看最近几条记录，必要时点“冻结记录”。冻结只暂停下面的日志显示，价格照常更新。

| 方向 | 帧 | 证明了什么 |
| --- | --- | --- |
| 网关 → 设备 | `connected` | 连接已就绪 |
| 设备 → 网关 | `{"id":"s1","op":"subscribe","topics":["price"]}` | 页面想订阅公开行情 |
| 网关 → 设备 | `{"id":"s1","op":"subscribe","code":200,"data":{"topics":["price"]}}` | 网关接受了这条命令。此时还没有拿到价格 |
| 网关 → 设备 | `op=push, topic=price` | 送达一份完整行情，此后可以持续更新 |

这里的 `id` 关联命令与应答。后续行情按 `topic` 区分。重复订阅不会多建发送任务。关掉“冻结记录”再做下一关。

## 第二关　找出真正能说明价格新旧的时间

点 **暂停报价源**。暂停作用于所有设备，从下一次整秒采样起，Quote 不再产生新的市场观测，仍会发送完整批次。先别点恢复，等价格清空。

| 盯住这个字段 | 断源后会看到什么 | 谁产生它 |
| --- | --- | --- |
| `quoted_at` | 停在最后一次报价 | Quote 在有新观测时定价 |
| `sampled_at` | 继续按秒前进 | Quote 按轮次生成全量快照 |
| `event_at` | 每批仍有新时间 | Stream 封装公开帧 |
| `valid_until` | 原截止不变，到点清价 | Quote 给出截止，设备本地也计时 |

例如，首次自动验收中最后报价为 UTC 02:51:10。到 02:51:11，源没有新观测，状态降为 `last_known`。02:51:20 的全量列表变成 `prices=[]`，两端仍然在线。**10 秒从最后报价算起**，所以按钮按下到过期通常不足 10 秒。空列表要求撤掉原价，网络中断则可能连空列表都收不到，因此页面也要自行到期。

现在点 **恢复报价源**。这一笔价格刻意固定为 `0.99995`，第一轮验收在 02:51:21 重新报价。展开新的 `push`，比较前后的数值和时间。只按价格数值去重会漏掉这次恢复。

## 第三关　多一个客户，多一条上游流吗

保留第一页，另开一个[实验台标签页](http://127.0.0.1:18765/)并订阅。等右侧统计刷新，约两秒。假定没有其他页面或测试客户端。

| 动作 | 设备连接数 | 行情订阅数 | 上游 gRPC 流 |
| --- | ---: | ---: | ---: |
| 打开第一页 | 1 | 0 | 1 |
| 第一页订阅 | 1 | 1 | 1 |
| 两页均订阅 | 2 | 2 | 1 |
| 第一页退订 | 2 | 1 | 1 |
| 第一页断开 | 1 | 1 | 1 |
| 两页都关掉 | 0 | 0 | 1 |

最后一行可在终端用 `./lab.sh status` 查看。为使新设备立即拿到首帧，每个网关进程在启动时就持续订阅 Quote。若将 Stream 扩成两个副本，通常有两条上游流。表格只适用于本实验的单副本。

点第一页的 **退订行情**，确认它收到 `unsubscribe` 应答后不再收到行情，第二页继续更新。再断开第一页并重新连接，必须重新订阅。暂停源、退订、断开是三个独立操作。

## 第四关　沿着一帧找到代码

```text
Quote Pod（Go）                          Stream Pod（Rust / Tokio）
每秒生成 PriceSnapshot ──一条 gRPC 流──→ pump → project → watch 最新帧
                                                    ├─ 连接任务 A → 页面 A
                                                    └─ 连接任务 B → 页面 B

“暂停报价源” → Stream 的本地控制接口 → Quote 停止产生新观测
```

1. 看 [quote/main.go](quote/main.go) 的 `sampleLocked`。暂停时复制旧点，只把状态改成末次报价。到了原截止就没有任何价格行。`SubscribePrices` 在锁外发送，某个订阅者慢时不会阻塞采样。
2. 看 [src/main.rs](src/main.rs) 的 `pump`。它按[方案 proto](../../docs/design/quote-stream/contracts/quote.proto)订阅一次。`project` 只保留公开字段，每批编码一次。`watch` 让各连接读取最新版本，慢设备可以跳过中间批次。能这样做的前提是每一批都是全集。若只发价格变化的差量，则跳过一批可能永久丢数据。
3. 在 `command` 和 `session` 找到应答顺序。每个连接任务独占自己的 Socket。首次订阅标记当前值待发送，写完应答才回到事件循环。退订后不再进入发送分支，无须清理第二个发送线程。
4. 看 [web/index.html](web/index.html) 的 `accept` 与 `render`。设备用服务端时间和本地单调时钟估算剩余有效期。超过 2.5 秒无新批次就降级，到期清除。浏览器自动应答原生 Ping，日志区只展示应用消息。

右侧通过 `GET /lab/status` 每两秒读取共享计数。行情价格直接来自 WebSocket。暂停和恢复用 `POST /lab/pause` 与 `POST /lab/resume`，请求必须带 `X-Lab: stream`。这些控制端点仅供本地教学，不应带入公网服务。

## 从终端复验

在本项目的 `labs/quote-stream` 目录运行。自动验收会暂停整个实验源约 10 秒，结束时恢复。请与手动操作错开。

```bash
./lab.sh status
./lab.sh logs
./lab.sh test
```

[自动验收](tests/accept.mjs) 需要 Node.js 22.12+。它打开两条真实 WebSocket，验证回执、重复订阅、退订、混合主题拒绝、两端共享、断源、到期清空及同价恢复。可选的 [浏览器验收](tests/browser.cjs) 需要 Node 能加载 Playwright 并有本地 Chrome，执行 `node tests/browser.cjs`。桌面与手机宽度各开一页，检查按钮与价格变化。

```bash
# 查看本地两个 Pod，始终显式指定独立配置与上下文
kubectl --kubeconfig "$HOME/.kube/stream-coach.yaml" --context kind-stream-coach \
  -n quote-stream-lab get pods,svc

# 暂停和恢复模拟源，效果与按钮相同
./lab.sh pause
./lab.sh resume

# 练完停止专用虚拟机。下次保留集群并重新启动
./lab.sh stop
./lab.sh start
```

## 隔离范围与重建

- 本机 Apple Silicon，Colima 配置名 `stream-coach`，2 核、3 GiB 内存、14 GiB 虚拟盘。集群 `kind-stream-coach`，命名空间 `quote-stream-lab`，只向主机回环地址映射 `127.0.0.1:18765`。控制面使用单独的 kubeconfig，不需要修改当前上下文。
- 已部署环境只需 `./lab.sh start`。全新机器先安装 Docker CLI、Colima、Kind、kubectl，准备 `kindest/node:v1.37.0` 镜像。若虚拟机存在但 kubeconfig 缺失，先用 `DOCKER_CONTEXT=colima-stream-coach kind get clusters` 确认集群，再用 `kind export kubeconfig` 明确指定集群名和独立输出文件。不要改用默认云集群。
- 重新编译需要 Go 1.24+、Rust stable（2024 edition）、protoc、Rust 的 `aarch64-unknown-linux-musl` 目标。用 `rustup target add aarch64-unknown-linux-musl` 添加目标，然后在本目录执行 `./lab.sh build` 和 `./lab.sh deploy`。构建依赖仓库中的 `docs/design/quote-stream/contracts/quote.proto`，Go 生成代码在 `quote/quotepb`。本次 Rust 使用独立临时工具链，未改全局 PATH。已部署镜像运行无需本机 Rust。
- [部署脚本](deploy.sh) 只向本地 Kind 导入镜像，不推外部仓库。每个 Pod 请求 20m CPU 和 24 MiB，限制 300m 与 96 MiB。实验用 Recreate 更新，更新网关时需重连。镜像只含 Linux ARM64 静态程序。保留 [Kind 配置](k8s/kind.yaml) 和 [工作负载模板](k8s/lab.tmpl.yaml) 供复核。
- 本课故意只接一个模拟 Quote，内部明文 gRPC，回环使用 ws。无真实行情源、真实费用、资金动作、登录与私人订阅，也未验证多节点切换、真实授权、生产安全和负载。这里只演示全量价格的最新值交付，不适用于要求逐条恢复的通知或交易记录。

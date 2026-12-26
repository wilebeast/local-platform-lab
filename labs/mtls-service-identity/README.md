# 校刊印单 P42 的四次调用

印刷服务只处理已批准印刷 100 份的 P42。客户端调用 `/print.v1.Printer/Print` 时只传申请份数。每组用例都会重新创建服务、连接和计数器。计数器加一表示模拟新增一项打印任务。

在本目录下运行。需要 Go 1.24 或更新版本，且本地已有 `go.mod` 所列依赖的缓存。

```sh
GOWORK=off GOTOOLCHAIN=local GOPROXY=off go test -mod=readonly -count=1 -v ./...
```

| 调用方 | 申请份数 | 服务端握手 | 进入授权拦截器 | 进入业务处理 | 新增任务 | 结果 |
| --- | ---: | --- | --- | --- | ---: | --- |
| 未带客户端证书 | 100 | 失败 | 否 | 否 | 0 | TLS 拒绝 |
| 排版服务 | 100 | 成功 | 是 | 否 | 0 | `PermissionDenied` |
| 发布服务 | 101 | 成功 | 是 | 是 | 0 | `FailedPrecondition` |
| 发布服务 | 100 | 成功 | 是 | 是 | 1 | `OK` |

读 [printer_test.go](printer_test.go) 时，可以按下面三个问题跟踪请求。

1. **连接通过了吗？** 客户端验证服务端证书和主机名 `printer.svc.test`。服务端要求并验证客户端证书。第一行的结果取自服务端 `ServerHandshake`，与客户端的具体报错措辞无关。
2. **允许调用打印方法吗？** 授权拦截器从已验证的客户端证书读取 URI SAN。只有 `spiffe://example.test/app/publisher` 获准调用打印方法。排版服务使用自己的有效身份 `spiffe://example.test/app/layout`。
3. **申请份数与批准值一致吗？** 业务处理函数要求份数恰好为 100。对比最后两行，只有申请份数发生了变化。

[certificates_test.go](certificates_test.go) 在内存中创建临时 CA、仅供服务端使用的证书和两张仅供客户端使用的证书。实验以 SPIFFE 格式的 URI 举例，省略身份签发策略和证书轮换。gRPC 通过 `bufconn` 在内存中完成 TLS 握手和 RPC，不监听网络端口，不连接打印机。实验只验证单次请求，未实现持久化或重复请求去重。

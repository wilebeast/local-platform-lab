# 校刊印刷室的 mTLS 评审表

[公众号正文](../wechat-mtls-service-identity.md) · [单文件阅读版](read.html) · [Go 实验与结果](../../labs/mtls-service-identity/README.md)

## 印单 P42 要过哪几道检查？

| 评审场景 | 验收依据 | 配图 |
| --- | --- | --- |
| 两个服务信任同一个 CA | 使用各自的证书和私钥。双方都预先配置了可信 CA | [01 文件](01-files.png) |
| 对方出示了真实证书 | 完整握手还要验证对方持有与证书匹配的私钥 | [02 两次验签](02-signatures.png) |
| 排版账号申请发布身份 | 审批拒绝不相符的身份。控制器代办时还要限制上游资源的创建和修改 | [03 审批](03-approval.png) |
| 申请者已通过认证 | 先核对方法权限，再核对印单批准的份数。拒绝时不得创建任务 | [04 调用结果](04-results.png) |
| Secret 已更新 | 对照卷和进程读取路径，再用新连接验证对端实际收到的证书 | [05 证书卷](05-mounts.png) |

图 04 来自四个独立的本地实验。图 03、05 讲的是设计和部署示例，不是实验对实际集群的验证。印单、组织、身份及路径均为虚构。

## 查看公开证书

在已获授权、已有公开证书文件的本地环境中，可以运行以下命令。这里假设 CA 直接签发服务证书，且服务证书的 DNS 名为 `printer.svc.test`。

```sh
openssl x509 -in ca.crt -noout -subject -issuer -dates
openssl x509 -in app.crt -noout -text
openssl verify -CAfile ca.crt -purpose sslserver -verify_hostname printer.svc.test app.crt
```

第二条展示证书上的声明。第三条以本地指定的 CA 为信任依据核验证书链、有效期、用途和主机名。上述操作不读取私钥，也没有与远端建立连接。核对信任根的来源和权限后再执行验证。

参考 [OpenSSL x509](https://docs.openssl.org/3.6/man1/openssl-x509/) 和 [OpenSSL verify](https://docs.openssl.org/3.6/man1/openssl-verify/)。

## 编辑与导出

在本目录执行。需要 Node.js、可用的中文字体和 `sharp`、`marked` 两个包。

```sh
node draw.cjs --png
node build.cjs
```

[绘图脚本](draw.cjs) 输出同名的 SVG 和 2 倍分辨率 PNG。[阅读版脚本](build.cjs) 从正文读取 Markdown，将配图内嵌到 HTML。编辑后先更新图片再重建阅读版，发布公众号时使用 PNG。

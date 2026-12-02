# 跨分片账本文章配套资料

正文：[账本拆成两个库后 怎样避免重复入账和错误退款](../wechat-cross-shard-ledger-fund-safety.md)。

## 配图

| 文件 | 解释的问题 |
|---|---|
| `01-local-transaction.png` | Payment 与 Ledger 分库，不等于一张 Journal 必须跨库 |
| `02-transfer-and-journals.png` | TransferOrder、两侧操作、完整 Journal 与 Postings 的关系 |
| `03-cancel-before-compensate.png` | 取消与入账怎样互斥，为什么不能查无记录就补偿 |
| `04-funds-permission.png` | 退款和结算必须竞争同一份可用资金预算 |

插图为原创教学示意，不是集群或产品截图。PNG 适合插入公众号编辑器，同名 SVG 为可编辑源文件。生成脚本只使用 Python 标准库。

在本目录生成 SVG：

```bash
python3 generate_diagrams.py
```

macOS 可以使用 Quick Look 导出 PNG。对每张图执行下面的命令，将输出的 `.svg.png` 重命名为 `.png`：

```bash
qlmanage -t -s 1600 -o . 01-local-transaction.svg
```

四张 SVG 画布均为 1200×1200，PNG 导出尺寸为 1600×1600。

## 状态与分录演算

从仓库根目录执行：

```bash
python3 docs/cross-shard-ledger-assets/verify_transfer_model.py
```

脚本包含：

- 两侧本地凭证、内部清算头寸及源侧补偿的金额检查。
- “每张凭证借贷平衡，但重复入账仍会多付”的反例。
- “查无记录就补偿，随后迟到入账”的反例。
- 取消记录保留与删除对迟到请求的不同影响。
- 成功响应丢失后，原操作重试、取消竞争与结果重建。
- 简化状态空间内各操作交错、重复和暂停的安全性检查，以及每个状态是否存在完成路径。

模型约定：每次分片操作代表一次原子本地提交，源侧确认可信，金额和参与账户固定，所有重试复用原操作身份。它把回复丢失表示为“事实已提交、尚未观察结果”，不模拟真实网络。

检查通过只说明这些简化前提下没有遇到违反不变量的状态，以及存在可完成的路径。它不验证 PostgreSQL 并发、存储持久性、消息交付、Worker 公平调度或生产协议的正确性。跨分片协议也未因此部署到现有账本服务。

本次运行检查了 11 个可达状态、99 次转换，分录与反例检查通过。四张 PNG 已逐张检查文字、箭头与边缘，正文和配套说明的本地链接已核对。

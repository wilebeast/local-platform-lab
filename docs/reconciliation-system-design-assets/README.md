# 对账系统设计：配图、库表与核对内核

正文：[对账系统怎么设计？先讲清对哪几层，再谈离线与实时](../wechat-reconciliation-system-design.md)。

这是一份独立教学设计。示例不读取真实商户、渠道或交易数据，不访问已有业务数据库。

## 内容

| 文件 | 用途 |
| --- | --- |
| [implementation-details.md](./implementation-details.md) | 初版工程展开：模块、库表、分区租约、案件与修复；从精简正文移入 |
| [schema-design.sql](./schema-design.sql) | PostgreSQL 设计稿：九组职责、十张物理表及部分不可变约束 |
| [lab/engine.go](./lab/engine.go) | 标准库实现的逐笔核对内核 |
| [lab/engine_test.go](./lab/engine_test.go) | 正常与错误输入、完整关联、证据与确定性测试 |
| [verify_schema.py](./verify_schema.py) | 可选：在一次性 PostgreSQL 中检查 DDL 与所列约束 |
| [generate_diagrams.py](./generate_diagrams.py) | 六张原创 SVG 的生成脚本 |
| [generate_simplified_diagrams.py](./generate_simplified_diagrams.py) | 精简正文的三张分层、模型与选型图，复用原图样式 |
| [validation-notes.md](./validation-notes.md) | 本次核查范围与尚未验证的工程边界 |

## 运行 Go 实验

需要 Go 1.23 或更新版本，无第三方依赖。从项目根目录执行：

```bash
cd docs/reconciliation-system-design-assets/lab
GOPROXY=off GOWORK=off go test ./... -count=1 -v
GOPROXY=off GOWORK=off go vet ./...
```

首轮可以只关注三个入口：

1. `InputFingerprint`：固定规则、来源角色、快照、模式、分区参数和实际证据内容。
2. `Partition`：使用 SHA-256 前八字节大端无符号整数取模；已知向量 `abc / 16 → 10`。
3. `Reconcile`：遍历左右键的并集，区分字段不符与显式缺失，生成原因码并检查计数守恒。

内核实现一个固定比较预设：金额、币种、状态和商户归属。它不解释任意 `compare_fields`，也不认识任意渠道原始状态。调用前必须标准化。

正文的 `TransactionFact` 是概念模型；既有代码的 `PaymentFact` 是其中收款逐笔核对的子模型。新增的订单、账务、渠道结算与银行模型，以及实时方案，均为设计说明，没有在本次文字调整中实现。

正文的支付业务模型统一为 `Payment`，每条流水对应一次实际支付尝试，同时保存处理过程与确认结果。`TransactionFact` 和实验中的 `PaymentFact` 都是对账输入结构，不代表需要增加支付业务表。

测试中 ready 与行数是已准备输入的声明。内核会检查声明与输入是否自洽，但不验证真实渠道是否漏文件、证据来源是否可信。生产 Fingerprint 还需把明确版本的规范化编码和已验证的快照、规则摘要接起来；本例直接计算固定 Go 结构的编码摘要。

同一输入重试时传入已固定的指纹，内容变化必须报冲突。内核本身没有持久化 Run，因此它不承担跨进程的 RunID 注册和唯一约束。

## 可选：验证 DDL

需要本地 PATH 中存在 `initdb`、`pg_ctl`、`psql`：

```bash
cd docs/reconciliation-system-design-assets
python3 verify_schema.py
```

脚本在自己创建的 `/tmp/recon-design-pg-*` 目录中启动一次性 PostgreSQL，仅监听私有 Unix socket；结束时停止并删除。它不读取连接凭据、不访问现有数据库。受限沙箱可能禁止创建 PostgreSQL 共享内存，需要在允许启动本地进程的环境运行。

验证内容包括：DDL 可创建、building 快照接受事实、快照内关联键拒重、ready 要求证据元数据、ready 快照不可改、ready 后不可追加事实、原事实和已登记契约不可改。

SQL 中的 `scope`、`control_totals`、`evidence` 和修复 `payload` 仍需实现固定 JSON schema、字段语义及大小检查。列默认值不是业务有效值：例如必填标识的空字符串会被 CHECK 拒绝；`-infinity` 表示相应动作尚未发生。不能把默认值当作来源已经确认。

DDL 不实现 Worker 领取与结果原子发布、不实现 Run 状态迁移、权限隔离或资金修复。对应事务义务列在文件结尾，必须由后续服务实现和集成测试落实。

## 正文配图

| 图 | PNG | SVG |
| --- | --- | --- |
| 五层事实与六组核对关系 | [预览](./07-reconciliation-layers.png) | [源文件](./07-reconciliation-layers.svg) |
| 来源与标准模型 | [预览](./08-standard-model-mapping.png) | [源文件](./08-standard-model-mapping.svg) |
| 离线与实时方案 | [预览](./09-batch-stream-options.png) | [源文件](./09-batch-stream-options.svg) |

生成正文 SVG：

```bash
python3 generate_simplified_diagrams.py
```

## 工程附件配图

PNG 为 1600 × 1600，SVG 为可编辑源文件。正文引用 PNG。

| 图 | PNG | SVG |
| --- | --- | --- |
| 模块边界 | [预览](./01-module-boundaries.png) | [源文件](./01-module-boundaries.svg) |
| 模型关系 | [预览](./02-core-model-relations.png) | [源文件](./02-core-model-relations.svg) |
| 输入与运行 | [预览](./03-snapshot-to-run.png) | [源文件](./03-snapshot-to-run.svg) |
| 租约与结果提交 | [预览](./04-worker-lease-and-commit.png) | [源文件](./04-worker-lease-and-commit.svg) |
| 修复与复核 | [预览](./05-case-repair-and-recheck.png) | [源文件](./05-case-repair-and-recheck.svg) |
| 实时扩展与落地 | [预览](./06-stream-batch-and-rollout.png) | [源文件](./06-stream-batch-and-rollout.svg) |

生成 SVG：

```bash
python3 generate_diagrams.py
```

PNG 使用 macOS Quick Look 从上述 SVG 渲染，未引用公众号截图或第三方文章配图。

## 如何继续实践

先读[工程附件](./implementation-details.md)第八节的四笔样例，再运行 `TestCompleteAssociationAndConservation`。观察为什么左右各三条记录会生成四个核对对象，以及把金额放进关联键为什么会改变结果含义。

随后按工程附件 S3 实现持久化运行：先完成 Run 与全任务清单的同事务创建，再实现领取、过期接管和正式提交。在真实 PostgreSQL 中演练旧 Worker 返回、提交响应丢失、取消与汇总竞争。通过这些验收以后，再接案件、回放隔离和修复权限。

# Chronon 最小闭环验收记录

验收日期：2026-11-29（Asia/Shanghai）。业务计算时点另行固定为 UTC 时间。

## 实际部署

- 独立 Colima profile：`chronon-coach`，aarch64，2 CPU / 4 GiB。
- Chronon：`ezvz/chronon@sha256:a3f6b5e1aa85bb23269ebd67fc7e4b0fb2d0cf3e53bc2a45abdc23c95769415c`。
- 镜像内 Spark 3.1.1，Scala 2.12.10；执行限制为 local[2]，driver 1 GiB。
- MongoDB：7.0.16，命名卷持久化；容器上限 512 MiB。
- HTTP 教学桥：`http://127.0.0.1:18087`，内部调用真实 Chronon JVM Fetcher。
- 原有 Docker 默认 context 仍为 `colima`；没有启动 Kind。

## 成功场景

| 场景 | 实际结果 | 本机证据 |
|---|---|---|
| TEMPORAL 历史 Join | 11 月 28 日 12:00：入金 300000、出金 95000；11 月 29 日 00:00：入金 100000、出金 95000 | evidence/backfill-baseline.json |
| 原生 SDK 读取 | inflow_amt_sum_1d=100000，outflow_amt_sum_1d=95000 | evidence/05-native-fetch.log |
| 基线接入已有 Factor/CEL | ratio=0.95，Decision=block | evidence/09-final-baseline.json |
| 仅改变一笔原始出金，再真实回算上传 | 入金 100000、出金 50000、ratio=0.5，Decision=pass | evidence/backfill-low.json、evidence/07-decision-pass.json |
| 仅把 CEL 阈值改成 0.98 | 特征仍为 100000/95000，ratio=0.95，Decision=pass | evidence/12-rule-only-change.json |

最终保留基线：原始 CSV 与 `rapid_outflow.cel` 均为基线版本，MongoDB 当前特征为 100000/95000。

## 拒绝场景

- 未知主体：命令非零退出，报告 feature_missing，没有正常 pass 决策。
- cutoff 晚于快照 10 分钟：命令非零退出。上游特征过期也可能首先表现为表达式因子的 dependency_error；当前引擎错误文本不保证按根因排序。
- 计算过程中：`/health` 返回 503，正常取值请求也被拒绝。重算完成后恢复 200。
- HTTP 适配器测试：小数金额、晚于 cutoff 的快照、错误主体、缺少来源、后端 503 均被拒绝；9007199254740993 的整数值保持精度。
- 在线 Reader 明确拒绝任意历史 ReadAt；固定 SDK 时间读取仅用于当前已物化点。

## 工程验证

在 `app/risk-control-service` 中执行通过：

```bash
GOPATH=/tmp/local-platform-gopath \
GOMODCACHE=/tmp/chronon-coach-go-mod \
GOCACHE=/tmp/local-platform-go-cache \
go test ./... -count=1

GOPATH=/tmp/local-platform-gopath \
GOMODCACHE=/tmp/chronon-coach-go-mod \
GOCACHE=/tmp/local-platform-go-cache \
go test -race ./internal/featureplatform -run TestChronon -count=1 -v

GOPATH=/tmp/local-platform-gopath \
GOMODCACHE=/tmp/chronon-coach-go-mod \
GOCACHE=/tmp/local-platform-go-cache \
go vet ./...
```

需要外部 PostgreSQL、ClickHouse 等环境变量的既有集成测试按其原有条件跳过。本次 Chronon/Mongo 实际闭环通过独立运行、数据查询和决策文件验证，没有把这些环境测试当作已执行。

另已检查 Shell/Python 语法、指南本地链接，并扫描本次源码和文档中的私钥、常见云凭据及令牌特征，未发现真实敏感凭据。MongoDB 密码是仅供隔离实验的显式演示值。

## 资源与范围

最终空闲采样：main 约 46.39 MiB，MongoDB 约 110.2 MiB；虚拟机仍配置 4 GiB。这是容器使用量采样，不能等同于 Mac 上虚拟机进程的完整内存开销。

本轮未建设流任务、生产 Serving、任意历史在线查询、完整不可变历史和发布治理。SDK 每次查询以一个 JVM 进程运行，基线首次端到端约 1048ms，低出金样本约 1120ms；这些数字包含教学包装与进程启动，不能作为生产 Chronon 性能结论。

恢复与释放资源方式见 [教练指南](README.md)。

## 2026-11-30 教练流程复核

新增[零基础练习卡](WORKSHEET.md)与[公众号文章](../../docs/wechat-chronon-feature-engineering-coach-practice.md)，包含三张已经渲染、检查的 PNG 示意图及 SVG 源文件。

本轮重新执行了低出金重算、恢复基线重算，以及只改变规则阈值的完整流程。结果分别为 0.5/pass、0.95/block、0.95/pass，证据位于：

- `evidence/coach-low-final-20261130.json`
- `evidence/coach-baseline-final-20261130.json`
- `evidence/coach-rule98-final-20261130.json`

查询入口补充了可读 UTC 时间和列名；MongoDB 查询补充字段类型。实际验证当前 Spark 3.1.1 需要 `--hiveconf hive.cli.print.header=true` 显示列名。Shell 语法、实际查询、Markdown 本地链接及三张 1600×1600 PNG 均已检查。

本轮没有修改 Go 引擎代码。最终保留基线数据与原始 0.90 阈值，供用户从练习卡第一关开始操作。

缺失主体与过期快照也已通过真实入口复核，分别返回 `feature_missing` 与 `feature_stale`，没有生成正常放行结果。最终健康检查返回 `materialization_ready: true`，计算锁已释放。

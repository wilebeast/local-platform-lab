# 有了状态机，就可以高枕无忧了吗？配套资料

正文：[状态机与业务不变量](../wechat-state-machine-business-invariants-and-fund-safety.md)。本目录保存原创 SVG、PNG、生成脚本与隔离教学实验。

## 配图

| 文件 | 要回答的问题 |
| --- | --- |
| [00 封面](00-cover.png) | 每条指令都合法，为什么仍可能多付？ |
| [01 转换契约](01-transition-contract.png) | 状态之外，事件、条件、动作是什么？ |
| [02 唯一执行名额](02-unique-slot.png) | 联合唯一与条件唯一分别限制什么？ |
| [03 名额与额度](03-slot-and-capacity.png) | 为什么整笔付款与拆分付款需要不同约束？ |
| [04 三份判断范围](04-three-scopes.png) | 指令、申请与账户分别保护什么？ |
| [05 原子转换](05-atomic-transition.png) | 为什么条件正确仍需要事务和并发控制？ |
| [06 结果未知](06-unknown-outcome.png) | 为什么超时不能直接记为失败？ |
| [07 持久化恢复](07-durable-recovery.png) | 进程崩溃后谁继续推进？ |
| [08 评审清单](08-review-checklist.png) | 怎样验证正确、错误与恢复用例？ |

每张 PNG 均有同名 SVG。图是针对本文用例的解释视图，不是已部署系统的现状图。

## 生成与检查

依赖：Python 3 标准库；渲染另需本机 Chrome/Chromium；数据库实验另需 `initdb`、`pg_ctl`、`psql` 在 PATH 中。

在仓库根目录执行：

```bash
python3 docs/state-machine-business-invariants-assets/generate_diagrams.py
python3 docs/state-machine-business-invariants-assets/render_diagrams.py
python3 docs/state-machine-business-invariants-assets/run_lab.py \
  --report /tmp/state-machine-business-invariants-results.json
python3 docs/state-machine-business-invariants-assets/validate_package.py
```

渲染使用临时浏览器配置，不读取个人浏览器数据，不依赖网络图片。可用 `--only 02-unique-slot` 单独渲染某张图。

## 实验范围

[schema.sql](schema.sql) 是有意拆开的教学约束，不是完整付款数据模型。不同表分别演示无汇总约束、错误联合唯一、非失败唯一、仅执行中唯一等情况。

[run_lab.py](run_lab.py) 会删除继承的 PG 连接配置，创建专用临时实例，关闭 TCP 监听，仅使用私有 Unix Socket。结束后停止并清理实例，不连接已有数据库、Kind 或真实渠道。

[验证记录](validation-results.json) 包含 11 组结果：10 组数据库实验、1 组数据库加模拟渠道反例。第 8 组使用两个真实数据库连接，并在 `pg_stat_activity` 中观察第二连接的锁等待；不是单线程演算。第 11 组的渠道记录只是独立 Python 列表，没有网络调用。

第 1、6 组验证的是示例 DML 路径与索引约束，不是对某个状态机框架进行测试。第 7 组比较教学场景中不同申请的金额合计与共享账户金额，不执行真实扣账。金额与业务资格、稳定请求键、不可变历史、外部证据校验和跨服务资金协议尚未实现。

`confirm_demo` 假设上游已验证渠道结果，只演示预期状态与本地申请额度动作的共同提交。零行更新在真实接口中必须进一步区分重放、对象不存在和状态冲突，不能直接当成业务成功。

包检查涵盖相对链接、代码块、脚本语法、SVG/PNG 数量与尺寸、SVG 可重生成和常见敏感模式。它不会重新执行数据库实验，也不能代替生产资金服务验收。

## 资料与编辑

参考来源、视图边界、实际验证及发布摘要见 [sources-and-validation-notes.md](sources-and-validation-notes.md)。

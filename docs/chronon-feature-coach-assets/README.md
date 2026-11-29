# 公众号配图

正文：[风控特征到底是什么？](../wechat-chronon-feature-engineering-coach-practice.md)

| 文件 | 展示的问题 |
|---|---|
| 01-feature-pipeline.png | 交易表、计算、历史结果、在线状态与规则怎样连接 |
| 02-rolling-window.png | 同一主体在两个时间点的窗口为何产生不同值 |
| 03-feature-factor-rule.png | 特征、特征因子、表达式因子、规则与决策的职责 |

PNG 均为 1600×1600，已逐张检查边缘、文字与数据。公众号编辑器中插入 PNG；同名 SVG 为可编辑源文件。

生成 SVG：

```bash
python3 generate_diagrams.py
```

本次在 macOS 上通过 Quick Look 将 SVG 渲染为 PNG。SVG 使用 1200×1200 的正方形画布，避免缩略图输出对非正方形画布产生裁切。

三图是流程与数据示意，不是产品控制台截图。数字对应本轮合成交易及实际回算结果。

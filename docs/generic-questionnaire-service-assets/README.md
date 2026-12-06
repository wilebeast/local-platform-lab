# 通用问卷服务：文章与配图

正文：[别再为每个业务重做“补充资料”：一套通用问卷服务如何设计](../wechat-generic-questionnaire-service-design.md)。

本目录包含一张封面、八张原创正文图、SVG 源文件与生成工具。内容按通用方案与实际代码交叉整理；具体能力与限制见[实现核对说明](implementation-notes.md)。

## 配图目录

| 图 | 回答的问题 | 图片 | 可编辑原图 |
| --- | --- | --- | --- |
| 封面 | 文章视觉入口 | [PNG](00-cover.png) | [SVG](00-cover.svg) |
| 1 | 不同业务到底复用什么，谁拥有业务结果？ | [PNG](01-use-cases-and-boundaries.png) | [SVG](01-use-cases-and-boundaries.svg) |
| 2 | 内容项、模板版本与每轮问卷如何关联？ | [PNG](02-items-and-template-versions.png) | [SVG](02-items-and-template-versions.svg) |
| 3 | Task、每轮问卷、草稿与正式答卷有什么区别？ | [PNG](03-task-rounds-and-submissions.png) | [SVG](03-task-rounds-and-submissions.svg) |
| 4 | 哪些状态允许填写、提交、审核与取消？ | [PNG](04-questionnaire-state-machine.png) | [SVG](04-questionnaire-state-machine.svg) |
| 5 | 文件检查与问卷写事务如何协作？ | [PNG](05-submission-and-transaction.png) | [SVG](05-submission-and-transaction.svg) |
| 6 | 稳定答案键如何与多语言展示配合？ | [PNG](06-answers-and-localization.png) | [SVG](06-answers-and-localization.svg) |
| 7 | 为什么通知任务存表后还需要恢复执行能力？ | [PNG](07-notification-and-recovery.png) | [SVG](07-notification-and-recovery.svg) |
| 8 | 怎样沿一个任务理解两轮资料补充？ | [PNG](08-end-to-end-walkthrough.png) | [SVG](08-end-to-end-walkthrough.svg) |

## 生成和验证

在仓库根目录执行：

```bash
python3 docs/generic-questionnaire-service-assets/generate_diagrams.py
python3 docs/generic-questionnaire-service-assets/render_diagrams.py
python3 docs/generic-questionnaire-service-assets/validate_article.py
```

SVG 生成与文稿检查只使用 Python 标准库。PNG 渲染需要安装 Chrome 或 Chromium，可通过 `--chrome` 显式指定可执行文件。渲染使用独立临时浏览器资料目录，无需网络素材，不读取个人浏览器资料。

正文图原始宽度为 1200，PNG 按 1.5 倍输出；封面原始大小为 1600 × 680。若只修改少数图，可重复使用 `--only 文件名`，省略 `.svg` 后缀。

```bash
python3 docs/generic-questionnaire-service-assets/render_diagrams.py \
  --only 00-cover \
  --only 03-task-rounds-and-submissions
```

发布时使用 PNG，保留 SVG 和生成脚本用于修订。Markdown 中的图片为项目相对路径，粘贴到公众号编辑器后仍需上传图片。本文稿尚不代表已经发布。

`validate_article.py` 检查文档链接、JSON 示例、图片尺寸、脚本语法、SVG 可重复生成及常见敏感字符串；视觉布局和业务语义仍需人工核对。它不连接数据库、不调用业务 RPC，也不代替服务回归测试。

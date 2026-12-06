#!/usr/bin/env python3
"""Generate original questionnaire diagrams using only the Python standard library."""

from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BG, INK, MUTED = "#F6F4EF", "#142E3B", "#526773"
TEAL, BLUE, ORANGE, RED = "#16796F", "#2B5F9E", "#B56724", "#B34944"
PALE, SKY, WARM, ROSE = "#E6F1ED", "#EAF0F8", "#FBEDD9", "#F8E8E4"


class Figure:
    def __init__(self, number, title, subtitle, height=1400, width=1200):
        self.width, self.height = width, height
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
            f'<title>{escape(title)}</title>',
            f'<desc>{escape(subtitle)}</desc>',
            '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#526773"/></marker></defs>',
            '<style>text{font-family:"PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif} .line{fill:none;stroke:#526773;stroke-width:3;stroke-linejoin:round;stroke-linecap:round;marker-end:url(#arrow)}</style>',
            f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        ]
        if number is not None:
            self.rect(60, 48, 70, 52, TEAL, radius=15)
            self.text(95, 84, f"{number:02d}", 29, "#FFFFFF", weight=700, anchor="middle")
            self.text(150, 84, "通用问卷服务 · 业务用例推导", 26, MUTED)
            self.text(60, 151, title, 40, INK, weight=700)
            self.text(60, 195, subtitle, 27, MUTED)

    def rect(self, x, y, w, h, fill="#FFFFFF", stroke=None, radius=22, dash=None):
        attrs = f' stroke="{stroke}" stroke-width="2"' if stroke else ""
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}"{attrs}/>')

    def text(self, x, y, value, size=30, color=INK, weight=400, anchor="start"):
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def lines(self, x, y, values, size=30, color=INK, gap=45, weight=400, anchor="start"):
        for i, value in enumerate(values):
            self.text(x, y + i * gap, value, size, color, weight, anchor)

    def arrow(self, points):
        self.parts.append(f'<polyline points="{points}" class="line"/>')

    def box(self, x, y, w, h, title, lines=(), fill="#FFFFFF", accent=TEAL, title_size=32, body_size=29):
        self.rect(x, y, w, h, fill, accent)
        self.text(x + 28, y + 50, title, title_size, accent, weight=700)
        self.lines(x + 28, y + 101, lines, body_size, gap=44)

    def note(self, values, y=None, fill=PALE, color=TEAL):
        if y is None:
            y = self.height - 165
        self.rect(60, y, self.width - 120, 112, fill)
        self.lines(86, y + 43, values, 28, color, gap=40, weight=600)

    def save(self, name):
        self.text(60, self.height - 18, "资料收集与人工审核｜示例数据均为虚构", 22, MUTED)
        (ROOT / f"{name}.svg").write_text("\n".join(self.parts + ["</svg>"]) + "\n", encoding="utf-8")


def cover():
    f = Figure(None, "通用问卷服务", "从收资料，到可追溯协作", 680, 1600)
    f.rect(0, 0, 1600, 680, INK, radius=0)
    f.rect(85, 80, 360, 54, TEAL, radius=14)
    f.text(111, 117, "业务用例 · 模型 · 实现", 26, "#FFFFFF", weight=600)
    f.text(85, 260, "通用问卷服务", 88, "#FFFFFF", weight=700)
    f.text(89, 345, "从收资料，到可追溯协作", 46, "#D5E9E5", weight=500)
    f.lines(90, 442, ["内容项 → 模板版本 → 每轮问卷", "草稿 → 正式答卷 → 审核记录"], 32, "#D5E9E5", gap=57)
    for x, y, label, sub in [(1095, 123, "要求", "Template"), (1130, 295, "回答", "Submission"), (1165, 467, "结论", "Review")]:
        f.rect(x, y, 320, 133, "#FFFFFF", radius=22)
        f.text(x + 28, y + 55, label, 36, TEAL, weight=700)
        f.text(x + 28, y + 99, sub, 27, MUTED)
    f.text(90, 611, "一套模型，复用资料收集过程，保留每轮处理依据", 29, "#D5E9E5")
    (ROOT / "00-cover.svg").write_text("\n".join(f.parts + ["</svg>"]) + "\n", encoding="utf-8")


def boundaries():
    f = Figure(1, "业务不同，资料收集过程可以复用", "先分清各方拥有的结果，再提炼通用能力", 1370)
    for x, title, lines in [
        (60, "商户入驻", ["经营说明、证明文件", "业务决定是否准入"]),
        (430, "交易审核", ["用途、合同与凭证", "业务决定是否处理"]),
        (800, "账户复核", ["变更说明、相关文件", "业务决定是否更新"]),
    ]:
        f.box(x, 250, 340, 190, title, lines, SKY, BLUE, body_size=27)
        f.arrow(f"{x+170},440 {x+170},490 600,490 600,530")
    f.box(210, 530, 780, 200, "同一套问卷协作", ["发起 → 填写／存草稿 → 提交 → 审核", "继续补充时，新建一轮并保留历史"], PALE)
    f.box(60, 825, 520, 270, "问卷服务拥有", ["内容项与模板版本", "问卷、答卷与审核记录", "状态约束与历史查询"], accent=TEAL)
    f.box(620, 825, 520, 270, "接入业务拥有", ["什么时候需要收资料", "关联哪一笔业务单据", "审核之后的业务动作"], accent=BLUE)
    f.note(["资料审核通过，只说明本次资料的审核结论。", "付款、准入、解限等业务结果仍由业务方裁决。"], y=1170)
    f.save("01-use-cases-and-boundaries")


def versions():
    f = Figure(2, "模板升级，新旧问卷各用各的要求", "内容项可复用；本轮使用哪个版本必须固定", 1380)
    f.box(60, 250, 1080, 180, "可复用内容项 Item", ["11 · payment_purpose · 文本", "12 · contract_copy · 文件"], PALE)
    f.arrow("330,430 330,515")
    f.arrow("870,430 870,515")
    f.box(60, 515, 520, 255, "Template 101 · v1", ["template_key 相同", "合同副本：必填", "升级后：已被替代"], SKY, BLUE)
    f.box(620, 515, 520, 255, "Template 102 · v2", ["template_key 相同", "合同副本：选填", "新版本：可用于新建"], PALE)
    f.arrow("320,770 320,875")
    f.arrow("880,770 880,875")
    f.text(340, 832, "固定引用", 26, MUTED)
    f.text(900, 832, "固定引用", 26, MUTED)
    f.box(60, 875, 520, 220, "旧问卷 Q201", ["template_id = 101", "仍按 v1 校验与读取"], accent=BLUE)
    f.box(620, 875, 520, 220, "新问卷 Q202", ["template_id = 102", "按 v2 校验与读取"], accent=TEAL)
    f.note(["每轮固定选中项；不接收模板之外或本轮未选中的键。", "当前内容项不开放编辑；将来可编辑时需补版本约束。"], y=1170)
    f.save("02-items-and-template-versions")


def rounds():
    f = Figure(3, "草稿是填写进度，下一轮是新的要求", "Task 关联历次问卷；每轮最多一份正式答卷", 1480)
    f.box(60, 245, 1080, 150, "Task 301 · 同账户、同模板的一条收集线索", ["current_questionnaire = 202"], PALE, title_size=32)
    f.arrow("600,395 600,460")
    f.rect(60, 460, 1080, 290, "#FFFFFF", BLUE)
    f.text(88, 512, "第一轮 Q201 · REJECTED", 32, BLUE, weight=700)
    f.text(88, 558, "要求：用途 + 合同｜template_id = 101", 29)
    f.box(90, 590, 490, 125, "Submission 401", ["正式答案保留，不能覆盖"], SKY, BLUE, title_size=29, body_size=26)
    f.box(610, 590, 500, 125, "审核结果", ["驳回原因、审核人、时间"], WARM, ORANGE, title_size=29, body_size=26)
    f.arrow("600,750 600,835")
    f.text(623, 799, "继续补充 → 新建一轮", 28, MUTED)
    f.rect(60, 835, 1080, 340, "#FFFFFF", TEAL)
    f.text(88, 887, "第二轮 Q202 · 当前轮", 32, TEAL, weight=700)
    f.text(88, 933, "要求：只补合同｜本轮提示独立保存", 29)
    f.box(90, 970, 450, 170, "Draft", ["填写中，可覆盖保存", "不是一份正式答卷"], WARM, ORANGE, title_size=30, body_size=27)
    f.arrow("540,1045 650,1045")
    f.text(559, 1018, "提交", 26, MUTED)
    f.box(650, 970, 460, 170, "Submission 402", ["正式提交时创建", "同时删除本轮草稿"], PALE, TEAL, title_size=30, body_size=27)
    f.note(["当前轮按显式指针判断，不能靠最后更新时间猜测。", "旧轮晚到的审核，不得覆盖新轮的任务状态。"], y=1280)
    f.save("03-task-rounds-and-submissions")


def states():
    f = Figure(4, "状态约束：允许正确操作，拒绝错误操作", "当前实现只允许未保存草稿的问卷取消", 1430)
    f.box(380, 250, 440, 145, "CREATED", ["已发起，尚未保存草稿"], SKY, BLUE, title_size=31, body_size=27)
    f.arrow("600,395 600,510")
    f.text(624, 461, "保存草稿", 28, MUTED)
    f.box(380, 510, 440, 155, "DRAFT_SUBMITTED", ["草稿已保存，可继续编辑"], WARM, ORANGE, title_size=29, body_size=27)
    f.arrow("600,665 600,795")
    f.text(624, 734, "完整校验后提交", 28, MUTED)
    f.box(380, 795, 440, 155, "SUBMITTED", ["正式答案固定，等待审核"], PALE, TEAL, title_size=31, body_size=27)
    f.arrow("380,322 190,322 190,510")
    f.text(65, 410, "取消本轮", 28, MUTED)
    f.box(60, 510, 270, 155, "CANCELLED", ["禁止继续填写"], ROSE, RED, title_size=28, body_size=26)
    f.arrow("820,322 1060,322 1060,872 820,872")
    f.text(910, 443, "直接提交", 28, MUTED)
    f.text(885, 489, "也要完整校验", 26, MUTED)
    f.arrow("600,950 600,1000 300,1000 300,1080")
    f.arrow("600,1000 900,1000 900,1080")
    f.text(112, 1054, "审核通过", 27, MUTED)
    f.text(720, 1054, "审核驳回", 27, MUTED)
    f.box(60, 1080, 480, 145, "APPROVED", ["保留提交与审核记录"], PALE, TEAL, title_size=31, body_size=27)
    f.box(660, 1080, 480, 145, "REJECTED", ["继续补充：另开新问卷"], ROSE, RED, title_size=31, body_size=27)
    f.note(["正式提交后不改答案；驳回不让旧问卷退回草稿。", "创建下一轮须检查当前轮状态，并锁定同一任务。"], y=1270)
    f.save("04-questionnaire-state-machine")


def transaction():
    f = Figure(5, "文件 RPC 在事务外，状态检查回到事务内", "缩短锁的持有时间，同时防止校验期间状态发生变化", 1450)
    f.box(60, 250, 1080, 205, "① 短事务：读取问卷要求", ["检查归属、可编辑状态，解析本轮选中内容项", "得到本次校验所需的模板与文件要求"], SKY, BLUE)
    f.arrow("600,455 600,535")
    f.box(60, 535, 1080, 225, "② 事务外：读取可信文件元数据", ["文件服务确认：存在、归属、可用性等", "校验已经填写的内容；正式提交还须检查完整性", "这一阶段不持有最终写事务的锁"], WARM, ORANGE, body_size=28)
    f.arrow("600,760 600,845")
    f.box(60, 845, 1080, 330, "③ 最终写事务：重新确认并一起提交", ["锁 Task → 锁 Questionnaire → 再查归属与状态", "写入正式 Submission", "删除 Draft，更新 Questionnaire 与当前 Task", "追加操作日志 → 提交事务"], PALE, TEAL, body_size=29)
    f.note(["数据库事务保证内部数据一起提交。", "外部文件的版本、删除与留存，还需要文件服务契约。"], y=1240)
    f.save("05-submission-and-transaction")


def localization():
    f = Figure(6, "答案靠稳定的 key，展示文案按语言解析", "语言变化不改变答案关联，业务对象映射交给消费方", 1410)
    f.box(60, 250, 1080, 200, "程序关联：item_key 保持稳定", ["answers.payment_purpose = 用户填写的用途", "documents：contract_copy → doc_demo_1"], PALE, TEAL)
    f.arrow("320,450 320,545")
    f.arrow("880,450 880,545")
    f.box(60, 545, 520, 200, "中文展示", ["名称：交易用途", "文件项：合同副本"], SKY, BLUE)
    f.box(620, 545, 520, 200, "英文展示", ["名称：Payment purpose", "文件项：Contract copy"], SKY, BLUE, body_size=28)
    f.rect(60, 845, 1080, 280, "#FFFFFF", TEAL)
    f.text(88, 896, "页面组装的可信入口", 32, TEAL, weight=700)
    f.lines(88, 953, ["① 接入层先检查账户权限与问卷归属", "② 问卷返回内容引用，接入层批量读取指定语言", "③ 组装名称、说明、本轮提示与用户答案", "④ 业务方用 item_key 映射自己的业务字段"], 29, gap=45)
    f.note(["不同语言不改 item_key；不依赖中文标题取答案。", "缺失翻译须有明确约定，当前不自动回退另一种语言。"], y=1210)
    f.save("06-answers-and-localization")


def notification():
    f = Figure(7, "记下通知意图，还需要能恢复的执行器", "实线框是当前行为；虚线框是后续建议", 1470)
    f.box(60, 250, 1080, 195, "当前：一个本地数据库事务", ["Task + Questionnaire + 日志 + 各渠道通知任务", "要么一起提交，要么一起回滚"], PALE, TEAL, body_size=29)
    f.arrow("600,445 600,560")
    f.text(624, 508, "事务提交后", 28, MUTED)
    f.box(60, 560, 1080, 220, "当前：进程内触发发送", ["调用通知服务；每渠道最多尝试 2 次", "结果回写为已发送或失败", "下游受理成功，不等于用户已经阅读"], SKY, BLUE)
    f.box(60, 870, 1080, 190, "故障窗口：提交后、发送前进程退出", ["数据库里有记录，但当前缺少后台领取与补发闭环", "不能把持久化记录描述成已经可靠送达"], ROSE, RED, body_size=28)
    f.rect(60, 1150, 1080, 165, "#FFFFFF", ORANGE, dash="10 8")
    f.text(88, 1202, "后续建议：独立、可恢复的执行器", 32, ORANGE, weight=700)
    f.lines(88, 1250, ["领取与租约 · 退避重试 · 幂等／查单 · 积压监控"], 28)
    f.text(60, 1393, "取消问卷不追取消已触发通知；页面按问卷当前状态拒绝填写。", 27, MUTED)
    f.save("07-notification-and-recovery")


def walkthrough():
    f = Figure(8, "从发起到使用结果，沿同一任务走一遍", "练习时逐步检查：要求、状态、答案与业务动作分别属于谁", 1660)
    steps = [
        ("定义内容与模板", "文本用途 + 文件合同；模板 101 固定 v1 要求", TEAL, PALE),
        ("发起第一轮", "创建 Task 301、Q201；同事务写通知意图", BLUE, SKY),
        ("保存草稿，再正式提交", "草稿可以不完整；正式提交创建 Submission 401", TEAL, PALE),
        ("审核本轮资料", "公开原因与内部备注分开；已提交答案不能改", BLUE, SKY),
        ("驳回后新建第二轮", "同一 Task 下创建 Q202，只要求补交合同", ORANGE, WARM),
        ("业务使用审核结果", "问卷提供资料与审核结论，业务自行决定后续动作", TEAL, PALE),
    ]
    for i, (title, body, color, fill) in enumerate(steps):
        y = 260 + i * 190
        if i:
            f.arrow(f"105,{y-40} 105,{y}")
        f.rect(65, y, 80, 80, color, radius=24)
        f.text(105, y + 54, str(i + 1), 37, "#FFFFFF", weight=700, anchor="middle")
        f.box(185, y, 955, 150, title, [body], fill, color, body_size=28)
    f.note(["沿 task_id 回看各轮：哪版要求、哪份答案、谁审核、当前轮是谁。", "资料收集过程统一，业务结果的所有权保持清楚。"], y=1480)
    f.save("08-end-to-end-walkthrough")


if __name__ == "__main__":
    for generate in [cover, boundaries, versions, rounds, states, transaction, localization, notification, walkthrough]:
        generate()
    print("Generated 1 cover and 8 original SVG figures.")

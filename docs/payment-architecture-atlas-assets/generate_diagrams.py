#!/usr/bin/env python3
"""Original payment architecture atlas. SVG output, Python standard library only."""

from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
INK, MUTED = "#19324d", "#536980"
BLUE, GREEN, ORANGE, PURPLE = "#2861bd", "#087e70", "#af6419", "#7753ad"
BG, BORDER = "#f4f7fb", "#d6e1ee"


def el(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def text(svg, x, y, value, size=26, color=INK, weight=400, anchor="start"):
    node = el(svg, "text", x=x, y=y, fill=color, font_size=size, font_weight=weight,
              text_anchor=anchor,
              font_family="PingFang SC,Noto Sans CJK SC,Microsoft YaHei,sans-serif")
    node.text = value


def units(value):
    return sum(1 if unicodedata.east_asian_width(c) in "WF" else 0.57 for c in value)


def wrap(value, width, size):
    lines, current = [], ""
    for char in value:
        if current and units(current+char)*size > width:
            lines.append(current)
            current = ""
        current += char
    if current:
        lines.append(current)
    return lines


def canvas(number, title, subtitle, height=1400):
    svg = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "width": "1200",
                             "height": str(height), "viewBox": f"0 0 1200 {height}"})
    el(svg, "rect", width=1200, height=height, fill=BG)
    defs = el(svg, "defs")
    for name, color in [("blue", BLUE), ("green", GREEN), ("muted", MUTED), ("orange", ORANGE)]:
        marker = el(defs, "marker", id=f"arrow-{name}", viewBox="0 0 10 10", refX=9,
                    refY=5, markerWidth=7, markerHeight=7, orient="auto")
        el(marker, "path", d="M0 0 L10 5 L0 10 Z", fill=color)
    assert units(title)*38 <= 1080, title
    assert units(subtitle)*24 <= 1080, subtitle
    text(svg, 60, 52, f"支付系统图谱   /   {number:02d}", 23, BLUE, 600)
    text(svg, 60, 108, title, 38, weight=650)
    text(svg, 60, 158, subtitle, 24, MUTED)
    return svg


def box(svg, x, y, w, h, title, body=(), color=BLUE, size=25, title_size=29):
    assert units(title)*title_size <= w-46, (title, w)
    lines = [part for line in body for part in wrap(line, w-52, size)]
    line_height = size+11
    assert not lines or 82+(len(lines)-1)*line_height+10 <= h, (title, lines, h)
    el(svg, "rect", x=x, y=y, width=w, height=h, rx=18, fill="white", stroke=BORDER, stroke_width=2)
    el(svg, "rect", x=x, y=y+16, width=6, height=h-32, rx=3, fill=color)
    text(svg, x+25, y+42, title, title_size, color, 600)
    for i, line in enumerate(lines):
        text(svg, x+25, y+82+i*line_height, line, size)


def label(svg, x, y, value, size=23, color=MUTED):
    width = units(value)*size+22
    el(svg, "rect", x=x-width/2, y=y-size+1, width=width, height=size+11,
       fill=BG, rx=5)
    text(svg, x, y, value, size, color, anchor="middle")


def arrow(svg, points, caption=None, at=None, color=BLUE, dashed=False):
    marker = {BLUE: "blue", GREEN: "green", ORANGE: "orange", MUTED: "muted"}[color]
    attrs = dict(d="M"+" L".join(f"{x} {y}" for x, y in points), fill="none",
                 stroke=color, stroke_width=3, marker_end=f"url(#arrow-{marker})")
    if dashed:
        attrs["stroke_dasharray"] = "9 7"
    el(svg, "path", **attrs)
    if caption:
        assert at is not None
        label(svg, *at, caption, color=color)


def note(svg, x, y, w, lines, color=MUTED, size=25):
    rendered = [part for line in lines for part in wrap(line, w, size)]
    for i, line in enumerate(rendered):
        text(svg, x, y+i*(size+12), line, size, color)


def footer(svg, value):
    height = int(svg.attrib["height"])
    assert units(value)*23 <= 1080, value
    text(svg, 60, height-42, value, 23, MUTED)


def save(name, svg):
    ET.indent(svg)
    (ROOT/f"{name}.svg").write_bytes(ET.tostring(svg, encoding="utf-8", xml_declaration=True)+b"\n")


def context():
    svg = canvas(1, "先画平台边界 再画内部服务", "上下文视图 · 实线为信息请求，虚线为结果返回；此图不表示现金流")
    box(svg, 60, 245, 460, 125, "消费者", ["购买商品、发起支付"], GREEN)
    box(svg, 680, 245, 460, 125, "商户系统", ["创建收款意图、查询业务结果"], GREEN)
    box(svg, 260, 515, 680, 160, "支付平台 · 本文设计边界", ["拥有商户侧契约、业务状态与资金归属", "取得并核对外部处理证据"], BLUE)
    arrow(svg, [(290, 370), (290, 440), (410, 440), (410, 515)], "支付交互", (350, 432))
    arrow(svg, [(910, 370), (910, 440), (790, 440), (790, 515)], "创建 / 查询", (850, 432))
    box(svg, 60, 865, 500, 160, "银行与账户提供方", ["账户流水、回款及付款结果", "资金证据来自外部账户体系"], GREEN)
    box(svg, 640, 865, 500, 160, "外部支付机构", ["收款、退款、查询等渠道能力", "卡组织及发卡行可折叠在其背后"], GREEN)
    arrow(svg, [(380, 675), (380, 760), (270, 760), (270, 865)], "查询 / 付款指令", (300, 748))
    arrow(svg, [(100, 865), (100, 650), (260, 650)], "银行结果", (155, 635), dashed=True)
    arrow(svg, [(800, 675), (800, 865)], "渠道请求", (800, 765))
    arrow(svg, [(1050, 865), (1050, 730), (940, 730), (940, 650)], "回调 / 查单结果", (1020, 715), dashed=True)
    note(svg, 60, 1140, 1080, ["外部成功与平台业务完成分别确认。", "平台内部记录不能冒充外部机构出具的证据。"], size=29)
    footer(svg, "教学上下文：不是厂商内部架构；平台是否承接现金依具体业务模式。")
    save("01-system-context", svg)


def milestones():
    svg = canvas(2, "一笔收款 有多个完成点", "正常主线 · 应收 100 元，服务费 2 元，商户应得 98 元；本例不垫资")
    steps = [
        ("① 支付条件满足 · 100 元", ["取得本例要求的收款确认；不等于银行现金已到账。"], BLUE),
        ("② 资金归属入账 · 98 + 2", ["确认商户应付款 98 与已赚取收入 2。"], PURPLE),
        ("③ 渠道回款确认 · 100 元", ["银行到账证据与渠道应收核销相互匹配。"], GREEN),
        ("④ 商户资金可用 · 98 元", ["满足回款、到期与风险条件后，允许申请使用。"], BLUE),
        ("⑤ 对外付款完成 · 98 元", ["达到约定完成条件；付款义务按确认结果履行。"], GREEN),
    ]
    for i, (title, body, color) in enumerate(steps):
        y = 225+i*202
        box(svg, 60, y, 1080, 135, title, body, color, 27)
        if i < 4:
            arrow(svg, [(600, y+135), (600, y+190)], color=MUTED)
    footer(svg, "箭头是本例推进关系，不代表全部同步，也不规定所有产品使用相同资格。")
    save("02-business-milestones", svg)


def modules():
    svg = canvas(3, "先确定谁拥有事实 再决定拆几个服务", "目标逻辑模块 · 箭头表示使用能力；模块框不是 Pod 或数据库数量")
    box(svg, 60, 225, 740, 120, "接入：商户 API / 收银台", ["鉴权、参数与对外契约"], BLUE)
    box(svg, 60, 445, 345, 180, "支付与退款", ["意图、尝试结果", "接受规则、退款资格"], BLUE, 24, 28)
    box(svg, 455, 445, 345, 180, "渠道能力", ["路由、操作、查单", "外部结果标准化"], GREEN, 24, 28)
    arrow(svg, [(250, 345), (250, 445)], "业务命令", (250, 400))
    arrow(svg, [(405, 520), (455, 520)])
    box(svg, 60, 795, 220, 195, "计费 / 清分", ["费用依据", "金额归属"], PURPLE, 24, 26)
    box(svg, 320, 795, 220, 195, "结算 / 付款", ["到期与来源", "对外执行进度"], PURPLE, 24, 26)
    box(svg, 580, 795, 220, 195, "账本", ["资金约束", "凭证与预占"], PURPLE, 24, 26)
    arrow(svg, [(210, 625), (210, 710), (170, 710), (170, 795)], "归属计算", (170, 700))
    arrow(svg, [(310, 625), (310, 685), (690, 685), (690, 795)], "受控记账", (605, 675))
    arrow(svg, [(320, 890), (280, 890)])
    arrow(svg, [(540, 890), (580, 890)])
    box(svg, 60, 1110, 740, 130, "渠道适配器 · 属于渠道能力内部", ["调用已选渠道，将外部协议映射为标准事实"], GREEN, 25, 28)
    arrow(svg, [(740, 625), (820, 625), (820, 1060), (740, 1060), (740, 1110)], "渠道内部使用", (730, 1048))
    box(svg, 870, 250, 270, 175, "风控", ["产生决策", "业务应用决策"], ORANGE, 24, 28)
    box(svg, 870, 600, 270, 175, "商户通知", ["投递业务结果", "独立恢复"], ORANGE, 24, 28)
    box(svg, 870, 950, 270, 175, "对账", ["比较独立事实", "跟进差异"], ORANGE, 24, 28)
    note(svg, 870, 1200, 270, ["横切能力", "关系按用例补充"], size=23)
    footer(svg, "未画出的依赖需用具体用例补充；任何模块都不能绕过事实所有者直接改表。")
    save("03-logical-modules", svg)


def identities():
    svg = canvas(4, "业务身份 渠道身份 凭证身份分别保留", "对象关系视图 · 箭头为关联导航，不表示全部同库或同步创建")
    box(svg, 380, 230, 440, 125, "PaymentOrder O1", ["应收 100；最多接受一笔收款"], BLUE, 24, 28)
    box(svg, 380, 520, 440, 180, "Payment P1 / P2", ["一次实际支付尝试", "同一记录保存过程与结果"], BLUE, 25, 28)
    arrow(svg, [(600, 355), (600, 520)], "1 : N", (600, 445))
    box(svg, 60, 520, 260, 180, "ChannelOperation", ["OP1：逻辑操作", "原操作重发不新收款"], GREEN, 23, 23)
    box(svg, 880, 520, 260, 180, "Refund", ["关联原 Payment", "保存独立退款结果"], ORANGE, 24, 28)
    arrow(svg, [(380, 600), (320, 600)], "操作", (350, 590))
    arrow(svg, [(820, 600), (880, 600)], "退款", (850, 590))
    box(svg, 60, 930, 340, 180, "ProviderEvent", ["E1：原始外部证据", "保留外部引用及验签结果"], GREEN, 24, 27)
    box(svg, 600, 930, 540, 180, "Journal / Postings", ["以业务引用关联 Payment 或 Refund", "账本拥有凭证，业务模块拥有业务状态"], PURPLE, 25, 28)
    arrow(svg, [(190, 700), (190, 930)], "关联渠道引用", (190, 825), color=MUTED)
    arrow(svg, [(650, 700), (650, 820), (870, 820), (870, 930)], "业务入账引用 1 : N", (820, 805), color=MUTED)
    arrow(svg, [(1010, 700), (1010, 930)], "退款入账引用", (1010, 865), color=MUTED)
    note(svg, 60, 1210, 1080, ["订单身份：merchant_order_no；尝试身份：payment_id。", "渠道身份：operation_id / provider_reference；凭证另有业务入账键。"], size=25)
    footer(svg, "Payment 已包含尝试与结果，不再另建 PaymentAttempt；关系不代表写入权限。")
    save("04-domain-identities", svg)


def lifelines(svg, names, xs, top, bottom):
    for name, x in zip(names, xs):
        el(svg, "rect", x=x-115, y=top, width=230, height=65, rx=12,
           fill="white", stroke=BORDER, stroke_width=2)
        text(svg, x, top+42, name, 26, BLUE, 600, "middle")
        el(svg, "path", d=f"M{x} {top+65} V{bottom}", stroke="#a9b8c9",
           stroke_width=2, stroke_dasharray="8 7", fill="none")


def message(svg, x1, x2, y, caption, dashed=False):
    arrow(svg, [(x1, y), (x2, y)], dashed=dashed)
    label(svg, (x1+x2)/2, y-17, caption, 22, BLUE)


def sequence():
    svg = canvas(5, "正常支付怎样推进 把交接顺序画出来", "教学时序 · 上半段取得渠道事实，下半段确认账务并安排通知", 1740)
    xs = [160, 450, 750, 1040]
    lifelines(svg, ["商户", "支付", "平台渠道", "外部机构"], xs, 230, 975)
    message(svg, 160, 450, 360, "① 创建 O1 / P1")
    message(svg, 450, 750, 480, "② 可靠交接支付命令")
    message(svg, 750, 1040, 600, "③ 执行已持久化 OP1")
    message(svg, 1040, 750, 720, "④ 受理 / 处理中", True)
    message(svg, 1040, 750, 840, "⑤ 回调确认；可靠接收", True)
    message(svg, 750, 450, 960, "⑥ 交接标准收款事实", True)
    note(svg, 60, 1040, 1080, ["同步响应也可能直接确认结果；本图选择异步分支。", "接收应答与业务处理分开，事务边界在图 8 展开。"], size=25)
    lifelines(svg, ["支付", "账本", "商户通知"], [200, 600, 1000], 1170, 1600)
    message(svg, 200, 600, 1300, "⑦ 先确定归属，再交接入账")
    message(svg, 600, 200, 1410, "⑧ 凭证及余额已提交", True)
    message(svg, 200, 1000, 1540, "⑨ 本例业务完成；独立投递商户通知")
    footer(svg, "本例最终完成依赖所需账务确认；箭头本身没有必达和自动回滚能力。")
    save("05-happy-path-sequence", svg)


def states():
    svg = canvas(6, "两笔渠道成功 只接受一笔订单履约", "异常走查 · P2 先成功、P1 再迟到；不代表允许未知时自动换路")
    xs = [60, 445, 830]
    titles = ["Payment P1", "PaymentOrder O1", "Payment P2"]
    rows = [
        [["渠道结果：unknown"], ["尚未绑定有效收款"], ["新尝试已创建"]],
        [["仍在恢复原操作"], ["effective = P2", "等待所需账务确认"], ["渠道结果：succeeded", "用途：accepted"]],
        [["渠道结果：succeeded", "用途：surplus"], ["不再换成 P1", "履约关系仍指向 P2"], ["保留原成功及归属"]],
    ]
    for i, row in enumerate(rows):
        y = 230+i*285
        for j, body in enumerate(row):
            box(svg, xs[j], y, 310, 185, titles[j], body,
                ORANGE if i == 2 and j == 0 else BLUE, 24, 25)
            if i < 2:
                arrow(svg, [(xs[j]+155, y+185), (xs[j]+155, y+273)], color=MUTED)
    note(svg, 60, 1170, 1080, ["渠道结果、账务进度、收款用途、退款与通知分别表达。", "P1 多收资金单独入账和处置，不重复增加商户应付款。"], size=26)
    footer(svg, "这是有时间方向的状态走查，不是把所有状态组合成同一个枚举。")
    save("06-states-and-late-success", svg)


def recovery():
    svg = canvas(7, "超时只说明未知 恢复先看原操作", "恢复决策图 · 首次选路与已有未知操作的恢复，是不同决策")
    box(svg, 260, 225, 680, 125, "调用超时 / 响应丢失", ["保留原 Payment、OP 与请求内容"], ORANGE)
    box(svg, 260, 470, 680, 135, "按原引用取得可靠结果", ["查单、回调，或协议保证的同键重试"], BLUE)
    arrow(svg, [(600, 350), (600, 470)], "不能直接断言失败", (600, 415), color=ORANGE)
    for x, title, color in [(60, "确认成功", GREEN), (445, "确认终态失败", BLUE), (830, "仍然未知", ORANGE)]:
        box(svg, x, 795, 310, 100, title, color=color, title_size=28)
    arrow(svg, [(400, 605), (400, 700), (215, 700), (215, 795)], color=GREEN)
    arrow(svg, [(600, 605), (600, 795)])
    arrow(svg, [(800, 605), (800, 700), (985, 700), (985, 795)], color=ORANGE)
    box(svg, 60, 1030, 310, 190, "应用原结果", ["原操作幂等确认", "不再重复收款"], GREEN, 24, 27)
    box(svg, 445, 1030, 310, 190, "按资格开启新尝试", ["先确认不会再成功", "再选择方式 / 渠道"], BLUE, 24, 24)
    box(svg, 830, 1030, 310, 190, "继续恢复 / 调查", ["同键须符合渠道契约", "不盲目换键再扣款"], ORANGE, 24, 26)
    for x in [215, 600, 985]:
        arrow(svg, [(x, 895), (x, 1030)], color=MUTED)
    footer(svg, "查不到不必然等于未受理；结果未知不能靠重试次数耗尽变成失败。")
    save("07-timeout-recovery", svg)


def transactions():
    svg = canvas(8, "本地一起提交 跨库可靠交接", "分库参考设计 · 每个框是一笔本地事务；跨框允许重复，必须幂等", 1500)
    steps = [
        ("T1 · 平台渠道库", ["已验证证据 + 渠道确认结果 + 结果 Outbox", "提交只证明本地完成，不代表支付侧已接收"], GREEN),
        ("T2 · 支付库", ["Inbox + Payment 结果 + accepted / surplus 归属", "订单接受关系 + 按对应归属准备入账 Outbox"], BLUE),
        ("T3 · 账本库", ["Inbox + 入账键 + Journal / Postings + 余额", "约束满足后提交，并写 LedgerPosted Outbox"], PURPLE),
        ("T4 · 支付库", ["Inbox + 账务确认 + 本例相应业务完成结果", "同一事务内写商户通知 Outbox；送达另行确认"], BLUE),
    ]
    for i, (title, body, color) in enumerate(steps):
        y = 225+i*285
        box(svg, 60, y, 1080, 180, title, body, color, 26)
        if i < 3:
            arrow(svg, [(600, y+180), (600, y+273)], "Relay / CDC → MQ → 消费方", (600, y+235))
    note(svg, 60, 1395, 1080, ["入账已成功、确认丢失：查询或重试原业务键，不能换新键再记。"], size=25)
    footer(svg, "Outbox 不提供跨库原子性；账本去重与资金约束仍需在本地事务中完成。")
    save("08-transactions-and-handoffs", svg)


def ledger():
    svg = canvas(9, "100 元收款 怎样变成 98 元付款", "平台视角 · 费用已赚取，无渠道费和垫资；借贷均为元", 1530)
    entries = [
        (225, 195, "J1 · 收款确认与归属", ["借：渠道应收资产 100", "贷：商户待结算负债 98", "贷：平台服务费收入 2"], BLUE),
        (485, 150, "J2 · 渠道回款、银行到账已确认", ["借：平台银行现金资产 100", "贷：渠道应收资产 100"], GREEN),
        (700, 150, "J3 · 满足条件，资金转为可用", ["借：商户待结算负债 98", "贷：商户可用负债 98"], PURPLE),
        (915, 150, "J4 · 批准付款，原子预占", ["借：商户可用负债 98", "贷：商户付款预占负债 98"], BLUE),
        (1130, 150, "J5 · 付款完成且现金扣出已确认", ["借：商户付款预占负债 98", "贷：平台银行现金资产 98"], GREEN),
    ]
    for i, (y, h, title, body, color) in enumerate(entries):
        box(svg, 60, y, 1080, h, title, body, color, 28)
        if i < 4:
            arrow(svg, [(600, y+h), (600, entries[i+1][0]-12)], color=MUTED)
    note(svg, 60, 1380, 1080, ["J3 / J4 不改变现金。若只确认出账、尚未完成交付，需另建在途表达。"], size=25)
    footer(svg, "五张 Journal 各自完整平衡；J1 不是银行到账，J5 不能用于仍未知的付款。")
    save("09-ledger-money-journey", svg)


def race():
    svg = canvas(10, "退款和结算 必须竞争同一份资金许可", "竞态分支 · J3 后可用 98 元；退款 20 元与付款 98 元同时申请")
    box(svg, 60, 235, 480, 145, "退款请求 · 20 元", ["取得预占确认后，才允许渠道执行"], ORANGE, 25, 29)
    box(svg, 660, 235, 480, 145, "结算付款 · 98 元", ["旧余额查询不构成资金使用许可"], BLUE, 25, 29)
    box(svg, 250, 570, 700, 205, "账本的同一权威资金预算", ["校验可用金额与建立预占必须原子完成", "预占真实影响其他资金操作的可用判定", "取得的是执行许可，尚不是付款成功"], PURPLE, 26, 29)
    arrow(svg, [(300, 380), (300, 470), (420, 470), (420, 570)], "申请预占 20", (355, 457), color=ORANGE)
    arrow(svg, [(900, 380), (900, 470), (780, 470), (780, 570)], "申请预占 98", (850, 457))
    box(svg, 60, 975, 480, 170, "若退款先占 20", ["退款资金受限；可用剩 78", "渠道未知期间继续保留限制"], ORANGE, 25, 29)
    box(svg, 660, 975, 480, 170, "原付款 98 不获许可", ["按规则重算、等待或安排其他来源", "不能拿原查询值直接对外付款"], BLUE, 25, 29)
    arrow(svg, [(420, 775), (420, 860), (300, 860), (300, 975)], color=ORANGE)
    arrow(svg, [(780, 775), (780, 860), (900, 860), (900, 975)])
    note(svg, 60, 1245, 1080, ["付款先占满时，退款也不能复用这份资金。", "外部强制扣款或拒付需要另有风险准备，不一定经过本地许可。"], size=25)
    footer(svg, "本例服务费不退、退款由商户承担；对账发现差异，预占约束执行当下的资格。")
    save("10-refund-payout-race", svg)


def reconciliation():
    svg = canvas(11, "对账检查事实之间的关系 不强求金额全相等", "事实关系视图 · 箭头标识核对关系，不表示调用方向或现金流", 1550)
    box(svg, 60, 225, 500, 130, "业务订单事实", ["订单要求、接受的收款与归属"], BLUE)
    box(svg, 60, 555, 310, 175, "支付侧记录", ["Payment / Refund", "业务处理及确认进度"], BLUE, 24, 27)
    box(svg, 445, 555, 310, 175, "平台渠道记录", ["本地操作与确认结果", "是平台内部记录"], GREEN, 24, 27)
    box(svg, 830, 555, 310, 175, "外部原始交易", ["另行取得的渠道明细", "不能由本地表冒充"], GREEN, 24, 27)
    arrow(svg, [(215, 355), (215, 555)], "C1 足额与归属", (215, 465), color=MUTED)
    arrow(svg, [(370, 640), (445, 640)], "C2a", (407, 625), color=MUTED)
    arrow(svg, [(755, 640), (830, 640)], "C2b", (793, 625), color=MUTED)
    box(svg, 60, 960, 500, 170, "资金账务事实", ["应收、凭证与账户角色", "C6：分录 ↔ 余额投影"], PURPLE, 25, 29)
    box(svg, 640, 960, 500, 170, "外部渠道结算与回款", ["收款、退款、渠道费等组成", "回款引用与应结净额"], GREEN, 25, 29)
    arrow(svg, [(215, 730), (215, 960)], "C3 该记、重记、错记", (230, 850), color=MUTED)
    arrow(svg, [(560, 1045), (640, 1045)], "C4", (600, 1030), color=MUTED)
    box(svg, 640, 1295, 500, 130, "银行资金事实", ["银行流水、到账与实际扣出"], GREEN)
    arrow(svg, [(890, 1130), (890, 1295)], "C5 回款与到账", (890, 1220), color=MUTED)
    arrow(svg, [(640, 1360), (310, 1360), (310, 1130)], "C5 现金与核销", (400, 1345), color=MUTED)
    footer(svg, "实时发现交接延迟；固定范围的离线外部明细核对补充完整性覆盖。")
    save("11-reconciliation-relations", svg)


def runtime():
    svg = canvas(12, "部署要补上实例、存储和故障恢复通道", "一种拆分部署示例 · N 由实测决定；此图不是当前集群或可用性承诺")
    box(svg, 60, 230, 500, 200, "交易运行单元", ["Payment API × N / 后台任务", "拥有支付库、Inbox、Outbox", "新命令需可靠持久化才承诺受理"], BLUE, 25, 29)
    box(svg, 640, 230, 500, 200, "渠道运行单元", ["Receiver / Executor × N", "拥有渠道库、证据及操作进度", "慢调用与未知操作独立恢复"], GREEN, 25, 29)
    box(svg, 60, 690, 1080, 130, "内部消息基础设施 · 非外部商户 Webhook", ["Relay / CDC 负责交接；消费者按容量、预算与业务约束推进"], PURPLE, 25, 28)
    arrow(svg, [(280, 430), (280, 690)], "命令 / 结果交接", (310, 565))
    arrow(svg, [(340, 690), (340, 430)])
    arrow(svg, [(860, 430), (860, 690)], "命令 / 结果交接", (890, 565))
    arrow(svg, [(920, 690), (920, 430)])
    box(svg, 60, 1080, 500, 190, "账本运行单元", ["Ledger API / Worker × N", "拥有账本库、凭证、余额和预占", "按原业务键查询或幂等恢复"], PURPLE, 25, 29)
    box(svg, 640, 1080, 500, 190, "通知与对账运行单元", ["分别拥有任务状态与恢复进度", "独立限流；对账扫描不拖垮主链路", "外部通知失败不重跑支付"], ORANGE, 25, 29)
    arrow(svg, [(280, 820), (280, 1080)], "入账 / 确认", (310, 955))
    arrow(svg, [(340, 1080), (340, 820)])
    arrow(svg, [(890, 820), (890, 1080)], "事件 / 证据输入", (890, 955))
    footer(svg, "线为主要消息交接；外部机构见图 1，完整网络、密钥与高可用设计需继续细化。")
    save("12-runtime-and-isolation", svg)


def cover():
    svg = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "width": "1600",
                             "height": "680", "viewBox": "0 0 1600 680"})
    el(svg, "rect", width=1600, height=680, fill="#142e49")
    el(svg, "rect", x=80, y=74, width=8, height=48, rx=4, fill="#60d3b5")
    text(svg, 112, 111, "支付系统设计 · 原创图谱", 33, "#b5cce4", 500)
    text(svg, 80, 245, "支付架构，别只画服务", 76, "white", 650)
    text(svg, 80, 340, "12 张图，串起交易、资金与故障恢复", 45, "#e2ecf6", 500)
    text(svg, 1480, 244, "12", 148, "#60d3b5", 650, "end")
    for x, title, hint in [(80, "边界与对象", "谁拥有哪种事实"),
                           (575, "时序与状态", "成功到底完成了什么"),
                           (1070, "事务与资金", "失败以后从哪里恢复")]:
        el(svg, "rect", x=x, y=430, width=450, height=135, rx=18,
           fill="#213f5b", stroke="#45627d", stroke_width=1)
        text(svg, x+24, 480, title, 37, "#60d3b5", 600)
        text(svg, x+24, 530, hint, 28, "#e2ecf6")
    text(svg, 80, 636, "从一笔 100 元收款开始，补齐超时、退款与结算竞态", 29, "#b5cce4")
    save("00-cover", svg)


def main():
    for draw in [context, milestones, modules, identities, sequence, states, recovery,
                 transactions, ledger, race, reconciliation, runtime]:
        draw()
    cover()
    print("Generated 12 original payment architecture SVG diagrams and one cover.")


if __name__ == "__main__":
    main()

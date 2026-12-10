#!/usr/bin/env python3
"""Generate original SVG teaching figures. No third-party images or packages."""

import json
from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent
INK, MUTED = "#172d45", "#52667e"
BLUE, GREEN, PURPLE, RED = "#285cbd", "#087b67", "#7553ab", "#b84347"


def el(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {key.replace("_", "-"): str(value)
                                      for key, value in attrs.items()})


def text(svg, x, y, value, size=29, color=INK, weight=400, anchor="start"):
    node = el(svg, "text", x=x, y=y, fill=color, font_size=size,
              font_weight=weight, text_anchor=anchor,
              font_family="PingFang SC,Noto Sans CJK SC,Microsoft YaHei,sans-serif")
    node.text = value


def canvas(title, subtitle):
    svg = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "width": "1200",
                             "height": "1200", "viewBox": "0 0 1200 1200"})
    el(svg, "rect", width=1200, height=1200, fill="#f4f7fb")
    defs = el(svg, "defs")
    marker = el(defs, "marker", id="arrow", viewBox="0 0 10 10", refX=9, refY=5,
                markerWidth=7, markerHeight=7, orient="auto")
    el(marker, "path", d="M0 0 L10 5 L0 10 Z", fill=MUTED)
    text(svg, 60, 76, title, 42, weight=650)
    text(svg, 60, 126, subtitle, 26, MUTED)
    return svg


def card(svg, x, y, width, height, title, lines, color=BLUE, size=29):
    el(svg, "rect", x=x, y=y, width=width, height=height, rx=20,
       fill="white", stroke="#d8e2ef", stroke_width=2)
    el(svg, "rect", x=x, y=y+18, width=6, height=height-36, rx=3, fill=color)
    text(svg, x+27, y+46, title, 31, color, 600)
    for index, line in enumerate(lines):
        text(svg, x+27, y+91+index*43, line, size)


def arrow(svg, path):
    el(svg, "path", d=path, fill="none", stroke=MUTED, stroke_width=3,
       marker_end="url(#arrow)")


def save(name, svg):
    ET.indent(svg)
    (ROOT/f"{name}.svg").write_bytes(ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def main():
    c = json.loads((ROOT/"case.json").read_text())
    amount, merchant, fee = [c[name]//100 for name in
                             ("payment_minor", "merchant_entitlement_minor", "service_fee_minor")]
    svg = canvas("用户付款 平台到账 商户可用 并不同步", "同一笔 100 元订单的不同完成点；非统一渠道时序规范")
    rows = [
        ("付款已按本例契约确认", [f"渠道应收 {amount}；商户待结算 {merchant}；平台收入 {fee}。",
                              "这一步仍不证明平台现金账户已经到账。"], BLUE),
        ("渠道款实际到账", ["平台现金 100，渠道应收结清。", "商户仍可能需要等待到期和资格条件。"], PURPLE),
        ("商户取得使用许可", ["本例到期且满足条件后，商户可用变为 98。", "预占、限制和真实付款资金来源仍需检查。"], GREEN),
        ("商户付款完成", ["按本例付款契约确认交付 98，相关在途结清。", "后续仍可能发生退款、争议与追偿。"], BLUE),
    ]
    for i, (title, lines, color) in enumerate(rows):
        y=180+i*230
        card(svg,60,y,1080,185,title,lines,color,30)
        if i<3:
            arrow(svg,f"M600 {y+185} V{y+220}")
    text(svg,60,1135,"每个成功都要说明对象、事实来源和允许推进的下一步。",28,MUTED)
    save("01-many-completion-points",svg)

    svg=canvas("先有业务问题 再有模块职责", "逻辑职责可以在一个应用中实现；不要求八个微服务")
    rows=[
        ("支付", "哪一次尝试产生真实收款，哪笔满足订单履约？", BLUE),
        ("计费", "按哪版合同、哪种基数和舍入方式收多少费用？", PURPLE),
        ("清分", "这 100 元分别归属于哪些主体？", GREEN),
        ("结算", "哪些应付款满足条件，本次纳入多少金额？", BLUE),
        ("付款", "实际向渠道提交什么，结果与恢复进行到哪一步？", PURPLE),
        ("账本", "账户、分录、余额与资金许可是否满足约束？", GREEN),
        ("风控", "当前风险如何判断，需要哪些受控动作？", BLUE),
        ("对账", "业务、渠道、账本与现金差异是否闭合？", PURPLE),
    ]
    for i,(title,meaning,color) in enumerate(rows):
        y=165+i*120
        el(svg,"rect",x=60,y=y,width=1080,height=105,rx=18,fill="white",stroke="#d8e2ef",stroke_width=2)
        text(svg,86,y+39,title,29,color,600)
        text(svg,86,y+80,meaning,28)
    text(svg,60,1168,"职责以结果所有权区分，部署边界由真实容量和协作问题决定。",27,MUTED)
    save("02-business-responsibilities",svg)

    svg=canvas("100 元的归属 与现金到账是两件事", "平台记账视角；本例服务费已满足收入确认条件，暂不计渠道成本")
    card(svg,60,185,1080,160,"J1 借方 渠道应收资产 100",[
        "渠道欠平台的钱增加，不代表平台现金已增加。"],BLUE,30)
    arrow(svg,"M600 345 V395 H310 V440")
    arrow(svg,"M600 395 H890 V440")
    card(svg,60,450,500,230,"贷方 商户待结算 98",[
        "平台对商户的负债", "资金归属已确定", "是否可用要等下一组条件"],GREEN,27)
    card(svg,640,450,500,230,"贷方 平台服务费收入 2",[
        "平台本笔已经赚取的收入", "按教学合同确认", "收入不等于现金即时到账"],PURPLE,27)
    card(svg,60,760,1080,160,"J2 渠道款真正到账",[
        "借 平台现金 100；贷 渠道应收 100。"],BLUE,31)
    card(svg,60,975,1080,130,"同一凭证完整入账",[
        "Journal 管完整记账；Posting 是每条账户借记或贷记。"],GREEN,28)
    text(svg,60,1165,"100 = 98 + 2；借贷相等之后，还要检查业务与资金约束。",27,MUTED)
    save("03-one-hundred-allocation",svg)

    svg=canvas("预占 与银行实际付款分别记录", "正常结算分支，不加入后面拒付案例的额外资本")
    rows=[
        ("J4 取得付款许可",["商户可用 98 → 0；付款预占 0 → 98。", "平台现金仍为 100，尚未证明银行已经付出。"],BLUE),
        ("J5 确认银行已经出账",["现金 100 → 2；付款在途资产 0 → 98。", "商户付款预占仍为 98，继续等待交付结果。"],PURPLE),
        ("J6 确认按本例契约完成付款",["付款预占 98 → 0；付款在途 98 → 0。", "商户已收到 98；平台本笔现金净留存 2。"],GREEN),
    ]
    for i,(title,lines,color) in enumerate(rows):
        y=190+i*285
        card(svg,60,y,1080,220,title,lines,color,30)
        if i<2:
            arrow(svg,f"M600 {y+220} V{y+275}")
    text(svg,60,1130,"受理、银行出账、最终交付各有证据；未知结果保留占用。",28,MUTED)
    save("04-payout-and-in-transit",svg)

    svg=canvas("超时之后 先确认原操作的结果", "银行可能已经执行，只是响应没有回到平台")
    card(svg,60,180,1080,160,"先持久化 ChannelOperation",[
        "付款单、渠道、接入账户、原请求 ID、金额与币种。"],BLUE,29)
    arrow(svg,"M600 340 V385")
    card(svg,60,395,500,210,"平台发起付款 98",[
        "请求已发出", "等待响应超时", "本地 outcome = unknown"],PURPLE,27)
    card(svg,640,395,500,210,"渠道可能已执行",[
        "银行已处理原请求", "响应丢失或回调延迟", "超时不会自动撤回付款"],RED,27)
    arrow(svg,"M560 460 H640")
    card(svg,60,695,1080,185,"围绕原操作恢复",[
        "原引用查询；或在渠道明确允许时使用原键幂等重放。",
        "没有安全查询和重放契约时，保留未知并核查。"],GREEN,28)
    card(svg,60,945,1080,155,"不能换新 ID 或换渠道 再付一次",[
        "本地锁、租约到期和重试次数，都不能证明旧请求没执行。"],RED,27)
    text(svg,60,1160,"成功只确认一次；失败或可靠取消的证据决定能否释放许可。",27,MUTED)
    save("05-timeout-and-recovery",svg)

    svg=canvas("退款与提现 不能同时花掉同一份钱", "商户可用 98；退款商户份额 39.20；另一笔提现申请 70")
    card(svg,60,180,500,135,"退款申请",["占用商户 39.20"],BLUE,30)
    card(svg,640,180,500,135,"提现申请",["占用商户 70"],PURPLE,30)
    arrow(svg,"M310 315 V355 H510 V405")
    arrow(svg,"M890 315 V355 H690 V405")
    card(svg,60,415,1080,175,"同一权威资金许可入口",[
        "可用 ≥ 申请金额，才允许原子预占。",
        "许可、预占身份、凭证与余额变化在本地事务一起提交。"],GREEN,28)
    arrow(svg,"M600 590 V645 H310 V695")
    arrow(svg,"M600 645 H890 V695")
    card(svg,60,705,500,200,"退款先占用",[
        "剩余可用 58.80", "不足再提 70", "提现不能继续外部执行"],BLUE,27)
    card(svg,640,705,500,200,"提现先占用",[
        "剩余可用 28", "不足再占用 39.20", "退款进入待资金等受控流程"],PURPLE,26)
    card(svg,60,975,1080,130,"39.20 + 70 = 109.20 > 98",[
        "事前资金许可防止超用；事后对账负责发现差异。"],RED,29)
    save("06-refund-payout-race",svg)

    svg=canvas("已经结算 仍可能产生追偿损失", "独立拒付分支：初始股东资本 200；原服务费 2 不退；金额单位 元")
    for x,label in [(80,"阶段"),(730,"现金"),(920,"追偿应收")]:
        text(svg,x,215,label,29,MUTED,600)
    rows=[("初始资本",200,0), ("收到原款 100",300,0), ("支付商户 98",202,0),
          ("实际被扣回 100",102,100), ("追回 30",132,70), ("确认核销剩余 70",132,0)]
    for i,(label,cash,recovery) in enumerate(rows):
        y=285+i*80
        el(svg,"line",x1=60,y1=y+28,x2=1140,y2=y+28,stroke="#d8e2ef",stroke_width=2)
        text(svg,80,y,label,30)
        text(svg,730,y,str(cash),32,BLUE,600)
        text(svg,920,y,str(recovery),32,PURPLE,600)
    card(svg,60,825,1080,135,"写出应收 不等于现金已经回收",[
        "追偿权与可回收性要有依据；不能靠负余额隐藏风险。"],RED,29)
    card(svg,60,1010,1080,125,"期末权益 132 = 初始资本 200 + 收入 2 − 费用 70",[
        "借贷平衡不保证没有损失；风险会侵蚀权益。"],GREEN,28)
    save("07-dispute-and-loss",svg)

    svg=canvas("对账检查什么 事前又要守住什么", "核对外部事实、业务事实、凭证、实际资金与结算来源")
    rows=[
        ("渠道 ↔ 业务",["哪个渠道单真的成功、失败或仍未知？", "检查遗漏、重复与迟到结果。"],BLUE),
        ("业务 ↔ 账本",["同一经济事件是否正确且唯一入账？", "检查未入账、金额与资金归属错误。"],PURPLE),
        ("账本现金 ↔ 银行或服务商流水",["实际收支、在途、费用、退汇能否解释？", "不同资金账户分开匹配，不提前制造到账。"],GREEN),
        ("应付来源 ↔ 结算与付款",["哪些来源已纳入、已付出、还待确认？", "防止重复结出，发现进度与事实不一致。"],BLUE),
    ]
    for i,(title,lines,color) in enumerate(rows):
        card(svg,60,180+i*225,1080,180,title,lines,color,29)
    text(svg,60,1140,"预占防止资金竞争；对账发现差异并推动可审计恢复。",28,MUTED)
    save("08-reconciliation-and-controls",svg)
    print("Generated eight original SVG figures.")


if __name__ == "__main__":
    main()

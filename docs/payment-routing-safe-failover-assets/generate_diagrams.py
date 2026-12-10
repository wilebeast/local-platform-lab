#!/usr/bin/env python3
"""Original payment-routing diagrams, built with Python standard-library SVG."""

from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
INK, MUTED = "#172d45", "#52667e"
BLUE, GREEN, PURPLE, RED = "#285cbd", "#087b67", "#7553ab", "#b84347"


def el(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def text(svg, x, y, value, size=29, color=INK, weight=400, anchor="start"):
    node = el(svg, "text", x=x, y=y, fill=color, font_size=size,
              font_weight=weight, text_anchor=anchor,
              font_family="PingFang SC,Noto Sans CJK SC,Microsoft YaHei,sans-serif")
    node.text = value


def canvas(number, title, subtitle):
    svg = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "width": "1200",
                             "height": "1200", "viewBox": "0 0 1200 1200"})
    el(svg, "rect", width=1200, height=1200, fill="#f4f7fb")
    defs = el(svg, "defs")
    marker = el(defs, "marker", id="arrow", viewBox="0 0 10 10", refX=9, refY=5,
                markerWidth=7, markerHeight=7, orient="auto")
    el(marker, "path", d="M0 0 L10 5 L0 10 Z", fill=MUTED)
    text(svg, 60, 52, f"支付路由 · 图 {number:02d}", 23, BLUE, 600)
    text(svg, 60, 108, title, 40, weight=650)
    text(svg, 60, 154, subtitle, 26, MUTED)
    return svg


def card(svg, x, y, width, height, title, lines, color=BLUE, size=29):
    el(svg, "rect", x=x, y=y, width=width, height=height, rx=20,
       fill="white", stroke="#d8e2ef", stroke_width=2)
    el(svg, "rect", x=x, y=y+18, width=6, height=height-36, rx=3, fill=color)
    text(svg, x+27, y+46, title, 31, color, 600)
    for i, line in enumerate(lines):
        text(svg, x+27, y+91+i*43, line, size)


def arrow(svg, path):
    el(svg, "path", d=path, fill="none", stroke=MUTED, stroke_width=3,
       marker_end="url(#arrow)")


def footer(svg, value):
    text(svg, 60, 1150, value, 26, MUTED)


def save(name, svg):
    ET.indent(svg)
    (ROOT/f"{name}.svg").write_bytes(ET.tostring(svg, encoding="utf-8", xml_declaration=True) + b"\n")


def main():
    svg = canvas(1, "一次超时 怎样变成两笔收款", "教学订单 O1：应收 200 元；不代表真实渠道处理时延")
    rows = [
        ("10:00:00  提交 A", "A 开始处理原请求", BLUE),
        ("10:00:03  等待超时", "平台未知 ≠ A 没有执行", PURPLE),
        ("10:00:04  错误切到 B", "另一条收款指令已发出", RED),
        ("10:00:05  B 成功", "O1 用 B 的 200 元履约", GREEN),
        ("10:00:08  A 迟到成功", "仍需保留 A 的 200 元事实", RED),
    ]
    for i, (title, line, color) in enumerate(rows):
        y = 208 + i*156
        el(svg, "circle", cx=83, cy=y+49, r=11, fill=color)
        if i < 4:
            el(svg, "path", d=f"M83 {y+61} V{y+194}", stroke="#c9d6e6", stroke_width=3)
        card(svg, 125, y, 1015, 126, title, [line], color, 29)
    footer(svg, "外部共收 400 元；订单只履约一次，仍需退回多收的 200 元。")
    save("01-double-charge-timeline", svg)

    svg = canvas(2, "一张订单 可以对应两笔真实收款", "不同对象分别解释订单意图、执行身份与资金事实")
    card(svg, 230, 210, 740, 140, "PaymentOrder O1", ["应收 200；effective_payment_id = P-B"], BLUE, 28)
    arrow(svg, "M600 350 V390 H310 V430")
    arrow(svg, "M600 390 H890 V430")
    card(svg, 60, 440, 500, 230, "尝试 AT-A → 操作 OP-A", ["原渠道 A，稳定请求身份", "重复网络提交仍是 OP-A", "迟到确认 Payment P-A"], PURPLE, 27)
    card(svg, 640, 440, 500, 230, "尝试 AT-B → 操作 OP-B", ["新渠道 B，新的收款意图", "与 A 无跨渠道幂等保证", "确认 Payment P-B"], BLUE, 27)
    arrow(svg, "M310 670 V740")
    arrow(svg, "M890 670 V740")
    card(svg, 60, 750, 500, 210, "P-A：多收款 200", ["保留收款事实", "不转为商户可用", "关联退款 R-A"], RED, 28)
    card(svg, 640, 750, 500, 210, "P-B：订单归属 200", ["通过订单原子裁决", "用于一次履约", "记录相应资金归属"], GREEN, 28)
    footer(svg, "一次归属不能抹掉第二次收款；模型数量不等于微服务数量。")
    save("02-order-attempt-operation", svg)

    svg = canvas(3, "先有资格 再比较优劣 最后取许可", "C 更便宜，但不支持 CNY：成本无法抵消硬限制")
    card(svg, 60, 210, 1080, 190, "① 资格筛选", ["商户、方式、币种、金额、凭据、认证与账户状态。", "A 合格；B 合格；C 排除：currency_unsupported。"], BLUE, 29)
    arrow(svg, "M600 400 V445")
    card(svg, 60, 455, 1080, 190, "② 合格候选排序", ["教学成本：A 1.20 元；B 1.60 元。", "本例优先 A，并保存选择原因与规则版本。"], PURPLE, 29)
    arrow(svg, "M600 645 V690")
    card(svg, 60, 700, 1080, 190, "③ 原子取得执行许可", ["A 只剩一份容量：两个请求不能都凭快照通过。", "取得许可后，保存操作身份；额度不足则排队或重选。"], GREEN, 28)
    card(svg, 60, 965, 1080, 130, "订单提交权也要受控", ["防止两个并发入口各自创建可执行的收款尝试。"], RED, 28)
    footer(svg, "选中某个接入，不等于已经允许创建或提交另一笔收款。")
    save("03-eligibility-ranking-permit", svg)

    svg = canvas(4, "同一个字符串 不提供跨渠道幂等", "幂等保证来自接收方契约，并有范围、参数与有效期")
    card(svg, 60, 210, 1080, 130, "原操作键 collect-op-a", ["相同逻辑操作、相同参数，在约定范围内恢复。"], BLUE, 29)
    arrow(svg, "M600 340 V390 H310 V440")
    arrow(svg, "M600 390 H890 V440")
    card(svg, 60, 450, 500, 250, "渠道 A 的幂等域", ["第一次：产生收款 P-A", "第二次：恢复 P-A", "A 共收 200 元", "前提：契约仍然有效"], GREEN, 27)
    card(svg, 640, 450, 500, 250, "渠道 B 的幂等域", ["同字符串是 B 的首次请求", "产生另一笔收款 P-B", "B 也收 200 元", "B 不知道 A 执行过什么"], RED, 27)
    card(svg, 60, 785, 1080, 200, "平台还要有不同层次的约束", ["事件键去重投递；交易键去重收款事实。", "订单原子归属防止重复履约；退款额度防止超退。", "这些保护不能互相替代。"], PURPLE, 28)
    footer(svg, "示意为两个独立服务商；真实幂等范围以各渠道操作契约为准。")
    save("04-idempotency-boundaries", svg)

    svg = canvas(5, "未知结果先恢复 不能自动改走 B", "本文采用保守策略：旧操作仍可能收款时，不开启新收款")
    card(svg, 60, 210, 1080, 150, "原操作 OP-A：pending / unknown", ["保留原渠道、账户、请求键、金额币种与提交证据。"], PURPLE, 28)
    arrow(svg, "M600 360 V400 H310 V445")
    arrow(svg, "M600 400 H890 V445")
    card(svg, 60, 455, 500, 220, "恢复原操作", ["原引用查询", "或契约允许的原键重放", "超期核查与对账"], BLUE, 27)
    card(svg, 640, 455, 500, 220, "这些不证明结束", ["查单暂未找到", "HTTP 超时或协程取消", "本地 Worker 租约到期"], RED, 27)
    arrow(svg, "M310 675 V735 H600 V780")
    card(svg, 60, 790, 1080, 190, "可信最终失败 / 可靠取消", ["先证明旧操作按契约不会再收款。", "再检查失败原因、订单资格与新路径条件。"], GREEN, 29)
    footer(svg, "取消已受理仍可能在处理中；本地停止等待不会撤回远端业务。")
    save("05-unknown-recovery-state", svg)

    svg = canvas(6, "两笔真实收款 只能一次用于履约", "假设 B 先在本地事务中取得有效归属；手续费暂忽略")
    card(svg, 60, 210, 500, 150, "P-B 确认 200", ["先竞争订单有效归属"], BLUE, 28)
    card(svg, 640, 210, 500, 150, "P-A 确认 200", ["迟到也必须登记事实"], PURPLE, 28)
    arrow(svg, "M310 360 V410 H600 V450")
    arrow(svg, "M890 360 V410 H600")
    card(svg, 60, 460, 1080, 160, "订单条件更新 / 原子裁决", ["仅在未支付、订单开放且金额币种相符时取得归属。"], GREEN, 28)
    arrow(svg, "M600 620 V660 H310 V705")
    arrow(svg, "M600 660 H890 V705")
    card(svg, 60, 715, 500, 235, "B 取得归属", ["O1 paid，使用 P-B", "一次履约", "商户应得 200"], GREEN, 28)
    card(svg, 640, 715, 500, 235, "A 未取得归属", ["P-A 保留，多收款 200", "不加入商户可用", "稳定引用创建 R-A"], RED, 27)
    footer(svg, "总收款 400 = 订单归属 200 + 多收待退 200；退款另有额度约束。")
    save("06-effective-payment-and-refund", svg)

    svg = canvas(7, "停止新流量 仍要处理存量资金", "渠道熔断与恢复预算必须说明限制的具体动作")
    card(svg, 60, 210, 1080, 155, "A 异常：停止或限制新收款提交", ["新请求只能选择仍合格的其他接入；不能搬走旧未知操作。"], RED, 27)
    rows = [
        ("原操作查询", "继续确认已提交请求的最终结果", BLUE),
        ("Webhook 处理", "继续接收、验证、持久化与解释证据", PURPLE),
        ("退款与核查", "继续恢复多收款与其他未完成资金工作", GREEN),
    ]
    for i, (title, line, color) in enumerate(rows):
        card(svg, 60, 430+i*185, 1080, 145, title, [line], color, 29)
    footer(svg, "各通道预算仍受渠道总配额约束；恢复采用限速、退避与重试预算。")
    save("07-new-traffic-and-recovery", svg)

    svg = canvas(8, "从选路到恢复 每一步都有负责人", "逻辑职责图：框不代表必须独立部署的微服务")
    rows = [
        ("支付：订单资格 / 尝试 / 收款归属", ["决定业务允许什么，以及哪笔收款用于履约。"], BLUE),
        ("渠道域：路由 → 操作编排 → 协议适配", ["选择合格接入，持久化身份，按渠道契约提交与恢复。"], PURPLE),
        ("可信结果：响应 / 回调 / 查单 / 对账", ["保留证据；按渠道交易身份幂等登记真实收款。"], BLUE),
        ("资金归属 / 退款 / 账本 / 通知", ["各自持久化与恢复；局部失败不重跑整条收款。"], GREEN),
    ]
    for i, (title, lines, color) in enumerate(rows):
        y = 210+i*216
        card(svg, 60, y, 1080, 155, title, lines, color, 28)
        if i < 3:
            arrow(svg, f"M600 {y+155} V{y+205}")
    footer(svg, "路由规则可回滚；已经发出的资金请求必须沿原身份继续收敛。")
    save("08-safe-routing-architecture", svg)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Original reconciliation SVG diagrams; Python standard library only."""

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
    text(svg, 60, 52, f"支付对账 · 图 {number:02d}", 23, BLUE, 600)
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
    svg = canvas(1, "合计都是 500 元 归属却错了", "教学案例：商户乙多拿 100 元且无法追回时，可能形成平台损失")
    card(svg, 60, 220, 500, 175, "渠道与原订单", ["P-A / 商户甲：300 元", "P-B / 商户乙：200 元"], BLUE, 29)
    card(svg, 640, 220, 500, 175, "本地给商户记账", ["P-A / 商户甲：200 元", "P-B / 商户乙：300 元"], RED, 29)
    card(svg, 60, 470, 500, 150, "左侧合计", ["2 笔，共 500 元"], BLUE, 31)
    card(svg, 640, 470, 500, 150, "右侧合计", ["2 笔，共 500 元"], GREEN, 31)
    text(svg, 600, 552, "=", 48, MUTED, 600, "middle")
    card(svg, 60, 710, 1080, 220, "逐笔比较：少记 100 + 多记 100", ["净差额是 0，错误不会因此自行消失。", "商户甲仍需补足，商户乙多取的部分需要追回。", "总额、逐笔结果与业务归属必须一起核对。"], RED, 29)
    footer(svg, "任务执行完成 ≠ 业务核对通过；结论必须注明范围与输入版本。")
    save("01-equal-total-wrong-owner", svg)

    svg = canvas(2, "同一笔资金 不同阶段核对不同关系", "主案例以元计：收款 300，退款 20，渠道费用 9")
    rows = [
        ("① 交易结果", ["P1 收款 100；P2 收款 200。", "P1 两笔各退 10；收款、退款各自确认。"], BLUE),
        ("② 渠道结算组成", ["P1：100 - 20 - 3 = 77。", "P2：200 - 0 - 6 = 194；合计 271。"], PURPLE),
        ("③ 银行实际到账", ["有独立费用证据时：269 入账 + 2 扣费 = 271。", "无费用证据时：2 元仍是待调查差异。"], GREEN),
    ]
    for i, (title, lines, color) in enumerate(rows):
        y = 220 + i*280
        card(svg, 60, y, 1080, 210, title, lines, color, 30)
        if i < 2:
            arrow(svg, f"M600 {y+210} V{y+267}")
    footer(svg, "渠道处理费与平台向商户收取的服务费，是两种不同的费用。")
    save("02-three-reconciliation-contracts", svg)

    svg = canvas(3, "一个 JOIN 为什么把 77 算成 354", "P1 一笔收款 100；两笔退款各 10；两项费用分别为 1、2")
    text(svg, 115, 250, "收款", 30, BLUE, 600)
    text(svg, 455, 250, "退款", 30, BLUE, 600)
    text(svg, 810, 250, "费用", 30, BLUE, 600)
    for i, fee in enumerate((1, 2, 1, 2)):
        y = 290+i*106
        el(svg, "rect", x=60, y=y, width=1080, height=82, rx=12, fill="white", stroke="#d8e2ef")
        for x, value in ((115, "100"), (455, "10"), (810, str(fee))):
            text(svg, x, y+52, value, 33)
    card(svg, 60, 760, 500, 205, "直接联表求和", ["收款 400；退款 40", "费用 6", "错误净额：354"], RED, 28)
    card(svg, 640, 760, 500, 205, "先按粒度归并", ["收款 100；退款 20", "费用 3", "正确净额：77"], GREEN, 28)
    footer(svg, "先检查重复与孤立明细，再按身份、币种和业务关系聚合。")
    save("03-join-cardinality-trap", svg)

    svg = canvas(4, "业务发生时间 不是证据收到时间", "同一笔收款跨越午夜：按错误日期分组会制造两天的差异")
    card(svg, 60, 220, 1080, 165, "23:59:58 渠道收款成功", ["业务发生时间落在前一天；渠道按其约定口径出账。"], BLUE, 29)
    arrow(svg, "M600 385 V440")
    card(svg, 60, 450, 1080, 165, "00:00:04 平台收到回调", ["证据次日才到达，不表示业务次日才发生。"], PURPLE, 29)
    arrow(svg, "M600 615 V670")
    card(svg, 60, 680, 1080, 210, "本轮 Run 同时固定两类边界", ["业务范围：核对哪个期间、时区与业务日。", "观察范围：证据截至何时、包含哪些文件修订。", "输入不完整时，应报告不可判定。"], GREEN, 29)
    footer(svg, "半开区间避免重复边界；它不能自动消除双方业务日口径差异。")
    save("04-business-time-and-evidence-time", svg)

    svg = canvas(5, "实时与周期对账 覆盖不同盲区", "实时能更早发现问题，但不能证明外部账单已经完整")
    card(svg, 60, 220, 500, 390, "实时链路", ["业务事件 / CDC", "关联身份、状态与金额", "计时器发现超期缺失", "尽早告警与控制风险", "迟到数据继续收敛"], BLUE, 28)
    card(svg, 640, 220, 500, 390, "周期核对", ["独立渠道账单", "银行流水与期末余额", "验证文件范围与完整性", "检查实时链路漏掉什么", "固定输入可重复核算"], PURPLE, 28)
    arrow(svg, "M310 610 V690 H600 V750")
    arrow(svg, "M890 610 V690 H600")
    card(svg, 60, 760, 1080, 200, "共同进入同一套差异调查", ["保留每次观察；区分合理迟到、输入问题与真实错误。", "Watermark 是处理进度判断，不是银行最终确认。", "对账发现历史偏差，资金许可约束后续动作。"], GREEN, 28)
    footer(svg, "两侧都从同一份错误数据生成，可能一起错、一起对平。")
    save("05-stream-and-batch-controls", svg)

    svg = canvas(6, "关闭差异 需要新证据证明已解决", "发送了修复命令，不等于业务和账务已经恢复一致")
    rows = [
        ("发现 / 等待证据", "记录范围、首次观察与下一次核查时间。", BLUE),
        ("调查 / 提出方案", "确认事实与责任，确定允许的业务修复。", PURPLE),
        ("授权 / 执行", "按风险控制授权，沿稳定命令身份恢复。", BLUE),
        ("再次核对", "检查原差异消失，且没有引入新的错误。", GREEN),
        ("已验证解决 / 其他明确结论", "区分真实修复、误报与已解释的时间差。", GREEN),
    ]
    for i, (title, line, color) in enumerate(rows):
        y = 210+i*177
        card(svg, 60, y, 1080, 135, title, [line], color, 28)
        if i < 4:
            arrow(svg, f"M600 {y+135} V{y+165}")
    footer(svg, "正常迟到可按规则自动收敛；资金副作用要经过受控业务入口。")
    save("06-difference-investigation-and-repair", svg)

    svg = canvas(7, "统一对账平台 不成为另一个余额写入者", "框为逻辑职责，不规定微服务数量或具体存储产品")
    card(svg, 60, 215, 1080, 140, "证据接入：原始文件 / 事件 / 本地快照", ["可信来源、完整性与修订版本；保留可追溯原文。"], BLUE, 29)
    arrow(svg, "M600 355 V400")
    card(svg, 60, 410, 1080, 140, "标准化与核对：身份 / 粒度 / 规则 / Run", ["确定比较关系；保存输入、规则与结果。"], PURPLE, 29)
    arrow(svg, "M600 550 V595")
    card(svg, 60, 605, 1080, 140, "差异调查：证据 / 责任 / 方案 / 授权", ["判断问题原因与允许动作，不直接修改业务余额。"], BLUE, 28)
    arrow(svg, "M600 745 V790")
    card(svg, 60, 800, 1080, 185, "业务与账本：受控执行 → 新证据复核", ["业务模块拥有资金操作，账本拥有凭证与余额约束。", "稳定业务身份、可靠交接和幂等恢复分别落实。"], GREEN, 28)
    footer(svg, "发现问题、执行修复、验证解决，分别有自己的完成点。")
    save("07-reconciliation-platform-boundaries", svg)

    svg = canvas(8, "六个实验 从算对总额到安全修复", "只用 CSV、JSON、Python 标准库和临时 SQLite 数据库")
    items = [
        ("① 合计相等", ["两边都是 500 元", "仍找到两处金额错配"], BLUE),
        ("② 联表放大", ["错误结果 354 元", "正确结果 77 元"], RED),
        ("③ 输入门禁", ["账单未到齐", "阻断正常核对结论"], PURPLE),
        ("④ 差额证据", ["269 + 2 = 271", "费用无证据不通过"], BLUE),
        ("⑤ 固定运行", ["原 Run 幂等恢复", "换输入或规则会冲突"], PURPLE),
        ("⑥ 修复重试", ["本地提交后结果丢失", "重连后只有一次效果"], GREEN),
    ]
    for i, (title, lines, color) in enumerate(items):
        x, y = (60 if i % 2 == 0 else 640), 230+(i//2)*255
        card(svg, x, y, 500, 205, title, lines, color, 28)
    footer(svg, "教学演算与本地持久化验证，不代表真实渠道或分布式并发已验收。")
    save("08-six-coaching-experiments", svg)


if __name__ == "__main__":
    main()

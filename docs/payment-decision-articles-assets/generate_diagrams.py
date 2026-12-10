#!/usr/bin/env python3
"""Original article illustrations; SVG generation uses Python's standard library."""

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
    text(svg, 60, 76, title, 43, weight=650)
    text(svg, 60, 127, subtitle, 27, MUTED)
    return svg


def card(svg, x, y, width, height, title, lines, color=BLUE, size=29):
    el(svg, "rect", x=x, y=y, width=width, height=height, rx=20,
       fill="white", stroke="#d8e2ef", stroke_width=2)
    el(svg, "rect", x=x, y=y + 20, width=6, height=height - 40, rx=3, fill=color)
    text(svg, x + 27, y + 48, title, 32, color, 600)
    for index, line in enumerate(lines):
        text(svg, x + 27, y + 94 + index * 45, line, size)


def arrow(svg, path):
    el(svg, "path", d=path, fill="none", stroke=MUTED, stroke_width=3,
       marker_end="url(#arrow)")


def save(name, svg):
    ET.indent(svg)
    (ROOT / f"{name}.svg").write_bytes(ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def main():
    sample = json.loads((ROOT / "metric_examples.json").read_text())
    svg = canvas("四种结果 不要共用一个 success", "线上卡收单示例；每类事实都有自己的来源与完成条件")
    cards = [
        ("平台风控", ["按平台规则决定是否继续：pass / block", "放行不代表发卡行一定批准。"], BLUE),
        ("持卡人认证", ["记录 3DS 等认证链路的结果", "认证通过不等于支付授权成功。"], PURPLE),
        ("支付授权", ["记录批准、拒绝，以及尚未确认的结果", "取得授权不等于平台现金已到账。"], GREEN),
        ("资金处理", ["区分 Capture 与后续渠道结算进度", "按对应资金事实与记账政策推进。"], BLUE),
    ]
    for index, (title, lines, color) in enumerate(cards):
        y = 180 + index * 230
        card(svg, 60, y, 1080, 185, title, lines, color, 31)
    text(svg, 60, 1125, "逻辑阶段可由渠道组合处理，不要求每笔都有四次独立调用。", 28, MUTED)
    save("01-payment-facts", svg)

    svg = canvas("用户回跳后 服务端仍要确认结果", "回跳不证明银行已经批准，也不授权额外发起一次付款")
    card(svg, 60, 180, 1080, 130, "前端完成认证交互", [
        "用本平台流程引用回到页面，刷新本次订单进度。"], PURPLE, 30)
    arrow(svg, "M600 310 V365")
    card(svg, 60, 375, 1080, 175, "服务端核对绑定 查询可信结果", [
        "核对订单、尝试与认证上下文，关联原渠道操作。",
        "用可信响应、验签通知或原操作查询确认结果。"], GREEN, 29)
    arrow(svg, "M600 550 V590 H310 V635")
    arrow(svg, "M600 590 H890 V635")
    card(svg, 60, 645, 500, 190, "授权明确拒绝", [
        "认证历史继续保留", "付款未完成，不能因此发货"], RED, 27)
    card(svg, 640, 645, 500, 190, "授权批准 Capture 待处理", [
        "按产品契约显示授权或处理中", "继续原流程，不能提前当作结算"], BLUE, 26)
    card(svg, 60, 925, 1080, 175, "结果未知 单独进入恢复", [
        "按原操作查单或依据渠道契约幂等重试。",
        "不能因超时换新 ID，再付一次。"], PURPLE, 30)
    text(svg, 60, 1160, "渠道若自动继续授权，回跳处理就不应额外再发起授权。", 28, MUTED)
    save("02-auth-recovery", svg)

    svg = canvas("成功率变好 订单转化却可能下降", "两组独立合成样本，各 10000 个有效订单；不代表真实实验")
    for index, cohort in enumerate(sample["cohorts"]):
        x = 60 + 580 * index
        approval_rate = (cohort["approved_authorization_attempts"] /
                         cohort["submitted_authorization_attempts"])
        conversion = cohort["paid_orders"] / cohort["eligible_orders"]
        lines = [f"有效订单 {cohort['eligible_orders']}",
                 f"提交授权 {cohort['submitted_authorization_attempts']}",
                 f"授权成功 {cohort['approved_authorization_attempts']}",
                 f"付款订单 {cohort['paid_orders']}",
                 f"尝试级授权成功率 {approval_rate:.0%}",
                 f"订单级付款转化率 {conversion:.0%}"]
        card(svg, x, 195, 500, 440, f"方案 {cohort['name']}", lines,
             BLUE if index == 0 else PURPLE, 29)
    card(svg, 60, 715, 1080, 180, "先看分子 分母与统计粒度", [
        "授权成功尝试 / 实际提交的授权尝试：90% → 95%",
        "完成付款的订单 / 进入流程的有效订单：80% → 75%"], GREEN, 29)
    card(svg, 60, 955, 1080, 140, "减少送审交易 也可能提高授权通过比例", [
        "数据说明两种现象可以共存，因果归因仍需有效实验。"], RED, 29)
    text(svg, 60, 1160, "还要联合观察风险净损失、支付成本与客群结构变化。", 28, MUTED)
    save("03-metric-denominators", svg)

    svg = canvas("风险结果会迟到 报告需要观察截止点", "以下日期均为合成示例，不是统一的争议期限或样本成熟标准")
    xs = [170, 455, 745, 1030]
    points = [("12/04", "付款发生"), ("12/18", "争议发生"),
              ("12/19", "平台获知"), ("12/20", "报告截止")]
    el(svg, "line", x1=170, y1=250, x2=1030, y2=250, stroke="#b5c6dd", stroke_width=4)
    for x, (day, label) in zip(xs, points):
        el(svg, "circle", cx=x, cy=250, r=16, fill=BLUE)
        text(svg, x, 215, day, 34, BLUE, 600, "middle")
        text(svg, x, 313, label, 30, INK, anchor="middle")
    card(svg, 60, 405, 1080, 180, "截至 12/05 的报告", [
        "尚未观察到争议，不等于已确认正常。",
        "不能拿未来获知的信息改写当时的决策输入。"], PURPLE, 30)
    card(svg, 60, 645, 1080, 180, "截至 12/20 的报告", [
        "已经获知争议；后续处理结果仍需独立记录。",
        "同一批交易可形成新报告，旧报告保留其观察范围。"], GREEN, 30)
    card(svg, 60, 885, 1080, 185, "比较策略 要对齐标签成熟程度", [
        "交易发生时间、获知时间、观察截止时间分别保存。",
        "欺诈报告与拒付明细分别留存，汇总时明确去重粒度。"], BLUE, 29)
    text(svg, 60, 1140, "早期没有坏标签，不应直接被解释成更低的最终风险。", 28, MUTED)
    save("04-delayed-labels", svg)
    print("Generated four original SVG diagrams.")


if __name__ == "__main__":
    main()

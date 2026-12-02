#!/usr/bin/env python3
"""Generate four original, square SVG diagrams using the standard library."""

from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent
INK = "#172d45"
MUTED = "#52667e"
BLUE = "#285cbd"
GREEN = "#087b67"
RED = "#b84347"
PURPLE = "#7553ab"


def el(parent, tag, **attributes):
    return ET.SubElement(parent, tag, {
        key.replace("_", "-"): str(value) for key, value in attributes.items()
    })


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
                markerWidth=7, markerHeight=7, orient="auto-start-reverse")
    el(marker, "path", d="M0 0 L10 5 L0 10 Z", fill=MUTED)
    text(svg, 60, 75, title, 43, weight=650)
    text(svg, 60, 125, subtitle, 26, color=MUTED)
    return svg


def card(svg, x, y, width, height, title, lines=(), color=BLUE, size=28):
    el(svg, "rect", x=x, y=y, width=width, height=height, rx=20,
       fill="white", stroke="#d8e2ef", stroke_width=2)
    el(svg, "rect", x=x, y=y + 20, width=6, height=height - 40, rx=3, fill=color)
    text(svg, x + 26, y + 47, title, 31, color, 600)
    for index, line in enumerate(lines):
        text(svg, x + 26, y + 92 + index * 42, line, size)


def arrow(svg, path):
    el(svg, "path", d=path, fill="none", stroke=MUTED, stroke_width=3,
       marker_end="url(#arrow)")


def save(name, svg):
    ET.indent(svg)
    (ROOT / f"{name}.svg").write_bytes(ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def main():
    svg = canvas("服务分库 凭证仍可本地完整提交", "两个本地事务；箭头表示可重试的交接，不表示跨库事务")
    card(svg, 60, 185, 1080, 135, "业务用例", ["A 向 B 转账 100 元；本图 A、B 的账本账户仍在同一个库。"], PURPLE)
    card(svg, 60, 390, 500, 425, "Payment 数据库", [
        "本地事务 P", "保存业务意图 T1", "保存 Outbox 待交付记录", "提交后可恢复地交付记账命令",
        "收到凭证确认后推进业务状态"], BLUE, 26)
    card(svg, 640, 390, 500, 425, "Ledger 数据库", [
        "本地事务 L", "J1 与全部分录", "借 A 100；贷 B 100", "权威余额、幂等与确认记录",
        "全部成功后一起提交"], GREEN, 26)
    arrow(svg, "M560 480 H640")
    arrow(svg, "M640 755 H560")
    text(svg, 600, 455, "命令", 24, MUTED, anchor="middle")
    text(svg, 600, 797, "确认", 24, MUTED, anchor="middle")
    card(svg, 60, 885, 1080, 185, "Journal 的 posted 是本地完成承诺", [
        "不能已标记 posted，却仍缺少分录或必要的余额更新。",
        "业务状态可以等待交接；单张凭证不能以部分成功冒充完整入账。"], GREEN, 27)
    text(svg, 60, 1140, "Outbox 保留交接意图；稳定业务键防止重复入账。", 28, MUTED)
    save("01-local-transaction", svg)

    svg = canvas("账户跨库后 用转账单协调两张凭证", "同一平台的内部客户余额划拨；金额均为 100 元")
    card(svg, 60, 180, 1080, 145, "TransferOrder T1", [
        "A → B；分别保存两侧操作、凭证引用与处理进度。"], PURPLE)
    arrow(svg, "M600 325 V355 H310 V405")
    arrow(svg, "M600 355 H890 V405")
    card(svg, 60, 415, 500, 485, "分片 A 本地事务", [
        "操作 T1:debit", "Journal JA", "借 A 客户资金负债 100",
        "贷 内部清算应付 100", "分录 + 余额 + 操作结果", "一起提交；JA = posted"], BLUE, 27)
    card(svg, 640, 415, 500, 485, "分片 B 本地事务", [
        "操作 T1:credit", "Journal JB", "借 内部清算应收 100",
        "贷 B 客户资金负债 100", "分录 + 余额 + 操作结果", "一起提交；JB = posted"], GREEN, 27)
    card(svg, 60, 960, 1080, 150, "统一结果不等于跨库原子性", [
        "确认两侧都完成，T1 才成功；中间状态可以是 processing。"], PURPLE, 28)
    text(svg, 60, 1163, "内部应收、应付按 T1 核对，在平台汇总口径中对应抵销。", 27, MUTED)
    save("02-transfer-and-journals", svg)

    svg = canvas("取消必须阻止迟到的入账", "先确认 A 已扣款；再由 B 数据库裁决 T1:credit 的唯一结果")
    card(svg, 60, 180, 1080, 130, "目标侧操作 T1:credit", [
        "入账与取消竞争同一操作记录，结果必须持久、互斥。"], PURPLE)
    arrow(svg, "M600 310 V355 H310 V405")
    arrow(svg, "M600 355 H890 V405")
    card(svg, 60, 415, 500, 260, "入账先提交 applied", [
        "取消返回已入账与凭证号", "不能因此给 A 退钱", "继续确认转账成功"], GREEN, 27)
    card(svg, 640, 415, 500, 260, "取消先提交 cancelled", [
        "迟到的入账必须被拒绝", "确认取消后才补偿 A", "补偿重复执行也只能退一次"], BLUE, 27)
    card(svg, 60, 755, 1080, 180, "查不到记录 不能代替可靠取消", [
        "即使原请求尚未抵达，也要保存取消记录。",
        "不能删除取消依据，让一个迟到的旧请求重新入账。"], RED, 28)
    card(svg, 60, 990, 1080, 130, "B 不可达时等待确认", [
        "超时、租约到期、父单据改状态，都不授权直接补偿。"], PURPLE, 28)
    save("03-cancel-before-compensate", svg)

    svg = canvas("退款和结算 竞争同一份资金许可", "示例：可用 100 元；退款与结算分别申请使用 80 元")
    card(svg, 60, 185, 500, 140, "退款流程", ["申请预占 80 元"], BLUE)
    card(svg, 640, 185, 500, 140, "结算流程", ["申请预占 80 元"], PURPLE)
    arrow(svg, "M310 325 V365 H510 V410")
    arrow(svg, "M890 325 V365 H690 V410")
    card(svg, 60, 420, 1080, 185, "账本 在同一个权威余额上原子判断", [
        "可用余额 ≥ 申请金额，才允许预占。",
        "许可、预占凭证与余额变化一起提交。"], GREEN, 29)
    arrow(svg, "M600 605 V645 H310 V690")
    arrow(svg, "M600 645 H890 V690")
    card(svg, 60, 700, 500, 185, "假设退款先取得许可", [
        "预占 80；剩余可用 20", "之后才调用外部退款"], BLUE, 27)
    card(svg, 640, 700, 500, 185, "结算随后申请 80", [
        "可用 20，不足 80", "不能继续执行外部付款"], PURPLE, 27)
    card(svg, 60, 955, 1080, 165, "外部结果未知 预占继续保留", [
        "确认成功后消费预占；确认失败或可靠取消后才释放。"], RED, 28)
    text(svg, 60, 1168, "对账发现差异；事前资金许可阻止同一份钱被付出两次。", 27, MUTED)
    save("04-funds-permission", svg)
    print("Generated four SVG diagrams.")


if __name__ == "__main__":
    main()

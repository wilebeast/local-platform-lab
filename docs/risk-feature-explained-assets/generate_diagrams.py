"""Generate the article's original SVG diagrams using Python's standard library."""
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
BG = "#f5f7fb"
INK = "#17283f"
MUTED = "#52657e"
BLUE = "#2459ce"
GREEN = "#087e68"
PURPLE = "#7546ad"


def el(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def text(svg, x, y, value, size=30, color=INK, anchor="start", weight="400"):
    node = el(svg, "text", x=x, y=y, fill=color, font_size=size,
              text_anchor=anchor, font_weight=weight,
              font_family="PingFang SC,Noto Sans CJK SC,Microsoft YaHei,sans-serif")
    node.text = value


def canvas(title, subtitle):
    svg = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "width": "1200",
                             "height": "1200", "viewBox": "0 0 1200 1200"})
    el(svg, "rect", width=1200, height=1200, fill=BG)
    text(svg, 60, 75, title, 44, weight="650")
    text(svg, 60, 124, subtitle, 27, color=MUTED)
    return svg


def box(svg, x, y, width, height, title, lines, color=BLUE, size=30):
    el(svg, "rect", x=x, y=y, width=width, height=height, rx=22,
       fill="white", stroke="#d6dfed", stroke_width=2)
    el(svg, "rect", x=x, y=y + 20, width=7, height=height - 40, rx=3, fill=color)
    text(svg, x + 28, y + 48, title, 34, color=color, weight="600")
    for i, line in enumerate(lines):
        text(svg, x + 28, y + 91 + 39 * i, line, size)


def arrow(svg, x1, y1, x2, y2):
    el(svg, "line", x1=x1, y1=y1, x2=x2, y2=y2, stroke=MUTED, stroke_width=3)
    if x1 == x2:
        d = f"M{x2 - 8} {y2 - 12} L{x2} {y2} L{x2 + 8} {y2 - 12}"
    else:
        d = f"M{x2 - 12} {y2 - 8} L{x2} {y2} L{x2 - 12} {y2 + 8}"
    el(svg, "path", d=d, fill="none", stroke=MUTED, stroke_width=3)


def save(name, svg):
    ET.indent(svg)
    (ROOT / f"{name}.svg").write_bytes(ET.tostring(svg, encoding="utf-8", xml_declaration=True))


svg = canvas("从一笔事实到一次决策", "同一企业、USD、过去 24 小时；每一层回答不同的问题")
cards = [
    ("事实  发生了什么", ["E2：入金 100000；E3、E4：出金 60000、35000", "各自携带主体、币种、交易时间与事件标识"], BLUE),
    ("特征  按口径观察到什么", ["截至 12:10：入金总额 100000，出金总额 95000", "特征集与版本确定含义；快照记录本次取值"], GREEN),
    ("因子  引擎怎样取得和组合数据", ["两个 Feature Factor 读取金额；表达式因子计算比例", "outflow_ratio_24h = 95000 / 100000 = 0.95"], PURPLE),
    ("规则与策略  条件是否命中，如何处理", ["示例条件：入金 ≥ 50000，且比例 ≥ 0.90", "规则命中后，由策略返回 block 及配置的动作"], BLUE),
]
for i, (title, lines, color) in enumerate(cards):
    y = 165 + i * 226
    box(svg, 60, y, 1080, 175, title, lines, color)
    if i < 3:
        arrow(svg, 600, y + 175, 600, y + 218)
text(svg, 60, 1118, "示例阈值用于解释机制；满足观察条件不等于已经确认欺诈。", 27, color=MUTED)
save("01-fact-feature-factor", svg)


svg = canvas("特征的时间需要分别说明", "所有时间为 2026 年 12 月 2 日 UTC；窗口长度为 24 小时")
xs = [165, 455, 745, 1035]
labels = [("12:10:00", "窗口截止", "snapshot_as_of"),
          ("12:10:03", "计算完成", "computed_at"),
          ("12:10:04", "对外可读", "available_at"),
          ("12:10:30", "业务读取", "cutoff")]
el(svg, "line", x1=165, y1=245, x2=1035, y2=245, stroke="#b3c3dc", stroke_width=4)
for x, (time, meaning, field) in zip(xs, labels):
    el(svg, "circle", cx=x, cy=245, r=17, fill=BLUE)
    text(svg, x, 209, time, 32, anchor="middle", weight="600")
    text(svg, x, 303, meaning, 32, anchor="middle")
    text(svg, x, 344, field, 26, color=MUTED, anchor="middle")
box(svg, 60, 410, 1080, 125, "请求时间不会改写数据时间", ["12:10:30 读取的这一份数据，仍然只统计到 12:10:00。"], GREEN)
text(svg, 60, 608, "同一观察点，也可能有不同数据修订", 35, weight="600")
columns = [(90, "快照"), (315, "观察点"), (570, "对外可读"), (910, "入金 minor")]
for x, title in columns:
    text(svg, x, 671, title, 28, color=MUTED, weight="600")
for y, values in [(730, ["r1", "12:10", "12:10:04", "100000"]),
                  (791, ["r2", "12:10", "12:15", "105000"])]:
    for (x, _), value in zip(columns, values):
        text(svg, x, y, value, 32, color=BLUE if y == 730 else PURPLE)
el(svg, "line", x1=60, y1=820, x2=1140, y2=820, stroke="#d6dfed", stroke_width=2)
box(svg, 60, 865, 1080, 165, "迟到事实会改变修订，不改变原决策用过的证据", [
    "一笔 5000 的入金发生在 12:05，但 12:13 才被采集。",
    "补齐事实后重算得到 r2；复现原决策仍应读取 r1。"], PURPLE)
text(svg, 60, 1100, "定义版本回答怎么算；快照修订回答这次用的是哪一份数据。", 28, color=MUTED)
save("02-feature-time-and-revision", svg)


svg = canvas("从特征定义到可读取的结果", "箭头表示定义或数据交接；计算与读取各有职责")
box(svg, 60, 165, 500, 145, "定义与注册", ["主体、字段、窗口、版本", "来源、口径、类型与单位"], PURPLE, 28)
box(svg, 640, 165, 500, 145, "业务事实与明细", ["采集并标准化成功资金事实", "保留事件时间与获知时间"], BLUE, 27)
el(svg, "path", d="M310 310 V340 H600 V370 M890 310 V340 H600", fill="none", stroke=MUTED, stroke_width=3)
box(svg, 60, 375, 1080, 145, "计算与校验", ["批任务或流任务执行同一口径；处理去重、迟到与修正", "校验结果，并记录计算来源"], BLUE)
el(svg, "path", d="M600 520 V550 H310 V585 M600 550 H890 V585", fill="none", stroke=MUTED, stroke_width=3)
box(svg, 60, 590, 500, 145, "历史结果 History", ["保存多个观察点与修订", "用于追溯、回放和对账"], GREEN, 28)
box(svg, 640, 590, 500, 145, "在线投影 Current", ["保存可服务的最新结果", "或读取所需的聚合状态"], PURPLE, 28)
el(svg, "path", d="M310 735 V765 H600 V795 M890 735 V765 H600", fill="none", stroke=MUTED, stroke_width=3)
box(svg, 60, 800, 1080, 130, "Feature Serving 统一读取契约", ["校验权限、类型、时间与状态；返回快照与来源信息"], GREEN)
arrow(svg, 600, 930, 600, 990)
box(svg, 60, 995, 1080, 130, "风控引擎", ["因子取值 → 规则判断 → 决策与动作"], BLUE)
text(svg, 60, 1170, "History 和 Current 是职责划分，不要求所有特征共用一张表。", 27, color=MUTED)
save("03-feature-production-and-serving", svg)

print("Generated three SVG diagrams.")

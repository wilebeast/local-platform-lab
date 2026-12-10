#!/usr/bin/env python3
"""Original article infographics, Python standard library only."""

from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
INK, MUTED = "#172d45", "#52667e"
BLUE, GREEN, PURPLE, ORANGE = "#285cbd", "#087b67", "#7553ab", "#b1681c"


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
    el(svg, "rect", width=1200, height=1200, fill="#f5f7fb")
    marker = el(el(svg, "defs"), "marker", id="arrow", viewBox="0 0 10 10", refX=9, refY=5,
                markerWidth=7, markerHeight=7, orient="auto")
    el(marker, "path", d="M0 0 L10 5 L0 10 Z", fill=MUTED)
    text(svg, 60, 52, f"比特币 · 密码学 · 量子与 AI   /   {number:02d}", 23, ORANGE, 600)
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
    text(svg, 60, 1150, value, 25, MUTED)


def save(name, svg):
    ET.indent(svg)
    (ROOT/f"{name}.svg").write_bytes(ET.tostring(svg, encoding="utf-8", xml_declaration=True) + b"\n")


def main():
    svg = canvas(1, "从数学发现到实际盗币 中间还有什么", "以下以从公钥恢复私钥的路线为例，不表示当前研究已完成这些步骤")
    rows = [
        ("① 明确结果与适用条件", "对象、算法、参数、前提和证据边界。", BLUE),
        ("② 构成可验证攻击方法", "论证、程序或电路能解决目标问题。", PURPLE),
        ("③ 真实参数下成本可行", "算清空间、门数、深度与成功率。", BLUE),
        ("④ 可用机器完成运算", "硬件、纠错、运行时间与重试均满足要求。", PURPLE),
        ("⑤ 取得目标所需信息", "例如公钥暴露，且仍有相应可花费资金。", BLUE),
        ("⑥ 满足花费授权条件", "恢复所需密钥，并满足输出其余验证规则。", ORANGE),
    ]
    for i, (title, line, color) in enumerate(rows):
        y = 200+i*151
        card(svg, 60, y, 1080, 117, title, [line], color, 28)
        if i < 5:
            arrow(svg, f"M600 {y+117} V{y+143}")
    footer(svg, "市场可以提前为风险定价；价格下跌不是这些环节已经完成的证明。")
    save("01-evidence-to-attack", svg)

    svg = canvas(2, "同一个网络 三类机制各有职责", "先确定攻击对象，再讨论量子算法与现实后果")
    card(svg, 60, 220, 1080, 190, "数字签名：谁有权花费", ["私钥生成授权，公钥帮助验证。", "若能恢复所需私钥，就可能伪造相应花费授权。"], ORANGE, 29)
    card(svg, 60, 460, 1080, 190, "哈希：数据摘要与承诺", ["用于交易标识、区块关联及其他承诺结构。", "原像、碰撞和满足目标条件，是不同的问题。"], BLUE, 29)
    card(svg, 60, 700, 1080, 190, "工作量证明：区块竞争付出成本", ["矿工寻找满足当前目标条件的区块哈希。", "挖矿算力不直接推导别人的私钥。"], GREEN, 29)
    card(svg, 60, 950, 1080, 120, "判断顺序：哪道检查 → 哪种攻击 → 哪些资源", ["签名失守、钱包被盗与交易平台故障，需要分别调查。"], PURPLE, 28)
    footer(svg, "交易授权、数据摘要与区块排序的安全，不能用一个“密码”代替。")
    save("02-bitcoin-security-jobs", svg)

    svg = canvas(3, "Shor 与 Grover 快在不同的地方", "算法能力依赖问题结构；量子计算不是所有难题的万能加速器")
    card(svg, 60, 220, 500, 395, "Shor 算法家族", ["利用代数与周期结构", "整数分解 / 离散对数", "可能恢复暴露公钥的私钥", "需要足够强的量子机器", "并非更快执行朴素枚举"], ORANGE, 28)
    card(svg, 640, 220, 500, 395, "Grover 搜索", ["利用可逆判定与振幅放大", "无结构查询：N → 约 √N", "对哈希搜索等问题有意义", "判定电路与纠错同样有成本", "迭代过多，成功率会回落"], BLUE, 27)
    arrow(svg, "M310 615 V685 H490 V735")
    arrow(svg, "M890 615 V685 H710 V735")
    card(svg, 60, 745, 1080, 195, "签名、哈希与挖矿 分别计算安全余量", ["比特币签名重点关注椭圆曲线离散对数。", "理想 SHA-256 原像搜索，不等于现实挖矿任务。", "小参数演示，不是实际 256 位密钥攻击。"], PURPLE, 28)
    footer(svg, "量子态可以干涉，但测量不会一次返回所有候选答案。")
    save("03-shor-versus-grover", svg)

    svg = canvas(4, "有攻击算法 还要有机器跑得完", "物理量子比特数量，不能直接与逻辑电路所需数量相比")
    rows = [
        ("逻辑计算空间", "需要多少可靠的逻辑量子比特。", BLUE),
        ("逻辑电路工作", "门类型、门数、串行深度与重试成功率。", PURPLE),
        ("物理实现与纠错", "噪声、辅助资源、互连、控制和纠错开销。", BLUE),
        ("端到端攻击时间", "在目标暴露窗口内完成，并输出可验证结果。", ORANGE),
    ]
    for i, (title, line, color) in enumerate(rows):
        y = 220+i*200
        card(svg, 60, y, 1080, 145, title, [line], color, 29)
        if i < 3:
            arrow(svg, f"M600 {y+145} V{y+190}")
    text(svg, 60, 1060, "资源估算 → 实验演示 → 真实参数攻击，各自需要证据。", 29, ORANGE, 600)
    footer(svg, "进展值得重视；不能仅凭论文或设备宣传推算固定的“破解日期”。")
    save("04-algorithm-to-hardware", svg)

    svg = canvas(5, "AI 加速的是一条研究与工程链路", "已有局部成果与潜在研究方向，应区分说明")
    card(svg, 60, 220, 1080, 145, "AI 辅助探索、构造与检验", ["候选思路、程序、反例与证明；输出仍需核查。"], ORANGE, 29)
    arrow(svg, "M310 365 V420")
    arrow(svg, "M890 365 V420")
    card(svg, 60, 430, 500, 220, "数学与密码分析", ["搜索新算法与论证", "分析参数和适用条件", "形式化检查部分结果"], BLUE, 28)
    card(svg, 640, 430, 500, 220, "电路、纠错与实现", ["研究更低成本的电路", "AI 纠错解码已有公开示例", "辅助审计普通软件漏洞"], PURPLE, 27)
    arrow(svg, "M310 650 V695 H490 V735")
    arrow(svg, "M890 650 V695 H710 V735")
    card(svg, 60, 745, 1080, 145, "共同门槛：证明、现实参数、资源与独立复核", ["理论更优或形式化成立，不自动等于现实攻击可行。"], BLUE, 28)
    card(svg, 60, 960, 500, 120, "攻击方", ["更快研究潜在攻击路线"], ORANGE, 28)
    card(svg, 640, 960, 500, 120, "防守方", ["更快审计、验证与迁移"], GREEN, 28)
    footer(svg, "大模型通常运行于经典计算设施；它不自动带来容错量子硬件。")
    save("05-ai-acceleration-paths", svg)

    svg = canvas(6, "抗量子迁移 需要整个系统跟上", "不是在服务器配置里替换一个算法名就完成")
    steps = [
        ("① 验证新签名机制", "算法用途、参数、成本与独立分析。", BLUE),
        ("② 定义网络验证规则", "节点能够识别与验证新的花费条件。", PURPLE),
        ("③ 钱包与服务适配", "交易构造、托管、设备与费用处理。", BLUE),
        ("④ 迁移已有资金", "旧公钥暴露、遗失密钥与兼容性。", ORANGE),
        ("⑤ 持续审计与升级", "监测风险，并保留密码机制调整能力。", GREEN),
    ]
    for i, (title, line, color) in enumerate(steps):
        y = 210+i*177
        card(svg, 60, y, 1080, 135, title, [line], color, 28)
        if i < 4:
            arrow(svg, f"M600 {y+135} V{y+165}")
    footer(svg, "草案、实现、部署和存量迁移，是不同完成点；PQC 可在普通电脑运行。")
    save("06-migration-and-reading-checklist", svg)


if __name__ == "__main__":
    main()

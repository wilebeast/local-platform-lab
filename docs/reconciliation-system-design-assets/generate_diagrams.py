#!/usr/bin/env python3
"""Generate six original SVG figures. Python standard library only."""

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
    marker = el(el(svg, "defs"), "marker", id="arrow", viewBox="0 0 10 10", refX=9, refY=5,
                markerWidth=7, markerHeight=7, orient="auto")
    el(marker, "path", d="M0 0 L10 5 L0 10 Z", fill=MUTED)
    text(svg, 60, 52, f"对账系统设计 · 图 {number:02d}", 23, BLUE, 600)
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
    svg = canvas(1, "五个模块 各自拥有不同事实", "逻辑职责图：首版可部署为一个 API 与一组 Worker")
    card(svg, 60, 220, 500, 180, "① 数据接入", ["原始证据、标准化、完整性", "输出 ready Snapshot"], BLUE, 28)
    card(svg, 640, 220, 500, 180, "② 运行编排", ["Run、分区、租约、重试", "固定输入和规则版本"], PURPLE, 28)
    arrow(svg, "M310 400 V435 H490 V465")
    arrow(svg, "M890 400 V435 H710 V465")
    card(svg, 60, 475, 1080, 140, "③ 核对内核：只做确定性计算", ["完整关联 → 比较字段 → Observation；不调用资金接口。"], BLUE, 28)
    arrow(svg, "M310 615 V670")
    card(svg, 60, 680, 500, 195, "④ 差异管理", ["Case、证据、负责人", "调查结论与复核进度"], PURPLE, 28)
    card(svg, 640, 680, 500, 195, "⑤ 修复交接", ["受控命令、授权、Outbox", "跟踪业务执行结果"], GREEN, 28)
    arrow(svg, "M560 777 H630")
    arrow(svg, "M890 875 V910 H600 V945")
    card(svg, 60, 955, 1080, 125, "业务系统 / 账本：拥有资金操作与余额约束", ["对账平台发现和跟踪问题，修复沿业务入口执行。"], GREEN, 28)
    footer(svg, "每个框说明事实所有权；不意味着每个框都必须拆成独立微服务。")
    save("01-module-boundaries", svg)

    svg = canvas(2, "输入、运行、观察、案件 分开保存", "实线为本图中列出的引用；虚线为稳定问题身份的逻辑关联")
    card(svg, 60, 220, 500, 170, "ContractVersion", ["规则语义与算法版本", "1 个版本可被多个 Run 使用"], PURPLE, 28)
    card(svg, 640, 220, 500, 170, "Snapshot × 2", ["左侧：平台；右侧：渠道", "同一快照可被多次复用"], BLUE, 28)
    arrow(svg, "M310 390 V420 H490 V450")
    arrow(svg, "M890 390 V420 H710 V450")
    card(svg, 60, 460, 1080, 140, "Run：固定两个快照、规则、模式与分区参数", ["Run 1 → N PartitionTask；每个任务只发布被接受的结果。"], BLUE, 28)
    arrow(svg, "M600 600 V650")
    card(svg, 60, 660, 1080, 150, "Observation：Run + MatchKey 唯一", ["保存当次观察；保留证据、原因码与 problem_key。"], PURPLE, 28)
    el(svg, "path", d="M310 810 V870", fill="none", stroke=MUTED, stroke_width=3,
       stroke_dasharray="9 8", marker_end="url(#arrow)")
    text(svg, 340, 852, "多轮观察可关联同一案件", 25, MUTED)
    card(svg, 60, 880, 500, 185, "Case + 处理历史", ["problem_key 唯一", "当前状态与 revision"], GREEN, 27)
    card(svg, 640, 880, 500, 185, "RepairCommand", ["一个案件可有多个修复动作", "每个动作保留稳定业务身份"], GREEN, 27)
    arrow(svg, "M560 972 H630")
    footer(svg, "replay 可以只生成 Observation；不要求它创建或更新线上 Case。")
    save("02-core-model-relations", svg)

    svg = canvas(3, "先准备好证据 再创建可执行运行", "ready 是受控完成条件；摘要只识别内容，不证明来源或范围完整")
    card(svg, 60, 215, 500, 215, "平台来源", ["一致性抽取", "固定业务范围与观察截止", "保存原始与标准化证据"], BLUE, 27)
    card(svg, 640, 215, 500, 215, "渠道来源", ["可信下载与原始文件", "检查所需文件是否到齐", "规范映射、重复与控制量"], PURPLE, 27)
    arrow(svg, "M310 430 V485")
    arrow(svg, "M890 430 V485")
    card(svg, 60, 495, 500, 130, "SN-LOCAL-1 ready", ["内容与解析版本不可变"], BLUE, 27)
    card(svg, 640, 495, 500, 130, "SN-PROVIDER-1 ready", ["修订数据另建快照"], PURPLE, 27)
    arrow(svg, "M310 625 V670 H490 V710")
    arrow(svg, "M890 625 V670 H710 V710")
    card(svg, 60, 720, 1080, 185, "校验范围与来源角色 → 固定输入指纹", ["固定 ContractVersion、两个 Snapshot、mode、分区算法及数量。", "同 RunID 同内容返回原结果；同 RunID 换内容拒绝。"], GREEN, 28)
    arrow(svg, "M600 905 V955")
    card(svg, 60, 965, 1080, 125, "一个本地事务：Run + 全部预期 PartitionTask", ["任务清单可扫描恢复；MQ 唤醒不承担工作范围的唯一记录。"], GREEN, 27)
    footer(svg, "不能每次重跑都查询已变化的业务现表，再声称复现了旧结论。")
    save("03-snapshot-to-run", svg)

    svg = canvas(4, "租约可到期 旧 Worker 不能迟到提交", "claim_token 是本任务的处理代次；提交校验比仅有领取锁更关键")
    card(svg, 60, 215, 500, 185, "Worker A 领取任务", ["token = 7；租约有效", "事务外读取固定输入并计算"], BLUE, 27)
    card(svg, 640, 215, 500, 185, "A 失联，租约到期", ["Worker B 接手", "token 增加到 8"], PURPLE, 27)
    arrow(svg, "M560 310 H630")
    arrow(svg, "M310 400 V460")
    arrow(svg, "M890 400 V460")
    card(svg, 60, 470, 500, 180, "A 携 token 7 返回", ["与数据库代次不符", "拒绝正式提交"], RED, 28)
    card(svg, 640, 470, 500, 180, "B 携 token 8 返回", ["仍需检查运行状态、任务状态", "代次和租约均有效才可提交"], GREEN, 26)
    arrow(svg, "M890 650 V710")
    card(svg, 60, 720, 1080, 215, "短事务提交：先锁 Run，再锁 Task", ["校验提交权 → 写入 Observation、结果摘要与计数。", "同一事务把 Task 改为 completed；失败则一起回滚。", "响应丢失后查询 completed 与摘要，不覆盖已有结果。"], GREEN, 28)
    card(svg, 60, 985, 1080, 105, "运行汇总：全部预期任务完成后，检查守恒再发布结论", [], PURPLE)
    footer(svg, "租约不能保证代码只计算一次；它与代次校验共同限制正式效果。")
    save("04-worker-lease-and-commit", svg)

    svg = canvas(5, "修复命令成功 仍不等于案件已解决", "示例：渠道退款 R1 成功，本地需要恢复原有记账工作")
    steps = [
        ("① 调查 Case", "确认当前事实，提出 restore_posting；不是再次退款。", BLUE),
        ("② 批准具体方案", "绑定 Case revision 与 payload_digest；修改内容重新审批。", PURPLE),
        ("③ 同一事务保存批准与 Outbox", "重复交接使用稳定 business_request_id。", BLUE),
        ("④ 业务系统校验并执行", "检查当前状态、资金约束与原记账身份；超时查询原工作。", GREEN),
        ("⑤ 新证据复核 → 更新 Case", "已受理 ≠ 执行完成；执行完成 ≠ 差异已验证消失。", GREEN),
    ]
    for i, (title, line, color) in enumerate(steps):
        y = 210 + i*177
        card(svg, 60, y, 1080, 135, title, [line], color, 27)
        if i < 4:
            arrow(svg, f"M600 {y+135} V{y+165}")
    footer(svg, "历史 replay 不创建真实修复命令，也不能自动覆盖线上案件状态。")
    save("05-case-repair-and-recheck", svg)

    svg = canvas(6, "实时与批量 共用语义而非全部生命周期", "先完成有界输入的可恢复核对，再按具体检查扩展流式能力")
    card(svg, 60, 215, 500, 310, "批量核对", ["两份 ready Snapshot", "范围有界、输入可固定", "Run + 分区 + 最终汇总", "适合账单与历史重跑"], BLUE, 27)
    card(svg, 640, 215, 500, 310, "实时核对", ["持续事件 / CDC", "状态、计时器、迟到处理", "Checkpoint 与恢复", "尽早观察超期或不一致"], PURPLE, 27)
    arrow(svg, "M310 525 V575 H490 V620")
    arrow(svg, "M890 525 V575 H710 V620")
    card(svg, 60, 630, 1080, 180, "可复用：语义、纯比较函数、原因码、案件入口", ["Observation 带来源、版本与观察时间；不直接修改资金。", "独立渠道账单与银行证据，继续补充日终覆盖。"], GREEN, 28)
    card(svg, 60, 875, 1080, 210, "分步落地，每一步都有验收条件", ["S1 输入 → S2 内核 → S3 持久化运行与故障恢复", "S4 调查 / replay 隔离 → S5 授权修复 → S6 实时与规模", "本篇 Go 实验仅验证内核，不代表后续工程阶段完成。"], BLUE, 28)
    footer(svg, "Flink 只是实现工具；事件身份、关联键、迟到与副作用边界先确定。")
    save("06-stream-batch-and-rollout", svg)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Three overview figures for the simplified article; reuse original styling."""

from generate_diagrams import BLUE, GREEN, PURPLE, MUTED, arrow, canvas, card, footer, save, text


def main():
    svg = canvas(7, "对账按资金事实分层", "看图目标：找到比较双方，区分同层比较与跨层勾稽")
    card(svg, 60, 215, 1080, 110, "① 业务订单", ["订单应收 100；接受哪些有效收款由业务规则决定。"], BLUE, 28)
    arrow(svg, "M310 325 V350")
    text(svg, 350, 350, "C1 订单 ↔ 有效收款", 24, MUTED)
    card(svg, 60, 365, 330, 145, "② 支付服务", ["Payment / Refund", "过程与确认结果"], BLUE, 25)
    card(svg, 435, 365, 330, 145, "② 平台内部渠道", ["ChannelOperation", "本地自产操作记录"], PURPLE, 25)
    card(svg, 810, 365, 330, 145, "② 外部渠道证据", ["渠道出具账单 / 明细", "查单 / 回调补充证据"], PURPLE, 25)
    arrow(svg, "M390 450 H425")
    text(svg, 412, 425, "C2a", 20, MUTED, anchor="middle")
    arrow(svg, "M765 450 H800")
    text(svg, 787, 425, "C2b", 20, MUTED, anchor="middle")
    arrow(svg, "M310 510 V555")
    text(svg, 350, 545, "C3 资金事件 ↔ 记账结果", 24, MUTED)
    card(svg, 60, 565, 1080, 120, "③ 资金账务：清分归属、费用、凭证与余额", ["按账户角色核验分录；C6 再核验分录与余额投影。"], GREEN, 28)
    arrow(svg, "M600 685 V735")
    text(svg, 640, 720, "C4 预期应结 ↔ 渠道结算", 24, MUTED)
    card(svg, 60, 745, 1080, 120, "④ 渠道结算", ["收款 100 - 退款 20 - 渠道费 1 = 应结净额 79。"], PURPLE, 28)
    arrow(svg, "M600 865 V915")
    text(svg, 640, 900, "C5 应到账款 ↔ 银行入账", 24, MUTED)
    card(svg, 60, 925, 1080, 120, "⑤ 银行资金", ["银行实际入账 79；再核对本地现金记账是否完整。"], GREEN, 28)
    footer(svg, "箭头表示核对关系，不表示服务调用或资金划转；C1—C6 详见正文。")
    save("07-reconciliation-layers", svg)

    svg = canvas(8, "统一同类事实 保留不同模型", "看图目标：明确来源映射到什么，不把各层塞进一张万能表")
    card(svg, 60, 215, 1080, 125, "公共证据头 EvidenceMeta", ["来源、原记录 ID、业务发生与观察时间、版本、证据引用。"], BLUE, 28)
    rows = [
        ("订单 / 应收记录", "业务期待什么", "OrderExpectation", "应收金额、币种、接受规则", BLUE),
        ("内部记录 / 渠道原始证据", "两类内部记录、一类外部证据", "TransactionFact", "结构统一，保留原始来源", PURPLE),
        ("清分记录 / 账本记录", "资金归属、分录、余额", "三类账务模型", "Allocation / Posting / Balance", GREEN),
        ("渠道结算明细", "收款、退款、费用组成", "SettlementComponentFact", "组成引用、类型、方向与金额", PURPLE),
        ("银行流水", "实际收支与入账时间", "BankMovementFact", "银行账户、流水、汇款、金额", GREEN),
    ]
    for i, (source, source_line, model, model_line, color) in enumerate(rows):
        y = 385 + i*135
        card(svg, 60, y, 500, 112, source, [source_line], color, 26)
        card(svg, 640, y, 500, 112, model, [model_line], color, 25)
        arrow(svg, f"M560 {y+56} H630")
    text(svg, 60, 1095, "标准化同时明确单位、状态、身份、方向和时间，不能只改字段名。", 28, BLUE, 600)
    footer(svg, "这些是概念模型；分表或不可变文件属于存储选择，不改变业务语义。")
    save("08-standard-model-mapping", svg)

    svg = canvas(9, "离线固定输入 实时持续关联", "看图目标：按数据规模、发现时效与运维成本选择实现")
    card(svg, 60, 220, 500, 380, "离线批量", ["账单 / 流水 / 一致性抽取", "标准化 → 完整性检查", "固定 Snapshot 与规则", "Go + SQL / 有序文件归并", "大规模历史：评估 Spark SQL", "逐笔关联、组成归并、余额校验"], BLUE, 26)
    card(svg, 640, 220, 500, 380, "实时持续", ["事件 / CDC → Kafka", "按稳定业务身份关联", "简单：Go + PostgreSQL 状态", "复杂：Flink State + Timer", "处理重复、乱序、超期与迟到", "持久化恢复 + 外部输出幂等"], PURPLE, 26)
    arrow(svg, "M310 600 V650 H490 V700")
    arrow(svg, "M890 600 V650 H710 V700")
    card(svg, 60, 710, 1080, 180, "共用：模型语义、核对规则、证据与差异入口", ["同层比较字段；跨层按业务关系归并或推导预期。", "计算完成、业务修复完成、差异复核通过分别记录。"], GREEN, 28)
    arrow(svg, "M600 890 V945")
    card(svg, 60, 955, 1080, 125, "实时尽早发现，离线补充完整覆盖", ["银行日终事实与独立渠道账单，仍需要周期核对。"], BLUE, 28)
    footer(svg, "Checkpoint 恢复流处理状态，不替代证据完整性和业务输出幂等。")
    save("09-batch-stream-options", svg)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""离线复算 T57。只用 Python 3 标准库，示例中的价格、合同和流水均属虚构。"""
import argparse
import csv
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import NamedTuple

D = Decimal
CENT = D("0.01")
ZERO = D("0.00")
CUSTOMER = "C08"
TASK = "T57"
PERIOD = "2026-06"
# 全部时间为北京时间，本例收到回执即核实。原单及补收截止时刻均含边界。
CLOSE = datetime(2026, 7, 1, 12)
DEADLINE = CLOSE + timedelta(days=7)
DELIVERY = "D1"
# 单位、价格基数、S1 成本单价、A1 销售单价。未成功的渲染仍付供应商，客户免付。
RATES = {
    "检索": ("次", 1, D("0.80"), D("1.20")),
    "换算": ("次", 1, D("0.20"), D("0.30")),
    "推理": ("词元", 1000, D("0.50"), D("0.80")),
    "渲染": ("次", 1, D("0.50"), D("0.60")),
}
A2_TOKEN_PRICE = D("1.00")
B1_PRICE = D("5.00")
C1_FEE, INCLUDED, C1_EXTRA = D("40.00"), 10, D("5.00")


class Receipt(NamedTuple):
    attempt: str
    event: str
    kind: str
    quantity: int
    success: bool
    occurred: str
    received: str


# 全部是北京时间。E1 至 E6 是（供应商、供应商账户、原始用量号）三元组的简写。
# CSV 可追到执行尝试，实际客户确认记录需向执行系统另取。
SENT = [
    Receipt("R1", "E1", "检索", 1, True, "2026-06-30 23:48", "2026-06-30 23:48"),
    Receipt("R1", "E2", "换算", 1, True, "2026-06-30 23:49", "2026-06-30 23:49"),
    Receipt("R1", "E3", "推理", 3000, True, "2026-06-30 23:50", "2026-06-30 23:50"),
    Receipt("R1", "E3", "推理", 3000, True, "2026-06-30 23:50", "2026-06-30 23:51"),
    Receipt("R1", "E4", "渲染", 1, False, "2026-06-30 23:52", "2026-06-30 23:52"),
    Receipt("R2", "E6", "渲染", 1, True, "2026-06-30 23:58", "2026-06-30 23:58"),
    Receipt("R2", "E5", "推理", 2000, True, "2026-06-30 23:57", "2026-07-03 09:00"),
]


def price(unit_price, quantity, basis):
    return (unit_price * quantity / basis).quantize(CENT, rounding=ROUND_HALF_UP)


def target(r):
    """找出该回执可进入的单据，或者给出免收原因。"""
    if not r.success:
        return "失败免收"
    verified = datetime.fromisoformat(r.received)
    if verified <= CLOSE:
        return "I1"
    if verified <= DEADLINE:
        return "J1"
    return "逾期免收"


def meter(receipts):
    """重送时仅送达时间可变。发生时间和数量等字段有冲突就中止复算。"""
    raw = [["客户", "任务", "尝试", "用量号", "项目", "数量", "单位", "结果", "发生时间+08",
            "收到时间+08", "处理", "价格基数", "S1单价元", "新增成本元", "A1单价元", "新增客户费用元", "A单据"]]
    accepted, costs, sales = {}, {}, {}
    for r in sorted(receipts, key=lambda row: row.received):
        unit, basis, cost_rate, sale_rate = RATES[r.kind]
        key = r.event
        repeat = key in accepted
        if repeat and accepted[key][:-1] != r[:-1]:
            raise ValueError("同一用量号内容冲突，暂停并核查 " + key)
        if r.occurred[:7] != PERIOD:
            raise ValueError("演示仅涵盖六月用量")
        cost = fee = ZERO
        doc = ""
        state = "重复忽略"
        if not repeat:
            accepted[key] = r
            cost = costs[key] = price(cost_rate, r.quantity, basis)
            doc = target(r)
            fee = sales[key] = price(sale_rate, r.quantity, basis) if doc in ("I1", "J1") else ZERO
            state = {"J1": "定稿后补收", "逾期免收": "逾期免收"}.get(doc, "已接收")
        raw.append([CUSTOMER, TASK, r.attempt, key, r.kind, r.quantity, unit,
                    "成功" if r.success else "失败", r.occurred, r.received, state,
                    basis, cost_rate, cost, sale_rate, fee, doc])
    return raw, accepted, costs, sales


def quota(deliveries, used):
    """本例每个任务只交付一份。即使同一交付事件再送一次也只占一个名额。"""
    count = len({task for task, _ in deliveries})
    consumed = min(count, INCLUDED - used)
    return count, consumed, (count - consumed) * C1_EXTRA


def check_deadlines():
    """只改变 E5 的核实时间，验证对应单据、客户应付和供应商成本。"""
    cases = [
        ("2026-07-01 12:00:00", "I1", D("1.60")),
        ("2026-07-01 12:00:01", "J1", D("1.60")),
        ("2026-07-08 12:00:00", "J1", D("1.60")),
        ("2026-07-08 12:00:01", "逾期免收", ZERO),
    ]
    for when, doc, fee in cases:
        test = [r._replace(received=when) if r.event == "E5" else r for r in SENT]
        raw, events, costs, sales = meter(test)
        assert target(events["E5"]) == doc
        assert [row[-1] for row in raw if row[3] == "E5"] == [doc]
        assert costs["E5"] == D("1.00") and sum(costs.values()) == D("4.50")
        assert sales["E5"] == fee and sum(sales.values()) == D("4.50") + fee
        if not fee:
            assert all(target(r) != "J1" for r in events.values())


def replay(used):
    check_deadlines()
    raw, events, costs, sales = meter(SENT)
    total = sum(costs.values())
    first = sum(costs[k] for k, r in events.items() if r.attempt == "R1")
    prior = sum(sales[k] for k, r in events.items() if r.attempt == "R1")
    original = sum(sales[k] for k, r in events.items() if target(r) == "I1")
    adjustment = sum(sales[k] for k, r in events.items() if target(r) == "J1")
    deliveries = [(TASK, DELIVERY)]  # 交付模块独立出具的下载凭证
    count, consumed, extra = quota(deliveries, used)
    by_report = count * B1_PRICE
    assert events["E6"].success and count == 1
    assert (len(events), first, total, prior) == (6, D("3.00"), D("4.50"), D("3.90"))
    assert (original, adjustment, by_report) == (D("4.50"), D("1.60"), D("5.00"))
    assert (consumed, extra) == ((1, ZERO) if used < INCLUDED else (0, D("5.00")))
    assert quota(deliveries * 2, used) == quota(deliveries, used)
    assert quota(deliveries + [(TASK, "D2")], used) == quota(deliveries, used)
    assert quota(deliveries, 10) == (1, 0, D("5.00"))
    assert meter(SENT + [SENT[-1]])[1:] == (events, costs, sales)
    try:
        meter(SENT + [SENT[2]._replace(quantity=3100)])
    except ValueError as exc:
        assert "E3" in str(exc)
    else:
        raise AssertionError("应拦住同号异量")
    assert price(A2_TOKEN_PRICE, events["E5"].quantity, 1000) - adjustment == D("0.40")
    reserve = price(RATES["推理"][3], 2500, 1000) + RATES["渲染"][3]
    # 只演算报价上限。七月才启动需重新确认，已启动则平台承担可能超出的部分。
    july_quote = price(A2_TOKEN_PRICE, 2500, 1000) + RATES["渲染"][3]
    assert reserve == D("2.60") and july_quote == D("3.10")
    assert max(ZERO, july_quote - reserve) == D("0.50")
    assert prior + reserve == D("6.50")
    assert prior + reserve - sum(sales.values()) == D("0.40")
    assert sum(sales.values()) + sales["E3"] == D("8.50")
    assert total - first == D("1.50") and sum(sales.values()) - prior == D("2.20")
    assert costs["E1"] + costs["E2"] == D("1.00")

    bills = [["合同版本", "客户", "账期", "单据", "费用行", "计费依据", "计价项", "数量",
              "计价单位", "单价元", "抵扣元", "应付元"]]
    for k, r in sorted(events.items()):
        unit, basis, _, rate = RATES[r.kind]
        doc = target(r) if sales[k] else "免收"
        discount = price(rate, r.quantity, basis) - sales[k]
        bills.append(["A1", CUSTOMER, PERIOD, doc, "L" + k[1:], TASK + "/" + r.attempt + "/" + k,
                      r.kind if sales[k] else r.kind + target(r), D(r.quantity) / basis,
                      str(basis) + unit, rate, discount, sales[k]])
    bills.append(["B1", CUSTOMER, PERIOD, "I2", "L7", TASK + "/" + DELIVERY, "交付", count,
                  "份", B1_PRICE, ZERO, by_report])
    bills.append(["C1", CUSTOMER, PERIOD, "I3", "L8", "订阅 S08", "月费", 1, "月",
                  C1_FEE, ZERO, C1_FEE])
    bills.append(["C1", CUSTOMER, PERIOD, "I4" if extra else "额度记录", "L9",
                  TASK + "/" + DELIVERY, "此前已用%d份，本次抵%d份" % (used, consumed),
                  count, "份", C1_EXTRA, consumed * C1_EXTRA, extra])

    # 以单据为粒度匹配银行回款。客户的月费不归入 T57 的新增应付。
    bank = {"I1": ("P1", D("4.50")), "I3": ("P2", D("40.00"))}
    check = [["合同版本", "客户", "账期", "单据", "费用行", "计费依据", "应付元", "银行流水",
              "实收元", "未收元", "应收登记", "收款入账", "核对结果", "关联原单"]]
    seen = set()
    for doc in ("I1", "J1", "I2", "I3", "I4", "额度记录"):
        rows = [row for row in bills[1:] if row[3] == doc]
        if not rows:
            continue
        due = sum(row[-1] for row in rows)
        transfer, paid = bank.get(doc, ("", ZERO))
        if transfer:
            if transfer in seen:
                raise ValueError("银行流水重复匹配")
            seen.add(transfer)
        assert ZERO <= paid <= due
        check.append([rows[0][0], CUSTOMER, PERIOD, doc, "、".join(row[4] for row in rows),
                      "、".join(row[5] for row in rows), due, transfer, paid, due - paid,
                      "AR-" + doc if due else "", "RC-" + transfer if transfer else "",
                      ("已收清" if due == paid else "待收") if due else "额度内", "I1" if doc == "J1" else ""])
    assert seen == {"P1", "P2"}
    expected = {"A1": (D("6.10"), D("4.50")), "B1": (D("5.00"), ZERO),
                "C1": (C1_FEE + extra, C1_FEE)}
    for plan, (due, paid) in expected.items():
        totals = tuple(sum(row[i] for row in check[1:] if row[0] == plan) for i in (6, 8, 9))
        assert totals == (due, paid, due - paid)
        assert sum(row[-1] for row in bills[1:] if row[0] == plan) == due
        print(f"{plan}  单据合计 {due:.2f}  实收 {paid:.2f}  未收 {due-paid:.2f}")
    print(f"用量 {len(events)} 笔，成本 {total:.2f}。C1 本次占 {consumed} 份，新增 {extra:.2f} 元。")
    return {"usage.csv": raw, "bills.csv": bills, "reconciliation.csv": check}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--used", type=int, default=9, choices=range(11), help="此前已用的订阅份数")
    parser.add_argument("--write", type=Path, help="将三张 CSV 写入指定目录，覆盖同名文件")
    args = parser.parse_args()
    tables = replay(args.used)
    if args.write:
        args.write.mkdir(parents=True, exist_ok=True)
        for name, rows in tables.items():
            with (args.write / name).open("w", newline="", encoding="utf-8-sig") as f:
                csv.writer(f, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    main()

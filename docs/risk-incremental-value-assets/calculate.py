"""两组互相独立的教学数据。只读 CSV，Python 3.8+，无第三方依赖。"""
import argparse
import csv
from collections import Counter
from fractions import Fraction
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEGMENTS = {"new": "新客", "returning": "老客"}
ARMS = {"base", "plus_b"}
RULES = {"A", "B", "C"} | {f"D{i:02}" for i in range(1, 33)}


def read_csv(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != columns.split() or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"{path.name} 表头应为 {columns}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name} 第 {reader.line_num} 行列数异常")
            yield row


def replay(path=HERE / "applications.csv"):
    # 仅适用本文规则：同一申请任一规则命中即拦截。逐行代表一段无重叠的连续编号。
    count, amount = Counter(), Counter()
    next_id = 1
    for row in read_csv(path, "first_id last_id amount_yuan matched_rules decision"):
        start, end, price = (int(row[k]) for k in ("first_id", "last_id", "amount_yuan"))
        if start != next_id or end < start or price <= 0:
            raise ValueError(f"请从 {next_id} 开始连续编号，单笔金额须为正整数元")
        next_id = end + 1
        raw = row["matched_rules"].split("|") if row["matched_rules"] else []
        hits = set(raw)
        if not hits <= RULES or len(raw) != len(hits):
            raise ValueError(f"申请 {start} 有未知或重复规则")
        decision = "block" if hits else "pass"
        if row["decision"] != decision:
            raise ValueError(f"申请 {start} 的回放与原决策不一致，先检查策略版本与输入")
        keys = ["all", decision, *hits]
        for removed in ("A", "B", "C", "BC"):
            if hits and not hits.difference(removed):
                keys.append("without_" + removed)
        for k in keys:
            count[k] += end - start + 1
            amount[k] += (end - start + 1) * price
    if not count:
        raise ValueError("没有支付申请")
    return count, amount


def estimate(path=HERE / "experiment.csv", *, loss=400, margin=5, review=5, new_pct=30):
    """按目标结构标准化到 1 万人。金额为整数元，分层权重与均值用有理数。"""
    if min(loss, margin, review) < 0 or not 0 <= new_pct <= 100:
        raise ValueError("单价不能为负，新客占比应在 0 到 100 之间")
    groups = {}
    for row in read_csv(path, "segment arm customers good_sales fraud_cases appeal_only"):
        key = row["segment"], row["arm"]
        if key[0] not in SEGMENTS or key[1] not in ARMS or key in groups:
            raise ValueError(f"客群或分组有误或重复 {key}")
        n, good, fraud, appeals = (int(row[k]) for k in
                                    ("customers", "good_sales", "fraud_cases", "appeal_only"))
        if n < 2 or min(good, fraud, appeals) < 0 or good + fraud + appeals > n:
            raise ValueError(f"{key} 需至少两人，三种非零结果人数互斥且非负，合计不超过入组人数")
        # 三类客户的个人贡献分别为 +margin、-loss、-review，其余客户记 0。
        values = (fraud * loss, good * margin, appeals * review)
        total = values[1] - values[0] - values[2]
        squares = good * margin**2 + fraud * loss**2 + appeals * review**2
        variance_of_mean = Fraction(n * squares - total**2, n**2 * (n - 1))
        groups[key] = tuple(Fraction(v, n) for v in values), variance_of_mean
    if len(groups) != 4:
        raise ValueError("新客和老客均需 base、plus_b 两组")
    totals = [Fraction() for _ in range(3)]
    details = {}
    variance = Fraction()
    for segment in SEGMENTS:
        size = 100 * (new_pct if segment == "new" else 100 - new_pct)
        base, v0 = groups[segment, "base"]
        plus, v1 = groups[segment, "plus_b"]
        # 减少的净损失、少赚的毛利、增加的复核费。后两项是成本。
        delta = (base[0] - plus[0], base[1] - plus[1], plus[2] - base[2])
        per_person = delta[0] - delta[1] - delta[2]
        details[segment] = (size, per_person, size * per_person)
        totals = [s + size * d for s, d in zip(totals, delta)]
        # 假设客户之间独立，四个组独立，目标权重固定。仅供演示抽样波动量级。
        variance += size**2 * (v0 + v1)
    return details, totals, totals[0] - totals[1] - totals[2], sqrt(variance)


def main():
    parser = argparse.ArgumentParser(description="复算当天决策差异和独立历史客群的增量贡献，两者禁止相乘。")
    parser.add_argument("--new-pct", type=int, default=30, help="目标客群中新客比例，整数百分数")
    parser.add_argument("--loss", type=int, default=400, help="每笔欺诈净损失（整数元）")
    parser.add_argument("--margin", type=int, default=5, help="每笔正常成交贡献毛利（整数元）")
    parser.add_argument("--review", type=int, default=5, help="每次申诉复核成本（整数元）")
    args = parser.parse_args()
    try:
        count, amount = replay()
        details, costs, result, se = estimate(**vars(args))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print("样例一｜当天申请，按原策略分别移除规则")
    for key, label in [("all", "全部"), ("block", "最终拦截"), ("pass", "通过")]:
        print(f"{label} {count[key]:,} 笔，{amount[key]:,} 元")
    for rule in ("A", "B", "C", "BC"):
        name = "B、C 一起" if rule == "BC" else f"{rule} 命中 {amount[rule]:,} 元，"
        k = "without_" + rule
        print(f"{name}移除后改变 {count[k]:,} 笔，{amount[k]:,} 元")
    print("样例二｜历史两组比较，统一到目标人群 10,000 人")
    for key, (n, per, benefit) in details.items():
        print(f"{SEGMENTS[key]} {n:,} 人，人均 {float(per):+,.2f} 元，合计 {float(benefit):+,.2f} 元")
    for label, cost in zip(("减少的净损失", "少赚的正常交易毛利", "增加的复核费"), costs):
        print(f"{label} {float(cost):,.2f} 元")
    print(f"每万人增量贡献 {float(result):+,.2f} 元，标准误约 {se:,.2f} 元")
    print("仅为教学估计，不代表当天已避免的损失。")


if __name__ == "__main__":
    main()

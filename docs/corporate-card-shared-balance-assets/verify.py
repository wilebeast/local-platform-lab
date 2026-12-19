#!/usr/bin/env python3
"""双连接授权实验。仅使用临时 SQLite 文件，金额单位为分，演示单公司、单币种。"""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

CNY = 100
JAN = "2026-01"
AMOUNT = 8000 * CNY
WALLET = ("company-main", "CNY")  # 实验中两张卡共用同一资金账户


def check(condition, explanation):
    if not condition:
        raise AssertionError(explanation)


def setup(path, cash=10000, dept_room=20000):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE wallet (
                wallet_id TEXT NOT NULL, currency TEXT NOT NULL,
                posted INTEGER NOT NULL, held INTEGER NOT NULL,
                PRIMARY KEY(wallet_id,currency)
            );
            CREATE TABLE budget (
                scope TEXT, period TEXT, currency TEXT,
                ceiling INTEGER NOT NULL, spent INTEGER NOT NULL, held INTEGER NOT NULL,
                PRIMARY KEY(scope,period,currency)
            );
            CREATE TABLE decision (
                request_id TEXT PRIMARY KEY, card TEXT NOT NULL, amount INTEGER NOT NULL,
                verdict TEXT NOT NULL
            );
        """)
        db.execute("INSERT INTO wallet VALUES (?,?,?,0)", (*WALLET, cash * CNY))
        for scope, ceiling, spent in [
            ("company", 1050000, 990000), ("sales", 120000, 120000 - dept_room),
            ("A", 20000, 4000), ("B", 20000, 8000)
        ]:
            db.execute("INSERT INTO budget VALUES (?,?, 'CNY',?,?,0)",
                       (scope, JAN, ceiling * CNY, spent * CNY))


def authorize(path, request, card, amount, *, gate=None, unsafe=False):
    if type(amount) is not int or amount <= 0 or card not in ("A", "B"):
        raise ValueError("无效金额或卡号")
    with closing(sqlite3.connect(path, timeout=10, isolation_level=None)) as db:
        # 两个连接先各查一次，再一起申请。两个查询都在写事务之外。
        seen, = db.execute("SELECT posted-held FROM wallet WHERE wallet_id=? AND currency=?",
                           WALLET).fetchone()
        if gate is not None:
            gate.wait(timeout=10)
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT card,amount,verdict FROM decision WHERE request_id=?",
                           (request,)).fetchone()
        if prior:
            if prior[:2] != (card, amount):
                raise ValueError("同一授权请求号对应了不同的卡或金额")
            db.commit()
            return seen, prior[2]

        db.execute("SAVEPOINT hold")
        if unsafe:
            # 故意构造的错误对照，只用于已知有足够单笔余额的双请求实验。
            check(seen >= amount, "反例需要两次旧读数都够用")
            db.execute("UPDATE wallet SET held=held+? WHERE wallet_id=? AND currency=?",
                       (amount, *WALLET))
            funded = True
        else:
            funded = db.execute("""
                UPDATE wallet SET held=held+:amount
                 WHERE wallet_id=:wallet_id AND currency=:currency
                   AND :amount>0 AND posted-held>=:amount
            """, {"wallet_id": WALLET[0], "currency": WALLET[1], "amount": amount}).rowcount == 1

        verdict = "批准" if funded else "资金不足"
        if funded:
            for scope in ("company", "sales", card):
                if db.execute("""
                    UPDATE budget SET held=held+:amount
                     WHERE scope=:scope AND period=:period AND currency='CNY'
                       AND ceiling-spent-held>=:amount
                """, {"amount": amount, "scope": scope, "period": JAN}).rowcount != 1:
                    verdict = scope + "额度不足"
                    break
        if verdict != "批准":
            # 退回本次全部占用，保留拒绝决定。异常退出由关闭连接回滚。
            db.execute("ROLLBACK TO hold")
        db.execute("RELEASE hold")
        db.execute("INSERT INTO decision VALUES (?,?,?,?)", (request, card, amount, verdict))
        db.commit()
        return seen, verdict


def snapshot(path):
    with closing(sqlite3.connect(path)) as db:
        held, free = db.execute("SELECT held,posted-held FROM wallet WHERE wallet_id=? AND currency=?",
                                WALLET).fetchone()
        budgets = dict(db.execute("SELECT scope,held FROM budget"))
        attempts = db.execute("SELECT COUNT(*) FROM decision").fetchone()[0]
    check(held == budgets["company"] == budgets["sales"] == budgets["A"] + budgets["B"],
          "各维度占用不一致")
    return held // CNY, free // CNY, attempts


def race(path, title, *, expected, results, unsafe=False, same=False, **setup_args):
    setup(path, **setup_args)
    gate = Barrier(2)
    cards = ("A", "A" if same else "B")
    with ThreadPoolExecutor(max_workers=2) as pool:
        fs = [pool.submit(authorize, path, "auth-" + card, card, AMOUNT,
                          gate=gate, unsafe=unsafe) for card in cards]
        responses = [f.result(timeout=25) for f in fs]
    available = setup_args.get("cash", 10000)
    check(all(seen == available * CNY for seen, _ in responses), "初始读数不一致")
    outcomes = [verdict for _, verdict in responses]
    check(sorted(outcomes) == sorted(results), outcomes)
    state = snapshot(path)
    check(state == expected, state)
    print(f"{title}：读数均为 {available} 元，{' / '.join(outcomes)}，"
          f"冻结 {state[0]} 元，可用 {state[1]} 元，决定 {state[2]} 条")


def monthly_example():
    # 独立的算术复核，固定 A 获批。非外部清算模拟，金额在此段以整元列示。
    january = (60000, 20000, 16000)  # 公司、销售部、卡 A 的月剩余
    february = (1050000, 120000, 20000)
    posted, held, amount = 10000, 0, 8000
    held += amount
    january = tuple(left - amount for left in january)
    check((posted - held, january) == (2000, (52000, 12000, 8000)), "授权占用")
    # 另一条分支，若其后另冻 1800 元，原授权最终清算 8600 元。
    after_hotel, ticket_hold = posted - 8600, 1800
    check(after_hotel == 1400 and after_hotel - ticket_hold == -400, "资金敞口")
    check(after_hotel - (ticket_hold - 1800) == 1400, "车票全额解冻后敞口消失")
    capture, refund = 7600, 2000
    posted -= capture
    held -= amount  # 仅在已确认尾款解除、不会继续保留时释放整笔冻结
    january = tuple(left + (amount - capture) for left in january)
    check((posted - held, january) == (2400, (52400, 12400, 8400)), "最终清算")
    posted += refund
    january = tuple(left + refund for left in january)
    check((posted - held, january) == (4400, (54400, 14400, 10400)), "原月净额")
    print(f"跨月算例：退款后可用 {posted-held} 元，1 月余量 {january}，2 月余量 {february}")


def main():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        race(root / "unsafe.db", "错误对照", unsafe=True,
             results=["批准", "批准"], expected=(16000, -6000, 2))
        race(root / "cash.db", "资金竞争",
             results=["批准", "资金不足"], expected=(8000, 2000, 2))
        race(root / "dept.db", "预算竞争", cash=30000, dept_room=10000,
             results=["批准", "sales额度不足"], expected=(8000, 22000, 2))
        path = root / "replay.db"
        race(path, "并发重投", same=True, results=["批准", "批准"], expected=(8000, 2000, 1))
        try:
            authorize(path, "auth-A", "A", AMOUNT + 1)
        except ValueError as exc:
            print("参数冲突：", exc)
        else:
            raise AssertionError("复用了同一请求号却未报错")
        check(snapshot(path) == (8000, 2000, 1), "冲突影响原记录")

        card = root / "card.db"
        setup(card, cash=30000)
        refusal = authorize(card, "auth-C", "A", 17000 * CNY)[1]
        check(refusal == "A额度不足" and snapshot(card) == (0, 30000, 1), "卡拒绝应全部退回")
        print("卡限额不足：公司资金和预算均未占用")
    monthly_example()
    print("全部验算通过。")


if __name__ == "__main__":
    main()

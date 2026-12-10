#!/usr/bin/env python3
"""Bounded teaching model, NOT a PSP, SQL concurrency test or production SDK.

All amounts are integer minor units. Each observer step models one committed
local transaction. Exhaustive permutations examine ordering, not DB locking.
"""

from dataclasses import dataclass, field
from itertools import permutations
import json
from pathlib import Path


CASE = json.loads(Path(__file__).with_name("case.json").read_text())
AMOUNT = CASE["order_amount_minor"]
CURRENCY = CASE["currency"]


@dataclass
class Provider:
    name: str
    # Each instance has its own idempotency scope. Retention is not simulated.
    requests: dict = field(default_factory=dict)

    def collect(self, key, amount=AMOUNT, currency=CURRENCY):
        fingerprint = (amount, currency)
        if key in self.requests:
            saved_fingerprint, receipt = self.requests[key]
            if saved_fingerprint != fingerprint:
                raise ValueError("idempotency parameter conflict")
            return receipt
        receipt = (self.name, f"receipt-{len(self.requests) + 1}")
        self.requests[key] = (fingerprint, receipt)
        return receipt


@dataclass
class Refund:
    receipt: tuple
    amount: int
    state: str = "processing"


@dataclass
class OrderModel:
    open_for_payment: bool = True
    payments: dict = field(default_factory=dict)
    effective: tuple | None = None
    refunds: dict = field(default_factory=dict)

    def observe_success(self, receipt, amount=AMOUNT, currency=CURRENCY):
        """A committed success observation, query or callback.

        DB implementation must enforce receipt uniqueness and guarded order
        allocation in real transactions. These operations are atomic here.
        """
        if receipt in self.payments:
            if self.payments[receipt] != (amount, currency):
                raise ValueError("conflicting receipt evidence")
            return
        self.payments[receipt] = (amount, currency)
        eligible = (self.open_for_payment and amount == AMOUNT
                    and currency == CURRENCY)
        if eligible and self.effective is None:
            self.effective = receipt
        else:
            self.reserve_refund(f"surplus:{receipt[0]}:{receipt[1]}", receipt, amount)

    def reserve_refund(self, business_ref, receipt, amount):
        if business_ref in self.refunds:
            saved = self.refunds[business_ref]
            if (saved.receipt, saved.amount) != (receipt, amount):
                raise ValueError("refund business reference conflict")
            return saved
        if receipt == self.effective:
            raise ValueError("not a surplus receipt")
        original, _currency = self.payments[receipt]
        committed = sum(r.amount for r in self.refunds.values()
                        if r.receipt == receipt and r.state in ("processing", "succeeded"))
        if amount <= 0 or committed + amount > original:
            raise ValueError("refund budget exceeded")
        result = Refund(receipt, amount)
        self.refunds[business_ref] = result
        return result

    def complete_refund(self, business_ref):
        # Repeat confirmation restores the same fact; never increments a total.
        self.refunds[business_ref].state = "succeeded"

    def check(self):
        receipts = sum(amount for amount, currency in self.payments.values())
        allocated = self.payments[self.effective][0] if self.effective else 0
        processing = sum(r.amount for r in self.refunds.values() if r.state == "processing")
        returned = sum(r.amount for r in self.refunds.values() if r.state == "succeeded")
        assert receipts == allocated + processing + returned
        assert allocated <= AMOUNT
        assert len([r for r in self.refunds.values() if r.receipt == self.effective]) == 0
        return receipts, allocated, processing, returned


def may_create_next_attempt(outcome, *, reason_allows_retry=True,
                            order_open=True, already_paid=False):
    safe_end = outcome in ("failed_final", "cancelled_final")
    return safe_end and reason_allows_retry and order_open and not already_paid


def expect_rejected(fn, message):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(message)


def main():
    a, b = Provider("A"), Provider("B")
    pa = a.collect("collect-op-a")
    assert a.collect("collect-op-a") == pa
    expect_rejected(lambda: a.collect("collect-op-a", AMOUNT + 1),
                    "same key must reject different amount")
    pb = b.collect("collect-op-a")
    assert pa != pb and len(a.requests) + len(b.requests) == 2
    print("PASS 1 same key: A replay = one receipt; A + B = two receipts / 40000 minor")

    # Unique observation labels model different callbacks/query responses.
    # All A observations refer to the same receipt; likewise for B.
    observations = ("A1", "A2", "A3", "B1", "B2", "B3")
    schedules = 0
    for order in permutations(observations):
        model = OrderModel()
        for event in order:
            model.observe_success(pa if event.startswith("A") else pb)
            model.check()
        assert model.check() == (40000, 20000, 20000, 0)
        assert len(model.payments) == 2 and len(model.refunds) == 1
        ref = next(iter(model.refunds))
        model.complete_refund(ref)
        model.complete_refund(ref)
        assert model.check() == (40000, 20000, 0, 20000)
        schedules += 1
    assert schedules == 720
    print(f"PASS 2 {schedules} observation schedules: two facts, one allocation, one surplus refund")

    for outcome in ("unknown", "pending", "requires_action", "succeeded"):
        assert not may_create_next_attempt(outcome)
    for outcome in ("failed_final", "cancelled_final"):
        assert may_create_next_attempt(outcome)
        assert not may_create_next_attempt(outcome, order_open=False)
        assert not may_create_next_attempt(outcome, already_paid=True)
        assert not may_create_next_attempt(outcome, reason_allows_retry=False)
    # Lease expiry is intentionally not an input: it doesn't prove finality.
    print("PASS 3 unknown/pending/action block new collection; safe end still needs business permission")

    model = OrderModel()
    model.observe_success(pb)
    model.observe_success(pa)
    ref = next(iter(model.refunds))
    assert model.reserve_refund(ref, pa, AMOUNT) is model.refunds[ref]
    expect_rejected(lambda: model.reserve_refund("another-refund", pa, AMOUNT),
                    "different ID must not evade refund budget")
    # Unknown refund keeps processing reservation.
    assert model.check() == (40000, 20000, 20000, 0)
    model.complete_refund(ref)
    expect_rejected(lambda: model.reserve_refund("third-refund", pa, 1),
                    "completed refund still consumes refundable amount")
    expect_rejected(lambda: model.reserve_refund("wrong-source", pb, 1),
                    "surplus workflow must not refund effective payment")
    print("PASS 4 refund identity and amount budget protect different failure modes")

    closed = OrderModel(open_for_payment=False)
    closed.observe_success(pa)
    closed.observe_success(pb)
    assert closed.check() == (40000, 0, 40000, 0)
    assert closed.effective is None and len(closed.refunds) == 2
    print("PASS 5 closed order: both receipts preserved, neither fulfills, both enter refund workflow")

    model = OrderModel()
    model.observe_success(pa)
    expect_rejected(lambda: model.observe_success(pa, AMOUNT + 1),
                    "receipt conflict must be investigated, not overwritten")
    print("PASS 6 conflicting amount evidence rejected")

    # Two requests read the same advisory snapshot. Guarded reservation is a
    # single state transition here, NOT a Redis/SQL concurrency proof.
    snapshot_for_first = snapshot_for_second = 1
    assert snapshot_for_first + snapshot_for_second == 2
    remaining, grants = 1, 0
    for _request in range(2):
        if remaining >= 1:
            remaining -= 1
            grants += 1
    assert remaining == 0 and grants == 1
    print("PASS 7 route snapshot is advisory; atomic capacity reservation grants only one")

    eligible = {"A": (True, 120), "B": (True, 160), "C": (False, 80)}
    selected = min((code for code, (allowed, _cost) in eligible.items() if allowed),
                   key=lambda code: (eligible[code][1], code))
    assert selected == "A"
    assert CASE["metric_successful_orders"] / CASE["metric_orders"] == 0.95
    assert round(CASE["metric_successful_attempts"] / CASE["metric_attempts"] * 100, 2) == 86.36
    print("PASS 8 eligibility before cost; order success 95%, attempt success 86.36%")
    print("All teaching checks passed. No external channels or database concurrency tested.")


if __name__ == "__main__":
    main()

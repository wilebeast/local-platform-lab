#!/usr/bin/env python3
"""Synthetic accounting walkthrough. No database, HTTP, credentials, or funds.

The model treats each post as an atomic local step. Sequential interleavings
illustrate business guards; they do not prove database or distributed safety.
"""

from copy import deepcopy
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CASE = json.loads((ROOT / "case.json").read_text())
TYPES = {
    "cash": "asset", "channel_receivable": "asset",
    "payout_in_transit": "asset", "merchant_recovery": "asset",
    "merchant_pending": "liability", "merchant_available": "liability",
    "payout_held": "liability", "refund_held": "liability",
    "fee_income": "revenue", "risk_expense": "expense", "capital": "equity",
}
PROTECTED = {"cash", "channel_receivable", "merchant_pending", "merchant_available",
             "payout_held", "refund_held", "payout_in_transit", "merchant_recovery"}


def line(account, side, amount):
    return (account, side, amount)


class Ledger:
    def __init__(self):
        self.balances = dict.fromkeys(TYPES, 0)
        self.journals = {}

    def post(self, business_key, lines, *, enforce_funds=True):
        lines = tuple(lines)
        if business_key in self.journals:
            if self.journals[business_key] != lines:
                raise ValueError("idempotency content conflict")
            return False
        if len(lines) < 2:
            raise ValueError("incomplete journal")
        if any(account not in TYPES or side not in ("debit", "credit") or
               not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0
               for account, side, amount in lines):
            raise ValueError("invalid posting")
        debits = sum(amount for _, side, amount in lines if side == "debit")
        credits = sum(amount for _, side, amount in lines if side == "credit")
        if debits != credits:
            raise ValueError("unbalanced journal")
        next_balances = self.balances.copy()
        for account, side, amount in lines:
            normal = "debit" if TYPES[account] in ("asset", "expense") else "credit"
            next_balances[account] += amount if side == normal else -amount
        if enforce_funds and any(next_balances[account] < 0 for account in PROTECTED):
            raise ValueError("funds permission rejected")
        # Publish both the journal and the entire projection only after checks.
        self.balances = next_balances
        self.journals[business_key] = lines
        self.check_equation()
        return True

    def check_equation(self):
        totals = {kind: sum(self.balances[name] for name, t in TYPES.items() if t == kind)
                  for kind in set(TYPES.values())}
        assert totals["asset"] + totals["expense"] == (
            totals["liability"] + totals["equity"] + totals["revenue"])


def journals():
    c = CASE
    payment, fee, merchant = (c["payment_minor"], c["service_fee_minor"],
                              c["merchant_entitlement_minor"])
    return {
        "J1": (line("channel_receivable", "debit", payment),
               line("merchant_pending", "credit", merchant),
               line("fee_income", "credit", fee)),
        "J2": (line("cash", "debit", payment), line("channel_receivable", "credit", payment)),
        "J3": (line("merchant_pending", "debit", merchant), line("merchant_available", "credit", merchant)),
        "J4": (line("merchant_available", "debit", merchant), line("payout_held", "credit", merchant)),
        "J5": (line("payout_in_transit", "debit", merchant), line("cash", "credit", merchant)),
        "J6": (line("payout_held", "debit", merchant), line("payout_in_transit", "credit", merchant)),
        "R1": (line("merchant_available", "debit", c["refund_merchant_share_minor"]),
               line("fee_income", "debit", c["refunded_fee_minor"]),
               line("refund_held", "credit", c["partial_refund_minor"])),
        "R2": (line("refund_held", "debit", c["partial_refund_minor"]),
               line("cash", "credit", c["partial_refund_minor"])),
    }


def through(*keys):
    ledger = Ledger()
    definitions = journals()
    for key in keys:
        ledger.post(key, definitions[key])
    return ledger


def rejected_without_changes(ledger, business_key, lines):
    previous = deepcopy((ledger.balances, ledger.journals))
    try:
        ledger.post(business_key, lines)
    except ValueError:
        assert (ledger.balances, ledger.journals) == previous
        return
    raise AssertionError("expected a rejected operation")


def main():
    c, defs = CASE, journals()
    assert c["synthetic"] is True and c["currency"] == "CNY" and c["unit"] == "minor"
    assert c["payment_minor"] == c["service_fee_minor"] + c["merchant_entitlement_minor"]
    assert c["partial_refund_minor"] == c["refund_merchant_share_minor"] + c["refunded_fee_minor"]

    one = through("J1")
    assert [one.balances[a] for a in ("cash", "channel_receivable", "merchant_pending", "fee_income")] == [0, 10000, 9800, 200]
    print("PASS 1 receipt: cash=0, channel_receivable=100.00, merchant_pending=98.00, revenue=2.00")

    two = through("J1", "J2")
    assert two.balances["cash"] == 10000 and two.balances["merchant_available"] == 0
    two.post("J3", defs["J3"])
    assert two.balances["merchant_available"] == 9800
    print("PASS 2 cash receipt does not by itself grant availability; maturity grants 98.00")

    normal = through("J1", "J2", "J3", "J4", "J5")
    assert normal.balances["cash"] == 200
    assert normal.balances["payout_held"] == normal.balances["payout_in_transit"] == 9800
    normal.post("J6", defs["J6"])
    assert normal.balances["payout_held"] == normal.balances["payout_in_transit"] == 0
    assert normal.balances["cash"] == normal.balances["fee_income"] == 200
    print("PASS 3 payout: in-transit and held stay paired; final cash=2.00, merchant received=98.00")

    before = deepcopy((normal.balances, normal.journals))
    assert normal.post("J6", defs["J6"]) is False
    assert (normal.balances, normal.journals) == before
    rejected_without_changes(normal, "J6", (line("payout_held", "debit", 9700),
                                            line("payout_in_transit", "credit", 9700)))
    rejected_without_changes(normal, "bad-journal", (line("cash", "debit", 100),
                                                     line("fee_income", "credit", 99)))
    print("PASS 4 duplicate business key is a no-op; changed content and imbalance are rejected atomically")

    partial = through("J1", "J2", "J3", "R1")
    assert partial.balances["merchant_available"] == 5880
    assert partial.balances["refund_held"] == 4000 and partial.balances["fee_income"] == 120
    partial.post("R2", defs["R2"])
    assert partial.balances["cash"] == 6000 and partial.balances["refund_held"] == 0
    print("PASS partial refund: refund=40.00, merchant share=39.20, fee reversal=0.80; cash=60.00")

    payout70 = (line("merchant_available", "debit", c["competing_payout_minor"]),
                line("payout_held", "credit", c["competing_payout_minor"]))
    refund_first = through("J1", "J2", "J3", "R1")
    rejected_without_changes(refund_first, "payout70", payout70)
    payout_first = through("J1", "J2", "J3")
    payout_first.post("payout70", payout70)
    rejected_without_changes(payout_first, "R1", defs["R1"])
    assert payout_first.balances["merchant_available"] == 2800
    unsafe = through("J1", "J2", "J3")
    unsafe.post("payout70", payout70)
    unsafe.post("unsafe-refund", defs["R1"], enforce_funds=False)
    assert unsafe.balances["merchant_available"] == -1120
    unsafe.check_equation()
    print("PASS 5 both execution orders reject over-use; counterexample: balanced journals can leave available=-11.20")

    dispute = Ledger()
    capital = c["dispute_branch_initial_capital_minor"]
    dispute.post("capital:opening", (line("cash", "debit", capital), line("capital", "credit", capital)))
    for key in ("J1", "J2", "J3", "J4", "J5", "J6"):
        dispute.post(key, defs[key])
    assert dispute.balances["cash"] == 20200
    dispute.post("D1", (line("merchant_recovery", "debit", c["chargeback_minor"]),
                        line("cash", "credit", c["chargeback_minor"])))
    assert dispute.balances["cash"] == 10200 and dispute.balances["merchant_recovery"] == 10000
    dispute.post("D2", (line("cash", "debit", c["merchant_recovery_received_minor"]),
                        line("merchant_recovery", "credit", c["merchant_recovery_received_minor"])))
    dispute.post("D3", (line("risk_expense", "debit", c["writeoff_minor"]),
                        line("merchant_recovery", "credit", c["writeoff_minor"])))
    equity_after_profit = (dispute.balances["capital"] + dispute.balances["fee_income"] -
                           dispute.balances["risk_expense"])
    assert dispute.balances["cash"] == equity_after_profit == 13200
    assert dispute.balances["merchant_recovery"] == 0
    print("PASS 6 dispute: cash=132.00, recovery_due=0, expense=70.00, equity_after_profit=132.00")
    print("SCOPE local arithmetic and sequential business-guard model; not production or database concurrency verification")


if __name__ == "__main__":
    main()

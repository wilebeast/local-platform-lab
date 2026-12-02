#!/usr/bin/env python3
"""Explore an illustrative transfer protocol; no databases, services, or funds.

Each ledger transition below stands for one fully committed local transaction.
This finite model checks safety and existence of completion paths, not actual
storage durability, network recovery, database isolation, or worker fairness.
"""

from collections import defaultdict, deque
from dataclasses import dataclass, replace


AMOUNT = 10_000  # CNY minor units
NORMAL_SIDE = {
    "customer_a": "credit",
    "customer_b": "credit",
    "internal_payable": "credit",
    "internal_receivable": "debit",
}
JA = (("customer_a", "debit", AMOUNT),
      ("internal_payable", "credit", AMOUNT))
JB = (("internal_receivable", "debit", AMOUNT),
      ("customer_b", "credit", AMOUNT))
JA2 = (("internal_payable", "debit", AMOUNT),
       ("customer_a", "credit", AMOUNT))


def check_journal(lines):
    assert len(lines) >= 2
    assert all(side in ("debit", "credit") and amount > 0
               for _, side, amount in lines)
    assert sum(amount for _, side, amount in lines if side == "debit") == sum(
        amount for _, side, amount in lines if side == "credit")


def project(*journals):
    balances = dict.fromkeys(NORMAL_SIDE, 0)
    balances["customer_a"] = AMOUNT
    for journal in journals:
        check_journal(journal)
        for account, side, amount in journal:
            balances[account] += amount if side == NORMAL_SIDE[account] else -amount
    return balances


@dataclass(frozen=True)
class State:
    source_debited: bool = False
    source_observed: bool = False
    target_outcome: str = "absent"
    target_observed: str = "unknown"
    source_refunded: bool = False
    refund_observed: bool = False
    reported_result: str = "processing"


def money(state):
    a = AMOUNT if not state.source_debited or state.source_refunded else 0
    b = AMOUNT if state.target_outcome == "applied" else 0
    transit = (AMOUNT if state.source_debited and not state.source_refunded
               and state.target_outcome != "applied" else 0)
    return a, b, transit


def check_invariants(state):
    a, b, transit = money(state)
    assert min(a, b, transit) >= 0, ("negative amount", state)
    assert a + b + transit == AMOUNT, ("money not conserved", state)
    assert not (state.target_outcome == "applied" and state.source_refunded), (
        "credit and compensation both completed", state)
    if state.source_observed:
        assert state.source_debited
    if state.target_outcome == "applied":
        assert state.source_debited and state.source_observed
    if state.target_observed != "unknown":
        assert state.target_observed == state.target_outcome
    if state.source_refunded:
        assert state.source_debited
        assert state.target_outcome == state.target_observed == "cancelled"
    if state.refund_observed:
        assert state.source_refunded
    if state.reported_result == "succeeded":
        assert state.source_observed and state.target_observed == "applied"
        assert not state.source_refunded
    if state.reported_result == "compensated":
        assert state.refund_observed and state.target_observed == "cancelled"


def step(state, operation):
    # All retries reuse the same operation identity. Applying a committed step
    # again returns its existing result instead of producing another journal.
    if operation == "debit":
        return replace(state, source_debited=True)
    if operation == "observe_debit" and state.source_debited:
        return replace(state, source_observed=True)
    if operation == "credit" and state.source_observed:
        if state.target_outcome == "absent":
            # B has a trusted source-commit confirmation. B does not consult
            # A's current refund state; its local cancellation record fences
            # delayed requests that carry an old source confirmation.
            return replace(state, target_outcome="applied")
    if operation == "cancel_credit" and state.source_observed:
        if state.target_outcome == "absent":
            # Persists even when the credit request has not arrived yet.
            return replace(state, target_outcome="cancelled")
    if operation == "observe_target" and state.target_outcome != "absent":
        return replace(state, target_observed=state.target_outcome)
    if operation == "compensate_debit":
        if state.source_observed and state.target_observed == "cancelled":
            return replace(state, source_refunded=True)
    if operation == "observe_refund" and state.source_refunded:
        return replace(state, refund_observed=True)
    if operation == "report_result":
        if state.source_observed and state.target_observed == "applied":
            return replace(state, reported_result="succeeded")
        if state.refund_observed:
            return replace(state, reported_result="compensated")
    # A pause, restart, or lost reply changes no committed fact. Observations
    # are separate actions so the explorer includes commit/acknowledgment gaps.
    return state


OPERATIONS = ("debit", "observe_debit", "credit", "cancel_credit",
              "observe_target", "compensate_debit", "observe_refund",
              "report_result", "pause_or_lost_reply")


def explore():
    queue = deque([State()])
    seen = {State()}
    reverse_edges = defaultdict(set)
    checked_edges = 0
    while queue:
        current = queue.popleft()
        check_invariants(current)
        for operation in OPERATIONS:
            following = step(current, operation)
            check_invariants(following)
            if current.target_outcome != "absent":
                assert following.target_outcome == current.target_outcome
            if current.reported_result != "processing":
                assert following.reported_result == current.reported_result
            checked_edges += 1
            reverse_edges[following].add(current)
            if following not in seen:
                seen.add(following)
                queue.append(following)

    terminal = {state for state in seen if state.reported_result != "processing"}
    reachable_from_terminal = set(terminal)
    queue = deque(terminal)
    while queue:
        for previous in reverse_edges[queue.popleft()]:
            if previous not in reachable_from_terminal:
                reachable_from_terminal.add(previous)
                queue.append(previous)
    assert seen == reachable_from_terminal, "a reachable state has no completion path"
    # Existence of a path does not prove that a real worker will eventually run.
    return len(seen), checked_edges


def expect_unsafe(state):
    try:
        check_invariants(state)
    except AssertionError:
        return
    raise AssertionError("unsafe example escaped the invariant check")


def main():
    pending = project(JA)
    assert pending["customer_a"] == 0 and pending["internal_payable"] == AMOUNT
    success = project(JA, JB)
    assert success["customer_a"] == 0 and success["customer_b"] == AMOUNT
    assert success["internal_payable"] == success["internal_receivable"] == AMOUNT
    # These matching internal positions offset in the consolidated view.
    assert success["internal_payable"] - success["internal_receivable"] == 0
    compensated = project(JA, JA2)
    assert compensated == dict(customer_a=AMOUNT, customer_b=0,
                               internal_payable=0, internal_receivable=0)
    print("PASS journal balance, internal-position matching, and compensation")

    duplicated = project(JA, JB, JB)
    assert duplicated["customer_b"] == 2 * AMOUNT
    print("COUNTEREXAMPLE balanced journals can still credit B twice: B=200.00")

    # A 'not found' read is followed by an unguarded refund and a delayed credit.
    unsafe = State(source_debited=True, source_observed=True,
                   target_outcome="applied", source_refunded=True)
    expect_unsafe(unsafe)
    a, b, _ = money(unsafe)
    print(f"COUNTEREXAMPLE refund on 'not found', then delayed credit: A={a / 100:.2f}, B={b / 100:.2f}")

    safe = State()
    for operation in ("debit", "observe_debit", "cancel_credit", "observe_target",
                      "compensate_debit", "credit", "compensate_debit",
                      "observe_refund", "report_result"):
        safe = step(safe, operation)
        check_invariants(safe)
    assert safe.reported_result == "compensated" and money(safe) == (AMOUNT, 0, 0)
    print("PASS cancellation blocks delayed credit and repeated compensation")

    # If the cancellation record were removed, B could accept that old credit.
    broken = step(replace(safe, target_outcome="absent"), "credit")
    expect_unsafe(broken)
    print("COUNTEREXAMPLE deleting cancellation evidence admits a stale credit")

    recovered = State()
    for operation in ("debit", "observe_debit", "credit", "pause_or_lost_reply",
                      "credit", "cancel_credit", "observe_target", "report_result"):
        recovered = step(recovered, operation)
        check_invariants(recovered)
    assert recovered.reported_result == "succeeded" and money(recovered) == (0, AMOUNT, 0)
    print("PASS lost credit reply: retry does not recredit; cancellation cannot win")

    states, edges = explore()
    print(f"PASS finite safety exploration: {states} reachable states, {edges} checked transitions")
    print("PASS each reachable state has a completion path under available participants")
    print("SCOPE illustrative atomic-step model; not a database or production verification")


if __name__ == "__main__":
    main()

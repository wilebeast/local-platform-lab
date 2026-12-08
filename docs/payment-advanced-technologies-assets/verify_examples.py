#!/usr/bin/env python3
"""Five bounded teaching calculations, not service, cryptographic or performance tests."""

import argparse
from datetime import datetime
from decimal import Decimal
from itertools import permutations
import json
from pathlib import Path


def examples():
    results = []

    def passed(name, evidence):
        results.append(dict(case=name, result='passed', evidence=evidence))
        print(f'PASS {name}: {evidence}', flush=True)

    steps = ('read_A','write_A','read_B','write_B')
    orders = [p for p in permutations(steps)
              if p.index('read_A') < p.index('write_A') and p.index('read_B') < p.index('write_B')]
    unsafe = []
    for order in orders:
        reserved, permissions = 0, {}
        for step in order:
            action, actor = step.split('_')
            if action == 'read':
                permissions[actor] = 10000-reserved >= 8000
            elif permissions[actor]:
                reserved += 8000
        if reserved > 10000:
            unsafe.append(order)
    assert len(orders) == 6 and len(unsafe) == 4
    for actors in permutations(('A','B')):
        reserved = 0
        for actor in actors:
            if 10000-reserved >= 8000:
                reserved += 8000
        assert reserved == 8000
    passed('01_interleavings', 'six read/write interleavings, four violate capacity; both atomic-operation orders reserve only 8000; bounded toy model, not TLA+')

    def journal_delta(postings):
        return sum(amount if side == 'debit' else -amount for side, amount in postings)
    assert journal_delta([('debit',10000),('credit',10000)]) == 0
    assert journal_delta([('debit',10000),('credit',9900)]) == 100
    passed('02_journal_balance', 'same-currency 10000 debit/credit balances; missing credit 100 is detected; no actual ledger mutation')

    rights, consumed = {'A':6000,'B':4000}, 0

    def invariant():
        assert all(n >= 0 for n in rights.values()) and consumed+sum(rights.values()) == 10000

    def spend(actor, amount):
        nonlocal consumed
        assert amount > 0
        if rights[actor] < amount:
            return False
        rights[actor] -= amount
        consumed += amount
        invariant()
        return True

    invariant()
    assert spend('A',5000) and spend('B',3000)
    assert not spend('B',2000)
    assert rights == {'A':1000,'B':1000}
    # An atomic toy transfer, not a geo-replicated rights-transfer protocol.
    rights['A'] -= 1000
    rights['B'] += 1000
    invariant()
    assert spend('B',2000) and consumed == 10000 and sum(rights.values()) == 0
    passed('03_consumption_rights', 'rights initially 6000/4000; a request exceeding local rights is rejected; coordinated toy transfer preserves total 10000')

    count, fee = Decimal('10000'), Decimal('2')
    route_a = count*Decimal('0.98')*fee-count*Decimal('0.10')-Decimal('5000')
    route_b = count*Decimal('0.96')*fee-count*Decimal('0.15')-Decimal('1000')
    assert route_a == Decimal('13600') and route_b == Decimal('16700')
    assert route_b-route_a == Decimal('3100')
    passed('04_routing_contribution', 'synthetic comparable cohorts: route A=13600, B=16700, difference=3100; arithmetic only, not causal model validation')

    def instant(value):
        return datetime.fromisoformat('2026-12-01T'+value+'+00:00')
    decision = instant('12:10:00')
    snapshots = [
        dict(as_of=instant('12:00:00'), available_at=instant('12:01:00'), value=Decimal('0.20')),
        dict(as_of=instant('12:03:00'), available_at=instant('12:11:00'), value=Decimal('0.95')),
    ]
    event_only = max((s for s in snapshots if s['as_of'] <= decision), key=lambda s:s['as_of'])
    then_available = max((s for s in snapshots if s['as_of'] <= decision and s['available_at'] <= decision), key=lambda s:s['as_of'])
    assert event_only['value'] == Decimal('0.95') and then_available['value'] == Decimal('0.20')
    passed('05_historical_visibility', 'at 12:10, a 12:03 snapshot available only at 12:11 is excluded; then-visible value=0.20, event-only reconstruction=0.95')
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,help='Optional JSON evidence file')
    args=parser.parse_args()
    results=examples()
    if args.report:
        args.report.write_text(json.dumps(dict(case_count=len(results),cases=results,boundaries='Pure Python teaching models; no deployment, database, payment provider, HSM, consensus or throughput benchmark.'),ensure_ascii=False,indent=2)+'\n')
    print(f'PASS {len(results)} teaching calculations',flush=True)


if __name__ == '__main__':
    main()

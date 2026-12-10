#!/usr/bin/env python3
"""Check the articles' synthetic arithmetic and grouping, with no network IO."""

from datetime import datetime
from fractions import Fraction
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def main():
    sample = json.loads((ROOT / "metric_examples.json").read_text())
    assert sample["synthetic"] is True and sample["currency"] == "CNY"
    expected = {
        "A": (Fraction(9, 10), Fraction(4, 5), 2_400_000, 1_200_000),
        "B": (Fraction(19, 20), Fraction(3, 4), 2_250_000, 1_500_000),
    }
    for cohort in sample["cohorts"]:
        authorization_rate = Fraction(cohort["approved_authorization_attempts"],
                                      cohort["submitted_authorization_attempts"])
        conversion_rate = Fraction(cohort["paid_orders"], cohort["eligible_orders"])
        base = (cohort["paid_orders"] *
                sample["base_contribution_per_paid_order_minor"])
        contribution = (base - cohort["confirmed_risk_net_loss_minor"] -
                        cohort["separate_payment_cost_minor"])
        assert (authorization_rate, conversion_rate, base, contribution) == expected[cohort["name"]]
        print(f"PASS {cohort['name']}: authorization={float(authorization_rate):.0%}, "
              f"order_conversion={float(conversion_rate):.0%}, "
              f"contribution_CNY={contribution // 100}")

    fraud_orders = {f"order-{index}" for index in range(1, 41)}
    dispute_orders = {f"order-{index}" for index in range(21, 51)}
    assert (len(fraud_orders), len(dispute_orders),
            len(fraud_orders & dispute_orders), len(fraud_orders | dispute_orders)) == (40, 30, 20, 50)
    print("PASS overlapping labels: fraud=40, dispute=30, intersection=20, union=50")

    # A repeated delivery is different from a second actual payment on one order.
    notifications = [
        ("channel-demo", "connection-demo", "event-1", "payment-1", "order-1"),
        ("channel-demo", "connection-demo", "event-1", "payment-1", "order-1"),
        ("channel-demo", "connection-demo", "event-2", "payment-2", "order-1"),
        ("channel-demo", "connection-demo", "event-3", "payment-3", "order-2"),
    ]
    events = {event[:3]: event for event in notifications}
    payments = {(event[0], event[1], event[3]) for event in events.values()}
    paid_orders = {event[4] for event in events.values()}
    assert (len(notifications), len(events), len(payments), len(paid_orders)) == (4, 3, 3, 2)
    print("PASS counting grains: deliveries=4, events=3, real_payments=3, paid_orders=2")

    label = sample["label_example"]
    occurred = datetime.fromisoformat(label["dispute_occurred_at"])
    known = datetime.fromisoformat(label["dispute_known_at"])
    early = datetime.fromisoformat(label["early_cutoff"])
    later = datetime.fromisoformat(label["later_cutoff"])
    assert datetime.fromisoformat(label["paid_at"]) < early < occurred <= known < later
    assert not known <= early and known <= later
    print("PASS report cutoff: early=not_observed, later=dispute_observed")
    print("SCOPE synthetic examples only; no causal or production performance claim")


if __name__ == "__main__":
    main()

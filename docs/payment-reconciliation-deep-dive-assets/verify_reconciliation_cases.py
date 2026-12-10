#!/usr/bin/env python3
"""Deterministic teaching experiments plus real, local SQLite transactions.

No payment API calls, bank credentials, Kubernetes or production repair.
SQLite checks do not prove PostgreSQL locking or distributed exactly-once.
"""

import copy
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import argparse
import tempfile

ROOT = Path(__file__).resolve().parent
CASE = json.loads((ROOT / "case.json").read_text())


def rows_from_csv(name):
    with (ROOT / name).open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row["amount_minor"] = int(row["amount_minor"])
    return rows


def unique_index(rows, identity):
    result = {}
    for row in rows:
        key = tuple(row[col] for col in identity)
        if key in result:
            if result[key] == row:
                raise ValueError("duplicate source identity; input requires deduplication")
            raise ValueError("conflicting source identity; input quarantined")
        result[key] = row
    return result


def compare_payments(left, right):
    identity = ("source_namespace", "payment_id")
    a, b = unique_index(left, identity), unique_index(right, identity)
    results = []
    for key in sorted(a.keys() | b.keys()):
        if key not in a:
            results.append((key, ("right_only",)))
        elif key not in b:
            results.append((key, ("left_only",)))
        else:
            different = tuple(field for field in ("merchant_id", "currency", "amount_minor", "status")
                              if a[key][field] != b[key][field])
            results.append((key, different))
    return results


def validate_activity(rows):
    unique_index(rows, ("source_namespace", "source_record_id"))
    for row in rows:
        if row["amount_minor"] <= 0 or row["event_type"] not in ("payment", "refund", "fee"):
            raise ValueError("invalid normalized fact")


def aggregate_activity(rows):
    validate_activity(rows)
    values = {}
    for row in rows:
        key = (row["source_namespace"], row["payment_id"], row["currency"], row["payout_id"])
        group = values.setdefault(key, {"payment": 0, "refund": 0, "fee": 0})
        group[row["event_type"]] += row["amount_minor"]
    return {key: value["payment"] - value["refund"] - value["fee"]
            for key, value in values.items()}


def require_ready(required, states):
    if any(states.get(name) != "ready" for name in required):
        raise ValueError("source_incomplete: comparison must not report success")


def bank_matches(bank_credit, payout, fee=0, evidence_ref=None):
    if fee and not evidence_ref:
        return False
    return bank_credit + fee == payout


def fingerprint(value):
    body = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()


def register_run(connection, run_id, inputs):
    """Real SQLite unique constraint; one ID cannot silently change content."""
    digest = fingerprint(inputs)
    with connection:
        previous = connection.execute("SELECT fingerprint FROM runs WHERE id=?", (run_id,)).fetchone()
        if previous:
            if previous[0] != digest:
                raise ValueError("run input fingerprint conflict")
            return "resumed"
        connection.execute("INSERT INTO runs(id, fingerprint) VALUES (?,?)", (run_id, digest))
    return "created"


def repair_once(connection, command_id, payload):
    """A local command and its simulated funding effect share one transaction.

    Payload is assumed to have already passed business authorization. It is
    NOT an external refund/payout or a general-purpose ledger API.
    """
    digest = fingerprint(payload)
    business_ref = f"{payload['action']}:{payload['business_id']}"
    with connection:
        previous = connection.execute("SELECT fingerprint FROM commands WHERE id=?", (command_id,)).fetchone()
        if previous:
            if previous[0] != digest:
                raise ValueError("repair command content conflict")
            return "replayed"
        previous_business = connection.execute("SELECT fingerprint FROM commands WHERE business_ref=?", (business_ref,)).fetchone()
        if previous_business:
            if previous_business[0] != digest:
                raise ValueError("same business repair has conflicting content")
            return "replayed"
        connection.execute("INSERT INTO commands(id, business_ref, fingerprint) VALUES (?,?,?)",
                           (command_id, business_ref, digest))
        connection.execute("INSERT INTO effects(command_id, amount_minor) VALUES (?,?)",
                           (command_id, payload["amount_minor"]))
    return "applied"


def expect_rejected(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("unsafe input unexpectedly accepted")


def connect_database(path):
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def inspect_samples():
    """Explain modified samples without requiring the original expected totals."""
    rows = rows_from_csv("activity.csv")
    net = aggregate_activity(rows)
    result = {
        "amount_unit": "minor",
        "net_by_payment": [{"source_namespace": key[0], "payment_id": key[1],
                            "currency": key[2], "payout_id": key[3], "net_minor": value}
                           for key, value in sorted(net.items())],
        "payment_comparison": [{"identity": key, "different_fields": differences}
                               for key, differences in compare_payments(
                                   rows_from_csv("totals_local.csv"), rows_from_csv("totals_channel.csv"))],
        "note": "Inspection only. Original expected-value assertions are not run in this mode."
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


def main():
    local = rows_from_csv("totals_local.csv")
    channel = rows_from_csv("totals_channel.csv")
    assert len(local) == len(channel) == 2
    assert sum(r["amount_minor"] for r in local) == sum(r["amount_minor"] for r in channel) == 50000
    results = compare_payments(local, channel)
    assert len([diff for _key, diff in results if diff]) == 2
    # Net difference is zero, yet both individual discrepancies are material.
    absolute_error = sum(abs(a["amount_minor"] - b["amount_minor"]) for a, b in zip(local, channel))
    assert absolute_error == 20000
    print("PASS 1 totals/counts equal: 50000 minor, but two amount differences / absolute error 20000")
    wrong_currency = copy.deepcopy(channel)
    wrong_currency[0] = copy.deepcopy(local[0])
    wrong_currency[0]["currency"] = "USD"
    assert "currency" in compare_payments(local, wrong_currency)[0][1]

    rows = rows_from_csv("activity.csv")
    p1 = [r for r in rows if r["payment_id"] == "P1"]
    capture = next(r["amount_minor"] for r in p1 if r["event_type"] == "payment")
    refunds = [r["amount_minor"] for r in p1 if r["event_type"] == "refund"]
    fees = [r["amount_minor"] for r in p1 if r["event_type"] == "fee"]
    broken_join = sum(capture - refund - fee for refund in refunds for fee in fees)
    net = aggregate_activity(rows)
    assert broken_join == 35400
    assert sorted(net.values()) == [7700, 19400]
    assert sum(net.values()) == CASE["expected_payout_minor"] == 27100
    print("PASS 2 join multiplicity: naive P1=35400, correct P1=7700; P2=19400; total=27100")

    required = CASE["scope"]["required_sources"]
    states = {name: "ready" for name in required}
    require_ready(required, states)
    states["provider-activity"] = "collecting"
    expect_rejected(lambda: require_ready(required, states))
    expect_rejected(lambda: validate_activity(rows + [rows[0]]))
    conflict = copy.deepcopy(rows[0])
    conflict["amount_minor"] += 1
    expect_rejected(lambda: validate_activity(rows + [conflict]))
    print("PASS 3 incomplete sources, duplicate identities and conflicting evidence block normal comparison")

    assert CASE["bank_fee_treatment"] == "withheld_before_credit"
    assert not bank_matches(CASE["bank_credit_minor"], CASE["expected_payout_minor"])
    assert not bank_matches(CASE["bank_credit_minor"], CASE["expected_payout_minor"], CASE["bank_fee_minor"])
    assert bank_matches(CASE["bank_credit_minor"], CASE["expected_payout_minor"],
                        CASE["bank_fee_minor"], CASE["bank_fee_evidence_ref"])
    ending = (CASE["source_opening_balance_minor"] + CASE["gross_minor"]
              - CASE["refund_minor"] - CASE["channel_fee_minor"] - CASE["expected_payout_minor"])
    assert ending == CASE["source_closing_balance_minor"] == 5000
    print("PASS 4 bank 26900 + evidenced fee 200 = payout 27100; source balance remains 5000")

    # Files are pinned to bytes; configuration and scope form part of the Run.
    inputs = {"scope": CASE["scope"], "rule_version": "demo-v1",
              "files": {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                        for name in ("totals_local.csv", "totals_channel.csv", "activity.csv", "case.json")}}
    with tempfile.TemporaryDirectory(prefix="payment-reconciliation-demo-") as temporary:
        database = Path(temporary)/"teaching.sqlite"
        connection = connect_database(database)
        connection.executescript("""
          CREATE TABLE runs(id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL);
          CREATE TABLE commands(id TEXT PRIMARY KEY, business_ref TEXT NOT NULL UNIQUE, fingerprint TEXT NOT NULL);
          CREATE TABLE effects(command_id TEXT PRIMARY KEY REFERENCES commands(id), amount_minor INTEGER NOT NULL);
        """)
        assert register_run(connection, "run-demo-1", inputs) == "created"
        connection.close()
        connection = connect_database(database)
        assert register_run(connection, "run-demo-1", inputs) == "resumed"
        changed = copy.deepcopy(inputs)
        changed["rule_version"] = "demo-v2"
        expect_rejected(lambda: register_run(connection, "run-demo-1", changed))
        print("PASS 5 persisted Run resumes after reconnect; changed input/rule under same ID rejected")

        command = {"business_id": "refund-R1", "action": "restore_posting", "amount_minor": 1000, "currency": "CNY"}
        assert repair_once(connection, "restore-posting:refund-R1", command) == "applied"
        # Simulate caller losing the response after COMMIT, then reconnecting.
        connection.close()
        connection = connect_database(database)
        assert repair_once(connection, "restore-posting:refund-R1", command) == "replayed"
        assert repair_once(connection, "accidentally-new-command-id", command) == "replayed"
        assert connection.execute("SELECT count(*), sum(amount_minor) FROM effects").fetchone() == (1, 1000)
        changed_command = dict(command, amount_minor=2000)
        expect_rejected(lambda: repair_once(connection, "restore-posting:refund-R1", changed_command))
        connection.close()
        print("PASS 6 result lost after local commit: retry restores one effect; changed command rejected")
    print("All six teaching experiments passed. No external funds or distributed concurrency tested.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inspect", action="store_true", help="print results for modified CSV samples")
    arguments = parser.parse_args()
    if arguments.inspect:
        inspect_samples()
    else:
        main()

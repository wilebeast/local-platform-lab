"""S0 fixture runner for one asset and one custody account per comparison."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import re

ORDER = "withdrawal"
LEDGER = "ledger"
PROVIDER = "custody"
SCALE = {"USDX": 6}


class ContractError(ValueError):
    pass


def utc(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value
    ):
        raise ContractError("expected RFC3339 UTC timestamp with Z")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise ContractError(f"invalid UTC timestamp: {value}") from error


def amount_minor(value, asset):
    if asset not in SCALE:
        raise ContractError(f"unknown asset: {asset}")
    if not isinstance(value, str) or not re.fullmatch(
        r"-?(?:0|[1-9][0-9]{0,18})(?:\.[0-9]+)?", value
    ):
        raise ContractError("amount must be a decimal string")
    integer, _, fractional = value.lstrip("-").partition(".")
    scale = SCALE[asset]
    if len(fractional) > scale:
        raise ContractError(f"too many fractional digits for {asset}")
    units = int(integer) * (10**scale) + int(fractional.ljust(scale, "0"))
    units = -units if value.startswith("-") else units
    if not -(2**63) <= units < 2**63:
        raise ContractError("amount does not fit signed int64 minor units")
    return units


def identity(event):
    return event["kind"], event["source_scope"], event["entity_id"]


def canonical(event):
    # Delivery timestamps/attempts are outside the immutable source envelope.
    return json.dumps(
        {name: event[name] for name in (
            "kind", "source_scope", "entity_id", "event_id", "revision",
            "occurred_at", "observed_at", "data",
        )},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )


def visible_rows(events, known_at):
    """Return one visible revision per kind + source scope + entity ID."""
    versions, event_ids, latest = {}, {}, {}
    duplicates = 0
    for event in events:
        observed, occurred = utc(event["observed_at"]), utc(event["occurred_at"])
        if observed < occurred:
            raise ContractError("record cannot be observed before it occurred")
        if observed > known_at:
            continue
        entity_key = identity(event)
        if not all(isinstance(part, str) and part for part in entity_key):
            raise ContractError("source and entity identity must be nonempty strings")
        if entity_key[0] not in (ORDER, LEDGER, PROVIDER):
            raise ContractError(f"unsupported kind: {entity_key[0]}")
        if type(event["revision"]) is not int or event["revision"] < 1:
            raise ContractError("revision must be positive")
        if not isinstance(event["event_id"], str) or not event["event_id"]:
            raise ContractError("event_id is required")
        event_id = (event["kind"], event["source_scope"], event["event_id"])
        version_key = entity_key + (event["revision"],)
        content = canonical(event)
        if any(
            key in store and store[key] != content
            for key, store in ((event_id, event_ids), (version_key, versions))
        ):
            raise ContractError(f"content conflict for {version_key}")
        if version_key in versions:
            duplicates += 1
            continue
        event_ids[event_id] = content
        versions[version_key] = content
        current = latest.get(entity_key)
        if current is None or event["revision"] > current["revision"]:
            latest[entity_key] = event
    return latest, duplicates


def control_totals(rows):
    totals = Counter()
    for row in rows:
        data = row["data"]
        units = amount_minor(data["paid_amount"], data["asset"])
        if units <= 0:
            raise ContractError("completed external payments require a positive amount")
        totals[data["asset"]] += units
    return dict(totals)


def coverage(control, rows, start, end, known_at, scope):
    reasons = []
    if known_at < end:
        reasons.append("PERIOD_OPEN")
    if control is None or utc(control["observed_at"]) > known_at:
        return ["MANIFEST_UNAVAILABLE", *reasons]
    if (control["scope"], utc(control["start"]), utc(control["end"])) != (
        scope, start, end
    ):
        reasons.append("MANIFEST_RANGE_MISMATCH")
    if control["terminal_page_seen"] is not True:
        reasons.append("SOURCE_INCOMPLETE")
    expected_ids = control["expected_provider_tx_keys"]
    if set(expected_ids) != set(rows) or len(expected_ids) != len(rows):
        reasons.append("IDENTITY_CHECK_FAILED")
    if control["row_count"] != len(rows):
        reasons.append("COUNT_CHECK_FAILED")
    if control["asset_totals_minor"] != control_totals(rows.values()):
        reasons.append("AMOUNT_CHECK_FAILED")
    return reasons


def gather_movements(rows, ledger_scope, end):
    grouped = defaultdict(list)
    for (kind, scope, _), row in rows.items():
        if kind != LEDGER or scope != ledger_scope:
            continue
        data = row["data"]
        if data["status"] == "booked" and utc(row["occurred_at"]) < end:
            grouped[(data["account_id"], data["request_id"])].append(row)
    return grouped


def reconcile_ledger(data, movements):
    # Principal and customer fees are separate in this synthetic ledger.
    # In-flight bucket changes are different accounting roles.
    debits, refunds, components = {}, {}, Counter()
    for row in movements:
        value = row["data"]
        if value["asset"] != data["asset"]:
            return "ASSET_MISMATCH"
        units = amount_minor(value["signed_delta"], value["asset"])
        if value["role"] in ("principal_debit", "customer_fee_debit"):
            if units >= 0:
                return "INVALID_DEBIT_SIGN"
            debits[row["entity_id"]] = units
            components[value["role"]] -= units
        if value["role"] == "refund":
            if units <= 0:
                return "INVALID_REFUND_SIGN"
            refunds[row["entity_id"]] = value.get("reversal_of"), units
    if data["status"] == "failed":
        reversed_amount = Counter()
        for debit_id, units in refunds.values():
            if debit_id not in debits:
                return "UNLINKED_REFUND"
            reversed_amount[debit_id] += units
        if not debits:
            return "NO_BOOKED_DEBIT"
        return (
            "REFUND_BALANCED"
            if all(reversed_amount[key] == -units for key, units in debits.items())
            else "REFUND_MISMATCH"
        )
    if not debits:
        return "AWAITING_LEDGER"
    if refunds:
        return "UNEXPECTED_REFUND"
    expected = amount_minor(data["expected_debit"], data["asset"])
    principal = amount_minor(data["payout_amount"], data["asset"])
    if not 0 < principal <= expected:
        raise ContractError("payout and expected debit violate the same-asset model")
    if sum(components.values()) != expected:
        return "AMOUNT_MISMATCH"
    if components["principal_debit"] != principal or components["customer_fee_debit"] != expected - principal:
        return "COMPONENT_MISMATCH"
    return "MATCHED"


def audit(fixture, cutoff=None):
    start, end = (utc(fixture["period"][name]) for name in ("start", "end"))
    known_at = utc(cutoff or fixture["knowledge_as_of"])
    if start >= end:
        raise ContractError("period start must precede end")
    business_scope, ledger_scope, provider_scope = (
        fixture["scope"][kind] for kind in (ORDER, LEDGER, PROVIDER)
    )
    latest, duplicates = visible_rows(fixture["events"], known_at)
    external = {
        key: row
        for (kind, scope, key), row in latest.items()
        if kind == PROVIDER and scope == provider_scope
        and row["data"]["status"] == "completed"
        and row["data"]["direction"] == "outflow"
        and start <= utc(row["occurred_at"]) < end
    }
    reasons = coverage(
        fixture.get("external_control"), external, start, end, known_at, provider_scope
    )
    movements = gather_movements(latest, ledger_scope, end)
    orders = []
    for (kind, scope, _), row in latest.items():
        if kind != ORDER or scope != business_scope or not start <= utc(row["occurred_at"]) < end:
            continue
        data = row["data"]
        if data["provider_scope"] != provider_scope:
            continue
        orders.append(row)
    relevant = [row for row in orders if row["data"]["status"] in (
        "provider_confirmed", "internal_finalized", "failed",
    )]
    claim_count = Counter(
        row["data"]["provider_tx_key"]
        for row in relevant
        if row["data"]["status"] != "failed" and row["data"]["provider_tx_key"]
    )
    matches, statuses = {}, []
    posted = Counter()
    for order in sorted(relevant, key=lambda row: row["entity_id"]):
        data = order["data"]
        key = data["provider_tx_key"]
        channel_state = "NOT_APPLICABLE"
        if data["status"] != "failed":
            if claim_count[key] > 1:
                channel_state = "AMBIGUOUS"
            elif key not in external:
                channel_state = "UNVERIFIED_MISSING" if reasons else "RIGHT_MISSING"
            else:
                transfer = external[key]["data"]
                channel_state = "MATCHED"
                if transfer["request_id"] != data["request_id"]:
                    channel_state = "REFERENCE_MISMATCH"
                elif transfer["asset"] != data["asset"]:
                    channel_state = "ASSET_MISMATCH"
                elif amount_minor(transfer["paid_amount"], transfer["asset"]) != amount_minor(
                    data["payout_amount"], data["asset"]
                ):
                    channel_state = "AMOUNT_MISMATCH"
            if key in external:
                matches[key] = channel_state
            posted[data["asset"]] += amount_minor(data["payout_amount"], data["asset"])
        ledger = reconcile_ledger(
            data, movements[(data["account_id"], data["request_id"])]
        )
        statuses.append({
            "withdrawal_id": order["entity_id"],
            "business_status": data["status"],
            "channel": channel_state,
            "ledger": ledger,
        })
    provider_only = sorted(set(external) - set(matches))
    if any(units >= 2**63 for units in posted.values()):
        raise ContractError("paid aggregate exceeds signed int64 minor units")
    preliminary_pass = all(
        (row["channel"], row["ledger"]) in (
            ("MATCHED", "MATCHED"),
            ("NOT_APPLICABLE", "REFUND_BALANCED"),
            ("NOT_APPLICABLE", "NO_BOOKED_DEBIT"),
        )
        and (row["business_status"] == "failed" or row["business_status"] == "internal_finalized")
        for row in statuses
    ) and not provider_only
    return {
        "provider_input_coverage": "INCOMPLETE" if reasons else "VERIFIED",
        "coverage_reasons": reasons,
        "known_rows_match": preliminary_pass,
        "source_replays_removed": duplicates,
        "paid_order_amount_minor_by_asset": dict(posted),
        "orders": statuses,
        "provider_only_tx_keys": provider_only,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", nargs="?", type=Path, default=Path(__file__).with_name("fixture.json"))
    parser.add_argument("--known-at", help="RFC3339 UTC instant for historical visibility")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(json.loads(args.fixture.read_text()), args.known_at), indent=2))
    except (ContractError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()

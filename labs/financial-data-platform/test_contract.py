from copy import deepcopy
import json
from pathlib import Path
import unittest

from contract import ContractError, amount_minor, audit


class WithdrawalContractTest(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads(Path(__file__).with_name("fixture.json").read_text())

    def row(self, event_id, source=None):
        return next(
            row for row in self.fixture["events"]
            if row["event_id"] == event_id and (source is None or row["source_scope"] == source)
        )

    def order(self, result, withdrawal_id):
        return next(row for row in result["orders"] if row["withdrawal_id"] == withdrawal_id)

    def test_replay_out_of_order_and_provider_scope(self):
        result = audit(self.fixture)
        self.assertEqual(result["source_replays_removed"], 1)
        self.assertEqual(result["provider_input_coverage"], "VERIFIED")
        self.assertEqual(result["paid_order_amount_minor_by_asset"], {"USDX": 100_000_001})
        self.assertTrue(result["known_rows_match"])
        self.assertEqual(self.order(result, "W1"), {
            "withdrawal_id": "W1", "business_status": "internal_finalized",
            "channel": "MATCHED", "ledger": "MATCHED",
        })
        self.fixture["events"].reverse()
        self.assertEqual(audit(self.fixture), result)

    def test_exact_amount_and_invalid_wire_values(self):
        self.assertEqual(amount_minor("0.000001", "USDX"), 1)
        self.assertEqual(amount_minor("100.000001", "USDX"), 100_000_001)
        self.assertEqual(amount_minor("9223372036854.775807", "USDX"), 2**63 - 1)
        self.assertEqual(amount_minor("-9223372036854.775808", "USDX"), -(2**63))
        for value in (0.1, "0.0000001", "1e-6", "9223372036854.775808"):
            with self.subTest(value=value), self.assertRaises(ContractError):
                amount_minor(value, "USDX")
        with self.assertRaisesRegex(ContractError, "expected RFC3339 UTC"):
            audit(self.fixture, "2026-01-12T12:01:30")

    def test_unknown_ledger_does_not_roll_back_confirmed_order(self):
        result = audit(self.fixture, "2026-01-12T12:01:30Z")
        self.assertEqual(self.order(result, "W1")["channel"], "MATCHED")
        self.assertEqual(self.order(result, "W1")["ledger"], "AWAITING_LEDGER")
        self.assertEqual(result["provider_input_coverage"], "INCOMPLETE")
        self.assertFalse(result["known_rows_match"])

    def test_failed_with_booked_debit_is_not_a_paid_order(self):
        pending = audit(self.fixture, "2026-01-12T12:04:30Z")
        self.assertEqual(self.order(pending, "W2")["ledger"], "REFUND_MISMATCH")
        final = audit(self.fixture)
        self.assertEqual(self.order(final, "W2")["ledger"], "REFUND_BALANCED")
        self.assertEqual(final["paid_order_amount_minor_by_asset"], {"USDX": 100_000_001})
        self.row("J2-principal-refund-v1")["data"]["reversal_of"] = "J2-fee"
        self.assertEqual(self.order(audit(self.fixture), "W2")["ledger"], "REFUND_MISMATCH")

    def test_correct_ledger_total_does_not_hide_wrong_principal_and_fee(self):
        self.row("J1-principal-v1")["data"]["signed_delta"] = "-99.000001"
        self.row("J1-fee-v1")["data"]["signed_delta"] = "-3.00"
        result = audit(self.fixture)
        self.assertEqual(self.order(result, "W1")["ledger"], "COMPONENT_MISMATCH")

    def test_content_conflict_same_revision_or_reused_event_id(self):
        conflict = deepcopy(self.row("W1-v2"))
        conflict["event_id"] = "different-event-id"
        conflict["data"]["expected_debit"] = "999.00"
        self.fixture["events"].append(conflict)
        with self.assertRaisesRegex(ContractError, "content conflict"):
            audit(self.fixture)
        conflict["revision"] = 3
        conflict["event_id"] = "W1-v2"
        with self.assertRaisesRegex(ContractError, "content conflict"):
            audit(self.fixture)

    def test_source_coverage_catches_both_sides_missing(self):
        self.fixture["events"] = [
            row for row in self.fixture["events"]
            if row["entity_id"] != "W1"
            and not (row["entity_id"] == "tx-001" and row["source_scope"] == "custody-a")
        ]
        result = audit(self.fixture)
        self.assertTrue(result["known_rows_match"])
        self.assertEqual(result["provider_input_coverage"], "INCOMPLETE")
        self.assertIn("IDENTITY_CHECK_FAILED", result["coverage_reasons"])

    def test_equal_totals_cannot_hide_wrong_reference(self):
        self.row("tx-001-v1", "custody-a")["data"]["request_id"] = "UNRELATED"
        result = audit(self.fixture)
        self.assertEqual(result["provider_input_coverage"], "VERIFIED")
        self.assertEqual(self.order(result, "W1")["channel"], "REFERENCE_MISMATCH")
        refreshed = self.row("tx-001-v1", "custody-a")
        refreshed["entity_id"] = "another-tx"
        result = audit(self.fixture)
        self.assertEqual(result["coverage_reasons"], ["IDENTITY_CHECK_FAILED"])

    def test_unsealed_pagination_is_not_right_missing(self):
        self.fixture["events"].remove(self.row("tx-001-v1", "custody-a"))
        self.fixture["external_control"]["terminal_page_seen"] = False
        result = audit(self.fixture)
        self.assertIn("SOURCE_INCOMPLETE", result["coverage_reasons"])
        self.assertEqual(self.order(result, "W1")["channel"], "UNVERIFIED_MISSING")

    def test_custody_period_is_left_closed_right_open(self):
        order_end = deepcopy(self.row("tx-001-v1", "custody-a"))
        order_end.update(
            entity_id="tx-at-end", event_id="tx-at-end-v1",
            occurred_at="2026-01-13T00:00:00Z", observed_at="2026-01-13T00:00:01Z",
        )
        self.fixture["events"].append(order_end)
        result = audit(self.fixture)
        self.assertEqual(result["provider_input_coverage"], "VERIFIED")
        self.assertEqual(result["provider_only_tx_keys"], [])
        order_end.update(
            occurred_at="2026-01-12T00:00:00Z", observed_at="2026-01-12T00:00:01Z",
        )
        result = audit(self.fixture)
        self.assertEqual(result["provider_only_tx_keys"], ["tx-at-end"])

    def test_provider_extra_payment_stays_a_distinct_fact(self):
        extra = deepcopy(self.row("tx-001-v1", "custody-a"))
        extra.update(entity_id="tx-extra", event_id="tx-extra-v1")
        self.fixture["events"].append(extra)
        self.fixture["external_control"]["expected_provider_tx_keys"].append("tx-extra")
        self.fixture["external_control"]["row_count"] = 2
        self.fixture["external_control"]["asset_totals_minor"]["USDX"] *= 2
        result = audit(self.fixture)
        self.assertEqual(result["provider_input_coverage"], "VERIFIED")
        self.assertEqual(result["provider_only_tx_keys"], ["tx-extra"])
        self.assertFalse(result["known_rows_match"])


if __name__ == "__main__":
    unittest.main()

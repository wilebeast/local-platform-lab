package reconciliation

import (
	"context"
	"errors"
	"reflect"
	"testing"
)

func fact(key string, amount int64) PaymentFact {
	return PaymentFact{key, "row-" + key, amount, "CNY", "succeeded", "merchant-1", "evidence/" + key}
}

func spec() RunSpec {
	scope := Scope{"provider-account-1", "collect", 1796313600, 1796400000, "Asia/Shanghai"}
	return RunSpec{
		RunID: "run-demo-1", Mode: "live", PartitionCount: 16,
		Contract: Contract{"collect_vs_payment", 1, "CNY", "local.payments", "provider.collections", PartitionAlgorithm},
		Left:     Snapshot{"snapshot-local", "local.payments", "parser-v1", scope, true, 1, []PaymentFact{fact("P1", 10000)}},
		Right:    Snapshot{"snapshot-provider", "provider.collections", "parser-v1", scope, true, 1, []PaymentFact{fact("P1", 10000)}},
	}
}

func TestCompleteAssociationAndConservation(t *testing.T) {
	s := spec()
	s.Left.Facts = []PaymentFact{fact("P1", 10000), fact("P2", 20000), fact("LEFT-ONLY", 3000)}
	s.Right.Facts = []PaymentFact{fact("P1", 10000), fact("P2", 21000), fact("RIGHT-ONLY", 4000)}
	s.Left.DeclaredCount, s.Right.DeclaredCount = 3, 3
	result, err := Reconcile(context.Background(), s, "")
	if err != nil {
		t.Fatal(err)
	}
	want := Counts{Left: 3, Right: 3, Both: 2, Matched: 1, Mismatch: 1, MissingLeft: 1, MissingRight: 1}
	if result.Counts != want || len(result.Observations) != 4 {
		t.Fatalf("unexpected result: %+v", result)
	}
	for _, observation := range result.Observations {
		if observation.Outcome == "missing_left" && observation.Left.Present {
			t.Fatal("missing is not a zero amount fact")
		}
		if observation.Outcome == "missing_right" && observation.Right.Present {
			t.Fatal("missing evidence marked present")
		}
	}
}

func TestEqualTotalsDoNotHideWrongIndividualAmounts(t *testing.T) {
	s := spec()
	s.Left.Facts = []PaymentFact{fact("P-A", 20000), fact("P-B", 30000)}
	s.Right.Facts = []PaymentFact{fact("P-A", 30000), fact("P-B", 20000)}
	s.Left.DeclaredCount, s.Right.DeclaredCount = 2, 2
	result, err := Reconcile(context.Background(), s, "")
	if err != nil {
		t.Fatal(err)
	}
	if result.Counts.Mismatch != 2 || result.Counts.Matched != 0 {
		t.Fatalf("totals hid differences: %+v", result.Counts)
	}
}

func TestComparedFieldsAreNotPartOfAssociationKey(t *testing.T) {
	cases := []struct {
		name, reason string
		change       func(*RunSpec)
	}{
		{"currency", "currency_mismatch", func(s *RunSpec) { s.Right.Facts[0].Currency = "USD" }},
		{"both wrong currency", "unexpected_currency", func(s *RunSpec) { s.Left.Facts[0].Currency = "USD"; s.Right.Facts[0].Currency = "USD" }},
		{"state", "state_mismatch", func(s *RunSpec) { s.Left.Facts[0].State = "pending" }},
		{"merchant", "merchant_mismatch", func(s *RunSpec) { s.Right.Facts[0].MerchantID = "merchant-2" }},
	}
	for _, item := range cases {
		t.Run(item.name, func(t *testing.T) {
			s := spec()
			item.change(&s)
			result, err := Reconcile(context.Background(), s, "")
			if err != nil {
				t.Fatal(err)
			}
			if result.Counts.Both != 1 || result.Counts.Mismatch != 1 {
				t.Fatalf("field was used as join key: %+v", result)
			}
			found := false
			for _, reason := range result.Observations[0].Reasons {
				if reason == item.reason {
					found = true
				}
			}
			if !found {
				t.Fatalf("missing reason %s", item.reason)
			}
		})
	}
}

func TestSnapshotAndContractGatesRejectUnsafeInputs(t *testing.T) {
	cases := []struct {
		name   string
		change func(*RunSpec)
	}{
		{"not ready", func(s *RunSpec) { s.Left.Ready = false }},
		{"wrong count", func(s *RunSpec) { s.Right.DeclaredCount++ }},
		{"duplicate key", func(s *RunSpec) { s.Left.Facts = append(s.Left.Facts, s.Left.Facts[0]); s.Left.DeclaredCount++ }},
		{"duplicate row", func(s *RunSpec) {
			f := fact("P2", 10000)
			f.SourceRowID = s.Left.Facts[0].SourceRowID
			s.Left.Facts = append(s.Left.Facts, f)
			s.Left.DeclaredCount++
		}},
		{"scope mismatch", func(s *RunSpec) { s.Right.Scope.AccountID = "other-account" }},
		{"source role mismatch", func(s *RunSpec) { s.Right.SourceKey = "local.payments" }},
		{"self comparison", func(s *RunSpec) { s.Right.ID = s.Left.ID }},
		{"raw provider state", func(s *RunSpec) { s.Right.Facts[0].State = "SUCCESS" }},
		{"negative amount", func(s *RunSpec) { s.Right.Facts[0].AmountMinor = -10000 }},
		{"unknown mode", func(s *RunSpec) { s.Mode = "force-repair" }},
		{"wrong algorithm", func(s *RunSpec) { s.Contract.PartitionAlgorithm = "random" }},
		{"zero partitions", func(s *RunSpec) { s.PartitionCount = 0 }},
	}
	for _, item := range cases {
		t.Run(item.name, func(t *testing.T) {
			s := spec()
			item.change(&s)
			if _, err := Reconcile(context.Background(), s, ""); err == nil {
				t.Fatal("unsafe input accepted")
			}
		})
	}
}

func TestFingerprintPinsModeRulesAndActualEvidence(t *testing.T) {
	original := spec()
	pinned, err := InputFingerprint(original)
	if err != nil {
		t.Fatal(err)
	}
	cases := []struct {
		name   string
		change func(*RunSpec)
	}{
		{"amount drift", func(s *RunSpec) { s.Left.Facts[0].AmountMinor++ }},
		{"rule drift", func(s *RunSpec) { s.Contract.Version++ }},
		{"parser drift", func(s *RunSpec) { s.Right.ParserVersion = "parser-v2" }},
		{"mode drift", func(s *RunSpec) { s.Mode = "replay" }},
		{"partition drift", func(s *RunSpec) { s.PartitionCount++ }},
	}
	for _, item := range cases {
		t.Run(item.name, func(t *testing.T) {
			s := spec()
			item.change(&s)
			if _, err := Reconcile(context.Background(), s, pinned); !errors.Is(err, ErrInputDrift) {
				t.Fatalf("want conflict, got %v", err)
			}
		})
	}
	for i := 0; i < 2; i++ {
		if _, err := Reconcile(context.Background(), original, pinned); err != nil {
			t.Fatal(err)
		}
	}
}

func TestFactOrderDoesNotChangeFingerprintOrResult(t *testing.T) {
	s := spec()
	s.Left.Facts = []PaymentFact{fact("P1", 10000), fact("P2", 20000)}
	s.Right.Facts = []PaymentFact{fact("P1", 10000), fact("P2", 20000)}
	s.Left.DeclaredCount, s.Right.DeclaredCount = 2, 2
	first, err := Reconcile(context.Background(), s, "")
	if err != nil {
		t.Fatal(err)
	}
	s.Left.Facts[0], s.Left.Facts[1] = s.Left.Facts[1], s.Left.Facts[0]
	second, err := Reconcile(context.Background(), s, first.Fingerprint)
	if err != nil || !reflect.DeepEqual(first, second) {
		t.Fatalf("row order changed result: %v", err)
	}
}

func TestStablePartitionVector(t *testing.T) {
	// SHA-256("abc") starts ba7816bf8f01cfea; the last nibble gives mod 16 = 10.
	p, err := Partition("abc", 16)
	if err != nil || p != 10 {
		t.Fatalf("cross-language vector mismatch: %d %v", p, err)
	}
	if _, err := Partition("abc", 0); err == nil {
		t.Fatal("zero count accepted")
	}
}

func TestCancellationAndReadOnlyReplayKernel(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err := Reconcile(ctx, spec(), ""); !errors.Is(err, context.Canceled) {
		t.Fatalf("cancel ignored: %v", err)
	}
	live, err := Reconcile(context.Background(), spec(), "")
	if err != nil {
		t.Fatal(err)
	}
	s := spec()
	s.Mode = "replay"
	replay, err := Reconcile(context.Background(), s, "")
	if err != nil {
		t.Fatal(err)
	}
	if live.Counts != replay.Counts || !reflect.DeepEqual(live.Observations, replay.Observations) {
		t.Fatal("mode changed comparison meaning")
	}
	if live.Fingerprint == replay.Fingerprint {
		t.Fatal("mode missing from fingerprint")
	}
	// The kernel has no DB, outbound client or repair interface. Authorization
	// of replay workers is a separate service/DB integration acceptance gate.
}

// Package reconciliation is a bounded teaching kernel, not a deployed service.
// Database leasing, source authentication and business repair are out of scope.
package reconciliation

import (
	"context"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"sort"
)

const PartitionAlgorithm = "sha256_first8_big_endian_v1"

var ErrInputDrift = errors.New("run input fingerprint conflict")

type Scope struct {
	AccountID string
	Stage     string
	StartUnix int64
	EndUnix   int64
	Timezone  string
}

type PaymentFact struct {
	MatchKey    string
	SourceRowID string
	AmountMinor int64
	Currency    string
	State       string
	MerchantID  string
	EvidenceRef string
}

type Snapshot struct {
	ID            string
	SourceKey     string
	ParserVersion string
	Scope         Scope
	Ready         bool
	DeclaredCount int
	Facts         []PaymentFact
}

// This kernel implements one audited preset: compare all four payment fields.
// It is not an interpreter for arbitrary compare_fields or provider statuses.
type Contract struct {
	Key                string
	Version            int64
	Currency           string
	LeftSourceKey      string
	RightSourceKey     string
	PartitionAlgorithm string
}

type RunSpec struct {
	RunID          string
	Contract       Contract
	Left           Snapshot
	Right          Snapshot
	Mode           string
	PartitionCount int
}

type Evidence struct {
	Present     bool
	SnapshotID  string
	SourceRowID string
	Reference   string
}

type Observation struct {
	MatchKey    string
	Partition   int
	Outcome     string
	Reasons     []string
	Left, Right Evidence
}

type Counts struct {
	Left, Right, Both, Matched, Mismatch, MissingLeft, MissingRight int
}

type Result struct {
	Fingerprint  string
	Counts       Counts
	Observations []Observation
}

func validateSnapshot(snapshot Snapshot) error {
	if !snapshot.Ready {
		return fmt.Errorf("snapshot %q not ready", snapshot.ID)
	}
	if snapshot.ID == "" || snapshot.SourceKey == "" || snapshot.ParserVersion == "" {
		return errors.New("snapshot identity and parser version required")
	}
	if snapshot.DeclaredCount != len(snapshot.Facts) {
		return errors.New("snapshot record count mismatch")
	}
	if snapshot.Scope.AccountID == "" || snapshot.Scope.Stage == "" || snapshot.Scope.Timezone == "" ||
		snapshot.Scope.StartUnix >= snapshot.Scope.EndUnix {
		return errors.New("invalid snapshot scope")
	}
	keys, rows := map[string]bool{}, map[string]bool{}
	for _, fact := range snapshot.Facts {
		if fact.MatchKey == "" || fact.SourceRowID == "" || fact.MerchantID == "" ||
			fact.EvidenceRef == "" || len(fact.Currency) != 3 || fact.AmountMinor <= 0 {
			return errors.New("invalid normalized payment fact")
		}
		switch fact.State {
		case "pending", "succeeded", "failed_final":
		default:
			return errors.New("provider state not mapped to contract vocabulary")
		}
		if keys[fact.MatchKey] || rows[fact.SourceRowID] {
			return errors.New("duplicate normalized identity")
		}
		keys[fact.MatchKey], rows[fact.SourceRowID] = true, true
	}
	return nil
}

func validateRun(spec RunSpec) error {
	if spec.RunID == "" || spec.Contract.Key == "" || spec.Contract.Version <= 0 ||
		len(spec.Contract.Currency) != 3 || spec.Contract.PartitionAlgorithm != PartitionAlgorithm {
		return errors.New("invalid run or contract")
	}
	if spec.Mode != "live" && spec.Mode != "replay" {
		return errors.New("mode must be live or replay")
	}
	if spec.PartitionCount < 1 || spec.PartitionCount > 1024 {
		return errors.New("partition count outside teaching bounds")
	}
	if err := validateSnapshot(spec.Left); err != nil {
		return err
	}
	if err := validateSnapshot(spec.Right); err != nil {
		return err
	}
	if spec.Left.ID == spec.Right.ID || spec.Left.Scope != spec.Right.Scope {
		return errors.New("snapshots must differ and have the same business scope")
	}
	if spec.Contract.LeftSourceKey == "" || spec.Contract.RightSourceKey == "" ||
		spec.Contract.LeftSourceKey == spec.Contract.RightSourceKey ||
		spec.Left.SourceKey != spec.Contract.LeftSourceKey || spec.Right.SourceKey != spec.Contract.RightSourceKey {
		return errors.New("snapshot source role mismatch")
	}
	return nil
}

func canonicalSnapshot(snapshot Snapshot) Snapshot {
	copyOfSnapshot := snapshot
	copyOfSnapshot.Facts = append([]PaymentFact(nil), snapshot.Facts...)
	sort.Slice(copyOfSnapshot.Facts, func(i, j int) bool {
		return copyOfSnapshot.Facts[i].MatchKey < copyOfSnapshot.Facts[j].MatchKey
	})
	return copyOfSnapshot
}

// InputFingerprint includes mode, contract and all evidence content. RunID is
// excluded because it names the execution, not the execution's input.
func InputFingerprint(spec RunSpec) (string, error) {
	if err := validateRun(spec); err != nil {
		return "", err
	}
	canonical := struct {
		Contract       Contract
		Left, Right    Snapshot
		Mode           string
		PartitionCount int
	}{spec.Contract, canonicalSnapshot(spec.Left), canonicalSnapshot(spec.Right), spec.Mode, spec.PartitionCount}
	body, err := json.Marshal(canonical)
	if err != nil {
		return "", err
	}
	digest := sha256.Sum256(body)
	return hex.EncodeToString(digest[:]), nil
}

func Partition(matchKey string, count int) (int, error) {
	if matchKey == "" || count <= 0 {
		return 0, errors.New("invalid partition input")
	}
	digest := sha256.Sum256([]byte(matchKey))
	return int(binary.BigEndian.Uint64(digest[:8]) % uint64(count)), nil
}

func evidence(snapshot Snapshot, fact PaymentFact, exists bool) Evidence {
	if !exists {
		return Evidence{Present: false}
	}
	return Evidence{true, snapshot.ID, fact.SourceRowID, fact.EvidenceRef}
}

func Reconcile(ctx context.Context, spec RunSpec, pinnedFingerprint string) (Result, error) {
	if err := ctx.Err(); err != nil {
		return Result{}, err
	}
	fingerprint, err := InputFingerprint(spec)
	if err != nil {
		return Result{}, err
	}
	if pinnedFingerprint != "" && pinnedFingerprint != fingerprint {
		return Result{}, ErrInputDrift
	}
	left, right, union := map[string]PaymentFact{}, map[string]PaymentFact{}, map[string]bool{}
	for _, fact := range spec.Left.Facts {
		left[fact.MatchKey], union[fact.MatchKey] = fact, true
	}
	for _, fact := range spec.Right.Facts {
		right[fact.MatchKey], union[fact.MatchKey] = fact, true
	}
	keys := make([]string, 0, len(union))
	for key := range union {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	result := Result{Fingerprint: fingerprint, Counts: Counts{Left: len(left), Right: len(right)}}
	for _, key := range keys {
		if err := ctx.Err(); err != nil {
			return Result{}, err
		}
		l, hasLeft := left[key]
		r, hasRight := right[key]
		partition, _ := Partition(key, spec.PartitionCount)
		observation := Observation{MatchKey: key, Partition: partition,
			Left: evidence(spec.Left, l, hasLeft), Right: evidence(spec.Right, r, hasRight)}
		switch {
		case !hasLeft:
			observation.Outcome, observation.Reasons = "missing_left", []string{"missing_left"}
			result.Counts.MissingLeft++
		case !hasRight:
			observation.Outcome, observation.Reasons = "missing_right", []string{"missing_right"}
			result.Counts.MissingRight++
		default:
			result.Counts.Both++
			if l.AmountMinor != r.AmountMinor {
				observation.Reasons = append(observation.Reasons, "amount_mismatch")
			}
			if l.Currency != r.Currency {
				observation.Reasons = append(observation.Reasons, "currency_mismatch")
			}
			if l.State != r.State {
				observation.Reasons = append(observation.Reasons, "state_mismatch")
			}
			if l.MerchantID != r.MerchantID {
				observation.Reasons = append(observation.Reasons, "merchant_mismatch")
			}
		}
		if (hasLeft && l.Currency != spec.Contract.Currency) || (hasRight && r.Currency != spec.Contract.Currency) {
			observation.Reasons = append(observation.Reasons, "unexpected_currency")
		}
		if hasLeft && hasRight {
			if len(observation.Reasons) == 0 {
				observation.Outcome = "matched"
				result.Counts.Matched++
			} else {
				observation.Outcome = "mismatch"
				result.Counts.Mismatch++
			}
		}
		result.Observations = append(result.Observations, observation)
	}
	c := result.Counts
	if c.Left != c.Both+c.MissingRight || c.Right != c.Both+c.MissingLeft ||
		c.Both != c.Matched+c.Mismatch || len(result.Observations) != c.Both+c.MissingLeft+c.MissingRight {
		return Result{}, errors.New("result conservation check failed")
	}
	return result, nil
}

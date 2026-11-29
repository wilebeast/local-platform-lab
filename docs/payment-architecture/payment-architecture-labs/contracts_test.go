package labs

import (
	"errors"
	"testing"
)

// These small models test the article's contracts, not database atomicity
// or a real provider's idempotency guarantees.
var errTimeout = errors.New("response lost after provider applied payment")

type payoutModel struct {
	posted, held, captures, notices, deliveries int
	succeeded, delivered                        bool
}

func (p *payoutModel) complete() {
	if p.succeeded {
		return
	}
	p.posted -= p.held
	p.held = 0
	p.captures++
	p.succeeded = true
	p.notices++
}

func (p *payoutModel) deliver(targetAvailable bool) error {
	if !p.succeeded || p.notices != 1 {
		return errors.New("no committed success notice")
	}
	if p.delivered {
		return nil
	}
	p.deliveries++
	if !targetAvailable {
		return errors.New("target HTTP 500")
	}
	p.delivered = true
	return nil
}

func (p *payoutModel) release() error {
	if p.succeeded || p.held == 0 {
		return errors.New("reservation is no longer held")
	}
	p.held = 0
	return nil
}

func TestNotificationFailureDoesNotReexecutePayment(t *testing.T) {
	p := payoutModel{posted: 10000, held: 3000}
	p.complete()
	for i := 0; i < 2; i++ {
		if err := p.deliver(false); err == nil {
			t.Fatal("expected delivery failure")
		}
		if !p.succeeded || p.posted != 7000 || p.held != 0 || p.captures != 1 || p.notices != 1 {
			t.Fatalf("notification failure changed business/funds: %+v", p)
		}
	}
	if err := p.deliver(true); err != nil {
		t.Fatal(err)
	}
	if !p.delivered || p.deliveries != 3 || p.captures != 1 {
		t.Fatalf("unexpected recovery: %+v", p)
	}
	t.Log("HTTP 500 twice, then delivered; posted=7000 captures=1 notices=1")
}

func TestCompletedResultReplayDoesNotDuplicateCaptureOrNotice(t *testing.T) {
	p := payoutModel{posted: 10000, held: 3000}
	p.complete()
	p.complete()
	if p.captures != 1 || p.notices != 1 || p.posted != 7000 {
		t.Fatalf("duplicate result applied: %+v", p)
	}
}

func TestCapturedReservationCannotBeReleased(t *testing.T) {
	p := payoutModel{posted: 10000, held: 3000}
	p.complete()
	if p.release() == nil || p.posted != 7000 || p.held != 0 {
		t.Fatalf("invalid release accepted: %+v", p)
	}
}

type providerModel struct {
	idempotent, queryable bool
	requests              map[string]int
	calls, transfers      int
}

func (p *providerModel) pay(id string, amount int) error {
	p.calls++
	if previous, exists := p.requests[id]; exists && p.idempotent {
		if previous != amount {
			return errors.New("same request ID with different amount")
		}
		return nil
	}
	p.requests[id] = amount
	p.transfers++
	return errTimeout
}

func TestTimeoutAfterPaymentUsesQueryInsteadOfNewPayment(t *testing.T) {
	p := providerModel{queryable: true, requests: map[string]int{}}
	if !errors.Is(p.pay("OP1", 3000), errTimeout) {
		t.Fatal("expected lost response")
	}
	// The simulated authoritative query confirms the original OP1.
	if !p.queryable || p.requests["OP1"] != 3000 {
		t.Fatal("original payment cannot be confirmed")
	}
	if p.calls != 1 || p.transfers != 1 {
		t.Fatal("recovery resubmitted the payment")
	}
	t.Log("OP1 applied before timeout; original query confirms it; transfers=1")
}

func TestDocumentedIdempotentReplayKeepsOriginalIdentity(t *testing.T) {
	p := providerModel{idempotent: true, requests: map[string]int{}}
	_ = p.pay("OP1", 3000)
	if err := p.pay("OP1", 3000); err != nil {
		t.Fatal(err)
	}
	if p.calls != 2 || p.transfers != 1 {
		t.Fatalf("calls=%d transfers=%d", p.calls, p.transfers)
	}
	if err := p.pay("OP1", 4000); err == nil || p.transfers != 1 {
		t.Fatal("conflicting replay accepted")
	}
}

func recoveryAction(queryable, safeReplay, definitiveNotPaid, found bool) string {
	if definitiveNotPaid {
		return "record_final_not_paid"
	}
	if queryable {
		if found {
			return "apply_confirmed_result"
		}
		return "wait_or_investigate"
	}
	if safeReplay {
		return "replay_original_request"
	}
	return "wait_or_investigate"
}

func TestNotFoundAloneDoesNotAuthorizeResend(t *testing.T) {
	if got := recoveryAction(true, false, false, false); got != "wait_or_investigate" {
		t.Fatal(got)
	}
}

func TestUnknownWithoutQueryOrSafeReplayStaysPending(t *testing.T) {
	if got := recoveryAction(false, false, false, false); got != "wait_or_investigate" {
		t.Fatal(got)
	}
}

func TestNewRequestIDCanDuplicateAnAlreadyPaidOperation(t *testing.T) {
	p := providerModel{requests: map[string]int{}}
	_ = p.pay("OP1", 3000)
	_ = p.pay("OP2", 3000)
	if p.transfers != 2 {
		t.Fatal("counterexample failed to produce duplicate payment")
	}
	t.Log("unsafe counterexample: OP1 and OP2 both applied; transfers=2")
}

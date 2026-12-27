package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
)

type state struct {
	Counts             [4]int
	Frozen             bool
	Acquired, Released int
}

func request(t *testing.T, h http.Handler, method, target string, status int) []byte {
	t.Helper()
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(method, target, nil))
	if w.Code != status {
		t.Fatalf("%s %s: got %d %s, want %d", method, target, w.Code, w.Body.String(), status)
	}
	return w.Body.Bytes()
}

func checkState(t *testing.T, h http.Handler, want state) {
	t.Helper()
	var got state
	if err := json.Unmarshal(request(t, h, "GET", "/stats", 200), &got); err != nil || got != want {
		t.Fatalf("got %+v, want %+v (decode error: %v)", got, want, err)
	}
}

func reserve(t *testing.T, h http.Handler, id int) int {
	t.Helper()
	got := struct{ Slot int }{-1}
	err := json.Unmarshal(request(t, h, "POST", fmt.Sprintf("/acquire?id=%032x", id), 200), &got)
	if err != nil || got.Slot < 0 || got.Slot > 3 {
		t.Fatalf("invalid slot %d, decode error: %v", got.Slot, err)
	}
	return got.Slot
}

func release(t *testing.T, h http.Handler, id int) {
	t.Helper()
	request(t, h, "POST", fmt.Sprintf("/release?id=%032x", id), 200)
}

func nine(t *testing.T) http.Handler {
	t.Helper()
	h := newHandler(1024)
	for id, want := range []int{0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2} {
		if got := reserve(t, h, id+1); got != want {
			t.Fatalf("connection %d got %d, want %d", id+1, got, want)
		}
	}
	release(t, h, 1)
	release(t, h, 4)
	checkState(t, h, state{[4]int{2, 3, 3, 1}, false, 11, 2})
	return h
}

func TestTenthGoesToStream3(t *testing.T) {
	h := nine(t)
	if got := reserve(t, h, 12); got != 3 {
		t.Fatalf("tenth connection got %d, want 3", got)
	}
	checkState(t, h, state{[4]int{2, 3, 3, 2}, false, 12, 2})
	release(t, h, 12)
	checkState(t, h, state{[4]int{2, 3, 3, 1}, false, 12, 3})
}

func TestRetriesAndOutOfOrderRelease(t *testing.T) {
	h := newHandler(1024)
	reserve(t, h, 1)
	if got := reserve(t, h, 1); got != 0 {
		t.Fatalf("retry changed slot to %d", got)
	}
	checkState(t, h, state{[4]int{1, 0, 0, 0}, false, 1, 0})
	release(t, h, 1)
	release(t, h, 1)
	release(t, h, 2) // A cancellation can overtake the reservation.
	for _, id := range []int{1, 2} {
		request(t, h, "POST", fmt.Sprintf("/acquire?id=%032x", id), 410)
	}
	checkState(t, h, state{[4]int{}, false, 1, 1})
}

func TestStaleVsAtomic(t *testing.T) {
	h := nine(t)
	burst := func(first int) {
		var done sync.WaitGroup
		start := make(chan struct{})
		for id := first; id < first+30; id++ {
			done.Add(1)
			go func() {
				defer done.Done()
				<-start
				reserve(t, h, id)
			}()
		}
		close(start)
		done.Wait()
	}
	request(t, h, "POST", "/freeze", 200)
	burst(12)
	checkState(t, h, state{[4]int{2, 3, 3, 31}, true, 41, 2})
	for id := 12; id < 42; id++ {
		release(t, h, id)
	}
	request(t, h, "POST", "/unfreeze", 200)
	checkState(t, h, state{[4]int{2, 3, 3, 1}, false, 41, 32})
	burst(42)
	checkState(t, h, state{[4]int{10, 10, 10, 9}, false, 71, 32})
}

func TestOnlyValidRequestsChangeCounts(t *testing.T) {
	h := newHandler(1024)
	const id = "1234567890abcdef1234567890abcdef"
	for _, path := range []string{"/acquire", "/release"} {
		request(t, h, "GET", path+"?id="+id, 405)
		for _, query := range []string{"", "?id=abc", "?id=" + id[1:] + "z", "?id=" + id + "&id=" + id} {
			request(t, h, "POST", path+query, 400)
		}
	}
	checkState(t, h, state{})
	request(t, h, "POST", "/acquire?id="+id, 200)
	request(t, h, "POST", "/release?id=1234567890ABCDEF1234567890ABCDEF", 200)
	checkState(t, h, state{[4]int{}, false, 1, 1})
}

func TestLimitPreservesRetriesAndReleases(t *testing.T) {
	h := newHandler(2)
	reserve(t, h, 1)
	reserve(t, h, 2)
	release(t, h, 1)
	request(t, h, "POST", fmt.Sprintf("/acquire?id=%032x", 3), 503)
	request(t, h, "POST", fmt.Sprintf("/acquire?id=%032x", 1), 410)
	reserve(t, h, 2)
	release(t, h, 2)
	checkState(t, h, state{[4]int{}, false, 2, 2})
}

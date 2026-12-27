package main

import (
	"encoding/hex"
	"encoding/json"
	"log"
	"net/http"
	"net/url"
	"sync"
	"time"
)

type loads [4]int
type requestID [16]byte

func (counts loads) least() int {
	slot := 0
	for i, n := range counts {
		if n < counts[slot] {
			slot = i
		}
	}
	return slot
}

// Keep tombstones for the lifetime of this short-lived experiment.
const closed = -1

type stats struct {
	Frozen   bool  `json:"frozen"`
	Counts   loads `json:"counts"`
	Acquired int   `json:"acquired"`
	Released int   `json:"released"`
}

type coordinator struct {
	mu       sync.Mutex
	live     stats
	snapshot loads
	slots    map[requestID]int
	limit    int
}

// Pick and reserve under the same lock. Return value copies for JSON encoding
// after unlocking so that slow clients cannot block the next reservation.
func (c *coordinator) do(path string, id requestID) (int, any) {
	c.mu.Lock()
	defer c.mu.Unlock()
	slot, seen := c.slots[id]
	if (path == "/acquire" || path == "/release") && !seen && len(c.slots) >= c.limit {
		return http.StatusServiceUnavailable, map[string]string{"error": "demo ID limit reached"}
	}
	switch path {
	case "/freeze":
		c.live.Frozen = true
		c.snapshot = c.live.Counts
	case "/unfreeze":
		c.live.Frozen = false
	case "/acquire":
		if seen {
			if slot == closed {
				return http.StatusGone, map[string]string{"error": "already released"}
			}
			return 200, map[string]int{"slot": slot}
		}
		pick := c.live.Counts
		if c.live.Frozen {
			// Demonstrate stale reads while continuing to count live reservations.
			pick = c.snapshot
		}
		slot = pick.least()
		c.slots[id] = slot
		c.live.Counts[slot]++
		c.live.Acquired++
		return 200, map[string]int{"slot": slot}
	case "/release":
		active := seen && slot != closed
		if active {
			c.live.Counts[slot]--
			c.live.Released++
		}
		c.slots[id] = closed
		return 200, map[string]bool{"released": active}
	}
	return 200, c.live
}

func newHandler(limit int) http.Handler {
	c := &coordinator{slots: make(map[requestID]int), limit: limit}
	mux := http.NewServeMux()
	serve := func(w http.ResponseWriter, r *http.Request) {
		var id requestID
		if r.URL.Path == "/acquire" || r.URL.Path == "/release" {
			q, err := url.ParseQuery(r.URL.RawQuery)
			raw := q.Get("id")
			if err != nil || len(q["id"]) != 1 || len(raw) != 2*len(id) {
				http.Error(w, "expected one 32-digit hex id", http.StatusBadRequest)
				return
			}
			if _, err := hex.Decode(id[:], []byte(raw)); err != nil {
				http.Error(w, "invalid hex id", http.StatusBadRequest)
				return
			}
		}
		status, body := c.do(r.URL.Path, id)
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Cache-Control", "no-store")
		w.WriteHeader(status)
		json.NewEncoder(w).Encode(body)
	}
	mux.HandleFunc("GET /stats", serve)
	mux.HandleFunc("POST /acquire", serve)
	mux.HandleFunc("POST /release", serve)
	mux.HandleFunc("POST /freeze", serve)
	mux.HandleFunc("POST /unfreeze", serve)
	return mux
}

func main() {
	s := &http.Server{
		Addr:           ":9090",
		Handler:        newHandler(1 << 16),
		ReadTimeout:    5 * time.Second,
		WriteTimeout:   5 * time.Second,
		IdleTimeout:    30 * time.Second,
		MaxHeaderBytes: 8 << 10,
	}
	log.Fatal(s.ListenAndServe())
}

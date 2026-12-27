// The quote lab driver can only subscribe to its in-cluster simulator.
package main

import (
	"context"
	"encoding/json"
	"log"
	"net"
	"net/http"
	"strconv"
	"sync"
	"time"

	"github.com/gorilla/websocket"
)

type stats struct {
	Target      int   `json:"target"`
	Connected   int   `json:"connected"`
	Subscribed  int   `json:"subscribed"`
	Fresh       int   `json:"fresh"`
	Disconnects int64 `json:"disconnects"`
	Reconnects  int64 `json:"reconnects"`
	Errors      int64 `json:"errors"`
	Frames      int64 `json:"frames"`
	ACKs        int64 `json:"acks"`
	DialErrors  int64 `json:"dial_errors"`
	Close1001   int64 `json:"close_1001"`
	Close1006   int64 `json:"close_1006"`
}

type driver struct {
	mu      sync.Mutex
	stats   stats
	clients []*client
	dialer  websocket.Dialer
}

func newDriver(ctx context.Context, dial func(context.Context, string, string) (net.Conn, error)) http.Handler {
	d := &driver{dialer: websocket.Dialer{
		NetDialContext:   dial,
		HandshakeTimeout: 5 * time.Second,
		Subprotocols:     []string{"market.v1"},
		ReadBufferSize:   1024, WriteBufferSize: 512,
	}}
	go d.scale(ctx)
	mux := http.NewServeMux()
	mux.HandleFunc("GET /stats", d.report)
	mux.HandleFunc("POST /target", func(w http.ResponseWriter, r *http.Request) {
		values := r.URL.Query()["n"]
		n, err := strconv.Atoi(r.URL.Query().Get("n"))
		if len(values) != 1 || err != nil || n < 0 || n > 1500 {
			http.Error(w, "expected one n between 0 and 1500", http.StatusBadRequest)
			return
		}
		d.mu.Lock()
		d.stats.Target = n
		d.mu.Unlock()
		d.report(w, r)
	})
	return mux
}

func (d *driver) report(w http.ResponseWriter, _ *http.Request) {
	d.mu.Lock()
	s := d.stats
	now := time.Now()
	for _, c := range d.clients {
		if c.connected {
			s.Connected++
		}
		if c.subscribed {
			s.Subscribed++
			if now.Sub(c.last) < 4*time.Second {
				s.Fresh++
			}
		}
	}
	d.mu.Unlock()
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(s)
}

func main() {
	server := http.Server{Addr: ":8090", Handler: newDriver(context.Background(), nil), ReadHeaderTimeout: 3 * time.Second}
	log.Fatal(server.ListenAndServe())
}

// Synthetic WebSocket load fixture for the local quote-stream lab only.
package main

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"slices"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/gorilla/websocket"
)

func main() {
	node := os.Getenv("NODE")
	if node != "A" && node != "B" {
		log.Fatal("set NODE to A or B")
	}
	server := &http.Server{Addr: ":8080", Handler: handler(node), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(server.ListenAndServe())
}

type lab struct {
	node            string
	mu              sync.Mutex
	connections     int
	subscribers     map[chan []byte]int
	frames, dropped atomic.Int64
}

func handler(node string) http.Handler {
	l := &lab{node: node, subscribers: make(map[chan []byte]int)}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /v3/stream", l.stream)
	mux.HandleFunc("GET /lab/load", l.load)
	return mux
}

func counter(path, key string) int64 {
	raw, err := os.ReadFile(path)
	if err != nil {
		return -1
	}
	fields := strings.Fields(string(raw))
	i := 0
	if key != "" {
		idx := slices.Index(fields, key)
		if idx < 0 {
			return -1
		}
		i = idx + 1
	}
	if i >= len(fields) {
		return -1
	}
	n, err := strconv.ParseInt(fields[i], 10, 64)
	if err != nil {
		return -1
	}
	return n
}

func (l *lab) load(w http.ResponseWriter, r *http.Request) {
	cpu := counter("/sys/fs/cgroup/cpu.stat", "usage_usec")
	tx := counter("/sys/class/net/eth0/statistics/tx_bytes", "")
	l.mu.Lock()
	topics, queued := 0, 0
	for q, n := range l.subscribers {
		topics += n
		queued += len(q)
	}
	frames := l.frames.Load()
	m := map[string]any{
		"node": l.node, "connections": l.connections,
		"subscribers": len(l.subscribers), "topics": topics, "queued": queued,
		"dropped": l.dropped.Load(), "frames": frames, "bytes": frames * payloadSize,
		"at_ms": time.Now().UnixMilli(), "cpu_us": cpu, "tx_bytes": tx,
	}
	l.mu.Unlock()
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(m)
}

func (l *lab) stream(w http.ResponseWriter, r *http.Request) {
	if !slices.Contains(websocket.Subprotocols(r), "market.v1") {
		http.Error(w, "market.v1 required", http.StatusBadRequest)
		return
	}
	upgrader := websocket.Upgrader{Subprotocols: []string{"market.v1"}}
	c, err := upgrader.Upgrade(w, r, nil)
	if err != nil {
		return
	}
	defer c.Close()
	l.mu.Lock()
	l.connections++
	l.mu.Unlock()
	var q chan []byte
	defer func() {
		l.mu.Lock()
		l.connections--
		delete(l.subscribers, q)
		l.mu.Unlock()
	}()
	c.SetReadLimit(1024)
	if err := c.WriteJSON(map[string]any{"op": "connected", "code": 200, "node": l.node}); err != nil {
		return
	}
	var sub subscription
	kind, raw, err := c.ReadMessage()
	if err != nil {
		return
	}
	if kind != websocket.TextMessage || json.Unmarshal(raw, &sub) != nil || !sub.valid() {
		c.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.ClosePolicyViolation, "invalid subscription"), time.Now().Add(time.Second))
		return
	}
	q = make(chan []byte, 64)
	l.mu.Lock()
	l.subscribers[q] = len(sub.Topics)
	l.mu.Unlock()
	if err := c.WriteJSON(map[string]any{"op": "subscribe", "code": 200}); err != nil {
		return
	}
	done := make(chan struct{})
	var wg sync.WaitGroup
	wg.Add(2)
	go func() { defer wg.Done(); l.publish(done, sub.Topics, q) }()
	go func() { defer wg.Done(); l.write(c, done, q, sub.Slow) }()
	// Wait for disconnect or reject any second command.
	if _, _, err := c.ReadMessage(); err == nil {
		c.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.ClosePolicyViolation, "one subscription only"), time.Now().Add(time.Second))
	}
	close(done)
	c.Close()
	wg.Wait()
}

type subscription struct {
	Op     string
	Topics []string
	Slow   bool
}

func (s subscription) valid() bool {
	if s.Op != "subscribe" || len(s.Topics) < 1 || len(s.Topics) > 9 {
		return false
	}
	seen := map[string]bool{}
	for _, topic := range s.Topics {
		if len(topic) != 2 || topic[0] != 'T' || topic[1] < '1' || topic[1] > '9' || seen[topic] {
			return false
		}
		seen[topic] = true
	}
	return true
}

const payloadSize = 512

func push(topic string, seq int64) []byte {
	// Only validated T1..T9 identifiers reach this formatter.
	price := 1000*int64(topic[1]-'0') + seq%100
	prefix := fmt.Sprintf(`{"op":"push","topic":"%s","seq":%d,"price":%d,"pad":"`, topic, seq, price)
	return []byte(prefix + strings.Repeat(" ", payloadSize-len(prefix)-2) + `"}`)
}

func (l *lab) publish(done <-chan struct{}, topics []string, q chan<- []byte) {
	ticker := time.NewTicker(100 * time.Millisecond)
	defer ticker.Stop()
	for seq := int64(1); ; seq++ {
		select {
		case <-done:
			return
		case <-ticker.C:
			for _, topic := range topics {
				select {
				case q <- push(topic, seq):
				default:
					l.dropped.Add(1)
				}
			}
		}
	}
}

func (l *lab) write(c *websocket.Conn, done <-chan struct{}, q <-chan []byte, slow bool) {
	defer c.Close() // Wake the reader on a write error.
	for {
		select {
		case <-done:
			return
		case b := <-q:
			// Fault injection only. A frame in flight is no longer queued.
			if slow {
				select {
				case <-done:
					return
				case <-time.After(50 * time.Millisecond):
				}
			}
			c.SetWriteDeadline(time.Now().Add(3 * time.Second))
			if err := c.WriteMessage(websocket.TextMessage, b); err != nil {
				return
			}
			l.frames.Add(1)
		}
	}
}

package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"
)

func start(t *testing.T) string {
	t.Helper()
	server := httptest.NewServer(handler("B"))
	t.Cleanup(server.Close)
	return server.URL
}

func connect(t *testing.T, url string) *websocket.Conn {
	t.Helper()
	dialer := websocket.Dialer{Subprotocols: []string{"market.v1"}, HandshakeTimeout: 2 * time.Second}
	c, _, err := dialer.Dial("ws"+strings.TrimPrefix(url, "http")+"/v3/stream", nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { c.Close() })
	c.SetReadDeadline(time.Now().Add(5 * time.Second))
	var hello struct {
		Op, Node string
		Code     int
	}
	if err := c.ReadJSON(&hello); err != nil || hello.Op != "connected" || hello.Code != 200 || hello.Node != "B" || c.Subprotocol() != "market.v1" {
		t.Fatalf("hello=%+v protocol=%q err=%v", hello, c.Subprotocol(), err)
	}
	return c
}

func metrics(t *testing.T, url string) map[string]int64 {
	t.Helper()
	resp, err := http.Get(url + "/lab/load")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	var fields map[string]json.RawMessage
	if err := json.NewDecoder(resp.Body).Decode(&fields); err != nil || resp.StatusCode != 200 || string(fields["node"]) != `"B"` || len(fields) != 11 {
		t.Fatalf("status=%d fields=%s err=%v", resp.StatusCode, fields, err)
	}
	m := map[string]int64{}
	for _, key := range strings.Fields("connections subscribers topics queued dropped frames bytes cpu_us tx_bytes at_ms") {
		var value int64
		if err := json.Unmarshal(fields[key], &value); err != nil {
			t.Fatalf("%s: %v", key, err)
		}
		m[key] = value
	}
	if m["bytes"] != m["frames"]*512 {
		t.Fatalf("inconsistent counters %v", m)
	}
	return m
}

func waitLoad(t *testing.T, url string, ready func(map[string]int64) bool) map[string]int64 {
	t.Helper()
	deadline := time.Now().Add(3 * time.Second)
	for {
		m := metrics(t, url)
		if ready(m) {
			return m
		}
		if time.Now().After(deadline) {
			t.Fatalf("load did not converge: %v", m)
		}
		time.Sleep(10 * time.Millisecond)
	}
}

func TestReadyAndIdleConnection(t *testing.T) {
	url := start(t)
	now := time.Now().UnixMilli()
	m := metrics(t, url)
	if m["at_ms"] < now || m["at_ms"] > time.Now().UnixMilli() || m["connections"] != 0 || m["cpu_us"] < -1 || m["tx_bytes"] < -1 {
		t.Fatal(m)
	}
	for name, path := range map[string]string{"cpu_us": "/sys/fs/cgroup/cpu.stat", "tx_bytes": "/sys/class/net/eth0/statistics/tx_bytes"} {
		if _, err := os.Stat(path); os.IsNotExist(err) && m[name] != -1 {
			t.Fatalf("missing %s, got %d", path, m[name])
		}
	}
	c := connect(t, url)
	m = metrics(t, url)
	if m["connections"] != 1 || m["subscribers"] != 0 || m["topics"] != 0 || m["frames"] != 0 {
		t.Fatal(m)
	}
	c.Close()
	waitLoad(t, url, func(m map[string]int64) bool { return m["connections"] == 0 })
}

func subscribe(t *testing.T, c *websocket.Conn, topics []string, slow bool) {
	t.Helper()
	if err := c.WriteJSON(map[string]any{"op": "subscribe", "topics": topics, "slow": slow}); err != nil {
		t.Fatal(err)
	}
	var ack struct {
		Op   string
		Code int
	}
	if err := c.ReadJSON(&ack); err != nil || ack.Op != "subscribe" || ack.Code != 200 {
		t.Fatalf("ack=%+v err=%v", ack, err)
	}
}

func TestPushEachTopicEveryTick(t *testing.T) {
	url := start(t)
	c := connect(t, url)
	topics := []string{"T1", "T9"}
	subscribe(t, c, topics, false)
	started := time.Now()
	for seq := 1; seq <= 4; seq++ {
		for _, topic := range topics {
			kind, raw, err := c.ReadMessage()
			if err != nil || kind != websocket.TextMessage || len(raw) != 512 {
				t.Fatalf("kind=%d bytes=%d err=%v", kind, len(raw), err)
			}
			var p struct {
				Op, Topic string
				Seq       int
				Price     float64
			}
			if err := json.Unmarshal(raw, &p); err != nil || p.Op != "push" || p.Topic != topic || p.Seq != seq || p.Price <= 0 {
				t.Fatalf("push=%+v err=%v", p, err)
			}
		}
	}
	if d := time.Since(started); d < 300*time.Millisecond || d > time.Second {
		t.Fatalf("four ticks took %s", d)
	}
	m := waitLoad(t, url, func(m map[string]int64) bool { return m["frames"] >= 8 })
	if m["topics"] != 2 || m["subscribers"] != 1 || m["dropped"] != 0 || m["bytes"] < 4096 {
		t.Fatal(m)
	}
}

func TestSlowWriterDropsWhenFullAndDisconnectClearsBacklog(t *testing.T) {
	url := start(t)
	c := connect(t, url)
	subscribe(t, c, strings.Fields("T1 T2 T3 T4 T5 T6 T7 T8 T9"), true)
	m := waitLoad(t, url, func(m map[string]int64) bool { return m["dropped"] > 0 })
	if m["topics"] != 9 || m["queued"] < 60 || m["queued"] > 64 || m["frames"] < 1 || m["frames"] > 25 {
		t.Fatal(m)
	}
	c.Close()
	after := waitLoad(t, url, func(m map[string]int64) bool { return m["connections"] == 0 })
	if after["subscribers"] != 0 || after["topics"] != 0 || after["queued"] != 0 || after["frames"] < m["frames"] || after["dropped"] < m["dropped"] {
		t.Fatal(after)
	}
}

func TestRejectInvalidAndRepeatedSubscriptions(t *testing.T) {
	url := start(t)
	for _, topics := range [][]string{{}, {"T0"}, {"T10"}, {"T1", "T1"}, {"T1"}} {
		c := connect(t, url)
		if len(topics) == 1 && topics[0] == "T1" {
			subscribe(t, c, topics, false)
		}
		if err := c.WriteJSON(map[string]any{"op": "subscribe", "topics": topics}); err != nil {
			t.Fatal(err)
		}
		if _, _, err := c.ReadMessage(); !websocket.IsCloseError(err, websocket.ClosePolicyViolation) {
			t.Fatalf("topics=%v err=%v", topics, err)
		}
	}
	waitLoad(t, url, func(m map[string]int64) bool { return m["connections"] == 0 && m["topics"] == 0 })
}

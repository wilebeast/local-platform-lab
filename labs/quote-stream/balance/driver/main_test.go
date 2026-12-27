package main

import (
	"context"
	"encoding/json"
	"net"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"syscall"
	"testing"
	"time"

	"github.com/gorilla/websocket"
)

func call(t *testing.T, h http.Handler, method, path string, want int) map[string]int {
	t.Helper()
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(method, path, nil))
	if w.Code != want {
		t.Fatalf("%s %s: got %d, want %d", method, path, w.Code, want)
	}
	if want != 200 {
		return nil
	}
	if strings.Count(w.Body.String(), "\n") != 1 {
		t.Fatalf("expected one JSON line, got %q", w.Body.String())
	}
	var s map[string]int
	if err := json.Unmarshal(w.Body.Bytes(), &s); err != nil {
		t.Fatal(err)
	}
	return s
}

func TestIdleAndTargetBounds(t *testing.T) {
	d := newDriver(t.Context(), nil)
	for _, path := range []string{"/target", "/target?n=-1", "/target?n=1501", "/target?n=bad", "/target?n=1&n=2"} {
		call(t, d, "POST", path, 400)
	}
	call(t, d, "GET", "/target?n=1", 405)
	call(t, d, "POST", "/target?n=0", 200)
	s := call(t, d, "GET", "/stats", 200)
	for _, k := range strings.Fields("target connected subscribed fresh disconnects reconnects errors frames acks dial_errors close_1001 close_1006") {
		if v, ok := s[k]; !ok || v != 0 {
			t.Fatalf("expected %s=0, got %v", k, s)
		}
	}
}

func lab(t *testing.T, handle http.HandlerFunc) http.Handler {
	server := httptest.NewServer(handle)
	t.Cleanup(server.Close)
	return newDriver(t.Context(), func(ctx context.Context, network, addr string) (net.Conn, error) {
		if addr != "edge:8080" {
			t.Errorf("unexpected dial address %q", addr)
		}
		return (&net.Dialer{}).DialContext(ctx, network, server.Listener.Addr().String())
	})
}

const (
	ack   = `{"id":"s1","op":"subscribe","code":200,"data":{"topics":["price"]}}`
	quote = `{"op":"push","topic":"price","data":{"prices":[{"price":"0.99995","status":"live"}]}}`
)

func subscribe(t *testing.T, w http.ResponseWriter, r *http.Request) *websocket.Conn {
	t.Helper()
	if r.URL.RequestURI() != "/v3/stream" || r.Header.Get("Origin") != "" || r.Header.Get("Sec-Websocket-Protocol") != "market.v1" {
		t.Errorf("unexpected handshake %s %v", r.URL.RequestURI(), r.Header)
	}
	u := websocket.Upgrader{Subprotocols: []string{"market.v1"}}
	c, err := u.Upgrade(w, r, nil)
	if err != nil {
		t.Error(err)
		return nil
	}
	c.SetReadDeadline(time.Now().Add(8 * time.Second))
	c.WriteMessage(websocket.TextMessage, []byte(`{"op":"connected","code":200}`))
	kind, cmd, err := c.ReadMessage()
	if err != nil || kind != websocket.TextMessage || string(cmd) != `{"id":"s1","op":"subscribe","topics":["price"]}` {
		t.Errorf("subscribe got %s err=%v", cmd, err)
	}
	return c
}

func expect(t *testing.T, d http.Handler, want map[string]int) {
	t.Helper()
	end := time.Now().Add(6 * time.Second)
	for {
		s := call(t, d, "GET", "/stats", 200)
		ok := true
		for k, v := range want {
			if got, found := s[k]; !found || got != v {
				ok = false
			}
		}
		if ok {
			return
		}
		if time.Now().After(end) {
			t.Fatalf("expected %v, got %v", want, s)
		}
		time.Sleep(10 * time.Millisecond)
	}
}

func TestSubscribeQuoteExpiryAndScaleDown(t *testing.T) {
	stop := make(chan struct{})
	d := lab(t, func(w http.ResponseWriter, r *http.Request) {
		c := subscribe(t, w, r)
		if c == nil {
			return
		}
		defer c.Close()
		c.WriteMessage(websocket.TextMessage, []byte(ack))
		c.WriteMessage(websocket.TextMessage, []byte(quote))
		_, _, err := c.ReadMessage()
		if !websocket.IsCloseError(err, 1000) {
			t.Errorf("scale down sent %v", err)
		}
		close(stop)
	})
	call(t, d, "POST", "/target?n=1", 200)
	expect(t, d, map[string]int{"target": 1, "connected": 1, "subscribed": 1, "acks": 1, "fresh": 1, "frames": 1})
	time.Sleep(4100 * time.Millisecond)
	expect(t, d, map[string]int{"fresh": 0, "connected": 1, "subscribed": 1})
	call(t, d, "POST", "/target?n=0", 200)
	select {
	case <-stop:
	case <-time.After(time.Second):
		t.Fatal("socket stayed open")
	}
	expect(t, d, map[string]int{"target": 0, "connected": 0, "subscribed": 0, "fresh": 0, "errors": 0, "disconnects": 0, "reconnects": 0, "close_1006": 0, "close_1001": 0})
}

func TestRetryHandshakeThenResubscribeAfterDrainAndAbruptEOF(t *testing.T) {
	var attempt atomic.Int32
	d := lab(t, func(w http.ResponseWriter, r *http.Request) {
		n := attempt.Add(1)
		switch n {
		case 1, 2:
			w.WriteHeader(501 + int(n))
			return
		}
		c := subscribe(t, w, r)
		if c == nil {
			return
		}
		defer c.Close()
		c.WriteMessage(websocket.TextMessage, []byte(ack))
		c.WriteMessage(websocket.TextMessage, []byte(quote))
		switch n {
		case 3:
			c.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(1001, "drain"), time.Now().Add(time.Second))
			c.ReadMessage()
		case 4:
			return // TCP EOF without a close frame
		default:
			c.ReadMessage()
		}
	})
	call(t, d, "POST", "/target?n=1", 200)
	expect(t, d, map[string]int{"target": 1, "fresh": 1, "connected": 1, "subscribed": 1, "frames": 3, "acks": 3, "dial_errors": 2, "disconnects": 2, "reconnects": 2, "close_1001": 1, "close_1006": 1, "errors": 3})
	call(t, d, "POST", "/target?n=0", 200)
	expect(t, d, map[string]int{"connected": 0, "subscribed": 0, "fresh": 0, "disconnects": 2, "close_1001": 1, "close_1006": 1})
}

func TestRefusedDialWrongACKAndStaleQuotes(t *testing.T) {
	var attempts atomic.Int32
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		c := subscribe(t, w, r)
		if c == nil {
			return
		}
		defer c.Close()
		if attempts.Load() == 2 {
			c.WriteMessage(websocket.TextMessage, []byte(strings.Replace(ack, "s1", "wrong", 1)))
			c.ReadMessage()
			return
		}
		c.WriteMessage(websocket.TextMessage, []byte(ack))
		c.WriteMessage(websocket.TextMessage, []byte(strings.Replace(quote, "live", "last_known", 1)))
		c.WriteMessage(websocket.TextMessage, []byte(`{"op":"push","topic":"price","data":{"prices":[]}}`))
		// The final live point proves the earlier messages were processed.
		c.WriteMessage(websocket.TextMessage, []byte(quote))
		c.ReadMessage()
	}))
	t.Cleanup(server.Close)
	d := newDriver(t.Context(), func(ctx context.Context, network, addr string) (net.Conn, error) {
		if attempts.Add(1) == 1 {
			return nil, syscall.ECONNREFUSED
		}
		return (&net.Dialer{}).DialContext(ctx, network, server.Listener.Addr().String())
	})
	call(t, d, "POST", "/target?n=1", 200)
	expect(t, d, map[string]int{"target": 1, "connected": 1, "subscribed": 1, "frames": 1, "acks": 1, "reconnects": 1, "disconnects": 1, "fresh": 1, "errors": 2, "dial_errors": 1})
	call(t, d, "POST", "/target?n=0", 200)
	expect(t, d, map[string]int{"connected": 0, "fresh": 0})
}

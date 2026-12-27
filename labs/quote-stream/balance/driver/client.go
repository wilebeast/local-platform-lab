package main

import (
	"context"
	"errors"
	"math/rand/v2"
	"time"

	"github.com/gorilla/websocket"
)

// Each logical client owns one socket at a time. The driver mutex protects
// client state and cumulative counters, never network I/O.
type client struct {
	cancel                                     context.CancelFunc
	connected, subscribed, previouslyConnected bool
	last                                       time.Time
}

func (d *driver) scale(ctx context.Context) {
	ticker := time.NewTicker(time.Second / 80)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			d.mu.Lock()
			n := len(d.clients)
			switch {
			case n < d.stats.Target:
				child, cancel := context.WithCancel(ctx)
				c := &client{cancel: cancel}
				d.clients = append(d.clients, c)
				go d.run(child, c)
			case n > d.stats.Target:
				d.clients[n-1].cancel()
				d.clients[n-1] = nil
				d.clients = d.clients[:n-1]
			}
			d.mu.Unlock()
		}
	}
}

func (d *driver) run(ctx context.Context, c *client) {
	const initial = 250 * time.Millisecond
	backoff := initial
	for ctx.Err() == nil {
		conn, _, err := d.dialer.DialContext(ctx, "ws://edge:8080/v3/stream", nil)
		dialFailed := err != nil
		if !dialFailed {
			err = d.listen(ctx, c, conn)
		}
		d.mu.Lock()
		if ctx.Err() != nil {
			d.mu.Unlock()
			return
		}
		if c.connected {
			d.stats.Disconnects++
		}
		if !c.last.IsZero() {
			backoff = initial
		}
		c.connected, c.subscribed, c.last = false, false, time.Time{}
		if dialFailed {
			d.stats.DialErrors++
		}
		switch {
		case websocket.IsCloseError(err, 1001):
			d.stats.Close1001++
		case websocket.IsCloseError(err, 1000):
			// The server ended a session normally. The target still applies.
		default:
			d.stats.Errors++
			if websocket.IsCloseError(err, 1006) {
				d.stats.Close1006++
			}
		}
		d.mu.Unlock()
		select {
		case <-ctx.Done():
			return
		case <-time.After(backoff + rand.N(backoff)):
			backoff = min(2*backoff, 2*time.Second)
		}
	}
}

func (d *driver) listen(ctx context.Context, c *client, conn *websocket.Conn) error {
	defer conn.Close()
	stop := context.AfterFunc(ctx, func() {
		conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(250*time.Millisecond))
		conn.Close()
	})
	defer stop()
	return d.session(c, conn)
}

type frame struct {
	ID    string
	Op    string
	Code  int
	Topic string
	Data  struct {
		Topics []string
		Prices []struct {
			Price, Status string
		}
	}
}

var badFrame = errors.New("unexpected gateway frame")

func (d *driver) session(c *client, conn *websocket.Conn) error {
	conn.SetReadLimit(8192)
	if conn.Subprotocol() != "market.v1" {
		return badFrame
	}
	conn.SetReadDeadline(time.Now().Add(5 * time.Second))
	var hello frame
	if err := conn.ReadJSON(&hello); err != nil {
		return err
	}
	if hello.Op != "connected" || hello.Code != 200 {
		return badFrame
	}
	d.mu.Lock()
	if c.previouslyConnected {
		d.stats.Reconnects++
	}
	c.connected, c.previouslyConnected = true, true
	d.mu.Unlock()
	conn.SetWriteDeadline(time.Now().Add(5 * time.Second))
	if err := conn.WriteMessage(websocket.TextMessage, []byte(`{"id":"s1","op":"subscribe","topics":["price"]}`)); err != nil {
		return err
	}
	conn.SetReadDeadline(time.Now().Add(5 * time.Second))
	var ack frame
	if err := conn.ReadJSON(&ack); err != nil {
		return err
	}
	if ack.Op != "subscribe" || ack.ID != "s1" || ack.Code != 200 || len(ack.Data.Topics) != 1 || ack.Data.Topics[0] != "price" {
		return badFrame
	}
	d.mu.Lock()
	c.subscribed = true
	d.stats.ACKs++
	d.mu.Unlock()
	for {
		conn.SetReadDeadline(time.Now().Add(12 * time.Second))
		var f frame
		if err := conn.ReadJSON(&f); err != nil {
			return err
		}
		if f.Op != "push" || f.Topic != "price" || f.Data.Prices == nil || len(f.Data.Prices) > 1 {
			return badFrame
		}
		if len(f.Data.Prices) == 0 {
			continue
		}
		p := f.Data.Prices[0]
		if p.Price != "0.99995" || (p.Status != "live" && p.Status != "last_known") {
			return badFrame
		}
		if p.Status == "live" {
			d.mu.Lock()
			c.last = time.Now()
			d.stats.Frames++
			d.mu.Unlock()
		}
	}
}

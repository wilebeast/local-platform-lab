// 本地教学行情源。价格与来源数都是模拟数据，不访问外部交易所。
package main

import (
	"context"
	"crypto/rand"
	"encoding/json"
	"fmt"
	"log"
	"net"
	"net/http"
	"sync"
	"time"

	pb "example.org/quote-stream-lab/quote/quotepb"
	"google.golang.org/grpc"
	"google.golang.org/protobuf/proto"
)

type source struct {
	pb.UnimplementedQuoteServer
	bootID string

	mu      sync.Mutex
	paused  bool
	streams int
	latest  *pb.PriceSnapshot
	changed chan struct{}
}

// 每个整秒最多产生一份快照。读取、控制请求与定时器同时跨过秒边界时，
// 第一个拿到锁的调用完成这一轮。跳过已错过的秒，不补造历史行情。
func (s *source) sampleLocked(now time.Time) {
	at := now.Truncate(time.Second).UnixMilli()
	prev := s.latest
	if prev != nil && at <= prev.SampledAt {
		return
	}
	seq := prev.GetSeq() + 1
	frame := &pb.PriceSnapshot{
		BootId: s.bootID, Seq: seq, SnapshotId: fmt.Sprintf("%s-%d", s.bootID, seq),
		SampledAt: at, ConfigVersion: "review-p1",
	}
	switch {
	case !s.paused:
		frame.Prices = []*pb.PricePoint{{
			Symbol: "USDT", Price: "0.99995", Quality: 100, IndependentSources: 3,
			Status: pb.PriceStatus_PRICE_STATUS_LIVE, CalculationId: frame.SnapshotId + "-USDT",
			QuotedAt: at, BasisAt: at, ValidUntil: at + (10 * time.Second).Milliseconds(),
		}}
	case len(prev.GetPrices()) > 0 && at < prev.Prices[0].ValidUntil:
		// 仅状态改变，原计算依据、时间和截止保持不变。到期则整批为空。
		point := proto.CloneOf(prev.Prices[0])
		point.Status = pb.PriceStatus_PRICE_STATUS_LAST_KNOWN
		frame.Prices = []*pb.PricePoint{point}
	}
	s.latest = frame
	close(s.changed)
	s.changed = make(chan struct{})
}

func (s *source) run() {
	for {
		s.mu.Lock()
		now := time.Now()
		s.sampleLocked(now)
		s.mu.Unlock()
		time.Sleep(time.Until(now.Truncate(time.Second).Add(time.Second)))
	}
}

func (s *source) current() (*pb.PriceSnapshot, <-chan struct{}) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.sampleLocked(time.Now())
	return s.latest, s.changed
}

func (s *source) GetPrices(context.Context, *pb.GetPricesRequest) (*pb.PriceSnapshot, error) {
	frame, _ := s.current()
	return frame, nil
}

func (s *source) SubscribePrices(_ *pb.SubscribePricesRequest, stream grpc.ServerStreamingServer[pb.PriceSnapshot]) error {
	s.mu.Lock()
	s.streams++
	s.mu.Unlock()
	defer func() {
		s.mu.Lock()
		s.streams--
		s.mu.Unlock()
	}()

	for {
		// 同一把锁下取不可变快照和下一次更新的信号。发送在锁外，
		// 慢连接恢复时直接取最新一帧，采样方不等待任何订阅者。
		frame, changed := s.current()
		if err := stream.Send(frame); err != nil {
			return err
		}
		select {
		case <-stream.Context().Done():
			return stream.Context().Err()
		case <-changed:
		}
	}
}

func (s *source) setPaused(paused bool) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-Lab") != "stream" {
			http.Error(w, "X-Lab: stream required", http.StatusForbidden)
			return
		}
		s.mu.Lock()
		s.sampleLocked(time.Now()) // 先完成这一秒，控制从下一整秒生效。
		s.paused = paused
		s.mu.Unlock()
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]bool{"paused": paused})
	}
}

func (s *source) controls() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) {
		fmt.Fprintln(w, "ok")
	})
	mux.HandleFunc("GET /lab/status", func(w http.ResponseWriter, _ *http.Request) {
		s.mu.Lock()
		paused, streams := s.paused, s.streams
		s.mu.Unlock()
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Cache-Control", "no-store")
		json.NewEncoder(w).Encode(map[string]any{"paused": paused, "upstream_streams": streams})
	})
	mux.HandleFunc("POST /lab/pause", s.setPaused(true))
	mux.HandleFunc("POST /lab/resume", s.setPaused(false))
	return mux
}

func main() {
	listener, err := net.Listen("tcp", ":50051")
	if err != nil {
		log.Fatal(err)
	}
	s := &source{bootID: rand.Text(), changed: make(chan struct{})}
	server := grpc.NewServer()
	pb.RegisterQuoteServer(server, s)
	go s.run()
	go func() {
		controls := &http.Server{Addr: ":8081", Handler: s.controls(), ReadHeaderTimeout: 5 * time.Second}
		log.Fatal(controls.ListenAndServe())
	}()
	log.Printf("simulated USDT/USD source boot=%s grpc=:50051 http=:8081", s.bootID)
	log.Fatal(server.Serve(listener))
}

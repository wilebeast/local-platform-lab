package printer

import (
	"context"
	"crypto/tls"
	"net"
	"sync/atomic"
	"testing"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/credentials"
	"google.golang.org/grpc/peer"
	"google.golang.org/grpc/status"
	"google.golang.org/grpc/test/bufconn"
	"google.golang.org/protobuf/types/known/emptypb"
	"google.golang.org/protobuf/types/known/wrapperspb"
)

const (
	printRPC       = "/print.v1.Printer/Print"
	approvedCopies = 100 // 只处理校刊印单 P42，每次实验单独运行。
)

type printer struct {
	checked atomic.Bool
	entered atomic.Bool
	jobs    atomic.Int32
}

// 身份来自 TLS 验证过的客户端证书。这里只接受恰好一个 URI SAN。
func caller(ctx context.Context) string {
	p, ok := peer.FromContext(ctx)
	if !ok {
		return ""
	}
	info, ok := p.AuthInfo.(credentials.TLSInfo)
	if !ok || len(info.State.VerifiedChains) == 0 {
		return ""
	}
	uris := info.State.VerifiedChains[0][0].URIs
	if len(uris) != 1 {
		return ""
	}
	return uris[0].String()
}

func (p *printer) authorize(ctx context.Context, req any, info *grpc.UnaryServerInfo, next grpc.UnaryHandler) (any, error) {
	p.checked.Store(true)
	if info.FullMethod != printRPC || caller(ctx) != publisherID {
		return nil, status.Error(codes.PermissionDenied, "无权打印")
	}
	return next(ctx, req)
}

func (p *printer) print(_ context.Context, req any) (any, error) {
	p.entered.Store(true)
	if req.(*wrapperspb.Int32Value).Value != approvedCopies {
		return nil, status.Error(codes.FailedPrecondition, "份数与印单 P42 批准值不符")
	}
	p.jobs.Add(1) // 仅计数，无实际打印。
	return &emptypb.Empty{}, nil
}

// 用标准 protobuf 消息手写单个 RPC 的分发，省去代码生成。
func register(s *grpc.Server, p *printer) {
	s.RegisterService(&grpc.ServiceDesc{
		ServiceName: "print.v1.Printer",
		HandlerType: (*interface{})(nil),
		Methods: []grpc.MethodDesc{{
			MethodName: "Print",
			Handler: func(srv any, ctx context.Context, decode func(any) error, intercept grpc.UnaryServerInterceptor) (any, error) {
				req := new(wrapperspb.Int32Value)
				if err := decode(req); err != nil {
					return nil, err
				}
				info := &grpc.UnaryServerInfo{Server: srv, FullMethod: printRPC}
				return intercept(ctx, req, info, p.print)
			},
		}},
	}, p)
}

// 直接观察服务端的握手结果。即使握手失败且 RPC 未到达，也有证据。
type observedTLS struct {
	credentials.TransportCredentials
	result chan bool
}

func (o observedTLS) ServerHandshake(c net.Conn) (net.Conn, credentials.AuthInfo, error) {
	conn, info, err := o.TransportCredentials.ServerHandshake(c)
	select {
	case o.result <- err == nil:
	default: // 忽略后续重连，避免阻塞。
	}
	return conn, info, err
}

type outcome struct {
	mtls, checked, entered bool
	jobs                   int32
	result                 string
}

func TestPrint(t *testing.T) {
	certs := issueCertificates(t)
	for _, tc := range []struct {
		name   string
		cert   *tls.Certificate
		copies int32
		want   outcome
	}{
		{"no_certificate", nil, 100, outcome{false, false, false, 0, "TLS拒绝"}},
		{"layout", &certs.layout, 100, outcome{true, true, false, 0, "PermissionDenied"}},
		{"publisher_over", &certs.publisher, 101, outcome{true, true, true, 0, "FailedPrecondition"}},
		{"publisher", &certs.publisher, 100, outcome{true, true, true, 1, "OK"}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			p := new(printer)
			listener := bufconn.Listen(1 << 20)
			serverTLS := observedTLS{credentials.NewTLS(&tls.Config{
				Certificates: []tls.Certificate{certs.server},
				ClientCAs:    certs.roots,
				ClientAuth:   tls.RequireAndVerifyClientCert,
				MinVersion:   tls.VersionTLS13,
			}), make(chan bool, 1)}
			s := grpc.NewServer(grpc.Creds(serverTLS), grpc.UnaryInterceptor(p.authorize))
			register(s, p)
			go s.Serve(listener)
			defer s.Stop()

			client := &tls.Config{RootCAs: certs.roots, ServerName: host, MinVersion: tls.VersionTLS13}
			if tc.cert != nil {
				client.Certificates = []tls.Certificate{*tc.cert}
			}
			cc, err := grpc.NewClient("passthrough:///"+host,
				grpc.WithTransportCredentials(credentials.NewTLS(client)),
				grpc.WithContextDialer(func(ctx context.Context, _ string) (net.Conn, error) {
					return listener.DialContext(ctx)
				}),
			)
			if err != nil {
				t.Fatal(err)
			}
			defer cc.Close()

			ctx, cancel := context.WithTimeout(t.Context(), 5*time.Second)
			defer cancel()
			err = cc.Invoke(ctx, printRPC, wrapperspb.Int32(tc.copies), &emptypb.Empty{})
			var ok bool
			select {
			case ok = <-serverTLS.result:
			case <-ctx.Done():
				t.Fatal("未观测到服务端握手结果")
			}
			result := status.Code(err).String()
			if !ok {
				if err == nil {
					t.Fatal("服务端握手失败，客户端却收到成功响应")
				}
				result = "TLS拒绝" // 不依赖具体客户端错误。
			}
			got := outcome{ok, p.checked.Load(), p.entered.Load(), p.jobs.Load(), result}
			t.Logf("P42 份数=%d mTLS=%t 进入授权=%t 进入业务=%t 新增任务=%d 结果=%s",
				tc.copies, got.mtls, got.checked, got.entered, got.jobs, got.result)
			if got != tc.want {
				t.Fatalf("got %+v, want %+v (err=%v)", got, tc.want, err)
			}
		})
	}
}

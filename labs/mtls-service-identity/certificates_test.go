package printer

import (
	"crypto/ed25519"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"math/big"
	"net/url"
	"testing"
	"time"
)

const (
	host        = "printer.svc.test"
	publisherID = "spiffe://example.test/app/publisher"
	layoutID    = "spiffe://example.test/app/layout"
)

type certificates struct {
	roots                     *x509.CertPool
	server, publisher, layout tls.Certificate
}

// 每次运行重新生成教学用 CA 和三对密钥，不写磁盘。
func issueCertificates(t *testing.T) certificates {
	t.Helper()
	now := time.Now()
	template := func(serial int64) *x509.Certificate {
		return &x509.Certificate{
			SerialNumber: big.NewInt(serial),
			NotBefore:    now.Add(-time.Minute), NotAfter: now.Add(time.Hour),
			KeyUsage: x509.KeyUsageDigitalSignature,
		}
	}
	newKey := func() ed25519.PrivateKey {
		_, key, err := ed25519.GenerateKey(rand.Reader)
		if err != nil {
			t.Fatal(err)
		}
		return key
	}
	ca, caKey := template(1), newKey()
	ca.Subject = pkix.Name{CommonName: "School Magazine Lab CA"}
	ca.IsCA, ca.BasicConstraintsValid, ca.KeyUsage = true, true, x509.KeyUsageCertSign
	sign := func(leaf *x509.Certificate, key ed25519.PrivateKey) tls.Certificate {
		der, err := x509.CreateCertificate(rand.Reader, leaf, ca, key.Public(), caKey)
		if err != nil {
			t.Fatal(err)
		}
		return tls.Certificate{Certificate: [][]byte{der}, PrivateKey: key}
	}
	root, err := x509.ParseCertificate(sign(ca, caKey).Certificate[0])
	if err != nil {
		t.Fatal(err)
	}
	roots := x509.NewCertPool()
	roots.AddCert(root)

	server := template(2)
	server.DNSNames = []string{host}
	server.ExtKeyUsage = []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}
	client := func(serial int64, id string) tls.Certificate {
		uri, err := url.Parse(id)
		if err != nil {
			t.Fatal(err)
		}
		leaf := template(serial)
		leaf.URIs = []*url.URL{uri}
		leaf.ExtKeyUsage = []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth}
		return sign(leaf, newKey())
	}
	return certificates{roots, sign(server, newKey()), client(3, publisherID), client(4, layoutID)}
}

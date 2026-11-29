package featureplatform

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/wilebeast/local-platform-lab/app/risk-control-service/internal/risk"
)

func TestChrononFeaturesDriveExistingFactorAndCELRuntime(t *testing.T) {
	outflow := 95000
	requests := 0
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		requests++
		if r.URL.Path != "/v1/features/read" || r.Method != http.MethodPost {
			t.Errorf("unexpected feature request: %s %s", r.Method, r.URL.Path)
		}
		var request struct {
			RequestID string `json:"request_id"`
		}
		if err := json.NewDecoder(r.Body).Decode(&request); err != nil {
			t.Error(err)
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = fmt.Fprintf(w, `{"snapshots":[{
			"feature_set_key":"subject_fund_activity_24h","feature_set_version":1,
			"subject":{"Type":"organization","Keys":{"subject_id":"org-chronon-coach","currency":"USD"}},
			"as_of":"2026-11-29T00:00:00Z","computed_at":"2026-11-29T00:01:00Z",
			"source_run_id":"chronon-coach-001","content_fingerprint":"fixture-fingerprint",
			"quality_status":"passed",
			"value_types":{"inflow_minor":"int","outflow_minor":"int"},
			"values":{"inflow_minor":100000,"outflow_minor":%d}
		}]} `, outflow)
	}))
	defer server.Close()
	reader, err := NewChrononFeatureReader(server.URL, server.Client())
	if err != nil {
		t.Fatal(err)
	}
	rows, err := reader.ReadLatestBefore(context.Background(), SnapshotReadRequest{
		RequestID: "coach-001", FeatureSetKey: "subject_fund_activity_24h", FeatureSetVersion: 1,
		Subjects:    []Subject{{Type: "organization", Keys: map[string]string{"subject_id": "org-chronon-coach", "currency": "USD"}}},
		FeatureKeys: []string{"inflow_minor", "outflow_minor"},
		Cutoff:      time.Date(2026, 11, 29, 0, 0, 0, 0, time.UTC),
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(rows) != 1 || rows[0].Values["inflow_minor"] != int64(100000) || rows[0].Values["outflow_minor"] != int64(95000) {
		t.Fatalf("Chronon integer feature contract lost: %+v", rows)
	}
	definitions := []risk.FactorDefinition{
		{Key: "inflow_minor_24h", Type: risk.FactorTypeFeature, ValueType: risk.FactorValueTypeInt, FeatureSetKey: "subject_fund_activity_24h", FeatureSetVersion: 1, FeatureKey: "inflow_minor"},
		{Key: "outflow_minor_24h", Type: risk.FactorTypeFeature, ValueType: risk.FactorValueTypeInt, FeatureSetKey: "subject_fund_activity_24h", FeatureSetVersion: 1, FeatureKey: "outflow_minor"},
		{Key: "outflow_ratio_24h", Type: risk.FactorTypeExpression, ValueType: risk.FactorValueTypeDouble, Expression: "double(outflow_minor_24h)/double(inflow_minor_24h)"},
	}
	catalog := staticFeatureCatalog{definitions: []ServingFeatureDefinition{
		{Ref: FeatureRef{FeatureSetKey: "subject_fund_activity_24h", FeatureSetVersion: 1, FeatureKey: "inflow_minor"}, ValueType: "int", MaxAge: time.Minute},
		{Ref: FeatureRef{FeatureSetKey: "subject_fund_activity_24h", FeatureSetVersion: 1, FeatureKey: "outflow_minor"}, ValueType: "int", MaxAge: time.Minute},
	}}
	plan, err := LoadFeatureFetchPlan(context.Background(), catalog, definitions)
	if err != nil {
		t.Fatal(err)
	}
	provider, err := NewFeatureFactorProvider(plan)
	if err != nil {
		t.Fatal(err)
	}
	policy, err := risk.CompilePolicySnapshotWithProviders(risk.ExecutablePolicyDefinition{
		PolicyKey: "chronon_coach", Version: 1, DefaultDecision: risk.DecisionTemplate{Decision: "pass"},
		Strategies: []risk.ExecutableStrategyDefinition{{StrategyKey: "rapid_outflow", Priority: 1,
			Rule:   risk.CELRule{RuleKey: "rapid_outflow", Version: 1, Expression: "inflow_minor_24h >= 50000 && outflow_ratio_24h >= 0.90"},
			Effect: risk.StrategyEffect{Decision: risk.DecisionTemplate{Decision: "block"}},
		}},
	}, definitions, risk.NewRPCFactorAdapterRegistry(), []risk.FactorProvider{provider})
	if err != nil {
		t.Fatal(err)
	}
	serving := NewServingService(catalog, reader, NewAllowListFeatureAuthorizer(map[string][]string{"coach": {"subject_fund_activity_24h"}}))
	runtime, err := NewFeaturePolicyRuntime(policy, plan, serving)
	if err != nil {
		t.Fatal(err)
	}
	request := FeaturePolicyEvaluationRequest{Principal: "coach", RequestID: "coach-002", Subject: rows[0].Subject, Cutoff: rows[0].AsOf}
	blocked, err := runtime.EvaluateLatestBefore(context.Background(), request)
	if err != nil {
		t.Fatal(err)
	}
	if blocked.Decision != "block" || blocked.Factors.Values()["outflow_ratio_24h"] != 0.95 {
		t.Fatalf("unexpected decision: %+v", blocked)
	}
	if requests != 2 {
		t.Fatalf("two feature fields must share one bridge request, requests=%d", requests)
	}
	evidence := blocked.Factors.Results()["inflow_minor_24h"].Evidence
	if evidence == nil || evidence.SourceRunID != "chronon-coach-001" || !evidence.SnapshotAsOf.Equal(rows[0].AsOf) {
		t.Fatalf("missing Chronon evidence: %+v", evidence)
	}
	outflow = 50000
	allowed, err := runtime.EvaluateLatestBefore(context.Background(), request)
	if err != nil {
		t.Fatal(err)
	}
	if allowed.Decision != "pass" || allowed.Factors.Values()["outflow_ratio_24h"] != 0.5 {
		t.Fatalf("unexpected updated decision: %+v", allowed)
	}
}

func TestChrononReaderRejectsInvalidSnapshotsAndPreservesLargeIntegers(t *testing.T) {
	const valid = `{"snapshots":[{"feature_set_key":"subject_fund_activity_24h","feature_set_version":1,"subject":{"Type":"organization","Keys":{"subject_id":"org-chronon-coach","currency":"USD"}},"as_of":"2026-11-29T00:00:00Z","computed_at":"2026-11-29T01:00:00Z","source_run_id":"run-1","content_fingerprint":"fingerprint-1","quality_status":"passed","value_types":{"inflow_minor":"int"},"values":{"inflow_minor":9007199254740993}}]}`
	for _, tc := range []struct {
		name, body string
		status     int
		wantError  bool
	}{
		{"integer_above_float_precision", valid, 200, false},
		{"fractional_amount", strings.ReplaceAll(valid, "9007199254740993", "1.5"), 200, true},
		{"future_snapshot", strings.Replace(valid, `"as_of":"2026-11-29T00:00:00Z"`, `"as_of":"2026-11-29T00:01:00Z"`, 1), 200, true},
		{"wrong_subject", strings.ReplaceAll(valid, "org-chronon-coach", "other-org"), 200, true},
		{"missing_source_run", strings.ReplaceAll(valid, `"run-1"`, `""`), 200, true},
		{"backend_unavailable", `{"error":"unavailable"}`, 503, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				w.WriteHeader(tc.status)
				_, _ = w.Write([]byte(tc.body))
			}))
			defer server.Close()
			reader, err := NewChrononFeatureReader(server.URL, server.Client())
			if err != nil {
				t.Fatal(err)
			}
			rows, err := reader.ReadLatestBefore(context.Background(), SnapshotReadRequest{RequestID: "test", FeatureSetKey: "subject_fund_activity_24h", FeatureSetVersion: 1,
				FeatureKeys: []string{"inflow_minor"}, Subjects: []Subject{{Type: "organization", Keys: map[string]string{"subject_id": "org-chronon-coach", "currency": "USD"}}}, Cutoff: time.Date(2026, 11, 29, 0, 0, 0, 0, time.UTC)})
			if (err != nil) != tc.wantError {
				t.Fatalf("error=%v, wantError=%v", err, tc.wantError)
			}
			if !tc.wantError && (len(rows) != 1 || rows[0].Values["inflow_minor"] != int64(9007199254740993)) {
				t.Fatalf("integer precision lost: %+v", rows)
			}
		})
	}
}

func TestChrononOnlineReaderDoesNotPretendToProvideHistory(t *testing.T) {
	reader, err := NewChrononFeatureReader("http://127.0.0.1:18087", nil)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := reader.ReadAt(context.Background(), SnapshotReadRequest{}); err == nil {
		t.Fatal("latest KV cannot serve arbitrary historical snapshots")
	}
}

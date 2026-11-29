// risk-chronon-coach runs the existing Feature Factor / CEL pipeline against
// a real local Chronon Fetcher bridge. It executes no financial actions.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"net/http"
	"os"
	"strings"
	"time"

	"github.com/wilebeast/local-platform-lab/app/risk-control-service/internal/featureplatform"
	"github.com/wilebeast/local-platform-lab/app/risk-control-service/internal/risk"
)

type coachCatalog struct {
	definitions []featureplatform.ServingFeatureDefinition
}

func (c coachCatalog) ResolveFeatures(_ context.Context, refs []featureplatform.FeatureRef) ([]featureplatform.ServingFeatureDefinition, error) {
	var found []featureplatform.ServingFeatureDefinition
	for _, ref := range refs {
		matched := false
		for _, definition := range c.definitions {
			if definition.Ref.FeatureSetKey == ref.FeatureSetKey && definition.Ref.FeatureSetVersion == ref.FeatureSetVersion && definition.Ref.FeatureKey == ref.FeatureKey {
				found = append(found, definition)
				matched = true
				break
			}
		}
		if !matched {
			return nil, fmt.Errorf("unregistered coach feature: %+v", ref)
		}
	}
	return found, nil
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
func run() error {
	endpoint := flag.String("endpoint", "http://127.0.0.1:18087", "local Chronon bridge")
	subject := flag.String("subject", "org-chronon-coach", "organization identifier")
	cutoffText := flag.String("cutoff", "2026-11-29T00:00:00Z", "business-time upper bound, RFC3339")
	ruleFile := flag.String("rule-file", "../../labs/chronon-risk/rapid_outflow.cel", "CEL rule file")
	flag.Parse()
	cutoff, err := time.Parse(time.RFC3339, *cutoffText)
	if err != nil {
		return err
	}
	rule, err := os.ReadFile(*ruleFile)
	if err != nil {
		return err
	}
	const setKey = "subject_fund_activity_24h"
	factors := []risk.FactorDefinition{
		{Key: "inflow_minor_24h", Type: risk.FactorTypeFeature, ValueType: risk.FactorValueTypeInt, FeatureSetKey: setKey, FeatureSetVersion: 1, FeatureKey: "inflow_minor"},
		{Key: "outflow_minor_24h", Type: risk.FactorTypeFeature, ValueType: risk.FactorValueTypeInt, FeatureSetKey: setKey, FeatureSetVersion: 1, FeatureKey: "outflow_minor"},
		{Key: "outflow_ratio_24h", Type: risk.FactorTypeExpression, ValueType: risk.FactorValueTypeDouble, Expression: "double(outflow_minor_24h) / double(inflow_minor_24h)"},
	}
	catalog := coachCatalog{definitions: []featureplatform.ServingFeatureDefinition{
		{Ref: featureplatform.FeatureRef{FeatureSetKey: setKey, FeatureSetVersion: 1, FeatureKey: "inflow_minor"}, ValueType: "int", MaxAge: time.Minute},
		{Ref: featureplatform.FeatureRef{FeatureSetKey: setKey, FeatureSetVersion: 1, FeatureKey: "outflow_minor"}, ValueType: "int", MaxAge: time.Minute},
	}}
	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	defer cancel()
	plan, err := featureplatform.LoadFeatureFetchPlan(ctx, catalog, factors)
	if err != nil {
		return err
	}
	provider, err := featureplatform.NewFeatureFactorProvider(plan)
	if err != nil {
		return err
	}
	policy, err := risk.CompilePolicySnapshotWithProviders(risk.ExecutablePolicyDefinition{
		PolicyKey: "chronon_withdrawal_coach", Version: 1, DefaultDecision: risk.DecisionTemplate{Decision: "pass"},
		Strategies: []risk.ExecutableStrategyDefinition{{StrategyKey: "block_rapid_outflow", Priority: 100,
			Rule:   risk.CELRule{RuleKey: "rapid_outflow", Version: 1, Expression: strings.TrimSpace(string(rule))},
			Effect: risk.StrategyEffect{Decision: risk.DecisionTemplate{Decision: "block", ReasonCodes: []string{"rapid_outflow"}}},
		}},
	}, factors, risk.NewRPCFactorAdapterRegistry(), []risk.FactorProvider{provider})
	if err != nil {
		return err
	}
	reader, err := featureplatform.NewChrononFeatureReader(*endpoint, &http.Client{Timeout: 80 * time.Second})
	if err != nil {
		return err
	}
	serving := featureplatform.NewServingService(catalog, reader, featureplatform.NewAllowListFeatureAuthorizer(map[string][]string{"chronon-coach": {setKey}}))
	runtime, err := featureplatform.NewFeaturePolicyRuntime(policy, plan, serving)
	if err != nil {
		return err
	}
	start := time.Now()
	evaluation, err := runtime.EvaluateLatestBefore(ctx, featureplatform.FeaturePolicyEvaluationRequest{
		Principal: "chronon-coach", RequestID: fmt.Sprintf("chronon-coach-%d", time.Now().UnixNano()),
		Subject: featureplatform.Subject{Type: "organization", Keys: map[string]string{"subject_id": *subject, "currency": "USD"}}, Cutoff: cutoff,
	})
	if err != nil {
		return err
	}
	encoder := json.NewEncoder(os.Stdout)
	encoder.SetIndent("", "  ")
	return encoder.Encode(map[string]any{"policy_key": evaluation.PolicyKey, "decision": evaluation.Decision, "reason_codes": evaluation.ReasonCodes, "rule": strings.TrimSpace(string(rule)), "factor_definitions": factors, "factor_results": evaluation.Factors.Results(), "duration_ms": time.Since(start).Milliseconds()})
}

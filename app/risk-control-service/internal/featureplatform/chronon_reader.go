package featureplatform

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"time"
)

// ChrononFeatureReader adapts the local Chronon Fetcher bridge to the existing
// serving contract. The bridge owns Chronon-specific feature names and KV access.
type ChrononFeatureReader struct {
	endpoint string
	client   *http.Client
}

func NewChrononFeatureReader(endpoint string, client *http.Client) (*ChrononFeatureReader, error) {
	u, err := url.Parse(endpoint)
	if err != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Host == "" || u.User != nil {
		return nil, fmt.Errorf("valid Chronon bridge HTTP endpoint is required")
	}
	if client == nil {
		client = &http.Client{Timeout: 60 * time.Second}
	}
	return &ChrononFeatureReader{endpoint: strings.TrimRight(endpoint, "/"), client: client}, nil
}

func (r *ChrononFeatureReader) ReadLatestBefore(ctx context.Context, request SnapshotReadRequest) ([]FeatureSnapshot, error) {
	if request.RequestID == "" || request.FeatureSetKey == "" || request.FeatureSetVersion <= 0 || request.Cutoff.IsZero() || len(request.Subjects) == 0 {
		return nil, fmt.Errorf("request, feature reference, subjects and cutoff are required")
	}
	body, err := json.Marshal(struct {
		RequestID         string    `json:"request_id"`
		FeatureSetKey     string    `json:"feature_set_key"`
		FeatureSetVersion int       `json:"feature_set_version"`
		FeatureKeys       []string  `json:"feature_keys"`
		Subjects          []Subject `json:"subjects"`
		Cutoff            time.Time `json:"cutoff"`
	}{request.RequestID, request.FeatureSetKey, request.FeatureSetVersion, request.FeatureKeys, request.Subjects, request.Cutoff})
	if err != nil {
		return nil, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, r.endpoint+"/v1/features/read", bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := r.client.Do(req)
	if err != nil {
		return nil, fmt.Errorf("read Chronon features: %w", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("Chronon bridge returned HTTP %d", resp.StatusCode)
	}
	var wire struct {
		Snapshots []struct {
			FeatureSetKey      string            `json:"feature_set_key"`
			FeatureSetVersion  int               `json:"feature_set_version"`
			Subject            Subject           `json:"subject"`
			AsOf               time.Time         `json:"as_of"`
			ComputedAt         time.Time         `json:"computed_at"`
			SourceRunID        string            `json:"source_run_id"`
			ContentFingerprint string            `json:"content_fingerprint"`
			QualityStatus      string            `json:"quality_status"`
			ValueTypes         map[string]string `json:"value_types"`
			Values             map[string]any    `json:"values"`
		} `json:"snapshots"`
	}
	decoder := json.NewDecoder(io.LimitReader(resp.Body, 1<<20))
	decoder.UseNumber()
	if err := decoder.Decode(&wire); err != nil {
		return nil, fmt.Errorf("decode Chronon features: %w", err)
	}
	rows := make([]FeatureSnapshot, 0, len(wire.Snapshots))
	seen := make(map[string]bool)
	for _, row := range wire.Snapshots {
		identity := subjectIdentity(row.Subject)
		wanted := false
		for _, subject := range request.Subjects {
			if subjectIdentity(subject) == identity {
				wanted = true
			}
		}
		if !wanted || row.FeatureSetKey != request.FeatureSetKey || row.FeatureSetVersion != request.FeatureSetVersion || seen[identity] {
			return nil, fmt.Errorf("Chronon bridge returned an unexpected or duplicate feature identity")
		}
		seen[identity] = true
		if row.AsOf.IsZero() || row.AsOf.After(request.Cutoff) || row.ComputedAt.IsZero() || row.SourceRunID == "" || row.ContentFingerprint == "" {
			return nil, fmt.Errorf("Chronon snapshot has missing evidence or exceeds cutoff")
		}
		values := make(map[string]any, len(row.Values))
		for key, value := range row.Values {
			converted, err := chrononTypedValue(value, row.ValueTypes[key])
			if err != nil {
				return nil, fmt.Errorf("Chronon feature %q: %w", key, err)
			}
			values[key] = converted
		}
		rows = append(rows, FeatureSnapshot{FeatureSetKey: row.FeatureSetKey, FeatureSetVersion: row.FeatureSetVersion, Subject: row.Subject, AsOf: row.AsOf, ComputedAt: row.ComputedAt, SourceRunID: row.SourceRunID, ContentFingerprint: row.ContentFingerprint, QualityStatus: row.QualityStatus, Values: values})
	}
	return rows, nil
}

// Latest KV values cannot answer arbitrary historical queries. Historical
// replay must use a separate retained history reader or a Chronon Join backfill.
func (*ChrononFeatureReader) ReadAt(context.Context, SnapshotReadRequest) ([]FeatureSnapshot, error) {
	return nil, fmt.Errorf("Chronon coach online bridge does not provide historical ReadAt; use Join backfill")
}

func chrononTypedValue(value any, valueType string) (any, error) {
	switch valueType {
	case "int":
		if number, ok := value.(json.Number); ok {
			return number.Int64()
		}
	case "double":
		if number, ok := value.(json.Number); ok {
			return number.Float64()
		}
	case "string":
		if v, ok := value.(string); ok {
			return v, nil
		}
	case "bool":
		if v, ok := value.(bool); ok {
			return v, nil
		}
	}
	return nil, fmt.Errorf("value %T does not match declared type %q", value, valueType)
}

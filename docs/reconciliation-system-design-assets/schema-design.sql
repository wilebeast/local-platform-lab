-- PostgreSQL teaching design; not an applied migration or a production schema.
-- Scope: one-to-one provider collections versus local payment facts.
-- Nine responsibility groups, ten tables (case state and case events are separate).
-- Required identifiers use explicit empty defaults plus CHECK: omitted input fails.
-- Empty optional identifiers and -infinity timestamps mean "not yet supplied/occurred",
-- not verified evidence. JSON shape, size and authorization require application checks.
-- DDL alone does not implement leasing, atomic publication, approvals or replay isolation.

CREATE TABLE recon_contract_versions (
    contract_key TEXT NOT NULL DEFAULT '' CHECK (contract_key <> ''),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version > 0),
    definition JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(definition) = 'object'),
    content_digest TEXT NOT NULL DEFAULT '' CHECK (content_digest ~ '^[0-9a-f]{64}$'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (contract_key, version)
);

CREATE TABLE recon_snapshots (
    snapshot_id TEXT PRIMARY KEY DEFAULT '' CHECK (snapshot_id <> ''),
    source_key TEXT NOT NULL DEFAULT '' CHECK (source_key <> ''),
    scope JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(scope) = 'object'),
    parser_version TEXT NOT NULL DEFAULT '' CHECK (parser_version <> ''),
    raw_manifest_ref TEXT NOT NULL DEFAULT '',
    facts_ref TEXT NOT NULL DEFAULT '',
    facts_digest TEXT NOT NULL DEFAULT '',
    record_count BIGINT NOT NULL DEFAULT 0 CHECK (record_count >= 0),
    control_totals JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(control_totals) = 'object'),
    observed_through TIMESTAMPTZ NOT NULL DEFAULT '-infinity',
    status TEXT NOT NULL DEFAULT 'building' CHECK (status IN ('building', 'ready', 'invalid')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (status <> 'ready' OR (
        raw_manifest_ref <> '' AND facts_ref <> '' AND
        facts_digest ~ '^[0-9a-f]{64}$' AND observed_through > '-infinity'::timestamptz
    ))
);

CREATE TABLE recon_payment_facts (
    snapshot_id TEXT NOT NULL DEFAULT '' REFERENCES recon_snapshots(snapshot_id),
    match_key TEXT NOT NULL DEFAULT '' CHECK (match_key <> ''),
    source_row_id TEXT NOT NULL DEFAULT '' CHECK (source_row_id <> ''),
    amount_minor BIGINT NOT NULL DEFAULT 0 CHECK (amount_minor > 0),
    currency TEXT NOT NULL DEFAULT '' CHECK (currency ~ '^[A-Z]{3}$'),
    state TEXT NOT NULL DEFAULT '' CHECK (state IN ('pending', 'succeeded', 'failed_final')),
    merchant_id TEXT NOT NULL DEFAULT '' CHECK (merchant_id <> ''),
    evidence_ref TEXT NOT NULL DEFAULT '' CHECK (evidence_ref <> ''),
    PRIMARY KEY (snapshot_id, match_key),
    UNIQUE (snapshot_id, source_row_id)
);

CREATE TABLE recon_runs (
    run_id TEXT PRIMARY KEY DEFAULT '' CHECK (run_id <> ''),
    contract_key TEXT NOT NULL DEFAULT '',
    contract_version BIGINT NOT NULL DEFAULT 0,
    left_snapshot_id TEXT NOT NULL DEFAULT '' REFERENCES recon_snapshots(snapshot_id),
    right_snapshot_id TEXT NOT NULL DEFAULT '' REFERENCES recon_snapshots(snapshot_id),
    mode TEXT NOT NULL DEFAULT '' CHECK (mode IN ('live', 'replay')),
    input_fingerprint TEXT NOT NULL DEFAULT '' CHECK (input_fingerprint ~ '^[0-9a-f]{64}$'),
    partition_algorithm TEXT NOT NULL DEFAULT '' CHECK (partition_algorithm = 'sha256_first8_big_endian_v1'),
    partition_count INTEGER NOT NULL DEFAULT 0 CHECK (partition_count > 0),
    execution_status TEXT NOT NULL DEFAULT 'queued'
        CHECK (execution_status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
    reconciliation_status TEXT NOT NULL DEFAULT 'undetermined'
        CHECK (reconciliation_status IN ('undetermined', 'matched', 'differences_found')),
    left_count BIGINT NOT NULL DEFAULT 0 CHECK (left_count >= 0),
    right_count BIGINT NOT NULL DEFAULT 0 CHECK (right_count >= 0),
    both_count BIGINT NOT NULL DEFAULT 0 CHECK (both_count >= 0),
    matched_count BIGINT NOT NULL DEFAULT 0 CHECK (matched_count >= 0),
    mismatch_count BIGINT NOT NULL DEFAULT 0 CHECK (mismatch_count >= 0),
    missing_left_count BIGINT NOT NULL DEFAULT 0 CHECK (missing_left_count >= 0),
    missing_right_count BIGINT NOT NULL DEFAULT 0 CHECK (missing_right_count >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (contract_key, contract_version) REFERENCES recon_contract_versions(contract_key, version),
    CHECK (left_snapshot_id <> right_snapshot_id),
    CHECK ((execution_status = 'succeeded') = (reconciliation_status <> 'undetermined')),
    CHECK (execution_status <> 'succeeded' OR (
        left_count = both_count + missing_right_count AND
        right_count = both_count + missing_left_count AND
        both_count = matched_count + mismatch_count AND
        ((reconciliation_status = 'matched') =
            (mismatch_count = 0 AND missing_left_count = 0 AND missing_right_count = 0))
    ))
);

CREATE TABLE recon_partition_tasks (
    run_id TEXT NOT NULL DEFAULT '' REFERENCES recon_runs(run_id),
    partition_no INTEGER NOT NULL DEFAULT -1 CHECK (partition_no >= 0),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    claim_token BIGINT NOT NULL DEFAULT 0 CHECK (claim_token >= 0),
    lease_until TIMESTAMPTZ NOT NULL DEFAULT '-infinity',
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    result_digest TEXT NOT NULL DEFAULT '',
    left_count BIGINT NOT NULL DEFAULT 0 CHECK (left_count >= 0),
    right_count BIGINT NOT NULL DEFAULT 0 CHECK (right_count >= 0),
    both_count BIGINT NOT NULL DEFAULT 0 CHECK (both_count >= 0),
    matched_count BIGINT NOT NULL DEFAULT 0 CHECK (matched_count >= 0),
    mismatch_count BIGINT NOT NULL DEFAULT 0 CHECK (mismatch_count >= 0),
    missing_left_count BIGINT NOT NULL DEFAULT 0 CHECK (missing_left_count >= 0),
    missing_right_count BIGINT NOT NULL DEFAULT 0 CHECK (missing_right_count >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, partition_no),
    CHECK (status <> 'running' OR (claim_token > 0 AND lease_until > '-infinity'::timestamptz)),
    CHECK (status <> 'completed' OR (
        result_digest ~ '^[0-9a-f]{64}$' AND
        left_count = both_count + missing_right_count AND
        right_count = both_count + missing_left_count AND
        both_count = matched_count + mismatch_count
    ))
);
CREATE INDEX recon_tasks_claim_idx ON recon_partition_tasks (status, lease_until, run_id, partition_no);

CREATE TABLE recon_observations (
    run_id TEXT NOT NULL DEFAULT '',
    partition_no INTEGER NOT NULL DEFAULT -1,
    match_key TEXT NOT NULL DEFAULT '' CHECK (match_key <> ''),
    outcome TEXT NOT NULL DEFAULT '' CHECK (outcome IN ('matched', 'mismatch', 'missing_left', 'missing_right')),
    reason_codes JSONB NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(reason_codes) = 'array'),
    evidence JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(evidence) = 'object'),
    problem_key TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, match_key),
    FOREIGN KEY (run_id, partition_no) REFERENCES recon_partition_tasks(run_id, partition_no),
    CHECK ((outcome = 'matched') = (jsonb_array_length(reason_codes) = 0)),
    CHECK (outcome = 'matched' OR problem_key <> '')
);
-- problem_key is a logical association, not a foreign key: replay may produce
-- observations without creating or modifying a live case.
CREATE INDEX recon_observations_problem_idx ON recon_observations (problem_key, created_at);

CREATE TABLE recon_cases (
    case_id TEXT PRIMARY KEY DEFAULT '' CHECK (case_id <> ''),
    problem_key TEXT NOT NULL DEFAULT '' UNIQUE CHECK (problem_key <> ''),
    status TEXT NOT NULL DEFAULT 'awaiting_evidence'
        CHECK (status IN ('awaiting_evidence', 'investigating', 'repair_planned', 'executing', 'verifying', 'resolved')),
    revision BIGINT NOT NULL DEFAULT 1 CHECK (revision > 0),
    owner_id TEXT NOT NULL DEFAULT '',
    due_at TIMESTAMPTZ NOT NULL DEFAULT 'infinity',
    closure_reason TEXT NOT NULL DEFAULT '',
    verification_ref TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (status <> 'resolved' OR (closure_reason <> '' AND verification_ref <> ''))
);
CREATE INDEX recon_cases_work_idx ON recon_cases (status, owner_id, due_at, case_id);

CREATE TABLE recon_case_events (
    case_id TEXT NOT NULL DEFAULT '' REFERENCES recon_cases(case_id),
    revision BIGINT NOT NULL DEFAULT 0 CHECK (revision > 0),
    from_status TEXT NOT NULL DEFAULT '', -- empty only for the creation event
    to_status TEXT NOT NULL DEFAULT '' CHECK (to_status <> ''),
    actor_id TEXT NOT NULL DEFAULT '' CHECK (actor_id <> ''),
    reason TEXT NOT NULL DEFAULT '' CHECK (reason <> ''),
    evidence_ref TEXT NOT NULL DEFAULT '' CHECK (evidence_ref <> ''),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (case_id, revision)
);

CREATE TABLE recon_repair_commands (
    command_id TEXT PRIMARY KEY DEFAULT '' CHECK (command_id <> ''),
    case_id TEXT NOT NULL DEFAULT '' REFERENCES recon_cases(case_id),
    case_revision BIGINT NOT NULL DEFAULT 0 CHECK (case_revision > 0),
    business_request_id TEXT NOT NULL DEFAULT '' CHECK (business_request_id <> ''),
    target_service TEXT NOT NULL DEFAULT '' CHECK (target_service <> ''),
    action TEXT NOT NULL DEFAULT '' CHECK (action IN ('restore_posting', 'requery_operation')),
    payload JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(payload) = 'object'),
    payload_digest TEXT NOT NULL DEFAULT '' CHECK (payload_digest ~ '^[0-9a-f]{64}$'),
    status TEXT NOT NULL DEFAULT 'proposed'
        CHECK (status IN ('proposed', 'approved', 'processing', 'unknown', 'succeeded', 'failed')),
    requested_by TEXT NOT NULL DEFAULT '' CHECK (requested_by <> ''),
    approved_by TEXT NOT NULL DEFAULT '',
    approved_at TIMESTAMPTZ NOT NULL DEFAULT '-infinity',
    business_execution_ref TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (target_service, action, business_request_id),
    CHECK (status = 'proposed' OR (
        approved_by <> '' AND approved_by <> requested_by AND
        approved_at > '-infinity'::timestamptz
    ))
);

CREATE TABLE recon_outbox (
    event_id TEXT PRIMARY KEY DEFAULT '' CHECK (event_id <> ''),
    command_id TEXT NOT NULL DEFAULT '' REFERENCES recon_repair_commands(command_id),
    event_type TEXT NOT NULL DEFAULT '' CHECK (event_type = 'repair_command_approved'),
    payload JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(payload) = 'object'),
    delivery_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (delivery_status IN ('pending', 'processing', 'delivered')),
    claim_token BIGINT NOT NULL DEFAULT 0 CHECK (claim_token >= 0),
    lease_until TIMESTAMPTZ NOT NULL DEFAULT '-infinity',
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (command_id, event_type)
);
CREATE INDEX recon_outbox_dispatch_idx ON recon_outbox (delivery_status, next_attempt_at, event_id);

-- Minimal database protections for immutable evidence. These do not validate
-- source authenticity, JSON semantics or a worker's ownership at commit time.
CREATE FUNCTION recon_reject_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'immutable reconciliation record: %', TG_TABLE_NAME;
END;
$$;
CREATE TRIGGER recon_contract_immutable BEFORE UPDATE OR DELETE ON recon_contract_versions
    FOR EACH ROW EXECUTE FUNCTION recon_reject_mutation();
CREATE TRIGGER recon_observation_immutable BEFORE UPDATE OR DELETE ON recon_observations
    FOR EACH ROW EXECUTE FUNCTION recon_reject_mutation();
CREATE TRIGGER recon_case_event_immutable BEFORE UPDATE OR DELETE ON recon_case_events
    FOR EACH ROW EXECUTE FUNCTION recon_reject_mutation();

CREATE FUNCTION recon_guard_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'ready' THEN
        RAISE EXCEPTION 'ready snapshot is immutable';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER recon_snapshot_immutable BEFORE UPDATE OR DELETE ON recon_snapshots
    FOR EACH ROW EXECUTE FUNCTION recon_guard_snapshot();

CREATE FUNCTION recon_guard_fact_insert() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE snapshot_status TEXT;
BEGIN
    -- The same parent row lock serializes fact insertion with becoming ready.
    SELECT status INTO snapshot_status FROM recon_snapshots
        WHERE snapshot_id = NEW.snapshot_id FOR UPDATE;
    IF NOT FOUND OR snapshot_status <> 'building' THEN
        RAISE EXCEPTION 'facts may only be appended while snapshot is building';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER recon_fact_insert_guard BEFORE INSERT ON recon_payment_facts
    FOR EACH ROW EXECUTE FUNCTION recon_guard_fact_insert();
CREATE TRIGGER recon_fact_immutable BEFORE UPDATE OR DELETE ON recon_payment_facts
    FOR EACH ROW EXECUTE FUNCTION recon_reject_mutation();

-- Application transaction obligations (not implemented by these triggers):
-- 1. Create Run plus every expected Task atomically; freeze semantic Run fields.
-- 2. Claim Task briefly; increment token. Compute outside database transaction.
-- 3. Commit locks Run then Task, checks status/token/lease and partition bounds,
--    inserts observations, result digest, counts and completed in one transaction.
-- 4. Finalize only after all expected partitions complete and conservation holds.
-- 5. Update Case revision and append CaseEvent in the same transaction.
-- 6. Approve immutable repair content and create Outbox in the same transaction.
-- 7. Replay role cannot mutate Cases, RepairCommands or repair Outbox.
-- 8. Target business service validates current facts and stable business identity.

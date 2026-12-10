-- Isolated PostgreSQL reference migration for S1.
CREATE SCHEMA data_lab;

CREATE TABLE data_lab.data_run (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset text NOT NULL CHECK (dataset <> ''),
    scope_key text NOT NULL CHECK (scope_key <> ''),
    run_key text NOT NULL CHECK (run_key <> ''),
    input_sha256 text NOT NULL CHECK (input_sha256 ~ '^[0-9a-f]{64}$'),
    status text NOT NULL DEFAULT 'registered'
        CHECK (status IN ('registered', 'running', 'validated', 'published')),
    fence bigint NOT NULL DEFAULT 0,
    leased_until timestamptz,
    published_generation bigint CHECK (published_generation > 0),
    result_ref text,
    result_sha256 text CHECK (result_sha256 ~ '^[0-9a-f]{64}$'),
    UNIQUE (dataset, scope_key, run_key),
    UNIQUE (dataset, scope_key, run_id)
);

CREATE TABLE data_lab.dataset_publication (
    dataset text NOT NULL,
    scope_key text NOT NULL,
    generation bigint NOT NULL CHECK (generation > 0),
    run_id bigint NOT NULL,
    published_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (dataset, scope_key),
    FOREIGN KEY (dataset, scope_key, run_id)
        REFERENCES data_lab.data_run (dataset, scope_key, run_id)
);

CREATE FUNCTION data_lab.register_run(
    p_dataset text, p_scope text, p_run_key text, p_input_sha text
) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE
    saved data_lab.data_run%ROWTYPE;
BEGIN
    INSERT INTO data_lab.data_run (dataset, scope_key, run_key, input_sha256)
    VALUES (p_dataset, p_scope, p_run_key, p_input_sha)
    ON CONFLICT (dataset, scope_key, run_key) DO NOTHING;

    SELECT * INTO STRICT saved FROM data_lab.data_run
     WHERE dataset = p_dataset AND scope_key = p_scope AND run_key = p_run_key;

    IF saved.input_sha256 IS DISTINCT FROM p_input_sha THEN
        RAISE EXCEPTION 'same run key has a different input fingerprint' USING ERRCODE = '22000';
    END IF;
    RETURN saved.run_id;
END;
$$;

CREATE FUNCTION data_lab.claim_run(
    p_run_id bigint, p_lease interval
) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE
    token bigint;
BEGIN
    IF p_lease IS NULL OR p_lease <= interval '0 seconds' THEN
        RAISE EXCEPTION 'positive lease required';
    END IF;
    UPDATE data_lab.data_run
       SET fence = fence + 1, status = 'running',
           leased_until = clock_timestamp() + p_lease,
           result_ref = NULL, result_sha256 = NULL
     WHERE run_id = p_run_id
       AND status <> 'published'
       AND (leased_until IS NULL OR leased_until <= clock_timestamp())
     RETURNING fence INTO token;
    RETURN token;
END;
$$;

CREATE FUNCTION data_lab.validate_run(
    p_run_id bigint, p_token bigint, p_result_ref text, p_result_sha text
) RETURNS boolean
LANGUAGE plpgsql AS $$
BEGIN
    IF p_result_ref IS NULL OR p_result_ref = '' OR p_result_sha IS NULL THEN
        RAISE EXCEPTION 'validated result requires a versioned reference and a checksum';
    END IF;
    UPDATE data_lab.data_run
       SET status = 'validated', result_ref = p_result_ref, result_sha256 = p_result_sha
     WHERE run_id = p_run_id AND fence = p_token AND leased_until > clock_timestamp()
       AND (
           status = 'running'
           OR (status = 'validated' AND result_ref = p_result_ref
               AND result_sha256 = p_result_sha)
       );
    RETURN FOUND;
END;
$$;

CREATE FUNCTION data_lab.publish_run(
    p_run_id bigint, p_token bigint, p_expected_generation bigint
) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE
    candidate data_lab.data_run%ROWTYPE;
    current_generation bigint;
BEGIN
    SELECT * INTO STRICT candidate FROM data_lab.data_run WHERE run_id = p_run_id FOR UPDATE;
    IF candidate.fence IS DISTINCT FROM p_token OR (p_expected_generation IS NULL OR p_expected_generation < 0) THEN
        RETURN NULL;
    END IF;

    IF candidate.status = 'published' THEN
        IF candidate.published_generation - 1 = p_expected_generation THEN
            RETURN candidate.published_generation;
        END IF;
        RETURN NULL;
    END IF;

    IF candidate.status <> 'validated' OR candidate.leased_until <= clock_timestamp() THEN
        RETURN NULL;
    END IF;

    IF p_expected_generation = 0 THEN
        INSERT INTO data_lab.dataset_publication (dataset, scope_key, generation, run_id)
        VALUES (candidate.dataset, candidate.scope_key, 1, p_run_id)
        ON CONFLICT (dataset, scope_key) DO NOTHING
        RETURNING generation INTO current_generation;
    ELSE
        UPDATE data_lab.dataset_publication
           SET generation = generation + 1, run_id = p_run_id, published_at = clock_timestamp()
         WHERE dataset = candidate.dataset AND scope_key = candidate.scope_key
           AND generation = p_expected_generation
        RETURNING generation INTO current_generation;
    END IF;

    IF current_generation IS NOT NULL THEN
        UPDATE data_lab.data_run
           SET status = 'published', leased_until = NULL, published_generation = current_generation
         WHERE run_id = p_run_id;
    END IF;
    RETURN current_generation;
END;
$$;

CREATE VIEW data_lab.current_dataset AS
SELECT p.dataset, p.scope_key, p.generation, p.run_id, p.published_at,
       r.result_ref, r.result_sha256
FROM data_lab.dataset_publication AS p
JOIN data_lab.data_run AS r USING (dataset, scope_key, run_id)
WHERE r.status = 'published';

DO $$
DECLARE
    first_run bigint;
    second_run bigint;
    concurrent_candidate bigint;
    first_token bigint;
    abandoned_token bigint;
    recovery_token bigint;
    published_generation bigint;
    replay_generation bigint;
    visible_run bigint;
BEGIN
    first_run := data_lab.register_run('withdrawal', 'demo', 'run-a', repeat('a', 64));
    IF data_lab.register_run('withdrawal', 'demo', 'run-a', repeat('a', 64)) IS DISTINCT FROM first_run THEN
        RAISE EXCEPTION 'same input must resume the same run';
    END IF;
    BEGIN
        PERFORM data_lab.register_run('withdrawal', 'demo', 'run-a', repeat('b', 64));
        RAISE EXCEPTION 'changed fingerprint was accepted';
    EXCEPTION WHEN data_exception THEN
        NULL;
    END;

    first_token := data_lab.claim_run(first_run, interval '1 minute');
    IF data_lab.claim_run(first_run, interval '1 minute') IS NOT NULL THEN
        RAISE EXCEPTION 'second worker claimed an active lease';
    END IF;
    IF data_lab.publish_run(first_run, first_token, 0) IS NOT NULL THEN
        RAISE EXCEPTION 'unvalidated result became visible';
    END IF;
    IF NOT data_lab.validate_run(first_run, first_token, 'fixture/run-a/v1', repeat('c', 64))
       OR data_lab.publish_run(first_run, first_token, 0) IS DISTINCT FROM 1::bigint THEN
        RAISE EXCEPTION 'first generation failed';
    END IF;

    second_run := data_lab.register_run('withdrawal', 'demo', 'run-b', repeat('b', 64));
    abandoned_token := data_lab.claim_run(second_run, interval '1 minute');
    IF NOT data_lab.validate_run(second_run, abandoned_token, 'fixture/run-b/v1', repeat('d', 64)) THEN
        RAISE EXCEPTION 'result validation failed';
    END IF;
    IF (SELECT run_id FROM data_lab.current_dataset) IS DISTINCT FROM first_run THEN
        RAISE EXCEPTION 'validated but unpublished run became visible';
    END IF;

    -- Make expiry deterministic without sleep.
    UPDATE data_lab.data_run SET leased_until = clock_timestamp() - interval '1 second'
     WHERE run_id = second_run;
    recovery_token := data_lab.claim_run(second_run, interval '1 minute');
    IF recovery_token IS DISTINCT FROM abandoned_token + 1 THEN
        RAISE EXCEPTION 'recovery did not obtain a new token';
    END IF;
    IF data_lab.validate_run(second_run, abandoned_token, 'fixture/run-b/v1', repeat('d', 64)) THEN
        RAISE EXCEPTION 'expired worker still changed the result';
    END IF;
    IF NOT data_lab.validate_run(second_run, recovery_token, 'fixture/run-b/v1', repeat('d', 64)) THEN
        RAISE EXCEPTION 'recovery validation failed';
    END IF;
    IF data_lab.validate_run(second_run, recovery_token, 'fixture/run-b/v2', repeat('e', 64)) THEN
        RAISE EXCEPTION 'same token overwrote a validated result';
    END IF;
    IF data_lab.publish_run(second_run, abandoned_token, 1) IS NOT NULL THEN
        RAISE EXCEPTION 'stale token advanced the publication';
    END IF;
    published_generation := data_lab.publish_run(second_run, recovery_token, 1);
    replay_generation := data_lab.publish_run(second_run, recovery_token, 1);
    SELECT run_id INTO visible_run FROM data_lab.current_dataset;
    IF published_generation IS DISTINCT FROM 2::bigint
       OR replay_generation IS DISTINCT FROM 2::bigint OR visible_run IS DISTINCT FROM second_run THEN
        RAISE EXCEPTION 'recovery failed: generation %, retry %, visible run %, expected run %',
            published_generation, replay_generation, visible_run, second_run;
    END IF;

    IF data_lab.publish_run(first_run, 1, 0) IS DISTINCT FROM 1::bigint THEN
        RAISE EXCEPTION 'historical idempotent retry lost its original result';
    END IF;

    concurrent_candidate := data_lab.register_run('withdrawal', 'demo', 'run-c', repeat('e', 64));
    first_token := data_lab.claim_run(concurrent_candidate, interval '1 minute');
    PERFORM data_lab.validate_run(concurrent_candidate, first_token, 'fixture/run-c/v1', repeat('f', 64));
    IF data_lab.publish_run(concurrent_candidate, first_token, 1) IS NOT NULL
       OR (SELECT run_id FROM data_lab.current_dataset) IS DISTINCT FROM second_run THEN
        RAISE EXCEPTION 'stale generation overwrote the published pointer';
    END IF;
END;
$$;

SELECT dataset, scope_key, generation, result_ref FROM data_lab.current_dataset;

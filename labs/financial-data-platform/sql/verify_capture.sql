INSERT INTO data_lab.capture_position VALUES ('orders', 0, 10), ('orders', 1, 20);

DO $$
DECLARE
    committed bigint;
BEGIN
    -- The worker has a candidate object covering [11,12) but [10,11)
    -- failed to persist. The exact broker position may not move.
    BEGIN
        PERFORM data_lab.commit_capture('orders', 0, 11, 12, 'fixture/11/v1', repeat('b', 64));
        RAISE EXCEPTION 'advanced across a missing range';
    EXCEPTION WHEN data_exception THEN
        NULL;
    END;
    IF (SELECT next_position FROM data_lab.capture_position WHERE partition_no = 0) <> 10 THEN
        RAISE EXCEPTION 'rejected gap changed durable progress';
    END IF;

    committed := data_lab.commit_capture('orders', 0, 10, 11, 'fixture/10/v1', repeat('a', 64));
    IF committed IS DISTINCT FROM 11::bigint THEN
        RAISE EXCEPTION 'first capture failed';
    END IF;
    committed := data_lab.commit_capture('orders', 0, 11, 12, 'fixture/11/v1', repeat('b', 64));
    IF committed IS DISTINCT FROM 12::bigint THEN
        RAISE EXCEPTION 'second capture failed';
    END IF;
    committed := data_lab.commit_capture('orders', 0, 10, 11, 'fixture/10/v1', repeat('a', 64));
    IF committed IS DISTINCT FROM 12::bigint THEN
        RAISE EXCEPTION 'old retry regressed progress';
    END IF;
    BEGIN
        PERFORM data_lab.commit_capture('orders', 0, 10, 11, 'fixture/10/v1', repeat('f', 64));
        RAISE EXCEPTION 'accepted changed replay';
    EXCEPTION WHEN data_exception THEN
        NULL;
    END;

    -- A rollback discards the manifest and the position together.
    BEGIN
        PERFORM data_lab.commit_capture('orders', 0, 12, 13, 'fixture/12/v1', repeat('c', 64));
        RAISE EXCEPTION 'simulate rollback before acknowledgement' USING ERRCODE = '40000';
    EXCEPTION WHEN transaction_rollback THEN
        NULL;
    END;
    IF EXISTS (SELECT FROM data_lab.capture_manifest WHERE start_position = 12)
       OR (SELECT next_position FROM data_lab.capture_position WHERE partition_no = 0) <> 12
       OR (SELECT next_position FROM data_lab.capture_position WHERE partition_no = 1) <> 20 THEN
        RAISE EXCEPTION 'rollback or partition isolation failed';
    END IF;
END;
$$;

SELECT stream_scope, partition_no, next_position FROM data_lab.capture_position ORDER BY partition_no;

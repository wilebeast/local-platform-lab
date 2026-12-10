-- The interval expresses source progress, not the number of business records.
CREATE TABLE data_lab.capture_position (
    stream_scope text NOT NULL CHECK (stream_scope <> ''),
    partition_no integer NOT NULL CHECK (partition_no >= 0),
    next_position bigint NOT NULL CHECK (next_position >= 0),
    PRIMARY KEY (stream_scope, partition_no)
);

CREATE TABLE data_lab.capture_manifest (
    stream_scope text NOT NULL,
    partition_no integer NOT NULL,
    start_position bigint NOT NULL CHECK (start_position >= 0),
    next_position bigint NOT NULL CHECK (next_position > start_position),
    object_version text NOT NULL CHECK (object_version <> ''),
    content_sha256 text NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (stream_scope, partition_no, start_position),
    FOREIGN KEY (stream_scope, partition_no)
        REFERENCES data_lab.capture_position (stream_scope, partition_no)
);

CREATE FUNCTION data_lab.commit_capture(
    p_scope text, p_partition integer, p_start bigint, p_next bigint,
    p_version text, p_sha text
) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE
    stored_position bigint;
    known data_lab.capture_manifest%ROWTYPE;
BEGIN
    IF p_start IS NULL OR p_next IS NULL OR p_start < 0 OR p_next <= p_start THEN
        RAISE EXCEPTION 'invalid capture interval' USING ERRCODE = '22000';
    END IF;
    SELECT next_position INTO STRICT stored_position
      FROM data_lab.capture_position
     WHERE stream_scope = p_scope AND partition_no = p_partition
     FOR UPDATE;

    SELECT * INTO known FROM data_lab.capture_manifest
     WHERE stream_scope = p_scope AND partition_no = p_partition AND start_position = p_start;
    IF FOUND THEN
        IF (known.next_position, known.object_version, known.content_sha256)
           IS DISTINCT FROM (p_next, p_version, p_sha) THEN
            RAISE EXCEPTION 'same capture start has a different manifest' USING ERRCODE = '22000';
        END IF;
        RETURN stored_position;
    END IF;

    IF stored_position <> p_start THEN
        RAISE EXCEPTION 'capture range does not continue the durable prefix' USING ERRCODE = '22000';
    END IF;
    INSERT INTO data_lab.capture_manifest
    VALUES (p_scope, p_partition, p_start, p_next, p_version, p_sha);
    UPDATE data_lab.capture_position SET next_position = p_next
     WHERE stream_scope = p_scope AND partition_no = p_partition;
    RETURN p_next;
END;
$$;

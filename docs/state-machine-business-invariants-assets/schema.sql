-- Teaching fixtures. Deliberately isolate different constraints.
-- This is not a production payout schema, ledger, or public database API.
CREATE TABLE instruction_unchecked (
    id text PRIMARY KEY,
    request_id text NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    status text NOT NULL CHECK (status IN ('created','processing','unknown','succeeded','failed'))
);

CREATE TABLE instruction_wrong (LIKE instruction_unchecked INCLUDING ALL);
ALTER TABLE instruction_wrong ADD UNIQUE (request_id, status);

CREATE TABLE instruction_exclusive (LIKE instruction_unchecked INCLUDING ALL);
CREATE UNIQUE INDEX one_non_failed ON instruction_exclusive (request_id)
    WHERE status <> 'failed';

CREATE TABLE instruction_active_only (LIKE instruction_unchecked INCLUDING ALL);
CREATE UNIQUE INDEX one_active ON instruction_active_only (request_id)
    WHERE status IN ('created','processing','unknown');

CREATE TABLE funding_account (
    id text PRIMARY KEY,
    balance_minor bigint NOT NULL CHECK (balance_minor >= 0),
    reserved_minor bigint NOT NULL CHECK (reserved_minor >= 0 AND reserved_minor <= balance_minor)
);

CREATE TABLE quota_request (
    id text PRIMARY KEY,
    approved_minor bigint NOT NULL CHECK (approved_minor > 0),
    completed_minor bigint NOT NULL CHECK (completed_minor >= 0),
    reserved_minor bigint NOT NULL CHECK (reserved_minor >= 0),
    CHECK (completed_minor <= approved_minor - reserved_minor)
);

CREATE TABLE completion_instruction (
    id text PRIMARY KEY,
    request_id text NOT NULL REFERENCES quota_request(id),
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    status text NOT NULL CHECK (status IN ('processing','unknown','succeeded'))
);

-- Assumes a trusted, already matched provider-success event.
-- Every statement of the function is part of the caller's local transaction.
CREATE FUNCTION confirm_demo(instruction_id text) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    instruction completion_instruction%ROWTYPE;
BEGIN
    UPDATE completion_instruction SET status = 'succeeded'
    WHERE id = instruction_id AND status IN ('processing','unknown')
    RETURNING * INTO instruction;
    IF NOT FOUND THEN
        RETURN 'replayed_or_conflict';
    END IF;

    UPDATE quota_request
    SET completed_minor = completed_minor + instruction.amount_minor,
        reserved_minor = reserved_minor - instruction.amount_minor
    WHERE id = instruction.request_id AND reserved_minor >= instruction.amount_minor;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'missing reservation';
    END IF;
    RETURN 'completed';
END;
$$;

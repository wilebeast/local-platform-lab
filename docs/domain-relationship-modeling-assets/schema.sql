-- Teaching schema for a disposable database only.
-- All money is CNY minor units in the examples; no bank or ledger integration.
CREATE TABLE receivable (
    id text PRIMARY KEY,
    owner_id text NOT NULL,
    currency varchar(3) NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    due_minor bigint NOT NULL CHECK (due_minor > 0),
    allocated_minor bigint NOT NULL DEFAULT 0,
    UNIQUE (id, owner_id, currency),
    CHECK (allocated_minor BETWEEN 0 AND due_minor)
);

CREATE TABLE payin_receipt (
    id text PRIMARY KEY,
    owner_id text NOT NULL,
    currency varchar(3) NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    confirmed_minor bigint NOT NULL CHECK (confirmed_minor > 0),
    allocated_minor bigint NOT NULL DEFAULT 0,
    UNIQUE (id, owner_id, currency),
    CHECK (allocated_minor BETWEEN 0 AND confirmed_minor)
);

CREATE TABLE receipt_allocation (
    id text PRIMARY KEY,
    owner_id text NOT NULL,
    request_key text NOT NULL CHECK (length(btrim(request_key)) > 0),
    receipt_id text NOT NULL,
    receivable_id text NOT NULL,
    currency varchar(3) NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    reversed_minor bigint NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (owner_id, request_key),
    UNIQUE (id, owner_id, currency),
    CHECK (reversed_minor BETWEEN 0 AND amount_minor),
    FOREIGN KEY (receipt_id, owner_id, currency)
      REFERENCES payin_receipt (id, owner_id, currency) ON DELETE RESTRICT,
    FOREIGN KEY (receivable_id, owner_id, currency)
      REFERENCES receivable (id, owner_id, currency) ON DELETE RESTRICT
);
CREATE INDEX allocation_receipt_idx ON receipt_allocation (receipt_id);
CREATE INDEX allocation_receivable_idx ON receipt_allocation (receivable_id);

CREATE TABLE allocation_reversal (
    id text PRIMARY KEY,
    owner_id text NOT NULL,
    request_key text NOT NULL CHECK (length(btrim(request_key)) > 0),
    allocation_id text NOT NULL,
    currency varchar(3) NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (owner_id, request_key),
    FOREIGN KEY (allocation_id, owner_id, currency)
      REFERENCES receipt_allocation (id, owner_id, currency) ON DELETE RESTRICT
);
CREATE INDEX reversal_allocation_idx ON allocation_reversal (allocation_id);

-- Controlled teaching entry point, not a production privilege boundary.
-- All writers must use the same parent locking order: receipt, receivable, allocation.
CREATE FUNCTION allocate_receipt(
    p_id text, p_owner text, p_key text, p_receipt text,
    p_receivable text, p_currency text, p_amount bigint
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE previous receipt_allocation%ROWTYPE;
BEGIN
    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE EXCEPTION 'positive amount required';
    END IF;
    PERFORM 1 FROM payin_receipt
      WHERE id=p_receipt AND owner_id=p_owner AND currency=p_currency FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'receipt scope mismatch'; END IF;
    PERFORM 1 FROM receivable
      WHERE id=p_receivable AND owner_id=p_owner AND currency=p_currency FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'receivable scope mismatch'; END IF;

    SELECT * INTO previous FROM receipt_allocation
      WHERE owner_id=p_owner AND request_key=p_key;
    IF FOUND THEN
        IF (previous.receipt_id, previous.receivable_id, previous.currency, previous.amount_minor)
           IS DISTINCT FROM (p_receipt, p_receivable, p_currency, p_amount) THEN
            RAISE EXCEPTION 'request key conflict';
        END IF;
        RETURN previous.id;
    END IF;

    INSERT INTO receipt_allocation
      (id, owner_id, request_key, receipt_id, receivable_id, currency, amount_minor)
      VALUES (p_id, p_owner, p_key, p_receipt, p_receivable, p_currency, p_amount);
    UPDATE payin_receipt SET allocated_minor=allocated_minor+p_amount
      WHERE id=p_receipt AND allocated_minor <= confirmed_minor-p_amount;
    IF NOT FOUND THEN RAISE EXCEPTION 'insufficient receipt capacity'; END IF;
    UPDATE receivable SET allocated_minor=allocated_minor+p_amount
      WHERE id=p_receivable AND allocated_minor <= due_minor-p_amount;
    IF NOT FOUND THEN RAISE EXCEPTION 'insufficient receivable capacity'; END IF;
    RETURN p_id;
END;
$$;

-- A reversal releases internal allocation only. It is not a bank refund.
CREATE FUNCTION reverse_allocation(
    p_id text, p_owner text, p_key text, p_allocation text,
    p_currency text, p_amount bigint
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    original receipt_allocation%ROWTYPE;
    previous allocation_reversal%ROWTYPE;
BEGIN
    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE EXCEPTION 'positive amount required';
    END IF;
    SELECT * INTO original FROM receipt_allocation
      WHERE id=p_allocation AND owner_id=p_owner AND currency=p_currency;
    IF NOT FOUND THEN RAISE EXCEPTION 'allocation scope mismatch'; END IF;
    PERFORM 1 FROM payin_receipt WHERE id=original.receipt_id FOR UPDATE;
    PERFORM 1 FROM receivable WHERE id=original.receivable_id FOR UPDATE;
    SELECT * INTO original FROM receipt_allocation WHERE id=p_allocation FOR UPDATE;
    SELECT * INTO previous FROM allocation_reversal WHERE owner_id=p_owner AND request_key=p_key;
    IF FOUND THEN
        IF (previous.allocation_id, previous.currency, previous.amount_minor)
           IS DISTINCT FROM (p_allocation, p_currency, p_amount) THEN
            RAISE EXCEPTION 'reversal request key conflict';
        END IF;
        RETURN previous.id;
    END IF;
    UPDATE receipt_allocation SET reversed_minor=reversed_minor+p_amount
      WHERE id=p_allocation AND reversed_minor <= amount_minor-p_amount;
    IF NOT FOUND THEN RAISE EXCEPTION 'reversal exceeds original allocation'; END IF;
    UPDATE payin_receipt SET allocated_minor=allocated_minor-p_amount
      WHERE id=original.receipt_id AND allocated_minor >= p_amount;
    IF NOT FOUND THEN RAISE EXCEPTION 'receipt projection mismatch'; END IF;
    UPDATE receivable SET allocated_minor=allocated_minor-p_amount
      WHERE id=original.receivable_id AND allocated_minor >= p_amount;
    IF NOT FOUND THEN RAISE EXCEPTION 'receivable projection mismatch'; END IF;
    INSERT INTO allocation_reversal
      (id, owner_id, request_key, allocation_id, currency, amount_minor)
      VALUES (p_id, p_owner, p_key, p_allocation, p_currency, p_amount);
    RETURN p_id;
END;
$$;

-- These objects intentionally omit production API auth, operator audit,
-- immutable-field permissions, external evidence and ledger/outbox handling.
-- A database owner can bypass these functions: this is not a production-ready service.

-- Cardinality demonstrations: these are independent teaching objects,
-- not another operational ledger or production card subsystem.
CREATE TABLE account_demo (
    id text PRIMARY KEY,
    currency varchar(3) NOT NULL,
    UNIQUE (id, currency)
);
CREATE TABLE current_balance_demo (
    account_id text PRIMARY KEY REFERENCES account_demo (id) ON DELETE RESTRICT,
    amount_minor bigint NOT NULL
);
CREATE TABLE payment_order_demo (id text PRIMARY KEY);
CREATE TABLE payment_demo (
    id text PRIMARY KEY,
    payment_order_id text NOT NULL REFERENCES payment_order_demo (id) ON DELETE RESTRICT
);
CREATE TABLE card_demo (
    id text PRIMARY KEY,
    currency varchar(3) NOT NULL,
    UNIQUE (id, currency)
);
CREATE TABLE card_funding_binding (
    id text PRIMARY KEY,
    card_id text NOT NULL,
    account_id text NOT NULL,
    currency varchar(3) NOT NULL,
    status text NOT NULL CHECK (status IN ('active','inactive')),
    FOREIGN KEY (card_id, currency) REFERENCES card_demo (id, currency),
    FOREIGN KEY (account_id, currency) REFERENCES account_demo (id, currency)
);
CREATE UNIQUE INDEX one_active_funding_source
ON card_funding_binding (card_id, currency) WHERE status='active';

-- Bank Cheque Book Request & Central Printing System
-- PostgreSQL schema baseline v1.0
--
-- FINAL SERIAL BUSINESS RULE:
-- 1) SB has its own global sequence.
-- 2) CA, CC and OD share CA_FAMILY.
-- 3) next_serial advances ONLY after Admin passes physical verification and approves.
-- 4) Failed attempts retry the SAME reserved serial range within the same Print Job.
-- 5) One active Print Job per sequence group prevents another request using the held range.
-- 6) Failed physical output must be accounted for and securely destroyed/invalidated under bank policy.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- 1. BRANCH MASTER
CREATE TABLE branches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    branch_code VARCHAR(20) NOT NULL UNIQUE,
    branch_name VARCHAR(150) NOT NULL,
    address_line1 VARCHAR(200) NOT NULL,
    address_line2 VARCHAR(200),
    landmark VARCHAR(150),
    city VARCHAR(100) NOT NULL,
    district VARCHAR(100) NOT NULL,
    state VARCHAR(100) NOT NULL,
    pin_code VARCHAR(10) NOT NULL,
    ifsc_code VARCHAR(11) NOT NULL UNIQUE CHECK (length(ifsc_code) = 11),
    micr_code VARCHAR(9),
    phone VARCHAR(20) NOT NULL,
    email VARCHAR(150),
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. ROLE MASTER
CREATE TABLE roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_code VARCHAR(30) NOT NULL UNIQUE,
    role_name VARCHAR(100) NOT NULL,
    description TEXT,
    role_scope VARCHAR(20) NOT NULL CHECK (role_scope IN ('GLOBAL', 'BRANCH')),
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. USERS MASTER
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_code VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email VARCHAR(150),
    mobile_number VARCHAR(20) NOT NULL,
    role_id UUID NOT NULL REFERENCES roles(id),
    branch_id UUID REFERENCES branches(id),
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE', 'LOCKED')),
    last_login_at TIMESTAMPTZ,
    failed_login_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_login_attempts >= 0),
    locked_until TIMESTAMPTZ,
    must_change_password BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE OR REPLACE FUNCTION enforce_user_role_branch()
RETURNS TRIGGER AS $$
DECLARE
    v_role_code VARCHAR(30);
BEGIN
    SELECT role_code INTO v_role_code FROM roles WHERE id = NEW.role_id;
    IF v_role_code = 'BRANCH' AND NEW.branch_id IS NULL THEN
        RAISE EXCEPTION 'BRANCH users must have a branch_id';
    ELSIF v_role_code = 'ADMIN' AND NEW.branch_id IS NOT NULL THEN
        RAISE EXCEPTION 'ADMIN users must have branch_id NULL';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_users_role_branch
BEFORE INSERT OR UPDATE OF role_id, branch_id ON users
FOR EACH ROW EXECUTE FUNCTION enforce_user_role_branch();

-- 4. ACCOUNT / PRODUCT TYPE MASTER
-- One row per product code and available leaf-count option.
CREATE TABLE cheque_book_product_master (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_product_type VARCHAR(80) NOT NULL,
    product_code VARCHAR(10) NOT NULL CHECK (product_code IN ('SB', 'CA', 'CC', 'OD')),
    no_of_leaves SMALLINT NOT NULL CHECK (no_of_leaves IN (20, 25, 50, 100)),
    UNIQUE (product_code, no_of_leaves)
);

-- 5. CHEQUE BOOK REQUEST MASTER
-- No DRAFT status: submitted form is saved as SUBMITTED.
CREATE TABLE cheque_book_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_no VARCHAR(30) NOT NULL UNIQUE,
    branch_id UUID NOT NULL REFERENCES branches(id),
    customer_name VARCHAR(150) NOT NULL,
    account_number_encrypted TEXT NOT NULL,
    account_number_hash VARCHAR(128) NOT NULL,
    product_master_id UUID NOT NULL REFERENCES cheque_book_product_master(id),
    product_code_snapshot VARCHAR(10) NOT NULL CHECK (product_code_snapshot IN ('SB', 'CA', 'CC', 'OD')),
    no_of_leaves SMALLINT NOT NULL CHECK (no_of_leaves IN (20, 25, 50, 100)),
    book_count SMALLINT NOT NULL DEFAULT 1 CHECK (book_count > 0),
    remarks TEXT,
    status VARCHAR(40) NOT NULL DEFAULT 'SUBMITTED'
        CHECK (status IN (
            'SUBMITTED', 'UNDER_REVIEW', 'RETURNED', 'REJECTED',
            'PRINT_IN_PROGRESS', 'PRINT_FAILED', 'PRINTED',
            'DISPATCHED', 'RECEIVED', 'COMPLETED'
        )),
    created_by UUID NOT NULL REFERENCES users(id),
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_requests_branch_status ON cheque_book_requests(branch_id, status);
CREATE INDEX ix_requests_account_hash ON cheque_book_requests(account_number_hash);

-- 6. REQUEST HISTORY
CREATE TABLE request_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL REFERENCES cheque_book_requests(id),
    previous_status VARCHAR(40),
    new_status VARCHAR(40) NOT NULL,
    remarks TEXT,
    performed_by UUID NOT NULL REFERENCES users(id),
    performed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_request_history_request_time
    ON request_history(request_id, performed_at DESC);

-- 7. PRINT JOBS: one main Print Job per request
CREATE TABLE print_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    print_job_no VARCHAR(30) NOT NULL UNIQUE,
    request_id UUID NOT NULL UNIQUE REFERENCES cheque_book_requests(id),
    current_attempt_no INTEGER NOT NULL DEFAULT 0 CHECK (current_attempt_no >= 0),
    status VARCHAR(30) NOT NULL DEFAULT 'IN_PROGRESS'
        CHECK (status IN ('IN_PROGRESS', 'PRINT_FAILED', 'PRINTED')),
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- 8. GLOBAL SERIAL SEQUENCE CONTROL: exactly SB and CA_FAMILY
CREATE TABLE serial_sequence_controls (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sequence_group VARCHAR(30) NOT NULL UNIQUE
        CHECK (sequence_group IN ('SB', 'CA_FAMILY')),
    last_approved_serial BIGINT NOT NULL DEFAULT 100,
    next_serial BIGINT NOT NULL DEFAULT 101,
    active_print_job_id UUID UNIQUE REFERENCES print_jobs(id),
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'PAUSED')),
    updated_by UUID REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (next_serial = last_approved_serial + 1)
);

-- 9. SERIAL ASSIGNMENT LEDGER
-- One row per book per Print Job. Retries reuse these exact rows/ranges.
-- No print_attempt_id: retries do not create new assignments.
CREATE TABLE serial_assignment_ledger (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    print_job_id UUID NOT NULL REFERENCES print_jobs(id),
    request_id UUID NOT NULL REFERENCES cheque_book_requests(id),
    book_number SMALLINT NOT NULL CHECK (book_number > 0),
    sequence_group VARCHAR(30) NOT NULL REFERENCES serial_sequence_controls(sequence_group),
    account_type VARCHAR(10) NOT NULL CHECK (account_type IN ('SB', 'CA', 'CC', 'OD')),
    no_of_leaves SMALLINT NOT NULL CHECK (no_of_leaves IN (20, 25, 50, 100)),
    serial_start BIGINT NOT NULL,
    serial_end BIGINT NOT NULL,
    assigned_by UUID NOT NULL REFERENCES users(id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    assignment_status VARCHAR(20) NOT NULL DEFAULT 'RESERVED'
        CHECK (assignment_status IN ('RESERVED', 'APPROVED', 'VOID')),
    UNIQUE (print_job_id, book_number),
    CHECK (serial_end >= serial_start),
    CHECK (serial_end - serial_start + 1 = no_of_leaves),
    CHECK (
        (account_type = 'SB' AND sequence_group = 'SB')
        OR (account_type IN ('CA', 'CC', 'OD') AND sequence_group = 'CA_FAMILY')
    )
);

ALTER TABLE serial_assignment_ledger
ADD CONSTRAINT ex_serial_assignment_no_overlap
EXCLUDE USING gist (
    sequence_group WITH =,
    int8range(serial_start, serial_end, '[]') WITH &&
);

CREATE INDEX ix_serial_ledger_request ON serial_assignment_ledger(request_id);
CREATE INDEX ix_serial_ledger_job ON serial_assignment_ledger(print_job_id);

-- 10. PRINT ATTEMPTS: many attempts per Print Job
CREATE TABLE print_attempts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    print_job_id UUID NOT NULL REFERENCES print_jobs(id),
    attempt_no INTEGER NOT NULL CHECK (attempt_no > 0),
    printed_by UUID NOT NULL REFERENCES users(id),
    printed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status VARCHAR(20) NOT NULL DEFAULT 'IN_PROGRESS'
        CHECK (status IN ('IN_PROGRESS', 'FAILED', 'PASSED')),
    verified_by UUID REFERENCES users(id),
    verified_at TIMESTAMPTZ,
    verification_remarks TEXT,
    failure_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (print_job_id, attempt_no),
    CHECK (
        (status = 'IN_PROGRESS' AND verified_at IS NULL)
        OR (status IN ('FAILED', 'PASSED') AND verified_at IS NOT NULL AND verified_by IS NOT NULL)
    )
);

-- 11. DISPATCH MASTER
CREATE TABLE dispatches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dispatch_no VARCHAR(30) NOT NULL UNIQUE,
    branch_id UUID NOT NULL REFERENCES branches(id),
    dispatch_date DATE NOT NULL,
    dispatch_mode VARCHAR(30) NOT NULL,
    courier_name VARCHAR(100),
    tracking_number VARCHAR(100),
    remarks TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'PREPARED'
        CHECK (status IN ('PREPARED', 'DISPATCHED', 'RECEIVED', 'DELIVERY_EXCEPTION')),
    dispatched_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    received_by UUID REFERENCES users(id),
    received_at TIMESTAMPTZ,
    receipt_remarks TEXT,
    CHECK (status <> 'RECEIVED' OR (received_by IS NOT NULL AND received_at IS NOT NULL))
);
CREATE INDEX ix_dispatches_branch_status ON dispatches(branch_id, status);

-- 12. DISPATCH ITEMS
CREATE TABLE dispatch_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dispatch_id UUID NOT NULL REFERENCES dispatches(id),
    serial_assignment_id UUID NOT NULL UNIQUE REFERENCES serial_assignment_ledger(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 13. AUDIT LOGS
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id),
    action VARCHAR(100) NOT NULL,
    module_name VARCHAR(100) NOT NULL,
    record_id UUID,
    old_data JSONB,
    new_data JSONB,
    remarks TEXT,
    ip_address INET,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_audit_logs_record ON audit_logs(module_name, record_id, created_at DESC);
CREATE INDEX ix_audit_logs_user_time ON audit_logs(user_id, created_at DESC);

-- Seed roles
INSERT INTO roles (role_code, role_name, description, role_scope)
VALUES
('ADMIN', 'Head Office Admin', 'Manages requests, serials, printing, verification and dispatch.', 'GLOBAL'),
('BRANCH', 'Branch User', 'Raises and tracks requests for the assigned branch.', 'BRANCH')
ON CONFLICT (role_code) DO NOTHING;

-- Seed product-code / leaf-count options. Confirm allowed combinations with bank before production.
INSERT INTO cheque_book_product_master (account_product_type, product_code, no_of_leaves)
VALUES
('Savings Bank', 'SB', 20), ('Savings Bank', 'SB', 25),
('Savings Bank', 'SB', 50), ('Savings Bank', 'SB', 100),
('Current Account', 'CA', 20), ('Current Account', 'CA', 25),
('Current Account', 'CA', 50), ('Current Account', 'CA', 100),
('Cash Credit', 'CC', 20), ('Cash Credit', 'CC', 25),
('Cash Credit', 'CC', 50), ('Cash Credit', 'CC', 100),
('Overdraft', 'OD', 20), ('Overdraft', 'OD', 25),
('Overdraft', 'OD', 50), ('Overdraft', 'OD', 100)
ON CONFLICT (product_code, no_of_leaves) DO NOTHING;

-- Seed independent global sequences
INSERT INTO serial_sequence_controls (sequence_group, last_approved_serial, next_serial, status)
VALUES ('SB', 100, 101, 'ACTIVE'), ('CA_FAMILY', 100, 101, 'ACTIVE')
ON CONFLICT (sequence_group) DO NOTHING;

-- APPLICATION TRANSACTION LOGIC (must be implemented in FastAPI service):
-- First attempt:
--   A) Lock serial_sequence_controls row FOR UPDATE for SB or CA_FAMILY.
--   B) Ensure active_print_job_id IS NULL.
--   C) Create/retrieve one print_jobs row.
--   D) Reserve ranges from next_serial and insert one serial_assignment_ledger row per book.
--   E) Set active_print_job_id to this Print Job. Do NOT advance next_serial yet.
-- Retry after FAILED:
--   F) Verify failed physical output was fully accounted for and securely destroyed/invalidated.
--   G) Create next print_attempt row; reuse same ledger ranges; next_serial remains unchanged.
-- Successful verification:
--   H) In one transaction set attempt PASSED, job PRINTED, request PRINTED,
--      ledger rows APPROVED, last_approved_serial = highest serial_end,
--      next_serial = last_approved_serial + 1, active_print_job_id = NULL.
--   I) Create request_history and audit_logs rows in the same transaction.
--   J) Do not allow new Print Job in the sequence group until active_print_job_id is cleared.
--
-- IMPORTANT: The exclusion constraint prevents any second ledger row from overlapping an existing
-- range. A retry reuses the SAME ledger row, so it does not violate this constraint.
-- Application checks still must ensure request.branch_id matches dispatch.branch_id and only
-- PRINTED/APPROVED assignments can be dispatched.

-- EAW audit log: append-only business events.
CREATE TABLE IF NOT EXISTS eaw_audit_events (
    id BIGSERIAL PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    actor_subject TEXT NOT NULL,
    company_id TEXT NOT NULL,
    correlation_id TEXT NOT NULL,
    decision TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS eaw_audit_events_company_created_idx
    ON eaw_audit_events (company_id, created_at DESC);
CREATE INDEX IF NOT EXISTS eaw_audit_events_correlation_idx
    ON eaw_audit_events (correlation_id);

-- The application role may append and read audit records, but cannot mutate history.
REVOKE UPDATE, DELETE, TRUNCATE ON eaw_audit_events FROM PUBLIC;

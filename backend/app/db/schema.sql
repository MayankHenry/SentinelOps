-- SentinelOps schema v1
-- Runs automatically on first Postgres container start (docker-entrypoint-initdb.d)

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ==========================================================
-- users
-- ==========================================================
CREATE TABLE IF NOT EXISTS users (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email         VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role          VARCHAR(50) NOT NULL DEFAULT 'viewer', -- 'on_call' | 'viewer'
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ==========================================================
-- incidents
-- ==========================================================
CREATE TABLE IF NOT EXISTS incidents (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title           VARCHAR(255) NOT NULL,
    description     TEXT,
    severity        VARCHAR(20) NOT NULL DEFAULT 'medium', -- 'low' | 'medium' | 'high' | 'critical'
    status          VARCHAR(30) NOT NULL DEFAULT 'open',   -- 'open' | 'investigating' | 'pending_approval' | 'resolved' | 'rejected'
    detected_metric VARCHAR(100),          -- e.g. 'error_rate', 'latency_p99'
    detected_value  DOUBLE PRECISION,
    baseline_value  DOUBLE PRECISION,
    root_cause_hypothesis TEXT,
    confidence_score DOUBLE PRECISION,     -- 0.0 - 1.0
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at     TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON incidents(created_at DESC);

-- ==========================================================
-- agent_steps  (the investigation timeline / audit trail)
-- ==========================================================
CREATE TABLE IF NOT EXISTS agent_steps (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_id   UUID NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    step_number   INTEGER NOT NULL,
    tool_name     VARCHAR(100) NOT NULL,   -- 'query_logs' | 'get_recent_deploys' | 'get_metric_history' | 'search_past_incidents' | 'propose_action'
    tool_input    JSONB,
    tool_output   JSONB,
    reasoning     TEXT,                    -- agent's stated reasoning before/after this tool call
    status        VARCHAR(20) NOT NULL DEFAULT 'success', -- 'success' | 'failed' | 'timeout'
    error_message TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_agent_steps_incident_id ON agent_steps(incident_id, step_number);

-- ==========================================================
-- actions_taken (remediation proposals + approval outcomes)
-- ==========================================================
CREATE TABLE IF NOT EXISTS actions_taken (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_id   UUID NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    action_type   VARCHAR(50) NOT NULL,    -- 'restart_pod' | 'rollback_deploy' | 'scale_up'
    action_params JSONB,
    proposed_by   VARCHAR(50) NOT NULL DEFAULT 'agent',
    status        VARCHAR(30) NOT NULL DEFAULT 'pending_approval', -- 'pending_approval' | 'approved' | 'rejected' | 'executed' | 'execution_failed'
    approved_by   UUID REFERENCES users(id),
    approved_at   TIMESTAMPTZ,
    result        TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_actions_taken_incident_id ON actions_taken(incident_id);
CREATE INDEX IF NOT EXISTS idx_actions_taken_status ON actions_taken(status);

-- ==========================================================
-- deploys (mock deploy history — used by get_recent_deploys tool)
-- ==========================================================
CREATE TABLE IF NOT EXISTS deploys (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    service_name  VARCHAR(100) NOT NULL,
    version       VARCHAR(50) NOT NULL,
    deployed_by   VARCHAR(100),
    deployed_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    commit_sha    VARCHAR(40)
);

CREATE INDEX IF NOT EXISTS idx_deploys_service_time ON deploys(service_name, deployed_at DESC);

-- ==========================================================
-- incident_embeddings (pgvector — added properly in Day 7, table stubbed now)
-- ==========================================================
-- NOTE: requires the 'vector' extension, added when pgvector is wired in on Day 7.
-- CREATE EXTENSION IF NOT EXISTS vector;
-- CREATE TABLE IF NOT EXISTS incident_embeddings (
--     id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
--     incident_id  UUID NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
--     embedding    vector(1536),
--     created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
-- );

-- ==========================================================
-- seed: one dummy incident so Day 1 has something to query
-- ==========================================================
INSERT INTO users (email, hashed_password, role)
VALUES ('oncall@sentinelops.dev', 'placeholder_hash_replace_in_day2', 'on_call')
ON CONFLICT (email) DO NOTHING;

INSERT INTO incidents (title, description, severity, status, detected_metric, detected_value, baseline_value)
VALUES (
    'Seed incident — checkout-service error spike',
    'Placeholder incident inserted at container init for Day 1 smoke testing.',
    'high',
    'open',
    'error_rate',
    0.18,
    0.02
)
ON CONFLICT DO NOTHING;

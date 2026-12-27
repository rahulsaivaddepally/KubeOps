-- ============================================================================
-- Intelligent Kubernetes Operations Platform - PostgreSQL Schema
-- Mirrors backend/app/database/models.py and Alembic migration 0001
-- Never store Kubernetes Secrets or raw credentials in these tables.
-- ============================================================================

CREATE TABLE IF NOT EXISTS operators (
    id SERIAL PRIMARY KEY,
    username VARCHAR(120) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL,
    role VARCHAR(60) NOT NULL DEFAULT 'operator',
    email VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS diagnostic_reports (
    id SERIAL PRIMARY KEY,
    thread_id VARCHAR(120) NOT NULL UNIQUE,
    namespace VARCHAR(120) NOT NULL,
    target_deployment VARCHAR(200),
    requested_by VARCHAR(120) NOT NULL DEFAULT 'platform-operator',
    status VARCHAR(50) NOT NULL DEFAULT 'running',
    data_source VARCHAR(30) NOT NULL DEFAULT 'mock',
    ai_provider VARCHAR(30) NOT NULL DEFAULT 'mock',
    summary TEXT NOT NULL DEFAULT '',
    prometheus_available BOOLEAN NOT NULL DEFAULT FALSE,
    state_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_diagnostic_reports_namespace ON diagnostic_reports (namespace);
CREATE INDEX IF NOT EXISTS ix_diagnostic_reports_status ON diagnostic_reports (status);
CREATE INDEX IF NOT EXISTS ix_diagnostic_reports_created_at ON diagnostic_reports (created_at);

CREATE TABLE IF NOT EXISTS detected_incidents (
    id SERIAL PRIMARY KEY,
    report_id INTEGER NOT NULL REFERENCES diagnostic_reports(id) ON DELETE CASCADE,
    namespace VARCHAR(120) NOT NULL,
    deployment_name VARCHAR(200) NOT NULL,
    pod_name VARCHAR(253) NOT NULL,
    container_name VARCHAR(200) NOT NULL DEFAULT '',
    failure_type VARCHAR(80) NOT NULL,
    severity VARCHAR(30) NOT NULL,
    root_cause TEXT NOT NULL,
    ai_explanation TEXT NOT NULL DEFAULT '',
    evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(40) NOT NULL DEFAULT 'open',
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_detected_incidents_report_id ON detected_incidents (report_id);
CREATE INDEX IF NOT EXISTS ix_detected_incidents_failure_type ON detected_incidents (failure_type);
CREATE INDEX IF NOT EXISTS ix_detected_incidents_severity ON detected_incidents (severity);

CREATE TABLE IF NOT EXISTS recommendations (
    id SERIAL PRIMARY KEY,
    report_id INTEGER NOT NULL REFERENCES diagnostic_reports(id) ON DELETE CASCADE,
    incident_id INTEGER REFERENCES detected_incidents(id) ON DELETE SET NULL,
    namespace VARCHAR(120) NOT NULL,
    resource_kind VARCHAR(60) NOT NULL DEFAULT 'Deployment',
    resource_name VARCHAR(200) NOT NULL,
    summary TEXT NOT NULL,
    old_yaml TEXT NOT NULL,
    proposed_yaml TEXT NOT NULL,
    diff_text TEXT NOT NULL DEFAULT '',
    patch_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    changes_explanation JSONB NOT NULL DEFAULT '[]'::jsonb,
    capacity_analysis JSONB NOT NULL DEFAULT '{}'::jsonb,
    policy_passed BOOLEAN NOT NULL DEFAULT FALSE,
    policy_violations JSONB NOT NULL DEFAULT '[]'::jsonb,
    policy_warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
    approval_status VARCHAR(40) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_recommendations_report_id ON recommendations (report_id);
CREATE INDEX IF NOT EXISTS ix_recommendations_approval_status ON recommendations (approval_status);

CREATE TABLE IF NOT EXISTS approval_records (
    id SERIAL PRIMARY KEY,
    recommendation_id INTEGER NOT NULL REFERENCES recommendations(id) ON DELETE CASCADE,
    operator_id INTEGER REFERENCES operators(id) ON DELETE SET NULL,
    operator_name VARCHAR(120) NOT NULL,
    decision VARCHAR(30) NOT NULL,
    comment TEXT NOT NULL DEFAULT '',
    decided_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_approval_records_recommendation_id ON approval_records (recommendation_id);
CREATE INDEX IF NOT EXISTS ix_approval_records_decision ON approval_records (decision);

CREATE TABLE IF NOT EXISTS remediation_records (
    id SERIAL PRIMARY KEY,
    report_id INTEGER NOT NULL REFERENCES diagnostic_reports(id) ON DELETE CASCADE,
    recommendation_id INTEGER REFERENCES recommendations(id) ON DELETE SET NULL,
    target_namespace VARCHAR(120) NOT NULL,
    target_kind VARCHAR(60) NOT NULL DEFAULT 'Deployment',
    target_name VARCHAR(200) NOT NULL,
    action VARCHAR(80) NOT NULL DEFAULT 'patch_deployment',
    status VARCHAR(40) NOT NULL,
    applied_patch JSONB NOT NULL DEFAULT '{}'::jsonb,
    response_summary TEXT NOT NULL DEFAULT '',
    error_message TEXT NOT NULL DEFAULT '',
    executed_by VARCHAR(120) NOT NULL DEFAULT 'remediation-executor',
    executed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_remediation_records_report_id ON remediation_records (report_id);
CREATE INDEX IF NOT EXISTS ix_remediation_records_status ON remediation_records (status);

CREATE TABLE IF NOT EXISTS verification_records (
    id SERIAL PRIMARY KEY,
    report_id INTEGER NOT NULL REFERENCES diagnostic_reports(id) ON DELETE CASCADE,
    namespace VARCHAR(120) NOT NULL,
    deployment_name VARCHAR(200) NOT NULL,
    deployment_ready BOOLEAN NOT NULL DEFAULT FALSE,
    ready_replicas INTEGER NOT NULL DEFAULT 0,
    desired_replicas INTEGER NOT NULL DEFAULT 0,
    pods_status JSONB NOT NULL DEFAULT '[]'::jsonb,
    restart_counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    health_check_status VARCHAR(60) NOT NULL DEFAULT 'not_checked',
    resolved BOOLEAN NOT NULL DEFAULT FALSE,
    recovery_report TEXT NOT NULL DEFAULT '',
    verified_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_verification_records_report_id ON verification_records (report_id);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    actor VARCHAR(120) NOT NULL,
    action VARCHAR(120) NOT NULL,
    resource_type VARCHAR(80) NOT NULL,
    resource_name VARCHAR(253) NOT NULL,
    namespace VARCHAR(120) NOT NULL DEFAULT '',
    outcome VARCHAR(40) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_audit_logs_actor ON audit_logs (actor);
CREATE INDEX IF NOT EXISTS ix_audit_logs_namespace ON audit_logs (namespace);
CREATE INDEX IF NOT EXISTS ix_audit_logs_outcome ON audit_logs (outcome);
CREATE INDEX IF NOT EXISTS ix_audit_logs_created_at ON audit_logs (created_at);

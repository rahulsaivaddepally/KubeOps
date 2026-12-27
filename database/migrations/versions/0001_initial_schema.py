"""Initial schema for Intelligent Kubernetes Operations Platform.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "operators",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("role", sa.String(length=60), nullable=False, server_default="operator"),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_operators_username", "operators", ["username"])

    op.create_table(
        "diagnostic_reports",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("thread_id", sa.String(length=120), nullable=False),
        sa.Column("namespace", sa.String(length=120), nullable=False),
        sa.Column("target_deployment", sa.String(length=200), nullable=True),
        sa.Column("requested_by", sa.String(length=120), nullable=False, server_default="platform-operator"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="running"),
        sa.Column("data_source", sa.String(length=30), nullable=False, server_default="mock"),
        sa.Column("ai_provider", sa.String(length=30), nullable=False, server_default="mock"),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("prometheus_available", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("state_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("thread_id"),
    )
    op.create_index("ix_diagnostic_reports_thread_id", "diagnostic_reports", ["thread_id"])
    op.create_index("ix_diagnostic_reports_namespace", "diagnostic_reports", ["namespace"])
    op.create_index("ix_diagnostic_reports_status", "diagnostic_reports", ["status"])
    op.create_index("ix_diagnostic_reports_created_at", "diagnostic_reports", ["created_at"])

    op.create_table(
        "detected_incidents",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("report_id", sa.Integer(), sa.ForeignKey("diagnostic_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("namespace", sa.String(length=120), nullable=False),
        sa.Column("deployment_name", sa.String(length=200), nullable=False),
        sa.Column("pod_name", sa.String(length=253), nullable=False),
        sa.Column("container_name", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("failure_type", sa.String(length=80), nullable=False),
        sa.Column("severity", sa.String(length=30), nullable=False),
        sa.Column("root_cause", sa.Text(), nullable=False),
        sa.Column("ai_explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="open"),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_detected_incidents_report_id", "detected_incidents", ["report_id"])
    op.create_index("ix_detected_incidents_namespace", "detected_incidents", ["namespace"])
    op.create_index("ix_detected_incidents_failure_type", "detected_incidents", ["failure_type"])
    op.create_index("ix_detected_incidents_severity", "detected_incidents", ["severity"])

    op.create_table(
        "recommendations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("report_id", sa.Integer(), sa.ForeignKey("diagnostic_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("incident_id", sa.Integer(), sa.ForeignKey("detected_incidents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("namespace", sa.String(length=120), nullable=False),
        sa.Column("resource_kind", sa.String(length=60), nullable=False, server_default="Deployment"),
        sa.Column("resource_name", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("old_yaml", sa.Text(), nullable=False),
        sa.Column("proposed_yaml", sa.Text(), nullable=False),
        sa.Column("diff_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("patch_json", sa.JSON(), nullable=False),
        sa.Column("changes_explanation", sa.JSON(), nullable=False),
        sa.Column("capacity_analysis", sa.JSON(), nullable=False),
        sa.Column("policy_passed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("policy_violations", sa.JSON(), nullable=False),
        sa.Column("policy_warnings", sa.JSON(), nullable=False),
        sa.Column("approval_status", sa.String(length=40), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_recommendations_report_id", "recommendations", ["report_id"])
    op.create_index("ix_recommendations_namespace", "recommendations", ["namespace"])
    op.create_index("ix_recommendations_approval_status", "recommendations", ["approval_status"])

    op.create_table(
        "approval_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("recommendation_id", sa.Integer(), sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("operator_id", sa.Integer(), sa.ForeignKey("operators.id", ondelete="SET NULL"), nullable=True),
        sa.Column("operator_name", sa.String(length=120), nullable=False),
        sa.Column("decision", sa.String(length=30), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False, server_default=""),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_approval_records_recommendation_id", "approval_records", ["recommendation_id"])
    op.create_index("ix_approval_records_decision", "approval_records", ["decision"])

    op.create_table(
        "remediation_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("report_id", sa.Integer(), sa.ForeignKey("diagnostic_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_id", sa.Integer(), sa.ForeignKey("recommendations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("target_namespace", sa.String(length=120), nullable=False),
        sa.Column("target_kind", sa.String(length=60), nullable=False, server_default="Deployment"),
        sa.Column("target_name", sa.String(length=200), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False, server_default="patch_deployment"),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("applied_patch", sa.JSON(), nullable=False),
        sa.Column("response_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
        sa.Column("executed_by", sa.String(length=120), nullable=False, server_default="remediation-executor"),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_remediation_records_report_id", "remediation_records", ["report_id"])
    op.create_index("ix_remediation_records_status", "remediation_records", ["status"])

    op.create_table(
        "verification_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("report_id", sa.Integer(), sa.ForeignKey("diagnostic_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("namespace", sa.String(length=120), nullable=False),
        sa.Column("deployment_name", sa.String(length=200), nullable=False),
        sa.Column("deployment_ready", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ready_replicas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("desired_replicas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pods_status", sa.JSON(), nullable=False),
        sa.Column("restart_counts", sa.JSON(), nullable=False),
        sa.Column("health_check_status", sa.String(length=60), nullable=False, server_default="not_checked"),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("recovery_report", sa.Text(), nullable=False, server_default=""),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_verification_records_report_id", "verification_records", ["report_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("actor", sa.String(length=120), nullable=False),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_name", sa.String(length=253), nullable=False),
        sa.Column("namespace", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("outcome", sa.String(length=40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_actor", "audit_logs", ["actor"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_namespace", "audit_logs", ["namespace"])
    op.create_index("ix_audit_logs_outcome", "audit_logs", ["outcome"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    for table in (
        "audit_logs",
        "verification_records",
        "remediation_records",
        "approval_records",
        "recommendations",
        "detected_incidents",
        "diagnostic_reports",
        "operators",
    ):
        op.drop_table(table)

"""Tests proving namespace-scoped RBAC & cross-namespace write denial."""

import pytest

from app.database.models import ApprovalRecord, AuditLog, DiagnosticReport, Recommendation
from app.security.rbac import RBACGuard
from app.security.remediation_executor import RemediationExecutor


def test_rbac_allows_dev_team_and_denies_test_team(test_settings):
    rbac = RBACGuard(test_settings)

    # Discovery allowed in both dev-team and test-team
    assert rbac.can_discover("dev-team").allowed is True
    assert rbac.can_discover("test-team").allowed is True
    assert rbac.can_discover("kube-system").allowed is False

    # Remediation allowed ONLY in dev-team
    assert rbac.can_remediate("dev-team", "Deployment", "patch").allowed is True
    assert rbac.can_remediate("test-team", "Deployment", "patch").allowed is False
    assert rbac.can_remediate("kube-system", "Deployment", "patch").allowed is False

    # Disallowed resource kind & verb
    assert rbac.can_remediate("dev-team", "Secret", "patch").allowed is False
    assert rbac.can_remediate("dev-team", "Deployment", "delete").allowed is False


def test_cluster_client_blocks_cross_namespace_patch(mock_client):
    with pytest.raises(PermissionError, match="Cross-namespace write denied"):
        mock_client.patch_deployment("test-team", "protected-billing-api", {"spec": {"replicas": 0}})


def test_executor_refuses_patch_without_human_approval(mock_client, policy_engine, db_session):
    report = DiagnosticReport(thread_id="t-1", namespace="dev-team", status="awaiting_approval", state_snapshot={})
    db_session.add(report)
    db_session.flush()

    rec = Recommendation(
        report_id=report.id,
        namespace="dev-team",
        resource_kind="Deployment",
        resource_name="imagepull-demo",
        summary="Fix image",
        old_yaml="kind: Deployment",
        proposed_yaml="""
apiVersion: apps/v1
kind: Deployment
metadata:
  name: imagepull-demo
  namespace: dev-team
spec:
  template:
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          resources:
            requests: { cpu: 50m, memory: 64Mi }
            limits: { cpu: 200m, memory: 128Mi }
""",
        policy_passed=True,
    )
    db_session.add(rec)
    db_session.commit()

    executor = RemediationExecutor(cluster_client=mock_client, rbac=mock_client.rbac, policy=policy_engine)
    result = executor.execute_approved_recommendation(db_session, rec, actor="test-bot")

    assert result["status"] == "denied"
    assert "human approval" in result["error"].lower()
    audits = db_session.query(AuditLog).filter(AuditLog.outcome == "denied").all()
    assert len(audits) >= 1


def test_executor_blocks_test_team_even_if_approved(mock_client, policy_engine, db_session):
    report = DiagnosticReport(thread_id="t-2", namespace="test-team", status="awaiting_approval", state_snapshot={})
    db_session.add(report)
    db_session.flush()

    rec = Recommendation(
        report_id=report.id,
        namespace="test-team",
        resource_kind="Deployment",
        resource_name="protected-billing-api",
        summary="Attempt cross-namespace change",
        old_yaml="kind: Deployment",
        proposed_yaml="kind: Deployment",
        policy_passed=True,
    )
    db_session.add(rec)
    db_session.flush()
    db_session.add(ApprovalRecord(recommendation_id=rec.id, operator_name="alice", decision="approved", comment="test"))
    db_session.commit()

    executor = RemediationExecutor(cluster_client=mock_client, rbac=mock_client.rbac, policy=policy_engine)
    result = executor.execute_approved_recommendation(db_session, rec, actor="test-bot")

    assert result["status"] == "denied"
    assert "cross-namespace" in result["error"].lower()

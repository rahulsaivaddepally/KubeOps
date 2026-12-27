"""Isolated, least-privilege remediation execution component.

This module is the ONLY component allowed to call `patch_deployment`.
Before touching the cluster it re-checks ALL four gates server-side:
  1. Explicit human approval exists in the database for the recommendation.
  2. Namespace & resource kind pass RBACGuard (e.g., `dev-team` allowed, `test-team` denied).
  3. Full proposed manifest passes PolicyEngine security checks.
  4. Only structured JSON patches on `Deployment` are permitted (never shell commands).
"""

import logging
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.database.models import ApprovalRecord, Recommendation, RemediationRecord
from app.kubernetes.cluster_client import KubernetesClusterClient
from app.security.policy_engine import PolicyEngine
from app.security.rbac import RBACGuard
from app.services.audit_service import record_audit_event

logger = logging.getLogger(__name__)


class RemediationExecutor:
    """Safely applies an approved, policy-validated Deployment patch."""

    def __init__(
        self,
        cluster_client: KubernetesClusterClient | None = None,
        rbac: RBACGuard | None = None,
        policy: PolicyEngine | None = None,
    ):
        self.rbac = rbac or RBACGuard()
        self.policy = policy or PolicyEngine(rbac=self.rbac)
        self.client = cluster_client or KubernetesClusterClient(rbac=self.rbac)

    def execute_approved_recommendation(
        self,
        db: Session,
        recommendation: Recommendation,
        actor: str = "remediation-executor",
    ) -> Dict[str, Any]:
        ns = recommendation.namespace
        kind = recommendation.resource_kind
        name = recommendation.resource_name

        # Gate 1: Verify explicit human approval exists in the database
        approval = (
            db.query(ApprovalRecord)
            .filter(
                ApprovalRecord.recommendation_id == recommendation.id,
                ApprovalRecord.decision == "approved",
            )
            .order_by(ApprovalRecord.decided_at.desc())
            .first()
        )
        if not approval:
            msg = f"Remediation refused: no explicit human approval record found for recommendation #{recommendation.id}."
            record_audit_event(db, actor, "remediation_blocked", kind, name, ns, "denied", {"reason": msg})
            return self._record_result(db, recommendation, "denied", "", msg, actor)

        # Gate 2: Re-verify RBAC namespace and kind boundary server-side
        rbac_decision = self.rbac.can_remediate(namespace=ns, resource_kind=kind, verb="patch")
        if not rbac_decision.allowed:
            record_audit_event(
                db, actor, "remediation_rbac_denied", kind, name, ns, "denied", {"reason": rbac_decision.reason}
            )
            return self._record_result(db, recommendation, "denied", "", rbac_decision.reason, actor)

        # Gate 3: Re-validate proposed YAML against PolicyEngine immediately before apply
        policy_result = self.policy.validate_manifest_yaml(recommendation.proposed_yaml, target_namespace=ns)
        if not policy_result.passed:
            msg = "Remediation refused: proposed manifest failed server-side policy re-validation."
            record_audit_event(
                db,
                actor,
                "remediation_policy_denied",
                kind,
                name,
                ns,
                "denied",
                {"violations": [v.to_dict() for v in policy_result.violations]},
            )
            return self._record_result(db, recommendation, "denied", "", msg, actor)

        # Gate 4: Apply strictly scoped patch through Kubernetes client (never shell)
        try:
            logger.info("Applying approved patch to %s/%s (%s) approved by %s", ns, name, kind, approval.operator_name)
            result = self.client.patch_deployment(namespace=ns, name=name, patch_body=recommendation.patch_json)
            summary = (
                f"Applied approved patch to {kind} '{ns}/{name}' "
                f"(approved by '{approval.operator_name}', source={result.get('data_source')})."
            )
            record_audit_event(
                db,
                actor,
                "remediation_applied",
                kind,
                name,
                ns,
                "success",
                {"recommendation_id": recommendation.id, "approved_by": approval.operator_name},
            )
            return self._record_result(db, recommendation, "succeeded", summary, "", actor)
        except Exception as exc:
            err = f"Failed to patch {kind} '{ns}/{name}': {exc}"
            logger.exception(err)
            record_audit_event(db, actor, "remediation_failed", kind, name, ns, "error", {"error": str(exc)})
            return self._record_result(db, recommendation, "failed", "", err, actor)

    @staticmethod
    def _record_result(
        db: Session,
        recommendation: Recommendation,
        status: str,
        summary: str,
        error: str,
        actor: str,
    ) -> Dict[str, Any]:
        rec = RemediationRecord(
            report_id=recommendation.report_id,
            recommendation_id=recommendation.id,
            target_namespace=recommendation.namespace,
            target_kind=recommendation.resource_kind,
            target_name=recommendation.resource_name,
            action="patch_deployment",
            status=status,
            applied_patch=recommendation.patch_json if status == "succeeded" else {},
            response_summary=summary,
            error_message=error,
            executed_by=actor,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return {
            "id": rec.id,
            "recommendation_id": recommendation.id,
            "namespace": rec.target_namespace,
            "name": rec.target_name,
            "kind": rec.target_kind,
            "status": status,
            "summary": summary,
            "error": error,
        }

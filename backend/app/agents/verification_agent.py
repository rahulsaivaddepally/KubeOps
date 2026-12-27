"""Agent 6: Verification Agent.

Verifies whether a remediated deployment actually recovered by inspecting:
- Deployment rollout replica status
- Pod phases and container readiness
- Container restart counts
- Application health endpoint (`/health`) when a Service exists

Generates a concise, evidence-based recovery report.
"""

import logging
from typing import Any, Dict, List

from app.kubernetes.cluster_client import KubernetesClusterClient

logger = logging.getLogger(__name__)


class VerificationAgent:
    """Confirms post-remediation recovery and produces a recovery report."""

    name = "verification_agent"

    def __init__(self, cluster_client: KubernetesClusterClient):
        self.client = cluster_client

    def run(self, namespace: str, deployment_names: List[str]) -> Dict[str, Any]:
        results: List[Dict[str, Any]] = []
        all_resolved = True

        deployments = {d["name"]: d for d in self.client.list_deployments(namespace)}
        pods = self.client.list_pods(namespace)
        services = {s["name"]: s for s in self.client.list_services(namespace)}

        for dep_name in deployment_names:
            dep = deployments.get(dep_name)
            dep_pods = [p for p in pods if p.get("deployment") == dep_name]
            desired = int(dep.get("replicas", 0)) if dep else 0
            ready_replicas = int(dep.get("ready_replicas", 0)) if dep else 0
            deployment_ready = desired > 0 and ready_replicas >= desired

            pods_status = [
                {
                    "name": p["name"],
                    "phase": p.get("phase"),
                    "ready": bool(p.get("ready")),
                    "restarts": int(p.get("restarts", 0)),
                    "node": p.get("node", ""),
                }
                for p in dep_pods
            ]
            restart_counts = {p["name"]: int(p.get("restarts", 0)) for p in dep_pods}

            health_status = "no_service_configured"
            svc = services.get(dep_name)
            if svc:
                port = (svc.get("ports") or [5000])[0]
                health_status = self.client.check_service_health(namespace, dep_name, port=port, path="/health")

            pods_ok = bool(dep_pods) and all(p.get("ready") and p.get("phase") == "Running" for p in dep_pods)
            resolved = deployment_ready and pods_ok
            if not resolved:
                all_resolved = False

            if resolved:
                report = (
                    f"RECOVERY CONFIRMED: Deployment '{namespace}/{dep_name}' is healthy "
                    f"({ready_replicas}/{desired} replicas ready). All pods are Running and Ready; "
                    f"health check status: {health_status}."
                )
            else:
                report = (
                    f"RECOVERY INCOMPLETE: Deployment '{namespace}/{dep_name}' has "
                    f"{ready_replicas}/{desired} replicas ready. Review pod statuses and logs for follow-up."
                )

            results.append(
                {
                    "namespace": namespace,
                    "deployment_name": dep_name,
                    "deployment_ready": deployment_ready,
                    "ready_replicas": ready_replicas,
                    "desired_replicas": desired,
                    "pods_status": pods_status,
                    "restart_counts": restart_counts,
                    "health_check_status": health_status,
                    "resolved": resolved,
                    "recovery_report": report,
                }
            )

        logger.info(
            "[%s] Verified %d deployment(s) in '%s' (all_resolved=%s)",
            self.name,
            len(results),
            namespace,
            all_resolved,
        )
        return {
            "agent": self.name,
            "namespace": namespace,
            "all_resolved": all_resolved,
            "verifications": results,
        }

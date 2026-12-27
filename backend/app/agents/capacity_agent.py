"""Agent 3: Capacity Agent.

Analyzes CPU & memory requests/limits and reads optional Prometheus metrics
(and Kubernetes Metrics Server when running against a real cluster).
ALWAYS distinguishes clearly between `"actual"` metrics and `"estimate"` values.
"""

import logging
from typing import Any, Dict, List

from app.kubernetes.cluster_client import KubernetesClusterClient
from app.security.policy_engine import parse_cpu_millicores, parse_memory_mi
from app.services.prometheus_service import PrometheusService

logger = logging.getLogger(__name__)


class CapacityAgent:
    """Evaluates resource requests, limits, and live metrics to suggest right-sizing."""

    name = "capacity_agent"

    def __init__(
        self,
        cluster_client: KubernetesClusterClient,
        prometheus_service: PrometheusService | None = None,
    ):
        self.client = cluster_client
        self.prometheus = prometheus_service or PrometheusService()

    def run(self, discovery: Dict[str, Any], diagnostics: Dict[str, Any]) -> Dict[str, Any]:
        namespace = discovery["namespace"]
        incidents = diagnostics.get("incidents", [])
        incidents_by_dep = {i["deployment_name"]: i for i in incidents}

        # Try Prometheus first (optional), then Kubernetes Metrics Server (optional)
        prom_metrics = self.prometheus.get_namespace_pod_metrics(namespace)
        ms_metrics = (
            self.client.get_metrics_server_pods(namespace)
            if not prom_metrics["available"]
            else {"available": False, "source": "none", "pods": {}}
        )

        active_metrics_source = (
            "prometheus"
            if prom_metrics["available"]
            else ("metrics-server" if ms_metrics["available"] else "none")
        )
        metrics_by_pod = prom_metrics["pods"] if prom_metrics["available"] else ms_metrics["pods"]

        recommendations: List[Dict[str, Any]] = []
        for pod in discovery.get("pods", []):
            dep = pod.get("deployment", pod["name"])
            container = (pod.get("containers") or [{}])[0]
            resources = container.get("resources") or {}
            reqs = resources.get("requests") or {}
            limits = resources.get("limits") or {}

            cur_cpu_req = parse_cpu_millicores(reqs.get("cpu"))
            cur_cpu_lim = parse_cpu_millicores(limits.get("cpu"))
            cur_mem_req = parse_memory_mi(reqs.get("memory"))
            cur_mem_lim = parse_memory_mi(limits.get("memory"))

            live = metrics_by_pod.get(pod["name"])
            incident = incidents_by_dep.get(dep)
            failure_type = incident["failure_type"] if incident else None

            constraints: List[str] = []
            if cur_cpu_req is None or cur_mem_req is None:
                constraints.append("Missing CPU or memory requests.")
            if cur_cpu_lim is None or cur_mem_lim is None:
                constraints.append("Missing CPU or memory limits.")
            if cur_cpu_req and cur_cpu_req >= 4000:
                constraints.append(f"Very high CPU request ({cur_cpu_req}m) may prevent scheduling on EKS worker nodes.")
            if cur_mem_req and cur_mem_req >= 8192:
                constraints.append(f"Very high memory request ({cur_mem_req}Mi) may prevent scheduling on EKS worker nodes.")
            if failure_type == "OOMKilled":
                constraints.append(f"OOMKilled detected with current memory limit {limits.get('memory', 'unset')}.")

            # Decide recommended resources — explicitly label actual vs estimate
            if live:
                data_type = "actual"
                actual_cpu = live.get("cpu_millicores", 0)
                actual_mem = live.get("memory_mi", 0)
                rec_cpu_req = max(50, int(actual_cpu * 1.25))
                rec_cpu_lim = max(200, int(actual_cpu * 2.0))
                rec_mem_req = max(64, int(actual_mem * 1.25))
                rec_mem_lim = max(128, int(actual_mem * 1.8))
                basis = f"Computed from actual {active_metrics_source} usage ({actual_cpu}m CPU, {actual_mem}Mi memory)."
            else:
                data_type = "estimate"
                if failure_type == "OOMKilled":
                    base_lim = max(cur_mem_lim or 128, 128)
                    rec_mem_lim = min(base_lim * 4, 1024)  # e.g. 128Mi -> 512Mi
                    rec_mem_req = max(128, rec_mem_lim // 2)
                    rec_cpu_req = 100
                    rec_cpu_lim = 300
                    basis = "Conservative estimate because no live metrics source was available; sized above OOM limit."
                elif failure_type == "Pending":
                    rec_cpu_req = 100
                    rec_cpu_lim = 300
                    rec_mem_req = 128
                    rec_mem_lim = 256
                    basis = "Standard starter estimate because pod is unscheduled and exceeds worker node capacity."
                else:
                    rec_cpu_req = min(cur_cpu_req or 100, 200)
                    rec_cpu_lim = min(max(cur_cpu_lim or 250, rec_cpu_req), 500)
                    rec_mem_req = min(cur_mem_req or 128, 256)
                    rec_mem_lim = min(max(cur_mem_lim or 256, rec_mem_req), 512)
                    basis = "Baseline estimate derived from Deployment spec (no Prometheus/Metrics Server data available)."

            recommendations.append(
                {
                    "deployment": dep,
                    "pod": pod["name"],
                    "container": container.get("name", ""),
                    "data_type": data_type,
                    "metrics_source": active_metrics_source,
                    "actual_usage": live if live else None,
                    "current": {
                        "cpu_request_m": cur_cpu_req,
                        "cpu_limit_m": cur_cpu_lim,
                        "memory_request_mi": cur_mem_req,
                        "memory_limit_mi": cur_mem_lim,
                    },
                    "recommended": {
                        "cpu_request": f"{rec_cpu_req}m",
                        "cpu_limit": f"{rec_cpu_lim}m",
                        "memory_request": f"{rec_mem_req}Mi",
                        "memory_limit": f"{rec_mem_lim}Mi",
                        "cpu_request_m": rec_cpu_req,
                        "cpu_limit_m": rec_cpu_lim,
                        "memory_request_mi": rec_mem_req,
                        "memory_limit_mi": rec_mem_lim,
                    },
                    "constraints": constraints,
                    "basis": basis,
                }
            )

        logger.info(
            "[%s] Analyzed %d pod(s) (metrics_source=%s)",
            self.name,
            len(recommendations),
            active_metrics_source,
        )
        return {
            "agent": self.name,
            "prometheus_available": prom_metrics["available"],
            "prometheus_reason": prom_metrics.get("reason", ""),
            "metrics_source": active_metrics_source,
            "pod_analyses": recommendations,
        }

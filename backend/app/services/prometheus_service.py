"""Optional Prometheus HTTP API client.

The platform MUST keep working even when Prometheus is not installed or is
unreachable. Every method returns explicit availability metadata so the UI
and Capacity Agent always know whether values are actual metrics or estimates.
"""

import logging
from typing import Any, Dict, List

import httpx

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class PrometheusService:
    """Queries Prometheus for CPU, memory, and container restart metrics."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.base_url = self.settings.prometheus_url.rstrip("/")
        self.timeout = self.settings.prometheus_timeout_seconds

    @property
    def configured(self) -> bool:
        return bool(self.base_url)

    def check_health(self) -> Dict[str, Any]:
        if not self.configured:
            return {
                "available": False,
                "configured": False,
                "url": "",
                "reason": "PROMETHEUS_URL is not configured. Core diagnostics still work without Prometheus.",
            }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(f"{self.base_url}/-/healthy")
                if resp.status_code == 200:
                    return {"available": True, "configured": True, "url": self.base_url, "reason": "ok"}
                return {
                    "available": False,
                    "configured": True,
                    "url": self.base_url,
                    "reason": f"Prometheus returned HTTP {resp.status_code}",
                }
        except Exception as exc:
            logger.warning("Prometheus health check failed: %s", exc)
            return {
                "available": False,
                "configured": True,
                "url": self.base_url,
                "reason": f"Prometheus unreachable: {exc}",
            }

    def query(self, promql: str) -> List[Dict[str, Any]]:
        if not self.configured:
            return []
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(f"{self.base_url}/api/v1/query", params={"query": promql})
                resp.raise_for_status()
                payload = resp.json()
                if payload.get("status") != "success":
                    return []
                return payload.get("data", {}).get("result", [])
        except Exception as exc:
            logger.warning("Prometheus query failed (%s): %s", promql, exc)
            return []

    def get_namespace_pod_metrics(self, namespace: str) -> Dict[str, Any]:
        """Return actual CPU (millicores) and Memory (MiB) usage per pod if available."""
        health = self.check_health()
        if not health["available"]:
            return {
                "available": False,
                "source": "none",
                "reason": health["reason"],
                "pods": {},
            }

        cpu_results = self.query(
            f'sum by (pod) (rate(container_cpu_usage_seconds_total{{namespace="{namespace}",container!=""}}[5m])) * 1000'
        )
        mem_results = self.query(
            f'sum by (pod) (container_memory_working_set_bytes{{namespace="{namespace}",container!=""}}) / 1048576'
        )
        restart_results = self.query(
            f'sum by (pod) (kube_pod_container_status_restarts_total{{namespace="{namespace}"}})'
        )

        pods: Dict[str, Dict[str, Any]] = {}
        for item in cpu_results:
            pod = item.get("metric", {}).get("pod")
            val = item.get("value", [None, None])[1]
            if pod and val is not None:
                pods.setdefault(pod, {})["cpu_millicores"] = round(float(val), 2)

        for item in mem_results:
            pod = item.get("metric", {}).get("pod")
            val = item.get("value", [None, None])[1]
            if pod and val is not None:
                pods.setdefault(pod, {})["memory_mi"] = round(float(val), 2)

        for item in restart_results:
            pod = item.get("metric", {}).get("pod")
            val = item.get("value", [None, None])[1]
            if pod and val is not None:
                pods.setdefault(pod, {})["restarts"] = int(float(val))

        return {
            "available": True,
            "source": "prometheus",
            "reason": "ok",
            "pods": pods,
        }

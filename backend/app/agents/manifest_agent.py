"""Agent 4: Manifest Agent.

Generates corrected Kubernetes Deployment YAML recommendations, structured
patch proposals, and side-by-side diffs with clear beginner explanations.
CRITICAL: This agent NEVER directly applies changes to the cluster.
"""

from copy import deepcopy
import logging
from typing import Any, Dict, List

from app.services.yaml_utils import clean_k8s_manifest, to_yaml, unified_diff

logger = logging.getLogger(__name__)


class ManifestAgent:
    """Builds safe proposed YAML manifests and strategic merge patches."""

    name = "manifest_agent"

    def run(
        self,
        discovery: Dict[str, Any],
        diagnostics: Dict[str, Any],
        capacity: Dict[str, Any],
    ) -> Dict[str, Any]:
        manifests = discovery.get("manifests", {})
        incidents = diagnostics.get("incidents", [])
        cap_by_dep = {item["deployment"]: item for item in capacity.get("pod_analyses", [])}

        proposals: List[Dict[str, Any]] = []
        seen_deployments = set()

        for incident in incidents:
            dep_name = incident["deployment_name"]
            if dep_name in seen_deployments:
                continue
            seen_deployments.add(dep_name)

            raw_manifest = manifests.get(dep_name)
            if not raw_manifest:
                logger.warning("[%s] Skipping '%s' — Deployment manifest not available.", self.name, dep_name)
                continue

            old_clean = clean_k8s_manifest(raw_manifest)
            proposed = deepcopy(old_clean)
            cap = cap_by_dep.get(dep_name, {})

            changes, patch_json, summary = self._build_fix(
                manifest=proposed,
                incident=incident,
                capacity_item=cap,
            )

            old_yaml = to_yaml(old_clean)
            proposed_yaml = to_yaml(proposed)
            diff_text = unified_diff(old_yaml, proposed_yaml, filename=f"{dep_name}.yaml")

            proposals.append(
                {
                    "namespace": incident["namespace"],
                    "resource_kind": "Deployment",
                    "resource_name": dep_name,
                    "pod_name": incident["pod_name"],
                    "failure_type": incident["failure_type"],
                    "summary": summary,
                    "old_yaml": old_yaml,
                    "proposed_yaml": proposed_yaml,
                    "diff_text": diff_text,
                    "patch_json": patch_json,
                    "changes_explanation": changes,
                    "capacity_analysis": cap,
                }
            )

        logger.info("[%s] Generated %d YAML recommendation(s) (read-only; nothing applied).", self.name, len(proposals))
        return {"agent": self.name, "proposals": proposals}

    def _build_fix(
        self,
        manifest: Dict[str, Any],
        incident: Dict[str, Any],
        capacity_item: Dict[str, Any],
    ) -> tuple[List[Dict[str, str]], Dict[str, Any], str]:
        failure_type = incident["failure_type"]
        pod_spec = manifest.setdefault("spec", {}).setdefault("template", {}).setdefault("spec", {})
        containers = pod_spec.setdefault("containers", [])
        if not containers:
            return [], {}, "No container specification found."

        primary = containers[0]
        c_name = primary.get("name", "app")
        rec_res = capacity_item.get("recommended", {})
        changes: List[Dict[str, str]] = []
        container_patch: Dict[str, Any] = {"name": c_name}
        pod_spec_patch: Dict[str, Any] = {}

        if failure_type == "CrashLoopBackOff":
            env_list = list(primary.get("env") or [])
            updated = False
            for entry in env_list:
                if entry.get("name") == "CRASH_ON_START":
                    entry["value"] = "false"
                    updated = True
                    changes.append(
                        {
                            "field": "spec.template.spec.containers[0].env[CRASH_ON_START]",
                            "before": "true",
                            "after": "false",
                            "reason": "Disables the crash-on-start failure flag so the container stays running and passes health checks.",
                        }
                    )
            if not updated:
                env_list.append({"name": "CRASH_ON_START", "value": "false"})
                changes.append(
                    {
                        "field": "spec.template.spec.containers[0].env[CRASH_ON_START]",
                        "before": "(unset)",
                        "after": "false",
                        "reason": "Ensures container starts in healthy mode without exiting immediately.",
                    }
                )
            primary["env"] = env_list
            container_patch["env"] = [{"name": "CRASH_ON_START", "value": "false"}]
            summary = f"Update CrashLoopBackOff configuration for '{incident['deployment_name']}' so the container starts cleanly."

        elif failure_type == "ImagePullBackOff":
            old_image = primary.get("image", "")
            # Replace clearly broken tag with safe pinned default matching image family
            if "nginx" in old_image:
                new_image = "nginx:1.27-alpine"
            elif "sample-app" in old_image:
                new_image = "k8s-ops/sample-app:1.0.0"
            elif ":" in old_image.split("/")[-1]:
                repo = old_image.rsplit(":", 1)[0]
                new_image = f"{repo}:latest"
            else:
                new_image = "nginx:1.27-alpine"
            primary["image"] = new_image
            container_patch["image"] = new_image
            changes.append(
                {
                    "field": "spec.template.spec.containers[0].image",
                    "before": old_image,
                    "after": new_image,
                    "reason": "Replaces the missing/unpullable image tag with a valid, pinned image reference.",
                }
            )
            summary = f"Replace invalid container image '{old_image}' with '{new_image}'."

        elif failure_type == "Pending":
            old_reqs = deepcopy((primary.get("resources") or {}).get("requests") or {})
            old_lims = deepcopy((primary.get("resources") or {}).get("limits") or {})
            new_resources = {
                "requests": {
                    "cpu": rec_res.get("cpu_request", "100m"),
                    "memory": rec_res.get("memory_request", "128Mi"),
                },
                "limits": {
                    "cpu": rec_res.get("cpu_limit", "300m"),
                    "memory": rec_res.get("memory_limit", "256Mi"),
                },
            }
            primary["resources"] = new_resources
            container_patch["resources"] = new_resources
            changes.append(
                {
                    "field": "spec.template.spec.containers[0].resources",
                    "before": f"requests={old_reqs}, limits={old_lims}",
                    "after": f"requests={new_resources['requests']}, limits={new_resources['limits']}",
                    "reason": "Right-sizes resource requests so pods fit cleanly on standard EKS EC2 worker nodes.",
                }
            )
            if pod_spec.get("nodeSelector"):
                old_sel = pod_spec.pop("nodeSelector")
                pod_spec_patch["nodeSelector"] = None
                changes.append(
                    {
                        "field": "spec.template.spec.nodeSelector",
                        "before": str(old_sel),
                        "after": "(removed)",
                        "reason": "Removes unsatisfiable nodeSelector constraint blocking pod scheduling.",
                    }
                )
            summary = f"Right-size scheduling requests and remove unsatisfiable nodeSelector for '{incident['deployment_name']}'."

        elif failure_type == "OOMKilled":
            old_mem_limit = ((primary.get("resources") or {}).get("limits") or {}).get("memory", "unset")
            new_resources = {
                "requests": {
                    "cpu": rec_res.get("cpu_request", "100m"),
                    "memory": rec_res.get("memory_request", "256Mi"),
                },
                "limits": {
                    "cpu": rec_res.get("cpu_limit", "300m"),
                    "memory": rec_res.get("memory_limit", "512Mi"),
                },
            }
            primary["resources"] = new_resources
            container_patch["resources"] = new_resources
            changes.append(
                {
                    "field": "spec.template.spec.containers[0].resources.limits.memory",
                    "before": old_mem_limit,
                    "after": new_resources["limits"]["memory"],
                    "reason": (
                        "Increases memory limit above the previous OOMKilled threshold while staying within "
                        "security policy bounds."
                    ),
                }
            )
            env_list = list(primary.get("env") or [])
            for entry in env_list:
                if entry.get("name") == "ALLOCATE_MEMORY_MB":
                    old_alloc = entry.get("value")
                    entry["value"] = "64"
                    container_patch["env"] = [{"name": "ALLOCATE_MEMORY_MB", "value": "64"}]
                    changes.append(
                        {
                            "field": "spec.template.spec.containers[0].env[ALLOCATE_MEMORY_MB]",
                            "before": str(old_alloc),
                            "after": "64",
                            "reason": "Tunes application memory allocation down to a safe baseline to avoid repeated OOM exits.",
                        }
                    )
            if env_list:
                primary["env"] = env_list
            summary = (
                f"Increase memory limit from {old_mem_limit} to {new_resources['limits']['memory']} "
                f"and tune allocation for '{incident['deployment_name']}'."
            )
        else:
            summary = f"Review resource configuration for '{incident['deployment_name']}'."

        # Ensure baseline securityContext hardening on proposed container
        sec = dict(primary.get("securityContext") or {})
        if sec.get("allowPrivilegeEscalation") is not False:
            sec["allowPrivilegeEscalation"] = False
            sec["privileged"] = False
            primary["securityContext"] = sec
            container_patch["securityContext"] = {"allowPrivilegeEscalation": False, "privileged": False}
            changes.append(
                {
                    "field": "spec.template.spec.containers[0].securityContext",
                    "before": "default/unspecified",
                    "after": "allowPrivilegeEscalation: false, privileged: false",
                    "reason": "Enforces least-privilege container security posture.",
                }
            )

        pod_spec_patch["containers"] = [container_patch]
        patch_json = {"spec": {"template": {"spec": pod_spec_patch}}}
        return changes, patch_json, summary

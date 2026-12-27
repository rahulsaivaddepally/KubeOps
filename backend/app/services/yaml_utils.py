"""YAML helpers for cleaning Kubernetes manifests and computing diffs."""

import difflib
from typing import Any, Dict

import yaml

from app.security.sanitizer import sanitize_manifest_dict

_NOISY_METADATA_KEYS = {
    "managedFields",
    "resourceVersion",
    "uid",
    "selfLink",
    "generation",
    "creationTimestamp",
}


def clean_k8s_manifest(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Strip noisy server-generated fields so YAML diffs stay readable."""
    cleaned = dict(manifest)
    cleaned.pop("status", None)
    metadata = dict(cleaned.get("metadata") or {})
    for key in _NOISY_METADATA_KEYS:
        metadata.pop(key, None)
    annotations = dict(metadata.get("annotations") or {})
    annotations.pop("kubectl.kubernetes.io/last-applied-configuration", None)
    if annotations:
        metadata["annotations"] = annotations
    else:
        metadata.pop("annotations", None)
    cleaned["metadata"] = metadata
    return sanitize_manifest_dict(cleaned)


def to_yaml(data: Dict[str, Any]) -> str:
    """Serialize a Python dict into clean, deterministic YAML."""
    return yaml.safe_dump(data, sort_keys=False, default_flow_style=False)


def unified_diff(old_yaml: str, new_yaml: str, filename: str = "deployment.yaml") -> str:
    """Generate a human-readable unified diff between old and proposed YAML."""
    diff_lines = difflib.unified_diff(
        old_yaml.splitlines(),
        new_yaml.splitlines(),
        fromfile=f"current/{filename}",
        tofile=f"proposed/{filename}",
        lineterm="",
    )
    return "\n".join(diff_lines)

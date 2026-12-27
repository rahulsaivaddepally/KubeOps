"""Namespace-scoped RBAC guardrails enforced server-side.

These Python checks work *together with* real Kubernetes RBAC Roles and
RoleBindings (defense in depth). Even if a bug or prompt injection tried to
modify `test-team`, `kube-system`, or a `Secret`, it is rejected here AND by
the Kubernetes API server in EKS.
"""

from dataclasses import dataclass
from typing import List, Set

from app.config import Settings, get_settings

READ_VERBS: Set[str] = {"get", "list", "watch"}
WRITE_VERBS: Set[str] = {"patch", "update", "create", "delete"}
ALLOWED_REMEDIATION_KINDS: Set[str] = {"Deployment"}
ALLOWED_REMEDIATION_VERBS: Set[str] = {"patch"}
PROTECTED_SYSTEM_NAMESPACES: Set[str] = {"kube-system", "kube-public", "kube-node-lease"}


@dataclass
class AccessDecision:
    allowed: bool
    namespace: str
    resource_kind: str
    verb: str
    reason: str


class RBACGuard:
    """Enforces least-privilege namespace and resource-type boundaries."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    @property
    def readonly_namespaces(self) -> List[str]:
        return self.settings.readonly_namespace_list

    @property
    def allowed_remediation_namespaces(self) -> List[str]:
        return self.settings.allowed_namespace_list

    def can_discover(self, namespace: str) -> AccessDecision:
        if namespace in PROTECTED_SYSTEM_NAMESPACES:
            return AccessDecision(
                allowed=False,
                namespace=namespace,
                resource_kind="Namespace",
                verb="list",
                reason=f"Discovery in protected system namespace '{namespace}' is blocked.",
            )
        if namespace not in self.readonly_namespaces:
            return AccessDecision(
                allowed=False,
                namespace=namespace,
                resource_kind="Namespace",
                verb="list",
                reason=(
                    f"Namespace '{namespace}' is not in READONLY_NAMESPACES "
                    f"({', '.join(self.readonly_namespaces)})."
                ),
            )
        return AccessDecision(
            allowed=True,
            namespace=namespace,
            resource_kind="Namespace",
            verb="list",
            reason=f"Read-only discovery is permitted in namespace '{namespace}'.",
        )

    def can_remediate(self, namespace: str, resource_kind: str = "Deployment", verb: str = "patch") -> AccessDecision:
        if not self.settings.remediation_enabled:
            return AccessDecision(
                allowed=False,
                namespace=namespace,
                resource_kind=resource_kind,
                verb=verb,
                reason="Remediation is globally disabled (REMEDIATION_ENABLED=false).",
            )
        if namespace in PROTECTED_SYSTEM_NAMESPACES:
            return AccessDecision(
                allowed=False,
                namespace=namespace,
                resource_kind=resource_kind,
                verb=verb,
                reason=f"Modification of protected system namespace '{namespace}' is strictly forbidden.",
            )
        if namespace not in self.allowed_remediation_namespaces:
            return AccessDecision(
                allowed=False,
                namespace=namespace,
                resource_kind=resource_kind,
                verb=verb,
                reason=(
                    f"Cross-namespace write denied: namespace '{namespace}' is not in "
                    f"ALLOWED_NAMESPACES ({', '.join(self.allowed_remediation_namespaces)})."
                ),
            )
        if resource_kind not in ALLOWED_REMEDIATION_KINDS:
            return AccessDecision(
                allowed=False,
                namespace=namespace,
                resource_kind=resource_kind,
                verb=verb,
                reason=(
                    f"Resource kind '{resource_kind}' is not permitted for automated remediation. "
                    f"Allowed kinds: {', '.join(sorted(ALLOWED_REMEDIATION_KINDS))}."
                ),
            )
        if verb not in ALLOWED_REMEDIATION_VERBS:
            return AccessDecision(
                allowed=False,
                namespace=namespace,
                resource_kind=resource_kind,
                verb=verb,
                reason=(
                    f"Verb '{verb}' is not permitted for remediation. "
                    f"Allowed verbs: {', '.join(sorted(ALLOWED_REMEDIATION_VERBS))}."
                ),
            )
        return AccessDecision(
            allowed=True,
            namespace=namespace,
            resource_kind=resource_kind,
            verb=verb,
            reason=f"Remediation ({verb} {resource_kind}) is permitted in namespace '{namespace}'.",
        )

    def check_access(self, namespace: str, resource_kind: str, verb: str) -> AccessDecision:
        if verb in READ_VERBS:
            return self.can_discover(namespace)
        return self.can_remediate(namespace, resource_kind=resource_kind, verb=verb)

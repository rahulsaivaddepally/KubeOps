# Security Design & RBAC Verification

Security is built in using **defense in depth** — multiple independent layers protect your Kubernetes cluster even if one layer is misconfigured.

---

## 1. Namespace-Scoped Least-Privilege RBAC

We **never** grant `cluster-admin` to this application.

| ServiceAccount | Namespace Scope | Allowed Resources & Verbs | Denied |
|----------------|-----------------|---------------------------|--------|
| `k8s-ops-discovery` (`kubernetes/rbac/readonly-discovery-rbac.yaml`) | `dev-team`, `test-team` | `get/list/watch` pods, pods/log, services, events, configmaps, deployments, replicasets, metrics | ALL writes, ALL `secrets`, `kube-system` |
| `k8s-ops-remediator` (`kubernetes/rbac/remediation-rbac.yaml`) | `dev-team` **ONLY** | `get/list/patch` on `deployments`; `get/list` pods, logs, services, events | **ALL writes in `test-team`**, `delete`, `secrets`, `kube-system` |

### Proof Commands (Run on EKS)
```bash
kubectl auth can-i patch deployments -n dev-team --as=system:serviceaccount:k8s-ops:k8s-ops-remediator   # yes
kubectl auth can-i patch deployments -n test-team --as=system:serviceaccount:k8s-ops:k8s-ops-remediator  # no
kubectl auth can-i delete deployments -n dev-team --as=system:serviceaccount:k8s-ops:k8s-ops-remediator  # no
kubectl auth can-i get secrets -n dev-team --as=system:serviceaccount:k8s-ops:k8s-ops-remediator         # no
```

Automated proof also lives in `tests/test_rbac.py` and `tests/test_policy.py`.

---

## 2. Four Server-Side Remediation Gates

Before `backend/app/security/remediation_executor.py` patches any Deployment, it enforces:
1. **Explicit Human Approval:** Queries `approval_records` in PostgreSQL and refuses if no `approved` decision exists.
2. **RBAC Namespace & Kind Check:** Confirms target namespace is in `ALLOWED_NAMESPACES` (`dev-team`) and kind is `Deployment` with verb `patch`.
3. **Policy Engine Re-validation:** Parses and re-validates the full proposed YAML immediately before patching.
4. **Structured Patch Only:** Calls the Kubernetes Python client `patch_namespaced_deployment` — never shell commands (`kubectl` / `os.system` / `subprocess`).

---

## 3. Policy Engine Rules (`backend/app/security/policy_engine.py`)

Proposed manifests are rejected if they contain:
- Invalid YAML or non-`Deployment` resource kinds (e.g., `Secret`, `ClusterRole`).
- Unauthorized namespaces (e.g., `test-team`, `kube-system`).
- `privileged: true` or `allowPrivilegeEscalation: true`.
- Explicit `runAsUser: 0` (root).
- `hostNetwork: true`, `hostPID: true`, `hostIPC: true`, or `hostPath` volumes.
- Dangerous Linux capabilities (`ALL`, `SYS_ADMIN`, `NET_ADMIN`, `SYS_PTRACE`, `SYS_MODULE`, `DAC_OVERRIDE`).
- Plaintext sensitive env vars (`PASSWORD`, `SECRET`, `TOKEN`, `API_KEY`, etc.).
- Missing CPU/memory requests or limits, requests > limits, or limits exceeding `MAX_CPU_LIMIT_MILLICORES` / `MAX_MEMORY_LIMIT_MI`.

---

## 4. Secrets Management

- Never store AWS keys, database passwords, or LLM API keys inside source code, Docker images, or the React frontend.
- For AWS EKS production:
  - Use **IRSA** (IAM Roles for Service Accounts) for AWS Bedrock access.
  - Store DB passwords and LLM API keys in **AWS Secrets Manager** and sync them into Kubernetes via **External Secrets Operator** or **AWS Secrets Store CSI Driver**.
  - Use **GitHub OIDC** (`.github/workflows/build-and-push.yml`) instead of static AWS access keys.
- `backend/app/security/sanitizer.py` and `logging_config.py` redact sensitive keys/tokens from logs, YAML previews, and audit logs.

# Troubleshooting & Failure Scenario Guide

## Reproducing the 4 Failure Scenarios

All scenarios run safely inside `dev-team` with strict resource caps so they **never destabilize the cluster**.

| Scenario | File | What Breaks | How to Inspect |
|----------|------|-------------|----------------|
| 1. `CrashLoopBackOff` | `kubernetes/failure-scenarios/scenario-1-crashloop.yaml` | `CRASH_ON_START=true` forces exit code `1` | `kubectl -n dev-team logs -l app=crashloop-demo --previous` |
| 2. `ImagePullBackOff` | `kubernetes/failure-scenarios/scenario-2-imagepull.yaml` | Tag `nginx:this-tag-does-not-exist-999` doesn't exist | `kubectl -n dev-team describe pod -l app=imagepull-demo` |
| 3. `Pending` | `kubernetes/failure-scenarios/scenario-3-pending.yaml` | Requests `64` CPU, `256Gi` RAM + missing `nodeSelector` | `kubectl -n dev-team describe pod -l app=pending-demo` |
| 4. `OOMKilled` | `kubernetes/failure-scenarios/scenario-4-oomkilled.yaml` | Allocates `200MB` RAM inside a `128Mi` limit → exit code `137` | `kubectl -n dev-team describe pod -l app=oomkilled-demo` |

In **Mock Mode**, all 4 scenarios are pre-loaded in `dev-team`. After remediating them, click **Reset Demo Failures** on the Overview page to practice again!

---

## Common Setup Issues

### 1. Dashboard shows "Failed to load data from FastAPI backend"
- Make sure the backend is running on `http://localhost:8000` (`curl http://localhost:8000/api/health`).
- Check `CORS_ORIGINS` includes your frontend URL (`http://localhost:5173` for Vite dev or `http://localhost:8080` for Docker Compose).

### 2. "Prometheus: Optional (Offline)" in top bar
- This is **normal** during initial setup. Prometheus is optional; Diagnostics, AI Analysis (labeled `estimate`), Manifests, Policy checks, Approvals, Remediation, and Verification all work without Prometheus.
- To enable live metrics, install `kube-prometheus-stack` and set `PROMETHEUS_URL`.

### 3. `docker build` fails in AWS CloudShell
- CloudShell does **not** include a Docker daemon. Use GitHub Actions (`.github/workflows/build-and-push.yml`) or AWS CodeBuild (see `docs/AWS_DEPLOYMENT.md`).

### 4. `psycopg` or PostgreSQL connection refused
- Verify PostgreSQL is running (`docker compose ps`) and `DATABASE_URL` matches user/password/host.
- For quick local Python testing without PostgreSQL, set `DATABASE_URL=sqlite:///./k8s_ops.db`.

### 5. `PermissionError: Cross-namespace write denied`
- This is **expected behavior** when attempting to patch `test-team` or `kube-system`! Only `dev-team` is listed in `ALLOWED_NAMESPACES`.

### 6. EKS pods stuck in `ImagePullBackOff` for our own app images
- Verify the ECR image URL in `kubernetes/backend/deployment.yaml` and `kubernetes/frontend/deployment.yaml` uses your real 12-digit AWS account ID and region.
- Confirm your EC2 node group IAM role has `AmazonEC2ContainerRegistryReadOnly`.

### 7. PowerShell blocks `.venv\Scripts\Activate.ps1`
- Run once in PowerShell:
  ```powershell
  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
  ```

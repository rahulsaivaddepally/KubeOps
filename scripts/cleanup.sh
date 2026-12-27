#!/usr/bin/env bash
# ============================================================================
# Cleanup sample failure scenarios (safe default).
# Pass --all to also remove the platform namespaces.
# ============================================================================
set -euo pipefail

echo "Removing sample failure scenarios from dev-team..."
kubectl delete -f kubernetes/failure-scenarios/ --ignore-not-found=true

if [[ "${1:-}" == "--all" ]]; then
  read -r -p "Are you sure you want to delete k8s-ops, dev-team, and test-team namespaces? (yes/no): " CONFIRM
  if [[ "$CONFIRM" == "yes" ]]; then
    kubectl delete namespace k8s-ops dev-team test-team --ignore-not-found=true
    echo "Platform namespaces deleted."
  else
    echo "Cancelled full cleanup."
  fi
fi

echo "Cleanup complete."

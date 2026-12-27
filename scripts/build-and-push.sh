#!/usr/bin/env bash
# ============================================================================
# Build and push Docker images to AWS ECR.
# NOTE: AWS CloudShell does NOT include a local Docker daemon.
# Run this script from a machine with Docker installed (local laptop / EC2),
# OR use the included GitHub Actions workflow (.github/workflows/build-and-push.yml)
# or AWS CodeBuild (see docs/AWS_DEPLOYMENT.md).
# ============================================================================
set -euo pipefail

AWS_REGION="${AWS_REGION:-us-east-1}"
AWS_ACCOUNT_ID="${AWS_ACCOUNT_ID:-}"
IMAGE_TAG="${IMAGE_TAG:-1.0.0}"

if [[ -z "$AWS_ACCOUNT_ID" ]]; then
  echo "ERROR: Set AWS_ACCOUNT_ID first (example: export AWS_ACCOUNT_ID=123456789012)"
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: Docker is not installed in this environment (CloudShell does not support docker build)."
  echo "Use GitHub Actions (.github/workflows/build-and-push.yml) or AWS CodeBuild instead."
  exit 1
fi

ECR_REGISTRY="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

echo "Logging into Amazon ECR: ${ECR_REGISTRY}"
aws ecr get-login-password --region "${AWS_REGION}" | \
  docker login --username AWS --password-stdin "${ECR_REGISTRY}"

echo "Building & pushing backend image..."
docker build -f backend/Dockerfile -t "${ECR_REGISTRY}/k8s-ops-backend:${IMAGE_TAG}" .
docker push "${ECR_REGISTRY}/k8s-ops-backend:${IMAGE_TAG}"

echo "Building & pushing frontend image..."
docker build -f frontend/Dockerfile --build-arg VITE_API_BASE_URL="" -t "${ECR_REGISTRY}/k8s-ops-frontend:${IMAGE_TAG}" frontend
docker push "${ECR_REGISTRY}/k8s-ops-frontend:${IMAGE_TAG}"

echo "Building & pushing sample-app image..."
docker build -f sample-app/Dockerfile -t "${ECR_REGISTRY}/k8s-ops-sample-app:${IMAGE_TAG}" sample-app
docker push "${ECR_REGISTRY}/k8s-ops-sample-app:${IMAGE_TAG}"

echo "Done! All 3 images pushed with tag '${IMAGE_TAG}'."

"""Tests for Agent 5: Policy Agent & PolicyEngine security validation."""

VALID_DEPLOYMENT_YAML = """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: safe-app
  namespace: dev-team
spec:
  replicas: 1
  template:
    spec:
      containers:
        - name: app
          image: nginx:1.27-alpine
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 300m
              memory: 256Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
"""


def test_policy_accepts_compliant_deployment(policy_engine):
    result = policy_engine.validate_manifest_yaml(VALID_DEPLOYMENT_YAML, target_namespace="dev-team")
    assert result.passed is True
    assert result.violations == []


def test_policy_rejects_privileged_container(policy_engine):
    bad = VALID_DEPLOYMENT_YAML.replace("privileged: false", "privileged: true")
    result = policy_engine.validate_manifest_yaml(bad, target_namespace="dev-team")
    assert result.passed is False
    assert any(v.rule == "PRIVILEGED_CONTAINER" for v in result.violations)


def test_policy_rejects_dangerous_capabilities(policy_engine):
    bad = VALID_DEPLOYMENT_YAML + "\n            capabilities:\n              add: ['SYS_ADMIN']\n"
    result = policy_engine.validate_manifest_yaml(bad, target_namespace="dev-team")
    assert result.passed is False
    assert any(v.rule == "DANGEROUS_CAPABILITIES" for v in result.violations)


def test_policy_rejects_host_network(policy_engine):
    bad = VALID_DEPLOYMENT_YAML.replace("containers:", "hostNetwork: true\n      containers:")
    result = policy_engine.validate_manifest_yaml(bad, target_namespace="dev-team")
    assert result.passed is False
    assert any(v.rule == "FORBIDDEN_HOSTNETWORK" for v in result.violations)


def test_policy_rejects_excessive_memory_limit(policy_engine):
    bad = VALID_DEPLOYMENT_YAML.replace("memory: 256Mi", "memory: 8Gi")
    result = policy_engine.validate_manifest_yaml(bad, target_namespace="dev-team")
    assert result.passed is False
    assert any(v.rule == "MEMORY_LIMIT_EXCEEDED" for v in result.violations)


def test_policy_rejects_disallowed_kind(policy_engine):
    secret_yaml = """
apiVersion: v1
kind: Secret
metadata:
  name: db-secret
  namespace: dev-team
stringData:
  password: secret
"""
    result = policy_engine.validate_manifest_yaml(secret_yaml, target_namespace="dev-team")
    assert result.passed is False
    assert any(v.rule == "DISALLOWED_KIND" for v in result.violations)


def test_policy_rejects_cross_namespace_test_team(policy_engine):
    bad = VALID_DEPLOYMENT_YAML.replace("namespace: dev-team", "namespace: test-team")
    result = policy_engine.validate_manifest_yaml(bad, target_namespace="test-team")
    assert result.passed is False
    assert any(v.rule == "RBAC_DENIED" for v in result.violations)

"""Tests for Agent 1: Discovery Agent."""

from app.agents.discovery_agent import DiscoveryAgent
from app.security.sanitizer import sanitize_container_env


def test_discovery_collects_workloads_events_logs_and_resources(mock_client):
    agent = DiscoveryAgent(mock_client)
    result = agent.run(namespace="dev-team")

    assert result["is_mock"] is True
    assert result["data_source"] == "mock"
    assert "dev-team" in result["namespaces"]
    assert "test-team" in result["namespaces"]

    dep_names = {d["name"] for d in result["deployments"]}
    assert {"crashloop-demo", "imagepull-demo", "pending-demo", "oomkilled-demo"} == dep_names
    assert len(result["pods"]) == 4
    assert len(result["events"]) >= 4
    assert len(result["pod_logs"]) == 4
    assert len(result["resource_configs"]) == 4


def test_discovery_filters_target_deployment(mock_client):
    agent = DiscoveryAgent(mock_client)
    result = agent.run(namespace="dev-team", target_deployment="imagepull-demo")

    assert len(result["deployments"]) == 1
    assert result["deployments"][0]["name"] == "imagepull-demo"
    assert len(result["pods"]) == 1


def test_secret_env_vars_are_redacted():
    raw_env = [
        {"name": "APP_NAME", "value": "demo"},
        {"name": "DB_PASSWORD", "value": "super-secret-value"},
        {"name": "OPENAI_API_KEY", "value": "sk-123456"},
    ]
    cleaned = sanitize_container_env(raw_env)
    assert cleaned[0]["value"] == "demo"
    assert cleaned[1]["value"] == "[REDACTED]"
    assert cleaned[2]["value"] == "[REDACTED]"

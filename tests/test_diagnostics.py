"""Tests for Agent 2: Diagnostics Agent & Agent 3: Capacity Agent."""

from app.agents.capacity_agent import CapacityAgent
from app.agents.diagnostics_agent import DiagnosticsAgent
from app.agents.discovery_agent import DiscoveryAgent
from app.services.llm_service import LLMService
from app.services.prometheus_service import PrometheusService


def test_diagnostics_identifies_all_four_failure_scenarios(mock_client, test_settings):
    discovery = DiscoveryAgent(mock_client).run("dev-team")
    diagnostics = DiagnosticsAgent(LLMService(test_settings)).run(discovery)

    by_dep = {inc["deployment_name"]: inc for inc in diagnostics["incidents"]}
    assert by_dep["crashloop-demo"]["failure_type"] == "CrashLoopBackOff"
    assert by_dep["imagepull-demo"]["failure_type"] == "ImagePullBackOff"
    assert by_dep["pending-demo"]["failure_type"] == "Pending"
    assert by_dep["oomkilled-demo"]["failure_type"] == "OOMKilled"
    assert by_dep["oomkilled-demo"]["severity"] == "critical"

    for inc in diagnostics["incidents"]:
        assert len(inc["evidence"]) >= 1
        assert len(inc["ai_explanation"]) > 20


def test_diagnostics_reports_zero_incidents_for_healthy_namespace(mock_client, test_settings):
    discovery = DiscoveryAgent(mock_client).run("test-team")
    diagnostics = DiagnosticsAgent(LLMService(test_settings)).run(discovery)
    assert diagnostics["incidents"] == []


def test_capacity_agent_labels_estimates_when_prometheus_unavailable(mock_client, test_settings):
    discovery = DiscoveryAgent(mock_client).run("dev-team")
    diagnostics = DiagnosticsAgent(LLMService(test_settings)).run(discovery)
    capacity = CapacityAgent(mock_client, PrometheusService(test_settings)).run(discovery, diagnostics)

    assert capacity["prometheus_available"] is False
    assert capacity["metrics_source"] == "none"
    for item in capacity["pod_analyses"]:
        assert item["data_type"] == "estimate"
        assert item["actual_usage"] is None

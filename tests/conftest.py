"""Shared pytest fixtures for root integration tests."""

from pathlib import Path
import sys

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure `backend/app` is importable when running `pytest` from repository root
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.database.session import Base
from app.kubernetes.cluster_client import KubernetesClusterClient, reset_mock_cluster
from app.security.policy_engine import PolicyEngine
from app.security.rbac import RBACGuard


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        database_url="sqlite:///:memory:",
        k8s_mode="mock",
        ai_provider="mock",
        readonly_namespaces="dev-team,test-team,default",
        allowed_namespaces="dev-team",
        remediation_enabled=True,
        max_cpu_limit_millicores=2000,
        max_memory_limit_mi=2048,
        prometheus_url="",
    )


@pytest.fixture()
def mock_client(test_settings: Settings) -> KubernetesClusterClient:
    reset_mock_cluster()
    rbac = RBACGuard(test_settings)
    return KubernetesClusterClient(settings=test_settings, rbac=rbac)


@pytest.fixture()
def policy_engine(test_settings: Settings) -> PolicyEngine:
    return PolicyEngine(settings=test_settings, rbac=RBACGuard(test_settings))


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()

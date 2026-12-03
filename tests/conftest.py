
import pytest
from fastapi.testclient import TestClient
from src.voiceguard import main as main_module
from src.voiceguard.store import AuditStore


TEST_API_KEY = "test-voxsentinel-key"


@pytest.fixture
def api_key():
    return TEST_API_KEY


@pytest.fixture
def setup_test_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("VOXSENTINEL_API_KEY", TEST_API_KEY)

    test_store = AuditStore(str(tmp_path / "voiceguard.db"))
    monkeypatch.setattr(main_module, "store", test_store)


@pytest.fixture
def client(setup_test_environment, api_key):
    with TestClient(
        main_module.app,
        headers={"X-API-Key": api_key}
    ) as test_client:
        yield test_client


@pytest.fixture
def unauthenticated_client(setup_test_environment):
    with TestClient(main_module.app) as test_client:
        yield test_client

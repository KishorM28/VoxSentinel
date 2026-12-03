import pytest
from fastapi.testclient import TestClient
from src.voiceguard import main as main_module
from src.voiceguard.store import AuditStore


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_store = AuditStore(str(tmp_path / "voiceguard.db"))
    monkeypatch.setattr(main_module, "store", test_store)
    with TestClient(main_module.app) as test_client:
        yield test_client

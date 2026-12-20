import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Tests never use a real key or network: start with no key configured."""
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, text="Fake model answer.", exc=None):
        self.text, self.exc, self.calls = text, exc, []

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.exc:
            raise self.exc
        return FakeResponse(self.text)


class FakeClient:
    def __init__(self, text="Fake model answer.", exc=None):
        self.models = FakeModels(text, exc)


@pytest.fixture
def fake_gemini(monkeypatch):
    """Configure a dummy key and swap the real Gemini client for a fake one."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    holder = {"client": FakeClient()}
    monkeypatch.setattr("backend.agent._client_for", lambda *a, **k: holder["client"])
    return holder

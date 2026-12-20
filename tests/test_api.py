from google.genai import errors as genai_errors

from tests.conftest import FakeClient


# ---------------------------------------------------------------- basic routes
def test_health_ok_without_key(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["gemini_api_key_configured"] is False


def test_health_reports_key_configured(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "abc123")
    assert client.get("/health").json()["gemini_api_key_configured"] is True


def test_placeholder_key_counts_as_missing(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "your_gemini_api_key_here")
    assert client.get("/health").json()["gemini_api_key_configured"] is False


def test_health_never_leaks_key(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-value")
    assert "super-secret-value" not in client.get("/health").text


def test_frontend_is_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "Medical Lab Assistant" in r.text
    assert client.get("/static/style.css").status_code == 200
    js = client.get("/static/script.js")
    assert js.status_code == 200 and 'fetch(API_URL' in js.text


def test_frontend_contains_no_api_key_reference(client):
    js = client.get("/static/script.js").text + client.get("/").text
    assert "GEMINI_API_KEY" not in js and "AIza" not in js


def test_swagger_docs_available(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


# ------------------------------------------------------------ input validation
def test_chat_rejects_empty_message(client):
    r = client.post("/chat", json={"message": "   "})
    assert r.status_code == 422
    assert "empty" in r.json()["detail"].lower()


def test_chat_rejects_missing_message(client):
    assert client.post("/chat", json={}).status_code == 422


def test_chat_rejects_too_long_message(client):
    r = client.post("/chat", json={"message": "a" * 2001})
    assert r.status_code == 422
    assert "too long" in r.json()["detail"].lower()


def test_chat_rejects_bad_history_role(client):
    r = client.post("/chat", json={"message": "hi", "history": [{"role": "system", "content": "x"}]})
    assert r.status_code == 422


def test_chat_rejects_oversized_history(client):
    history = [{"role": "user", "content": "x"}] * 21
    assert client.post("/chat", json={"message": "hi", "history": history}).status_code == 422


def test_chat_rejects_non_json(client):
    r = client.post("/chat", content="not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_chat_method_not_allowed(client):
    assert client.get("/chat").status_code == 405


# ------------------------------------------------------------- missing API key
def test_chat_without_api_key_returns_503(client):
    r = client.post("/chat", json={"message": "What is a CBC?"})
    assert r.status_code == 503
    assert "GEMINI_API_KEY" in r.json()["detail"]


# ------------------------------------------------------------------ happy path
def test_chat_success_returns_reply_and_references(client, fake_gemini):
    fake_gemini["client"] = FakeClient(text="A CBC counts blood cells.")
    r = client.post("/chat", json={"message": "What is a CBC?"})
    assert r.status_code == 200
    body = r.json()
    assert body["reply"] == "A CBC counts blood cells."
    assert body["references"][0]["url"] == "https://medlineplus.gov/lab-tests/complete-blood-count-cbc/"
    assert "not medical advice" in body["disclaimer"].lower()


def test_chat_sends_system_prompt_context_and_history(client, fake_gemini):
    fake = FakeClient()
    fake_gemini["client"] = fake
    history = [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello!"}]
    r = client.post("/chat", json={"message": "Explain ESR", "history": history})
    assert r.status_code == 200
    call = fake.models.calls[0]
    assert "NOT a doctor" in call["config"].system_instruction
    assert [c.role for c in call["contents"]] == ["user", "model", "user"]
    last_text = call["contents"][-1].parts[0].text
    assert "REFERENCE CONTEXT" in last_text and "Erythrocyte Sedimentation Rate" in last_text


def test_unrelated_question_gets_no_references(client, fake_gemini):
    r = client.post("/chat", json={"message": "Tell me a joke about cats"})
    assert r.status_code == 200
    assert r.json()["references"] == []


def test_follow_up_uses_history_for_context(client, fake_gemini):
    history = [{"role": "user", "content": "Tell me about vitamin D"}, {"role": "assistant", "content": "..."}]
    r = client.post("/chat", json={"message": "How is the sample taken?", "history": history})
    assert r.json()["references"][0]["url"].endswith("vitamin-d-test/")


# ---------------------------------------------------------------- upstream errors
def _api_error(code):
    return genai_errors.APIError(code, {"error": {"code": code, "message": "boom", "status": "X"}})


def test_rate_limit_maps_to_429(client, fake_gemini):
    fake_gemini["client"] = FakeClient(exc=_api_error(429))
    r = client.post("/chat", json={"message": "What is ESR?"})
    assert r.status_code == 429
    assert "rate limit" in r.json()["detail"].lower()


def test_invalid_key_maps_to_502_without_leaking(client, fake_gemini):
    fake_gemini["client"] = FakeClient(exc=_api_error(403))
    r = client.post("/chat", json={"message": "What is ESR?"})
    assert r.status_code == 502
    assert "test-key-not-real" not in r.text


def test_server_error_maps_to_503(client, fake_gemini):
    fake_gemini["client"] = FakeClient(exc=_api_error(500))
    assert client.post("/chat", json={"message": "What is ESR?"}).status_code == 503


def test_network_failure_maps_to_502(client, fake_gemini):
    fake_gemini["client"] = FakeClient(exc=ConnectionError("down"))
    r = client.post("/chat", json={"message": "What is ESR?"})
    assert r.status_code == 502
    assert "could not reach" in r.json()["detail"].lower()


def test_empty_model_answer_is_handled(client, fake_gemini):
    fake_gemini["client"] = FakeClient(text="")
    r = client.post("/chat", json={"message": "What is ESR?"})
    assert r.status_code == 502
    assert "empty" in r.json()["detail"].lower()


# --------------------------------------------------------------------------- CORS
def test_cors_allows_configured_origin_only(client):
    ok = client.get("/health", headers={"Origin": "http://localhost:8000"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:8000"
    bad = client.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in bad.headers

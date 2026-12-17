import httpx, pandas as pd, pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.llm import OpenAICompatibleProvider

def sample_df():
    idx = pd.date_range("2026-02-01 00:00", periods=4, freq="1h", tz="America/Bogota")
    return pd.DataFrame({"timestamp": idx, "value": [10, 10, 20, 20]})

@pytest.fixture(autouse=True)
def no_env_keys(monkeypatch):
    for var in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL"):
        monkeypatch.delenv(var, raising=False)

def test_chat_without_key_uses_deterministic():
    client = TestClient(create_app(sample_df()))
    r = client.post("/api/chat", json={"question": "¿Cuál fue el máximo y cuándo?"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "deterministic" and body["intent"] == "maximo" and "20" in body["answer"]

# Faithful rewrite preserving numbers: "El promedio del rango es 15 tiendas visibles." (mediana 15 from the draft also preserved, so the numeric guard passes)
def test_chat_llm_success_rewrites_deterministic_draft(monkeypatch):
    def ok_handler(request):
        assert request.url.path.endswith("/chat/completions")
        assert request.headers["Authorization"] == "Bearer test-key"
        return httpx.Response(200, json={"choices": [{"message": {"content": "El promedio del rango es 15 tiendas visibles (mediana 15)."}}]})
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", "test-key", "fake-model",
                                        transport=httpx.MockTransport(ok_handler))
    monkeypatch.setattr("app.chat.provider_from_env", lambda: provider)
    body = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "¿Cuál es el promedio en el rango?"}).json()
    assert body["mode"] == "llm" and body["intent"] == "promedio" and body["answer"] == "El promedio del rango es 15 tiendas visibles (mediana 15)."

def test_chat_llm_changed_figure_falls_back(monkeypatch):
    def changed_handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "El promedio del rango es 999 tiendas visibles."}}]})
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", "test-key", "fake-model",
                                        transport=httpx.MockTransport(changed_handler))
    monkeypatch.setattr("app.chat.provider_from_env", lambda: provider)
    body = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "¿Cuál es el promedio en el rango?"}).json()
    assert body["mode"] == "deterministic" and body["intent"] == "promedio" and "999" not in body["answer"] and "15" in body["answer"]

def test_chat_llm_provider_failure_falls_back(monkeypatch):
    def fail_handler(request):
        return httpx.Response(500, json={"error": "boom"})
    provider500 = OpenAICompatibleProvider("https://llm.example.com/v1", "test-key", "fake-model",
                                           transport=httpx.MockTransport(fail_handler))
    monkeypatch.setattr("app.chat.provider_from_env", lambda: provider500)
    body2 = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "¿Cuál fue el máximo y cuándo?"}).json()
    assert body2["mode"] == "deterministic" and "20" in body2["answer"]

def test_chat_out_of_scope_never_calls_llm(monkeypatch):
    class ExplodingProvider:
        def complete(self, question, facts):
            raise AssertionError("LLM must not be called for fuera_de_alcance")
    monkeypatch.setattr("app.chat.provider_from_env", lambda: ExplodingProvider())
    body = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "Predice qué pasará mañana"}).json()
    assert body["mode"] == "deterministic" and body["intent"] == "fuera_de_alcance"

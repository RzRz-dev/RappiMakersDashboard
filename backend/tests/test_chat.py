import json, logging, httpx, pandas as pd, pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.chat import answer_chat, build_facts, numeric_tokens
from app.llm import OpenAICompatibleProvider, ProviderError, provider_from_env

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
    calls = []
    class RecordingProvider:
        def complete(self, question, facts):
            calls.append((question, facts))
            return "respuesta reescrita"
    monkeypatch.setattr("app.chat.provider_from_env", lambda: RecordingProvider())
    body = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "Predice qué pasará mañana"}).json()
    assert calls == []
    assert body["mode"] == "deterministic" and body["intent"] == "fuera_de_alcance"

def test_chat_sin_datos_dia_never_calls_llm(monkeypatch):
    calls = []
    class RecordingProvider:
        def complete(self, question, facts):
            calls.append((question, facts))
            return "respuesta reescrita"
    monkeypatch.setattr("app.chat.provider_from_env", lambda: RecordingProvider())
    body = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "¿Cuál fue el promedio el 15 de febrero de 2026?"}).json()
    assert calls == []
    assert body["mode"] == "deterministic" and body["intent"] == "sin_datos_dia"

# --- Numeric guard (fail closed, ordered equality) ---

class StubProvider:
    def __init__(self, text):
        self.text = text
    def complete(self, question, facts):
        return self.text

def _chat_with_rewrite(monkeypatch, rewrite, question, df=None):
    monkeypatch.setattr("app.chat.provider_from_env", lambda: StubProvider(rewrite))
    return answer_chat(question, df if df is not None else sample_df())

def test_numeric_tokens_sign_and_us_format():
    assert numeric_tokens("caída de -37,5 %") == [-37.5]
    assert numeric_tokens("total 1.234 tiendas") == [1234.0]
    assert numeric_tokens("precio 1,234.56") is None
    assert numeric_tokens("sin números") == []

def test_sign_flip_rejected(monkeypatch):
    idx = pd.date_range("2026-02-01 00:00", periods=4, freq="1h", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [20, 20, 10, 10]})
    # Draft: tendencia -50,0 % -> rewrite drops the minus sign.
    body = _chat_with_rewrite(monkeypatch, "La tendencia es a la baja (50,0 %).", "¿Cuál es la tendencia?", df)
    assert body["mode"] == "deterministic" and body["intent"] == "tendencia" and "-50,0" in body["answer"]

def test_max_min_swap_rejected(monkeypatch):
    rewrite = "El 01/02/2026 el promedio fue 15, con máximo 10 y mínimo 20. Indica una hora para un valor puntual."
    body = _chat_with_rewrite(monkeypatch, rewrite, "¿Cuánto había el 1 de febrero?")
    assert body["mode"] == "deterministic" and body["intent"] == "valor_en_fecha"

def test_date_swap_rejected(monkeypatch):
    rewrite = "El máximo fue 20 tiendas visibles el 02/01/2026 02:00."
    body = _chat_with_rewrite(monkeypatch, rewrite, "¿Cuál fue el máximo y cuándo?")
    assert body["mode"] == "deterministic" and body["intent"] == "maximo"

def test_us_format_added_figure_rejected(monkeypatch):
    rewrite = "El promedio es 15 tiendas visibles (mediana 15), unos 1,234.56 en total."
    body = _chat_with_rewrite(monkeypatch, rewrite, "¿Cuál es el promedio en el rango?")
    assert body["mode"] == "deterministic" and body["intent"] == "promedio" and "1,234.56" not in body["answer"]

def test_faithful_in_order_rewrite_accepted(monkeypatch):
    rewrite = "En el rango, el máximo fue de 20 tiendas visibles, registrado el 01/02/2026 a las 02:00."
    body = _chat_with_rewrite(monkeypatch, rewrite, "¿Cuál fue el máximo y cuándo?")
    assert body["mode"] == "llm" and body["intent"] == "maximo" and body["answer"] == rewrite

# --- Provider failure modes -> deterministic ---

def _mock_provider(monkeypatch, handler):
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", "test-key", "fake-model",
                                        transport=httpx.MockTransport(handler))
    monkeypatch.setattr("app.chat.provider_from_env", lambda: provider)

def test_malformed_json_falls_back(monkeypatch):
    def handler(request):
        return httpx.Response(200, content="<<not json>>", headers={"Content-Type": "application/json"})
    _mock_provider(monkeypatch, handler)
    body = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "¿Cuál fue el máximo y cuándo?"}).json()
    assert body["mode"] == "deterministic" and "20" in body["answer"]

def test_empty_content_falls_back(monkeypatch):
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": ""}}]})
    _mock_provider(monkeypatch, handler)
    body = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "¿Cuál fue el máximo y cuándo?"}).json()
    assert body["mode"] == "deterministic" and "20" in body["answer"]

def test_read_timeout_falls_back(monkeypatch):
    def handler(request):
        raise httpx.ReadTimeout("timed out", request=request)
    _mock_provider(monkeypatch, handler)
    body = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "¿Cuál fue el máximo y cuándo?"}).json()
    assert body["mode"] == "deterministic" and "20" in body["answer"]

# --- Provider call hardening + error diagnostics ---

def test_llm_payload_uses_max_tokens_1500_and_format_instruction():
    captured = {}
    def handler(request):
        captured["payload"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", "test-key", "fake-model",
                                        transport=httpx.MockTransport(handler))
    assert provider.complete("¿pregunta?", {"a": 1}) == "ok"
    payload = captured["payload"]
    assert payload["max_tokens"] == 1500
    system = payload["messages"][0]["content"]
    assert " Conserva exactamente el formato numérico de la respuesta_borrador (puntos de miles y coma decimal) y no omitas ninguna cifra." in system

def test_provider_http_error_includes_status_and_redacted_body():
    def handler(request):
        return httpx.Response(401, json={"error": "invalid key test-key-secret"})
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", "test-key-secret", "fake-model",
                                        transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as excinfo:
        provider.complete("¿pregunta?", {"a": 1})
    msg = str(excinfo.value)
    assert "HTTP 401" in msg and "invalid key" in msg and "***" in msg
    assert "test-key-secret" not in msg

def test_provider_redacts_before_truncating_snippets():
    key = "test-key-secret"
    def http_handler(request):
        return httpx.Response(401, content="x" * 295 + key + " tail")
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", key, "fake-model",
                                        transport=httpx.MockTransport(http_handler))
    with pytest.raises(ProviderError) as excinfo:
        provider.complete("¿pregunta?", {"a": 1})
    msg = str(excinfo.value)
    assert "HTTP 401" in msg and "***" in msg and "test-" not in msg

    def json_handler(request):
        return httpx.Response(200, content="x" * 195 + key + " tail", headers={"Content-Type": "application/json"})
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", key, "fake-model",
                                        transport=httpx.MockTransport(json_handler))
    with pytest.raises(ProviderError) as excinfo:
        provider.complete("¿pregunta?", {"a": 1})
    msg = str(excinfo.value)
    assert "Respuesta de proveedor inválida" in msg and "***" in msg and "test-" not in msg

def test_provider_error_redacts_api_key_echoed_in_body():
    def handler(request):
        return httpx.Response(401, json={"error": "bad key test-key-secret"})
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", "test-key-secret", "fake-model",
                                        transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as excinfo:
        provider.complete("¿pregunta?", {"a": 1})
    msg = str(excinfo.value)
    assert "test-key-secret" not in msg and "***" in msg

def test_provider_invalid_json_message_includes_snippet():
    def handler(request):
        return httpx.Response(200, content="<<not json>>", headers={"Content-Type": "application/json"})
    provider = OpenAICompatibleProvider("https://llm.example.com/v1", "test-key", "fake-model",
                                        transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as excinfo:
        provider.complete("¿pregunta?", {"a": 1})
    assert "Respuesta de proveedor inválida" in str(excinfo.value)
    assert "<<not json>>" in str(excinfo.value)

# --- Fallback logging ---

def _uvicorn_msgs(caplog):
    return [(r.levelno, r.getMessage()) for r in caplog.records if r.name == "uvicorn.error"]

def test_llm_failure_logs_warning(caplog, monkeypatch):
    caplog.set_level(logging.INFO)
    def handler(request):
        return httpx.Response(500, json={"error": "boom"})
    _mock_provider(monkeypatch, handler)
    body = answer_chat("¿Cuál fue el máximo y cuándo?", sample_df())
    assert body["mode"] == "deterministic"
    msgs = _uvicorn_msgs(caplog)
    assert any(level == logging.WARNING and "LLM fallo" in msg and "HTTP 500" in msg
               for level, msg in msgs)

def test_llm_rewrite_accepted_logs_info(caplog, monkeypatch):
    caplog.set_level(logging.INFO)
    rewrite = "En el rango, el máximo fue de 20 tiendas visibles, registrado el 01/02/2026 a las 02:00."
    body = _chat_with_rewrite(monkeypatch, rewrite, "¿Cuál fue el máximo y cuándo?")
    assert body["mode"] == "llm"
    assert (logging.INFO, "LLM rewrite aceptada (intent=maximo)") in _uvicorn_msgs(caplog)

def test_llm_no_config_logs_info(caplog):
    caplog.set_level(logging.INFO)
    body = answer_chat("¿Cuál fue el máximo y cuándo?", sample_df())
    assert body["mode"] == "deterministic"
    assert (logging.INFO, "LLM no configurado (faltan LLM_API_KEY/LLM_MODEL/LLM_BASE_URL); usando respuesta determinista") in _uvicorn_msgs(caplog)

def test_numeric_guard_rejection_logs_warning(caplog, monkeypatch):
    caplog.set_level(logging.INFO)
    body = _chat_with_rewrite(monkeypatch, "El máximo fue 999 tiendas visibles.", "¿Cuál fue el máximo y cuándo?")
    assert body["mode"] == "deterministic"
    assert (logging.WARNING, "LLM rewrite rechazada por guard numérico; usando respuesta determinista") in _uvicorn_msgs(caplog)

# --- provider_from_env partial env + defensive timeout ---

def test_provider_from_env_partial_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    assert provider_from_env() is None  # MODEL + BASE_URL missing
    monkeypatch.setenv("LLM_MODEL", "fake-model")
    assert provider_from_env() is None  # BASE_URL missing
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.com/v1")
    assert provider_from_env() is None  # MODEL missing

def test_provider_from_env_invalid_timeout_defaults(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "fake-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.com/v1")
    for bad in ("abc", "inf", "nan", "0", "-3"):
        monkeypatch.setenv("LLM_TIMEOUT_SECONDS", bad)
        provider = provider_from_env()
        assert provider is not None and provider.timeout == 20.0, bad
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "2.5")
    assert provider_from_env().timeout == 2.5

def test_provider_default_timeout_is_20(monkeypatch):
    monkeypatch.delenv("LLM_TIMEOUT_SECONDS", raising=False)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "fake-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.com/v1")
    provider = provider_from_env()
    assert provider is not None and provider.timeout == 20.0

def test_invalid_timeout_env_chat_returns_deterministic(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "fake-model")
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9/v1")  # unreachable: fast refusal
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "abc")
    r = TestClient(create_app(sample_df())).post("/api/chat", json={"question": "¿Cuál es el promedio en el rango?"})
    assert r.status_code == 200 and r.json()["mode"] == "deterministic"

# --- ChatRequest validation ---

def test_question_validation():
    client = TestClient(create_app(sample_df()), raise_server_exceptions=False)
    assert client.post("/api/chat", json={"question": ""}).status_code == 422
    assert client.post("/api/chat", json={"question": "   "}).status_code == 422
    assert client.post("/api/chat", json={"question": "x" * 1001}).status_code == 422
    assert client.post("/api/chat", json={}).status_code == 422

# --- build_facts cap ---

def test_build_facts_caps_promedios_diarios():
    idx = pd.date_range("2026-01-01", periods=40, freq="1D", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": list(range(40))})
    facts = build_facts(df)
    assert facts["promedios_diarios_total"] == 40
    assert len(facts["promedios_diarios"]) == 31
    assert facts["promedios_diarios"][0]["date"] == "2026-01-01"
    assert facts["promedios_diarios"][-1]["date"] == "2026-02-09"

import json
import math
import os
import httpx

class ProviderError(Exception):
    pass

class OpenAICompatibleProvider:
    """Works with any OpenAI-compatible /chat/completions endpoint (Gemini, Groq, OpenRouter, OpenAI, Ollama...)."""

    def __init__(self, base_url, api_key, model, provider_name="LLM", timeout=20.0, transport=None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.provider_name = provider_name
        self.timeout = timeout
        self.transport = transport

    def _redact(self, text: str, limit: int) -> str:
        if self.api_key:
            text = text.replace(self.api_key, "***")
        return text[:limit]

    def complete(self, question: str, facts: dict) -> str:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": 1500,
            "messages": [
                {"role": "system", "content": "Eres un asistente de datos de disponibilidad de tiendas Rappi. Responde en español, breve y claro. Usa SOLO los hechos JSON entregados; no inventes cifras ni fechas. Si un dato no está en los hechos, dilo. Si los hechos incluyen respuesta_borrador, reescribe esa respuesta con otra redacción breve en español preservando exactamente todas las cifras, fechas y nombres; no agregues datos nuevos. Conserva exactamente el formato numérico de la respuesta_borrador (puntos de miles y coma decimal) y no omitas ninguna cifra."},
                {"role": "user", "content": f"Pregunta: {json.dumps(question, ensure_ascii=False)}\nHechos calculados: {json.dumps(facts, ensure_ascii=False, default=str)}"},
            ],
        }
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                resp = client.post(f"{self.base_url}/chat/completions",
                                   headers={"Authorization": f"Bearer {self.api_key}"}, json=payload)
        except httpx.HTTPError as exc:
            raise ProviderError(f"{exc} ({self.provider_name})") from exc
        if resp.status_code >= 400:
            body = self._redact(resp.text, 300)
            raise ProviderError(f"HTTP {resp.status_code}: {body} ({self.provider_name})")
        try:
            content = resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            snippet = self._redact(resp.text, 200)
            raise ProviderError(f"Respuesta de proveedor inválida: {snippet} ({self.provider_name})") from exc
        if not content:
            raise ProviderError(f"Respuesta vacía del proveedor ({self.provider_name})")
        if len(content) > 4000:
            raise ProviderError(f"Respuesta demasiado larga ({self.provider_name})")
        return content

def provider_from_env():
    key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()
    base = os.getenv("LLM_BASE_URL", "").strip()
    if not (key and model and base):
        return None
    try:
        timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "20"))
    except (TypeError, ValueError):
        timeout = 20.0
    if not math.isfinite(timeout) or timeout <= 0:
        timeout = 20.0
    return OpenAICompatibleProvider(base, key, model,
        provider_name=os.getenv("LLM_PROVIDER_NAME", "LLM"),
        timeout=timeout)

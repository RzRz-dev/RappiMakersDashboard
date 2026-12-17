import logging
import re
from pydantic import BaseModel, Field, field_validator
from app.fallback import answer_question
from app.llm import provider_from_env
from app.stats import filter_range, range_stats, hourly_profile, daily_summary, biggest_drops

logger = logging.getLogger("uvicorn.error")

class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    start: str | None = None
    end: str | None = None

    @field_validator("question", mode="after")
    @classmethod
    def _strip_question(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("question no puede estar vacía")
        return stripped

class ChatResponse(BaseModel):
    answer: str
    mode: str  # "llm" | "deterministic"
    intent: str

def numeric_tokens(text):
    """Ordered numeric tokens of text (sign-aware). Returns None (fail closed)
    if any numeric-like token cannot be parsed (e.g. US format '1,234.56')."""
    vals = []
    for tok in re.findall(r"-?\d[\d.,]*\d|-?\d", text):
        sign = -1.0 if tok.startswith("-") else 1.0
        body = tok[1:] if tok.startswith("-") else tok
        t = body.strip(".,")
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", t):
            t = t.replace(".", "").replace(",", ".")
        elif "," in t and "." not in t:
            t = t.replace(",", ".")
        try:
            vals.append(sign * float(t))
        except ValueError:
            return None
    return vals

def build_facts(df, start=None, end=None) -> dict:
    data = filter_range(df, start, end)
    hourly = [h for h in hourly_profile(data) if h["average"] is not None]
    daily = daily_summary(data)
    if len(daily) > 31:
        daily_capped = daily[:15] + daily[-16:]
    else:
        daily_capped = daily
    return {
        "rango": range_stats(data),
        "hora_pico_promedio": max(hourly, key=lambda h: h["average"]) if hourly else None,
        "mejor_dia": max(daily, key=lambda d: d["average"]) if daily else None,
        "promedios_diarios": daily_capped,
        "promedios_diarios_total": len(daily),
        "mayores_caidas": biggest_drops(data, n=3),
    }

def answer_chat(question, df, start=None, end=None) -> dict:
    fb = answer_question(question, df, start, end)
    if fb["intent"] in ("sin_datos", "sin_datos_dia", "fuera_de_alcance"):
        return {"answer": fb["answer"], "mode": "deterministic", "intent": fb["intent"]}
    try:
        # Any provider/config failure falls back to the deterministic draft.
        provider = provider_from_env()
        if provider is None:
            logger.info("LLM no configurado (faltan LLM_API_KEY/LLM_MODEL/LLM_BASE_URL); usando respuesta determinista")
        else:
            facts = build_facts(df, start, end)
            facts["respuesta_borrador"] = fb["answer"]
            rewritten = provider.complete(question, facts)
            tokens_draft = numeric_tokens(fb["answer"])
            tokens_rewritten = numeric_tokens(rewritten)
            if (tokens_draft is not None and tokens_rewritten is not None
                    and tokens_rewritten == tokens_draft):
                logger.info("LLM rewrite aceptada (intent=%s)", fb["intent"])
                return {"answer": rewritten, "mode": "llm", "intent": fb["intent"]}
            logger.warning("LLM rewrite rechazada por guard numérico; usando respuesta determinista")
    except Exception as exc:
        logger.warning("LLM fallo (%s): %s; usando respuesta determinista", type(exc).__name__, exc)
    return {"answer": fb["answer"], "mode": "deterministic", "intent": fb["intent"]}

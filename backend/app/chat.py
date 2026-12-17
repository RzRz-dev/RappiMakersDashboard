import re
from pydantic import BaseModel
from app.fallback import answer_question
from app.llm import ProviderError, provider_from_env
from app.stats import filter_range, range_stats, hourly_profile, daily_summary, biggest_drops

class ChatRequest(BaseModel):
    question: str
    start: str | None = None
    end: str | None = None

class ChatResponse(BaseModel):
    answer: str
    mode: str  # "llm" | "deterministic"
    intent: str

def numeric_tokens(text):
    vals = []
    for tok in re.findall(r"\d[\d.,]*\d|\d", text):
        t = tok.strip(".,")
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", t):
            t = t.replace(".", "").replace(",", ".")
        elif "," in t and "." not in t:
            t = t.replace(",", ".")
        try:
            vals.append(float(t))
        except ValueError:
            pass
    return vals

def build_facts(df, start=None, end=None) -> dict:
    data = filter_range(df, start, end)
    hourly = [h for h in hourly_profile(data) if h["average"] is not None]
    daily = daily_summary(data)
    return {
        "rango": range_stats(data),
        "hora_pico_promedio": max(hourly, key=lambda h: h["average"]) if hourly else None,
        "mejor_dia": max(daily, key=lambda d: d["average"]) if daily else None,
        "promedios_diarios": daily,
        "mayores_caidas": biggest_drops(data, n=3),
    }

def answer_chat(question, df, start=None, end=None) -> dict:
    fb = answer_question(question, df, start, end)
    if fb["intent"] in ("sin_datos", "fuera_de_alcance"):
        return {"answer": fb["answer"], "mode": "deterministic", "intent": fb["intent"]}
    provider = provider_from_env()
    if provider is not None:
        try:
            facts = build_facts(df, start, end)
            facts["respuesta_borrador"] = fb["answer"]
            rewritten = provider.complete(question, facts)
            if sorted(numeric_tokens(rewritten)) == sorted(numeric_tokens(fb["answer"])):
                return {"answer": rewritten, "mode": "llm", "intent": fb["intent"]}
        except ProviderError:
            pass
    return {"answer": fb["answer"], "mode": "deterministic", "intent": fb["intent"]}

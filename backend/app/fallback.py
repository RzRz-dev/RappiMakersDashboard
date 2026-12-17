import re, unicodedata
import pandas as pd
from app.stats import filter_range, range_stats, hourly_profile, daily_summary, biggest_drops, value_at

MONTHS = {"enero":1,"febrero":2,"marzo":3,"abril":4,"mayo":5,"junio":6,
          "julio":7,"agosto":8,"septiembre":9,"octubre":10,"noviembre":11,"diciembre":12}
TZ = "America/Bogota"

def normalize(q: str) -> str:
    nfd = unicodedata.normalize("NFD", q.lower())
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")

def fmt_num(x) -> str:
    return f"{x:,.0f}".replace(",", ".")

def fmt_pct(x) -> str:
    return f"{x:.1f}".replace(".", ",") + " %"

def fmt_dt(iso: str) -> str:
    return pd.Timestamp(iso).strftime("%d/%m/%Y %H:%M")

def find_dates(text: str, default_year: int = 2026):
    found = []
    for m in re.finditer(r"(\d{4})-(\d{2})-(\d{2})", text):
        found.append((m.start(), int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"(\d{1,2}) de ([a-z]+)", text):
        if m.group(2) in MONTHS:
            found.append((m.start(), default_year, MONTHS[m.group(2)], int(m.group(1))))
    found.sort()
    out = []
    for _, y, mo, d in found:
        try:
            out.append(pd.Timestamp(year=y, month=mo, day=d, tz=TZ))
        except ValueError:
            continue  # invalid calendar date (e.g. 31 de febrero): skip, never crash
    return out

HOUR_WORDS = {"uno":1,"una":1,"dos":2,"tres":3,"cuatro":4,"cinco":5,"seis":6,"siete":7,"ocho":8,"nueve":9,"diez":10,"once":11,"doce":12}

def _valid_time(h: int, mm: int):
    return (h, mm) if 0 <= h <= 23 and 0 <= mm <= 59 else None

def find_time(text: str):
    """Single source of truth for times in text; None when absent/invalid."""
    m = re.search(r"(\d{1,2}|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)(?::(\d{2}))?\s+(?:de la (manana|tarde|noche)|del mediodia)", text)
    if m:
        raw = m.group(1)
        h = HOUR_WORDS.get(raw, int(raw) if raw.isdigit() else 0)
        if h > 12:
            return None
        mm = int(m.group(2)) if m.group(2) else 0
        part = m.group(3)
        if part == "noche":
            h = 0 if h == 12 else h + 12
        elif part == "tarde" and h != 12:
            h += 12
        return _valid_time(h, mm)
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text)
    if m:
        h, mm = int(m.group(1)), int(m.group(2)) if m.group(2) else 0
        if h > 12:
            return None
        if m.group(3) == "pm" and h != 12: h += 12
        if m.group(3) == "am" and h == 12: h = 0
        return _valid_time(h, mm)
    m = re.search(r"(?:a las\s*)?(\d{1,2}):(\d{2})", text)
    if m:
        return _valid_time(int(m.group(1)), int(m.group(2)))
    m = re.search(r"a las\s*(\d{1,2}|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)\b", text)
    if m:
        raw = m.group(1)
        return _valid_time(HOUR_WORDS.get(raw, int(raw) if raw.isdigit() else 0), 0)
    m = re.search(r"(\d{1,2})\s*h\b", text)
    if m:
        return _valid_time(int(m.group(1)), 0)
    return None

def answer_question(question: str, df, start=None, end=None) -> dict:
    data = filter_range(df, start, end)
    text = normalize(question)
    if data.empty:
        return {"answer": "No hay datos en el rango seleccionado. Ajusta las fechas del dashboard.", "intent": "sin_datos"}
    s = range_stats(data)
    default_year = int(data["timestamp"].iloc[0].year)  # data non-empty here (empty short-circuits above)
    dates = find_dates(text, default_year=default_year)

    if any(k in text for k in ("mayor caida", "mayores caidas", "caidas", "desplome")):
        drops = biggest_drops(data, n=3)
        if not drops:
            return {"answer": "No se registraron caídas en el rango seleccionado.", "intent": "caidas"}
        detail = "; ".join(f"{fmt_dt(d['at'])}: {fmt_num(d['before'])} a {fmt_num(d['after'])} ({fmt_pct(d['change_pct'])})" for d in drops)
        return {"answer": f"Las mayores caídas en el rango fueron: {detail}.", "intent": "caidas"}

    if "compar" in text:
        if len(dates) < 2:
            return {"answer": "Para comparar necesito dos fechas. Ejemplo: compara el 5 de febrero con el 10 de febrero.", "intent": "comparacion"}
        daily = {d["date"]: d for d in daily_summary(data)}
        parts, avgs = [], []
        for d in dates[:2]:
            row = daily.get(d.strftime("%Y-%m-%d"))
            if row:
                parts.append(f"{d.strftime('%d/%m/%Y')}: promedio {fmt_num(row['average'])}")
                avgs.append(row["average"])
        if len(parts) < 2:
            return {"answer": "No hay datos suficientes para esas dos fechas.", "intent": "comparacion"}
        if avgs[0] == 0:
            suffix = "(diferencia 0,0 %)" if avgs[1] == 0 else "(diferencia no calculable (promedio base 0))"
        else:
            suffix = f"(diferencia {fmt_pct((avgs[1] - avgs[0]) / avgs[0] * 100)})"
        return {"answer": f"Comparación de promedios: {parts[0]} frente a {parts[1]} {suffix}.", "intent": "comparacion"}

    if re.search(r"\bhora\b", text) and any(k in text for k in ("mejor", "peor", "mayor", "menor", "patron", "maxim", "minim")):
        hourly = [h for h in hourly_profile(data) if h["average"] is not None]
        if hourly:
            pick = min(hourly, key=lambda h: h["average"]) if any(k in text for k in ("peor", "menor", "minim")) else max(hourly, key=lambda h: h["average"])
            label = "con menor promedio" if any(k in text for k in ("peor", "menor", "minim")) else "con mayor promedio"
            return {"answer": f"La hora {label} es {pick['hour']:02d}:00 con promedio {fmt_num(pick['average'])} tiendas visibles.", "intent": "patron_horario"}

    if re.search(r"\bdia\b", text) and any(k in text for k in ("mejor","mayor","maxim")):
        daily = daily_summary(data)
        if daily:
            best = max(daily, key=lambda d: d["average"])
            return {"answer": f"El día con mayor promedio fue {best['date']} con {fmt_num(best['average'])} tiendas visibles.", "intent": "mejor_dia"}

    if any(k in text for k in ("por tienda","cada tienda","una tienda","tienda especifica","por region","una region","por ciudad")):
        return {"answer": "La serie es agregada nacional (total de tiendas visibles), sin desglose por tienda, región o ciudad. " + "Puedo responder sobre el máximo/mínimo y cuándo ocurrieron, el promedio o la mediana, la tendencia, la mejor hora o el mejor día, las mayores caídas, comparaciones entre días y valores en una fecha y hora. Prueba con una de esas preguntas.", "intent": "fuera_de_alcance"}

    if dates and (any(k in text for k in ("habia", "valor", "cuant", "a las")) or "promedio" in text or re.search(r"\bmedia\b", text) or find_time(text) is not None):
        daily = {d["date"]: d for d in daily_summary(data)}
        found_time = find_time(text)
        first_date = pd.Timestamp(s["first_at"]).date()
        last_date = pd.Timestamp(s["last_at"]).date()
        def sin_datos_dia():
            return {"answer": f"No hay datos para el {dates[0]:%d/%m/%Y} en el rango seleccionado: la serie cubre del {first_date:%d/%m/%Y} al {last_date:%d/%m/%Y} y no tiene registros ese día.", "intent": "sin_datos_dia"}
        if found_time is not None:
            hh, mm = found_time
            ts = dates[0] + pd.Timedelta(hours=hh, minutes=mm)
            if not (first_date <= ts.date() <= last_date):
                return sin_datos_dia()
            near = value_at(data, ts)
            if near and abs(pd.Timestamp(near["timestamp"]) - ts) <= pd.Timedelta(minutes=60):
                return {"answer": f"Registro más cercano a {fmt_dt(ts.isoformat())}: {fmt_num(near['value'])} tiendas visibles ({fmt_dt(near['timestamp'])}).", "intent": "valor_en_fecha"}
            return {"answer": f"No hay un registro cercano a {fmt_dt(ts.isoformat())} en el rango seleccionado: la serie tiene un hueco de datos en ese horario.", "intent": "sin_datos_dia"}
        row = daily.get(dates[0].strftime("%Y-%m-%d"))
        if row:
            return {"answer": f"El {dates[0].strftime('%d/%m/%Y')} el promedio fue {fmt_num(row['average'])}, con máximo {fmt_num(row['max_value'])} y mínimo {fmt_num(row['min_value'])}. Indica una hora para un valor puntual.", "intent": "valor_en_fecha"}
        return sin_datos_dia()

    if any(k in text for k in ("cobertura", "cuantos datos", "cuantos puntos")):
        return {"answer": f"Datos disponibles del {fmt_dt(s['first_at'])} al {fmt_dt(s['last_at'])}: {fmt_num(s['count'])} puntos en el rango seleccionado.", "intent": "cobertura"}

    if "maxim" in text or "mayor cantidad" in text or "pico" in text:
        return {"answer": f"El máximo en el rango fue {fmt_num(s['max_value'])} tiendas visibles el {fmt_dt(s['max_at'])}.", "intent": "maximo"}
    if "minim" in text or "menor cantidad" in text:
        return {"answer": f"El mínimo en el rango fue {fmt_num(s['min_value'])} tiendas visibles el {fmt_dt(s['min_at'])}.", "intent": "minimo"}

    trend_bajo = bool(re.search(r"\bbajo\b", text)) and "promedio" in text and not any(k in text for k in ("mas bajo", "menor", "peor"))
    if any(k in text for k in ("tendencia", "subio", "crecio", "aumento", "alza")) or trend_bajo:
        if s["trend_pct"] is None: return {"answer": "No se puede calcular la tendencia: el promedio de la primera mitad del rango es 0.", "intent": "tendencia"}
        direction = "al alza" if s["trend_pct"] > 0 else ("a la baja" if s["trend_pct"] < 0 else "estable")
        return {"answer": f"La tendencia de la segunda mitad frente a la primera es {direction} ({fmt_pct(s['trend_pct'])}).", "intent": "tendencia"}

    if "mediana" in text:
        return {"answer": f"La mediana en el rango seleccionado es {fmt_num(s['median'])} tiendas visibles.", "intent": "mediana"}
    if "promedio" in text or re.search(r"\bmedia\b", text):
        if dates:
            first_date = pd.Timestamp(s["first_at"]).date()
            last_date = pd.Timestamp(s["last_at"]).date()
            return {"answer": f"No hay datos para el {dates[0]:%d/%m/%Y} en el rango seleccionado: la serie cubre del {first_date:%d/%m/%Y} al {last_date:%d/%m/%Y} y no tiene registros ese día.", "intent": "sin_datos_dia"}
        return {"answer": f"El promedio en el rango seleccionado es {fmt_num(s['average'])} tiendas visibles (mediana {fmt_num(s['median'])}).", "intent": "promedio"}

    return {"answer": "Puedo responder sobre el máximo/mínimo y cuándo ocurrieron, el promedio o la mediana, la tendencia, la mejor hora o el mejor día, las mayores caídas, comparaciones entre días y valores en una fecha y hora. Prueba con una de esas preguntas.", "intent": "fuera_de_alcance"}

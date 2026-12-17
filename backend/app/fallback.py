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

def find_dates(text: str):
    found = []
    for m in re.finditer(r"(\d{4})-(\d{2})-(\d{2})", text):
        found.append((m.start(), int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"(\d{1,2}) de ([a-z]+)", text):
        if m.group(2) in MONTHS:
            found.append((m.start(), 2026, MONTHS[m.group(2)], int(m.group(1))))
    found.sort()
    return [pd.Timestamp(year=y, month=mo, day=d, tz=TZ) for _, y, mo, d in found]

HOUR_WORDS = {"uno":1,"una":1,"dos":2,"tres":3,"cuatro":4,"cinco":5,"seis":6,"siete":7,"ocho":8,"nueve":9,"diez":10,"once":11,"doce":12}

def find_time(text: str):
    m = re.search(r"(\d{1,2}|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)(?::(\d{2}))?\s+(?:de la (manana|tarde|noche)|del mediodia)", text)
    if m:
        raw = m.group(1)
        h = HOUR_WORDS.get(raw, int(raw) if raw.isdigit() else 0)
        mm = int(m.group(2)) if m.group(2) else 0
        part = m.group(3)
        if part == "noche":
            h = 0 if h == 12 else h + 12
        elif part == "tarde" and h != 12:
            h += 12
        return (h, mm)
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text)
    if m:
        h, mm = int(m.group(1)), int(m.group(2)) if m.group(2) else 0
        if m.group(3) == "pm" and h != 12: h += 12
        if m.group(3) == "am" and h == 12: h = 0
        return (h, mm)
    m = re.search(r"(?:a las\s*)?(\d{1,2}):(\d{2})", text) or re.search(r"a las\s*(\d{1,2})\b", text) or re.search(r"(\d{1,2})\s*h\b", text)
    if not m:
        return (0, 0)
    return (int(m.group(1)), int(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) else 0)

def answer_question(question: str, df, start=None, end=None) -> dict:
    data = filter_range(df, start, end)
    text = normalize(question)
    if data.empty:
        return {"answer": "No hay datos en el rango seleccionado. Ajusta las fechas del dashboard.", "intent": "sin_datos"}
    s = range_stats(data)
    dates = find_dates(text)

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
        diff_pct = (avgs[1] - avgs[0]) / avgs[0] * 100 if avgs[0] else 0.0
        return {"answer": f"Comparación de promedios: {parts[0]} frente a {parts[1]} (diferencia {fmt_pct(diff_pct)}).", "intent": "comparacion"}

    if "dia" in text and any(k in text for k in ("mejor","mayor","maxim")):
        daily = daily_summary(data)
        if daily:
            best = max(daily, key=lambda d: d["average"])
            return {"answer": f"El día con mayor promedio fue {best['date']} con {fmt_num(best['average'])} tiendas visibles.", "intent": "mejor_dia"}

    if "hora" in text and any(k in text for k in ("mejor", "peor", "mayor", "menor", "patron", "maxim", "minim")):
        hourly = [h for h in hourly_profile(data) if h["average"] is not None]
        if hourly:
            pick = min(hourly, key=lambda h: h["average"]) if any(k in text for k in ("peor", "menor", "minim")) else max(hourly, key=lambda h: h["average"])
            label = "con menor promedio" if any(k in text for k in ("peor", "menor", "minim")) else "con mayor promedio"
            return {"answer": f"La hora {label} es {pick['hour']:02d}:00 con promedio {fmt_num(pick['average'])} tiendas visibles.", "intent": "patron_horario"}

    if dates and any(k in text for k in ("habia", "valor", "cuant", "a las")):
        daily = {d["date"]: d for d in daily_summary(data)}
        if re.search(r"(a las\s*(?:\d{1,2}|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)|\d{1,2}:\d{2}|\d{1,2}\s*h\b|\d{1,2}\s*(?:am|pm)\b)", text):
            hh, mm = find_time(text)
            ts = dates[0] + pd.Timedelta(hours=hh, minutes=mm)
            near = value_at(data, ts)
            if near:
                return {"answer": f"Registro más cercano a {fmt_dt(ts.isoformat())}: {fmt_num(near['value'])} tiendas visibles ({fmt_dt(near['timestamp'])}).", "intent": "valor_en_fecha"}
        row = daily.get(dates[0].strftime("%Y-%m-%d"))
        if row:
            return {"answer": f"El {dates[0].strftime('%d/%m/%Y')} el promedio fue {fmt_num(row['average'])}, con máximo {fmt_num(row['max_value'])} y mínimo {fmt_num(row['min_value'])}. Indica una hora para un valor puntual.", "intent": "valor_en_fecha"}

    if any(k in text for k in ("cobertura", "cuantos datos", "cuantos puntos")):
        return {"answer": f"Datos disponibles del {fmt_dt(s['first_at'])} al {fmt_dt(s['last_at'])}: {fmt_num(s['count'])} puntos en el rango seleccionado.", "intent": "cobertura"}

    if any(k in text for k in ("por tienda","cada tienda","una tienda","tienda especifica","por region","una region","por ciudad")):
        return {"answer": "La serie es agregada nacional (total de tiendas visibles), sin desglose por tienda, región o ciudad. " + "Puedo responder sobre el máximo/mínimo y cuándo ocurrieron, el promedio o la mediana, la tendencia, la mejor hora o el mejor día, las mayores caídas, comparaciones entre días y valores en una fecha y hora. Prueba con una de esas preguntas.", "intent": "fuera_de_alcance"}

    if "maxim" in text or "mayor cantidad" in text or "pico" in text:
        return {"answer": f"El máximo en el rango fue {fmt_num(s['max_value'])} tiendas visibles el {fmt_dt(s['max_at'])}.", "intent": "maximo"}
    if "minim" in text or "menor cantidad" in text:
        return {"answer": f"El mínimo en el rango fue {fmt_num(s['min_value'])} tiendas visibles el {fmt_dt(s['min_at'])}.", "intent": "minimo"}

    if any(k in text for k in ("tendencia", "subio", "crecio", "aumento", "alza")) or ("bajo" in text and "promedio" in text):
        if s["trend_pct"] is None: return {"answer": "No se puede calcular la tendencia: el promedio de la primera mitad del rango es 0.", "intent": "tendencia"}
        direction = "al alza" if s["trend_pct"] > 0 else ("a la baja" if s["trend_pct"] < 0 else "estable")
        return {"answer": f"La tendencia de la segunda mitad frente a la primera es {direction} ({fmt_pct(s['trend_pct'])}).", "intent": "tendencia"}

    if "mediana" in text:
        return {"answer": f"La mediana en el rango seleccionado es {fmt_num(s['median'])} tiendas visibles.", "intent": "mediana"}
    if "promedio" in text or "media" in text:
        return {"answer": f"El promedio en el rango seleccionado es {fmt_num(s['average'])} tiendas visibles (mediana {fmt_num(s['median'])}).", "intent": "promedio"}

    return {"answer": "Puedo responder sobre el máximo/mínimo y cuándo ocurrieron, el promedio o la mediana, la tendencia, la mejor hora o el mejor día, las mayores caídas, comparaciones entre días y valores en una fecha y hora. Prueba con una de esas preguntas.", "intent": "fuera_de_alcance"}

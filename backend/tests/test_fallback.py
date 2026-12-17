import pandas as pd
from app.fallback import answer_question, find_dates, find_time, normalize

def sample_df():
    idx = pd.date_range("2026-02-01 00:00", periods=4, freq="1h", tz="America/Bogota")
    return pd.DataFrame({"timestamp": idx, "value": [10, 10, 20, 20]})

def multi_day_df():
    idx = pd.DatetimeIndex([
        pd.Timestamp("2026-02-01 00:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-01 01:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-05 00:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-05 01:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-10 00:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-10 01:00", tz="America/Bogota"),
    ])
    return pd.DataFrame({"timestamp": idx, "value": [10, 20, 100, 110, 30, 40]})

def test_maximo_con_cuando():
    r = answer_question("¿Cuál fue el máximo y cuándo?", sample_df())
    assert r["intent"] == "maximo"
    assert "20" in r["answer"] and "01/02/2026 02:00" in r["answer"]

def test_promedio():
    r = answer_question("¿Cuál es el promedio en el rango?", sample_df())
    assert r["intent"] == "promedio" and "15" in r["answer"]

def test_valor_en_fecha_hora_exacta():
    r = answer_question("¿Cuántas tiendas visibles había el 2026-02-01 a las 02:00?", sample_df())
    assert r["intent"] == "valor_en_fecha" and "20" in r["answer"]

def test_fuera_de_alcance_es_honesto():
    r = answer_question("Predice qué pasará mañana", sample_df())
    assert r["intent"] == "fuera_de_alcance" and "Puedo responder" in r["answer"]

def test_valor_en_fecha_8_de_la_noche():
    idx = pd.date_range("2026-02-01 20:00", periods=1, freq="1h", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [42]})
    r = answer_question("¿Cuántas tiendas había el 1 de febrero a las 8 de la noche?", df)
    assert r["intent"] == "valor_en_fecha" and "42" in r["answer"]

def test_valor_en_fecha_8_pm():
    idx = pd.date_range("2026-02-01 20:00", periods=1, freq="1h", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [42]})
    r = answer_question("¿Cuántas tiendas había el 1 de febrero a las 8 pm?", df)
    assert r["intent"] == "valor_en_fecha" and "42" in r["answer"]

def test_tienda_region_fuera_de_alcance():
    r = answer_question("¿Cuántas tiendas había por tienda?", sample_df())
    assert r["intent"] == "fuera_de_alcance" and "agregada nacional" in r["answer"]

def test_mejor_dia_sin_promedio():
    r = answer_question("¿cuál fue el mejor día?", sample_df())
    assert r["intent"] == "mejor_dia"

def test_comparacion_usa_rango_filtrado():
    idx = pd.date_range("2026-02-01 00:00", periods=48, freq="1h", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [10] * 24 + [20] * 24})
    r = answer_question(
        "Compara el 1 de febrero con el 2 de febrero", df,
        start=pd.Timestamp("2026-02-01 00:00", tz="America/Bogota"),
        end=pd.Timestamp("2026-02-01 23:59:59", tz="America/Bogota"),
    )
    assert r["intent"] == "comparacion" and "No hay datos suficientes" in r["answer"]

def test_invalid_calendar_dates_do_not_crash():
    for q in ("¿Cuántas tiendas había el 31 de febrero?",
              "¿Cuántas tiendas había el 2026-02-31?",
              "¿Cuántas tiendas había el 2026-13-01?"):
        r = answer_question(q, sample_df())
        assert isinstance(r["answer"], str) and isinstance(r["intent"], str)
    assert find_dates("el 31 de febrero y 2026-02-31 y 2026-13-01 y el 1 de febrero") == [
        pd.Timestamp("2026-02-01", tz="America/Bogota")]

def test_mejor_hora_del_dia_es_patron_horario():
    r = answer_question("¿Cuál es la mejor hora del día?", sample_df())
    assert r["intent"] == "patron_horario" and "02:00" in r["answer"]

def test_a_que_hora_mayor_promedio_es_patron_horario():
    r = answer_question("¿A qué hora hay mayor promedio?", sample_df())
    assert r["intent"] == "patron_horario"

def test_minimo_ahora_no_es_patron_horario():
    r = answer_question("¿cuál es el mínimo ahora?", sample_df())
    assert r["intent"] == "minimo" and "10" in r["answer"]

def test_mediana_mayor_no_es_mejor_dia():
    r = answer_question("¿cuál es la mediana mayor del rango?", sample_df())
    assert r["intent"] == "mediana" and "15" in r["answer"]

def test_inmediatamente_no_es_promedio():
    r = answer_question("dime el valor inmediatamente", sample_df())
    assert r["intent"] == "fuera_de_alcance"

def test_promedio_mas_bajo_no_es_tendencia():
    r = answer_question("¿cuál es el promedio más bajo?", sample_df())
    assert r["intent"] == "promedio" and "15" in r["answer"]

def test_valor_en_fecha_a_las_ocho():
    idx = pd.date_range("2026-02-01 08:00", periods=1, freq="1h", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [33]})
    r = answer_question("¿Cuántas tiendas había el 1 de febrero a las ocho?", df)
    assert r["intent"] == "valor_en_fecha" and "33" in r["answer"] and "08:00" in r["answer"]

def test_hora_invalida_25_no_fabrica_hora():
    r = answer_question("¿Cuántas tiendas había el 1 de febrero a las 25:00?", sample_df())
    assert r["intent"] == "valor_en_fecha" and "25:00" not in r["answer"]

def test_find_time_invalid_returns_none():
    assert find_time(normalize("a las 25:00")) is None
    assert find_time(normalize("a las 13 pm")) is None
    assert find_time(normalize("13 de la noche")) is None
    assert find_time(normalize("a las 02:75")) is None
    assert find_time(normalize("sin hora")) is None
    assert find_time(normalize("a las ocho")) == (8, 0)
    assert find_time(normalize("a las 12 am")) == (0, 0)
    assert find_time(normalize("a las 12 pm")) == (12, 0)

def test_valor_por_region_fuera_de_alcance():
    r = answer_question("valor por región el 1 de febrero", sample_df())
    assert r["intent"] == "fuera_de_alcance" and "agregada nacional" in r["answer"]

def test_comparacion_base_cero_no_calculable():
    idx = pd.date_range("2026-02-01 00:00", periods=48, freq="1h", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [0] * 24 + [10] * 24})
    r = answer_question("Compara el 1 de febrero con el 2 de febrero", df)
    assert r["intent"] == "comparacion" and "diferencia no calculable (promedio base 0)" in r["answer"]

def test_comparacion_cero_cero_es_cero():
    idx = pd.date_range("2026-02-01 00:00", periods=48, freq="1h", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [0] * 48})
    r = answer_question("Compara el 1 de febrero con el 2 de febrero", df)
    assert r["intent"] == "comparacion" and "0,0 %" in r["answer"]

def test_find_dates_default_year_from_df():
    idx = pd.date_range("2025-02-01 00:00", periods=2, freq="1h", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [5, 15]})
    r = answer_question("¿Cuántas tiendas había el 1 de febrero?", df)
    assert r["intent"] == "valor_en_fecha" and "01/02/2025" in r["answer"]

def test_caidas():
    idx = pd.date_range("2026-02-01 00:00", periods=5, freq="1min", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [100, 100, 50, 80, 60]})
    r = answer_question("¿cuáles fueron las mayores caídas?", df)
    assert r["intent"] == "caidas" and "50" in r["answer"]

def test_tendencia():
    r = answer_question("¿cuál es la tendencia?", sample_df())
    assert r["intent"] == "tendencia" and "al alza" in r["answer"]

def test_mediana():
    r = answer_question("¿cuál es la mediana?", sample_df())
    assert r["intent"] == "mediana" and "15" in r["answer"]

def test_minimo():
    r = answer_question("¿cuál fue el mínimo?", sample_df())
    assert r["intent"] == "minimo" and "10" in r["answer"] and "01/02/2026" in r["answer"]

def test_cobertura():
    r = answer_question("¿cuántos datos hay?", sample_df())
    assert r["intent"] == "cobertura" and "4 puntos" in r["answer"]

def test_sin_datos():
    empty = sample_df().iloc[0:0]
    r = answer_question("¿cuál es el promedio?", empty)
    assert r["intent"] == "sin_datos"
    r = answer_question("¿cuál es el promedio?", sample_df(),
                        start=pd.Timestamp("2027-01-01", tz="America/Bogota"))
    assert r["intent"] == "sin_datos"

def test_patron_horario():
    r = answer_question("¿cuál es la mejor hora?", sample_df())
    assert r["intent"] == "patron_horario" and "02:00" in r["answer"]

def test_answer_contract():
    questions = [
        "¿Cuál fue el máximo y cuándo?", "¿cuál es la mediana?",
        "¿cuáles fueron las mayores caídas?", "¿cuál es la tendencia?",
        "valor por región el 1 de febrero", "¿cuántas tiendas había el 31 de febrero?",
        "dime el valor inmediatamente", "hola",
    ]
    for q in questions:
        r = answer_question(q, sample_df())
        assert set(r) == {"answer", "intent"}
        assert isinstance(r["answer"], str) and isinstance(r["intent"], str)

def test_promedio_dia_existente():
    r = answer_question("¿Cuál fue el promedio el 5 de febrero de 2026?", multi_day_df())
    assert r["intent"] == "valor_en_fecha" and "105" in r["answer"] and "05/02/2026" in r["answer"]

def test_promedio_dia_fuera_de_cobertura():
    r = answer_question("¿Cuál fue el promedio el 15 de febrero de 2026?", multi_day_df())
    assert r["intent"] == "sin_datos_dia" and "No hay datos para el 15/02/2026" in r["answer"]
    assert "52" not in r["answer"]  # global average over multi_day_df is 52, must not leak

def test_hora_exacta_fuera_de_cobertura_no_presenta_cercano():
    r = answer_question("¿Cuántas tiendas visibles había el 15 de febrero a las 20:00?", multi_day_df())
    assert r["intent"] == "sin_datos_dia" and "No hay datos para el 15/02/2026" in r["answer"]

def test_hora_exacta_lejana_en_dia_con_datos():
    r = answer_question("¿Cuántas tiendas visibles había el 5 de febrero a las 20:00?", multi_day_df())
    assert r["intent"] == "sin_datos_dia" and "cercano" in r["answer"]

def test_hora_exacta_presente():
    r = answer_question("¿Cuántas tiendas visibles había el 5 de febrero a las 01:00?", multi_day_df())
    assert r["intent"] == "valor_en_fecha" and "110" in r["answer"]

def test_dia_filtrado_fuera_de_rango():
    r = answer_question(
        "¿Cuál fue el promedio el 10 de febrero?", multi_day_df(),
        start=pd.Timestamp("2026-02-01 00:00", tz="America/Bogota"),
        end=pd.Timestamp("2026-02-01 23:59:59", tz="America/Bogota"),
    )
    assert r["intent"] == "sin_datos_dia" and "No hay datos para el 10/02/2026" in r["answer"]
    assert "cubre del 01/02/2026 al 01/02/2026" in r["answer"]

def test_hora_exacta_limite_60_minutos_presente():
    r = answer_question("¿Cuántas tiendas visibles había el 5 de febrero a las 02:00?", multi_day_df())
    assert r["intent"] == "valor_en_fecha" and "110" in r["answer"]

def test_hora_exacta_limite_61_minutos_ausente():
    r = answer_question("¿Cuántas tiendas visibles había el 5 de febrero a las 02:01?", multi_day_df())
    assert r["intent"] == "sin_datos_dia" and "cercano" in r["answer"]

def test_media_dia_fuera_de_cobertura_es_sin_datos_dia():
    r = answer_question("¿cuál es la media el 15 de febrero?", multi_day_df())
    assert r["intent"] == "sin_datos_dia" and "No hay datos para el 15/02/2026" in r["answer"]

def test_find_time_solo_dispara_sin_datos_dia():
    r = answer_question("máximo el 15 de febrero 8 pm", multi_day_df())
    assert r["intent"] == "sin_datos_dia" and "No hay datos para el 15/02/2026" in r["answer"]

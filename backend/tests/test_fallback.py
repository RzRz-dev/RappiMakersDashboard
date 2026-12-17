import pandas as pd
from app.fallback import answer_question

def sample_df():
    idx = pd.date_range("2026-02-01 00:00", periods=4, freq="1h", tz="America/Bogota")
    return pd.DataFrame({"timestamp": idx, "value": [10, 10, 20, 20]})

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

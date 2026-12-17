# Rappi Dashboard

Dashboard web + chat en español para explorar la disponibilidad de tiendas Rappi (métrica `synthetic_monitoring_visible_stores`, serie agregada nacional) entre el 1 y el 11 de febrero de 2026.

**Demo en vivo:** <https://mira-dashboard-mebl.onrender.com/>

**Repositorio:** <https://github.com/RzRz-dev/RappiMakersDashboard> · rama de trabajo y despliegue: `feat/rappi-dashboard`

## 1. Qué es y funcionalidades

Aplicación de una página (servida desde un único contenedor en producción): el frontend (React) consume la API de FastAPI en el mismo origen y todo el texto está en español (`es-CO`, zona horaria `America/Bogota`).

**Dashboard**
- Filtros por rango: presets "Todo el período", "Últimas 24 horas" y "Último día", fechas personalizadas acotadas a la cobertura y granularidad 1 min / 5 min / 1 h (por defecto 5 min en la UI).
- Tarjetas KPI (promedio, mediana, máximo, mínimo, tendencia y puntos), gráfico de área principal, barras de promedio por hora, lista de mayores caídas y tabla diaria con botón "Ver día".
- Estados de carga, rango vacío y error con "Reintentar"; aviso "Actualizando…" con `aria-live` y nota cuando el último día es parcial.
- Estética Rappi: fondo blanco, bordes rojos `#d9360d` y cabecera con degradado.
- Accesibilidad: foco visible, contraste AA, etiquetas `role="img"` en los gráficos, `role="log"` en el chat y respeto a `prefers-reduced-motion`.

**Chat sobre los datos** (consulta el rango activo en los filtros)
- Respuestas con insignia de modo: "IA (LLM)", "Determinista (sin API)" o "Error".
- 6 preguntas de ejemplo como chips, indicador "Consultando datos…" y anuncios con `role="log"`.
- Intenciones deterministas: máximo/mínimo y cuándo, promedio, mediana, tendencia, mejor/peor hora, mejor día, mayores caídas, comparación entre dos días, valor en una fecha y hora (incluye horas verbales de 12 h), cobertura y rechazo explícito de preguntas por tienda/región/ciudad.
- Ejemplos:
  - ¿Cuál fue el máximo y cuándo?
  - ¿Qué día tuvo mayor promedio?
  - ¿Cuál es la mejor hora?
  - Muéstrame las mayores caídas
  - Compara el 5 de febrero con el 10 de febrero
  - ¿Cuántas tiendas visibles había el 2026-02-01 a las 20:00?

### Vistazo a los datos (todo el período, 67.141 puntos)

| Indicador | Valor |
|---|---|
| Promedio | 3.208.767 tiendas visibles |
| Mediana | 3.542.039 |
| Máximo | 6.198.472 el 06/02/2026 16:01 |
| Mínimo | 0 el 03/02/2026 06:11 |
| Hora pico / valle | 17:00 (prom. 5.247.763) / 06:00 (prom. 13.241) |
| Mejor día (promedio) | 06/02/2026 (3.722.633) |
| Mayor caída (1 min) | 08/02/2026 18:32: 3.724.222 → 3.064.452 (−17,7 %) |

## 2. Arquitectura

```
Navegador · React 19 + Vite + Recharts 3
   │  GET /health · GET /api/dashboard · POST /api/chat
   ▼
FastAPI (Python 3.12) ─ pandas DataFrame en memoria (67.141 puntos)
   ├─ ETL · estadísticas · respuestas deterministas (sin red)
   └─ (opcional) LLM OpenAI-compatible: POST {LLM_BASE_URL}/chat/completions
```

En producción un único contenedor Docker sirve el frontend compilado como estáticos desde FastAPI (mismo origen, sin CORS). En desarrollo, Vite corre en `:5173` y hace proxy de `/api` y `/health` hacia `:8000`.

| Módulo | Responsabilidad |
|---|---|
| `backend/app/etl.py` | Lee los CSV anchos, valida y construye/lee la serie limpia `timestamp,value` en `America/Bogota`. |
| `backend/app/stats.py` | Filtro por rango, métricas, remuestreo, perfil horario, resumen diario, mayores caídas y valor más cercano. |
| `backend/app/fallback.py` | Respuestas deterministas en español según la intención detectada. |
| `backend/app/llm.py` | Cliente OpenAI-compatible configurable por entorno; redacta la clave en mensajes de error. |
| `backend/app/chat.py` | Orquesta determinista → LLM, validación del request, guard numérico y fallback. |
| `backend/app/main.py` | FastAPI: carga del CSV al arranque, endpoints y montaje de estáticos. |
| `scripts/build_dataset.py` | Reconstruye `backend/data/series.csv` a partir de los CSV originales. |
| `frontend/src/` | `App.jsx`, `api.js`, `styles.css`, `components/*` y tests de helpers en `api.test.mjs`. |

**Determinista primero, LLM solo como reescritura.** Por cada pregunta se calcula siempre primero la respuesta determinista (`fallback.py`). Las intenciones `sin_datos`, `sin_datos_dia` y `fuera_de_alcance` **nunca** llaman al LLM. Si hay proveedor configurado, el LLM recibe la pregunta, los hechos JSON calculados y una `respuesta_borrador`, y únicamente puede reescribir el borrador con otras palabras. La reescritura se acepta solo si el guard numérico `numeric_tokens` obtiene en ambas respuestas exactamente la misma lista ordenada de tokens numéricos (con signo); si algún token no se puede interpretar (p. ej. el formato inglés `1,234.56`), el guard falla cerrado y se descarta. Cualquier error del proveedor (HTTP, timeout, respuesta vacía/inválida/demasiado larga) devuelve la respuesta determinista; el servidor registra el motivo sanitizado (clave redactada), por ejemplo `LLM fallo (ProviderError): HTTP 429 ...`.

## 3. Datos y ETL

- **Origen (201 archivos):** CSV anchos `AVAILABILITY-data*.csv` en `../Archivo/` de este workspace (fuera del repo), es decir, en el directorio padre del repo. Cada archivo trae una sola fila de métrica (`NOW,synthetic_monitoring_visible_stores`) y los **timestamps como columnas** cada 10 s en hora de Colombia, p. ej. `Sun Feb 01 2026 15:59:40 GMT-0500 (hora estándar de Colombia)`; no es el formato largo habitual.
- **Serie limpia versionada:** `backend/data/series.csv` con 67.141 puntos únicos, de `2026-02-01T06:11:20-05:00` a `2026-02-11T15:00:00-05:00` (`America/Bogota`), columnas `timestamp,value`. Es agregada nacional: no tiene columnas de tienda ni región.
- **Calidad:** el ETL valida filas y columnas, timestamps duplicados, valores no numéricos o no enteros y conflictos entre archivos; falla con un error explícito en lugar de adivinar.
- **Huecos:** la serie no es continua cada 10 s (tiene cortes nocturnos y algunos huecos cortos); los cálculos de caídas no comparan a través de ellos y el chat avisa cuando no hay registro cercano.

Reconstruir la serie desde los CSV originales (desde la raíz del repo):

```bash
python scripts/build_dataset.py --input-dir ../Archivo
```

Escribe por defecto `backend/data/series.csv` (se puede cambiar con `--output`). Los 201 CSV originales no están en el repo: en un clon nuevo hay que contar con ellos y pasar su directorio como `--input-dir`.

## 4. Correr local

### Docker (recomendado; igual que producción)

```bash
docker build -t rappi-dashboard .
docker run --rm -p 8000:8000 rappi-dashboard
# abrir http://localhost:8000
```

Para habilitar el LLM en local, añade `-e LLM_BASE_URL=... -e LLM_API_KEY=... -e LLM_MODEL=...` (ver variables abajo).

### Modo desarrollo

Python 3.12 y Node 20 son las versiones de la imagen Docker; en local funciona con esas versiones o superiores.

```bash
# Terminal 1 — backend (desde backend/)
pip install -r requirements-dev.txt
uvicorn app.main:app --port 8000

# Terminal 2 — frontend (desde frontend/)
npm install
npm run dev   # http://localhost:5173; proxy de /api y /health a localhost:8000
```

### Tests y build

```bash
# Desde la raíz, con las dependencias de backend/requirements-dev.txt instaladas
pytest backend/tests -q

cd frontend
npm test
npm run build
```

`backend/conftest.py` existe para que `pytest` resuelva los imports `app.*` desde la raíz. Dependencias: `backend/requirements.txt` (FastAPI, Uvicorn, pandas, httpx); `requirements-dev.txt` añade pytest; `requirements.lock` fija las versiones que instala la imagen Docker.

## 5. Variables de entorno

`.env.example` es la plantilla. La app **no carga `.env` automáticamente**: lee variables del entorno del proceso. Tanto `.env` como `backend/.env` están en `.gitignore`. En Render, las variables se configuran en el panel **Environment** del servicio.

```bash
# Docker (desde la raíz; copiar es opcional, luego editar .env)
cp .env.example .env
docker run --rm --env-file .env -p 8000:8000 rappi-dashboard

# Modo dev (desde la raíz)
cp .env.example backend/.env
cd backend
uvicorn app.main:app --port 8000 --env-file .env
# o exporta las variables a mano antes de lanzar uvicorn
```

| Variable | Obligatoria | Default / ejemplo | Uso |
|---|---|---|---|
| `DATA_PATH` | No | vacío → `backend/data/series.csv` | Ruta al CSV limpio. Si no existe o no se puede leer, la app falla al arrancar. |
| `LLM_BASE_URL` | No (ver nota) | `https://generativelanguage.googleapis.com/v1beta/openai/` | URL base compatible con OpenAI (`POST {base}/chat/completions`). |
| `LLM_API_KEY` | No (ver nota) | vacío | Clave del proveedor. |
| `LLM_MODEL` | No (ver nota) | `<pega-el-id-del-modelo-gratuito-de-AI-Studio>` | ID del modelo. |
| `LLM_PROVIDER_NAME` | No | `LLM` (ejemplo: `Gemini`) | Nombre del proveedor para logs de error. |
| `LLM_TIMEOUT_SECONDS` | No | `20` | Timeout HTTP del LLM en segundos (valor inválido o ≤ 0 → 20). |

Nota: todas las variables `LLM_*` son opcionales; para activar el LLM deben estar `LLM_BASE_URL`, `LLM_API_KEY` y `LLM_MODEL`. Sin clave, el chat funciona solo en modo determinista.

Ejemplo para Gemini free tier (AI Studio):

```dotenv
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_API_KEY=<tu-clave-de-Google-AI-Studio>
LLM_MODEL=<pega-el-id-del-modelo-gratuito-de-AI-Studio>
LLM_PROVIDER_NAME=Gemini
LLM_TIMEOUT_SECONDS=20
DATA_PATH=
```

Cualquier proveedor compatible con OpenAI (`/chat/completions`) sirve cambiando solo las variables: Gemini free tier, Groq, OpenRouter, OpenAI u Ollama local. La clave nunca se versiona (`.env` y `backend/.env` están en `.gitignore`), nunca llega al navegador y se configura en el entorno del host.

## 6. API

Todo es JSON y se sirve en el mismo origen que la UI. `start`/`end` aceptan ISO 8601 (sin zona horaria se asumen `America/Bogota`).

### `GET /health`

```json
{"status": "ok", "points": 67141}
```

### `GET /api/dashboard?start=&end=&granularity=1min|5min|1h`

`start` y `end` son opcionales. `granularity` por defecto es `1min` en la API (la UI usa `5min`).

```json
{
  "coverage": {"start": "ISO", "end": "ISO", "total_points": 67141},
  "range": {"count": 0, "average": 0, "median": 0, "min_value": 0, "min_at": "ISO",
            "max_value": 0, "max_at": "ISO", "trend_pct": 0, "first_at": "ISO", "last_at": "ISO"},
  "series": [{"timestamp": "ISO", "value": 0}],
  "hourly": [{"hour": 0, "average": 0}],
  "daily": [{"date": "YYYY-MM-DD", "count": 0, "average": 0, "median": 0, "min_value": 0, "max_value": 0}],
  "drops": [{"at": "ISO", "before": 0, "after": 0, "change_pct": 0}]
}
```

- `daily` siempre cubre todo el dataset (se precalcula al arranque); `range`, `series`, `hourly` y `drops` se filtran por `start`/`end`.
- `hourly` siempre trae 24 entradas (`average: null` si esa hora no tiene datos); `drops` trae hasta 5. Con rango vacío, `range` devuelve `count: 0` y valores `null`, y las listas quedan vacías salvo `hourly` (24 entradas nulas) y `daily`.
- **Errores 422:** `granularity` fuera de `1min|5min|1h`; `start`/`end` con fecha inválida o vacía; `start > end`.

### `POST /api/chat`

Body: `{"question": "...", "start": "opcional", "end": "opcional"}` (el frontend envía el rango de los filtros).
Respuesta: `{"answer": "...", "mode": "llm" | "deterministic", "intent": "..."}`.

```bash
curl -s -X POST https://mira-dashboard-mebl.onrender.com/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"¿Cuál fue el máximo y cuándo?"}'
```

**Errores 422:** `start`/`end` con fecha inválida o vacía; `start > end`; `question` ausente, vacía, solo espacios o de más de 1000 caracteres (se aplica `strip` y se rechaza si queda vacía).

## 7. Despliegue

- **Un solo contenedor multi-stage:** `node:20-alpine` compila el frontend con Vite y `python:3.12-slim` instala `backend/requirements.lock`, copia la app y los estáticos, y corre como usuario no root `app` con `exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`.
- **Render (free):** Web Service con Language **Docker**, rama `feat/rappi-dashboard`, Dockerfile `./Dockerfile`, región Virginia. URL en vivo: <https://mira-dashboard-mebl.onrender.com/> (verificado: `/health` responde `{"status":"ok","points":67141}` y el chat responde).
- **Auto-deploy:** cada push a `feat/rappi-dashboard` redespliega automáticamente. Los cambios de variables de entorno requieren un redeploy para aplicarse.
- **Puerto:** Render inyecta `PORT`; el `CMD` en forma shell del Dockerfile usa `${PORT:-8000}` (en local, 8000 por defecto).
- **Free tier:** el servicio duerme tras 15 min de inactividad; el primer request puede tardar ~1 min en despertar.

## 8. Límites y decisiones

- **Solo serie agregada nacional:** no hay desglose por tienda, región ni ciudad. Esas preguntas se rechazan explícitamente (`fuera_de_alcance`) y el chat sugiere los temas disponibles.
- **Chat por reglas:** las intenciones se detectan con palabras clave y expresiones en español (`fallback.py`), no con un clasificador LLM; una pregunta fuera de los patrones recibe un texto de ayuda.
- **Datos en memoria:** el CSV se carga una vez al arranque en un DataFrame de pandas. Con 67.141 puntos es suficiente; escalar a años de datos requeriría una base de datos.
- **Sin forecasting, autenticación ni ingesta en tiempo real.**
- **`/api/chat` sin autenticación:** cualquiera puede disparar llamadas al proveedor LLM y consumir su cuota. Riesgo aceptado para esta demo pública en free tier; el rate limiting queda como trabajo futuro.
- **Mayores caídas:** se calculan sobre promedios de 1 minuto, solo entre minutos consecutivos (nunca a través de un hueco de datos); hasta 3 en el chat y 5 en el dashboard; la variación porcentual es contra el minuto anterior.
- **Tendencia (`trend_pct`):** media de la segunda mitad del rango frente a la media de la primera mitad; si la primera media es 0 y la segunda no, es `null` (no calculable) y el chat lo explica.
- **Fechas y horas:** una fecha fuera de la cobertura devuelve "sin datos" (`sin_datos_dia`) sin llamar al LLM. Con fecha y hora dentro de la cobertura se usa el registro más cercano solo si está a ≤ 60 minutos; si no, se informa que no hay registro cercano. Una fecha sin hora devuelve el promedio (con máx/mín) del día o `sin_datos_dia`.
- **Último día parcial:** el 11/02/2026 los datos llegan hasta las 15:00; la tabla diaria muestra una nota cuando aplica.
- **Cobertura de tests:** 102 tests de backend (ETL, estadísticas, API, chat y fallback) y 15 tests unitarios de frontend que cubren solo helpers de `api.js`; no hay tests de componentes, e2e ni CI configurado.

## 9. Nota sobre uso de IA y presentación

El proyecto se desarrolló con asistencia de un agente de IA (OpenCode) y verificación continua: tests de backend y frontend, build de producción, pruebas contra la app desplegada en vivo (`/health`, dashboard y chat) y revisión de cada cambio frente a los requisitos. La presentación solicitada sobre herramientas de IA y decisiones de diseño se entrega por separado junto con la postulación; no forma parte de este repositorio.

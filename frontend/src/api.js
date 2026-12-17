const nf = new Intl.NumberFormat('es-CO')
export const fmtNum = (v) => (Number.isFinite(v) ? nf.format(Math.round(v)) : '—')
export const fmtPct = (v) => (Number.isFinite(v) ? `${v.toFixed(1).replace('.', ',')} %` : '—')
export function fmtDateTime(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('es-CO', { timeZone: 'America/Bogota', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }).format(date)
}
export function bogotaDateKey(iso) {
  if (!iso) return ''
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' }).format(date)
}
export function dayStartISO(dateKey) { return `${dateKey}T00:00:00-05:00` }
export function dayEndISO(dateKey) { return `${dateKey}T23:59:59-05:00` }
export function presetRange(key, coverage) {
  if (!coverage) return { startISO: null, endISO: null }
  if (key === 'todo') return { startISO: null, endISO: null }
  if (key === 'ultimo') {
    const d = bogotaDateKey(coverage.end)
    return { startISO: dayStartISO(d), endISO: dayEndISO(d) }
  }
  if (key === '24h') {
    return {
      startISO: new Date(new Date(coverage.end).getTime() - 24 * 3600e3).toISOString(),
      endISO: coverage.end,
    }
  }
  return { startISO: null, endISO: null }
}

const NETWORK_ERROR_MESSAGE = 'No se pudo contactar el servidor. Revisa tu conexión e inténtalo de nuevo.'

async function assertOk(res, fallbackMessage) {
  if (res.ok) return
  let message = fallbackMessage
  try {
    const body = await res.json()
    if (typeof body?.detail === 'string' && body.detail) {
      message = body.detail
    } else if (Array.isArray(body?.detail)) {
      const messages = body.detail.map((item) => item?.msg).filter(Boolean)
      if (messages.length) message = messages.join('; ')
    }
  } catch {
    // Non-JSON or missing body: keep the status-based fallback message.
  }
  throw new Error(message)
}

function rethrowFetchError(err) {
  if (err?.name === 'AbortError') throw err
  throw new Error(NETWORK_ERROR_MESSAGE)
}

export async function fetchDashboard({ startISO, endISO, granularity = '1min' }, signal) {
  const q = new URLSearchParams()
  if (granularity) q.set('granularity', granularity)
  if (startISO) q.set('start', startISO)
  if (endISO) q.set('end', endISO)
  let res
  try {
    res = await fetch(`/api/dashboard?${q}`, { signal })
  } catch (err) {
    rethrowFetchError(err)
  }
  await assertOk(res, `Error ${res.status} al cargar datos`)
  return res.json()
}

export async function postChat(payload, signal) {
  let res
  try {
    res = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload), signal })
  } catch (err) {
    rethrowFetchError(err)
  }
  await assertOk(res, `Error ${res.status} al enviar la pregunta`)
  return res.json()
}

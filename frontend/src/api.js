const nf = new Intl.NumberFormat('es-CO')
export const fmtNum = (v) => (v == null ? '—' : nf.format(Math.round(v)))
export const fmtPct = (v) => (v == null ? '—' : `${v.toFixed(1).replace('.', ',')} %`)
export function fmtDateTime(iso) {
  if (!iso) return '—'
  return new Intl.DateTimeFormat('es-CO', { timeZone: 'America/Bogota', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }).format(new Date(iso))
}
export function bogotaDateKey(iso) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' }).format(new Date(iso))
}
export function dayStartISO(dateKey) { return `${dateKey}T00:00:00-05:00` }
export function dayEndISO(dateKey) { return `${dateKey}T23:59:59-05:00` }

export async function fetchDashboard({ startISO, endISO, granularity }, signal) {
  const q = new URLSearchParams({ granularity })
  if (startISO) q.set('start', startISO)
  if (endISO) q.set('end', endISO)
  const res = await fetch(`/api/dashboard?${q}`, { signal })
  if (!res.ok) throw new Error(`Error ${res.status} al cargar datos`)
  return res.json()
}

export async function postChat(payload) {
  const res = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
  if (!res.ok) throw new Error(`Error ${res.status} al enviar la pregunta`)
  return res.json()
}

import { useEffect, useState } from 'react'
import { fetchDashboard, fmtDateTime, bogotaDateKey, dayStartISO, dayEndISO, presetRange } from './api'
import Filters from './components/Filters'
import KpiCards from './components/KpiCards'
import MainChart from './components/MainChart'
import HourlyChart from './components/HourlyChart'
import DailyTable from './components/DailyTable'
import DropsList from './components/DropsList'
import ChatPanel from './components/ChatPanel'

export default function App() {
  const [data, setData] = useState(null)
  const [coverage, setCoverage] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [reload, setReload] = useState(0)
  const [preset, setPreset] = useState('todo')
  const [startISO, setStartISO] = useState(null)
  const [endISO, setEndISO] = useState(null)
  const [granularity, setGranularity] = useState('5min')

  useEffect(() => {
    const ctrl = new AbortController()
    setLoading(true); setError(null)
    fetchDashboard({ startISO, endISO, granularity }, ctrl.signal)
      .then((d) => { setData(d); setCoverage(d.coverage) })
      .catch((e) => { if (e.name !== 'AbortError') setError(e.message) })
      .finally(() => { if (!ctrl.signal.aborted) setLoading(false) })
    return () => ctrl.abort()
  }, [startISO, endISO, granularity, reload])

  const minDate = coverage ? bogotaDateKey(coverage.start) : undefined
  const maxDate = coverage ? bogotaDateKey(coverage.end) : undefined
  const startDate = startISO ? bogotaDateKey(startISO) : (minDate ?? '')
  const endDate = endISO ? bogotaDateKey(endISO) : (maxDate ?? '')

  function applyPreset(key) {
    if (!coverage) return
    setPreset(key)
    const range = presetRange(key, coverage)
    setStartISO(range.startISO); setEndISO(range.endISO)
  }
  function handleStartDate(dateKey) { setPreset('custom'); setStartISO(dateKey === '' ? null : dayStartISO(dateKey)) }
  function handleEndDate(dateKey) { setPreset('custom'); setEndISO(dateKey === '' ? null : dayEndISO(dateKey)) }
  function selectDay(dateKey) { setPreset('custom'); setStartISO(dayStartISO(dateKey)); setEndISO(dayEndISO(dateKey)) }
  const isEmpty = data && data.range.count === 0

  return (
    <div className="app">
      <header className="header">
        <h1>Disponibilidad de tiendas</h1>
        <p>Tiendas visibles (<code>synthetic_monitoring_visible_stores</code>) · Febrero 2026</p>
        {coverage && <p className="coverage">Datos del {fmtDateTime(coverage.start)} al {fmtDateTime(coverage.end)} ({coverage.total_points.toLocaleString('es-CO')} puntos)</p>}
      </header>

      <Filters preset={preset} onPreset={applyPreset} startDate={startDate} endDate={endDate}
        onStartDate={handleStartDate} onEndDate={handleEndDate}
        granularity={granularity} onGranularity={setGranularity} minDate={minDate} maxDate={maxDate} />

      {error && <div className="error-card">No se pudieron cargar los datos ({error}). <button type="button" onClick={() => setReload((r) => r + 1)}>Reintentar</button></div>}
      {loading && !data && <div className="skeleton-grid"><div className="skeleton" /><div className="skeleton" /><div className="skeleton" /></div>}
      {isEmpty && !error && <p className="empty-card">Sin datos en el rango seleccionado. Ajusta las fechas para ver resultados.</p>}
      {loading && data && <p aria-live="polite" className="updating">Actualizando…</p>}

      {data && !isEmpty && !error && (
        <>
          <KpiCards range={data.range} />
          <section className="card">
            <h2>Tiendas visibles en el tiempo</h2>
            <MainChart series={data.series} />
          </section>
          <div className="grid-2">
            <section className="card"><h2>Patrón por hora del día</h2><HourlyChart hourly={data.hourly} /></section>
            <section className="card"><h2>Mayores caídas</h2><DropsList drops={data.drops} /></section>
          </div>
          <section className="card">
            <h2>Resumen diario (todo el período)</h2>
            <DailyTable daily={data.daily} onSelectDay={selectDay} lastDateTime={coverage?.end} />
          </section>
        </>
      )}
      <ChatPanel startISO={startISO} endISO={endISO} />
    </div>
  )
}

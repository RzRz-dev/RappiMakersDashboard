import { fmtNum, fmtPct, fmtDateTime } from '../api.js'

export default function KpiCards({ range }) {
  if (!range || range.count === 0) return null
  return (
    <section className="kpi-cards">
      <div className="kpi-card">
        <span className="kpi-label">Promedio</span>
        <span className="kpi-value">{fmtNum(range.average)}</span>
      </div>
      <div className="kpi-card">
        <span className="kpi-label">Mediana</span>
        <span className="kpi-value">{fmtNum(range.median)}</span>
      </div>
      <div className="kpi-card">
        <span className="kpi-label">Máximo</span>
        <span className="kpi-value">{fmtNum(range.max_value)}</span>
        <span className="kpi-sublabel">{fmtDateTime(range.max_at)}</span>
      </div>
      <div className="kpi-card">
        <span className="kpi-label">Mínimo</span>
        <span className="kpi-value">{fmtNum(range.min_value)}</span>
        <span className="kpi-sublabel">{fmtDateTime(range.min_at)}</span>
      </div>
      <div className="kpi-card">
        <span className="kpi-label">Tendencia</span>
        <span className="kpi-value">{fmtPct(range.trend_pct)}</span>
      </div>
      <div className="kpi-card">
        <span className="kpi-label">Puntos</span>
        <span className="kpi-value">{fmtNum(range.count)}</span>
      </div>
    </section>
  )
}

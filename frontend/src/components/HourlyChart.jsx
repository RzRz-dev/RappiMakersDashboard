import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import { fmtNum } from '../api'

export default function HourlyChart({ hourly }) {
  const data = (hourly ?? []).filter((h) => h.average != null)
  if (data.length === 0) return <p className="empty">Sin datos para graficar en este rango.</p>
  return (
    <div className="chart-box" role="img" aria-label="Gráfico de promedio por hora del día">
      <ResponsiveContainer width="100%" height={260}>
        <BarChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="hour" tickFormatter={(h) => `${String(h).padStart(2, '0')}:00`} minTickGap={24} tick={{ fontSize: 11 }} />
          <YAxis tickFormatter={(v) => fmtNum(v)} width={76} tick={{ fontSize: 11 }} />
          <Tooltip formatter={(v) => [fmtNum(v), 'Tiendas visibles']} labelFormatter={(h) => `${String(h).padStart(2, '0')}:00`} />
          <Bar dataKey="average" fill="#ff441f" radius={[6, 6, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

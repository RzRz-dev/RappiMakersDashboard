import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import { fmtNum, fmtDateTime } from '../api'

export default function MainChart({ series }) {
  if (!series || series.length === 0) return <p className="empty">Sin datos para graficar en este rango.</p>
  return (
    <div className="chart-box" role="img" aria-label="Gráfico de tiendas visibles en el tiempo">
      <ResponsiveContainer width="100%" height={340}>
        <AreaChart data={series} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="timestamp" tickFormatter={fmtDateTime} minTickGap={48} tick={{ fontSize: 11 }} />
          <YAxis tickFormatter={(v) => fmtNum(v)} width={76} tick={{ fontSize: 11 }} />
          <Tooltip formatter={(v) => [fmtNum(v), 'Tiendas visibles']} labelFormatter={(v) => fmtDateTime(v)} />
          <Area type="monotone" dataKey="value" stroke="#0f766e" fill="#0f766e" fillOpacity={0.18} dot={false} isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

import { fmtDateTime, fmtNum, fmtPct } from '../api'

export default function DropsList({ drops }) {
  if (!drops || drops.length === 0) return <p className="empty">Sin caídas registradas en este rango.</p>
  return (
    <>
      <ul>
        {drops.map((d) => (
          <li key={d.at}>
            {fmtDateTime(d.at)} — {fmtNum(d.before)} → {fmtNum(d.after)} ({fmtPct(d.change_pct)})
          </li>
        ))}
      </ul>
      <p className="hint">Caídas calculadas sobre agregados de 1 minuto.</p>
    </>
  )
}

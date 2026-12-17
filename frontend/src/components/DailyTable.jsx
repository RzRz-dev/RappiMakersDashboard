import { fmtNum, fmtDateTime, bogotaDateKey } from '../api'

export default function DailyTable({ daily, onSelectDay, lastDateTime }) {
  const rows = daily ?? []
  const lastDate = bogotaDateKey(lastDateTime)
  const showFootnote = Boolean(lastDateTime && lastDate && rows.some((row) => row.date === lastDate))
  return (
    <>
      <table>
        <thead>
          <tr>
            <th scope="col">Fecha</th>
            <th scope="col">Puntos</th>
            <th scope="col">Promedio</th>
            <th scope="col">Mediana</th>
            <th scope="col">Máximo</th>
            <th scope="col">Mínimo</th>
            <th scope="col" />
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.date}>
              <td>{row.date}</td>
              <td>{fmtNum(row.count)}</td>
              <td>{fmtNum(row.average)}</td>
              <td>{fmtNum(row.median)}</td>
              <td>{fmtNum(row.max_value)}</td>
              <td>{fmtNum(row.min_value)}</td>
              <td>
                <button type="button" aria-label={`Ver día ${row.date}`} onClick={() => onSelectDay(row.date)}>Ver día</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {showFootnote && <p className="hint">El último día es parcial (datos hasta {fmtDateTime(lastDateTime)}).</p>}
    </>
  )
}

const PRESETS = [
  { key: 'todo', label: 'Todo el período' },
  { key: '24h', label: 'Últimas 24 horas' },
  { key: 'ultimo', label: 'Último día' },
]

export default function Filters({ preset, onPreset, startDate, endDate, onStartDate, onEndDate, granularity, onGranularity, minDate, maxDate }) {
  return (
    <div className="filters">
      <div className="preset-buttons">
        {PRESETS.map(({ key, label }) => (
          <button key={key} type="button" className={preset === key ? 'active' : ''} aria-pressed={preset === key} onClick={() => onPreset(key)}>
            {label}
          </button>
        ))}
      </div>
      <label>
        Desde
        <input type="date" value={startDate} min={minDate} max={endDate || maxDate} onChange={(e) => onStartDate(e.target.value)} />
      </label>
      <label>
        Hasta
        <input type="date" value={endDate} min={startDate || minDate} max={maxDate} onChange={(e) => onEndDate(e.target.value)} />
      </label>
      <label>
        Granularidad
        <select value={granularity} onChange={(e) => onGranularity(e.target.value)}>
          <option value="1min">1 minuto</option>
          <option value="5min">5 minutos</option>
          <option value="1h">1 hora</option>
        </select>
      </label>
    </div>
  )
}

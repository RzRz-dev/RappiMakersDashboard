import { useState } from 'react'
import { postChat } from '../api'

const EXAMPLES = [
  '¿Cuál fue el máximo y cuándo?',
  '¿Qué día tuvo mayor promedio?',
  '¿Cuál es la mejor hora?',
  'Muéstrame las mayores caídas',
  'Compara el 5 de febrero con el 10 de febrero',
  '¿Cuántas tiendas visibles había el 2026-02-01 a las 20:00?',
]

export default function ChatPanel({ startISO, endISO }) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)

  async function submit(questionText) {
    const q = (questionText ?? input).trim()
    if (!q || sending) return
    setMessages((m) => [...m, { role: 'user', text: q }])
    setInput('')
    setSending(true)
    try {
      const r = await postChat({ question: q, start: startISO, end: endISO })
      setMessages((m) => [...m, { role: 'assistant', text: r.answer, mode: r.mode }])
    } catch (e) {
      setMessages((m) => [...m, { role: 'assistant', text: e?.message || 'No pude contactar el servidor. Revisa tu conexión e inténtalo de nuevo.', mode: 'error' }])
    } finally {
      setSending(false)
    }
  }

  return (
    <section className="card chat-card" id="chat">
      <h2>Pregunta sobre los datos</h2>
      <p className="hint">El chat usa el rango actualmente seleccionado en los filtros.</p>
      <div className="chips">
        {EXAMPLES.map((ex) => (
          <button key={ex} type="button" className="chip" disabled={sending} onClick={() => submit(ex)}>{ex}</button>
        ))}
      </div>
      <div className="messages" role="log" aria-label="Conversación">
        {messages.length === 0 && <p className="empty">Aún no hay preguntas. Toca un ejemplo o escribe la tuya.</p>}
        {messages.map((m, i) => (
          <div key={i} className={`msg msg-${m.role}`}>
            <p>{m.text}</p>
            {m.role === 'assistant' && m.mode && (
              <span className={`badge badge-${m.mode}`}>{m.mode === 'llm' ? 'IA (LLM)' : m.mode === 'error' ? 'Error' : 'Determinista (sin API)'}</span>
            )}
          </div>
        ))}
        {sending && <p className="thinking">Consultando datos…</p>}
      </div>
      <form className="chat-form" onSubmit={(e) => { e.preventDefault(); submit() }}>
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Escribe tu pregunta…" aria-label="Tu pregunta" />
        <button type="submit" disabled={sending || !input.trim()}>{sending ? 'Enviando…' : 'Enviar'}</button>
      </form>
    </section>
  )
}

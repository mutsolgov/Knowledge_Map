import { useState, useRef, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import { searchQuery } from '../api'

const EXAMPLES = [
  'Какие методы обессоливания воды подходят для обогатительной фабрики, если исходная вода содержит сульфаты, хлориды по 200–300 мг/л?',
  'Какие технические решения организации циркуляции католита при электроэкстракции никеля описаны в мировой практике?',
  'Покажите все публикации по распределению Au, Ag и МПГ между штейном и шлаком',
  'Какие способы закачки шахтных вод в глубокие горизонты применялись в России и за рубежом?',
]

export default function ChatPage() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const messagesEnd = useRef(null)

  useEffect(() => { messagesEnd.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const handleSend = async (text) => {
    const query = text || input.trim()
    if (!query || loading) return
    setInput('')
    setMessages(prev => [...prev, { role: 'user', content: query }])
    setLoading(true)
    try {
      const res = await searchQuery(query)
      const sources = (res.results || []).slice(0, 5).map(r =>
        `• ${r.title || r.source}${r.year ? ` (${r.year})` : ''} — релевантность: ${(r.score * 100).toFixed(0)}%`
      ).join('\n')
      const content = res.answer || 'Не удалось получить ответ.'
      const fullContent = sources ? `${content}\n\n---\n**Источники:**\n${sources}` : content
      setMessages(prev => [...prev, { role: 'assistant', content: fullContent, data: res }])
    } catch (e) {
      setMessages(prev => [...prev, { role: 'assistant', content: `Ошибка: ${e.message}` }])
    }
    setLoading(false)
  }

  return (
    <>
      <div className="page-header">
        <h2>🔍 Поиск знаний</h2>
        <p>Задайте вопрос на естественном языке по горно-металлургической тематике</p>
      </div>
      <div className="chat-container">
        <div className="chat-messages">
          {messages.length === 0 && (
            <div className="empty-state animate-in">
              <div className="icon">🧬</div>
              <h3 style={{ marginBottom: 8 }}>Научный Клубок</h3>
              <p style={{ marginBottom: 24 }}>Единая карта знаний R&D для горно-металлургической отрасли</p>
              <div style={{ display: 'grid', gap: 8, maxWidth: 700 }}>
                {EXAMPLES.map((ex, i) => (
                  <button key={i} className="btn btn-secondary" style={{ textAlign: 'left', fontSize: 13, whiteSpace: 'normal' }}
                    onClick={() => handleSend(ex)}>
                    <span>💡</span> {ex}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((msg, i) => (
            <div key={i} className={`message ${msg.role} animate-in`}>
              <div className="message-content">
                {msg.role === 'assistant' ? <ReactMarkdown>{msg.content}</ReactMarkdown> : msg.content}
              </div>
            </div>
          ))}
          {loading && (
            <div className="message assistant animate-in">
              <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                <div className="spinner" style={{ width: 20, height: 20, borderWidth: 2 }}></div>
                <span style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Анализирую базу знаний...</span>
              </div>
            </div>
          )}
          <div ref={messagesEnd} />
        </div>
        <div className="chat-input-area">
          <div className="chat-input-wrapper">
            <textarea className="chat-input" rows={1} value={input} placeholder="Задайте вопрос о материалах, процессах, оборудовании..."
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend() } }}
            />
            <button className="btn btn-primary btn-icon" onClick={() => handleSend()} disabled={loading}>➤</button>
          </div>
        </div>
      </div>
    </>
  )
}

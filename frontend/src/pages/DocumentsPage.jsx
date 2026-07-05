import { useState, useEffect } from 'react'
import { getDocuments, startProcessing, getProcessingStatus } from '../api'

export default function DocumentsPage() {
  const [docs, setDocs] = useState([])
  const [total, setTotal] = useState(0)
  const [category, setCategory] = useState('')
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)

  const loadDocs = async () => {
    setLoading(true)
    try {
      const data = await getDocuments(category)
      setDocs(data.files || [])
      setTotal(data.total || 0)
    } catch (e) { console.error(e) }
    setLoading(false)
  }

  const loadStatus = async () => {
    try { setStatus(await getProcessingStatus()) } catch (e) { console.error(e) }
  }

  useEffect(() => { loadDocs(); loadStatus() }, [category])
  useEffect(() => {
    if (status?.status === 'processing') {
      const interval = setInterval(loadStatus, 3000)
      return () => clearInterval(interval)
    }
  }, [status?.status])

  const handleStartProcessing = async (maxFiles) => {
    try { await startProcessing(maxFiles); loadStatus() } catch (e) { alert(e.message) }
  }

  const pct = status?.total_files ? Math.round((status.processed_files / status.total_files) * 100) : 0

  return (
    <>
      <div className="page-header"><h2>📄 Документы</h2><p>Управление источниками данных и обработка</p></div>
      <div className="page-body">
        {/* Processing Controls */}
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="card-header"><span className="card-title">⚙️ Обработка документов</span></div>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 16 }}>
            <button className="btn btn-primary" onClick={() => handleStartProcessing(null)} disabled={status?.status === 'processing'}>
              🚀 Обработать все
            </button>
            <button className="btn btn-secondary" onClick={() => handleStartProcessing(10)} disabled={status?.status === 'processing'}>
              Тест (10 файлов)
            </button>
            <button className="btn btn-secondary" onClick={() => handleStartProcessing(50)} disabled={status?.status === 'processing'}>
              Пакет (50 файлов)
            </button>
          </div>
          {status && status.status !== 'idle' && (
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 6 }}>
                <span>Статус: <strong style={{ color: status.status === 'processing' ? 'var(--accent-orange)' : status.status === 'completed' ? 'var(--accent-green)' : 'var(--accent-red)' }}>{status.status}</strong></span>
                <span>{status.processed_files || 0} / {status.total_files || 0} файлов</span>
              </div>
              <div style={{ height: 6, background: 'var(--bg-glass)', borderRadius: 3, overflow: 'hidden' }}>
                <div style={{ height: '100%', width: `${pct}%`, background: 'var(--gradient-main)', borderRadius: 3, transition: 'width 0.5s' }}></div>
              </div>
              {status.current_file && <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 6 }}>📄 {status.current_file}</div>}
              {status.failed_files > 0 && <div style={{ fontSize: 12, color: 'var(--accent-red)', marginTop: 4 }}>❌ Ошибок: {status.failed_files}</div>}
            </div>
          )}
        </div>

        {/* Filter & List */}
        <div className="filter-panel">
          <select className="filter-select" value={category} onChange={e => { setCategory(e.target.value) }}>
            <option value="">Все категории</option>
            {['Обзоры', 'Статьи', 'Доклады', 'Журналы', 'Материалы конференций'].map(c => <option key={c} value={c}>{c}</option>)}
          </select>
          <span style={{ fontSize: 13, color: 'var(--text-secondary)', alignSelf: 'center' }}>Всего файлов: {total}</span>
        </div>

        {loading ? <div className="loading"><div className="spinner"></div></div> : (
          <div className="results-list">
            {docs.map((doc, i) => (
              <div key={i} className="result-card">
                <div className="result-title">{doc.filename}</div>
                <div className="result-meta">
                  <span className="result-tag">{doc.category}</span>
                  <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>{(doc.size / 1024).toFixed(0)} КБ</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  )
}

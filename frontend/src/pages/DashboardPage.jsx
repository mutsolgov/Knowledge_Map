import { useState, useEffect } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts'
import { getStats, getGaps, getCoverage } from '../api'
import { translateType } from '../translations'

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#06b6d4', '#ef4444', '#64748b']

export default function DashboardPage() {
  const [stats, setStats] = useState(null)
  const [gaps, setGaps] = useState(null)
  const [coverage, setCoverage] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([getStats(), getGaps(), getCoverage()])
      .then(([s, g, c]) => { setStats(s); setGaps(g); setCoverage(c) })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="loading" style={{ height: '80vh' }}><div className="spinner"></div></div>

  const overview = stats?.overview || {}
  const entitiesByType = Object.entries(stats?.entities_by_type || {})
    .filter(([k]) => k !== 'Chunk').map(([name, value]) => ({ name: translateType(name), value }))
  const docsByType = Object.entries(stats?.documents_by_type || {}).map(([name, value]) => ({ name, value }))
  const docsByYear = Object.entries(stats?.documents_by_year || {})
    .map(([name, value]) => ({ name: String(name), value })).sort((a, b) => a.name.localeCompare(b.name))
  const coverageData = Object.entries(coverage?.coverage || {}).map(([name, d]) => ({ name, entities: d.entities, publications: d.publications }))

  return (
    <>
      <div className="page-header"><h2>📊 Дашборд</h2><p>Аналитика и метрики базы знаний</p></div>
      <div className="page-body">
        <div className="stats-grid">
          {[
            { label: 'Документов', value: overview.total_documents || 0, icon: '📄' },
            { label: 'Сущностей', value: overview.total_entities || 0, icon: '🏷️' },
            { label: 'Связей', value: overview.total_relations || 0, icon: '🔗' },
            { label: 'Чанков в индексе', value: overview.total_chunks_indexed || 0, icon: '📊' },
          ].map((s, i) => (
            <div key={i} className="stat-card animate-in" style={{ animationDelay: `${i * 0.1}s` }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div><div className="stat-value">{s.value.toLocaleString()}</div><div className="stat-label">{s.label}</div></div>
                <span className="stat-icon">{s.icon}</span>
              </div>
            </div>
          ))}
        </div>

        <div className="charts-grid">
          <div className="card chart-card">
            <div className="card-header"><span className="card-title">Сущности по типам</span></div>
            {entitiesByType.length > 0 ? (
              <ResponsiveContainer width="100%" height={250}>
                <PieChart><Pie data={entitiesByType} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={90} label={({ name, value }) => `${name}: ${value}`}>
                  {entitiesByType.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie><Tooltip /></PieChart>
              </ResponsiveContainer>
            ) : <div className="empty-state"><p>Нет данных</p></div>}
          </div>

          <div className="card chart-card">
            <div className="card-header"><span className="card-title">Документы по годам</span></div>
            {docsByYear.length > 0 ? (
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={docsByYear}><XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} /><Tooltip />
                  <Bar dataKey="value" fill="#3b82f6" radius={[4, 4, 0, 0]} /></BarChart>
              </ResponsiveContainer>
            ) : <div className="empty-state"><p>Нет данных</p></div>}
          </div>

          <div className="card chart-card">
            <div className="card-header"><span className="card-title">Покрытие по направлениям</span></div>
            {coverageData.length > 0 ? (
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={coverageData} layout="vertical"><XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <YAxis type="category" dataKey="name" width={130} tick={{ fill: '#94a3b8', fontSize: 11 }} /><Tooltip />
                  <Bar dataKey="entities" fill="#3b82f6" name="Сущности" /><Bar dataKey="publications" fill="#10b981" name="Публикации" /></BarChart>
              </ResponsiveContainer>
            ) : <div className="empty-state"><p>Нет данных</p></div>}
          </div>

          <div className="card chart-card">
            <div className="card-header"><span className="card-title">Топ материалы</span></div>
            <div style={{ maxHeight: 250, overflowY: 'auto' }}>
              {(stats?.top_materials || []).map((m, i) => (
                <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid var(--border-color)' }}>
                  <span style={{ fontSize: 13 }}>{m.name} {m.name_en ? <span style={{ color: 'var(--text-muted)' }}>({m.name_en})</span> : ''}</span>
                  <span style={{ fontSize: 12, color: 'var(--accent-cyan)' }}>{m.connections} связей</span>
                </div>
              ))}
              {!(stats?.top_materials?.length) && <div className="empty-state"><p>Нет данных</p></div>}
            </div>
          </div>
        </div>

        {gaps?.gaps?.length > 0 && (
          <div className="card" style={{ marginTop: 20 }}>
            <div className="card-header"><span className="card-title">⚠️ Пробелы в знаниях</span></div>
            {gaps.gaps.map((gap, i) => (
              <div key={i} style={{ marginBottom: 16, padding: 12, background: 'var(--bg-glass)', borderRadius: 8 }}>
                <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 4 }}>{gap.title}</div>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>{gap.description}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  )
}

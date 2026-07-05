import { useState, useEffect } from 'react'
import { getEntities, getEntityGraph } from '../api'
import { translateType } from '../translations'

const ENTITY_TYPES = ['', 'Material', 'Process', 'Equipment', 'Expert', 'Publication', 'Facility', 'Property']

export default function EntitiesPage() {
  const [entities, setEntities] = useState([])
  const [total, setTotal] = useState(0)
  const [type, setType] = useState('')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState(null)
  const [connections, setConnections] = useState([])

  const load = async () => {
    setLoading(true)
    try {
      const data = await getEntities(type, search)
      setEntities(data.entities || [])
      setTotal(data.total || 0)
    } catch (e) { console.error(e) }
    setLoading(false)
  }

  useEffect(() => { load() }, [type])

  const handleSearch = (e) => {
    e.preventDefault()
    load()
  }

  const handleSelect = async (entity) => {
    setSelected(entity)
    try {
      const data = await getEntityGraph(entity.name)
      const details = data.details || {}
      setConnections(details.connections || [])
    } catch (e) { console.error(e) }
  }

  return (
    <>
      <div className="page-header"><h2>📋 Сущности</h2><p>Просмотр и поиск сущностей в графе знаний</p></div>
      <div className="page-body">
        <div className="filter-panel">
          <select className="filter-select" value={type} onChange={e => setType(e.target.value)}>
            <option value="">Все типы</option>
            {ENTITY_TYPES.filter(Boolean).map(t => <option key={t} value={t}>{translateType(t)}</option>)}
          </select>
          <form onSubmit={handleSearch} style={{ display: 'flex', gap: 8, flex: 1 }}>
            <input className="chat-input" style={{ height: 38 }} placeholder="Поиск по названию..." value={search} onChange={e => setSearch(e.target.value)} />
            <button className="btn btn-primary btn-sm" type="submit">Найти</button>
          </form>
          <span style={{ fontSize: 13, color: 'var(--text-secondary)', alignSelf: 'center' }}>Всего: {total}</span>
        </div>

        <div style={{ display: 'flex', gap: 20 }}>
          <div style={{ flex: 1 }}>
            {loading ? <div className="loading"><div className="spinner"></div></div> : (
              <div className="entity-list">
                {entities.map((e, i) => (
                  <div key={i} className={`card entity-card ${selected?.name === e.name ? 'active' : ''}`}
                    onClick={() => handleSelect(e)}
                    style={selected?.name === e.name ? { borderColor: 'var(--accent-blue)' } : {}}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 8 }}>
                      <span className={`entity-type-badge ${e.type}`}>{translateType(e.type)}</span>
                      <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>{e.connections || 0} связей</span>
                    </div>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>{e.name}</div>
                    {e.name_en && <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{e.name_en}</div>}
                  </div>
                ))}
                {entities.length === 0 && <div className="empty-state"><div className="icon">🔍</div><p>Сущности не найдены</p></div>}
              </div>
            )}
          </div>

          {selected && (
            <div className="card" style={{ width: 350, position: 'sticky', top: 100, alignSelf: 'flex-start', maxHeight: 'calc(100vh - 200px)', overflowY: 'auto' }}>
              <span className={`entity-type-badge ${selected.type}`}>{translateType(selected.type)}</span>
              <h3 style={{ fontSize: 18, fontWeight: 600, marginTop: 12 }}>{selected.name}</h3>
              {selected.name_en && <p style={{ color: 'var(--text-muted)', fontSize: 13 }}>{selected.name_en}</p>}
              <div style={{ marginTop: 16, borderTop: '1px solid var(--border-color)', paddingTop: 16 }}>
                <h4 style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>Связи ({connections.length})</h4>
                {connections.map((c, i) => (
                  <div key={i} style={{ fontSize: 13, padding: '4px 0', display: 'flex', gap: 8 }}>
                    <span style={{ color: 'var(--accent-blue)', minWidth: 100 }}>{c.rel}</span>
                    <span>{c.name}</span>
                    <span className={`entity-type-badge ${c.type}`} style={{ fontSize: 10, padding: '0 4px' }}>{translateType(c.type)}</span>
                  </div>
                ))}
                {connections.length === 0 && <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>Нет связей</p>}
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  )
}

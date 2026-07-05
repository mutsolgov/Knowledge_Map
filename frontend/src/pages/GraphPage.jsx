import { useState, useEffect, useCallback, useRef } from 'react'
import ForceGraph2D from 'react-force-graph-2d'
import { getGraphData, getEntityGraph } from '../api'
import { translateType } from '../translations'

const TYPE_COLORS = {
  Material: '#10b981', Process: '#3b82f6', Equipment: '#f59e0b',
  Expert: '#8b5cf6', Publication: '#ec4899', Facility: '#06b6d4',
  Property: '#ef4444', Conclusion: '#64748b', Chunk: '#334155',
}

export default function GraphPage() {
  const [graphData, setGraphData] = useState({ nodes: [], links: [] })
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState(null)
  const [limit, setLimit] = useState(150)
  const fgRef = useRef()

  const loadGraph = useCallback(async () => {
    setLoading(true)
    try {
      const data = await getGraphData(limit)
      const nodeIds = new Set((data.nodes || []).map(n => n.id))
      setGraphData({
        nodes: (data.nodes || []).map(n => ({ ...n, color: TYPE_COLORS[n.type] || '#64748b' })),
        links: (data.edges || []).filter(e => nodeIds.has(e.source) && nodeIds.has(e.target))
          .map(e => ({ source: e.source, target: e.target, label: e.type })),
      })
    } catch (e) { console.error(e) }
    setLoading(false)
  }, [limit])

  useEffect(() => { loadGraph() }, [loadGraph])

  const handleNodeClick = async (node) => {
    setSelected(node)
    try {
      const detail = await getEntityGraph(node.label)
      if (detail.graph && detail.graph.nodes) {
        const existingIds = new Set(graphData.nodes.map(n => n.id))
        const newNodes = detail.graph.nodes.filter(n => !existingIds.has(n.id))
          .map(n => ({ ...n, color: TYPE_COLORS[n.type] || '#64748b' }))
        const allIds = new Set([...existingIds, ...newNodes.map(n => n.id)])
        const newLinks = (detail.graph.edges || []).filter(e => allIds.has(e.source) && allIds.has(e.target))
          .map(e => ({ source: e.source, target: e.target, label: e.type }))
        setGraphData(prev => ({
          nodes: [...prev.nodes, ...newNodes],
          links: [...prev.links, ...newLinks],
        }))
      }
    } catch (e) { console.error(e) }
  }

  return (
    <>
      <div className="page-header">
        <h2>🕸️ Граф знаний</h2>
        <p>Интерактивная визуализация связей между сущностями</p>
      </div>
      <div className="page-body" style={{ padding: 16 }}>
        <div style={{ display: 'flex', gap: 12, marginBottom: 12, alignItems: 'center' }}>
          <label style={{ fontSize: 13, color: 'var(--text-secondary)' }}>Узлов:</label>
          <select className="filter-select" value={limit} onChange={e => setLimit(+e.target.value)}>
            {[50, 100, 150, 200, 300].map(v => <option key={v} value={v}>{v}</option>)}
          </select>
          <button className="btn btn-secondary btn-sm" onClick={loadGraph}>Обновить</button>
          {selected && <span style={{ fontSize: 13, color: 'var(--accent-cyan)' }}>Выбрано: {selected.label} ({translateType(selected.type)})</span>}
        </div>
        <div className="graph-container">
          {loading ? (
            <div className="loading"><div className="spinner"></div></div>
          ) : (
            <ForceGraph2D ref={fgRef} graphData={graphData}
              nodeLabel={n => `${n.label} (${translateType(n.type)})`}
              nodeColor={n => n.color}
              nodeRelSize={6}
              nodeCanvasObject={(node, ctx, globalScale) => {
                const r = 5; const label = node.label || ''
                ctx.beginPath(); ctx.arc(node.x, node.y, r, 0, 2 * Math.PI)
                ctx.fillStyle = node.color || '#64748b'; ctx.fill()
                ctx.strokeStyle = 'rgba(255,255,255,0.2)'; ctx.lineWidth = 0.5; ctx.stroke()
                if (globalScale > 1.5) {
                  ctx.font = `${Math.max(10 / globalScale, 2)}px Inter`
                  ctx.fillStyle = '#e2e8f0'; ctx.textAlign = 'center'
                  ctx.fillText(label.substring(0, 20), node.x, node.y + r + 8 / globalScale)
                }
              }}
              linkColor={() => 'rgba(255,255,255,0.08)'}
              linkWidth={0.5}
              onNodeClick={handleNodeClick}
              backgroundColor="#0a0e1a"
              width={window.innerWidth - 300}
              height={window.innerHeight - 200}
            />
          )}
          <div className="graph-legend">
            {Object.entries(TYPE_COLORS).filter(([k]) => k !== 'Chunk').map(([type, color]) => (
              <div key={type} className="legend-item">
                <div className="legend-dot" style={{ background: color }}></div>
                <span>{translateType(type)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  )
}

import { useState } from 'react'
import './index.css'
import ChatPage from './pages/ChatPage'
import GraphPage from './pages/GraphPage'
import DashboardPage from './pages/DashboardPage'
import EntitiesPage from './pages/EntitiesPage'
import DocumentsPage from './pages/DocumentsPage'

const PAGES = [
  { id: 'chat', label: 'Поиск знаний', icon: '🔍' },
  { id: 'graph', label: 'Граф знаний', icon: '🕸️' },
  { id: 'entities', label: 'Сущности', icon: '📋' },
  { id: 'dashboard', label: 'Дашборд', icon: '📊' },
  { id: 'documents', label: 'Документы', icon: '📄' },
]

export default function App() {
  const [page, setPage] = useState('chat')

  const renderPage = () => {
    switch (page) {
      case 'chat': return <ChatPage />
      case 'graph': return <GraphPage />
      case 'dashboard': return <DashboardPage />
      case 'entities': return <EntitiesPage />
      case 'documents': return <DocumentsPage />
      default: return <ChatPage />
    }
  }

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-logo">
          <span className="logo-icon">🧬</span>
          <h1>Научный Клубок</h1>
        </div>
        <nav className="sidebar-nav">
          {PAGES.map(p => (
            <button key={p.id} className={`nav-item ${page === p.id ? 'active' : ''}`} onClick={() => setPage(p.id)}>
              <span className="icon">{p.icon}</span>
              <span>{p.label}</span>
            </button>
          ))}
        </nav>
        <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: 16, marginTop: 'auto' }}>
          <div style={{ fontSize: 11, color: 'var(--text-muted)', padding: '0 12px' }}>
            R&D Knowledge Map<br/>Горно-металлургическая отрасль
          </div>
        </div>
      </aside>
      <main className="main-content">{renderPage()}</main>
    </div>
  )
}

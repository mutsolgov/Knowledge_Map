const API_BASE = 'http://localhost:8000';

export async function searchQuery(query, filters = {}) {
  const res = await fetch(`${API_BASE}/api/search/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, ...filters }),
  });
  return res.json();
}

export async function getGraphData(limit = 200) {
  const res = await fetch(`${API_BASE}/api/graph/full?limit=${limit}`);
  return res.json();
}

export async function getEntityGraph(name, depth = 2) {
  const res = await fetch(`${API_BASE}/api/graph/entity/${encodeURIComponent(name)}?depth=${depth}`);
  return res.json();
}

export async function getEntities(type = '', search = '', limit = 50) {
  const params = new URLSearchParams({ limit });
  if (type) params.set('entity_type', type);
  if (search) params.set('search', search);
  const res = await fetch(`${API_BASE}/api/graph/entities?${params}`);
  return res.json();
}

export async function getStats() {
  const res = await fetch(`${API_BASE}/api/analytics/stats`);
  return res.json();
}

export async function getGaps() {
  const res = await fetch(`${API_BASE}/api/analytics/gaps`);
  return res.json();
}

export async function getCoverage() {
  const res = await fetch(`${API_BASE}/api/analytics/coverage`);
  return res.json();
}

export async function getDocuments(category = '', limit = 100) {
  const params = new URLSearchParams({ limit });
  if (category) params.set('category', category);
  const res = await fetch(`${API_BASE}/api/documents/list?${params}`);
  return res.json();
}

export async function startProcessing(maxFiles = null) {
  const params = maxFiles ? `?max_files=${maxFiles}` : '';
  const res = await fetch(`${API_BASE}/api/documents/process/all${params}`, { method: 'POST' });
  return res.json();
}

export async function getProcessingStatus() {
  const res = await fetch(`${API_BASE}/api/documents/status`);
  return res.json();
}

export async function getRelations(entityName = '') {
  const params = entityName ? `?entity_name=${encodeURIComponent(entityName)}` : '';
  const res = await fetch(`${API_BASE}/api/graph/relations${params}`);
  return res.json();
}

export async function findPath(from, to) {
  const params = new URLSearchParams({ from_entity: from, to_entity: to });
  const res = await fetch(`${API_BASE}/api/graph/path?${params}`);
  return res.json();
}

export async function exportMarkdown(query) {
  const res = await fetch(`${API_BASE}/api/export/markdown?query=${encodeURIComponent(query)}`, { method: 'POST' });
  return res.json();
}

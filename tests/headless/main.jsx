import React from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import plugin from './plugin.js'
import { queryClient } from './sdk.jsx'
const store = { open: true }
const ctx = {
  storage: { get: (k, d) => (k in store ? store[k] : d), set: (k, v) => { store[k] = v }, remove: k => delete store[k] },
  registerMany: () => {}, onDispose: () => {}, setInterval: () => {}, os: { openExternal() {}, notify() {}, writeClipboard() {} },
  rest: async (path, o = {}) => { const r = await fetch('/api' + path, { method: o.method || 'GET', headers: { 'content-type': 'application/json' }, body: o.body ? JSON.stringify(o.body) : undefined }); const j = await r.json().catch(() => ({})); if (!r.ok) throw { detail: j.detail || r.statusText }; return j }
}
plugin.register(ctx)
function Toasts() { const [t, set] = React.useState([]); React.useEffect(() => { const f = () => { set([...(window.__toasts || [])].slice(-3)); setTimeout(() => { window.__toasts = []; set([]) }, 3000) }; window.addEventListener('toast', f); return () => window.removeEventListener('toast', f) }, []); return <div style={{ position: 'absolute', top: 8, right: 8, display: 'grid', gap: 6, zIndex: 99, width: 300 }}>{t.map((n, i) => <div key={i} style={{ background: 'var(--ui-bg-card)', border: '1px solid var(--ui-stroke-primary)', borderRadius: 6, padding: '6px 10px', fontSize: 12 }}>{n.message}</div>)}</div> }
function Root() { const [o, setO] = React.useState(window.__tile); React.useEffect(() => { const f = () => setO(window.__tile); window.addEventListener('tile', f); return () => window.removeEventListener('tile', f) }, []); return <QueryClientProvider client={queryClient}><div style={{ width: 560, height: '100vh', position: 'relative', borderLeft: '1px solid var(--ui-stroke-secondary)' }}>{o ? o.render() : null}<Toasts /></div></QueryClientProvider> }
createRoot(document.getElementById('root')).render(<Root />)
window.__openStudio = () => { const btn = [...document.querySelectorAll('button')]; }
